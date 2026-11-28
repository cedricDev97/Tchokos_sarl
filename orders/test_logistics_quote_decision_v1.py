"""Tests du circuit humain des devis logistiques."""

from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from orders import test_logistics_quote_draft_service_v1 as fixtures
from orders.logistics_quote_decision_service import (
    decide_logistics_quote,
)
from orders.models import Order, LogisticsQuoteDecision


class LogisticsQuoteDecisionV1Tests(TestCase):
    setUpTestData = (
        fixtures.LogisticsQuoteDraftServiceV1Tests.__dict__[
            "setUpTestData"
        ]
    )
    create_draft = (
        fixtures.LogisticsQuoteDraftServiceV1Tests.create_draft
    )

    def decide(self, quote, **kwargs):
        arguments = {
            "quote_id": quote.pk,
            "user": self.director,
            "decision": "approved",
        }
        arguments.update(kwargs)
        return decide_logistics_quote(**arguments)

    def test_approbation_valide(self):
        quote = self.create_draft()
        result = self.decide(quote)

        self.assertEqual(result.decision, "approved")
        self.assertEqual(result.order_id, self.order.pk)
        self.assertEqual(result.reviewed_by, self.director)
        self.assertEqual(
            result.snapshot["estimated_contribution_fcfa"],
            7900,
        )
        self.assertFalse(
            result.snapshot["free_delivery_eligible"]
        )

    def test_refus_avec_motif(self):
        quote = self.create_draft()
        result = self.decide(
            quote,
            decision="rejected",
            reason="Tarif livreur trop élevé.",
        )
        self.assertEqual(result.decision, "rejected")

    def test_refus_sans_motif_interdit(self):
        quote = self.create_draft()
        with self.assertRaises(ValidationError):
            self.decide(quote, decision="rejected")

    def test_employe_interdit(self):
        quote = self.create_draft()
        with self.assertRaises(PermissionDenied):
            self.decide(quote, user=self.employee)

    def test_double_decision_interdite(self):
        quote = self.create_draft()
        self.decide(quote)

        with self.assertRaises(ValidationError):
            self.decide(
                quote,
                decision="rejected",
                reason="Deuxième décision",
            )

        self.assertEqual(
            LogisticsQuoteDecision.objects.count(), 1
        )

    def test_ancienne_version_non_approuvable(self):
        first = self.create_draft()
        self.create_draft(
            quoted_cost_fcfa=4100,
            route_reference="P97-NEW-ROUTE",
        )

        with self.assertRaises(ValidationError):
            self.decide(first)

    def test_devis_perime_non_approuvable(self):
        quote = self.create_draft()

        Order.objects.filter(pk=self.order.pk).update(
            shipping_fee=0,
            total=20000,
        )

        with self.assertRaises(ValidationError):
            self.decide(quote)

    def test_seconde_approbation_interdite(self):
        first = self.create_draft()
        self.decide(first)

        second = self.create_draft(
            quoted_cost_fcfa=4200,
            route_reference="P97-SECOND",
        )

        with self.assertRaises(ValidationError):
            self.decide(second)

    def test_decision_immuable(self):
        quote = self.create_draft()
        record = self.decide(quote)
        record.reason = "Modification"

        with self.assertRaises(ValidationError):
            record.save(update_fields=["reason"])

        with self.assertRaises(ValidationError):
            record.delete()


    def test_approbation_marge_negative_refusee(self):
        quote = self.create_draft(
            quoted_cost_fcfa=12000,
        )

        with self.assertRaises(ValidationError):
            self.decide(quote)

        self.assertFalse(
            LogisticsQuoteDecision.objects.exists()
        )

    def test_approbation_marge_nulle_refusee(self):
        # 23400 - 12000 - 11400 = 0 FCFA
        quote = self.create_draft(
            quoted_cost_fcfa=11400,
        )

        with self.assertRaises(ValidationError):
            self.decide(quote)

        self.assertFalse(
            LogisticsQuoteDecision.objects.exists()
        )

    def test_refus_devis_deficitaire_autorise(self):
        quote = self.create_draft(
            quoted_cost_fcfa=12000,
        )

        record = self.decide(
            quote,
            decision="rejected",
            reason="Coût de livraison non rentable.",
        )

        self.assertEqual(record.decision, "rejected")
        self.assertFalse(
            record.snapshot["free_delivery_eligible"]
        )
