"""Non-blocage de l'expiration WhatsApp par les collectes protégées."""

from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from orders.models import Order
from orders import test_checkout_cycle_p6 as p6_fixtures
from orders.whatsapp_reservations import expire_whatsapp_reservations
from sourcing.models import ProcurementLine


@override_settings(
    EKAKO_CHECKOUT_MODE="whatsapp",
    EKAKO_WHATSAPP_NUMBER="237699001122",
    EKAKO_TURNSTILE_ENABLED=False,
    IS_PRODUCTION=False,
)
class WhatsAppExpirationLimitV1Tests(TestCase):

    # Réutiliser les données et le checkout déjà validés.
    setUpTestData = p6_fixtures.CheckoutCycleP6Tests.__dict__["setUpTestData"]
    checkout = p6_fixtures.CheckoutCycleP6Tests.checkout

    def test_commande_protegee_ne_bloque_pas_la_suivante(self):
        first_response = self.checkout(
            "ekako-expiration-limit-protected-001"
        )
        second_response = self.checkout(
            "ekako-expiration-limit-eligible-002"
        )

        self.assertEqual(first_response.status_code, 200)
        self.assertEqual(second_response.status_code, 200)

        first = Order.objects.get(
            order_no=first_response.json()["orderNo"]
        )
        second = Order.objects.get(
            order_no=second_response.json()["orderNo"]
        )

        now = timezone.now()

        # La première commande expire avant la seconde.
        Order.objects.filter(pk=first.pk).update(
            reservation_expires_at=now - timedelta(minutes=10)
        )
        Order.objects.filter(pk=second.pk).update(
            reservation_expires_at=now - timedelta(minutes=5)
        )

        # Simuler le statut protégé pour cibler la sélection.
        # Ce changement SQL est limité à la base temporaire.
        ProcurementLine.objects.filter(
            order_item__order=first
        ).update(status="confirmed")

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 6)

        # Une seule commande candidate peut être traitée.
        # L'ancienne version aurait sélectionné la première
        # (protégée) et retourné zéro.
        self.assertEqual(
            expire_whatsapp_reservations(limit=1),
            1,
        )

        first.refresh_from_db()
        second.refresh_from_db()
        self.variant.refresh_from_db()

        self.assertEqual(first.status, "received")
        self.assertEqual(second.status, "cancelled")
        self.assertEqual(self.variant.stock_qty, 8)

        # Deuxième exécution : aucune double restitution.
        self.assertEqual(
            expire_whatsapp_reservations(limit=1),
            0,
        )

        self.variant.refresh_from_db()
        self.assertEqual(self.variant.stock_qty, 8)
