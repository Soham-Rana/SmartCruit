
from django.db import migrations


def repair_applicant_schema(apps, schema_editor):
    connection = schema_editor.connection

    if connection.vendor != "sqlite":
        raise RuntimeError(
            "This repair migration is specifically for SQLite databases."
        )

    table = "recruitment_applicant"

    with connection.cursor() as cursor:
        existing_columns = {
            column.name
            for column in connection.introspection.get_table_description(
                cursor, table
            )
        }

    # Add only missing columns. ALTER TABLE preserves existing columns,
    # including profile_data, which is not part of this branch's model.
    columns_to_add = {
        "college_id": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN college_id bigint
            REFERENCES recruitment_college(id)
            DEFERRABLE INITIALLY DEFERRED
        ''',
        "degree": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN degree varchar(100) NOT NULL DEFAULT ''
        ''',
        "department": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN department varchar(100) NOT NULL DEFAULT ''
        ''',
        "graduation_year": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN graduation_year integer
            CHECK (graduation_year >= 0)
        ''',
        "cgpa": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN cgpa decimal
        ''',
        "backlogs": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN backlogs integer
            CHECK (backlogs >= 0)
        ''',
        "skills": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN skills text NOT NULL DEFAULT '[]'
            CHECK (JSON_VALID(skills) OR skills IS NULL)
        ''',
        "student_id": '''
            ALTER TABLE recruitment_applicant
            ADD COLUMN student_id varchar(50) NOT NULL DEFAULT ''
        ''',
    }

    with connection.cursor() as cursor:
        for column_name, sql in columns_to_add.items():
            if column_name not in existing_columns:
                cursor.execute(sql)
                print(f"Added column: {column_name}")

        # Django normally creates an index for ForeignKey fields.
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS
            recruitment_applicant_college_idx
            ON recruitment_applicant(college_id)
        """)


class Migration(migrations.Migration):

    dependencies = [
        (
            "recruitment",
            "0003_college_applicant_backlogs_applicant_cgpa_and_more",
        ),
    ]

    operations = [
        migrations.RunPython(
            repair_applicant_schema,
            migrations.RunPython.noop,
        ),
    ]
