"""Pruebas unitarias de las transiciones de estado y los permisos de citas.

Complementa a ``test_services_unit.py`` y ``test_update_status.py`` cubriendo
las piezas que se probaban solo de forma indirecta a través del endpoint
(TASK-TEST-CRM-02):

- la matriz de ``STATUS_TRANSITIONS`` y sus estados terminales;
- el permiso ``CanChangeAppointmentStatus`` de forma aislada;
- las reglas del serializador de entrada del ``PATCH .../status``;
- el historial append-only y su representación legible.

Con esto la lógica de negocio de RF-CRM-02 queda fijada sin depender de la
capa HTTP, de modo que un fallo apunte al permiso o al servicio y no al
cliente de pruebas.
"""

from datetime import datetime, time, timedelta
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.appointments import services
from apps.appointments.filters import parse_appointment_filters
from apps.appointments.models import (
    Appointment,
    AppointmentStatus,
    AppointmentStatusChange,
)
from apps.appointments.permissions import CanChangeAppointmentStatus
from apps.appointments.serializers import (
    AppointmentStatusInputSerializer,
    UserIdField,
)
from apps.properties.permissions import ROLE_ADMIN, ROLE_AGENT, ROLE_CLIENT
from apps.properties.problems import ProblemError
from apps.properties.tests.helpers import make_district, make_property, make_user

pytestmark = [pytest.mark.django_db, pytest.mark.unit]

LIMA = ZoneInfo("America/Lima")
UTC = ZoneInfo("UTC")


def at(day, hour, minute=0):
    """Instante UTC de una hora local de Lima."""
    return datetime.combine(day, time(hour, minute), tzinfo=LIMA).astimezone(UTC)


# ------------------------------------------------------------------
# Fixtures
# ------------------------------------------------------------------


@pytest.fixture
def day():
    return timezone.localdate() + timedelta(days=2)


@pytest.fixture
def district():
    return make_district()


@pytest.fixture
def agent():
    return make_user("agente-permisos", role=ROLE_AGENT)


@pytest.fixture
def other_agent():
    return make_user("otro-agente-permisos", role=ROLE_AGENT)


@pytest.fixture
def client_user():
    return make_user("cliente-permisos", role=ROLE_CLIENT)


@pytest.fixture
def admin():
    return make_user("admin-permisos", role=ROLE_ADMIN)


@pytest.fixture
def prop(district, agent):
    return make_property(district, agent, index=1)


@pytest.fixture
def appointment(prop, day, client_user, agent):
    return Appointment.objects.create(
        property=prop,
        client=client_user,
        agent=agent,
        scheduled_at=at(day, 14),
        duration_minutes=60,
    )


# ------------------------------------------------------------------
# Matriz de estados (RF-CRM-02)
# ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        (
            AppointmentStatus.PENDING,
            {
                AppointmentStatus.CONFIRMED,
                AppointmentStatus.RESCHEDULED,
                AppointmentStatus.CANCELLED,
            },
        ),
        (
            AppointmentStatus.CONFIRMED,
            {
                AppointmentStatus.RESCHEDULED,
                AppointmentStatus.COMPLETED,
                AppointmentStatus.CANCELLED,
                AppointmentStatus.NO_SHOW,
            },
        ),
        (
            AppointmentStatus.RESCHEDULED,
            {AppointmentStatus.CONFIRMED, AppointmentStatus.CANCELLED},
        ),
        (AppointmentStatus.COMPLETED, set()),
        (AppointmentStatus.CANCELLED, set()),
        (AppointmentStatus.NO_SHOW, set()),
    ],
)
def test_allowed_transitions_matches_the_contract(status, expected):
    """UT-CIT-083 - Prueba Unitaria - allowed_transitions.

    Tipo de Prueba: [Prueba Unitaria] Regla de dominio, sin HTTP.
    Módulo y Entidad: apps.appointments.services.allowed_transitions.
    Propósito del Escenario: Cada estado expone exactamente sus aristas válidas.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: La matriz coincide con la tabla del contrato OpenAPI.
    """
    assert services.allowed_transitions(status) == frozenset(expected)


def test_allowed_transitions_is_empty_for_an_unknown_status():
    """UT-CIT-084 - Prueba Unitaria - allowed_transitions.

    Tipo de Prueba: [Prueba Unitaria] Regla de dominio, sin HTTP.
    Módulo y Entidad: apps.appointments.services.allowed_transitions.
    Propósito del Escenario: Un estado desconocido no habilita transiciones.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: Devuelve un conjunto vacío en vez de un error.
    """
    assert services.allowed_transitions("FANTASMA") == frozenset()


def test_terminal_statuses_have_no_exits():
    """UT-CIT-085 - Prueba Unitaria - terminales.

    Tipo de Prueba: [Prueba Unitaria] Regla de dominio, sin HTTP.
    Módulo y Entidad: apps.appointments.services.TERMINAL_STATUSES.
    Propósito del Escenario: COMPLETED, CANCELLED y NO_SHOW no tienen salida.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: Ningún estado terminal aparece como origen de una arista.
    """
    for status in services.TERMINAL_STATUSES:
        assert services.allowed_transitions(status) == frozenset()


def test_pending_is_never_a_transition_destination():
    """UT-CIT-086 - Prueba Unitaria - PENDING.

    Tipo de Prueba: [Prueba Unitaria] Regla de dominio, sin HTTP.
    Módulo y Entidad: apps.appointments.services.STATUS_TRANSITIONS.
    Propósito del Escenario: Ninguna transición válida devuelve la cita a PENDING.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: PENDING no aparece en el conjunto destino de ninguna arista.
    """
    targets = set().union(*services.STATUS_TRANSITIONS.values())
    assert AppointmentStatus.PENDING not in targets
    assert AppointmentStatus.PENDING not in services.STATUS_INPUT_VALUES


def test_validate_transition_rejects_a_non_terminal_edge_without_terminal_wording():
    """UT-CIT-087 - Prueba Unitaria - validate_transition.

    Tipo de Prueba: [Prueba Unitaria] Regla de dominio, sin HTTP.
    Módulo y Entidad: apps.appointments.services.validate_transition.
    Propósito del Escenario: Un arista inválida desde un estado no terminal es 400.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: El detalle no menciona estados terminales porque no aplica.
    """
    with pytest.raises(ProblemError) as exc:
        services.validate_transition(
            AppointmentStatus.PENDING, AppointmentStatus.PENDING
        )

    assert exc.value.code == "invalid_appointment_transition"
    assert exc.value.status_code == 400
    assert exc.value.errors[0]["parameter"] == "status"
    assert "terminales" not in exc.value.detail


# ------------------------------------------------------------------
# Permiso de cambio de estado
# ------------------------------------------------------------------


def _request_for(user):
    return SimpleNamespace(user=user)


def _object_owned_by(agent):
    return SimpleNamespace(agent_id=agent.pk)


def test_assigned_agent_is_allowed():
    """UT-CIT-088 - Prueba Unitaria - CanChangeAppointmentStatus.

    Tipo de Prueba: [Prueba Unitaria] Permiso DRF aislado.
    Módulo y Entidad: apps.appointments.permissions.CanChangeAppointmentStatus.
    Propósito del Escenario: El agente asignado puede cambiar el estado.
    Código HTTP Esperado: N/A (se invoca el permiso directamente).
    Requisito: RF-CRM-02
    Resultado Esperado: has_object_permission devuelve True.
    """
    agent = make_user("agente-asignado", role=ROLE_AGENT)
    permission = CanChangeAppointmentStatus()

    assert permission.has_object_permission(
        _request_for(agent), None, _object_owned_by(agent)
    )


def test_admin_is_allowed_regardless_of_assignment():
    """UT-CIT-089 - Prueba Unitaria - CanChangeAppointmentStatus.

    Tipo de Prueba: [Prueba Unitaria] Permiso DRF aislado.
    Módulo y Entidad: apps.appointments.permissions.CanChangeAppointmentStatus.
    Propósito del Escenario: Un administrador modifica citas de cualquier agente.
    Código HTTP Esperado: N/A (se invoca el permiso directamente).
    Requisito: RF-CRM-02
    Resultado Esperado: has_object_permission devuelve True.
    """
    admin = make_user("admin-global", role=ROLE_ADMIN)
    foreign_agent = make_user("agente-ajeno", role=ROLE_AGENT)
    permission = CanChangeAppointmentStatus()

    assert permission.has_object_permission(
        _request_for(admin), None, _object_owned_by(foreign_agent)
    )


def test_unassigned_agent_is_forbidden_with_agent_required_role():
    """UT-CIT-090 - Prueba Unitaria - CanChangeAppointmentStatus.

    Tipo de Prueba: [Prueba Unitaria] Permiso DRF aislado.
    Módulo y Entidad: apps.appointments.permissions.CanChangeAppointmentStatus.
    Propósito del Escenario: Otro agente no puede tocar una cita ajena (403).
    Código HTTP Esperado: N/A (se invoca el permiso directamente).
    Requisito: RF-CRM-02
    Resultado Esperado: Lanza ProblemError 403 que publica required_roles [AGENTE].
    """
    agent = make_user("agente-propio", role=ROLE_AGENT)
    other = make_user("agente-intruso", role=ROLE_AGENT)
    permission = CanChangeAppointmentStatus()

    with pytest.raises(ProblemError) as exc:
        permission.has_object_permission(
            _request_for(other), None, _object_owned_by(agent)
        )

    assert exc.value.status_code == 403
    assert exc.value.code == "forbidden"
    assert exc.value.extras["required_roles"] == [ROLE_AGENT]


@pytest.mark.parametrize(
    "role",
    [ROLE_CLIENT, None],
)
def test_client_and_unknown_roles_are_forbidden(role):
    """UT-CIT-091 - Prueba Unitaria - CanChangeAppointmentStatus.

    Tipo de Prueba: [Prueba Unitaria] Permiso DRF aislado.
    Módulo y Entidad: apps.appointments.permissions.CanChangeAppointmentStatus.
    Propósito del Escenario: Un cliente (o rol desconocido) nunca cambia estados.
    Código HTTP Esperado: N/A (se invoca el permiso directamente).
    Requisito: RF-CRM-02
    Resultado Esperado: ProblemError 403 con required_roles [AGENTE, ADMINISTRADOR].
    """
    username = f"intruso-{role or 'sin-rol'}"
    user = make_user(username, role=role)
    owner = make_user(f"dueno-{username}", role=ROLE_AGENT)
    permission = CanChangeAppointmentStatus()

    with pytest.raises(ProblemError) as exc:
        permission.has_object_permission(
            _request_for(user), None, _object_owned_by(owner)
        )

    assert exc.value.status_code == 403
    assert exc.value.code == "forbidden"
    assert exc.value.extras["required_roles"] == [ROLE_AGENT, ROLE_ADMIN]


# ------------------------------------------------------------------
# Historial append-only y representaciones
# ------------------------------------------------------------------


def test_status_change_is_append_only(appointment, agent):
    """UT-CIT-092 - Prueba Unitaria - AppointmentStatusChange.

    Tipo de Prueba: [Prueba Unitaria] Modelo de auditoría.
    Módulo y Entidad: apps.appointments.models.AppointmentStatusChange.save.
    Propósito del Escenario: Editar una fila de historial existente es un error.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: El segundo save() lanza ValueError y no persiste cambios.
    """
    change = AppointmentStatusChange.objects.create(
        appointment=appointment,
        previous_status=AppointmentStatus.PENDING,
        new_status=AppointmentStatus.CONFIRMED,
        changed_by=agent,
    )

    change.reason = "Intento de reescritura del historial."

    with pytest.raises(ValueError):
        change.save()


def test_appointment_str_includes_property_time_and_status(appointment):
    """UT-CIT-093 - Prueba Unitaria - Appointment.__str__.

    Tipo de Prueba: [Prueba Unitaria] Modelo.
    Módulo y Entidad: apps.appointments.models.Appointment.__str__.
    Propósito del Escenario: La cadena resume inmueble, horario y estado.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: Contiene el id del inmueble y el estado vigente.
    """
    text = str(appointment)

    assert str(appointment.property_id) in text
    assert AppointmentStatus.PENDING in text


def test_status_change_str_summarizes_the_edge(appointment, agent):
    """UT-CIT-094 - Prueba Unitaria - AppointmentStatusChange.__str__.

    Tipo de Prueba: [Prueba Unitaria] Modelo de auditoría.
    Módulo y Entidad: apps.appointments.models.AppointmentStatusChange.__str__.
    Propósito del Escenario: La cadena describe la transición origen -> destino.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: Contiene el id de la cita y ambos estados.
    """
    change = AppointmentStatusChange.objects.create(
        appointment=appointment,
        previous_status=AppointmentStatus.PENDING,
        new_status=AppointmentStatus.CONFIRMED,
        changed_by=agent,
    )

    text = str(change)

    assert str(appointment.id) in text
    assert AppointmentStatus.PENDING in text
    assert AppointmentStatus.CONFIRMED in text


# ------------------------------------------------------------------
# Serializador de entrada y campos auxiliares
# ------------------------------------------------------------------


def test_status_input_rejects_pending_and_unknown_values():
    """UT-CIT-095 - Prueba Unitaria - AppointmentStatusInputSerializer.

    Tipo de Prueba: [Prueba Unitaria] Serializer.
    Módulo y Entidad: apps.appointments.serializers.AppointmentStatusInputSerializer.
    Propósito del Escenario: PENDING y valores fuera del catálogo no son destino.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: El serializer marca error sobre el campo 'status'.
    """
    for value in (AppointmentStatus.PENDING, "FANTASMA"):
        serializer = AppointmentStatusInputSerializer(data={"status": value})
        assert not serializer.is_valid()
        assert "status" in serializer.errors


def test_status_input_accepts_a_valid_transition():
    """UT-CIT-096 - Prueba Unitaria - AppointmentStatusInputSerializer.

    Tipo de Prueba: [Prueba Unitaria] Serializer.
    Módulo y Entidad: apps.appointments.serializers.AppointmentStatusInputSerializer.
    Propósito del Escenario: Un destino válido con su motivo es aceptado.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: validated_data conserva status y reason.
    """
    serializer = AppointmentStatusInputSerializer(
        data={
            "status": AppointmentStatus.CANCELLED,
            "reason": "El cliente ya no puede asistir.",
        }
    )

    assert serializer.is_valid(), serializer.errors
    assert serializer.validated_data["status"] == AppointmentStatus.CANCELLED
    assert serializer.validated_data["reason"] == "El cliente ya no puede asistir."


def test_user_id_field_rejects_non_identifier_values():
    """UT-CIT-097 - Prueba Unitaria - UserIdField.

    Tipo de Prueba: [Prueba Unitaria] Campo de serializer.
    Módulo y Entidad: apps.appointments.serializers.UserIdField.
    Propósito del Escenario: Booleanos y texto que no es uuid se rechazan.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-01
    Resultado Esperado: to_internal_value lanza ValidationError en ambos casos.
    """
    field = UserIdField()

    for value in (True, "no-es-un-id"):
        with pytest.raises(ValidationError):
            field.to_internal_value(value)


def test_user_id_field_normalizes_decimal_and_uuid():
    """UT-CIT-098 - Prueba Unitaria - UserIdField.

    Tipo de Prueba: [Prueba Unitaria] Campo de serializer.
    Módulo y Entidad: apps.appointments.serializers.UserIdField.
    Propósito del Escenario: Acepta tanto la pk numérica como un uuid textual.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-01
    Resultado Esperado: La cadena decimal vuelve int y el uuid vuelve UUID.
    """
    import uuid

    field = UserIdField()
    identifier = uuid.uuid4()

    assert field.to_internal_value("42") == 42
    assert field.to_internal_value(str(identifier)) == identifier


def test_parse_appointment_filters_accepts_a_plain_mapping():
    """UT-CIT-099 - Prueba Unitaria - parse_appointment_filters.

    Tipo de Prueba: [Prueba Unitaria] Filtros.
    Módulo y Entidad: apps.appointments.filters.parse_appointment_filters.
    Propósito del Escenario: Un mapping sin getlist se lee igual que QueryDict.
    Código HTTP Esperado: N/A (no hay endpoint HTTP).
    Requisito: RF-CRM-02
    Resultado Esperado: role y status se resuelven desde un dict plano.
    """
    filters = parse_appointment_filters(
        {"role": ROLE_AGENT, "status": AppointmentStatus.CONFIRMED}
    )

    assert filters.role == ROLE_AGENT
    assert filters.statuses == (AppointmentStatus.CONFIRMED,)
