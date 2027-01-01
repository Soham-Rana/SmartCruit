from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('recruitment', '0010_jobposting_paused_status'),
    ]

    operations = [
        migrations.AlterField(
            model_name='college',
            name='location',
            field=models.CharField(max_length=500),
        ),
        migrations.AddField(
            model_name='college',
            name='external_place_id',
            field=models.CharField(blank=True, db_index=True, max_length=255, null=True),
        ),
    ]
