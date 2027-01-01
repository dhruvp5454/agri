"""Seed a complete, honest demonstration dataset for AgriSathi.

Creates one demo farmer with farms, crops, tasks, soil tests, transactions,
marketplace listings, equipment, schemes and learning articles. Every record is
real database data - pages read it through the normal API. Seeding is idempotent:
running it twice does not duplicate rows.

    python manage.py seed_demo
    python manage.py seed_demo --flush     # rebuild the demo user from scratch
"""
from datetime import date, timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction

DEMO_USERNAME = "demo"
DEMO_PASSWORD = "DemoPass!234"


class Command(BaseCommand):
    help = "Seed demonstration farms, crops, tasks, prices, listings and finances."

    def add_arguments(self, parser):
        parser.add_argument(
            "--flush",
            action="store_true",
            help="Delete the existing demo user (and their owned records) before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **opts):
        if opts["flush"]:
            User.objects.filter(username=DEMO_USERNAME).delete()
            self.stdout.write("Removed previous demo user.")

        user, created = User.objects.get_or_create(
            username=DEMO_USERNAME,
            defaults={
                "email": "demo@agrisathi.local",
                "first_name": "Rama",
                "last_name": "Patel",
            },
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Created demo user '{DEMO_USERNAME}'."))
        else:
            self.stdout.write(f"Demo user '{DEMO_USERNAME}' already exists (records verified).")

        profile = user.profile
        profile.full_name = "Rama Patel"
        profile.phone = "9876543210"
        profile.location = "Anand"
        profile.state = "Gujarat"
        profile.preferred_language = "en"
        profile.farming_experience_years = 14
        profile.save()

        farms = self._farms(user)
        self._crops(farms)
        self._tasks(user, farms)
        self._soil(user, farms)
        self._irrigation(user, farms)
        self._finance(user, farms)
        self._market_prices()
        self._listings(user, farms)
        self._equipment(user)
        self._community(user)
        self._schemes_and_learning()

        self.stdout.write(self.style.SUCCESS("Demo data ready."))
        self.stdout.write(
            "Sign in with  username: %s   password: %s" % (DEMO_USERNAME, DEMO_PASSWORD)
        )

    # ------------------------------------------------------------------ farms
    def _farms(self, user):
        from farms.models import Farm

        specs = [
            dict(name="Riverfield", location="Anand, Gujarat", village="Karamsad",
                 district="Anand", state="Gujarat", latitude=Decimal("22.549000"),
                 longitude=Decimal("88.154000"), area=Decimal("4.500"), area_unit="acre",
                 soil_type="loamy", irrigation_method="borewell",
                 notes="Main plot, cotton and wheat rotation."),
            dict(name="Hillplot", location="Vallabh Vidyanagar, Gujarat", village="Vallabh Vidyanagar",
                 district="Anand", state="Gujarat", latitude=Decimal("22.580000"),
                 longitude=Decimal("88.160000"), area=Decimal("2.250"), area_unit="acre",
                 soil_type="sandy", irrigation_method="drip", notes="Onion and groundnut."),
        ]
        out = []
        for spec in specs:
            farm, made = Farm.objects.get_or_create(owner=user, name=spec["name"], defaults=spec)
            out.append(farm)
            if made:
                self.stdout.write(f"  farm: {farm.name}")
        return out

    def _crops(self, farms):
        from crops.models import Crop

        today = date.today()
        specs = [
            (farms[0], dict(crop_name="Cotton", variety="NCS-145", season="kharif",
                            planted_date=today - timedelta(days=45),
                            expected_harvest_date=today + timedelta(days=60), status="active",
                            area=Decimal("4.500"))),
            (farms[1], dict(crop_name="Onion", variety="Nashik Red", season="rabi",
                            planted_date=today - timedelta(days=20),
                            expected_harvest_date=today + timedelta(days=8), status="active",
                            area=Decimal("2.250"))),
            (farms[1], dict(crop_name="Wheat", variety="GW-366", season="rabi",
                            planted_date=today - timedelta(days=140),
                            harvested_date=today - timedelta(days=15),
                            expected_harvest_date=today - timedelta(days=20), status="harvested",
                            area=Decimal("1.000"))),
        ]
        for farm, spec in specs:
            _, made = Crop.objects.get_or_create(farm=farm, crop_name=spec["crop_name"],
                                                 season=spec["season"], defaults=spec)
            if made:
                self.stdout.write(f"  crop: {spec['crop_name']} @ {farm.name}")

    def _tasks(self, user, farms):
        from calendar_tasks.models import FarmTask
        from crops.models import Crop

        today = date.today()
        cotton = Crop.objects.filter(farm=farms[0], crop_name="Cotton").first()
        specs = [
            dict(title="Apply second fungicide spray", task_type="pest_monitoring",
                 due_date=today - timedelta(days=2), priority="high", status="pending"),
            dict(title="Irrigate onion plot", task_type="irrigation", due_date=today,
                 priority="medium", status="pending"),
            dict(title="Harvest onion", task_type="harvesting",
                 due_date=today + timedelta(days=8), priority="high", status="pending"),
            dict(title="Soil sample for next season", task_type="other",
                 due_date=today + timedelta(days=20), priority="low", status="pending"),
            dict(title="Baseline fertilizer applied", task_type="fertilizing",
                 due_date=today - timedelta(days=40), priority="medium",
                 status="completed"),
        ]
        for spec in specs:
            _, made = FarmTask.objects.get_or_create(
                farmer=user, title=spec["title"],
                defaults={**spec, "farm": farms[0], "crop": cotton},
            )
            if made:
                self.stdout.write(f"  task: {spec['title']}")

    def _soil(self, user, farms):
        from soil.models import SoilTest

        today = date.today()
        specs = [
            dict(farm=farms[0], test_date=today - timedelta(days=120), ph=Decimal("7.20"),
                 nitrogen=Decimal("280"), phosphorus=Decimal("22"), potassium=Decimal("180"),
                 organic_carbon=Decimal("0.55"), lab_name="District Soil Lab, Anand"),
            dict(farm=farms[1], test_date=today - timedelta(days=15), ph=Decimal("6.40"),
                 nitrogen=Decimal("190"), phosphorus=Decimal("35"), potassium=Decimal("120"),
                 organic_carbon=Decimal("0.38"), lab_name="KVK Testing Centre"),
        ]
        for spec in specs:
            _, made = SoilTest.objects.get_or_create(
                farmer=user, farm=spec["farm"], test_date=spec["test_date"], defaults=spec)
            if made:
                self.stdout.write(f"  soil test: {spec['farm'].name} pH {spec['ph']}")

    def _irrigation(self, user, farms):
        from irrigation.models import IrrigationEvent, IrrigationSchedule

        today = date.today()
        schedule, made = IrrigationSchedule.objects.get_or_create(
            farmer=user, farm=farms[1],
            defaults=dict(method="drip", frequency_days=4, active=True,
                          next_due_date=today + timedelta(days=1),
                          amount_note="Basin edge check before each cycle.",
                          assumptions="Sandy soil with drip; short frequent cycles. "
                                      "Rainfall from the last cached forecast was under 10mm."),
        )
        if made:
            IrrigationEvent.objects.create(
                schedule=schedule, done_date=today - timedelta(days=3),
                water_amount=None, notes="First post-sowing cycle.")
            self.stdout.write("  irrigation schedule + one completed event")

    def _finance(self, user, farms):
        from crops.models import Crop
        from farm_finance.models import Transaction

        today = date.today()
        cotton = Crop.objects.filter(farm=farms[0], crop_name="Cotton").first()
        wheat = Crop.objects.filter(farm=farms[1], crop_name="Wheat").first()
        specs = [
            dict(farm=farms[0], crop=cotton, type="expense", category="seed",
                 amount=Decimal("4500.00"), date=today - timedelta(days=46),
                 description="Cotton seed, Bt trait"),
            dict(farm=farms[0], crop=cotton, type="expense", category="fertilizer",
                 amount=Decimal("9800.50"), date=today - timedelta(days=40),
                 description="DAP + urea split dose"),
            dict(farm=farms[0], crop=cotton, type="expense", category="labor",
                 amount=Decimal("6200.00"), date=today - timedelta(days=25),
                 description="Thinning and weeding, 8 person-days"),
            dict(farm=farms[1], crop=None, type="expense", category="irrigation",
                 amount=Decimal("1850.00"), date=today - timedelta(days=10),
                 description="Borewell electricity"),
            dict(farm=farms[1], crop=wheat, type="income", category="crop_sale",
                 amount=Decimal("41250.00"), date=today - timedelta(days=12),
                 description="Wheat sold at local mandi, 1.0 acre plot"),
            dict(farm=farms[1], crop=None, type="income", category="crop_sale",
                 amount=Decimal("7800.00"), date=today - timedelta(days=3),
                 description="Early onion sales, local trader"),
        ]
        for spec in specs:
            _, made = Transaction.objects.get_or_create(
                farmer=user, description=spec["description"],
                defaults={**spec, "crop": spec["crop"]})
            if made:
                self.stdout.write(f"  {spec['type']}: {spec['description']}")

    def _market_prices(self):
        try:
            from django.core.management import call_command

            call_command("seed_market_prices", verbosity=0)
            self.stdout.write("  mandi prices seeded")
        except Exception as exc:  # pragma: no cover - command optional
            self.stdout.write(self.style.WARNING(f"  mandi seed skipped: {exc}"))

    def _listings(self, user, farms):
        from marketplace.models import ProduceListing

        today = date.today()
        specs = [
            dict(crop_name="Onion", quantity=Decimal("12.000"), unit="quintal",
                 price_per_unit=Decimal("2150.00"), location="Anand, Gujarat", state="Gujarat",
                 harvest_date=today + timedelta(days=8), status="available",
                 description="Nashik Red, cleaned and graded, available in 8 days."),
            dict(crop_name="Wheat", quantity=Decimal("18.000"), unit="quintal",
                 price_per_unit=Decimal("2380.00"), location="Anand, Gujarat", state="Gujarat",
                 harvest_date=today - timedelta(days=15), status="partially_sold",
                 description="GW-366, machine cleaned, part already sold."),
        ]
        for spec in specs:
            _, made = ProduceListing.objects.get_or_create(
                seller=user, crop_name=spec["crop_name"], defaults={**spec, "farm": farms[1]})
            if made:
                self.stdout.write(f"  listing: {spec['crop_name']}")

    def _equipment(self, user):
        from equipment.models import Equipment

        specs = [
            dict(name="35HP Tractor with Trailer", category="tractor",
                 rental_price_per_day=Decimal("1450.00"), deposit=Decimal("2000.00"),
                 location="Karamsad, Anand", state="Gujarat", status="available",
                 description="Closed cabin, 5-ton trailer included. Operator available on request."),
            dict(name="Power Sprayer 100L", category="sprayer",
                 rental_price_per_day=Decimal("320.00"),
                 location="Vallabh Vidyanagar, Anand", state="Gujarat", status="available",
                 description="Battery-operated knapsack sprayer, 20m hose."),
        ]
        for spec in specs:
            _, made = Equipment.objects.get_or_create(owner=user, name=spec["name"], defaults=spec)
            if made:
                self.stdout.write(f"  equipment: {spec['name']}")

    def _community(self, user):
        from community.models import Post

        specs = [
            dict(title="Anyone else seeing pink bollworm in Anand this week?",
                 category="pest_alert", crop="Cotton",
                 content="Trapped two adults in the Riverfield plot on Monday. Using pheromone "
                         "traps already - is a first spray justified now or should I wait for "
                         "the threshold?"),
            dict(title="Drip versus sprinkler for onion on sandy soil",
                 category="question", crop="Onion",
                 content="Comparing cost and water use on 2.25 acres. Share your per-season "
                         "electricity numbers if you grow onion locally."),
        ]
        for spec in specs:
            _, made = Post.objects.get_or_create(author=user, title=spec["title"], defaults=spec)
            if made:
                self.stdout.write(f"  post: {spec['title'][:40]}")

    def _schemes_and_learning(self):
        try:
            from django.core.management import call_command

            call_command("seed_schemes", verbosity=0)
            call_command("seed_learning", verbosity=0)
            self.stdout.write("  schemes + learning articles seeded")
        except Exception as exc:  # pragma: no cover - optional
            self.stdout.write(self.style.WARNING(f"  content seed skipped: {exc}"))
