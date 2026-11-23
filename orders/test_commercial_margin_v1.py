"""Tests du diagnostic de marge commerciale V1."""

from copy import deepcopy
from django.test import SimpleTestCase

from orders.commercial_margin_v1 import (
    assess_commercial_margin,
)


class CommercialMarginV1Tests(SimpleTestCase):

    def setUp(self):
        self.finance = {
            "supplier_cost_complete": True,
            "costs_complete": True,
            "subtotal": 20000,
            "shipping_revenue": 3400,
            "order_total": 23400,
            "supplier_cost": 15000,
            "costs": {
                "courier_cost": 2000,
                "payment_fee": 300,
                "other_cost": 200,
            },
            "margin_contribution": 5900,
        }

    def assess(self, **kwargs):
        return assess_commercial_margin(
            finance=self.finance,
            **kwargs,
        )

    def test_marge_estimee_suffisante(self):
        result = self.assess()
        self.assertEqual(
            result["decision"],
            "estimated_margin_sufficient",
        )
        self.assertEqual(result["margin_fcfa"], 5900)

    def test_marge_insuffisante(self):
        result = self.assess(minimum_margin_fcfa=6000)
        self.assertEqual(
            result["decision"],
            "insufficient_margin",
        )

    def test_cout_livreur_inconnu(self):
        self.finance["costs"]["courier_cost"] = None
        result = self.assess()
        self.assertEqual(result["decision"], "missing_data")
        self.assertIn("courier_cost", result["missing_fields"])

    def test_cout_fournisseur_incomplet(self):
        self.finance["supplier_cost_complete"] = False
        self.assertEqual(
            self.assess()["decision"],
            "missing_data",
        )

    def test_frais_encaissement_inconnus(self):
        self.finance["costs"]["payment_fee"] = None
        self.assertEqual(
            self.assess()["decision"],
            "missing_data",
        )

    def test_frais_zero_explicitement_valides(self):
        self.finance["costs"]["other_cost"] = 0
        self.finance["margin_contribution"] = 6100
        self.assertEqual(
            self.assess()["margin_fcfa"],
            6100,
        )

    def test_total_incoherent(self):
        self.finance["order_total"] = 99999
        self.assertEqual(
            self.assess()["decision"],
            "inconsistent_amounts",
        )

    def test_marge_declaree_incoherente(self):
        self.finance["margin_contribution"] = 9999
        self.assertEqual(
            self.assess()["decision"],
            "inconsistent_amounts",
        )

    def test_jamais_autorisation_automatique(self):
        result = self.assess()
        self.assertFalse(result["commercial_authorized"])
        self.assertFalse(result["free_delivery_eligible"])
        self.assertFalse(result["costs_verified_externally"])

    def test_aucune_mutation_des_donnees(self):
        before = deepcopy(self.finance)
        self.assess()
        self.assertEqual(self.finance, before)

    def test_seuil_invalide_refuse(self):
        with self.assertRaises(ValueError):
            self.assess(minimum_margin_fcfa=-1)
