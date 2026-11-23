"""Empreinte déterministe de l'état économique d'une commande.

Lecture seule. Ce hash ne constitue pas une signature,
une approbation ni une preuve de tarif négocié.
"""

import hashlib
import json

from orders.models import OrderItem
from sourcing.models import ProcurementLine


def calculate_order_fingerprint(order):
    items = list(
        OrderItem.objects.filter(order=order)
        .select_related("variant__product")
        .order_by("pk")
    )

    if not items:
        return None

    lines = list(
        ProcurementLine.objects.filter(
            order_item__order=order
        )
        .select_related("supplier")
    )

    by_item = {
        line.order_item_id: line
        for line in lines
    }

    if len(lines) != len(items):
        return None

    snapshot_items = []

    for item in items:
        line = by_item.get(item.pk)

        if line is None or line.supplier_id is None:
            return None

        product = item.variant.product

        if (
            type(item.qty) is not int
            or item.qty <= 0
            or type(item.unit_price) is not int
            or item.unit_price < 0
            or item.line_total != item.unit_price * item.qty
            or type(product.weight_grams) is not int
            or product.weight_grams <= 0
            or type(line.unit_cost) is not int
            or line.unit_cost <= 0
        ):
            return None

        supplier = line.supplier

        snapshot_items.append({
            "order_item_id": item.pk,
            "variant_id": item.variant_id,
            "sku": item.sku,
            "qty": item.qty,
            "unit_price": item.unit_price,
            "line_total": item.line_total,
            "weight_grams": product.weight_grams,
            "supplier_id": line.supplier_id,
            "supplier_unit_cost": line.unit_cost,
            "pickup_city": supplier.city,
            "pickup_quarter": supplier.quarter,
            "pickup_address": supplier.pickup_address,
        })

    if sum(
        item["line_total"] for item in snapshot_items
    ) != order.subtotal:
        return None

    if (
        type(order.subtotal) is not int
        or type(order.shipping_fee) is not int
        or type(order.total) is not int
        or order.subtotal < 0
        or order.shipping_fee < 0
        or order.total != order.subtotal + order.shipping_fee
    ):
        return None

    snapshot = {
        "schema": "ekako-order-fingerprint-v2",
        "order_id": order.pk,
        "order_no": order.order_no,
        "city": order.city,
        "quarter": order.quarter,
        "delivery_address": order.address,
        "subtotal": order.subtotal,
        "shipping_fee": order.shipping_fee,
        "total": order.total,
        "items": snapshot_items,
    }

    encoded = json.dumps(
        snapshot,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()
