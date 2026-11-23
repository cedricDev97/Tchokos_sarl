"""Diagnostic interne de marge eKAKO V1.

Lecture seule. Ne constitue ni une validation du prix
livreur ni une autorisation commerciale.
"""


def assess_commercial_margin(
    *,
    finance,
    minimum_margin_fcfa=2500,
):
    if (
        type(minimum_margin_fcfa) is not int
        or minimum_margin_fcfa < 0
    ):
        raise ValueError("Seuil de marge invalide.")

    def result(decision, margin=None, missing=()):
        return {
            "decision": decision,
            "margin_fcfa": margin,
            "minimum_margin_fcfa": minimum_margin_fcfa,
            "missing_fields": list(missing),
            "commercial_authorized": False,
            "free_delivery_eligible": False,
            "costs_verified_externally": False,
        }

    if not isinstance(finance, dict):
        return result("missing_data", missing=["finance"])

    missing = []

    if finance.get("supplier_cost_complete") is not True:
        missing.append("supplier_cost")

    if finance.get("costs_complete") is not True:
        missing.append("variable_costs")

    amounts = {
        "subtotal": finance.get("subtotal"),
        "shipping_revenue": finance.get("shipping_revenue"),
        "order_total": finance.get("order_total"),
        "supplier_cost": finance.get("supplier_cost"),
    }

    costs = finance.get("costs")
    if not isinstance(costs, dict):
        costs = {}

    for field in ("courier_cost", "payment_fee", "other_cost"):
        amounts[field] = costs.get(field)

    for field, value in amounts.items():
        if type(value) is not int or value < 0:
            missing.append(field)

    missing = list(dict.fromkeys(missing))
    if missing:
        return result("missing_data", missing=missing)

    if (
        amounts["order_total"]
        != amounts["subtotal"] + amounts["shipping_revenue"]
    ):
        return result(
            "inconsistent_amounts",
            missing=["order_total"],
        )

    if amounts["supplier_cost"] <= 0:
        return result(
            "missing_data",
            missing=["supplier_cost"],
        )

    margin = (
        amounts["order_total"]
        - amounts["supplier_cost"]
        - amounts["courier_cost"]
        - amounts["payment_fee"]
        - amounts["other_cost"]
    )

    reported_margin = finance.get("margin_contribution")

    if (
        type(reported_margin) is not int
        or reported_margin != margin
    ):
        return result(
            "inconsistent_amounts",
            missing=["margin_contribution"],
        )

    if margin < minimum_margin_fcfa:
        return result("insufficient_margin", margin=margin)

    return result("estimated_margin_sufficient", margin=margin)
