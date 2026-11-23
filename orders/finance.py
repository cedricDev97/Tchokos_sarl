"""Calcul de marge contributive sur des coûts manuellement renseignés."""

from .commercial_margin_v1 import assess_commercial_margin
from .models import OrderCostSheet, CourierPayout
from sourcing.models import ProcurementLine, SupplierPayment
from django.db.models import Sum

COST_FIELDS = ("courier_cost", "payment_fee", "other_cost")


def order_finance_summary(order):
    item_count = order.items.count()
    lines = list(
        ProcurementLine.objects.filter(order_item__order=order)
        .select_related("order_item", "supplier")
    )
    supplier_complete = (
        item_count > 0
        and len(lines) == item_count
        and all(
            line.supplier_id is not None
            and line.unit_cost is not None
            and line.status in {"confirmed", "collected"}
            for line in lines
        )
    )
    supplier_cost = (
        sum(line.unit_cost * line.order_item.qty for line in lines)
        if supplier_complete else None
    )
    supplier_paid = SupplierPayment.objects.filter(
        procurement__order_item__order=order
    ).aggregate(total=Sum("amount"))["total"] or 0
    supplier_balance = supplier_cost - supplier_paid if supplier_cost is not None else None

    sheet = OrderCostSheet.objects.filter(order=order).first()
    courier_paid = CourierPayout.objects.filter(order=order).aggregate(
        total=Sum("amount")
    )["total"] or 0
    courier_balance = (
        sheet.courier_cost - courier_paid
        if sheet is not None and sheet.courier_cost is not None else None
    )
    courier_history = list(
        CourierPayout.objects.filter(order=order).values(
            "amount", "method", "reference", "courier_name", "recorded_at"
        )[:20]
    )
    for entry in courier_history:
        entry["recorded_at"] = entry["recorded_at"].isoformat()

    costs = {
        field: getattr(sheet, field) if sheet is not None else None
        for field in COST_FIELDS
    }
    costs_complete = all(v is not None for v in costs.values())
    calculable = supplier_complete and costs_complete
    closed = order.status == "delivered" and order.payment_state == "paid"
    margin = int(order.total) - supplier_cost - sum(costs.values()) if calculable else None

    # Ne jamais confondre une écriture manuelle avec une preuve bancaire.
    # Les frais de paiement et autres charges n'ont pas encore de journal de règlement.
    customer_marked_paid = order.payment_state == "paid"
    customer_recorded_amount = int(order.total) if customer_marked_paid else None
    partner_disbursements = supplier_paid + courier_paid
    recorded_liquidity = (
        customer_recorded_amount - partner_disbursements
        if customer_marked_paid else None
    )
    supplier_settled = supplier_complete and supplier_balance == 0
    courier_settled = sheet is not None and sheet.courier_cost is not None and courier_balance == 0
    recorded_partner_settlements_complete = bool(supplier_settled and courier_settled)

    reconciliation = {
        "client_payment_recorded": customer_marked_paid,
        "client_amount_recorded": customer_recorded_amount,
        "supplier_paid": supplier_paid,
        "courier_paid": courier_paid,
        "partner_outflows_recorded": partner_disbursements,
        "liquidity_after_partner_payments": recorded_liquidity,
        "payment_fee_declared": costs["payment_fee"],
        "other_cost_declared": costs["other_cost"],
        "supplier_settled": supplier_settled,
        "courier_settled": courier_settled,
        "partner_settlements_complete": recorded_partner_settlements_complete,
        "operationally_closed": bool(closed and recorded_partner_settlements_complete),
        "external_cash_reconciled": False,
        "external_cash_reconciliation_reason": (
            "Aucun rapprochement avec relevé bancaire ou Mobile Money : "
            "encaissement manuel et décaissements déclarés, frais de paiement "
            "et autres charges sans journal de règlement."
        ),
    }
    summary = {
        "order_no": order.order_no,
        "order_status": order.status,
        "payment_status": order.payment_state,
        "subtotal": int(order.subtotal),
        "shipping_revenue": int(order.shipping_fee),
        "order_total": int(order.total),
        "supplier_cost": supplier_cost,
        "supplier_paid": supplier_paid,
        "supplier_balance": supplier_balance,
        "supplier_cost_complete": supplier_complete,
        "gross_product_margin": int(order.subtotal) - supplier_cost if supplier_complete else None,
        "costs": costs,
        "courier_paid": courier_paid,
        "courier_balance": courier_balance,
        "courier_history": courier_history,
        "reconciliation": reconciliation,
        "costs_complete": costs_complete,
        "margin_contribution": margin,
        "ready_for_closing": bool(calculable and closed),
        "settlements_complete": bool(calculable and closed and supplier_balance == 0 and courier_balance == 0),
        "status": "complete" if calculable and closed else "provisional" if calculable else "incomplete",
        "updated_at": sheet.updated_at.isoformat() if sheet is not None else None,
    }

    summary["commercial_margin_v1"] = assess_commercial_margin(
        finance=summary
    )
    return summary
