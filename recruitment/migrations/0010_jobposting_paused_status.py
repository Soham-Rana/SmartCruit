from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('recruitment', '0009_employer_profile_and_job_owner'),
    ]

    operations = [
        migrations.AlterField(
            model_name='jobposting',
            name='status',
            field=models.CharField(
                choices=[
                    ('DRAFT_PREVIEW', 'Draft Preview'),
                    ('OPEN', 'Open'),
                    ('PAUSED', 'Paused'),
                    ('CLOSED', 'Closed'),
                ],
                default='OPEN',
                max_length=20,
            ),
        ),
    ]
