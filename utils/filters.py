"""
Filtros y limpieza de leads
"""
import re


def clean_phone(phone: str) -> str:
    """Normaliza número de teléfono."""
    if not phone:
        return ""
    digits = re.sub(r"\D", "", phone)
    return digits


def clean_email(email: str) -> str:
    """Valida y limpia email."""
    if not email:
        return ""
    email = email.strip().lower()
    pattern = r"^[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$"
    return email if re.match(pattern, email) else ""


def filter_leads(
    leads: list[dict],
    min_rating: float = None,
    industries: list[str] = None,
    locations: list[str] = None,
    has_email: bool = False,
    has_phone: bool = False,
    has_website: bool = False,
) -> list[dict]:
    """
    Filtra una lista de leads según criterios.

    Args:
        leads: Lista de dicts con datos de leads
        min_rating: Rating mínimo (ej. 4.0)
        industries: Lista de industrias a incluir (búsqueda parcial, case insensitive)
        locations: Lista de ubicaciones a incluir
        has_email: Si True, solo retorna leads con email
        has_phone: Si True, solo retorna leads con teléfono
        has_website: Si True, solo retorna leads con website
    """
    result = []

    for lead in leads:
        # Filtro por rating
        if min_rating is not None:
            rating = lead.get("rating")
            try:
                if rating and float(rating) < min_rating:
                    continue
            except (ValueError, TypeError):
                pass

        # Filtro por industria
        if industries:
            lead_industry = (lead.get("industry") or lead.get("category") or "").lower()
            if not any(ind.lower() in lead_industry for ind in industries):
                continue

        # Filtro por ubicación
        if locations:
            lead_loc = (lead.get("location") or lead.get("address") or "").lower()
            if not any(loc.lower() in lead_loc for loc in locations):
                continue

        # Filtro por campos requeridos
        if has_email and not clean_email(lead.get("email", "")):
            continue
        if has_phone and not clean_phone(lead.get("phone", "")):
            continue
        if has_website and not lead.get("website", "").strip():
            continue

        result.append(lead)

    return result


def enrich_lead(lead: dict) -> dict:
    """Limpia y normaliza los campos de un lead."""
    enriched = lead.copy()

    if "email" in enriched:
        enriched["email"] = clean_email(enriched["email"])
    if "phone" in enriched:
        enriched["phone"] = clean_phone(enriched["phone"])
    if "name" in enriched:
        enriched["name"] = enriched["name"].strip().title()

    return enriched
