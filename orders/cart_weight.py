"""Calcul sécurisé du poids total d'un panier eKAKO."""


def calculate_cart_weight(items):
    """Calcule le poids total depuis (poids_unitaire, quantité).

    Retourne None si au moins un poids est inconnu ou invalide.
    """
    total = 0
    has_items = False

    for weight_grams, quantity in items:
        has_items = True

        if (
            type(weight_grams) is not int
            or weight_grams <= 0
            or type(quantity) is not int
            or quantity <= 0
        ):
            return None

        total += weight_grams * quantity

    return total if has_items else None
