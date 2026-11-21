from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from sourcing.models import CourierTariffVersion
from sourcing.tariff_approval import (
    approve_courier_tariff,
    archive_courier_tariff,
)


class CourierTariffUniqueP7Tests(TestCase):

    def setUp(self):
        self.director = get_user_model().objects.create_superuser(
            username="unique_director_p7",
            email="unique-p7@example.com",
            password="TemporaryTestPassword123!",
        )

    def approved_metadata(self):
        return {
            "status": "approved",
            "approved_by": self.director,
            "approved_at": timezone.now(),
            "valid_from": timezone.localdate(),
        }

    def test_deux_grilles_approuvees_meme_livreur_refusees(self):
        first = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif unique P7",
            version=1,
        )
        second = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif unique P7",
            version=2,
        )

        # Première approbation légitime.
        approve_courier_tariff(
            tariff_id=first.pk,
            user=self.director,
        )

        # On teste directement la contrainte SQL d'unicité,
        # avec des métadonnées valides.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CourierTariffVersion.objects.filter(
                    pk=second.pk
                ).update(**self.approved_metadata())

        second.refresh_from_db()
        self.assertEqual(second.status, "draft")

    def test_deux_livreurs_differents_autorises(self):
        first = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif A",
            version=1,
        )
        second = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif B",
            version=1,
        )

        approve_courier_tariff(
            tariff_id=first.pk,
            user=self.director,
        )
        approve_courier_tariff(
            tariff_id=second.pk,
            user=self.director,
        )

        self.assertEqual(
            CourierTariffVersion.objects.filter(
                status="approved"
            ).count(),
            2,
        )

    def test_archivage_libere_une_nouvelle_version(self):
        first = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif historique",
            version=1,
        )

        approve_courier_tariff(
            tariff_id=first.pk,
            user=self.director,
        )
        archive_courier_tariff(
            tariff_id=first.pk,
            user=self.director,
        )

        second = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif historique",
            version=2,
        )

        approved = approve_courier_tariff(
            tariff_id=second.pk,
            user=self.director,
        )

        self.assertEqual(approved.status, "approved")

        first.refresh_from_db()
        self.assertEqual(first.status, "archived")
