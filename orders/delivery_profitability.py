"""Simulation de marge et de livraison eKAKO.

Aucun accès à la base de données.
Aucune modification des commandes ou du checkout.
"""

from orders.delivery_tiers import quote_delivery


def evaluate_delivery_profitability(
    *,
    product_revenue_fcfa,
    supplier_cost_fcfa,
    distance_km,
    weight_grams,
    pickup_count,
    payment_fee_fcfa,
    other_cost_fcfa,
    minimum_margin_fcfa=2500,
    collection_included_in_moto=False,
):
    amounts = {
        "product_revenue_fcfa": product_revenue_fcfa,
        "supplier_cost_fcfa": supplier_cost_fcfa,
        "payment_fee_fcfa": payment_fee_fcfa,
        "other_cost_fcfa": other_cost_fcfa,
        "minimum_margin_fcfa": minimum_margin_fcfa,
    }

    for name, value in amounts.items():
        if type(value) is not int or value < 0:
            raise ValueError(
                f"{name} doit être un entier FCFA positif ou nul."
            )

    delivery = quote_delivery(
        distance_km=distance_km,
        weight_grams=weight_grams,
        pickup_count=pickup_count,
        collection_included_in_moto=collection_included_in_moto,
    )

    if delivery["quote_required"]:
        return {
            "quote_required": True,
            "free_delivery_eligible": False,
            "margin_with_free_delivery_fcfa": None,
            "minimum_customer_delivery_fee_fcfa": None,
            "delivery": delivery,
            "is_estimate": True,
        }

    delivery_cost = delivery["delivery_cost_fcfa"]

    product_margin = (
        product_revenue_fcfa - supplier_cost_fcfa
    )

    free_delivery_margin = (
        product_margin
        - delivery_cost
        - payment_fee_fcfa
        - other_cost_fcfa
    )

    minimum_fee = max(
        0,
        minimum_margin_fcfa - free_delivery_margin
    )

    return {
        "quote_required": False,
        "product_margin_fcfa": product_margin,
        "margin_with_free_delivery_fcfa": free_delivery_margin,
        "free_delivery_eligible": (
            free_delivery_margin >= minimum_margin_fcfa
        ),
        "minimum_customer_delivery_fee_fcfa": minimum_fee,
        "margin_with_minimum_fee_fcfa": (
            free_delivery_margin + minimum_fee
        ),
        "minimum_margin_fcfa": minimum_margin_fcfa,
        "delivery": delivery,
        "is_estimate": True,
    }
