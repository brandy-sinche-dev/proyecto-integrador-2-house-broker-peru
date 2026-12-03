"""Patrón Adapter para Inteligencia Artificial: `AIService` y `GeminiAdapter`."""

from __future__ import annotations

import json
import logging
import re
import time
from dataclasses import dataclass, field
from typing import Protocol

from django.conf import settings

logger = logging.getLogger(__name__)

KNOWN_DISTRICTS = [
    "Miraflores",
    "San Isidro",
    "Santiago de Surco",
    "Surco",
    "Barranco",
    "La Molina",
    "San Borja",
    "La Victoria",
    "San Miguel",
    "Cieneguilla",
    "Cercado de Lima",
    "Ate",
    "Lurín",
    "Lince",
    "Jesús María",
    "Chosica",
    "Comas",
    "Magdalena del Mar",
    "Villa El Salvador",
    "Surquillo",
    "Punta Hermosa",
    "Los Olivos",
]


@dataclass
class AIUsageStats:
    provider: str = "FALLBACK"
    is_fallback: bool = True
    latency_ms: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    fallback_reason: str | None = None


@dataclass
class AIReplyResult:
    reply: str
    usage: AIUsageStats = field(default_factory=AIUsageStats)


class AIService(Protocol):
    """Abstracción definida en `docs/02_Arquitectura.md` §4.5."""

    def extract_preferences(self, message: str, context: dict) -> dict: ...

    def score_candidates(self, preferences: dict, properties: list[dict]) -> tuple[list[dict], AIUsageStats]: ...

    def generate_reply(self, context: dict) -> AIReplyResult: ...

    def summarize_for_agent(self, conversation: list[dict], preferences: dict | None = None) -> str: ...


def _strip_accents(value: str) -> str:
    replacements = str.maketrans("áéíóúüñÁÉÍÓÚÜÑ", "aeiouunAEIOUUN")
    return value.translate(replacements)


def extract_preferences_heuristically(message: str, existing: dict | None = None) -> dict:
    """Extractor determinístico en español para preferencias inmobiliarias."""
    prefs = dict(existing or {})
    norm = _strip_accents(message.lower())

    if any(word in norm for word in ("alquil", "renta", "mensual", "arriendo")):
        prefs["operacion"] = "ALQUILER"
    elif any(word in norm for word in ("compr", "venta", "adquir", "invert")):
        prefs["operacion"] = "VENTA"

    if any(word in norm for word in ("depa", "departamento", "flat", "penthouse", "duplex")):
        prefs["tipo_propiedad"] = "DEPARTAMENTO"
    elif "casa" in norm:
        prefs["tipo_propiedad"] = "CASA"
    elif any(word in norm for word in ("oficina", "local", "consultorio", "coworking")):
        prefs["tipo_propiedad"] = "OFICINA"
    elif any(word in norm for word in ("terreno", "lote")):
        prefs["tipo_propiedad"] = "TERRENO"

    for district in KNOWN_DISTRICTS:
        if _strip_accents(district.lower()) in norm:
            prefs["distrito"] = "Santiago de Surco" if district == "Surco" else district
            break

    # Presupuesto en S/ o USD o miles (ej. 250000, 250k, 250 mil)
    money_match = re.search(
        r"(?:presupuesto|hasta|maximo|máximo|s/|usd|\$)?\s*(\d{2,3}(?:[.,]\d{3})+|\d+(?:\.\d+)?)\s*(k|mil)?",
        norm,
    )
    if money_match and any(
        kw in norm for kw in ("s/", "$", "usd", "sol", "dolar", "presupuesto", "hasta", "mil", "k")
    ):
        raw_num = money_match.group(1).replace(",", "")
        try:
            amount = float(raw_num)
            if money_match.group(2) in ("k", "mil") and amount < 5000:
                amount *= 1000
            if amount >= 500:
                prefs["presupuesto_maximo"] = amount
                if "usd" in norm or "$" in norm or "dolar" in norm:
                    prefs["moneda"] = "USD"
                elif "s/" in norm or "sol" in norm:
                    prefs["moneda"] = "PEN"
        except ValueError:
            pass

    bed_match = re.search(r"(\d+)\s*(?:habitacion|dormitorio|cuarto|hab)", norm)
    if bed_match:
        prefs["habitaciones"] = int(bed_match.group(1))

    bath_match = re.search(r"(\d+)\s*(?:bano)", norm)
    if bath_match:
        prefs["banos"] = int(bath_match.group(1))

    if any(w in norm for w in ("cochera", "estacionamiento", "garaje", "parking")):
        prefs["cochera"] = True
    if any(w in norm for w in ("mascota", "perro", "gato", "pet")):
        prefs["acepta_mascotas"] = True

    desired = set(prefs.get("caracteristicas_deseadas") or [])
    for feature in ("piscina", "terraza", "jardin", "ascensor", "seguridad", "amoblado", "vista al mar"):
        if feature in norm:
            desired.add(feature)
    if desired:
        prefs["caracteristicas_deseadas"] = sorted(desired)

    return prefs


class FallbackAIService:
    """Implementación local determinística cuando Gemini no está configurado o falla."""

    def extract_preferences(self, message: str, context: dict) -> dict:
        return extract_preferences_heuristically(message, context.get("preferences"))

    def score_candidates(self, preferences: dict, properties: list[dict]) -> tuple[list[dict], AIUsageStats]:
        scored = [
            {
                "property_id": str(prop["id"]),
                "llm_score": prop.get("rules_score", 50.0),
                "explanation": prop.get("rule_explanation", "Coincide con tus criterios de búsqueda."),
            }
            for prop in properties
        ]
        return scored, AIUsageStats(provider="FALLBACK", is_fallback=True, fallback_reason="local_rules")

    def generate_reply(self, context: dict) -> AIReplyResult:
        recs = context.get("recommendations") or []
        prefs = context.get("preferences") or {}
        if recs:
            top = recs[0]
            msg = (
                f"Encontré {len(recs)} propiedades reales que se ajustan a tu búsqueda"
                f"{' en ' + prefs['distrito'] if prefs.get('distrito') else ''}. "
                f"La mejor coincidencia es **{top['title']}** ({top['match_score']}% Match AI). "
                "Puedes revisar sus detalles, agendar una visita o solicitar hablar con un asesor humano."
            )
        else:
            msg = (
                "No encontré propiedades disponibles que cumplan exactamente todos esos filtros en este momento. "
                "¿Te gustaría ajustar el distrito o presupuesto, o prefieres que te conecte con un asesor humano?"
            )
        return AIReplyResult(reply=msg, usage=AIUsageStats(provider="FALLBACK", is_fallback=True))

    def summarize_for_agent(self, conversation: list[dict], preferences: dict | None = None) -> str:
        prefs = preferences or {}
        parts = []
        if prefs.get("operacion"):
            parts.append(f"Operación: {prefs['operacion']}")
        if prefs.get("tipo_propiedad"):
            parts.append(f"Tipo: {prefs['tipo_propiedad']}")
        if prefs.get("distrito"):
            parts.append(f"Distrito: {prefs['distrito']}")
        if prefs.get("presupuesto_maximo"):
            parts.append(f"Presupuesto máx: {prefs.get('moneda', 'PEN')} {prefs['presupuesto_maximo']:,.0f}")
        if prefs.get("habitaciones"):
            parts.append(f"Dormitorios: {prefs['habitaciones']}+")
        last_client = next(
            (m.get("content", "") for m in reversed(conversation) if m.get("sender_type") == "CLIENT"),
            "",
        )
        pref_text = " | ".join(parts) if parts else "Sin filtros estructurados aún"
        return f"Resumen IA — {pref_text}. Último mensaje del cliente: {last_client[:180]}"


class GeminiAdapter:
    """Adapter concreto hacia Google Gemini (`google-genai`), con degradación segura."""

    def __init__(self, api_key: str, model_name: str):
        self.api_key = api_key
        self.model_name = model_name
        self._fallback = FallbackAIService()

    def _client(self):
        from google import genai

        return genai.Client(api_key=self.api_key)

    def extract_preferences(self, message: str, context: dict) -> dict:
        base = extract_preferences_heuristically(message, context.get("preferences"))
        try:
            client = self._client()
            prompt = (
                "Extrae preferencias inmobiliarias en Perú como JSON estricto con claves opcionales: "
                "operacion (VENTA|ALQUILER), tipo_propiedad (DEPARTAMENTO|CASA|OFICINA|TERRENO), "
                "distrito, presupuesto_maximo (numero), moneda (PEN|USD), habitaciones (entero), "
                "cochera (bool), acepta_mascotas (bool). Mensaje: "
                f"{message!r}. Contexto previo: {json.dumps(base, ensure_ascii=False)}"
            )
            resp = client.models.generate_content(model=self.model_name, contents=prompt)
            text = (getattr(resp, "text", "") or "").strip()
            match = re.search(r"\{.*\}", text, re.S)
            if match:
                parsed = json.loads(match.group(0))
                if isinstance(parsed, dict):
                    for k, v in parsed.items():
                        if v is not None and v != "":
                            base[k] = v
        except Exception as exc:
            logger.warning("Gemini extract_preferences fallback: %s", exc)
        return base

    def score_candidates(self, preferences: dict, properties: list[dict]) -> tuple[list[dict], AIUsageStats]:
        if not properties:
            return [], AIUsageStats(provider="GEMINI", is_fallback=False)
        t0 = time.monotonic()
        try:
            client = self._client()
            compact = [
                {
                    "id": str(p["id"]),
                    "title": p["title"],
                    "district": p.get("district"),
                    "price": p["price"],
                    "currency": p["currency"],
                    "mode": p["mode"],
                    "type": p["property_type"],
                    "bedrooms": p.get("bedrooms"),
                }
                for p in properties[:10]
            ]
            prompt = (
                "Evalúa afinidad semántica (0 a 100) SOLO para estos inmuebles reales. "
                "Responde SOLO un arreglo JSON de objetos {\"property_id\": str, \"llm_score\": number, \"explanation\": str}. "
                f"Preferencias: {json.dumps(preferences, ensure_ascii=False)}. "
                f"Candidatos: {json.dumps(compact, ensure_ascii=False)}"
            )
            resp = client.models.generate_content(model=self.model_name, contents=prompt)
            elapsed = int((time.monotonic() - t0) * 1000)
            usage_meta = getattr(resp, "usage_metadata", None)
            p_tok = int(getattr(usage_meta, "prompt_token_count", 0) or 0)
            c_tok = int(getattr(usage_meta, "candidates_token_count", 0) or 0)
            text = (getattr(resp, "text", "") or "").strip()
            match = re.search(r"\[.*\]", text, re.S)
            if match:
                items = json.loads(match.group(0))
                if isinstance(items, list):
                    return items, AIUsageStats(
                        provider="GEMINI",
                        is_fallback=False,
                        latency_ms=elapsed,
                        prompt_tokens=p_tok,
                        completion_tokens=c_tok,
                    )
        except Exception as exc:
            logger.warning("Gemini score_candidates fallback: %s", exc)
            _, fb_stats = self._fallback.score_candidates(preferences, properties)
            fb_stats.latency_ms = int((time.monotonic() - t0) * 1000)
            fb_stats.fallback_reason = str(exc)[:200]
            return self._fallback.score_candidates(preferences, properties)[0], fb_stats

        return self._fallback.score_candidates(preferences, properties)

    def generate_reply(self, context: dict) -> AIReplyResult:
        t0 = time.monotonic()
        recs = context.get("recommendations") or []
        message = context.get("message", "")
        prefs = context.get("preferences") or {}
        try:
            client = self._client()
            rec_summary = [
                {
                    "title": r["title"],
                    "district": r.get("district"),
                    "price": r["price"],
                    "currency": r["currency"],
                    "match_score": r["match_score"],
                }
                for r in recs
            ]
            prompt = (
                "Eres el asistente inmobiliario virtual de HouseBroker Perú (24/7). "
                "NUNCA inventes propiedades, precios ni disponibilidad; solo comenta las propiedades reales listadas abajo. "
                "Si no hay coincidencias, dilo honestamente y ofrece ajustar filtros o derivar a un asesor humano. "
                f"Mensaje cliente: {message!r}. Preferencias: {json.dumps(prefs, ensure_ascii=False)}. "
                f"Propiedades reales recomendadas: {json.dumps(rec_summary, ensure_ascii=False)}. "
                "Responde breve, cordial y en español."
            )
            resp = client.models.generate_content(model=self.model_name, contents=prompt)
            elapsed = int((time.monotonic() - t0) * 1000)
            usage_meta = getattr(resp, "usage_metadata", None)
            p_tok = int(getattr(usage_meta, "prompt_token_count", 0) or 0)
            c_tok = int(getattr(usage_meta, "candidates_token_count", 0) or 0)
            text = (getattr(resp, "text", "") or "").strip()
            if text:
                return AIReplyResult(
                    reply=text,
                    usage=AIUsageStats(
                        provider="GEMINI",
                        is_fallback=False,
                        latency_ms=elapsed,
                        prompt_tokens=p_tok,
                        completion_tokens=c_tok,
                    ),
                )
        except Exception as exc:
            logger.warning("Gemini generate_reply fallback: %s", exc)
            fb = self._fallback.generate_reply(context)
            fb.usage.latency_ms = int((time.monotonic() - t0) * 1000)
            fb.usage.fallback_reason = str(exc)[:200]
            return fb
        return self._fallback.generate_reply(context)

    def summarize_for_agent(self, conversation: list[dict], preferences: dict | None = None) -> str:
        return self._fallback.summarize_for_agent(conversation, preferences)


def get_ai_service() -> AIService:
    api_key = getattr(settings, "GEMINI_API_KEY", "") or ""
    model_name = getattr(settings, "GEMINI_MODEL", "gemini-3.1-flash-lite")
    if api_key.strip():
        return GeminiAdapter(api_key=api_key.strip(), model_name=model_name)
    return FallbackAIService()
