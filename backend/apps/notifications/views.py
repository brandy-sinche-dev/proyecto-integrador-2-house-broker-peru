"""Vistas REST de notificaciones en plataforma (HU-SEC-05)."""

from django.utils import timezone
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.properties.permissions import IsAuthenticatedUser
from apps.properties.problems import ProblemError, ProblemResponseMixin

from .models import Notification
from .services import serialize_notification


class NotificationListView(ProblemResponseMixin, APIView):
    """`GET /api/v1/notifications` — bandeja de notificaciones del usuario."""

    permission_classes = [IsAuthenticatedUser]

    def get(self, request):
        unread_only = request.query_params.get("unread") == "true"
        qs = Notification.objects.filter(user=request.user)
        unread_count = qs.filter(read_at__isnull=True).count()
        if unread_only:
            qs = qs.filter(read_at__isnull=True)
        items = [serialize_notification(n) for n in qs[:50]]
        return Response(
            {
                "results": items,
                "unread_count": unread_count,
            },
            status=status.HTTP_200_OK,
        )


class NotificationReadView(ProblemResponseMixin, APIView):
    """`PATCH /api/v1/notifications/{id}/read` — marca una notificación como leída."""

    permission_classes = [IsAuthenticatedUser]

    def patch(self, request, id):
        notification = Notification.objects.filter(id=id, user=request.user).first()
        if notification is None:
            raise ProblemError(
                code="resource_not_found",
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La notificación solicitada no existe.",
            )
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(serialize_notification(notification), status=status.HTTP_200_OK)


class NotificationReadAllView(ProblemResponseMixin, APIView):
    """`POST /api/v1/notifications/read-all` — marca todas las notificaciones como leídas."""

    permission_classes = [IsAuthenticatedUser]

    def post(self, request):
        now = timezone.now()
        updated = Notification.objects.filter(user=request.user, read_at__isnull=True).update(
            read_at=now
        )
        return Response({"marked_read": updated}, status=status.HTTP_200_OK)
