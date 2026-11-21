"""Contrôles des insertions après migration 0006."""

from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import (
    connection,
    IntegrityError,
    transaction,
)
from django.test import TestCase

from sourcing.models import (
    CourierTariffVersion,
    CourierTariffAuditEvent,
)


@skipUnless(
    connection.vendor == "postgresql",
    "Diagnostic PostgreSQL uniquement",
)
class TariffInsertionDiagnosticP7Tests(TestCase):

    def setUp(self):
        self.director = get_user_model().objects.create_superuser(
            username="insertion_diagnostic_p7",
            email="insertion-p7@example.com",
            password="TemporaryTestPassword123!",
        )

    def test_insertion_directe_approved_refusee(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CourierTariffVersion.objects.create(
                    courier_name="Livreur insertion directe P7",
                    version=1,
                    status="approved",
                )

        self.assertFalse(
            CourierTariffVersion.objects.filter(
                courier_name="Livreur insertion directe P7",
            ).exists()
        )

    def test_changement_direct_sans_metadata_refuse(self):
        tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur transition directe P7",
            version=1,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CourierTariffVersion.objects.filter(
                    pk=tariff.pk,
                ).update(status="approved")

        tariff.refresh_from_db()
        self.assertEqual(tariff.status, "draft")

    def test_faux_evenement_audit_encore_possible(self):
        tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur audit direct P7",
            version=1,
        )

        event = CourierTariffAuditEvent.objects.create(
            tariff=tariff,
            actor=self.director,
            action="approved",
            snapshot={"tier_3km_fcfa": 999999},
        )

        self.assertTrue(
            CourierTariffAuditEvent.objects.filter(
                pk=event.pk,
                action="approved",
            ).exists()
        )
        self.assertEqual(tariff.status, "draft")
