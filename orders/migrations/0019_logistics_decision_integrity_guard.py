"""Intégrité SQL des décisions logistiques PostgreSQL."""

from django.db import migrations


FUNCTION = "public.ekako_guard_logistics_decision"


def install_guard(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    q = schema_editor.quote_name
    decision_table = q(
        apps.get_model(
            "orders", "LogisticsQuoteDecision"
        )._meta.db_table
    )
    quote_table = q(
        apps.get_model(
            "orders", "LogisticsQuote"
        )._meta.db_table
    )

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(f"""
            CREATE FUNCTION {FUNCTION}()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $ekako$
            BEGIN
                IF TG_OP = 'INSERT' THEN
                    IF NOT EXISTS (
                        SELECT 1
                        FROM {quote_table}
                        WHERE id = NEW.quote_id
                          AND order_id = NEW.order_id
                    ) THEN
                        RAISE EXCEPTION
                            'Commande incompatible avec le devis.'
                            USING ERRCODE = '23514';
                    END IF;

                    RETURN NEW;
                END IF;

                RAISE EXCEPTION
                    'Decision logistique immuable.'
                    USING ERRCODE = '23514';
            END;
            $ekako$;
        """)

        cursor.execute(f"""
            CREATE TRIGGER ekako_logdecision_guard
            BEFORE INSERT OR UPDATE OR DELETE
            ON {decision_table}
            FOR EACH ROW
            EXECUTE FUNCTION {FUNCTION}();
        """)

        cursor.execute(
            f"REVOKE EXECUTE ON FUNCTION {FUNCTION}() "
            "FROM PUBLIC"
        )


def remove_guard(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    q = schema_editor.quote_name
    table = q(
        apps.get_model(
            "orders", "LogisticsQuoteDecision"
        )._meta.db_table
    )

    with schema_editor.connection.cursor() as cursor:
        cursor.execute(
            f"DROP TRIGGER IF EXISTS "
            f"ekako_logdecision_guard ON {table}"
        )
        cursor.execute(
            f"DROP FUNCTION IF EXISTS {FUNCTION}()"
        )


class Migration(migrations.Migration):
    dependencies = [
        ("orders", "0018_logistics_quote_decision_v1"),
    ]

    operations = [
        migrations.RunPython(
            install_guard,
            reverse_code=remove_guard,
        ),
    ]
