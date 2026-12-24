
import re

from django.db import migrations


def make_user_nullable(apps, schema_editor):
    connection = schema_editor.connection

    if connection.vendor != "sqlite":
        raise RuntimeError("This migration is specifically for SQLite.")

    table = "recruitment_applicant"
    new_table = "recruitment_applicant_new"

    with connection.cursor() as cursor:
        # Preserve existing explicitly-created indexes.
        cursor.execute("""
            SELECT sql
            FROM sqlite_master
            WHERE type = 'index'
              AND tbl_name = %s
              AND sql IS NOT NULL
        """, [table])

        indexes = [row[0] for row in cursor.fetchall()]

        # Read the actual existing table definition.
        cursor.execute("""
            SELECT sql
            FROM sqlite_master
            WHERE type = 'table' AND name = %s
        """, [table])

        result = cursor.fetchone()

        if not result:
            raise RuntimeError("Applicant table was not found.")

        original_sql = result[0]

        # Change only the user_id NOT NULL constraint.
        new_sql = original_sql.replace(
            'CREATE TABLE "recruitment_applicant"',
            'CREATE TABLE "recruitment_applicant_new"',
            1,
        )

        new_sql, replacements = re.subn(
            r'("user_id"\s+INTEGER)\s+NOT NULL',
            r'\1',
            new_sql,
            count=1,
            flags=re.IGNORECASE,
        )

        if replacements != 1:
            raise RuntimeError(
                "Could not safely identify the user_id constraint."
            )

        # Preserve every existing column, including profile_data.
        cursor.execute(f'PRAGMA table_info("{table}")')
        columns = [row[1] for row in cursor.fetchall()]

        quoted_columns = ", ".join(
            f'"{column}"' for column in columns
        )

        # SQLite foreign keys must be disabled outside a transaction
        # while the original table is being replaced.
        cursor.execute("PRAGMA foreign_keys = OFF")

        try:
            cursor.execute(new_sql)

            cursor.execute(
                f"""
                INSERT INTO "{new_table}" ({quoted_columns})
                SELECT {quoted_columns}
                FROM "{table}"
                """
            )

            cursor.execute(f'DROP TABLE "{table}"')

            cursor.execute(
                f'ALTER TABLE "{new_table}" RENAME TO "{table}"'
            )

            # Recreate explicit indexes.
            for index_sql in indexes:
                cursor.execute(index_sql)

        finally:
            cursor.execute("PRAGMA foreign_keys = ON")


class Migration(migrations.Migration):

    atomic = False

    dependencies = [
        ("recruitment", "0006_alter_studentimportbatch_file_type"),
    ]

    operations = [
        migrations.RunPython(
            make_user_nullable,
            reverse_code=migrations.RunPython.noop,
        ),
    ]
