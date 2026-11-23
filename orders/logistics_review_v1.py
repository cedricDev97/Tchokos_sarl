"""Recevabilité d'un devis logistique eKAKO V1.

Contrôle purement consultatif. Aucune approbation,
aucune écriture en base et aucun déclenchement du checkout.
"""


def assess_logistics_review(*, quote, integrity):
    def result(decision, reason):
        return {
            "decision": decision,
            "reason": reason,
            "ready_for_human_review": (
                decision == "pending_human_review"
            ),
            "courier_cost_confirmed": False,
            "commercial_authorized": False,
            "free_delivery_eligible": False,
        }

    if not isinstance(quote, dict):
        return result("refused", "invalid_quote")

    if quote.get("ready_for_review") is not True:
        return result("refused", "quote_not_ready")

    if quote.get("reason") != "pending_authorized_review":
        return result("refused", "invalid_quote_status")

    order_no = quote.get("order_no")
    if not isinstance(order_no, str) or not order_no.strip():
        return result("refused", "invalid_order")

    if (
        type(quote.get("quoted_cost_fcfa")) is not int
        or quote["quoted_cost_fcfa"] <= 0
    ):
        return result("refused", "invalid_cost")

    if (
        type(quote.get("pickup_count")) is not int
        or quote["pickup_count"] < 1
        or type(quote.get("weight_grams")) is not int
        or quote["weight_grams"] <= 0
    ):
        return result("refused", "invalid_logistics")

    from decimal import Decimal, InvalidOperation

    distance_value = quote.get("distance_km")

    if (
        isinstance(distance_value, bool)
        or not isinstance(
            distance_value, (str, int, float, Decimal)
        )
    ):
        return result("refused", "invalid_distance")

    try:
        distance = Decimal(str(distance_value))
    except (InvalidOperation, ValueError, TypeError):
        return result("refused", "invalid_distance")

    if not distance.is_finite() or distance <= 0:
        return result("refused", "invalid_distance")

    if not isinstance(integrity, dict):
        return result("refused", "missing_integrity_check")

    if (
        integrity.get("valid") is not True
        or integrity.get("reason") != "order_unchanged"
    ):
        return result("refused", "order_integrity_failed")

    return result(
        "pending_human_review",
        "courier_confirmation_and_approval_required",
    )
