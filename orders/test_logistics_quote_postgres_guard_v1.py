"""Tests PostgreSQL des protections des devis logistiques."""

from unittest import skipUnless

from django.db import DatabaseError, connection, transaction
from django.test import TestCase

from orders.models import LogisticsQuote
from orders import test_logistics_quote_draft_service_v1 as draft_tests


@skipUnless(
    connection.vendor == "postgresql",
    "Protection SQL spécifique à PostgreSQL",
)
class LogisticsQuotePostgresGuardV1Tests(TestCase):
    """Tests spécifiques aux protections PostgreSQL."""

    setUpTestData = draft_tests.LogisticsQuoteDraftServiceV1Tests.__dict__[
        "setUpTestData"
    ]
    create_draft = draft_tests.LogisticsQuoteDraftServiceV1Tests.create_draft

    def test_queryset_update_refuse(self):
        draft = self.create_draft()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LogisticsQuote.objects.filter(pk=draft.pk).update(
                    quoted_cost_fcfa=100
                )

        draft.refresh_from_db()
        self.assertEqual(draft.quoted_cost_fcfa, 3500)

    def test_queryset_delete_refuse(self):
        draft = self.create_draft()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LogisticsQuote.objects.filter(pk=draft.pk).delete()

        self.assertTrue(
            LogisticsQuote.objects.filter(pk=draft.pk).exists()
        )

    def test_deux_versions_inserables(self):
        first = self.create_draft()
        second = self.create_draft(
            quoted_cost_fcfa=4100,
            route_reference="P96-PG-V2",
        )

        self.assertEqual(first.version, 1)
        self.assertEqual(second.version, 2)
