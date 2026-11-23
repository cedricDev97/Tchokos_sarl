from copy import deepcopy

from django.test import SimpleTestCase

from orders.logistics_review_v1 import (
    assess_logistics_review,
)


class LogisticsReviewV1Tests(SimpleTestCase):

    def setUp(self):
        self.quote = {
            "ready_for_review": True,
            "reason": "pending_authorized_review",
            "order_no": "EKAKO-TEST-P95",
            "distance_km": "7.5",
            "pickup_count": 2,
            "weight_grams": 2800,
            "quoted_cost_fcfa": 3500,
            "free_delivery_eligible": False,
        }
        self.integrity = {
            "valid": True,
            "reason": "order_unchanged",
        }

    def check(self):
        return assess_logistics_review(
            quote=self.quote,
            integrity=self.integrity,
        )

    def test_devis_recevable_mais_non_approuve(self):
        result = self.check()
        self.assertEqual(
            result["decision"],
            "pending_human_review",
        )
        self.assertTrue(result["ready_for_human_review"])
        self.assertFalse(result["courier_cost_confirmed"])
        self.assertFalse(result["commercial_authorized"])
        self.assertFalse(result["free_delivery_eligible"])

    def test_commande_modifiee(self):
        self.integrity["valid"] = False
        self.integrity["reason"] = "order_changed"
        self.assertEqual(
            self.check()["reason"],
            "order_integrity_failed",
        )

    def test_controle_integrite_absent(self):
        self.integrity = None
        self.assertEqual(
            self.check()["reason"],
            "missing_integrity_check",
        )

    def test_devis_incomplet(self):
        self.quote["ready_for_review"] = False
        self.assertEqual(
            self.check()["reason"],
            "quote_not_ready",
        )

    def test_cout_nul(self):
        self.quote["quoted_cost_fcfa"] = 0
        self.assertEqual(
            self.check()["reason"],
            "invalid_cost",
        )

    def test_cout_booleen_refuse(self):
        self.quote["quoted_cost_fcfa"] = True
        self.assertEqual(
            self.check()["reason"],
            "invalid_cost",
        )

    def test_distance_invalide(self):
        self.quote["distance_km"] = "NaN"
        self.assertEqual(
            self.check()["reason"],
            "invalid_distance",
        )

    def test_nombre_collectes_invalide(self):
        self.quote["pickup_count"] = 0
        self.assertEqual(
            self.check()["reason"],
            "invalid_logistics",
        )

    def test_empreinte_non_verifiee_refusee(self):
        self.integrity["reason"] = "order_changed"
        self.assertEqual(
            self.check()["reason"],
            "order_integrity_failed",
        )

    def test_aucune_mutation(self):
        quote_before = deepcopy(self.quote)
        integrity_before = deepcopy(self.integrity)
        self.check()
        self.assertEqual(self.quote, quote_before)
        self.assertEqual(self.integrity, integrity_before)
