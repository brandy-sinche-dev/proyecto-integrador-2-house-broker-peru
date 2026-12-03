import logging
import secrets
from datetime import datetime, timedelta, timezone as dt_timezone

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.http import JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.audit.models import AuditLog
from apps.conversations.presence import get_user_presence
from apps.notifications.models import NotificationType
from apps.notifications.services import notify_user
from apps.properties.permissions import (
    ROLE_ADMIN,
    IsAdminUser,
    IsAgentOrAdminRole,
    IsAuthenticatedUser,
    _role_of,
)
from apps.properties.problems import ProblemError, ProblemResponseMixin

from .models import PasswordResetToken, Role, UserProfile
from .serializers import (
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    RegisterSerializer,
    UserSerializer,
    validate_password_strength,
)

logger = logging.getLogger(__name__)

User = get_user_model()
REFRESH_COOKIE = "hb_refresh_token"


def _profile(user):
    return getattr(user, "profile", None)


def _create_token_pair(user):
    refresh = RefreshToken.for_user(user)
    refresh["email"] = user.email
    refresh["role"] = _profile(user).role if _profile(user) else "CLIENTE"
    access = refresh.access_token
    access["email"] = user.email
    access["role"] = _profile(user).role if _profile(user) else "CLIENTE"
    _record_outstanding(refresh, user)
    return access, refresh


def _record_outstanding(refresh, user):
    OutstandingToken.objects.update_or_create(
        jti=refresh["jti"],
        defaults={
            "token": str(refresh),
            "user": user,
            "created_at": timezone.now(),
            "expires_at": datetime.fromtimestamp(refresh["exp"], tz=dt_timezone.utc),
        },
    )


def _blacklist(refresh):
    try:
        token = OutstandingToken.objects.get(jti=refresh["jti"])
        BlacklistedToken.objects.get_or_create(token=token)
    except OutstandingToken.DoesNotExist:
        pass


def _set_refresh_cookie(response, refresh):
    response.set_cookie(
        REFRESH_COOKIE,
        str(refresh),
        max_age=7 * 24 * 60 * 60,
        httponly=True,
        secure=False,
        samesite="Strict",
        path="/api/v1/auth",
    )


def _problem(code, status_code, detail, errors=None):
    return ProblemError(
        code=code, status_code=status_code, detail=detail, errors=errors or []
    )


class RegisterView(ProblemResponseMixin, APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginView(ProblemResponseMixin, APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        access, refresh = _create_token_pair(user)
        response = Response(
            {
                "access": str(access),
                "token_type": "Bearer",
                "expires_in": int(access.lifetime.total_seconds()),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )
        _set_refresh_cookie(response, refresh)
        return response


class RefreshView(ProblemResponseMixin, APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        token_value = request.COOKIES.get(REFRESH_COOKIE)
        if not token_value:
            raise _problem(
                "refresh_token_missing",
                status.HTTP_401_UNAUTHORIZED,
                "Falta el refresh token en la cookie de sesión.",
            )
        try:
            # Decodifica sin verificar solo para leer el `jti`: simplejwt
            # verifica la blacklist dentro de `RefreshToken.__init__` y lanza
            # `TokenError` antes del chequeo de abajo, lo que haría responder
            # `invalid_refresh_token` cuando el spec pide `refresh_token_reused`.
            jti = RefreshToken(token_value, verify=False).get("jti")
        except TokenError as exc:
            raise _problem(
                "invalid_refresh_token",
                status.HTTP_401_UNAUTHORIZED,
                "El refresh token es inválido o expiró.",
            ) from exc
        blacklisted = BlacklistedToken.objects.filter(token__jti=jti).exists()
        if blacklisted:
            raise _problem(
                "refresh_token_reused",
                status.HTTP_401_UNAUTHORIZED,
                "El refresh token ya fue rotado o revocado.",
            )
        try:
            refresh = RefreshToken(token_value)
        except TokenError as exc:
            raise _problem(
                "invalid_refresh_token",
                status.HTTP_401_UNAUTHORIZED,
                "El refresh token es inválido o expiró.",
            ) from exc
        # `USER_ID_CLAIM` es `sub` (settings) y simplejwt 5.5 escribe ese
        # claim, no `user_id`: leer el nombre fijo dejaba el refresh en
        # `account_disabled` para toda sesión.
        user_id = refresh.get(api_settings.USER_ID_CLAIM)
        user = User.objects.filter(id=user_id).first()
        if user is None or not user.is_active:
            raise _problem(
                "account_disabled",
                status.HTTP_403_FORBIDDEN,
                "La cuenta está desactivada o no existe.",
            )
        _blacklist(refresh)
        access, new_refresh = _create_token_pair(user)
        response = Response(
            {
                "access": str(access),
                "token_type": "Bearer",
                "expires_in": int(access.lifetime.total_seconds()),
                "user": UserSerializer(user).data,
            },
            status=status.HTTP_200_OK,
        )
        _set_refresh_cookie(response, new_refresh)
        return response


class PasswordResetView(ProblemResponseMixin, APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        user = User.objects.filter(email__iexact=email).first()
        if user is not None:
            token = RefreshToken.for_user(user).access_token
            reset_record = PasswordResetToken.objects.create(
                user=user,
                token=str(token)[-64:],
                expires_at=timezone.now() + timedelta(hours=1),
            )
            reset_link = f"{getattr(settings, 'FRONTEND_URL', 'http://localhost:5173')}/recuperar-contrasena?token={reset_record.token}"
            try:
                send_mail(
                    "Recuperación de contraseña — HouseBroker Perú",
                    (
                        f"Hola {user.get_full_name() or user.email},\n\n"
                        "Recibimos una solicitud para restablecer tu contraseña.\n"
                        f"Token de recuperación: {reset_record.token}\n"
                        f"Enlace directo: {reset_link}\n\n"
                        "Este código vence en 1 hora."
                    ),
                    settings.DEFAULT_FROM_EMAIL,
                    [user.email],
                )
            except Exception:
                logger.exception("No se pudo enviar correo de recuperación a %s", user.email)
        return Response(
            {"detail": "Si el correo está registrado, recibirás un enlace de recuperación."},
            status=status.HTTP_202_ACCEPTED,
        )


class PasswordResetConfirmView(ProblemResponseMixin, APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()
        notify_user(
            user=user,
            notification_type=NotificationType.PASSWORD_CHANGED,
            subject="Contraseña actualizada",
            body="Tu contraseña de HouseBroker Perú fue actualizada correctamente.",
        )
        return Response({"detail": "Contraseña actualizada."}, status=status.HTTP_200_OK)


class LogoutView(ProblemResponseMixin, APIView):
    """`POST /api/v1/auth/logout` — revoca refresh cookie y cierra sesión."""

    permission_classes = [AllowAny]

    def post(self, request):
        token_value = request.COOKIES.get(REFRESH_COOKIE)
        if token_value:
            try:
                _blacklist(RefreshToken(token_value, verify=False))
            except TokenError:
                pass
        response = Response({"detail": "Sesión cerrada."}, status=status.HTTP_200_OK)
        response.delete_cookie(REFRESH_COOKIE, path="/api/v1/auth")
        return response


class MeView(ProblemResponseMixin, APIView):
    """`GET/PATCH /api/v1/auth/me` — perfil de la cuenta autenticada."""

    permission_classes = [IsAuthenticatedUser]

    def get(self, request):
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

    def patch(self, request):
        user = request.user
        profile, _ = UserProfile.objects.get_or_create(
            user=user,
            defaults={"full_name": user.get_full_name() or user.email, "role": _role_of(user) or Role.CLIENTE},
        )
        full_name = request.data.get("full_name")
        phone = request.data.get("phone")
        if full_name is not None:
            clean_name = str(full_name).strip()
            if len(clean_name) < 2:
                raise ProblemError(
                    code="invalid_query_parameter",
                    detail="El nombre debe tener al menos 2 caracteres.",
                    errors=[{"parameter": "full_name", "message": "Mínimo 2 caracteres."}],
                )
            profile.full_name = clean_name[:150]
            user.first_name = clean_name[:150]
            user.save(update_fields=["first_name"])
        if phone is not None:
            profile.phone = str(phone).strip()[:20] or None
        profile.save()
        user.refresh_from_db()
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)


class WsTicketView(ProblemResponseMixin, APIView):
    """`POST /api/v1/auth/ws-ticket` — ticket efímero de 60s para WebSocket."""

    permission_classes = [IsAuthenticatedUser]

    def post(self, request):
        ticket = secrets.token_urlsafe(24)
        cache.set(f"ws_ticket:{ticket}", str(request.user.pk), timeout=60)
        return Response({"ticket": ticket, "expires_in": 60}, status=status.HTTP_200_OK)


class AdminUserListCreateView(ProblemResponseMixin, APIView):
    """`GET/POST /api/v1/admin/users` — gestión global de usuarios/agentes."""

    permission_classes = [IsAdminUser]

    def get(self, request):
        qs = User.objects.select_related("profile").annotate(
            appointments_count=Count("appointments_as_agent", distinct=True)
        )
        role_filter = request.query_params.get("role")
        if role_filter:
            qs = qs.filter(profile__role=role_filter)
        active_filter = request.query_params.get("is_active")
        if active_filter in ("true", "false"):
            qs = qs.filter(is_active=(active_filter == "true"))
        search = (request.query_params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(email__icontains=search) | Q(profile__full_name__icontains=search))

        results = []
        for u in qs.order_by("-date_joined")[:100]:
            data = UserSerializer(u).data
            data["appointments_count"] = u.appointments_count
            data["presence"] = get_user_presence(u.pk)
            results.append(data)
        return Response({"results": results, "count": len(results)}, status=status.HTTP_200_OK)

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        full_name = str(request.data.get("full_name", "")).strip()
        password = str(request.data.get("password", ""))
        phone = str(request.data.get("phone", "") or "").strip() or None
        role = str(request.data.get("role", Role.AGENTE)).upper()
        if role not in (Role.CLIENTE, Role.AGENTE, Role.ADMINISTRADOR):
            raise ProblemError(
                code="invalid_query_parameter",
                detail="Rol de usuario inválido.",
                errors=[{"parameter": "role", "message": "Use CLIENTE, AGENTE o ADMINISTRADOR."}],
            )
        if not email or "@" not in email:
            raise ProblemError(
                code="invalid_query_parameter",
                detail="Correo electrónico inválido.",
                errors=[{"parameter": "email", "message": "Correo requerido."}],
            )
        if User.objects.filter(Q(email__iexact=email) | Q(username__iexact=email)).exists():
            raise ProblemError(
                code="email_already_registered",
                status_code=409,
                detail=f"Ya existe una cuenta con el correo '{email}'.",
            )
        validate_password_strength(password)
        user = User.objects.create_user(
            username=email,
            email=email,
            password=password,
            first_name=full_name[:150],
            is_staff=(role == Role.ADMINISTRADOR),
            is_superuser=(role == Role.ADMINISTRADOR),
        )
        UserProfile.objects.create(
            user=user,
            full_name=full_name or email,
            phone=phone,
            role=role,
        )
        AuditLog.objects.create(
            user=request.user,
            actor_role=ROLE_ADMIN,
            action="USER_CREATED",
            entity_type="User",
            entity_id=str(user.pk),
            after_snapshot={"email": email, "role": role},
        )
        data = UserSerializer(user).data
        data["presence"] = get_user_presence(user.pk)
        return Response(data, status=status.HTTP_201_CREATED)


class AdminUserStatusView(ProblemResponseMixin, APIView):
    """`PATCH /api/v1/admin/users/{id}/status` — activar o suspender cuenta."""

    permission_classes = [IsAdminUser]

    def patch(self, request, id):
        target = User.objects.select_related("profile").filter(pk=id).first()
        if target is None:
            raise ProblemError(
                code="resource_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Usuario no encontrado.",
            )
        if "is_active" not in request.data:
            raise ProblemError(
                code="invalid_query_parameter",
                detail="Debes indicar el campo 'is_active'.",
                errors=[{"parameter": "is_active", "message": "Campo requerido."}],
            )
        before = {"is_active": target.is_active}
        target.is_active = bool(request.data["is_active"])
        target.save(update_fields=["is_active"])
        if not target.is_active:
            OutstandingToken.objects.filter(user=target).delete()
        AuditLog.objects.create(
            user=request.user,
            actor_role=ROLE_ADMIN,
            action="USER_STATUS_CHANGED",
            entity_type="User",
            entity_id=str(target.pk),
            before_snapshot=before,
            after_snapshot={"is_active": target.is_active},
        )
        data = UserSerializer(target).data
        data["presence"] = get_user_presence(target.pk)
        return Response(data, status=status.HTTP_200_OK)


class AgentDirectoryView(ProblemResponseMixin, APIView):
    """`GET /api/v1/agents` — listado de agentes activos."""

    permission_classes = [IsAgentOrAdminRole]

    def get(self, request):
        agents = User.objects.select_related("profile").filter(
            profile__role=Role.AGENTE, is_active=True
        ).order_by("id")
        results = []
        for a in agents:
            data = UserSerializer(a).data
            data["presence"] = get_user_presence(a.pk)
            results.append(data)
        return Response({"results": results}, status=status.HTTP_200_OK)
