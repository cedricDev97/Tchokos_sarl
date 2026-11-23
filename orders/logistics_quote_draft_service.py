"""Création interne des brouillons logistiques eKAKO V1.

N'approuve aucun devis et ne déclenche aucun paiement.
"""

from decimal import Decimal, InvalidOperation

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max

from orders.logistics_quote import prepare_logistics_quote
from orders.logistics_quote_integrity import (
    check_logistics_quote_integrity,
)
from orders.logistics_review_v1 import assess_logistics_review
from orders.order_economics import inspect_order_economics
from orders.order_fingerprint import calculate_order_fingerprint
from orders.models import Order, LogisticsQuote
from sourcing.tariff_approval import require_director


def _positive_distance(value):
    if isinstance(value, bool) or not isinstance(
        value, (int, float, str, Decimal)
    ):
        raise ValidationError("Distance invalide.")

    try:
        distance = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValidationError("Distance invalide.") from None

    if (
        not distance.is_finite()
        or distance <= 0
        or distance > Decimal("999999.99")
        or distance.as_tuple().exponent < -2
    ):
        raise ValidationError(
            "Distance positive, avec deux décimales maximum."
        )

    return distance


def _required_text(value, maximum, label):
    if not isinstance(value, str):
        raise ValidationError(f"{label} invalide.")

    value = value.strip()

    if not value or len(value) > maximum:
        raise ValidationError(
            f"{label} obligatoire, maximum {maximum} caractères."
        )

    return value



def _lock_logistics_snapshot(order):
    """Verrouille les données référencées avant le calcul.

    Sur PostgreSQL, les verrous sont conservés jusqu'à la
    fin de la transaction. SQLite ne fournit pas la même
    garantie avec select_for_update().
    """
    from catalog.models import Product, Variant
    from orders.models import OrderItem
    from sourcing.models import ProcurementLine, Supplier

    items = list(
        OrderItem.objects.select_for_update()
        .filter(order_id=order.pk)
        .order_by("pk")
    )

    item_ids = [item.pk for item in items]

    lines = list(
        ProcurementLine.objects.select_for_update()
        .filter(order_item_id__in=item_ids)
        .order_by("pk")
    )

    variants = list(
        Variant.objects.select_for_update()
        .filter(pk__in=[item.variant_id for item in items])
        .order_by("pk")
    )

    products = list(
        Product.objects.select_for_update()
        .filter(pk__in=[v.product_id for v in variants])
        .order_by("pk")
    )

    suppliers = list(
        Supplier.objects.select_for_update()
        .filter(
            pk__in=[
                line.supplier_id for line in lines
                if line.supplier_id is not None
            ]
        )
        .order_by("pk")
    )

    return (
        len(items),
        len(lines),
        len(variants),
        len(products),
        len(suppliers),
    )



@transaction.atomic
def create_logistics_quote_draft(
    *,
    order_id,
    user,
    courier_name,
    distance_km,
    quoted_cost_fcfa,
    route_reference,
):
    """Crée un brouillon à partir des données serveur.

    En PostgreSQL, le verrou sur Order sérialise les appels
    passant par ce service pour une même commande.
    """
    require_director(user)

    if type(order_id) is not int or order_id <= 0:
        raise ValidationError("Identifiant de commande invalide.")

    courier_name = _required_text(
        courier_name, 120, "Livreur"
    )
    route_reference = _required_text(
        route_reference, 160, "Référence du trajet"
    )
    distance = _positive_distance(distance_km)

    if (
        type(quoted_cost_fcfa) is not int
        or quoted_cost_fcfa <= 0
    ):
        raise ValidationError("Coût livreur positif obligatoire.")

    order = Order.objects.select_for_update().get(pk=order_id)

    if order.status in {"cancelled", "failed", "delivered"}:
        raise ValidationError(
            "Cette commande ne peut plus recevoir de devis."
        )

    _lock_logistics_snapshot(order)

    economics = inspect_order_economics(order)

    if economics["data_ready"] is not True:
        raise ValidationError(
            "Données économiques ou logistiques incomplètes."
        )

    fingerprint = calculate_order_fingerprint(order)

    if fingerprint is None:
        raise ValidationError(
            "Empreinte de commande indisponible."
        )

    prepared = prepare_logistics_quote(
        economics=economics,
        distance_km=distance,
        pickup_count=economics["supplier_count"],
        weight_grams=economics["weight_grams"],
        quoted_cost_fcfa=quoted_cost_fcfa,
    )

    integrity = check_logistics_quote_integrity(
        order=order,
        expected_fingerprint=fingerprint,
    )

    review = assess_logistics_review(
        quote=prepared,
        integrity=integrity,
    )

    if not review["ready_for_human_review"]:
        raise ValidationError(
            "Devis non recevable : " + review["reason"]
        )

    latest_version = (
        LogisticsQuote.objects.filter(order=order)
        .aggregate(max_version=Max("version"))["max_version"]
        or 0
    )

    draft = LogisticsQuote(
        order=order,
        version=latest_version + 1,
        status="draft",
        courier_name=courier_name,
        distance_km=distance,
        pickup_count=economics["supplier_count"],
        weight_grams=economics["weight_grams"],
        quoted_cost_fcfa=quoted_cost_fcfa,
        order_fingerprint=fingerprint,
        route_reference=route_reference,
        prepared_by=user,
    )

    draft.full_clean()
    draft.save(force_insert=True)

    return draft
