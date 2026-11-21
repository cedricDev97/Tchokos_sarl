from django.contrib import admin
from django.contrib.auth import get_user_model
from django.test import RequestFactory, TestCase

from sourcing.models import CourierTariffVersion


class CourierTariffAdminP7Tests(TestCase):

    def setUp(self):
        User = get_user_model()
        self.director = User.objects.create_superuser(
            username="tariff_director_p7",
            email="tariff-director@example.com",
            password="TemporaryTestPassword123!",
        )
        self.employee = User.objects.create_user(
            username="tariff_employee_p7",
            password="TemporaryTestPassword123!",
            is_staff=True,
        )
        self.admin = admin.site._registry[CourierTariffVersion]
        self.factory = RequestFactory()

    def request_as(self, user):
        request = self.factory.get("/admin/")
        request.user = user
        return request

    def test_direction_peut_consulter(self):
        request = self.request_as(self.director)
        self.assertTrue(
            self.admin.has_view_permission(request)
        )

    def test_direction_ne_peut_pas_modifier(self):
        request = self.request_as(self.director)
        self.assertFalse(
            self.admin.has_add_permission(request)
        )
        self.assertFalse(
            self.admin.has_change_permission(request)
        )
        self.assertFalse(
            self.admin.has_delete_permission(request)
        )

    def test_employe_ne_peut_pas_consulter(self):
        request = self.request_as(self.employee)
        self.assertFalse(
            self.admin.has_view_permission(request)
        )
        self.assertFalse(
            self.admin.has_module_permission(request)
        )
