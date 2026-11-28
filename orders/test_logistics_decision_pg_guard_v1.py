"""Protections SQL des décisions logistiques."""

from unittest import skipUnless

from django.db import DatabaseError, connection, transaction
from django.test import TestCase

from orders import test_logistics_quote_draft_service_v1 as fixtures
from orders.logistics_quote_decision_service import (
    decide_logistics_quote,
)
from orders.models import Order, LogisticsQuoteDecision


@skipUnless(
    connection.vendor == "postgresql",
    "Protection SQL spécifique à PostgreSQL",
)
class LogisticsDecisionPostgresGuardV1Tests(TestCase):
    setUpTestData = (
        fixtures.LogisticsQuoteDraftServiceV1Tests.__dict__[
            "setUpTestData"
        ]
    )
    create_draft = (
        fixtures.LogisticsQuoteDraftServiceV1Tests.create_draft
    )

    def make_decision(self):
        quote = self.create_draft()
        return decide_logistics_quote(
            quote_id=quote.pk,
            user=self.director,
            decision="approved",
        )

    def test_update_direct_refuse(self):
        record = self.make_decision()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LogisticsQuoteDecision.objects.filter(
                    pk=record.pk
                ).update(reason="Modification SQL")

        record.refresh_from_db()
        self.assertEqual(record.reason, "")

    def test_delete_direct_refuse(self):
        record = self.make_decision()

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LogisticsQuoteDecision.objects.filter(
                    pk=record.pk
                ).delete()

        self.assertTrue(
            LogisticsQuoteDecision.objects.filter(
                pk=record.pk
            ).exists()
        )

    def test_commande_incompatible_refusee(self):
        record = self.make_decision()

        other_order = Order.objects.create(
            order_no="P975-OTHER-ORDER",
            customer_name="Client test",
            customer_phone="699000002",
            city="Yaounde",
            quarter="Centre",
            address="Adresse fictive",
            subtotal=0,
            total=0,
        )

        with self.assertRaises(DatabaseError):
            with transaction.atomic():
                LogisticsQuoteDecision.objects.create(
                    quote=record.quote,
                    order=other_order,
                    decision="rejected",
                    reason="Refus test",
                    reviewed_by=self.director,
                    order_fingerprint=record.order_fingerprint,
                    snapshot={"test": True},
                )

        self.assertEqual(
            LogisticsQuoteDecision.objects.count(), 1
        )
