"""Préparation d'un devis logistique eKAKO.

Aucune approbation, écriture en base ou gratuité automatique.
"""

from decimal import Decimal, InvalidOperation


def prepare_logistics_quote(
    *,
    economics,
    distance_km,
    pickup_count,
    weight_grams,
    quoted_cost_fcfa,
):
    """Vérifie un devis proposé pour une commande donnée."""

    def refused(reason):
        return {
            "ready_for_review": False,
            "reason": reason,
            "free_delivery_eligible": False,
        }

    if (
        not isinstance(economics, dict)
        or economics.get("data_ready") is not True
    ):
        return refused("incomplete_order_data")

    if (
        type(pickup_count) is not int
        or pickup_count < 1
        or pickup_count != economics.get("supplier_count")
    ):
        return refused("pickup_count_mismatch")

    if (
        type(weight_grams) is not int
        or weight_grams <= 0
        or weight_grams != economics.get("weight_grams")
    ):
        return refused("weight_mismatch")

    if (
        type(quoted_cost_fcfa) is not int
        or quoted_cost_fcfa <= 0
    ):
        return refused("invalid_quoted_cost")

    if (
        not isinstance(economics.get("order_no"), str)
        or not economics["order_no"].strip()
    ):
        return refused("invalid_order")

    if type(distance_km) not in (int, float, str, Decimal):
        return refused("invalid_distance")

    try:
        distance = Decimal(str(distance_km))
    except (InvalidOperation, TypeError, ValueError):
        return refused("invalid_distance")

    if not distance.is_finite() or distance <= 0:
        return refused("invalid_distance")

    return {
        "ready_for_review": True,
        "reason": "pending_authorized_review",
        "order_no": economics["order_no"],
        "distance_km": str(distance),
        "pickup_count": pickup_count,
        "weight_grams": weight_grams,
        "quoted_cost_fcfa": quoted_cost_fcfa,
        "free_delivery_eligible": False,
    }
