"""Décision interne d'éligibilité à la livraison gratuite."""

from orders.delivery_profitability import evaluate_delivery_profitability


REQUIRED_FIELDS = (
    "product_revenue_fcfa",
    "supplier_cost_fcfa",
    "distance_km",
    "weight_grams",
    "pickup_count",
    "payment_fee_fcfa",
    "other_cost_fcfa",
)


def check_free_delivery(*, tariff_approved=False, **data):
    """Refuse la gratuité lorsque les conditions ne sont pas réunies."""

    if type(tariff_approved) is not bool:
        raise ValueError("Statut de validation tarifaire invalide.")

    missing = [
        field for field in REQUIRED_FIELDS
        if field not in data or data[field] is None
    ]

    if missing:
        return {
            "eligible": False,
            "reason": "missing_data",
            "missing_fields": missing,
        }

    if not tariff_approved:
        return {
            "eligible": False,
            "reason": "tariff_not_approved",
            "missing_fields": [],
        }

    result = evaluate_delivery_profitability(**data)

    if result["quote_required"]:
        return {
            "eligible": False,
            "reason": "quote_required",
            "missing_fields": [],
        }

    if not result["free_delivery_eligible"]:
        return {
            "eligible": False,
            "reason": "insufficient_margin",
            "missing_fields": [],
            "estimated_margin_fcfa": result[
                "margin_with_free_delivery_fcfa"
            ],
        }

    return {
        "eligible": True,
        "reason": "approved",
        "missing_fields": [],
        "estimated_margin_fcfa": result[
            "margin_with_free_delivery_fcfa"
        ],
    }
