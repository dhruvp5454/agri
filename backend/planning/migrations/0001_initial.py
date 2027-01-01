"""Initial planning tables: SeasonPlan, HarvestEntry, RiskFlag.

Hand-authored to be strictly app-scoped (wave 3 builds five apps in one tree
concurrently, so nothing here references or touches another app's migrations beyond
the FK dependencies below).
"""
import decimal

from django.conf import settings
from django.core import validators
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone

# Validators are referenced below through the imported module object.
MinValueValidator = validators.MinValueValidator
MaxValueValidator = validators.MaxValueValidator


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("farms", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SeasonPlan",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("crop_name", models.CharField(max_length=100)),
                ("variety", models.CharField(blank=True, max_length=100)),
                ("season", models.CharField(choices=[
                    ("kharif", "Kharif"), ("rabi", "Rabi"), ("zayed", "Zayed (Summer)"),
                    ("perennial", "Perennial"), ("other", "Other"),
                ], default="kharif", max_length=12)),
                ("area_hectares", models.DecimalField(
                    max_digits=12, decimal_places=3,
                    validators=[MinValueValidator(decimal.Decimal("0.001"))])),
                ("sown_date", models.DateField(blank=True, null=True)),
                ("expected_harvest_date", models.DateField(blank=True, null=True)),
                ("assumed_yield_q_per_ha", models.DecimalField(
                    help_text="The farmer's own yield assumption in quintals per hectare. "
                              "Required input - AgriSathi never fills this in for you.",
                    max_digits=9, decimal_places=3,
                    validators=[MinValueValidator(decimal.Decimal("0.001"))])),
                ("budget_cost", models.DecimalField(
                    blank=True, max_digits=12, decimal_places=2, null=True,
                    validators=[MinValueValidator(decimal.Decimal("0"))])),
                ("expected_price_per_quintal", models.DecimalField(
                    blank=True, max_digits=12, decimal_places=2, null=True,
                    validators=[MinValueValidator(decimal.Decimal("0"))])),
                ("status", models.CharField(choices=[
                    ("draft", "Draft"), ("active", "Active"), ("closed", "Closed"),
                ], default="draft", max_length=6)),
                ("notes", models.TextField(blank=True)),
                ("projected_total_q", models.DecimalField(
                    blank=True, max_digits=14, decimal_places=3, null=True)),
                ("projected_low_q", models.DecimalField(
                    blank=True, max_digits=14, decimal_places=3, null=True)),
                ("projected_high_q", models.DecimalField(
                    blank=True, max_digits=14, decimal_places=3, null=True)),
                ("projected_cost", models.DecimalField(
                    blank=True, max_digits=14, decimal_places=2, null=True)),
                ("projected_revenue", models.DecimalField(
                    blank=True, max_digits=14, decimal_places=2, null=True)),
                ("projected_margin", models.DecimalField(
                    blank=True, max_digits=14, decimal_places=2, null=True)),
                ("basis", models.CharField(choices=[
                    ("assumed-inputs", "Assumed inputs only"),
                    ("harvest-history", "My harvest history"),
                ], blank=True, max_length=16)),
                ("confidence", models.CharField(choices=[
                    ("low", "Low"), ("medium", "Medium"), ("high", "High"),
                ], blank=True, max_length=6)),
                ("assumptions", models.JSONField(
                    blank=True, default=list,
                    help_text="Plain-language list of every assumption the projection "
                              "rests on.")),
                ("projection_reason", models.TextField(
                    blank=True,
                    help_text="Why the band is an assumed-inputs band (e.g. no comparable "
                              "history yet).")),
                ("projection_notes", models.JSONField(
                    blank=True, default=dict,
                    help_text="Why a projection figure is null (e.g. no ledger date "
                              "window, no price).")),
                ("history_count", models.PositiveIntegerField(
                    default=0,
                    help_text="Comparable harvest records the band was derived from.")),
                ("computed_at", models.DateTimeField(blank=True, null=True)),
                ("farm", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="season_plans", to="farms.farm")),
                ("farmer", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="season_plans", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ["-created_at"],
                "indexes": [
                    models.Index(fields=["farmer", "status"],
                                 name="planning_sea_farmer__idx"),
                    models.Index(fields=["farm", "season"],
                                 name="planning_sea_farm_id_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="HarvestEntry",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("recorded_on", models.DateField(default=django.utils.timezone.localdate)),
                ("quantity_quintal", models.DecimalField(
                    max_digits=12, decimal_places=3,
                    validators=[MinValueValidator(decimal.Decimal("0.001"))])),
                ("moisture_percent", models.DecimalField(
                    blank=True, max_digits=5, decimal_places=2, null=True,
                    validators=[
                        MinValueValidator(decimal.Decimal("0")),
                        MaxValueValidator(decimal.Decimal("100")),
                    ])),
                ("sold_price_per_quintal", models.DecimalField(
                    blank=True, max_digits=12, decimal_places=2, null=True,
                    validators=[MinValueValidator(decimal.Decimal("0"))])),
                ("buyer_name", models.CharField(blank=True, max_length=200)),
                ("note", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("plan", models.ForeignKey(
                    on_delete=django.db.models.deletion.CASCADE,
                    related_name="harvest_entries", to="planning.seasonplan")),
            ],
            options={
                "ordering": ["-recorded_on", "-created_at"],
                "indexes": [
                    models.Index(fields=["plan", "-recorded_on"],
                                 name="planning_har_plan__idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="RiskFlag",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name="ID")),
                ("category", models.CharField(choices=[
                    ("weather", "Weather"), ("irrigation", "Irrigation"),
                    ("pest", "Pest / disease"), ("water", "Water"),
                    ("price", "Price"), ("operation", "Operation"),
                ], max_length=12)),
                ("severity", models.CharField(choices=[
                    ("info", "Info"), ("watch", "Watch"), ("high", "High"),
                ], default="info", max_length=8)),
                ("title", models.CharField(max_length=200)),
                ("detail", models.TextField(blank=True)),
                ("source", models.CharField(max_length=24)),
                ("detected_on", models.DateField(default=django.utils.timezone.localdate)),
                ("status", models.CharField(choices=[
                    ("open", "Open"), ("acknowledged", "Acknowledged"),
                    ("resolved", "Resolved"),
                ], default="open", max_length=13)),
                ("resolved_note", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("farm", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                    related_name="planning_risk_flags", to="farms.farm")),
                ("plan", models.ForeignKey(
                    blank=True, null=True, on_delete=django.db.models.deletion.CASCADE,
                    related_name="risk_flags", to="planning.seasonplan")),
            ],
            options={
                "ordering": ["-detected_on", "-created_at"],
                "indexes": [
                    models.Index(fields=["plan", "status"], name="planning_ris_plan__idx"),
                    models.Index(fields=["farm", "status"], name="planning_ris_farm_id_idx"),
                    models.Index(fields=["source", "status"], name="planning_ris_source__idx"),
                ],
            },
        ),
    ]
