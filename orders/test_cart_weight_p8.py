from django.test import SimpleTestCase

from orders.cart_weight import calculate_cart_weight
from orders.delivery_tiers import quote_delivery


class CartWeightP8Tests(SimpleTestCase):

    def test_un_article(self):
        self.assertEqual(
            calculate_cart_weight([(750, 1)]), 750
        )

    def test_plusieurs_quantites(self):
        self.assertEqual(
            calculate_cart_weight([(750, 2), (500, 1)]),
            2000,
        )

    def test_poids_inconnu(self):
        self.assertIsNone(
            calculate_cart_weight([(750, 1), (None, 1)])
        )

    def test_poids_zero(self):
        self.assertIsNone(
            calculate_cart_weight([(0, 1)])
        )

    def test_quantite_invalide(self):
        self.assertIsNone(
            calculate_cart_weight([(750, 0)])
        )

    def test_bool_refuse(self):
        self.assertIsNone(
            calculate_cart_weight([(True, 1)])
        )

    def test_panier_vide(self):
        self.assertIsNone(
            calculate_cart_weight([])
        )

    def test_poids_superieur_a_cinq_kg(self):
        weight = calculate_cart_weight([(1800, 3)])

        result = quote_delivery(
            distance_km=5,
            weight_grams=weight,
            pickup_count=1,
        )

        self.assertTrue(result["quote_required"])
