from django.db import migrations


def install_guards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""
            CREATE FUNCTION ekako_guard_tariff()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                IF TG_OP = 'DELETE' THEN
                    IF OLD.status IN ('approved', 'archived') THEN
                        RAISE EXCEPTION
                            'Protected courier tariff cannot be deleted';
                    END IF;
                    RETURN OLD;
                END IF;

                IF OLD.status = 'archived' THEN
                    RAISE EXCEPTION
                        'Archived courier tariff is immutable';
                END IF;

                IF OLD.status = 'approved' THEN
                    IF NEW.status IS DISTINCT FROM 'archived'
                       OR (to_jsonb(NEW) - 'status')
                          IS DISTINCT FROM
                          (to_jsonb(OLD) - 'status') THEN
                        RAISE EXCEPTION
                            'Approved courier tariff is immutable';
                    END IF;
                END IF;

                RETURN NEW;
            END;
            $$;
        """)

        cursor.execute("""
            CREATE TRIGGER ekako_tariff_guard
            BEFORE UPDATE OR DELETE
            ON sourcing_couriertariffversion
            FOR EACH ROW
            EXECUTE FUNCTION ekako_guard_tariff();
        """)

        cursor.execute("""
            CREATE FUNCTION ekako_guard_tariff_audit()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            BEGIN
                RAISE EXCEPTION
                    'Courier tariff audit history is append-only';
            END;
            $$;
        """)

        cursor.execute("""
            CREATE TRIGGER ekako_tariff_audit_guard
            BEFORE UPDATE OR DELETE
            ON sourcing_couriertariffauditevent
            FOR EACH ROW
            EXECUTE FUNCTION ekako_guard_tariff_audit();
        """)


def remove_guards(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""
            DROP TRIGGER IF EXISTS ekako_tariff_audit_guard
            ON sourcing_couriertariffauditevent;
        """)
        cursor.execute("""
            DROP FUNCTION IF EXISTS ekako_guard_tariff_audit();
        """)
        cursor.execute("""
            DROP TRIGGER IF EXISTS ekako_tariff_guard
            ON sourcing_couriertariffversion;
        """)
        cursor.execute("""
            DROP FUNCTION IF EXISTS ekako_guard_tariff();
        """)


class Migration(migrations.Migration):
    dependencies = [
        ("sourcing", "0004_couriertariffauditevent"),
    ]

    operations = [
        migrations.RunPython(install_guards, remove_guards),
    ]
