"""Tests P8 : diagnostic logistique des commandes."""

from django.test import TestCase

from catalog.models import Product, Size, Variant
from orders.models import Order, OrderItem
from orders.order_logistics import inspect_order_logistics
from sourcing.models import Supplier, ProcurementLine


class OrderLogisticsP8Tests(TestCase):

    def setUp(self):
        self.order = Order.objects.create(
            order_no="P8-LOGISTICS-TEST",
            customer_name="Client fictif",
            customer_phone="699000000",
            city="Yaounde",
            quarter="Bastos",
            address="Adresse fictive",
            subtotal=30000,
            total=30000,
        )
        self.size = Size.objects.create(label="P8-LOG-SIZE")

    def supplier(self, number):
        return Supplier.objects.create(
            name=f"Commerce fictif P8 {number}",
            city="Yaounde",
            status="active",
        )

    def add_item(
        self, number, weight, supplier=None,
        qty=1, procurement=True
    ):
        product = Product.objects.create(
            sku=f"P8-LOG-{number}",
            name=f"Produit fictif {number}",
            retail_price=10000,
            reseller_price=8000,
            weight_grams=weight,
        )
        variant = Variant.objects.create(
            product=product,
            size=self.size,
            stock_qty=10,
        )
        item = OrderItem.objects.create(
            order=self.order,
            variant=variant,
            sku=product.sku,
            product_name=product.name,
            size_value=self.size.label,
            color_name="",
            unit_price=10000,
            qty=qty,
            line_total=10000 * qty,
        )
        if procurement:
            ProcurementLine.objects.create(
                order_item=item,
                supplier=supplier,
                unit_cost=6000 if supplier else None,
            )

    def test_meme_fournisseur(self):
        supplier = self.supplier(1)
        self.add_item(1, 750, supplier, qty=2)
        self.add_item(2, 500, supplier)

        result = inspect_order_logistics(self.order)

        self.assertEqual(result["supplier_count"], 1)
        self.assertEqual(result["weight_grams"], 2000)
        self.assertTrue(result["logistics_ready"])

    def test_deux_fournisseurs(self):
        first = self.supplier(1)
        second = self.supplier(2)
        self.add_item(1, 800, first)
        self.add_item(2, 900, second)

        result = inspect_order_logistics(self.order)

        self.assertEqual(result["supplier_count"], 2)
        self.assertEqual(result["weight_grams"], 1700)
        self.assertTrue(result["logistics_ready"])

    def test_poids_inconnu(self):
        supplier = self.supplier(1)
        self.add_item(1, None, supplier)

        result = inspect_order_logistics(self.order)

        self.assertIsNone(result["weight_grams"])
        self.assertIn("weight_grams", result["missing_fields"])
        self.assertFalse(result["logistics_ready"])

    def test_fournisseur_inconnu(self):
        self.add_item(1, 750)

        result = inspect_order_logistics(self.order)

        self.assertIsNone(result["supplier_count"])
        self.assertIn("supplier", result["missing_fields"])
        self.assertFalse(result["logistics_ready"])

    def test_commande_sans_approvisionnement(self):
        self.add_item(1, 750, procurement=False)

        result = inspect_order_logistics(self.order)

        self.assertIn(
            "procurement_lines",
            result["missing_fields"],
        )
        self.assertFalse(result["logistics_ready"])

    def test_approvisionnement_partiel(self):
        supplier = self.supplier(1)
        self.add_item(1, 750, supplier)
        self.add_item(
            2, 500, supplier, procurement=False
        )

        result = inspect_order_logistics(self.order)

        self.assertEqual(result["line_count"], 1)
        self.assertIn(
            "procurement_lines",
            result["missing_fields"],
        )
        self.assertFalse(result["logistics_ready"])
