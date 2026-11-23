"""Recette V1 du contrôle fournisseur dans le checkout."""

import json

from django.test import TestCase, override_settings
from django.urls import reverse

from catalog.models import Product, Size, Variant
from orders.models import Order, CheckoutAttempt
from sourcing.models import (
    Supplier, SupplierOffer, ProcurementLine, DeliveryTask,
)


@override_settings(
    EKAKO_CHECKOUT_MODE="sandbox",
    EKAKO_STRICT_SUPPLIER_CHECKOUT=True,
    EKAKO_TURNSTILE_ENABLED=False,
    IS_PRODUCTION=False,
    EKAKO_MAINTENANCE=False,
)
class SupplierCheckoutV1Tests(TestCase):

    def setUp(self):
        self.supplier = Supplier.objects.create(
            name="Commercant test V1",
            status="active",
            city="Yaounde",
            quarter="Bastos",
            pickup_address="Collecte fictive Bastos",
        )
        self.product = Product.objects.create(
            sku="EKAKO-V1-SUP-001",
            name="Produit test commercial",
            retail_price=15000,
            reseller_price=12000,
            is_active=True,
        )
        self.size = Size.objects.create(label="V1-SUP-M")
        self.variant = Variant.objects.create(
            product=self.product,
            size=self.size,
            stock_qty=5,
        )
        self.offer = SupplierOffer.objects.create(
            product=self.product,
            supplier=self.supplier,
            purchase_price=9000,
            availability_state="reported",
        )

    def checkout(self, key="ekako-v1-supplier-key-000001"):
        return self.client.post(
            reverse("checkout_api"),
            data=json.dumps({
                "customer": {
                    "name": "Client fictif",
                    "phone": "699001122",
                    "city": "Yaounde",
                    "quarter": "Bastos",
                    "address": "Adresse fictive",
                },
                "items": [{
                    "sku": self.product.sku,
                    "size": self.size.label,
                    "qty": 2,
                }],
                "pay_method": (
                    "Paiement a la livraison (optionnel)"
                ),
            }),
            content_type="application/json",
            HTTP_IDEMPOTENCY_KEY=key,
        )

    def assert_no_order(self):
        self.assertEqual(Order.objects.count(), 0)
        self.assertEqual(CheckoutAttempt.objects.count(), 0)
        self.assertEqual(ProcurementLine.objects.count(), 0)
        self.assertEqual(DeliveryTask.objects.count(), 0)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 5)

    def test_offre_valide_commande_creee(self):
        response = self.checkout()
        self.assertEqual(response.status_code, 200, response.content)
        self.assertEqual(Order.objects.count(), 1)
        self.assertEqual(ProcurementLine.objects.count(), 1)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 3)

    def test_absence_offre_refusee(self):
        self.offer.delete()
        response = self.checkout()
        self.assertEqual(response.status_code, 400)
        self.assert_no_order()

    def test_fournisseur_inactif_refuse(self):
        self.supplier.status = "inactive"
        self.supplier.save(update_fields=["status"])
        self.assertEqual(self.checkout().status_code, 400)
        self.assert_no_order()

    def test_offre_indisponible_refusee(self):
        self.offer.availability_state = "unavailable"
        self.offer.save(update_fields=["availability_state"])
        self.assertEqual(self.checkout().status_code, 400)
        self.assert_no_order()

    def test_cout_achat_inconnu_refuse(self):
        self.offer.purchase_price = None
        self.offer.save(update_fields=["purchase_price"])
        self.assertEqual(self.checkout().status_code, 400)
        self.assert_no_order()

    def test_point_collecte_absent_refuse(self):
        self.supplier.pickup_address = ""
        self.supplier.save(update_fields=["pickup_address"])
        self.assertEqual(self.checkout().status_code, 400)
        self.assert_no_order()

    def test_disponibilite_a_verifier_autorisee(self):
        self.offer.availability_state = "to_check"
        self.offer.save(update_fields=["availability_state"])
        response = self.checkout()
        self.assertEqual(response.status_code, 200, response.content)
        line = ProcurementLine.objects.get()
        self.assertEqual(line.status, "to_confirm")

    @override_settings(EKAKO_STRICT_SUPPLIER_CHECKOUT=False)
    def test_ancien_checkout_preserve(self):
        self.offer.delete()
        response = self.checkout()
        self.assertEqual(response.status_code, 200, response.content)

    def test_rejeu_ne_decompte_pas_deux_fois(self):
        first = self.checkout()
        second = self.checkout()
        self.assertEqual(first.status_code, 200, first.content)
        self.assertEqual(second.status_code, 200, second.content)
        self.assertTrue(second.json()["idempotent"])
        self.assertEqual(Order.objects.count(), 1)
        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 3)
