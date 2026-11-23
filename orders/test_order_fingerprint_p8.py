"""Tests P8 : empreinte de commande."""

from django.test import TestCase

from catalog.models import Product, Size, Variant
from orders.models import Order, OrderItem
from orders.order_fingerprint import calculate_order_fingerprint
from sourcing.models import Supplier, ProcurementLine


class OrderFingerprintP8Tests(TestCase):

    def setUp(self):
        self.order = Order.objects.create(
            order_no="P8-FINGERPRINT-001",
            customer_name="Client fictif",
            customer_phone="699000000",
            city="Yaounde",
            quarter="Bastos",
            address="Adresse de test",
            subtotal=20000,
            total=20000,
        )

        self.supplier = Supplier.objects.create(
            name="Commerce test empreinte",
            city="Yaounde",
            quarter="Bastos",
            pickup_address="Point de collecte fictif",
            status="active",
        )

        self.product = Product.objects.create(
            sku="P8-FINGERPRINT-SKU",
            name="Produit fictif",
            retail_price=10000,
            reseller_price=8000,
            weight_grams=750,
        )

        size = Size.objects.create(
            label="P8-FINGERPRINT-SIZE"
        )

        self.variant = Variant.objects.create(
            product=self.product,
            size=size,
            stock_qty=10,
        )

        self.item = OrderItem.objects.create(
            order=self.order,
            variant=self.variant,
            sku=self.product.sku,
            product_name=self.product.name,
            size_value=size.label,
            color_name="",
            unit_price=10000,
            qty=2,
            line_total=20000,
        )

        self.procurement = ProcurementLine.objects.create(
            order_item=self.item,
            supplier=self.supplier,
            unit_cost=6000,
        )

    def fingerprint(self):
        return calculate_order_fingerprint(self.order)

    def test_empreinte_stable(self):
        first = self.fingerprint()
        self.assertIsNotNone(first)
        self.assertEqual(len(first), 64)
        self.assertEqual(first, self.fingerprint())

    def test_changement_cout_fournisseur(self):
        before = self.fingerprint()
        self.procurement.unit_cost = 6500
        self.procurement.save(update_fields=["unit_cost"])
        self.assertNotEqual(before, self.fingerprint())

    def test_changement_poids(self):
        before = self.fingerprint()
        self.product.weight_grams = 900
        self.product.save(update_fields=["weight_grams"])
        self.assertNotEqual(before, self.fingerprint())

    def test_changement_adresse_collecte(self):
        before = self.fingerprint()
        self.supplier.pickup_address = "Autre point"
        self.supplier.save(update_fields=["pickup_address"])
        self.assertNotEqual(before, self.fingerprint())

    def test_changement_adresse_client(self):
        before = self.fingerprint()
        self.order.address = "Autre adresse"
        self.order.save(update_fields=["address"])
        self.assertNotEqual(before, self.fingerprint())

    def test_changement_quantite(self):
        before = self.fingerprint()
        self.item.qty = 3
        self.item.line_total = 30000
        self.item.save(update_fields=["qty", "line_total"])
        self.order.subtotal = 30000
        self.order.save(update_fields=["subtotal"])
        self.assertNotEqual(before, self.fingerprint())

    def test_approvisionnement_absent(self):
        self.procurement.delete()
        self.assertIsNone(self.fingerprint())

    def test_poids_inconnu(self):
        self.product.weight_grams = None
        self.product.save(update_fields=["weight_grams"])
        self.assertIsNone(self.fingerprint())


    def test_modification_frais_livraison_p9613(self):
        before = self.fingerprint()

        self.order.shipping_fee = 2000
        self.order.total = 22000
        self.order.save(
            update_fields=["shipping_fee", "total"]
        )

        self.assertNotEqual(before, self.fingerprint())

    def test_total_incoherent_p9613(self):
        self.order.total = 25000
        self.order.save(update_fields=["total"])

        self.assertIsNone(self.fingerprint())

    def test_changement_frais_sans_total_p9613(self):
        self.order.shipping_fee = 1000
        self.order.save(update_fields=["shipping_fee"])

        self.assertIsNone(self.fingerprint())

    def test_total_financier_coherent_p9613(self):
        self.order.shipping_fee = 2500
        self.order.total = 22500
        self.order.save(
            update_fields=["shipping_fee", "total"]
        )

        self.assertIsNotNone(self.fingerprint())
