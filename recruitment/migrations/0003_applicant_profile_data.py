
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('recruitment', '0002_applicant_parsed_resume_data_and_more'),
    ]

    operations = [
        migrations.AddField(
            model_name='applicant',
            name='profile_data',
            field=models.JSONField(
                default=dict,
                blank=True
            ),
        ),
    ]
