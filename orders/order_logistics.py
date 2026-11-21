"""Diagnostic logistique d'une commande eKAKO.

Lecture seule : aucun devis ni gratuité accordée ici.
"""

from orders.cart_weight import calculate_cart_weight
from orders.pickup_count import count_distinct_suppliers
from orders.models import OrderItem
from sourcing.models import ProcurementLine


def inspect_order_logistics(order):
    lines = list(
        ProcurementLine.objects.filter(
            order_item__order=order
        ).select_related(
            "order_item__variant__product",
            "supplier",
        )
    )

    weights = []
    supplier_ids = []

    for line in lines:
        item = line.order_item
        product = item.variant.product

        weights.append(
            (product.weight_grams, item.qty)
        )
        supplier_ids.append(line.supplier_id)

    weight_grams = calculate_cart_weight(weights)
    pickup_count = count_distinct_suppliers(supplier_ids)

    missing = []

    expected_lines = OrderItem.objects.filter(order=order).count()

    if not lines or len(lines) != expected_lines:
        missing.append("procurement_lines")

    if weight_grams is None:
        missing.append("weight_grams")

    if pickup_count is None:
        missing.append("supplier")

    return {
        "order_no": order.order_no,
        "line_count": len(lines),
        "weight_grams": weight_grams,
        "supplier_count": pickup_count,
        "logistics_ready": not missing,
        "missing_fields": missing,
    }
