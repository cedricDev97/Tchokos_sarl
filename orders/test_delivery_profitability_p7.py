from django.test import SimpleTestCase

from orders.delivery_profitability import (
    evaluate_delivery_profitability,
)


class DeliveryProfitabilityP7Tests(SimpleTestCase):

    def evaluate(self, **changes):
        values = {
            "product_revenue_fcfa": 20000,
            "supplier_cost_fcfa": 13000,
            "distance_km": 5,
            "weight_grams": 1000,
            "pickup_count": 1,
            "payment_fee_fcfa": 300,
            "other_cost_fcfa": 250,
            "minimum_margin_fcfa": 2500,
        }
        values.update(changes)
        return evaluate_delivery_profitability(**values)

    def test_livraison_gratuite_rentable(self):
        r = self.evaluate()

        self.assertEqual(
            r["delivery"]["delivery_cost_fcfa"], 2500
        )
        self.assertEqual(
            r["margin_with_free_delivery_fcfa"], 3950
        )
        self.assertTrue(r["free_delivery_eligible"])
        self.assertEqual(
            r["minimum_customer_delivery_fee_fcfa"], 0
        )

    def test_livraison_gratuite_refusee(self):
        r = self.evaluate(supplier_cost_fcfa=17000)

        self.assertFalse(r["free_delivery_eligible"])
        self.assertEqual(
            r["margin_with_free_delivery_fcfa"], -50
        )
        self.assertEqual(
            r["minimum_customer_delivery_fee_fcfa"], 2550
        )

    def test_aucun_double_comptage_collecte(self):
        r = self.evaluate(
            collection_included_in_moto=True
        )

        self.assertEqual(
            r["delivery"]["collection_cost_fcfa"], 0
        )
        self.assertEqual(
            r["delivery"]["delivery_cost_fcfa"], 1500
        )
        self.assertEqual(
            r["margin_with_free_delivery_fcfa"], 4950
        )

    def test_multiples_collectes_sans_surcout(self):
        one = self.evaluate(pickup_count=1)
        four = self.evaluate(pickup_count=4)

        self.assertEqual(
            one["delivery"]["delivery_cost_fcfa"],
            four["delivery"]["delivery_cost_fcfa"],
        )

    def test_hors_bareme_sur_devis(self):
        r = self.evaluate(distance_km=18)

        self.assertTrue(r["quote_required"])
        self.assertFalse(r["free_delivery_eligible"])
        self.assertIsNone(
            r["minimum_customer_delivery_fee_fcfa"]
        )

    def test_rejet_montants_invalides(self):
        with self.assertRaises(ValueError):
            self.evaluate(supplier_cost_fcfa=-100)

        with self.assertRaises(ValueError):
            self.evaluate(product_revenue_fcfa=100.5)
