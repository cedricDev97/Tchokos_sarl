"""Tests P8 : poids d'expédition des produits."""

from django.test import TestCase
from catalog.models import Product
from orders.cart_weight import calculate_cart_weight


class ProductWeightP8Tests(TestCase):

    def make_product(self, sku, weight=None):
        return Product.objects.create(
            sku=sku,
            name="Produit fictif P8",
            brand="Test",
            category="Test",
            retail_price=10000,
            reseller_price=8000,
            weight_grams=weight,
        )

    def test_poids_inconnu_autorise(self):
        product = self.make_product("P8-WEIGHT-001")
        product.refresh_from_db()
        self.assertIsNone(product.weight_grams)

    def test_poids_enregistre(self):
        product = self.make_product(
            "P8-WEIGHT-002", weight=750
        )
        product.refresh_from_db()
        self.assertEqual(product.weight_grams, 750)

    def test_poids_utilise_avec_quantite(self):
        product = self.make_product(
            "P8-WEIGHT-003", weight=750
        )
        self.assertEqual(
            calculate_cart_weight([
                (product.weight_grams, 3)
            ]),
            2250,
        )

    def test_poids_inconnu_refuse_pour_calcul(self):
        product = self.make_product("P8-WEIGHT-004")
        self.assertIsNone(
            calculate_cart_weight([
                (product.weight_grams, 1)
            ])
        )

    def test_poids_zero_non_exploitable(self):
        product = self.make_product(
            "P8-WEIGHT-005", weight=0
        )
        self.assertIsNone(
            calculate_cart_weight([
                (product.weight_grams, 1)
            ])
        )
