"""Tests P8 : intégrité des devis logistiques."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from orders.logistics_quote_integrity import (
    check_logistics_quote_integrity,
)


class LogisticsQuoteIntegrityP8Tests(SimpleTestCase):

    def setUp(self):
        self.order = SimpleNamespace(
            pk=1,
            order_no="P8-QUOTE-001",
        )
        self.original = "a" * 64

    def evaluate(self, current, reference=None):
        with (
            patch(
                "orders.logistics_quote_integrity."
                "Order.objects.get",
                return_value=self.order,
            ) as mocked_get,
            patch(
                "orders.logistics_quote_integrity."
                "calculate_order_fingerprint",
                return_value=current,
            ),
        ):
            result = check_logistics_quote_integrity(
                order=self.order,
                expected_fingerprint=(
                    self.original if reference is None
                    else reference
                ),
            )

            if reference != "invalide":
                mocked_get.assert_called_once_with(
                    pk=self.order.pk
                )

            return result

    def test_commande_inchangee(self):
        result = self.evaluate(self.original)
        self.assertTrue(result["valid"])
        self.assertEqual(
            result["reason"],
            "order_unchanged",
        )

    def test_commande_modifiee(self):
        result = self.evaluate("b" * 64)
        self.assertFalse(result["valid"])
        self.assertEqual(
            result["reason"],
            "order_changed",
        )

    def test_commande_devenue_incomplete(self):
        result = self.evaluate(None)
        self.assertFalse(result["valid"])
        self.assertEqual(
            result["reason"],
            "incomplete_order",
        )

    def test_empreinte_reference_invalide(self):
        result = self.evaluate(
            self.original,
            reference="invalide",
        )
        self.assertFalse(result["valid"])
        self.assertEqual(
            result["reason"],
            "invalid_reference_fingerprint",
        )

    def test_aucune_gratuite_automatique(self):
        for current in (self.original, "b" * 64, None):
            with self.subTest(current=current):
                result = self.evaluate(current)
                self.assertFalse(
                    result["free_delivery_eligible"]
                )
