"""Tests P8 du devis logistique non approuvé."""

from django.test import SimpleTestCase

from orders.logistics_quote import prepare_logistics_quote


class LogisticsQuoteP8Tests(SimpleTestCase):

    def setUp(self):
        self.economics = {
            "order_no": "EKAKO-TEST-P8",
            "data_ready": True,
            "supplier_count": 3,
            "weight_grams": 2800,
        }

    def quote(self, **changes):
        values = {
            "economics": self.economics,
            "distance_km": 11,
            "pickup_count": 3,
            "weight_grams": 2800,
            "quoted_cost_fcfa": 3500,
        }
        values.update(changes)
        return prepare_logistics_quote(**values)

    def test_devis_complet_attend_validation(self):
        result = self.quote()
        self.assertTrue(result["ready_for_review"])
        self.assertFalse(result["free_delivery_eligible"])
        self.assertEqual(
            result["reason"], "pending_authorized_review"
        )

    def test_commande_incomplete(self):
        self.economics["data_ready"] = False
        self.assertEqual(
            self.quote()["reason"], "incomplete_order_data"
        )

    def test_nombre_collectes_different(self):
        self.assertEqual(
            self.quote(pickup_count=2)["reason"],
            "pickup_count_mismatch",
        )

    def test_poids_different(self):
        self.assertEqual(
            self.quote(weight_grams=3000)["reason"],
            "weight_mismatch",
        )

    def test_cout_nul(self):
        self.assertEqual(
            self.quote(quoted_cost_fcfa=0)["reason"],
            "invalid_quoted_cost",
        )

    def test_distance_invalide(self):
        self.assertEqual(
            self.quote(distance_km="NaN")["reason"],
            "invalid_distance",
        )

    def test_devis_ne_donne_jamais_gratuite(self):
        for cost in (100, 1500, 3500, 10000):
            with self.subTest(cost=cost):
                result = self.quote(
                    quoted_cost_fcfa=cost
                )
                self.assertFalse(
                    result["free_delivery_eligible"]
                )
