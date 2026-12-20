
from pathlib import Path

import pandas as pd

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from recruitment.models import City, InstitutionDirectory


class Command(BaseCommand):
    help = "Import Indian cities and colleges from a Parquet dataset."

    def add_arguments(self, parser):
        parser.add_argument(
            '--file',
            type=str,
            default=str(
                Path(settings.BASE_DIR) / 'data' / 'colleges.parquet'
            )
        )

    def handle(self, *args, **options):
        file_path = Path(options['file'])

        if not file_path.exists():
            raise CommandError(f"Dataset not found: {file_path}")

        self.stdout.write("Reading dataset...")

        try:
            df = pd.read_parquet(file_path)
        except Exception as exc:
            raise CommandError(f"Could not read Parquet file: {exc}")

        required_columns = {
            'institute_name',
            'city',
            'state',
        }

        missing = required_columns - set(df.columns)

        if missing:
            raise CommandError(
                f"Missing required columns: {', '.join(sorted(missing))}"
            )

        df = df[list(required_columns)].copy()

        for column in required_columns:
            df[column] = (
                df[column]
                .fillna('')
                .astype(str)
                .str.strip()
                .str.replace(r'\s+', ' ', regex=True)
            )

        df = df[
            (df['institute_name'] != '') &
            (df['city'] != '') &
            (df['state'] != '')
        ]

        # Remove duplicate institution/city/state combinations.
        df['_city_key'] = df['city'].str.casefold()
        df['_state_key'] = df['state'].str.casefold()
        df['_college_key'] = df['institute_name'].str.casefold()

        df = df.drop_duplicates(
            subset=['_city_key', '_state_key', '_college_key']
        )

        city_records = {}
        institution_records = []

        for row in df.itertuples(index=False):
            city_name = row.city
            state_name = row.state
            college_name = row.institute_name

            city_key = (
                city_name.casefold(),
                state_name.casefold()
            )

            city_records[city_key] = (city_name, state_name)

        self.stdout.write(
            f"Preparing {len(city_records)} city/state combinations..."
        )

        with transaction.atomic():
            existing_cities = {
                (
                    city.city_name.casefold(),
                    city.state_name.casefold()
                ): city
                for city in City.objects.all()
            }

            new_cities = []

            for key, (city_name, state_name) in city_records.items():
                if key not in existing_cities:
                    new_cities.append(
                        City(
                            city_name=city_name,
                            state_name=state_name
                        )
                    )

            City.objects.bulk_create(
                new_cities,
                ignore_conflicts=True,
                batch_size=1000
            )

            city_lookup = {
                (
                    city.city_name.casefold(),
                    city.state_name.casefold()
                ): city
                for city in City.objects.all()
            }

            existing_institutions = set(
                InstitutionDirectory.objects.values_list(
                    'city_id',
                    'college_name'
                )
            )

            # Use case-insensitive duplicate checking.
            existing_names = {
                (city_id, name.casefold())
                for city_id, name in existing_institutions
            }

            for row in df.itertuples(index=False):
                city_key = (
                    row.city.casefold(),
                    row.state.casefold()
                )

                city = city_lookup.get(city_key)

                if not city:
                    continue

                institution_key = (
                    city.id,
                    row.institute_name.casefold()
                )

                if institution_key not in existing_names:
                    institution_records.append(
                        InstitutionDirectory(
                            city=city,
                            college_name=row.institute_name
                        )
                    )
                    existing_names.add(institution_key)

            InstitutionDirectory.objects.bulk_create(
                institution_records,
                ignore_conflicts=True,
                batch_size=1000
            )

        self.stdout.write(
            self.style.SUCCESS(
                "Import completed successfully.\n"
                f"Valid dataset rows: {len(df)}\n"
                f"New cities: {len(new_cities)}\n"
                f"New institutions: {len(institution_records)}\n"
                f"Total cities in database: {City.objects.count()}\n"
                f"Total institutions in database: "
                f"{InstitutionDirectory.objects.count()}"
            )
        )
