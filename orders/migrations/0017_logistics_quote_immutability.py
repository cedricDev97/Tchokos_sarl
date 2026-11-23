"""Protection PostgreSQL des devis logistiques enregistrés.

UPDATE et DELETE interdits, INSERT autorisé.
Aucun effet sur SQLite.
"""

from django.db import migrations


FUNCTION_NAME = "public.ekako_guard_logistics_quote"


def install_guard(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    quote = schema_editor.quote_name
    table = quote(
        apps.get_model("orders", "LogisticsQuote")._meta.db_table
    )

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""
            CREATE FUNCTION public.ekako_guard_logistics_quote()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $ekako$
            BEGIN
                RAISE EXCEPTION
                    'Devis logistique immuable : nouvelle version requise.'
                    USING ERRCODE = '23514';
            END;
            $ekako$;
        """)

        cursor.execute(f"""
            CREATE TRIGGER ekako_logquote_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW
            EXECUTE FUNCTION {FUNCTION_NAME}();
        """)

        cursor.execute(
            f"REVOKE EXECUTE ON FUNCTION {FUNCTION_NAME}() "
            "FROM PUBLIC"
        )


def remove_guard(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    quote = schema_editor.quote_name
    table = quote(
        apps.get_model("orders", "LogisticsQuote")._meta.db_table
    )

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            f"DROP TRIGGER IF EXISTS "
            f"ekako_logquote_immutable ON {table}"
        )
        cursor.execute(
            f"DROP FUNCTION IF EXISTS {FUNCTION_NAME}()"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0016_logistics_quote_draft"),
    ]

    operations = [
        migrations.RunPython(
            install_guard,
            reverse_code=remove_guard,
        ),
    ]
