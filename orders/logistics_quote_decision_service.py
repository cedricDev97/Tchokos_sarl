"""Décision humaine sur un devis logistique eKAKO V1.

Aucun paiement, changement de statut de commande,
ni activation automatique de la livraison gratuite.
"""

from django.core.exceptions import ValidationError
from django.db import transaction

from orders.logistics_quote_draft_service import (
    _lock_logistics_snapshot,
)
from orders.logistics_quote_integrity import (
    check_logistics_quote_integrity,
)
from orders.order_economics import inspect_order_economics
from orders.models import (
    Order,
    LogisticsQuote,
    LogisticsQuoteDecision,
)
from sourcing.tariff_approval import require_director


@transaction.atomic
def decide_logistics_quote(
    *,
    quote_id,
    user,
    decision,
    reason="",
):
    """Enregistre une décision explicite de la direction."""

    require_director(user)

    if type(quote_id) is not int or quote_id <= 0:
        raise ValidationError("Identifiant de devis invalide.")

    if decision not in {"approved", "rejected"}:
        raise ValidationError("Décision invalide.")

    if not isinstance(reason, str):
        raise ValidationError("Motif invalide.")

    reason = reason.strip()

    if decision == "rejected" and not reason:
        raise ValidationError("Motif du refus obligatoire.")

    if len(reason) > 2000:
        raise ValidationError("Motif trop long.")

    # Le devis est immuable. Sa commande est verrouillée
    # avant toute vérification économique.
    # Première lecture uniquement pour identifier la commande.
    initial_quote = LogisticsQuote.objects.only(
        "id", "order_id"
    ).get(pk=quote_id)

    # Même ordre de verrouillage que pour la création des devis.
    order = Order.objects.select_for_update().get(
        pk=initial_quote.order_id
    )

    # Relecture du devis après acquisition du verrou.
    quote = LogisticsQuote.objects.get(pk=quote_id)

    if quote.order_id != order.pk or quote.status != "draft":
        raise ValidationError(
            "Devis incompatible avec la commande."
        )

    if LogisticsQuoteDecision.objects.filter(
        quote_id=quote.pk
    ).exists():
        raise ValidationError(
            "Ce devis possède déjà une décision."
        )

    if decision == "approved":
        if order.status in {
            "cancelled", "failed", "delivered"
        }:
            raise ValidationError(
                "Commande non admissible à l'approbation."
            )

        if LogisticsQuoteDecision.objects.filter(
            order=order,
            decision="approved",
        ).exists():
            raise ValidationError(
                "Une approbation existe déjà pour la commande."
            )

        latest = (
            LogisticsQuote.objects.filter(order=order)
            .order_by("-version")
            .first()
        )

        if latest is None or latest.pk != quote.pk:
            raise ValidationError(
                "Seule la dernière version peut être approuvée."
            )

        _lock_logistics_snapshot(order)

        integrity = check_logistics_quote_integrity(
            order=order,
            expected_fingerprint=quote.order_fingerprint,
        )

        if not integrity["valid"]:
            raise ValidationError(
                "Devis périmé ou incomplet : "
                + integrity["reason"]
            )

        economics = inspect_order_economics(order)

        if economics["data_ready"] is not True:
            raise ValidationError(
                "Données économiques incomplètes."
            )

        if (
            quote.weight_grams != economics["weight_grams"]
            or quote.pickup_count != economics["supplier_count"]
        ):
            raise ValidationError(
                "Poids ou nombre de collectes incohérent."
            )

        supplier_cost = economics["supplier_cost_fcfa"]
        estimated_contribution = (
            order.total
            - supplier_cost
            - quote.quoted_cost_fcfa
        )

        if estimated_contribution <= 0:
            raise ValidationError(
                "Approbation refusée : marge contributive "
                "estimée nulle ou négative."
            )
    else:
        # Un refus ne rend jamais le devis exploitable.
        # Il reste possible de refuser un ancien devis.
        supplier_cost = None
        estimated_contribution = None

    snapshot = {
        "order_no": order.order_no,
        "quote_version": quote.version,
        "courier_name": quote.courier_name,
        "distance_km": str(quote.distance_km),
        "weight_grams": quote.weight_grams,
        "pickup_count": quote.pickup_count,
        "route_reference": quote.route_reference,
        "quoted_cost_fcfa": quote.quoted_cost_fcfa,
        "subtotal_fcfa": order.subtotal,
        "shipping_fee_fcfa": order.shipping_fee,
        "total_fcfa": order.total,
        "supplier_cost_fcfa": supplier_cost,
        "estimated_contribution_fcfa": estimated_contribution,
        "free_delivery_eligible": False,
    }

    record = LogisticsQuoteDecision(
        quote=quote,
        order=order,
        decision=decision,
        reason=reason,
        order_fingerprint=quote.order_fingerprint,
        snapshot=snapshot,
        reviewed_by=user,
    )

    record.full_clean()
    record.save(force_insert=True)

    return record
