"""Diagnostic économique eKAKO — lecture seule.

Ne calcule pas de tarif définitif et n'autorise
jamais la livraison gratuite.
"""

from orders.order_logistics import inspect_order_logistics
from orders.order_supplier_cost import inspect_order_supplier_cost


def inspect_order_economics(order):
    logistics = inspect_order_logistics(order)
    costs = inspect_order_supplier_cost(order)

    if (
        logistics["order_no"] != order.order_no
        or costs["order_no"] != order.order_no
    ):
        raise ValueError("Diagnostics de commandes différents.")

    missing = list(dict.fromkeys(
        logistics["missing_fields"] + costs["missing_fields"]
    ))

    data_ready = (
        logistics["logistics_ready"]
        and costs["costs_ready"]
        and not missing
    )

    return {
        "order_no": order.order_no,
        "product_revenue_fcfa": costs["product_revenue_fcfa"],
        "supplier_cost_fcfa": costs["supplier_cost_fcfa"],
        "product_margin_fcfa": costs["product_margin_fcfa"],
        "weight_grams": logistics["weight_grams"],
        "supplier_count": logistics["supplier_count"],
        "data_ready": data_ready,
        "missing_fields": missing,
        "delivery_cost_fcfa": None,
        "contribution_margin_fcfa": None,
        "free_delivery_eligible": False,
        "decision": (
            "missing_data"
            if not data_ready
            else (
                "multi_pickup_quote_required"
                if logistics["supplier_count"] > 1
                else "awaiting_verified_logistics"
            )
        ),
    }
