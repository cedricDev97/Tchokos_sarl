"""Grille de négociation moto eKAKO V1.

Montants provisoires non validés avec les livreurs.
Simulation pure : ni accès base de données ni checkout.
"""

from decimal import Decimal, InvalidOperation


MOTO_TIERS = (
    (Decimal("3"), 1000),
    (Decimal("6"), 1500),
    (Decimal("10"), 2000),
    (Decimal("15"), 2500),
)

COLLECTION_PROVISION_FCFA = 1000
EXTRA_KG_FCFA = 300
STANDARD_WEIGHT_GRAMS = 2000
MAX_WEIGHT_GRAMS = 5000


def quote_delivery(
    *,
    distance_km,
    weight_grams,
    pickup_count,
    collection_included_in_moto=False,
):
    """Estimation des dépenses logistiques en FCFA.

    Au-delà des limites de distance et de poids, devis requis.
    Le nombre de collectes est informatif : pas de surcoût
    automatique. Les coûts effectifs restent à vérifier.
    """
    if isinstance(distance_km, bool):
        raise ValueError("Distance invalide.")

    try:
        distance = Decimal(str(distance_km))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError("Distance invalide.") from None

    if not distance.is_finite() or distance <= 0:
        raise ValueError("La distance doit être positive et finie.")

    if (
        type(weight_grams) is not int
        or weight_grams < 0
        or type(pickup_count) is not int
        or pickup_count < 1
        or type(collection_included_in_moto) is not bool
    ):
        raise ValueError("Paramètres de livraison invalides.")

    if distance > Decimal("15") or weight_grams > MAX_WEIGHT_GRAMS:
        return {
            "quote_required": True,
            "moto_cost_fcfa": None,
            "weight_surcharge_fcfa": None,
            "collection_cost_fcfa": None,
            "delivery_cost_fcfa": None,
            "is_estimate": True,
        }

    moto_cost = next(
        price for limit, price in MOTO_TIERS
        if distance <= limit
    )

    excess_grams = max(
        0, weight_grams - STANDARD_WEIGHT_GRAMS
    )
    extra_kilograms = (excess_grams + 999) // 1000
    weight_surcharge = extra_kilograms * EXTRA_KG_FCFA

    collection_cost = (
        0 if collection_included_in_moto
        else COLLECTION_PROVISION_FCFA
    )

    return {
        "quote_required": False,
        "moto_cost_fcfa": moto_cost,
        "weight_surcharge_fcfa": weight_surcharge,
        "collection_cost_fcfa": collection_cost,
        "delivery_cost_fcfa": (
            moto_cost + weight_surcharge + collection_cost
        ),
        "is_estimate": True,
    }
