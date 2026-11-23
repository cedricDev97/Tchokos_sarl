"""Concurrence réelle des devis eKAKO sur PostgreSQL."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, close_old_connections, connections
from django.test import TransactionTestCase

from catalog.models import Product, Size, Variant
from orders.logistics_quote_draft_service import (
    create_logistics_quote_draft,
)
from orders.models import Order, OrderItem, LogisticsQuote
from sourcing.models import Supplier, ProcurementLine


@skipUnless(
    connection.vendor == "postgresql",
    "Test de concurrence réservé à PostgreSQL",
)
class LogisticsQuoteConcurrencyV1Tests(TransactionTestCase):

    def setUp(self):
        User = get_user_model()
        self.director = User.objects.create_superuser(
            username="p96_concurrency_director",
            email="p96-concurrency@example.org",
            password="Test-P96-2026!",
        )

        self.order = Order.objects.create(
            order_no="P96-CONCURRENT-001",
            customer_name="Client fictif",
            customer_phone="699000001",
            city="Yaounde",
            quarter="Bastos",
            address="Adresse fictive",
            subtotal=20000,
            shipping_fee=3400,
            total=23400,
        )

        supplier = Supplier.objects.create(
            name="Fournisseur concurrence P96",
            city="Yaounde",
            quarter="Bastos",
            pickup_address="Collecte fictive",
            status="active",
        )

        product = Product.objects.create(
            sku="P96-CONCURRENT-SKU",
            name="Produit concurrence P96",
            retail_price=10000,
            reseller_price=8000,
            weight_grams=750,
        )

        size = Size.objects.create(label="P96-CONCURRENT-M")
        variant = Variant.objects.create(
            product=product, size=size, stock_qty=10
        )

        item = OrderItem.objects.create(
            order=self.order,
            variant=variant,
            sku=product.sku,
            product_name=product.name,
            size_value=size.label,
            unit_price=10000,
            qty=2,
            line_total=20000,
        )

        ProcurementLine.objects.create(
            order_item=item,
            supplier=supplier,
            unit_cost=6000,
            status="confirmed",
        )

    def test_deux_creations_simultanees(self):
        start = Barrier(2, timeout=15)

        def worker(number):
            close_old_connections()
            try:
                start.wait()
                draft = create_logistics_quote_draft(
                    order_id=self.order.pk,
                    user=self.director,
                    courier_name="Livreur fictif",
                    distance_km="7.50",
                    quoted_cost_fcfa=3500 + number * 100,
                    route_reference=f"P96-CONCURRENT-{number}",
                )
                return draft.version
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(worker, number)
                for number in (1, 2)
            ]
            results = [
                future.result(timeout=20)
                for future in futures
            ]

        versions = list(
            LogisticsQuote.objects.filter(order=self.order)
            .order_by("version")
            .values_list("version", flat=True)
        )

        self.assertEqual(sorted(results), [1, 2])
        self.assertEqual(versions, [1, 2])
        self.assertEqual(
            LogisticsQuote.objects.filter(order=self.order).count(),
            2,
        )


    def test_modification_fournisseur_pendant_devis(self):
        """Le changement de coût attend la fin du devis."""
        from concurrent.futures import (
            ThreadPoolExecutor,
            wait,
        )
        from threading import Event
        from unittest.mock import patch

        from orders.logistics_quote_integrity import (
            check_logistics_quote_integrity,
        )
        from orders import logistics_quote_draft_service as service

        procurement = ProcurementLine.objects.get(
            order_item__order=self.order
        )

        snapshot_locked = Event()
        release_draft = Event()
        update_started = Event()

        original_economics = service.inspect_order_economics

        def pause_after_locks(order):
            snapshot_locked.set()
            if not release_draft.wait(timeout=10):
                raise TimeoutError(
                    "Attente du test de concurrence dépassée."
                )
            return original_economics(order)

        def create_worker():
            close_old_connections()
            try:
                return create_logistics_quote_draft(
                    order_id=self.order.pk,
                    user=self.director,
                    courier_name="Livreur test",
                    distance_km="7.50",
                    quoted_cost_fcfa=3500,
                    route_reference="P96-COST-LOCK",
                ).pk
            finally:
                connections.close_all()

        def update_worker():
            close_old_connections()
            try:
                with connection.cursor() as cursor:
                    cursor.execute("SET lock_timeout = '5s'")

                update_started.set()

                return ProcurementLine.objects.filter(
                    pk=procurement.pk
                ).update(unit_cost=6500)
            finally:
                connections.close_all()

        with patch.object(
            service,
            "inspect_order_economics",
            side_effect=pause_after_locks,
        ):
            with ThreadPoolExecutor(max_workers=2) as pool:
                draft_future = pool.submit(create_worker)

                try:
                    self.assertTrue(
                        snapshot_locked.wait(timeout=5),
                        "Le verrouillage n'a pas été atteint.",
                    )

                    update_future = pool.submit(update_worker)

                    self.assertTrue(
                        update_started.wait(timeout=5),
                        "La modification n'a pas démarré.",
                    )

                    finished, _ = wait(
                        [update_future],
                        timeout=0.5,
                    )

                    self.assertFalse(
                        finished,
                        "Le coût a pu être modifié "
                        "avant la fin de la transaction.",
                    )
                finally:
                    release_draft.set()

                draft_id = draft_future.result(timeout=10)
                self.assertEqual(
                    update_future.result(timeout=10),
                    1,
                )

        draft = LogisticsQuote.objects.get(pk=draft_id)
        procurement.refresh_from_db()

        self.assertEqual(procurement.unit_cost, 6500)

        integrity = check_logistics_quote_integrity(
            order=self.order,
            expected_fingerprint=draft.order_fingerprint,
        )

        self.assertFalse(integrity["valid"])
