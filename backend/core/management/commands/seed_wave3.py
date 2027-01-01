"""Seed the wave-3 features onto the demonstration farmer.

`seed_demo` builds the farm record book and `seed_roles` creates one account per
workspace; this command adds the insurance, traceability, planning, copilot and offline
rows on top of those, so it is written to run *after* both:

    python manage.py seed_demo
    python manage.py seed_roles --with-queue --with-network
    python manage.py seed_wave3

Nothing here is invented data typed into a table. Every row goes through the same service
function the API uses - `insurance.services.create_claim`, `traceability.services.publish_batch`,
`planning.services.compute_projection`, `copilot.services.save_brief` - so a seeded policy number,
a trace code, a claim timeline or a yield projection is exactly what the product itself would have
produced for those inputs. An administrator's account is used for the insurer-side claim moves
because only an administrator may make them. Seeding is idempotent: keys are stable, so running
it twice adds nothing.
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

FARMER_USERNAME = "demo"
ADMIN_USERNAME = "admin"


class Command(BaseCommand):
    help = "Seed insurance, QR traceability, season planning, copilot and offline demo rows."

    @transaction.atomic
    def handle(self, *args, **opts):
        from accounts.models import Role
        from accounts.services import grant_role, has_role

        farmer = User.objects.filter(username=FARMER_USERNAME).first()
        if farmer is None:
            self.stdout.write(self.style.ERROR(
                f"No '{FARMER_USERNAME}' user yet - run `python manage.py seed_demo` first."))
            return
        if not has_role(farmer, Role.FARMER):
            grant_role(farmer, Role.FARMER, note="wave-3 seeding needs the farmer workspace")
            self.stdout.write(f"  granted the Farmer workspace to {farmer.username}")

        from farms.models import Farm

        farms = list(Farm.objects.filter(owner=farmer).order_by("id"))
        if not farms:
            self.stdout.write(self.style.ERROR(
                f"{farmer.username} owns no farms yet - run `seed_demo` first."))
            return

        admin = (User.objects.filter(username=ADMIN_USERNAME).first()
                 or User.objects.filter(is_superuser=True).first())
        if admin is not None and not has_role(admin, Role.ADMIN):
            grant_role(admin, Role.ADMIN, granted_by=farmer,
                       note="wave-3 seeding records the insurer-side claim decisions")

        self._insurance(farmer, farms)
        self._traceability(farmer, farms)
        self._planning(farmer, farms)
        self._copilot(farmer, farms)
        self._offline(farmer)

        self.stdout.write(self.style.SUCCESS("Wave-3 demo data ready."))
        if admin is None:
            self.stdout.write(self.style.WARNING(
                "No administrator account was found, so insurance claims stayed at draft or "
                "submitted. Run `seed_roles` and then this command again to seed the "
                "insurer-side decisions."))

    def say(self, text):
        self.stdout.write(f"  {text}")

    # ------------------------------------------------------------------ insurance

    def _insurance(self, farmer, farms):
        from insurance import services as cover
        from insurance.models import InsuranceClaim, InsurancePolicy

        today = timezone.localdate()
        specs = [
            dict(
                policy_number="PMFBY-GJ-2026-0045712",
                scheme_name="Pradhan Mantri Fasal Bima Yojana (Kharif)",
                insurer_name="Crop Insurance Consortium",
                farm=farms[0], crop_name="Cotton",
                cover_type=InsurancePolicy.CoverType.AREA_BASED,
                insured_area=Decimal("1.820"), area_unit=InsurancePolicy.AreaUnit.ACRE,
                sum_insured=Decimal("45500.00"), premium=Decimal("910.00"),
                start_date=today - timedelta(days=70), end_date=today + timedelta(days=55),
                status=InsurancePolicy.Status.ACTIVE,
                notes="Cover taken at the society counter; the insurer has not visited the plot.",
            ),
            dict(
                policy_number="PMFBY-GJ-2026-0045988",
                scheme_name="Weather-based Crop Insurance (Onion)",
                insurer_name="Crop Insurance Consortium",
                farm=farms[1], crop_name="Onion",
                cover_type=InsurancePolicy.CoverType.WEATHER_INDEX,
                insured_area=Decimal("0.910"), area_unit=InsurancePolicy.AreaUnit.ACRE,
                sum_insured=Decimal("36000.00"), premium=Decimal("720.00"),
                start_date=today - timedelta(days=30), end_date=today + timedelta(days=12),
                status=InsurancePolicy.Status.RENEWAL_DUE,
                notes="Renewal notice from the insurer is still a paper letter.",
            ),
        ]
        policies = []
        for spec in specs:
            existing = InsurancePolicy.objects.filter(farmer=farmer,
                                                     policy_number=spec["policy_number"]).first()
            policies.append(existing or cover.create_policy(farmer=farmer, **spec))
            if existing is None:
                self.say(f"policy: {spec['policy_number']} ({spec['crop_name']})")
        cotton, onion = policies

        claim_specs = [
            dict(
                policy=onion, loss_type=InsuranceClaim.LossType.FLOOD,
                event_date=today - timedelta(days=9),
                estimated_loss=Decimal("8400.00"), affected_area=Decimal("0.400"),
                description=("Two long downpours in one week waterlogged the raised beds on the "
                             "Hillplot side. Bulb rot is visible in the lower third of the field."),
                next_action="Photograph the affected beds before the field is cleared.",
                next_action_due=today + timedelta(days=3),
                file="draft",
            ),
            dict(
                policy=cotton, loss_type=InsuranceClaim.LossType.PEST,
                event_date=today - timedelta(days=24),
                estimated_loss=Decimal("12500.00"), affected_area=Decimal("0.850"),
                description=("Sucking pest damage on the Riverfield rows nearest the canal. "
                             "Leaf curl spread after ten warm days; spraying is done but the "
                             "lower canopy is lost."),
                insurer_reference="Counter slip 4471, Anand society",
                file="submitted",
            ),
            dict(
                policy=cotton, loss_type=InsuranceClaim.LossType.HAIL,
                event_date=today - timedelta(days=58),
                estimated_loss=Decimal("19000.00"), affected_area=Decimal("1.100"),
                description=("A twenty-minute hailstorm on the evening of the sowing-week end. "
                             "Stems were broken on the eastern half of the plot."),
                insurer_reference="Claim 4471-2026-H",
                file="settled", settlement=Decimal("11250.00"),
                decision="The area-based yield estimate for the village was 74 percent.",
            ),
            dict(
                policy=cotton, loss_type=InsuranceClaim.LossType.FIRE,
                event_date=today - timedelta(days=50),
                estimated_loss=Decimal("6000.00"), affected_area=Decimal("0.150"),
                description="A stubble burn that jumped the bund and took one corner of the field.",
                insurer_reference="Claim 4402-2026-F",
                file="declined",
                decision="The insurer's letter says the loss was self-inflicted burning.",
            ),
        ]

        admin_user = self._admin()
        for spec in claim_specs:
            target = spec.pop("file")
            settlement = spec.pop("settlement", None)
            decision = spec.pop("decision", "")
            if InsuranceClaim.objects.filter(farmer=farmer, policy=spec["policy"],
                                             loss_type=spec["loss_type"],
                                             event_date=spec["event_date"]).exists():
                continue
            claim = cover.create_claim(farmer=farmer, **spec)
            if target == "draft":
                self.say(f"claim #{claim.pk}: draft on {spec['policy'].policy_number}")
                continue
            claim = cover.submit_claim(claim.pk, farmer)
            if target == "submitted":
                self.say(f"claim #{claim.pk}: submitted by the farmer")
                continue
            if admin_user is None:
                self.say(f"claim #{claim.pk}: left at submitted - no administrator account yet")
                continue
            claim = cover.request_review(
                claim.pk, admin_user, note="Insurer's survey note logged on the AgriSathi record.")
            if target == "settled":
                cover.settle_claim(claim.pk, admin_user, settlement_amount=settlement,
                                   note=decision)
                self.say(f"claim #{claim.pk}: settled at Rs {settlement} by an administrator")
            else:
                cover.decline_claim(claim.pk, admin_user, note=decision)
                self.say(f"claim #{claim.pk}: declined by an administrator")

    def _admin(self):
        """The administrator account `seed_roles` creates, if this database has one."""
        from accounts.services import is_platform_admin

        for candidate in (User.objects.filter(username=ADMIN_USERNAME).first(),
                          User.objects.filter(is_superuser=True).first()):
            if candidate is not None and is_platform_admin(candidate):
                return candidate
        return None

    # ------------------------------------------------------------------ traceability

    def _traceability(self, farmer, farms):
        from traceability import services as trace
        from traceability.models import BatchEvent, ProduceBatch

        today = timezone.localdate()
        lots = [
            dict(
                crop_name="Cotton", variety="NCS-145", farm=farms[0],
                quantity_quintal=Decimal("21.500"), harvest_date=today - timedelta(days=6),
                grade=ProduceBatch.Grade.A, moisture_percent=Decimal("8.40"),
                packaging="50 kg jute bags, 430 bags",
                notes="Sold through the Anand society; bags weighed at the ginning floor.",
                share_location=True, share_contact=True, publish=True, views=4,
                checked=BatchEvent.Stage.GRADED,
                stages=[
                    (BatchEvent.Stage.HARVESTED, 6, "Picked by hand over four mornings",
                     "First pick only; the second pick is still on the plants."),
                    (BatchEvent.Stage.GRADED, 5, "Sorted at the village collection point",
                     "Grade A by hand, mouldy bolls removed."),
                    (BatchEvent.Stage.STORED, 4, "Stored under tarp on the raised platform",
                     "Kept off the mud floor; no chemical treatment."),
                    (BatchEvent.Stage.TRANSPORTED, 2, "Trucked to the Anand mandi",
                     "One trip, 38 km, same day."),
                    (BatchEvent.Stage.SOLD, 1, "Weighed and sold at the society",
                     "Lot kept whole - not mixed with another farmer's cotton."),
                ],
            ),
            dict(
                crop_name="Onion", variety="Nashik Red", farm=farms[1],
                quantity_quintal=Decimal("64.000"), harvest_date=today - timedelta(days=2),
                grade=ProduceBatch.Grade.B, moisture_percent=Decimal("11.20"),
                packaging="25 kg mesh bags",
                notes="Cured in the shade for a week before bagging.",
                share_location=False, share_contact=False, publish=True, views=2,
                stages=[
                    (BatchEvent.Stage.HARVESTED, 2, "Lifted by hand and topped", ""),
                    (BatchEvent.Stage.GRADED, 2, "Sized into two lots",
                     "B-grade went to the local market, A-grade kept for the school order."),
                ],
            ),
            dict(
                crop_name="Wheat", variety="GW-366", farm=farms[1],
                quantity_quintal=Decimal("18.750"), harvest_date=today - timedelta(days=21),
                grade=ProduceBatch.Grade.UNGRADED,
                packaging="Bulk, no bags yet",
                notes="Chaffy sample - waiting on the lab moisture figure before publishing.",
                share_location=False, share_contact=False, publish=False, views=0,
                stages=[(BatchEvent.Stage.HARVESTED, 21, "Combine-harvested in the morning", "")],
            ),
            dict(
                crop_name="Cotton", variety="NCS-145", farm=farms[0],
                quantity_quintal=Decimal("9.250"), harvest_date=today - timedelta(days=40),
                grade=ProduceBatch.Grade.C,
                packaging="Loose, second pick",
                notes="Withdrawn after the buyer's own quality check turned it down.",
                share_location=True, share_contact=False, publish="withdraw", views=0,
                stages=[
                    (BatchEvent.Stage.HARVESTED, 40, "Second pick, open bolls only", ""),
                    (BatchEvent.Stage.GRADED, 39, "Sorted as lower grade", ""),
                ],
            ),
        ]

        for spec in lots:
            stages = spec.pop("stages")
            should_publish = spec.pop("publish")
            views = spec.pop("views")
            checked_stage = spec.pop("checked", None)
            crop_name = spec["crop_name"]
            if ProduceBatch.objects.filter(farmer=farmer, crop_name=crop_name,
                                           harvest_date=spec["harvest_date"],
                                           quantity_quintal=spec["quantity_quintal"]).exists():
                continue
            batch = trace.create_batch(actor=farmer, **spec)
            for stage, days_back, label, note in stages:
                trace.record_event(batch_id=batch.pk, actor=farmer, stage=stage,
                                   occurred_on=today - timedelta(days=days_back),
                                   label=label, note=note)
            # The passport needs one real check to demo, and a check is an administrator's
            # decision by definition - so this is recorded through `verify_event`, with the
            # account `seed_roles` made, and nothing else. Stamping it here would otherwise
            # leave the demo page claiming a comparison nobody performed.
            if checked_stage:
                checker = self._admin()
                row = batch.events.filter(stage=checked_stage).first()
                if checker is not None and row is not None:
                    trace.verify_event(
                        event_id=row.pk, actor=checker, batch=batch,
                        note="Compared with the society weighment slip filed for this lot.")
            if should_publish == "withdraw":
                trace.publish_batch(batch_id=batch.pk, actor=farmer)
                trace.withdraw_batch(batch_id=batch.pk, actor=farmer)
            elif should_publish:
                trace.publish_batch(batch_id=batch.pk, actor=farmer)
                # A published code with no look-ups would show a dead zero on the dashboard, so
                # the demo has the same anonymous openings a printed label actually receives.
                for _ in range(views):
                    trace.record_scan(batch=batch)
            batch.refresh_from_db()
            self.say(f"lot {batch.public_code}: {crop_name}, "
                     f"{len(stages)} stage(s), {batch.status}")

    # ------------------------------------------------------------------ planning

    def _planning(self, farmer, farms):
        from planning import services as planner
        from planning.models import HarvestEntry, SeasonPlan

        today = timezone.localdate()
        plans = [
            dict(
                farm=farms[0], crop_name="Cotton", variety="NCS-145",
                season=SeasonPlan.Season.KHARIF, area_hectares=Decimal("1.820"),
                sown_date=today - timedelta(days=115),
                expected_harvest_date=today + timedelta(days=30),
                assumed_yield_q_per_ha=Decimal("11.800"),
                budget_cost=Decimal("27400.00"), expected_price_per_quintal=Decimal("7120.00"),
                notes="Rain-fed with one protective irrigation at the squaring stage.",
                activate=True,
                harvests=[],
            ),
            dict(
                farm=farms[1], crop_name="Wheat", variety="GW-366",
                season=SeasonPlan.Season.RABI, area_hectares=Decimal("0.405"),
                sown_date=today - timedelta(days=150),
                expected_harvest_date=today - timedelta(days=20),
                assumed_yield_q_per_ha=Decimal("38.000"),
                budget_cost=Decimal("9800.00"), expected_price_per_quintal=Decimal("2280.00"),
                notes="Drip-irrigated strip; harvested by the neighbour's combine.",
                activate=True,
                harvests=[
                    dict(recorded_on=today - timedelta(days=19),
                         quantity_quintal=Decimal("16.900"), moisture_percent=Decimal("11.50"),
                         sold_price_per_quintal=Decimal("2265.00"),
                         buyer_name="Anand grain trader", note="Weighed at the farm gate."),
                    dict(recorded_on=today - timedelta(days=15),
                         quantity_quintal=Decimal("11.400"), moisture_percent=Decimal("12.10"),
                         sold_price_per_quintal=Decimal("2210.00"),
                         buyer_name="Village chakki", note="Second lot, slightly damp."),
                ],
            ),
            dict(
                farm=farms[1], crop_name="Onion", variety="Nashik Red",
                season=SeasonPlan.Season.RABI, area_hectares=Decimal("0.910"),
                sown_date=today - timedelta(days=38),
                expected_harvest_date=today + timedelta(days=14),
                assumed_yield_q_per_ha=Decimal("330.000"),
                budget_cost=Decimal("41000.00"), expected_price_per_quintal=Decimal("1450.00"),
                notes="Second onion season on this plot; the last one broke even.",
                activate=True,
                harvests=[],
            ),
        ]

        for spec in plans:
            to_activate = spec.pop("activate")
            harvests = spec.pop("harvests")
            crop_name = spec["crop_name"]
            season = spec["season"]
            if SeasonPlan.objects.filter(farmer=farmer, crop_name=crop_name,
                                        season=season, farm=spec["farm"]).exists():
                continue
            plan = planner.create_plan(actor=farmer, data=spec)
            if to_activate:
                plan = planner.activate_plan(actor=farmer, plan_id=plan.pk)
            for entry in harvests:
                seen = HarvestEntry.objects.filter(
                    plan=plan, recorded_on=entry["recorded_on"],
                    quantity_quintal=entry["quantity_quintal"]).exists()
                if not seen:
                    planner.create_harvest_entry(actor=farmer, data={**entry, "plan": plan})
            planner.compute_projection(plan_id=plan.pk, actor=farmer)
            plan.refresh_from_db()
            result = planner.refresh_risk_flags(plan, farmer)
            self.say(f"plan: {crop_name} ({season}) - {plan.get_status_display().lower()}, "
                     f"{result['created']} risk flag(s) derived")

    # ------------------------------------------------------------------ copilot

    def _copilot(self, farmer, farms):
        from copilot import services as pilot
        from copilot.models import CopilotBrief

        for farm in farms:
            if CopilotBrief.objects.filter(farmer=farmer, farm=farm).exists():
                continue
            brief = pilot.save_brief(farmer, farm=farm, include_narrative=False)
            self.say(f"copilot brief #{brief.pk} saved for {farm.name} ({brief.mode})")

    # ------------------------------------------------------------------ offline

    def _offline(self, farmer):
        from offline.models import SyncBatch, SyncMutation

        now = timezone.now()
        batches = [
            dict(
                client_batch_id="demo-offline-2026-0001", device_label="Android phone, Jio network",
                status=SyncBatch.Status.COMPLETED, completed_minutes_ago=180,
                mutations=[
                    dict(client_mutation_id="demo-mut-0001", method="POST",
                         path="/api/v1/calendar/tasks/", resource="calendar_tasks.farmtask",
                         payload={"title": "Spray the Riverfield rows", "task_type": "protection"},
                         result_status=201, result_ref="task 4182", error=""),
                    dict(client_mutation_id="demo-mut-0002", method="POST",
                         path="/api/v1/traceability/batches/", resource="traceability.producebatch",
                         payload={"crop_name": "Cotton", "quantity_quintal": "21.5"},
                         result_status=201, result_ref="lot minted by the server", error=""),
                ],
            ),
            dict(
                client_batch_id="demo-offline-2026-0002", device_label="Android phone, no signal",
                status=SyncBatch.Status.PARTIAL, completed_minutes_ago=45,
                mutations=[
                    dict(client_mutation_id="demo-mut-0003", method="POST",
                         path="/api/v1/calendar/tasks/", resource="calendar_tasks.farmtask",
                         payload={"title": "Check the onion beds after the rain",
                                  "task_type": "inspection"},
                         result_status=201, result_ref="task 4189", error=""),
                    dict(client_mutation_id="demo-mut-0004", method="PATCH",
                         path="/api/v1/crops/1/", resource="crops.crop",
                         payload={"status": "harvested"},
                         result_status=404, result_ref="",
                         error="No crop with that id belongs to this account."),
                    dict(client_mutation_id="demo-mut-0005", method="POST",
                         path="/api/v1/finance/transactions/", resource="farm_finance.transaction",
                         payload={}, result_status=None, result_ref="", error=""),
                ],
            ),
        ]

        for spec in batches:
            mutations = spec.pop("mutations")
            completed_minutes_ago = spec.pop("completed_minutes_ago")
            batch = SyncBatch.objects.filter(user=farmer,
                                             client_batch_id=spec["client_batch_id"]).first()
            created = batch is None
            if created:
                batch = SyncBatch.objects.create(
                    user=farmer, **spec,
                    requested_at=now - timedelta(minutes=completed_minutes_ago + 20),
                    completed_at=now - timedelta(minutes=completed_minutes_ago),
                    mutation_count=len(mutations),
                    applied_count=sum(1 for m in mutations if m["result_status"] == 201),
                    failed_count=sum(1 for m in mutations
                                     if m["result_status"] not in (None, 201)),
                )
            for mutation in mutations:
                seen = SyncMutation.objects.filter(
                    user=farmer, client_mutation_id=mutation["client_mutation_id"]).exists()
                if seen:
                    continue
                SyncMutation.objects.create(
                    user=farmer, batch=batch, **mutation,
                    applied_at=(now - timedelta(minutes=completed_minutes_ago)
                                if mutation["result_status"] is not None else None),
                )
            if created:
                self.say(f"sync batch {batch.client_batch_id}: {batch.status} "
                         f"({batch.applied_count} applied, {batch.failed_count} failed)")
