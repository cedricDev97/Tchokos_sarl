"""Concurrence des approbations logistiques eKAKO."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.core.exceptions import ValidationError
from django.db import (
    connection,
    connections,
    close_old_connections,
)
from django.test import TransactionTestCase

from orders import test_logistics_quote_concurrency_v1 as fixtures
from orders.logistics_quote_decision_service import (
    decide_logistics_quote,
)
from orders.logistics_quote_draft_service import (
    create_logistics_quote_draft,
)
from orders.models import LogisticsQuoteDecision


@skipUnless(
    connection.vendor == "postgresql",
    "Test réservé à PostgreSQL",
)
class LogisticsDecisionConcurrencyV1Tests(TransactionTestCase):

    setUp = fixtures.LogisticsQuoteConcurrencyV1Tests.setUp

    def test_deux_approbations_simultanees(self):
        quote = create_logistics_quote_draft(
            order_id=self.order.pk,
            user=self.director,
            courier_name="Livreur fictif",
            distance_km="7.50",
            quoted_cost_fcfa=3500,
            route_reference="P97-APPROVAL-CONCURRENT",
        )

        barrier = Barrier(2, timeout=15)

        def worker():
            close_old_connections()
            try:
                barrier.wait()

                try:
                    result = decide_logistics_quote(
                        quote_id=quote.pk,
                        user=self.director,
                        decision="approved",
                    )
                    return ("approved", result.pk)
                except ValidationError:
                    return ("rejected_by_guard", None)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(worker)
                for _ in range(2)
            ]
            results = [
                future.result(timeout=20)
                for future in futures
            ]

        statuses = sorted(
            result[0] for result in results
        )

        self.assertEqual(
            statuses,
            ["approved", "rejected_by_guard"],
        )

        decisions = LogisticsQuoteDecision.objects.filter(
            order=self.order,
            decision="approved",
        )

        self.assertEqual(decisions.count(), 1)
        self.assertEqual(
            decisions.first().quote_id,
            quote.pk,
        )


    def test_approbations_versions_differentes(self):
        first = create_logistics_quote_draft(
            order_id=self.order.pk,
            user=self.director,
            courier_name="Livreur fictif",
            distance_km="7.50",
            quoted_cost_fcfa=3500,
            route_reference="P97-VERSION-1",
        )

        second = create_logistics_quote_draft(
            order_id=self.order.pk,
            user=self.director,
            courier_name="Livreur fictif",
            distance_km="7.50",
            quoted_cost_fcfa=3600,
            route_reference="P97-VERSION-2",
        )

        barrier = Barrier(2, timeout=15)

        def worker(quote_id):
            close_old_connections()
            try:
                barrier.wait()
                try:
                    decision = decide_logistics_quote(
                        quote_id=quote_id,
                        user=self.director,
                        decision="approved",
                    )
                    return ("approved", decision.quote_id)
                except ValidationError:
                    return ("refused", quote_id)
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [
                pool.submit(worker, quote_id)
                for quote_id in (first.pk, second.pk)
            ]
            results = [
                future.result(timeout=20)
                for future in futures
            ]

        approved = [
            quote_id for status, quote_id in results
            if status == "approved"
        ]

        self.assertEqual(approved, [second.pk])
        self.assertEqual(
            LogisticsQuoteDecision.objects.filter(
                order=self.order,
                decision="approved",
            ).count(),
            1,
        )
