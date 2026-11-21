from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import DatabaseError, connection, transaction
from django.test import TestCase

from sourcing.models import CourierTariffVersion, CourierTariffAuditEvent
from sourcing.tariff_approval import (
    approve_courier_tariff,
    archive_courier_tariff,
)


@skipUnless(
    connection.vendor == "postgresql",
    "Nécessite une base de test PostgreSQL",
)
class TariffPostgresGuardP7Tests(TestCase):

    def setUp(self):
        self.director = get_user_model().objects.create_superuser(
            username="postgres_guard_director",
            email="pg-guard@example.com",
            password="TemporaryTestPassword123!",
        )
        self.tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif PostgreSQL P7",
            version=1,
        )

    def test_montant_approuve_protege(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                CourierTariffVersion.objects.filter(
                    pk=self.tariff.pk
                ).update(tier_3km_fcfa=9000)

        self.tariff.refresh_from_db()
        self.assertEqual(self.tariff.tier_3km_fcfa, 1000)

    def test_grille_archivee_protegee(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )
        archive_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                CourierTariffVersion.objects.filter(
                    pk=self.tariff.pk
                ).update(status="draft")

        self.tariff.refresh_from_db()
        self.assertEqual(self.tariff.status, "archived")

    def test_journal_protege(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )
        event = CourierTariffAuditEvent.objects.get(
            tariff=self.tariff,
            action="approved",
        )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                CourierTariffAuditEvent.objects.filter(
                    pk=event.pk
                ).update(action="created")

        event.refresh_from_db()
        self.assertEqual(event.action, "approved")
