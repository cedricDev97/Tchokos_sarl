"""Vérification d'intégrité d'un devis logistique eKAKO.

Lecture seule. Ne constitue ni une approbation ni une
autorisation de livraison gratuite.
"""

import hmac
import re

from orders.order_fingerprint import calculate_order_fingerprint
from orders.models import Order


def check_logistics_quote_integrity(
    *,
    order,
    expected_fingerprint,
):
    """Compare l'empreinte enregistrée à l'état actuel."""

    if (
        not isinstance(expected_fingerprint, str)
        or re.fullmatch(
            r"[0-9a-f]{64}",
            expected_fingerprint,
        ) is None
    ):
        return {
            "valid": False,
            "reason": "invalid_reference_fingerprint",
            "free_delivery_eligible": False,
        }

    # Ne pas utiliser une instance Order potentiellement périmée.
    current_order = Order.objects.get(pk=order.pk)
    current = calculate_order_fingerprint(current_order)

    if current is None:
        return {
            "valid": False,
            "reason": "incomplete_order",
            "free_delivery_eligible": False,
        }

    if not hmac.compare_digest(
        current,
        expected_fingerprint,
    ):
        return {
            "valid": False,
            "reason": "order_changed",
            "free_delivery_eligible": False,
        }

    return {
        "valid": True,
        "reason": "order_unchanged",
        "free_delivery_eligible": False,
    }
