from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from sourcing.models import CourierTariffVersion
from sourcing.tariff_approval import (
    approve_courier_tariff,
    archive_courier_tariff,
)


class TariffImmutabilityP7Tests(TestCase):

    def setUp(self):
        self.director = get_user_model().objects.create_superuser(
            username="director_immutable_p7",
            email="director-immutable@example.com",
            password="TemporaryTestPassword123!",
        )

        self.tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif verrouillé",
            version=1,
        )

    def approve(self):
        return approve_courier_tariff(
            tariff_id=self.tariff.pk,
            user=self.director,
        )

    def test_montant_approuve_non_modifiable(self):
        tariff = self.approve()
        tariff.tier_6km_fcfa = 9000

        with self.assertRaises(ValidationError):
            tariff.save()

        tariff.refresh_from_db()
        self.assertEqual(tariff.tier_6km_fcfa, 1500)

    def test_identite_livreur_verrouillee(self):
        tariff = self.approve()
        tariff.courier_name = "Autre livreur"

        with self.assertRaises(ValidationError):
            tariff.save()

    def test_archivage_autorise(self):
        tariff = self.approve()

        result = archive_courier_tariff(
            tariff_id=tariff.pk,
            user=self.director,
        )

        self.assertEqual(result.status, "archived")

    def test_archive_non_modifiable(self):
        tariff = self.approve()

        archived = archive_courier_tariff(
            tariff_id=tariff.pk,
            user=self.director,
        )

        archived.tier_3km_fcfa = 500

        with self.assertRaises(ValidationError):
            archived.save()

    def test_nouvelle_version_possible(self):
        old = self.approve()

        archive_courier_tariff(
            tariff_id=old.pk,
            user=self.director,
        )

        new = CourierTariffVersion.objects.create(
            courier_name=old.courier_name,
            version=2,
            tier_3km_fcfa=1200,
        )

        approved = approve_courier_tariff(
            tariff_id=new.pk,
            user=self.director,
        )

        self.assertEqual(approved.status, "approved")
        self.assertEqual(approved.tier_3km_fcfa, 1200)
