"""Tests de zone de livraison eKAKO V1."""

import json

from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse

from catalog.models import Product, Size, Variant
from orders.models import Order, CheckoutAttempt
from orders.delivery_zone_v1 import check_delivery_zone
from sourcing.models import ProcurementLine, DeliveryTask


class DeliveryZoneRulesTests(SimpleTestCase):

    def check(self, city, quarter):
        return check_delivery_zone(
            city=city, quarter=quarter,
        )

    def test_bastos(self):
        self.assertTrue(self.check("Yaounde", "Bastos")["eligible"])

    def test_mvan(self):
        self.assertTrue(self.check("Yaounde", "Mvan")["eligible"])

    def test_nlongkak(self):
        self.assertTrue(self.check("Yaounde", "Nlongkak")["eligible"])

    def test_emana(self):
        self.assertTrue(self.check("Yaounde", "Emana")["eligible"])

    def test_accent_normalise(self):
        result = self.check("Yaoundé", "bastos")
        self.assertEqual(result["city"], "Yaounde")
        self.assertEqual(result["quarter"], "Bastos")

    def test_douala_refusee(self):
        self.assertFalse(self.check("Douala", "Akwa")["eligible"])

    def test_quartier_autre_refuse(self):
        self.assertEqual(
            self.check("Yaounde", "Autre")["reason"],
            "quarter_requires_review",
        )

    def test_valeurs_invalides(self):
        self.assertFalse(self.check(None, None)["eligible"])


@override_settings(
    EKAKO_CHECKOUT_MODE="sandbox",
    EKAKO_YAOUNDE_ONLY_CHECKOUT=True,
    EKAKO_STRICT_SUPPLIER_CHECKOUT=False,
    EKAKO_TURNSTILE_ENABLED=False,
    EKAKO_MAINTENANCE=False,
    IS_PRODUCTION=False,
)
class DeliveryZoneCheckoutTests(TestCase):

    def setUp(self):
        product = Product.objects.create(
            sku="EKAKO-ZONE-V1-001",
            name="Article fictif livraison",
            retail_price=15000,
            reseller_price=12000,
            is_active=True,
        )
        size = Size.objects.create(label="ZONE-V1-M")
        self.variant = Variant.objects.create(
            product=product, size=size, stock_qty=5,
        )
        self.sku = product.sku
        self.size = size.label

    def checkout(self, city, quarter):
        return self.client.post(
            reverse("checkout_api"),
            data=json.dumps({
                "customer": {
                    "name": "Client test",
                    "phone": "699001122",
                    "city": city,
                    "quarter": quarter,
                    "address": "Adresse fictive",
                },
                "items": [{
                    "sku": self.sku,
                    "size": self.size,
                    "qty": 1,
                }],
                "pay_method": "Paiement a la livraison (optionnel)",
            }),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY="ekako-zone-v1-test-000001",
        )

    def assert_no_order(self):
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(CheckoutAttempt.objects.count(), 0)
        self.assertEqual(ProcurementLine.objects.count(), 0)
        self.assertEqual(DeliveryTask.objects.count(), 0)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 5)

    def test_douala_bloquee(self):
        response = self.checkout("Douala", "Akwa")
        self.assertEqual(response.status_code, 400)
        self.assert_no_order()

    def test_quartier_non_valide_bloque(self):
        response = self.checkout("Yaounde", "Autre")
        self.assertEqual(response.status_code, 400)
        self.assert_no_order()

    def test_yaounde_accentue_accepte(self):
        response = self.checkout("Yaoundé", "Bastos")
        self.assertEqual(response.status_code, 200, response.content)
        order = Order.objects.get()
        self.assertEqual(order.city, "Yaounde")
        self.assertEqual(order.quarter, "Bastos")
        self.assertEqual(order.shipping_fee, 3400)

    @override_settings(EKAKO_YAOUNDE_ONLY_CHECKOUT=False)
    def test_ancien_mode_preserve(self):
        response = self.checkout("Douala", "Akwa")
        self.assertEqual(response.status_code, 200, response.content)
