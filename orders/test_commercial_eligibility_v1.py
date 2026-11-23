"""Tests des règles commerciales fournisseurs eKAKO V1."""

from types import SimpleNamespace
from django.test import SimpleTestCase

from orders.commercial_eligibility import (
    check_commercial_eligibility,
)


class CommercialEligibilityV1Tests(SimpleTestCase):

    def setUp(self):
        self.product = SimpleNamespace(is_active=True)

        self.supplier = SimpleNamespace(
            status="active",
            city="Yaounde",
            pickup_address="Bastos, point de collecte",
        )

        self.offer = SimpleNamespace(
            supplier=self.supplier,
            availability_state="reported",
            purchase_price=10000,
        )

    def check(self):
        return check_commercial_eligibility(
            product=self.product,
            offer=self.offer,
        )

    def test_offre_valide(self):
        result = self.check()
        self.assertTrue(result["eligible"])
        self.assertTrue(
            result["supplier_confirmation_required"]
        )

    def test_produit_inactif(self):
        self.product.is_active = False
        self.assertFalse(self.check()["eligible"])

    def test_offre_absente(self):
        result = check_commercial_eligibility(
            product=self.product,
            offer=None,
        )
        self.assertEqual(
            result["reason"],
            "supplier_offer_missing",
        )

    def test_fournisseur_inactif(self):
        self.supplier.status = "inactive"
        self.assertFalse(self.check()["eligible"])

    def test_offre_indisponible(self):
        self.offer.availability_state = "unavailable"
        self.assertFalse(self.check()["eligible"])

    def test_cout_fournisseur_inconnu(self):
        self.offer.purchase_price = None
        self.assertEqual(
            self.check()["reason"],
            "supplier_cost_missing",
        )

    def test_cout_fournisseur_nul(self):
        self.offer.purchase_price = 0
        self.assertFalse(self.check()["eligible"])

    def test_point_collecte_absent(self):
        self.supplier.pickup_address = ""
        self.assertFalse(self.check()["eligible"])

    def test_ville_collecte_absente(self):
        self.supplier.city = ""
        self.assertFalse(self.check()["eligible"])

    def test_disponibilite_a_verifier(self):
        self.offer.availability_state = "to_check"
        result = self.check()
        self.assertTrue(result["eligible"])
        self.assertTrue(
            result["supplier_confirmation_required"]
        )

    def test_statut_inconnu_refuse(self):
        self.offer.availability_state = "unknown"
        self.assertFalse(self.check()["eligible"])

    def test_cout_booleen_refuse(self):
        self.offer.purchase_price = True
        self.assertFalse(self.check()["eligible"])
