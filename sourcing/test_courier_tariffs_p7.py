from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from sourcing.models import CourierTariffVersion


class CourierTariffVersionTests(TestCase):

    def test_creation_brouillon(self):
        tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif P7",
            version=1,
        )

        self.assertEqual(tariff.status, "draft")
        self.assertEqual(tariff.tier_3km_fcfa, 1000)
        self.assertEqual(tariff.tier_6km_fcfa, 1500)
        self.assertEqual(tariff.tier_10km_fcfa, 2000)
        self.assertEqual(tariff.tier_15km_fcfa, 2500)
        self.assertFalse(tariff.collection_included)

    def test_versions_distinctes(self):
        first = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif P7",
            version=1,
        )
        second = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif P7",
            version=2,
        )

        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(
            CourierTariffVersion.objects.count(), 2
        )

    def test_version_dupliquee_refusee(self):
        CourierTariffVersion.objects.create(
            courier_name="Livreur fictif P7",
            version=1,
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CourierTariffVersion.objects.create(
                    courier_name="Livreur fictif P7",
                    version=1,
                )

        self.assertEqual(
            CourierTariffVersion.objects.count(), 1
        )

    def test_tarifs_decroissants_refuses(self):
        tariff = CourierTariffVersion(
            courier_name="Livreur fictif P7",
            tier_3km_fcfa=2000,
            tier_6km_fcfa=1500,
            tier_10km_fcfa=2500,
            tier_15km_fcfa=3000,
        )

        with self.assertRaises(ValidationError):
            tariff.full_clean()
