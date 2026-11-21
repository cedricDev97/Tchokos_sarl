"""Calcul du coût fournisseur figé d'une commande eKAKO.

Lecture seule. Aucun paiement ni modification de commande.
"""

from orders.models import OrderItem
from sourcing.models import ProcurementLine


def inspect_order_supplier_cost(order):
    items = list(
        OrderItem.objects.filter(order=order)
    )

    lines = list(
        ProcurementLine.objects.filter(
            order_item__order=order
        ).select_related("order_item")
    )

    expected_ids = {item.pk for item in items}
    found_ids = {line.order_item_id for line in lines}

    missing = []

    if not items or expected_ids != found_ids:
        missing.append("procurement_lines")

    supplier_cost = 0
    product_revenue = 0

    for item in items:
        if (
            type(item.qty) is not int
            or item.qty <= 0
            or type(item.line_total) is not int
            or item.line_total < 0
        ):
            missing.append("order_items")
            break

        if (
            type(item.unit_price) is not int
            or item.unit_price < 0
            or item.line_total != item.unit_price * item.qty
        ):
            missing.append("order_item_amounts")
            continue

        product_revenue += item.line_total

    for line in lines:
        if (
            line.supplier_id is None
            or type(line.unit_cost) is not int
            or line.unit_cost <= 0
        ):
            missing.append("supplier_cost")
            continue

        supplier_cost += line.unit_cost * line.order_item.qty

    if product_revenue != order.subtotal:
        missing.append("order_subtotal")

    missing = list(dict.fromkeys(missing))
    calculable = not missing

    return {
        "order_no": order.order_no,
        "product_revenue_fcfa": (
            product_revenue if calculable else None
        ),
        "supplier_cost_fcfa": (
            supplier_cost if calculable else None
        ),
        "product_margin_fcfa": (
            product_revenue - supplier_cost
            if calculable else None
        ),
        "costs_ready": calculable,
        "missing_fields": missing,
    }
