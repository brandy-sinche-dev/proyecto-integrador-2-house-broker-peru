"""Endpoints de la ficha e historial del cliente (HU-CRM-03, RF-CRM-03).

Ambas operaciones comparten el mismo alcance: un `AGENTE` solo ve clientes con
citas asignadas a su cuenta, un `ADMINISTRADOR` ve cualquier cliente y un
`CLIENTE` recibe `403`. La resolución del cliente ocurre después de validar el
rol, para que un `404` no se convierta en una forma de enumerar cuentas.
"""

from django.contrib.auth import get_user_model
from django.db.models import Count, Q
from rest_framework import status as http_status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.appointments.models import Appointment
from apps.properties.pagination import PropertyPagination
from apps.properties.permissions import ROLE_ADMIN, _role_of
from apps.properties.problems import ProblemResponseMixin
from apps.users.models import Role

from .models import ClientProfile
from .permissions import IsAgentOrAdmin, IsClientNoteAgentOrAdmin
from .serializers import (
    ClientHistoryEntrySerializer,
    ClientNoteCreateInputSerializer,
    ClientNoteSerializer,
    ClientProfileSerializer,
    ClientProfileUpdateSerializer,
)
from .services import (
    build_client_history,
    build_client_profile,
    create_client_note,
    list_client_notes,
    parse_history_filters,
    resolve_client,
    resolve_note,
    soft_delete_client_note,
)


class ClientDirectoryView(ProblemResponseMixin, APIView):
    """`GET /api/v1/clients` — directorio de clientes y leads para CRM."""

    permission_classes = [IsAgentOrAdmin]

    def get(self, request):
        User = get_user_model()
        role = _role_of(request.user)
        qs = User.objects.select_related("profile", "client_profile")
        if role == ROLE_ADMIN:
            qs = qs.filter(profile__role=Role.CLIENTE)
        else:
            client_ids = Appointment.objects.filter(agent=request.user).values_list(
                "client_id", flat=True
            )
            qs = qs.filter(Q(pk__in=client_ids) | Q(client_conversations__agent=request.user)).distinct()

        qs = qs.annotate(appointments_count=Count("appointments_as_client", distinct=True))
        results = []
        for client in qs.order_by("-date_joined")[:100]:
            profile = getattr(client, "profile", None)
            crm = getattr(client, "client_profile", None)
            prefs = dict(crm.preferences or {}) if crm else {}
            stage = prefs.get("lead_stage") or (
                "VISITA_AGENDADA" if client.appointments_count > 0 else "NUEVO"
            )
            results.append(
                {
                    "id": str(client.pk),
                    "full_name": getattr(profile, "full_name", "") or client.get_full_name() or client.email,
                    "email": client.email,
                    "phone": getattr(profile, "phone", None),
                    "is_active": client.is_active,
                    "preferred_district": crm.preferred_district if crm else None,
                    "budget_min": float(crm.budget_min) if crm and crm.budget_min is not None else None,
                    "budget_max": float(crm.budget_max) if crm and crm.budget_max is not None else None,
                    "budget_currency": crm.budget_currency if crm else "PEN",
                    "interest_level": crm.interest_level if crm else None,
                    "lead_stage": stage,
                    "appointments_count": client.appointments_count,
                }
            )
        return Response({"results": results, "count": len(results)}, status=http_status.HTTP_200_OK)


class ClientProfileView(ProblemResponseMixin, APIView):
    """`GET` y `PATCH /api/v1/clients/{id}/profile` — ficha consolidada del cliente."""

    permission_classes = [IsAgentOrAdmin]
    forbidden_detail = (
        "La ficha CRM del cliente solo está disponible para agentes y "
        "administradores."
    )

    def get(self, request, id):
        client = resolve_client(id)
        self.check_object_permissions(request, client)
        return Response(
            ClientProfileSerializer(build_client_profile(client)).data,
            status=http_status.HTTP_200_OK,
        )

    def patch(self, request, id):
        client = resolve_client(id)
        self.check_object_permissions(request, client)
        serializer = ClientProfileUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        crm, _ = ClientProfile.objects.get_or_create(user=client)
        if "preferred_district" in data:
            crm.preferred_district = data["preferred_district"] or None
        if "budget_min" in data:
            crm.budget_min = data["budget_min"]
        if "budget_max" in data:
            crm.budget_max = data["budget_max"]
        if "budget_currency" in data:
            crm.budget_currency = data["budget_currency"]
        if "interest_level" in data:
            crm.interest_level = data["interest_level"]
        merged_prefs = dict(crm.preferences or {})
        if "preferences" in data and isinstance(data["preferences"], dict):
            merged_prefs.update(data["preferences"])
        if "lead_stage" in data:
            merged_prefs["lead_stage"] = data["lead_stage"]
        crm.preferences = merged_prefs
        crm.save()
        client.refresh_from_db()
        return Response(
            ClientProfileSerializer(build_client_profile(client)).data,
            status=http_status.HTTP_200_OK,
        )


class ClientHistoryView(ProblemResponseMixin, APIView):
    """`GET /api/v1/clients/{id}/history` — línea de tiempo del cliente."""

    permission_classes = [IsAgentOrAdmin]
    forbidden_detail = (
        "El historial CRM del cliente solo está disponible para agentes y "
        "administradores."
    )

    def get(self, request, id):
        filters = parse_history_filters(request.query_params)
        client = resolve_client(id)
        self.check_object_permissions(request, client)

        paginator = PropertyPagination()
        entries = build_client_history(client, filters)
        page = paginator.paginate_queryset(entries, request, view=self)
        if page is not None:
            serializer = ClientHistoryEntrySerializer(page, many=True)
            response = paginator.get_paginated_response(serializer.data)
            response["X-Total-Count"] = paginator.page.paginator.count
            return response

        serializer = ClientHistoryEntrySerializer(entries, many=True)
        return Response(serializer.data)


class ClientNoteListCreateView(ProblemResponseMixin, APIView):
    """`GET` y `POST /api/v1/clients/{id}/notes` (HU-CRM-04)."""

    permission_classes = [IsClientNoteAgentOrAdmin]
    forbidden_detail = (
        "Las observaciones de atención solo están disponibles para agentes y "
        "administradores."
    )

    def get(self, request, id):
        client = resolve_client(id)
        self.check_object_permissions(request, client)

        paginator = PropertyPagination()
        queryset = list_client_notes(client)
        page = paginator.paginate_queryset(queryset, request, view=self)
        if page is not None:
            serializer = ClientNoteSerializer(page, many=True)
            response = paginator.get_paginated_response(serializer.data)
            response["X-Total-Count"] = paginator.page.paginator.count
            return response

        serializer = ClientNoteSerializer(queryset, many=True)
        return Response(serializer.data)

    def post(self, request, id):
        client = resolve_client(id)
        self.check_object_permissions(request, client)

        serializer = ClientNoteCreateInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        note = create_client_note(
            client, request.user, serializer.validated_data
        )
        response = Response(
            ClientNoteSerializer(note).data,
            status=http_status.HTTP_201_CREATED,
        )
        response["Location"] = request.build_absolute_uri(
            f"/api/v1/clients/{client.pk}/notes/{note.pk}"
        )
        return response


class ClientNoteDetailView(ProblemResponseMixin, APIView):
    """`DELETE /api/v1/clients/{id}/notes/{note_id}` (HU-CRM-04)."""

    permission_classes = [IsClientNoteAgentOrAdmin]
    forbidden_detail = (
        "Las observaciones de atención solo están disponibles para agentes y "
        "administradores."
    )
    note_forbidden_detail = (
        "Solo el agente autor de la nota o un administrador pueden eliminarla."
    )

    def delete(self, request, id, note_id):
        client = resolve_client(id)
        self.check_object_permissions(request, client)

        note = resolve_note(client, note_id)
        self.check_object_permissions(request, note)
        soft_delete_client_note(note)
        return Response(status=http_status.HTTP_204_NO_CONTENT)
