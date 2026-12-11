from __future__ import annotations

from django.conf import settings


def brand(request):
    """Context processor con datos de identidad.

    Incluye siempre `site_name`: `{{ x|default:site_name }}` eleva
    VariableDoesNotExist si la clave falta (AGENTS.md regla 10).
    """
    return {
        "site_name": getattr(settings, "SITE_NAME", "NAIRA License"),
        "service_domain": getattr(settings, "SERVICE_DOMAIN", ""),
        "company_legal_name": getattr(settings, "COMPANY_LEGAL_NAME", ""),
        "company_contact_email": getattr(settings, "COMPANY_CONTACT_EMAIL", ""),
    }
