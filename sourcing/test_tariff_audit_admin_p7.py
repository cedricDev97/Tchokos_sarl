from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from sourcing.models import (
    CourierTariffVersion,
    CourierTariffAuditEvent,
)


class TariffAuditAdminP7Tests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.director = User.objects.create_superuser(
            username="audit_admin_director_p7",
            email="audit-admin@example.com",
            password="TemporaryTestPassword123!",
        )

        self.employee = User.objects.create_user(
            username="audit_admin_employee_p7",
            password="TemporaryTestPassword123!",
            is_staff=True,
        )

        tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif journal P7",
            version=1,
        )

        self.event = CourierTariffAuditEvent.objects.create(
            tariff=tariff,
            actor=self.director,
            action="created",
            snapshot={"tier_3km_fcfa": 1000},
        )

        prefix = "admin:sourcing_couriertariffauditevent_"

        self.list_url = reverse(prefix + "changelist")
        self.add_url = reverse(prefix + "add")
        self.change_url = reverse(
            prefix + "change", args=[self.event.pk]
        )
        self.delete_url = reverse(
            prefix + "delete", args=[self.event.pk]
        )

    def test_direction_peut_consulter(self):
        self.client.force_login(self.director)

        self.assertEqual(
            self.client.get(self.list_url).status_code, 200
        )
        self.assertEqual(
            self.client.get(self.change_url).status_code, 200
        )

    def test_direction_ne_peut_pas_ajouter(self):
        self.client.force_login(self.director)

        self.assertEqual(
            self.client.get(self.add_url).status_code, 403
        )

    def test_direction_ne_peut_pas_modifier(self):
        self.client.force_login(self.director)

        response = self.client.post(
            self.change_url,
            {"action": "archived"},
        )

        self.assertEqual(response.status_code, 403)

        self.event.refresh_from_db()
        self.assertEqual(self.event.action, "created")

    def test_direction_ne_peut_pas_supprimer(self):
        self.client.force_login(self.director)

        response = self.client.post(
            self.delete_url,
            {"post": "yes"},
        )

        self.assertEqual(response.status_code, 403)

        self.assertTrue(
            CourierTariffAuditEvent.objects.filter(
                pk=self.event.pk
            ).exists()
        )

    def test_employe_ne_peut_pas_consulter(self):
        self.client.force_login(self.employee)

        for url in [self.list_url, self.change_url]:
            with self.subTest(url=url):
                self.assertEqual(
                    self.client.get(url).status_code, 403
                )
