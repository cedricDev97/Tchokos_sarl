"""Zones de livraison autorisées pour le pilote eKAKO V1.

Ne calcule aucun tarif et ne confirme aucun coût livreur.
"""

import unicodedata


PILOT_QUARTERS = (
    "Bastos", "Mvan", "Nlongkak", "Emana",
)


def _normalize(value):
    if not isinstance(value, str):
        return ""

    value = unicodedata.normalize("NFKD", value.strip())
    return "".join(
        char for char in value
        if not unicodedata.combining(char)
    ).casefold()


def check_delivery_zone(*, city, quarter):
    """Valide et renvoie les libellés canoniques."""

    if _normalize(city) != "yaounde":
        return {
            "eligible": False,
            "reason": "city_not_served",
            "city": None,
            "quarter": None,
        }

    found = next(
        (
            name for name in PILOT_QUARTERS
            if _normalize(quarter) == _normalize(name)
        ),
        None,
    )

    if found is None:
        return {
            "eligible": False,
            "reason": "quarter_requires_review",
            "city": "Yaounde",
            "quarter": None,
        }

    return {
        "eligible": True,
        "reason": "pilot_zone_supported",
        "city": "Yaounde",
        "quarter": found,
    }
