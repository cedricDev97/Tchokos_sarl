from django.test import SimpleTestCase

from orders.delivery_eligibility import check_free_delivery


class DeliveryEligibilityP7Tests(SimpleTestCase):

    def data(self):
        return {
            "product_revenue_fcfa": 20000,
            "supplier_cost_fcfa": 13000,
            "distance_km": 5,
            "weight_grams": 1000,
            "pickup_count": 1,
            "payment_fee_fcfa": 300,
            "other_cost_fcfa": 250,
        }

    def test_donnees_manquantes(self):
        data = self.data()
        del data["supplier_cost_fcfa"]

        result = check_free_delivery(
            tariff_approved=True, **data
        )

        self.assertFalse(result["eligible"])
        self.assertEqual(result["reason"], "missing_data")

    def test_tarif_non_valide(self):
        result = check_free_delivery(**self.data())

        self.assertFalse(result["eligible"])
        self.assertEqual(
            result["reason"], "tariff_not_approved"
        )

    def test_marge_insuffisante(self):
        data = self.data()
        data["supplier_cost_fcfa"] = 17000

        result = check_free_delivery(
            tariff_approved=True, **data
        )

        self.assertFalse(result["eligible"])
        self.assertEqual(
            result["reason"], "insufficient_margin"
        )

    def test_hors_bareme(self):
        data = self.data()
        data["distance_km"] = 18

        result = check_free_delivery(
            tariff_approved=True, **data
        )

        self.assertFalse(result["eligible"])
        self.assertEqual(result["reason"], "quote_required")

    def test_eligibilite_acceptee(self):
        result = check_free_delivery(
            tariff_approved=True, **self.data()
        )

        self.assertTrue(result["eligible"])
        self.assertEqual(result["reason"], "approved")
        self.assertEqual(
            result["estimated_margin_fcfa"], 3950
        )
