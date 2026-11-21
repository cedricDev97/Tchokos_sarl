"""Tests du diagnostic économique P8."""

from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from orders.order_economics import inspect_order_economics


class OrderEconomicsP8Tests(SimpleTestCase):

    def setUp(self):
        self.order = SimpleNamespace(order_no="P8-ECON-001")

        self.logistics = {
            "order_no": self.order.order_no,
            "weight_grams": 2000,
            "supplier_count": 1,
            "logistics_ready": True,
            "missing_fields": [],
        }

        self.costs = {
            "order_no": self.order.order_no,
            "product_revenue_fcfa": 20000,
            "supplier_cost_fcfa": 13000,
            "product_margin_fcfa": 7000,
            "costs_ready": True,
            "missing_fields": [],
        }

    def evaluate(self):
        with (
            patch(
                "orders.order_economics.inspect_order_logistics",
                return_value=self.logistics,
            ),
            patch(
                "orders.order_economics.inspect_order_supplier_cost",
                return_value=self.costs,
            ),
        ):
            return inspect_order_economics(self.order)

    def test_donnees_completes(self):
        result = self.evaluate()

        self.assertTrue(result["data_ready"])
        self.assertEqual(result["supplier_count"], 1)
        self.assertEqual(result["weight_grams"], 2000)
        self.assertEqual(result["product_margin_fcfa"], 7000)

    def test_marge_positive_ne_donne_pas_gratuite(self):
        result = self.evaluate()

        self.assertFalse(result["free_delivery_eligible"])
        self.assertIsNone(result["delivery_cost_fcfa"])
        self.assertIsNone(result["contribution_margin_fcfa"])
        self.assertEqual(
            result["decision"],
            "awaiting_verified_logistics",
        )

    def test_poids_inconnu(self):
        self.logistics["weight_grams"] = None
        self.logistics["logistics_ready"] = False
        self.logistics["missing_fields"] = ["weight_grams"]

        result = self.evaluate()

        self.assertFalse(result["data_ready"])
        self.assertIn("weight_grams", result["missing_fields"])
        self.assertEqual(result["decision"], "missing_data")

    def test_cout_fournisseur_inconnu(self):
        self.costs["supplier_cost_fcfa"] = None
        self.costs["product_margin_fcfa"] = None
        self.costs["costs_ready"] = False
        self.costs["missing_fields"] = ["supplier_cost"]

        result = self.evaluate()

        self.assertFalse(result["data_ready"])
        self.assertFalse(result["free_delivery_eligible"])

    def test_plusieurs_fournisseurs_sans_tarif(self):
        self.logistics["supplier_count"] = 3

        result = self.evaluate()

        self.assertTrue(result["data_ready"])
        self.assertEqual(result["supplier_count"], 3)
        self.assertFalse(result["free_delivery_eligible"])
        self.assertIsNone(result["delivery_cost_fcfa"])
        self.assertEqual(
            result["decision"],
            "multi_pickup_quote_required",
        )

    def test_diagnostics_commandes_differentes(self):
        self.costs["order_no"] = "AUTRE-COMMANDE"

        with self.assertRaises(ValueError):
            self.evaluate()
