from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from sourcing.models import CourierTariffVersion
from sourcing.tariff_approval import (
    approve_courier_tariff,
    archive_courier_tariff,
)


class TariffApprovalP7Tests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.director = User.objects.create_superuser(
            username="director_p7",
            email="director-p7@example.com",
            password="TemporaryTestPassword123!",
        )

        self.employee = User.objects.create_user(
            username="employee_p7",
            password="TemporaryTestPassword123!",
        )

        self.tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif approbation P7",
            version=1,
        )

    def test_approbation_direction(self):
        result = approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        self.assertEqual(result.status, "approved")
        self.assertEqual(result.approved_by, self.director)
        self.assertIsNotNone(result.approved_at)
        self.assertIsNotNone(result.valid_from)

    def test_employe_ne_peut_pas_approuver(self):
        with self.assertRaises(PermissionDenied):
            approve_courier_tariff(
                tariff_id=self.tariff.pk,
                user=self.employee,
            )

        self.tariff.refresh_from_db()
        self.assertEqual(self.tariff.status, "draft")

    def test_double_approbation_refusee(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        with self.assertRaises(ValidationError):
            approve_courier_tariff(
                tariff_id=self.tariff.pk,
                user=self.director,
            )

    def test_deux_grilles_actives_refusees(self):
        approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

        second = CourierTariffVersion.objects.create(
            courier_name=self.tariff.courier_name,
            version=2,
        )

        with self.assertRaises(ValidationError):
            approve_courier_tariff(
                tariff_id=second.pk,
                user=self.director,
            )

        second.refresh_from_db()
        self.assertEqual(second.status, "draft")

    def test_archivage_et_nouvelle_version(self):
        first = approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )
        approval_date = first.approved_at

        archived = archive_courier_tariff(
            tariff_id=first.pk,
            user=self.director,
        )

        self.assertEqual(archived.status, "archived")
        self.assertEqual(archived.approved_at, approval_date)

        second = CourierTariffVersion.objects.create(
            courier_name=self.tariff.courier_name,
            version=2,
        )

        approved = approve_courier_tariff(
            tariff_id=second.pk,
            user=self.director,
        )

        self.assertEqual(approved.status, "approved")

    def test_tarif_incoherent_refuse(self):
        self.tariff.tier_3km_fcfa = 2500
        self.tariff.tier_6km_fcfa = 1500

        # Validation métier Django.
        with self.assertRaises(ValidationError):
            self.tariff.full_clean()

        # Protection SQL, même sans appel à full_clean().
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.tariff.save()

        self.tariff.refresh_from_db()

        self.assertEqual(self.tariff.status, "draft")
        self.assertEqual(self.tariff.tier_3km_fcfa, 1000)
        self.assertEqual(self.tariff.tier_6km_fcfa, 1500)
