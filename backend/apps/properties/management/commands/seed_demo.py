"""Siembra datos de demostración para que el frontend tenga qué mostrar.

Es idempotente: se puede correr varias veces y no duplica filas. Replica la
cartera del modo simulado del frontend (`frontend/src/services/mocks`) para que
la aplicación se vea igual con datos reales o simulados.

    uv run python manage.py seed_demo
"""

from datetime import time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.properties.models import (
    District,
    Property,
    PropertyImage,
    PropertySchedule,
    PropertyStatus,
    PropertyType,
    TransactionMode,
    Weekday,
)
from apps.users.models import Role, UserProfile

User = get_user_model()

DEFAULT_PASSWORD = "Housebroker2026."

AGENTS = [
    ("yohan.nato@housebroker.pe", "Yohan Nato", Role.AGENTE),
    ("agente@housebroker.pe", "Agente de Propiedades", Role.AGENTE),
]

ADMINS = [
    ("admin@housebroker.pe", "Administrador HouseBroker", Role.ADMINISTRADOR),
]

DISTRICTS = [
    ("150122", "Miraflores", "Lima"),
    ("150131", "San Isidro", "Lima"),
    ("150140", "Santiago de Surco", "Lima"),
    ("150104", "Barranco", "Lima"),
    ("150114", "La Molina", "Lima"),
    ("150130", "San Borja", "Lima"),
    ("150117", "La Victoria", "Lima"),
    ("150129", "San Miguel", "Lima"),
    ("150108", "Cieneguilla", "Lima"),
    ("150101", "Cercado de Lima", "Lima"),
    ("150103", "Ate", "Lima"),
    ("150119", "Lurín", "Lima"),
    ("150116", "Lince", "Lima"),
    ("150113", "Jesús María", "Lima"),
    ("150107", "Chosica", "Lima"),
    ("150110", "Comas", "Lima"),
    ("150120", "Magdalena del Mar", "Lima"),
    ("150142", "Villa El Salvador", "Lima"),
    ("150141", "Surquillo", "Lima"),
    ("150137", "Punta Hermosa", "Lima"),
    ("150115", "Los Olivos", "Lima"),
]

# (title, price, moneda, mode, address, tipo, distrito, área_total,
#  área_construida, dorm, baños, estac, negociable, destacado, mantenimiento,
#  is_active)
PROPERTIES = [
    ("Departamento amoblado en Miraflores", 150000, "PEN", TransactionMode.VENTA,
     "Av. Larco 456, Miraflores", PropertyType.DEPARTAMENTO, "Miraflores",
     85, 70, 3, 2, 1, True, True, None, True),
    ("Casa de playa en Punta Hermosa", 320000, "PEN", TransactionMode.VENTA,
     "Jr. Los Delfines 120, Punta Hermosa", PropertyType.CASA, "Punta Hermosa",
     180, 150, 4, 3, 2, False, False, 320, True),
    ("Oficina corporativa en San Isidro", 2350, "USD", TransactionMode.ALQUILER,
     "Av. Canaval y Moreyra 320, San Isidro", PropertyType.OFICINA, "San Isidro",
     220, 200, None, None, 4, None, False, None, True),
    ("Terreno agrícola en La Molina Alta", 95000, "PEN", TransactionMode.VENTA,
     "Camino Real km 2, La Molina", PropertyType.TERRENO, "La Molina",
     2500, None, None, None, 0, None, False, None, True),
    ("Departamento duplex en Barranco", 230000, "PEN", TransactionMode.VENTA,
     "Av. Pedro de Osma 210, Barranco", PropertyType.DEPARTAMENTO, "Barranco",
     120, 110, 4, 3, 0, True, False, 185, True),
    ("Casa multifamiliar en Los Olivos", 2020, "PEN", TransactionMode.ALQUILER,
     "Av. Universitaria 1450, Los Olivos", PropertyType.CASA, "Los Olivos",
     320, 280, 5, 4, 2, None, False, None, False),
    ("Local comercial en Gamarra", 410000, "PEN", TransactionMode.VENTA,
     "Av. Aviación 2310, La Victoria", PropertyType.OFICINA, "La Victoria",
     None, None, None, None, 0, None, False, None, True),
    ("Terreno urbano en San Juan de Lurigancho", 78000, "PEN", TransactionMode.VENTA,
     "Calle Los Huertos 350, SJL", PropertyType.TERRENO, "Cercado de Lima",
     None, None, None, None, 0, None, False, None, True),
    ("Penthouse con vista al mar en San Miguel", 560000, "USD", TransactionMode.VENTA,
     "Av. La Marina 890, San Miguel", PropertyType.DEPARTAMENTO, "San Miguel",
     None, None, None, None, 0, None, True, None, True),
    ("Casa campestre en Cieneguilla", 265000, "PEN", TransactionMode.VENTA,
     "Av. Nueva Toledo 45, Cieneguilla", PropertyType.CASA, "Cieneguilla",
     None, None, None, None, 0, None, False, None, True),
    ("Suite de oficina en el Centro de Lima", 3900, "PEN", TransactionMode.ALQUILER,
     "Jr. de la Unión 400, Cercado de Lima", PropertyType.OFICINA, "Cercado de Lima",
     None, None, None, None, 0, None, False, None, False),
    ("Terreno en zona industrial de Ate", 132000, "PEN", TransactionMode.VENTA,
     "Av. Los Pinos 900, Ate", PropertyType.TERRENO, "Ate",
     None, None, None, None, 0, None, False, None, True),
    ("Departamento minimalista en Surco", 205000, "PEN", TransactionMode.VENTA,
     "Av. Benavides 5010, Santiago de Surco", PropertyType.DEPARTAMENTO,
     "Santiago de Surco", None, None, None, None, 0, None, False, None, True),
    ("Casa con jardín en San Borja", 470000, "USD", TransactionMode.VENTA,
     "Av. San Luis 1200, San Borja", PropertyType.CASA, "San Borja",
     None, None, None, None, 0, None, True, None, True),
    ("Oficina de coworking en Miraflores", 4310, "PEN", TransactionMode.ALQUILER,
     "Calle Las Begonias 430, Miraflores", PropertyType.OFICINA, "Miraflores",
     None, None, None, None, 0, None, False, None, True),
    ("Terreno con proyecto en Lurín", 168000, "PEN", TransactionMode.VENTA,
     "Antigua Panamericana Sur km 28, Lurín", PropertyType.TERRENO, "Lurín",
     None, None, None, None, 0, None, False, None, True),
    ("Departamento para estudiante en Lince", 3450, "PEN", TransactionMode.ALQUILER,
     "Av. Petit Thouars 2385, Lince", PropertyType.DEPARTAMENTO, "Lince",
     None, None, None, None, 0, None, False, None, True),
    ("Casa en condominio de Chacarilla", 620000, "USD", TransactionMode.VENTA,
     "Calle Monterrey 380, Surco", PropertyType.CASA, "Santiago de Surco",
     None, None, None, None, 0, None, True, None, False),
    ("Consultorio médico en Jesús María", 2960, "PEN", TransactionMode.ALQUILER,
     "Av. Brasil 1050, Jesús María", PropertyType.OFICINA, "Jesús María",
     None, None, None, None, 0, None, False, None, True),
    ("Terreno en Chosica con vista", 85000, "PEN", TransactionMode.VENTA,
     "Carretera Central km 34, Chosica", PropertyType.TERRENO, "Chosica",
     None, None, None, None, 0, None, False, None, True),
    ("Departamento tipo estudio en Los Olivos", 3160, "PEN", TransactionMode.ALQUILER,
     "Av. Angélica Gamarra 800, Los Olivos", PropertyType.DEPARTAMENTO, "Los Olivos",
     None, None, None, None, 0, None, False, None, True),
    ("Casa de dos pisos en Comas", 240000, "PEN", TransactionMode.VENTA,
     "Av. Túpac Amaru 4390, Comas", PropertyType.CASA, "Comas",
     None, None, None, None, 0, None, False, None, True),
    ("Oficina administrativa en Magdalena", 2520, "PEN", TransactionMode.ALQUILER,
     "Jr. Salaverry 580, Magdalena del Mar", PropertyType.OFICINA, "Magdalena del Mar",
     None, None, None, None, 0, None, False, None, True),
    ("Terreno residencial en Villa El Salvador", 69000, "PEN", TransactionMode.VENTA,
     "Av. Pastor Sevilla 220, VES", PropertyType.TERRENO, "Villa El Salvador",
     None, None, None, None, 0, None, False, None, True),
    ("Departamento con pool en Surquillo", 2190, "PEN", TransactionMode.ALQUILER,
     "Av. Angamos Este 2410, Surquillo", PropertyType.DEPARTAMENTO, "Surquillo",
     None, None, None, None, 0, None, True, None, False),
]

WEEKDAY_SLOTS = {
    Weekday.LUNES: [(time(9, 0), time(12, 0)), (time(14, 0), time(18, 0))],
    Weekday.MARTES: [(time(9, 0), time(12, 0)), (time(14, 0), time(18, 0))],
    Weekday.MIERCOLES: [(time(9, 0), time(12, 0)), (time(14, 0), time(18, 0))],
    Weekday.JUEVES: [(time(9, 0), time(12, 0)), (time(14, 0), time(18, 0))],
    Weekday.VIERNES: [(time(9, 0), time(12, 0)), (time(14, 0), time(18, 0))],
    Weekday.SABADO: [(time(9, 0), time(13, 0))],
}

# Fotografías de demostración servidas desde `frontend/public/properties/demo`.
# La primera imagen de cada conjunto es la portada; el resto forma la galería.
IMAGE_SETS = {
    PropertyType.CASA: [
        "/properties/demo/casa1.jpg",
        "/properties/demo/casa2.jpg",
        "/properties/demo/casa3.jpg",
        "/properties/demo/casa4.jpg",
        "/properties/demo/casa5.jpg",
        "/properties/demo/casa6.jpg",
        "/properties/demo/casa7.jpg",
    ],
    PropertyType.DEPARTAMENTO: [
        "/properties/demo/depa1.jpg",
        "/properties/demo/depa2.jpg",
        "/properties/demo/depa3.jpg",
        "/properties/demo/depa4.jpg",
        "/properties/demo/depa5.jpg",
        "/properties/demo/depa6.jpg",
    ],
    PropertyType.OFICINA: [
        "/properties/demo/oficina1.jpg",
        "/properties/demo/oficina2.jpg",
        "/properties/demo/oficina3.jpg",
        "/properties/demo/oficina4.jpg",
        "/properties/demo/oficina5.jpg",
    ],
    PropertyType.TERRENO: [
        "/properties/demo/terreno1.jpg",
        "/properties/demo/terreno2.jpg",
        "/properties/demo/terreno3.jpg",
        "/properties/demo/terreno4.jpg",
    ],
}


class Command(BaseCommand):
    help = "Siembra usuarios, distritos, propiedades y agendas de demostración."

    def add_arguments(self, parser):
        parser.add_argument(
            "--password",
            default=DEFAULT_PASSWORD,
            help="Contraseña de los usuarios de demostración.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        password = options["password"]

        admin = self._ensure_user(ADMINS[0], password)
        agents = [self._ensure_user(entry, password) for entry in AGENTS]
        clients = [
            self._ensure_user(
                ("cliente@housebroker.pe", "Cliente Demo", Role.CLIENTE), password
            )
        ]
        agent = agents[0]

        districts = self._ensure_districts()
        created = 0

        for index, row in enumerate(PROPERTIES, start=1):
            (title, price, moneda, mode, address, ptype, district_name, area_total,
             area_built, bedrooms, bathrooms, parking, negotiable, featured,
             maintenance, is_active) = row

            code = f"HB-{index:04d}"
            status = (
                PropertyStatus.DISPONIBLE if is_active else PropertyStatus.SUSPENDIDO
            )

            prop, was_created = Property.objects.get_or_create(
                code=code,
                defaults={
                    "title": title,
                    "price": price,
                    "currency": moneda,
                    "mode": mode,
                    "property_type": ptype,
                    "address": address,
                    "district": districts[district_name],
                    "area_total": area_total,
                    "area_built": area_built,
                    "bedrooms": bedrooms,
                    "bathrooms": bathrooms,
                    "parking_spaces": parking,
                    "is_negotiable": negotiable,
                    "is_featured": featured,
                    "maintenance_fee": maintenance,
                    "is_active": is_active,
                    "status": status,
                    "agent": agent,
                    "created_by": admin,
                },
            )
            if was_created:
                created += 1
            # Se ejecutan también sobre propiedades ya sembradas para que una
            # base existente reciba las imágenes y agendas sin recrear filas.
            self._ensure_schedules(prop)
            self._ensure_images(prop, index)

        self._ensure_crm_and_ai_demo(clients[0], agent, admin)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed listo: {created} propiedades nuevas "
                f"({Property.objects.count()} en total), "
                f"{District.objects.count()} distritos, "
                f"{User.objects.count()} usuarios."
            )
        )
        emails = [entry[0] for entry in ADMINS + AGENTS] + [u.email for u in clients]
        self.stdout.write(
            f"Credenciales demo (contraseña '{password}'): " + ", ".join(emails)
        )

    def _ensure_user(self, entry, password):
        email, full_name, role = entry
        user, created = User.objects.get_or_create(
            username=email,
            defaults={
                "email": email,
                "first_name": full_name[:150],
                "is_staff": role == Role.ADMINISTRADOR,
                "is_superuser": role == Role.ADMINISTRADOR,
            },
        )
        if created:
            user.set_password(password)
            user.save(update_fields=["password"])
        profile = getattr(user, "profile", None)
        if profile is None:
            UserProfile.objects.create(user=user, full_name=full_name, role=role)
        else:
            profile.full_name = full_name
            profile.role = role
            profile.save(update_fields=["full_name", "role"])
        return user

    def _ensure_districts(self):
        result = {}
        for ubigeo, name, province in DISTRICTS:
            district, _ = District.objects.update_or_create(
                ubigeo=ubigeo,
                defaults={"name": name, "province": province, "department": "Lima"},
            )
            result[name] = district
        return result

    def _ensure_schedules(self, prop):
        for weekday, slots in WEEKDAY_SLOTS.items():
            for start, end in slots:
                PropertySchedule.objects.get_or_create(
                    property=prop,
                    weekday=weekday,
                    start_time=start,
                    defaults={"end_time": end},
                )

    def _ensure_images(self, prop, index):
        gallery = IMAGE_SETS[PropertyType(prop.property_type)]
        # La rotación evita que todas las tarjetas del catálogo compartan la
        # misma portada, aun cuando reutilicen el conjunto de fotos del tipo.
        offset = index % len(gallery)
        ordered = gallery[offset:] + gallery[:offset]

        has_cover = (
            PropertyImage.objects.filter(property=prop, is_cover=True)
            .exclude(storage_key=ordered[0])
            .exists()
        )
        for order, storage_key in enumerate(ordered):
            PropertyImage.objects.get_or_create(
                property=prop,
                storage_key=storage_key,
                defaults={
                    "sort_order": order,
                    "is_cover": order == 0 and not has_cover,
                    "alt_text": f"{prop.title} — imagen {order + 1}",
                },
            )

    def _ensure_crm_and_ai_demo(self, client, agent, admin):
        from apps.appointments.models import Appointment, AppointmentSource, AppointmentStatus
        from apps.assistant.models import AIProvider, AIRecommendation, AISession
        from apps.clients.models import ClientNote, ClientProfile
        from apps.conversations.models import Conversation, ConversationStatus, Message, SenderType
        from apps.notifications.models import Notification, NotificationType

        ClientProfile.objects.get_or_create(
            user=client,
            defaults={
                "preferred_district": "Miraflores",
                "budget_min": 120000,
                "budget_max": 280000,
                "budget_currency": "PEN",
                "interest_level": 4,
                "preferences": {
                    "operacion": "VENTA",
                    "tipo_propiedad": "DEPARTAMENTO",
                    "distrito": "Miraflores",
                    "lead_stage": "VISITA_AGENDADA",
                },
            },
        )

        first_prop = Property.objects.filter(is_active=True).order_by("code").first()
        if first_prop and not Appointment.objects.filter(client=client).exists():
            now_lima = timezone.now().astimezone(ZoneInfo("America/Lima"))
            next_day = (now_lima + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
            while next_day.weekday() == 6:
                next_day += timedelta(days=1)
            Appointment.objects.create(
                property=first_prop,
                client=client,
                agent=agent,
                scheduled_at=next_day,
                duration_minutes=45,
                status=AppointmentStatus.CONFIRMED,
                source=AppointmentSource.AI_CHAT,
            )

        if not ClientNote.objects.filter(client=client).exists():
            ClientNote.objects.create(
                client=client,
                author=agent,
                body="Cliente interesado en departamentos de 3 dormitorios en Miraflores; solicitó visita guiada.",
                interest_level=4,
            )

        if first_prop and not Conversation.objects.filter(client=client).exists():
            conv = Conversation.objects.create(
                client=client,
                agent=agent,
                property=first_prop,
                status=ConversationStatus.BOT_ACTIVE,
            )
            Message.objects.create(
                conversation=conv,
                sender=client,
                sender_type=SenderType.CLIENT,
                content="Hola, busco un departamento en Miraflores con 3 dormitorios.",
                delivered_at=timezone.now(),
            )
            Message.objects.create(
                conversation=conv,
                sender=None,
                sender_type=SenderType.BOT,
                content=f"Encontré {first_prop.title} en Miraflores con alta coincidencia para tus preferencias.",
                delivered_at=timezone.now(),
            )
            session = AISession.objects.create(
                conversation=conv,
                client=client,
                provider=AIProvider.FALLBACK,
                preferences={"distrito": "Miraflores", "operacion": "VENTA"},
                turns_count=1,
            )
            AIRecommendation.objects.create(
                ai_session=session,
                property=first_prop,
                position=1,
                rules_score=92.0,
                final_score=92.0,
                reasons=["Ubicado en Miraflores", "Dentro de tu presupuesto"],
                explanation="Ubicado en Miraflores · Dentro de tu presupuesto",
            )

        if not Notification.objects.filter(user=client).exists():
            Notification.objects.create(
                user=client,
                type=NotificationType.APPOINTMENT_CONFIRMED,
                subject="Bienvenido a HouseBroker Perú",
                body="Tu cuenta demo está lista para explorar propiedades, chatear con el Concierge IA y agendar visitas.",
            )
        if not Notification.objects.filter(user=admin).exists():
            Notification.objects.create(
                user=admin,
                type=NotificationType.NEW_LEAD,
                subject="Sistema listo para operación",
                body="Panel administrativo, auditoría IA y reportes conectados a la base de datos.",
            )
