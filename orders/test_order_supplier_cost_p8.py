"""Tests P8 : calcul des coûts fournisseurs figés."""

from django.test import TestCase

from catalog.models import Product, Size, Variant
from orders.models import Order, OrderItem
from orders.order_supplier_cost import inspect_order_supplier_cost
from sourcing.models import Supplier, ProcurementLine


class OrderSupplierCostP8Tests(TestCase):

    def setUp(self):
        self.order = Order.objects.create(
            order_no="P8-SUPPLIER-COST",
            customer_name="Client fictif P8",
            customer_phone="699000000",
            city="Yaounde",
            quarter="Bastos",
            address="Adresse fictive",
            subtotal=0,
            total=0,
        )
        self.size = Size.objects.create(label="P8-COST-SIZE")
        self.supplier = Supplier.objects.create(
            name="Fournisseur fictif coûts P8",
            city="Yaounde",
            status="active",
        )

    def add_item(
        self, number, price=10000, cost=6000,
        qty=1, supplier=True, procurement=True
    ):
        product = Product.objects.create(
            sku=f"P8-COST-{number}",
            name=f"Produit fictif {number}",
            retail_price=price,
            reseller_price=price,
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
            unit_price=price,
            qty=qty,
            line_total=price * qty,
        )
        self.order.subtotal += item.line_total
        self.order.total = self.order.subtotal
        self.order.save(update_fields=["subtotal", "total"])

        if procurement:
            ProcurementLine.objects.create(
                order_item=item,
                supplier=self.supplier if supplier else None,
                unit_cost=cost,
            )

        return item

    def test_marge_simple(self):
        self.add_item(1, price=10000, cost=6000)

        result = inspect_order_supplier_cost(self.order)

        self.assertTrue(result["costs_ready"])
        self.assertEqual(result["product_revenue_fcfa"], 10000)
        self.assertEqual(result["supplier_cost_fcfa"], 6000)
        self.assertEqual(result["product_margin_fcfa"], 4000)

    def test_quantite_et_plusieurs_articles(self):
        self.add_item(1, price=10000, cost=6000, qty=2)
        self.add_item(2, price=5000, cost=3000, qty=1)

        result = inspect_order_supplier_cost(self.order)

        self.assertTrue(result["costs_ready"])
        self.assertEqual(result["product_revenue_fcfa"], 25000)
        self.assertEqual(result["supplier_cost_fcfa"], 15000)
        self.assertEqual(result["product_margin_fcfa"], 10000)

    def test_cout_fournisseur_inconnu(self):
        self.add_item(1, cost=None)

        result = inspect_order_supplier_cost(self.order)

        self.assertFalse(result["costs_ready"])
        self.assertIsNone(result["product_margin_fcfa"])
        self.assertIn("supplier_cost", result["missing_fields"])

    def test_fournisseur_inconnu(self):
        self.add_item(1, supplier=False)

        result = inspect_order_supplier_cost(self.order)

        self.assertFalse(result["costs_ready"])
        self.assertIn("supplier_cost", result["missing_fields"])

    def test_approvisionnement_absent(self):
        self.add_item(1, procurement=False)

        result = inspect_order_supplier_cost(self.order)

        self.assertFalse(result["costs_ready"])
        self.assertIn("procurement_lines", result["missing_fields"])

    def test_montant_ligne_incoherent(self):
        item = self.add_item(1)
        OrderItem.objects.filter(pk=item.pk).update(
            line_total=20000
        )

        result = inspect_order_supplier_cost(self.order)

        self.assertFalse(result["costs_ready"])
        self.assertIn(
            "order_item_amounts",
            result["missing_fields"],
        )

    def test_sous_total_incoherent(self):
        self.add_item(1)
        Order.objects.filter(pk=self.order.pk).update(
            subtotal=20000
        )
        self.order.refresh_from_db()

        result = inspect_order_supplier_cost(self.order)

        self.assertFalse(result["costs_ready"])
        self.assertIn(
            "order_subtotal",
            result["missing_fields"],
        )
