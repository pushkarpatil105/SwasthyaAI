"""Keep patient data behind Django's ownership and visit permission checks."""

from django.db import migrations


def restrict_direct_access(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    quote = schema_editor.quote_name
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("SELECT rolname FROM pg_roles WHERE rolname IN ('anon', 'authenticated')")
        grantees = ", ".join(["PUBLIC", *(quote(name) for name, in cursor.fetchall())])
        for model in ("SymptomCheck", "Measurement", "FollowUp", "ReportShare"):
            name = apps.get_model("screening", model)._meta.db_table
            table = quote(name)
            # Django connects as the table owner. Its JWTs are independent of
            # Supabase Auth, so direct Data API clients need no row policies.
            schema_editor.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            schema_editor.execute(f"REVOKE ALL ON TABLE {table} FROM {grantees}")
            cursor.execute(
                "SELECT n.nspname, c.relname FROM pg_class c "
                "JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE c.oid = pg_get_serial_sequence(%s, 'id')::regclass",
                [name],
            )
            sequence = cursor.fetchone()
            if sequence:
                qualified = ".".join(quote(part) for part in sequence)
                schema_editor.execute(f"REVOKE ALL ON SEQUENCE {qualified} FROM {grantees}")


class Migration(migrations.Migration):
    dependencies = [
        ("screening", "0003_symptomcheck_matches_followup_measurement_and_more"),
    ]

    # Rolling back the migration marker must never grant public access.
    operations = [migrations.RunPython(restrict_direct_access, migrations.RunPython.noop)]
