"""Restreint EXECUTE sur les fonctions trigger tarifaires.

Sur PostgreSQL uniquement. Les déclencheurs restent installés.
"""

from django.db import migrations


FUNCTIONS = (
    "public.ekako_guard_tariff()",
    "public.ekako_guard_tariff_audit()",
)


def restrict_execute(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        for function in FUNCTIONS:
            cursor.execute(
                f"REVOKE EXECUTE ON FUNCTION {function} "
                "FROM PUBLIC"
            )


def restore_execute(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    # Retour au comportement des fonctions créées dans 0005.
    with schema_editor.connection.cursor() as cursor:
        for function in FUNCTIONS:
            cursor.execute(
                f"GRANT EXECUTE ON FUNCTION {function} "
                "TO PUBLIC"
            )


class Migration(migrations.Migration):

    dependencies = [
        (
            "sourcing",
            "0006_couriertariffversion_"
            "ekako_tariff_valid_status_and_more",
        ),
    ]

    operations = [
        migrations.RunPython(
            restrict_execute,
            reverse_code=restore_execute,
        ),
    ]
