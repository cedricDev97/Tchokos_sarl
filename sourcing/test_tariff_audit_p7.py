from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import TestCase

from sourcing.models import CourierTariffAuditEvent
from sourcing.tariff_approval import (
    create_courier_tariff_draft,
    approve_courier_tariff,
    archive_courier_tariff,
)


class TariffAuditP7Tests(TestCase):

    def setUp(self):
        self.director = get_user_model().objects.create_superuser(
            username="audit_director_p7",
            email="audit@example.com",
            password="TemporaryTestPassword123!",
        )

    def create_draft(self):
        return create_courier_tariff_draft(
            user=self.director,
            courier_name="Livreur fictif audit",
            tier_3km_fcfa=1000,
            tier_6km_fcfa=1500,
            tier_10km_fcfa=2000,
            tier_15km_fcfa=2500,
        )

    def test_creation_journalisee(self):
        draft = self.create_draft()
        event = draft.audit_events.get(action="created")

        self.assertEqual(event.actor, self.director)
        self.assertEqual(
            event.snapshot["tier_6km_fcfa"], 1500
        )

    def test_cycle_historise(self):
        draft = self.create_draft()
        approve_courier_tariff(
            tariff_id=draft.pk, user=self.director
        )
        archive_courier_tariff(
            tariff_id=draft.pk, user=self.director
        )

        events = list(
            draft.audit_events.values_list(
                "action", flat=True
            )
        )
        self.assertEqual(
            events, ["created", "approved", "archived"]
        )

        self.assertEqual(
            CourierTariffAuditEvent.objects.count(), 3
        )

    def test_echec_non_journalise(self):
        draft = self.create_draft()

        with self.assertRaises(ValidationError):
            archive_courier_tariff(
                tariff_id=draft.pk, user=self.director
            )

        self.assertEqual(
            list(
                draft.audit_events.values_list(
                    "action", flat=True
                )
            ),
            ["created"],
        )
