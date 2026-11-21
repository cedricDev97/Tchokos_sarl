from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.contrib.auth import get_user_model
from django.db import connection, connections, close_old_connections
from django.test import TransactionTestCase

from sourcing.models import (
    CourierTariffVersion,
    CourierTariffAuditEvent,
)
from sourcing.tariff_approval import create_courier_tariff_draft


@skipUnless(
    connection.vendor == "postgresql",
    "Test de concurrence réservé à PostgreSQL",
)
class TariffConcurrencyP7Tests(TransactionTestCase):

    def test_deux_creations_simultanees(self):
        director = get_user_model().objects.create_superuser(
            username="concurrency_director_p7",
            email="concurrency-p7@example.com",
            password="TemporaryTestPassword123!",
        )

        barrier = Barrier(2)

        def worker(index):
            close_old_connections()
            try:
                user = get_user_model().objects.get(
                    pk=director.pk
                )

                barrier.wait(timeout=15)

                draft = create_courier_tariff_draft(
                    user=user,
                    courier_name="Livreur concurrence P7",
                    tier_3km_fcfa=1000 + index * 100,
                    tier_6km_fcfa=1500,
                    tier_10km_fcfa=2000,
                    tier_15km_fcfa=2500,
                )
                return draft.version
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(worker, 0)
            second = pool.submit(worker, 1)

            versions = sorted([
                first.result(timeout=30),
                second.result(timeout=30),
            ])

        self.assertEqual(versions, [1, 2])

        tariffs = CourierTariffVersion.objects.filter(
            courier_name="Livreur concurrence P7"
        )

        self.assertEqual(tariffs.count(), 2)

        self.assertEqual(
            CourierTariffAuditEvent.objects.filter(
                tariff__in=tariffs,
                action="created",
            ).count(),
            2,
        )
