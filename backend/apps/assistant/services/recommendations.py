"""Motor híbrido de recomendación inmobiliaria (HU-AI-03, `docs/02_Arquitectura.md` §6.4)."""

from __future__ import annotations

from apps.assistant.models import AIAuditEvent, AIEventType, AIRecommendation, AISession
from apps.properties.models import Property, PropertyStatus

from .ai_adapter import AIService, AIUsageStats, get_ai_service

USD_TO_PEN = 3.75


def _price_in_currency(price: float, prop_currency: str, target_currency: str) -> float:
    if prop_currency == target_currency:
        return price
    if prop_currency == "USD" and target_currency == "PEN":
        return price * USD_TO_PEN
    if prop_currency == "PEN" and target_currency == "USD":
        return price / USD_TO_PEN
    return price


def compute_rules_score(preferences: dict, prop: Property) -> tuple[float, list[str]]:
    """Puntaje objetivo (0–100) según pesos de `docs/02_Arquitectura.md` §6.4."""
    score = 0.0
    reasons: list[str] = []

    # 1. Presupuesto (30%)
    budget_max = preferences.get("presupuesto_maximo")
    budget_min = preferences.get("presupuesto_minimo")
    target_currency = preferences.get("moneda", "PEN")
    if budget_max or budget_min:
        p_val = _price_in_currency(float(prop.price), prop.currency, target_currency)
        b_max = float(budget_max) if budget_max else None
        b_min = float(budget_min) if budget_min else 0.0
        if b_max is not None:
            if b_min <= p_val <= b_max:
                score += 30.0
                reasons.append("Dentro de tu presupuesto")
            elif p_val <= b_max * 1.15:
                score += 18.0
                reasons.append("Cercano a tu presupuesto")
        elif p_val >= b_min:
            score += 24.0
    else:
        score += 20.0

    # 2. Distrito (25%)
    pref_district = (preferences.get("distrito") or "").strip().lower()
    prop_district = (prop.district.name if prop.district_id else "").lower()
    if pref_district:
        if pref_district in prop_district or prop_district in pref_district:
            score += 25.0
            reasons.append(f"Ubicado en {prop.district.name}")
    else:
        score += 15.0

    # 3. Tipo de propiedad (15%)
    pref_type = (preferences.get("tipo_propiedad") or "").upper()
    if pref_type:
        if prop.property_type == pref_type:
            score += 15.0
            reasons.append(f"Tipo {prop.get_property_type_display()}")
    else:
        score += 10.0

    # 4. Dormitorios y baños (15%)
    req_beds = preferences.get("habitaciones")
    req_baths = preferences.get("banos")
    bed_score = 0.0
    if req_beds:
        if (prop.bedrooms or 0) >= int(req_beds):
            bed_score += 10.0
            reasons.append(f"{prop.bedrooms} dormitorios")
    else:
        bed_score += 7.5
    if req_baths:
        if (prop.bathrooms or 0) >= int(req_baths):
            bed_score += 5.0
    else:
        bed_score += 5.0
    score += bed_score

    # 5. Cochera / Mascotas (10%)
    gp_score = 0.0
    if preferences.get("cochera"):
        if (prop.parking_spaces or 0) > 0:
            gp_score += 5.0
            reasons.append("Incluye cochera")
    else:
        gp_score += 3.5
    if preferences.get("acepta_mascotas"):
        if prop.accepts_pets:
            gp_score += 5.0
            reasons.append("Acepta mascotas")
    else:
        gp_score += 3.5
    score += gp_score

    # 6. Características extra (5%)
    desired = [str(f).lower() for f in (preferences.get("caracteristicas_deseadas") or [])]
    if desired:
        haystack = f"{prop.title} {prop.description} {prop.features}".lower()
        hits = sum(1 for item in desired if item in haystack)
        if hits:
            score += min(5.0, 5.0 * (hits / len(desired)))
            reasons.append("Características solicitadas")
    else:
        score += 3.0

    if not reasons:
        reasons.append("Propiedad activa disponible")

    return round(min(100.0, score), 1), reasons


def _serialize_property_candidate(prop: Property, rules_score: float, reasons: list[str]) -> dict:
    cover = next((img for img in prop.images.all() if img.is_cover), None) or prop.images.first()
    image_url = cover.url if cover else None
    return {
        "id": str(prop.id),
        "title": prop.title,
        "price": float(prop.price),
        "currency": prop.currency,
        "mode": prop.mode,
        "property_type": prop.property_type,
        "district": prop.district.name if prop.district_id else None,
        "address": prop.address,
        "bedrooms": prop.bedrooms,
        "bathrooms": prop.bathrooms,
        "parking_spaces": prop.parking_spaces,
        "area_total": float(prop.area_total) if prop.area_total is not None else None,
        "image_url": image_url,
        "rules_score": rules_score,
        "reasons": reasons,
        "rule_explanation": " · ".join(reasons),
    }


def generate_hybrid_recommendations(
    *,
    preferences: dict,
    ai_service: AIService | None = None,
    ai_session: AISession | None = None,
    user=None,
    limit: int = 3,
) -> tuple[list[dict], AIUsageStats]:
    """Pipeline híbrido: SQL real -> score reglas -> LLM sobre candidatos -> ranking 70/30."""
    service = ai_service or get_ai_service()

    qs = (
        Property.objects.filter(is_active=True, status=PropertyStatus.DISPONIBLE)
        .select_related("district", "agent")
        .prefetch_related("images")
    )
    operacion = (preferences.get("operacion") or "").upper()
    if operacion in ("VENTA", "ALQUILER"):
        qs = qs.filter(mode=operacion)

    candidates = list(qs[:40])
    if not candidates:
        return [], AIUsageStats(provider="FALLBACK", is_fallback=False)

    scored_pool: list[tuple[Property, float, list[str]]] = []
    for prop in candidates:
        r_score, reasons = compute_rules_score(preferences, prop)
        scored_pool.append((prop, r_score, reasons))

    scored_pool.sort(key=lambda row: row[1], reverse=True)
    top_pool = scored_pool[:8]
    candidate_dicts = [_serialize_property_candidate(p, r, rsn) for p, r, rsn in top_pool]
    valid_ids = {item["id"]: item for item in candidate_dicts}
    prop_by_id = {str(p.id): p for p, _, _ in top_pool}

    llm_items, usage = service.score_candidates(preferences, candidate_dicts)

    llm_map: dict[str, tuple[float, str]] = {}
    was_hallucinated = False
    for item in llm_items:
        pid = str(item.get("property_id", ""))
        if pid not in valid_ids:
            was_hallucinated = True
            continue
        try:
            l_score = max(0.0, min(100.0, float(item.get("llm_score", valid_ids[pid]["rules_score"]))))
        except (TypeError, ValueError):
            l_score = valid_ids[pid]["rules_score"]
        llm_map[pid] = (l_score, str(item.get("explanation") or valid_ids[pid]["rule_explanation"]))

    final_results: list[dict] = []
    for cand in candidate_dicts:
        pid = cand["id"]
        r_score = cand["rules_score"]
        if pid in llm_map and not usage.is_fallback:
            l_score, explanation = llm_map[pid]
            final_score = round((r_score * 0.70) + (l_score * 0.30), 1)
        else:
            l_score = None
            explanation = cand["rule_explanation"]
            final_score = round(r_score, 1)

        final_results.append(
            {
                **{k: v for k, v in cand.items() if k != "rule_explanation"},
                "llm_score": l_score,
                "match_score": round(final_score),
                "final_score": final_score,
                "explanation": explanation,
            }
        )

    final_results.sort(key=lambda item: item["final_score"], reverse=True)
    selected = final_results[: max(1, min(limit, 3))]

    if ai_session is not None:
        AIRecommendation.objects.filter(ai_session=ai_session).delete()
        for idx, item in enumerate(selected, start=1):
            rec = AIRecommendation.objects.create(
                ai_session=ai_session,
                property=prop_by_id[item["id"]],
                position=idx,
                rules_score=item["rules_score"],
                llm_score=item["llm_score"],
                final_score=item["final_score"],
                reasons=item["reasons"],
                explanation=item["explanation"],
            )
            item["recommendation_id"] = str(rec.id)

        AIAuditEvent.objects.create(
            ai_session=ai_session,
            user=user if user and getattr(user, "is_authenticated", False) else None,
            event_type=AIEventType.ERROR if usage.is_fallback and usage.fallback_reason not in (None, "local_rules") else AIEventType.SCORED,
            provider=usage.provider,
            is_fallback=usage.is_fallback,
            was_hallucinated=was_hallucinated,
            latency_ms=usage.latency_ms,
            prompt_tokens=usage.prompt_tokens,
            completion_tokens=usage.completion_tokens,
            payload_redacted={"preferences": preferences, "returned_ids": [r["id"] for r in selected]},
        )

    return selected, usage
