"""Contrôle commercial fournisseur eKAKO V1.

Lecture seule. Ne garantit pas la disponibilité réelle
ni la rentabilité finale après frais de livraison.
"""


def check_commercial_eligibility(*, product, offer):
    """Vérifie les conditions minimales d'une offre vendable."""

    def reject(reason):
        return {
            "eligible": False,
            "reason": reason,
            "supplier_confirmation_required": True,
        }

    if product is None or not product.is_active:
        return reject("product_inactive")

    if offer is None:
        return reject("supplier_offer_missing")

    supplier = offer.supplier

    if supplier is None or supplier.status != "active":
        return reject("supplier_inactive")

    if offer.availability_state == "unavailable":
        return reject("offer_unavailable")

    if offer.availability_state not in {"to_check", "reported"}:
        return reject("invalid_availability")

    cost = offer.purchase_price

    if type(cost) is not int or cost <= 0:
        return reject("supplier_cost_missing")

    if not (supplier.pickup_address or "").strip():
        return reject("pickup_address_missing")

    if not (supplier.city or "").strip():
        return reject("pickup_city_missing")

    return {
        "eligible": True,
        "reason": "supplier_offer_usable",
        "supplier_confirmation_required": True,
    }
