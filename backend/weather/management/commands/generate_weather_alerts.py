"""Generate model-based weather alerts from the latest cached forecast per farm.

Reads only cached WeatherRecord rows (no network), so it is cron-safe:
    manage.py generate_weather_alerts [--farm-id N]

Alerts are deduplicated per (farm, alert_type, day) and always carry the
'forecast-model (not an official emergency warning)' source disclaimer.
"""
from django.core.management.base import BaseCommand

from farms.models import Farm
from weather.models import WeatherRecord
from weather.services import evaluate_alerts_for_record


class Command(BaseCommand):
    help = "Evaluate latest cached weather forecasts and create farmer alerts + notifications."

    def add_arguments(self, parser):
        parser.add_argument("--farm-id", type=int, default=None,
                            help="Limit evaluation to one farm id.")

    def handle(self, *args, **options):
        farms = Farm.objects.all()
        if options["farm_id"]:
            farms = farms.filter(id=options["farm_id"])
        created_total = 0
        farms_seen = 0
        for farm in farms:
            record = WeatherRecord.objects.filter(farm=farm).order_by("-fetched_at").first()
            if record is None:
                continue
            farms_seen += 1
            created = evaluate_alerts_for_record(record)
            record.alerts_evaluated_at = record.alerts_evaluated_at or record.fetched_at
            record.save(update_fields=["alerts_evaluated_at", "updated_at"])
            created_total += len(created)
        if options["verbosity"] > 0:
            self.stdout.write(self.style.SUCCESS(
                f"Evaluated {farms_seen} farm(s) with cached weather; created {created_total} alert(s)."
            ))
