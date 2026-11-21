from django.contrib.auth import get_user_model
from django.core.exceptions import (
    PermissionDenied,
    ValidationError,
)
from django.test import TestCase

from sourcing.models import CourierTariffVersion
from sourcing.tariff_approval import (
    create_courier_tariff_draft,
)


class TariffDraftsP7Tests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.director = User.objects.create_superuser(
            username="draft_director_p7",
            email="draft-director@example.com",
            password="TemporaryTestPassword123!",
        )

        self.employee = User.objects.create_user(
            username="draft_employee_p7",
            password="TemporaryTestPassword123!",
        )

    def create_draft(self, **changes):
        values = {
            "user": self.director,
            "courier_name": "Livreur fictif P7",
            "tier_3km_fcfa": 1000,
            "tier_6km_fcfa": 1500,
            "tier_10km_fcfa": 2000,
            "tier_15km_fcfa": 2500,
        }
        values.update(changes)
        return create_courier_tariff_draft(**values)

    def test_creation_brouillon(self):
        draft = self.create_draft()

        self.assertEqual(draft.status, "draft")
        self.assertEqual(draft.version, 1)
        self.assertIsNone(draft.approved_by)
        self.assertIsNone(draft.approved_at)

    def test_numerotation_versions(self):
        first = self.create_draft()
        second = self.create_draft(
            tier_3km_fcfa=1200
        )

        self.assertEqual(first.version, 1)
        self.assertEqual(second.version, 2)

    def test_employe_refuse(self):
        with self.assertRaises(PermissionDenied):
            self.create_draft(user=self.employee)

        self.assertEqual(
            CourierTariffVersion.objects.count(), 0
        )

    def test_tarifs_incoherents_refuses(self):
        with self.assertRaises(ValidationError):
            self.create_draft(
                tier_3km_fcfa=3000,
                tier_6km_fcfa=1500,
            )

        self.assertEqual(
            CourierTariffVersion.objects.count(), 0
        )

    def test_nouveau_brouillon_non_approuve(self):
        first = self.create_draft()

        second = self.create_draft(
            tier_3km_fcfa=1200
        )

        self.assertEqual(first.status, "draft")
        self.assertEqual(second.status, "draft")
        self.assertEqual(
            CourierTariffVersion.objects.filter(
                status="approved"
            ).count(),
            0,
        )
