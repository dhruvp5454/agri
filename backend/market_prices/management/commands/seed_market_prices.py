"""Seed ~120 realistic SAMPLE mandi prices for offline/dev environments.

Rows are explicitly source="sample-seed"; the API marks them is_sample_data=true
so the UI never passes them off as live agmarknet data. Idempotent.
"""
import random
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.utils import timezone

from market_prices.models import MarketPrice

# crop -> typical modal price band (INR/quintal, kharif-2026 era)
CROPS = {
    "Onion": (1300, 2600),
    "Potato": (900, 1800),
    "Wheat": (2200, 2800),
    "Cotton": (6500, 8200),
    "Soybean": (4200, 5000),
    "Maize": (1900, 2400),
    "Groundnut": (5500, 6800),
    "Sugarcane": (300, 380),
    "Tomato": (1000, 2800),
    "Rice": (2900, 3600),
    "Gram": (5200, 6200),
    "Mustard": (4900, 5800),
}

# (market/mandi, district, state)
MARKETS = [
    ("Indore", "Indore", "Madhya Pradesh"),
    ("Latur", "Latur", "Maharashtra"),
    ("Pune", "Pune", "Maharashtra"),
    ("Rajkot", "Rajkot", "Gujarat"),
    ("Karnal", "Karnal", "Haryana"),
    ("Nizamabad", "Kamareddy", "Telangana"),
    ("Jalgaon", "Jalgaon", "Maharashtra"),
    ("Guntur", "Guntur", "Andhra Pradesh"),
    ("Kota", "Kota", "Rajasthan"),
    ("Bhopal", "Bhopal", "Madhya Pradesh"),
]


class Command(BaseCommand):
    help = "Seed realistic SAMPLE mandi price rows (source=sample-seed)."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=10,
                            help="Spread sample observations across the last N days (default 10).")

    def handle(self, *args, **options):
        days = max(1, options["days"])
        rng = random.Random(20261021)
        today = timezone.localdate()
        created = updated = 0
        for crop, (low, high) in CROPS.items():
            for market, district, state in MARKETS:
                base = Decimal(str(rng.uniform(low, high))).quantize(Decimal("0.01"))
                modal = base
                min_price = (modal * Decimal("0.85")).quantize(Decimal("0.01"))
                max_price = (modal * Decimal("1.18")).quantize(Decimal("0.01"))
                obs_date = today - timedelta(days=rng.randint(0, days - 1))
                _obj, was_created = MarketPrice.objects.update_or_create(
                    crop_name=crop, market=market, unit=MarketPrice.Unit.QUINTAL,
                    obs_date=obs_date,
                    defaults={
                        "state": state, "district": district,
                        "min_price": min_price, "max_price": max_price,
                        "modal_price": modal,
                        "source": MarketPrice.SOURCE_SAMPLE_SEED,
                        "fetched_at": timezone.now(),
                    },
                )
                created += was_created
                updated += not was_created
        self.stdout.write(self.style.SUCCESS(
            f"Sample mandi prices seeded: {created} created, {updated} updated "
            f"({len(CROPS) * len(MARKETS)} crop x market combos over last {days} days). "
            "All rows are source=sample-seed."
        ))
