"""Tests du service de brouillons logistiques eKAKO V1."""

from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from catalog.models import Product, Size, Variant
from orders.logistics_quote_draft_service import (
    create_logistics_quote_draft,
)
from orders.order_fingerprint import calculate_order_fingerprint
from orders.models import Order, OrderItem, LogisticsQuote
from sourcing.models import Supplier, ProcurementLine


class LogisticsQuoteDraftServiceV1Tests(TestCase):

    @classmethod
    def setUpTestData(cls):
        User = get_user_model()

        cls.director = User.objects.create_superuser(
            username="p96_director",
            email="p96_director@example.org",
            password="Test-P96-2026!",
        )
        cls.employee = User.objects.create_user(
            username="p96_employee",
            email="p96_employee@example.org",
            password="Test-P96-2026!",
        )

        cls.order = Order.objects.create(
            order_no="P96-DRAFT-001",
            customer_name="Client fictif P96",
            customer_phone="699000001",
            city="Yaounde",
            quarter="Bastos",
            address="Adresse fictive",
            subtotal=20000,
            shipping_fee=3400,
            total=23400,
        )

        cls.supplier = Supplier.objects.create(
            name="Fournisseur fictif P96",
            city="Yaounde",
            quarter="Bastos",
            pickup_address="Collecte fictive",
            status="active",
        )

        cls.product = Product.objects.create(
            sku="P96-DRAFT-SKU",
            name="Produit fictif P96",
            retail_price=10000,
            reseller_price=8000,
            weight_grams=750,
        )

        size = Size.objects.create(label="P96-M")
        variant = Variant.objects.create(
            product=cls.product,
            size=size,
            stock_qty=10,
        )

        cls.item = OrderItem.objects.create(
            order=cls.order,
            variant=variant,
            sku=cls.product.sku,
            product_name=cls.product.name,
            size_value=size.label,
            unit_price=10000,
            qty=2,
            line_total=20000,
        )

        cls.procurement = ProcurementLine.objects.create(
            order_item=cls.item,
            supplier=cls.supplier,
            unit_cost=6000,
            status="confirmed",
        )

    def create_draft(self, **overrides):
        data = {
            "order_id": self.order.pk,
            "user": self.director,
            "courier_name": "Livreur fictif P96",
            "distance_km": "7.50",
            "quoted_cost_fcfa": 3500,
            "route_reference": "P96-ROUTE-001",
        }
        data.update(overrides)
        return create_logistics_quote_draft(**data)

    def test_premier_devis_version_1(self):
        draft = self.create_draft()

        self.assertEqual(draft.version, 1)
        self.assertEqual(draft.status, "draft")
        self.assertEqual(draft.quoted_cost_fcfa, 3500)
        self.assertEqual(draft.distance_km, Decimal("7.50"))
        self.assertEqual(draft.pickup_count, 1)
        self.assertEqual(draft.weight_grams, 1500)
        self.assertEqual(draft.prepared_by, self.director)

    def test_deux_versions_conservees(self):
        first = self.create_draft()
        second = self.create_draft(
            quoted_cost_fcfa=4100,
            route_reference="P96-ROUTE-002",
        )

        first.refresh_from_db()

        self.assertEqual((first.version, second.version), (1, 2))
        self.assertEqual(first.quoted_cost_fcfa, 3500)
        self.assertEqual(second.quoted_cost_fcfa, 4100)
        self.assertEqual(
            LogisticsQuote.objects.filter(order=self.order).count(),
            2,
        )

    def test_empreinte_calculee_sur_commande(self):
        draft = self.create_draft()
        self.assertEqual(
            draft.order_fingerprint,
            calculate_order_fingerprint(self.order),
        )

    def test_cout_fournisseur_change_nouvelle_empreinte(self):
        first = self.create_draft()

        self.procurement.unit_cost = 6500
        self.procurement.save(update_fields=["unit_cost"])

        second = self.create_draft(
            route_reference="P96-ROUTE-CHANGED",
        )

        self.assertNotEqual(
            first.order_fingerprint,
            second.order_fingerprint,
        )
        self.assertEqual(second.version, 2)

    def test_employe_non_autorise(self):
        with self.assertRaises(PermissionDenied):
            self.create_draft(user=self.employee)

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_cout_nul_refuse(self):
        with self.assertRaises(ValidationError):
            self.create_draft(quoted_cost_fcfa=0)

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_cout_booleen_refuse(self):
        with self.assertRaises(ValidationError):
            self.create_draft(quoted_cost_fcfa=True)

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_distance_invalide(self):
        for distance in ("NaN", "0", "-1", "1.234", True):
            with self.subTest(distance=distance):
                with self.assertRaises(ValidationError):
                    self.create_draft(distance_km=distance)

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_reference_trajet_absente(self):
        with self.assertRaises(ValidationError):
            self.create_draft(route_reference=" ")

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_poids_produit_inconnu(self):
        self.product.weight_grams = 0
        self.product.save(update_fields=["weight_grams"])

        with self.assertRaises(ValidationError):
            self.create_draft()

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_fournisseur_absent(self):
        self.procurement.supplier = None
        self.procurement.status = "unassigned"
        self.procurement.save(update_fields=["supplier", "status"])

        with self.assertRaises(ValidationError):
            self.create_draft()

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_commande_annulee_refusee(self):
        self.order.status = "cancelled"
        self.order.save(update_fields=["status"])

        with self.assertRaises(ValidationError):
            self.create_draft()

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_commande_inexistante(self):
        with self.assertRaises(Order.DoesNotExist):
            self.create_draft(order_id=999999999)

        self.assertFalse(LogisticsQuote.objects.exists())

    def test_devis_enregistre_non_modifiable(self):
        draft = self.create_draft()
        draft.quoted_cost_fcfa = 100

        with self.assertRaises(ValidationError):
            draft.save(update_fields=["quoted_cost_fcfa"])

        draft.refresh_from_db()
        self.assertEqual(draft.quoted_cost_fcfa, 3500)

    def test_devis_non_supprimable_directement(self):
        draft = self.create_draft()

        with self.assertRaises(ValidationError):
            draft.delete()

        self.assertTrue(
            LogisticsQuote.objects.filter(pk=draft.pk).exists()
        )

    def test_nouvelle_version_autorisee(self):
        first = self.create_draft()
        second = self.create_draft(
            quoted_cost_fcfa=4200,
            route_reference="P96-REVISION-002",
        )

        self.assertEqual(first.version, 1)
        self.assertEqual(second.version, 2)

        first.refresh_from_db()
        self.assertEqual(first.quoted_cost_fcfa, 3500)


    def test_frais_livraison_modifies_invalident_devis(self):
        from orders.logistics_quote_integrity import (
            check_logistics_quote_integrity,
        )

        draft = self.create_draft()

        # Simulation d'une modification externe à l'instance
        # self.order déjà chargée en mémoire.
        Order.objects.filter(pk=self.order.pk).update(
            shipping_fee=0,
            total=20000,
        )

        result = check_logistics_quote_integrity(
            order=self.order,
            expected_fingerprint=draft.order_fingerprint,
        )

        self.assertFalse(result["valid"])
        self.assertEqual(result["reason"], "order_changed")
        self.assertFalse(result["free_delivery_eligible"])
