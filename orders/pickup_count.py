"""Comptage sécurisé des fournisseurs d'un panier eKAKO."""


def count_distinct_suppliers(supplier_ids):
    """Retourne le nombre de fournisseurs distincts.

    Retourne None si un identifiant est inconnu ou invalide.
    Ne constitue pas un calcul d'itinéraire ni de coût.
    """
    distinct = set()
    has_items = False

    for supplier_id in supplier_ids:
        has_items = True

        if type(supplier_id) is not int or supplier_id <= 0:
            return None

        distinct.add(supplier_id)

    return len(distinct) if has_items else None
