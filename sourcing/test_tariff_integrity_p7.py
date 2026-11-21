from unittest import skipUnless
from django.db import connection

"""Diagnostic des chemins d'écriture non protégés.

Ces tests démontrent les limites actuelles.
Ils ne constituent PAS une validation de sécurité.
"""

from django.contrib.auth import get_user_model
from django.test import TestCase

from sourcing.models import (
    CourierTariffVersion,
    CourierTariffAuditEvent,
)
from sourcing.tariff_approval import (
    approve_courier_tariff,
    archive_courier_tariff,
)


@skipUnless(connection.vendor == "sqlite", "Diagnostic des limites SQLite uniquement")
class TariffIntegrityDiagnosticP7Tests(TestCase):

    def setUp(self):
        self.director = get_user_model().objects.create_superuser(
            username="integrity_director_p7",
            email="integrity-p7@example.com",
            password="TemporaryTestPassword123!",
        )

        self.tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif intégrité P7",
            version=1,
        )

    def test_update_contourne_verrouillage_python(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        changed = CourierTariffVersion.objects.filter(
            pk=self.tariff.pk
        ).update(tier_3km_fcfa=1100)

        self.tariff.refresh_from_db()

        self.assertEqual(changed, 1)
        self.assertEqual(self.tariff.tier_3km_fcfa, 1100)

    def test_archive_contournee_par_update(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )
        archive_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        changed = CourierTariffVersion.objects.filter(
            pk=self.tariff.pk
        ).update(status="draft")

        self.tariff.refresh_from_db()

        self.assertEqual(changed, 1)
        self.assertEqual(self.tariff.status, "draft")

    def test_journal_modifiable_par_update(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        event = CourierTariffAuditEvent.objects.get(
            tariff=self.tariff,
            action="approved",
        )

        changed = CourierTariffAuditEvent.objects.filter(
            pk=event.pk
        ).update(action="created")

        event.refresh_from_db()

        self.assertEqual(changed, 1)
        self.assertEqual(event.action, "created")
