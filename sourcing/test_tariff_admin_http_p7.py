from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from sourcing.models import CourierTariffVersion


class TariffAdminHTTPP7Tests(TestCase):

    def setUp(self):
        User = get_user_model()

        self.director = User.objects.create_superuser(
            username="tariff_http_director",
            email="tariff-http@example.com",
            password="TemporaryTestPassword123!",
        )

        self.employee = User.objects.create_user(
            username="tariff_http_employee",
            password="TemporaryTestPassword123!",
            is_staff=True,
        )

        self.tariff = CourierTariffVersion.objects.create(
            courier_name="Livreur fictif HTTP P7",
            version=1,
        )

        self.list_url = reverse(
            "admin:sourcing_couriertariffversion_changelist"
        )
        self.add_url = reverse(
            "admin:sourcing_couriertariffversion_add"
        )
        self.change_url = reverse(
            "admin:sourcing_couriertariffversion_change",
            args=[self.tariff.pk],
        )
        self.delete_url = reverse(
            "admin:sourcing_couriertariffversion_delete",
            args=[self.tariff.pk],
        )

    def test_direction_consulte_liste(self):
        self.client.force_login(self.director)
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, 200)

    def test_direction_consulte_fiche(self):
        self.client.force_login(self.director)
        response = self.client.get(self.change_url)

        self.assertEqual(response.status_code, 200)

    def test_direction_ne_peut_pas_ajouter(self):
        self.client.force_login(self.director)

        response = self.client.get(self.add_url)
        self.assertEqual(response.status_code, 403)

    def test_direction_ne_peut_pas_modifier(self):
        self.client.force_login(self.director)

        response = self.client.post(
            self.change_url,
            {"tier_3km_fcfa": 9000},
        )

        self.assertEqual(response.status_code, 403)

        self.tariff.refresh_from_db()
        self.assertEqual(self.tariff.tier_3km_fcfa, 1000)

    def test_direction_ne_peut_pas_supprimer(self):
        self.client.force_login(self.director)

        response = self.client.post(
            self.delete_url,
            {"post": "yes"},
        )

        self.assertEqual(response.status_code, 403)
        self.assertTrue(
            CourierTariffVersion.objects.filter(
                pk=self.tariff.pk
            ).exists()
        )

    def test_employe_acces_refuse(self):
        self.client.force_login(self.employee)

        for url in [
            self.list_url,
            self.change_url,
            self.add_url,
        ]:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 403)
