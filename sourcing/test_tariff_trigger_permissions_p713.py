"""Tests PostgreSQL des permissions des fonctions tarifaires."""

from django.db import connection
from django.test import TestCase, skipUnlessDBFeature


class TariffTriggerPermissionsP713Tests(TestCase):

    @skipUnlessDBFeature("supports_transactions")
    def test_trigger_functions_restricted(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL uniquement")

        expected = {
            "ekako_guard_tariff",
            "ekako_guard_tariff_audit",
        }

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT
                    p.proname,
                    p.prorettype::regtype::text,
                    p.prosecdef,
                    EXISTS (
                        SELECT 1
                        FROM aclexplode(
                            COALESCE(
                                p.proacl,
                                acldefault('f', p.proowner)
                            )
                        ) AS a
                        WHERE a.grantee = 0
                          AND a.privilege_type = 'EXECUTE'
                    ) AS public_execute
                FROM pg_proc p
                JOIN pg_namespace n
                  ON n.oid = p.pronamespace
                WHERE n.nspname = 'public'
                  AND p.proname IN (
                      'ekako_guard_tariff',
                      'ekako_guard_tariff_audit'
                  )
            """)

            results = cursor.fetchall()

        self.assertEqual(
            {row[0] for row in results},
            expected,
        )

        for name, return_type, security_definer, public_execute in results:
            with self.subTest(function=name):
                self.assertEqual(return_type, "trigger")
                self.assertFalse(security_definer)
                self.assertFalse(public_execute)

    def test_protection_triggers_enabled(self):
        if connection.vendor != "postgresql":
            self.skipTest("PostgreSQL uniquement")

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT c.relname, t.tgname, t.tgenabled
                FROM pg_trigger t
                JOIN pg_class c ON c.oid = t.tgrelid
                JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = 'public'
                  AND t.tgname IN (
                      'ekako_tariff_guard',
                      'ekako_tariff_audit_guard'
                  )
                  AND NOT t.tgisinternal
            """)

            results = cursor.fetchall()

        self.assertEqual(
            set(results),
            {
                (
                    "sourcing_couriertariffversion",
                    "ekako_tariff_guard",
                    "O",
                ),
                (
                    "sourcing_couriertariffauditevent",
                    "ekako_tariff_audit_guard",
                    "O",
                ),
            },
        )
