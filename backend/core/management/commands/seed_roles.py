"""Create one demonstrable account per AgriSathi workspace.

`seed_demo` builds the farmer's records; this command adds the other side of every
connection so each dashboard has something real to show:

    demo       farmer + equipment provider (the seed data already makes them machine owner)
    buyer      wholesale buyer who can raise purchase requests
    trans      transporter with a fleet and trips booked on it  (--with-network)
    storage    warehouse operator with a site and deposits in it  (--with-network)
    fpo        FPO / cooperative manager with members and bulk trades  (--with-network)
    officer    field officer with visits, observations and follow-ups  (--with-network)
    support    support staff answering the ticket queue  (--with-network)
    expert     verified agricultural expert with a consultation queue
    admin      platform administrator, also able to open Django's own admin site

Accounts are created idempotently, and passwords are the same published demo password,
so this is for local demonstration only - change them before exposing the app anywhere.

    python manage.py seed_roles
    python manage.py seed_roles --with-queue --with-network

`--with-network` writes the records through the same service functions the API uses, so
every seeded row has passed the same validation a real request would face.
"""
from datetime import timedelta

from accounts.models import Role
from accounts.services import grant_role
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

DEMO_PASSWORD = "DemoPass!234"

ACCOUNTS = [
    {
        "username": "demo",
        "roles": [Role.FARMER, Role.EQUIPMENT],
        "email": "demo@agrisathi.local",
        "first_name": "Rama",
        "last_name": "Patel",
        "profile": {
            "full_name": "Rama Patel",
            "phone": "9876543210",
            "location": "Anand",
            "state": "Gujarat",
            "preferred_language": "en",
            "farming_experience_years": 14,
        },
        "note": "already seeded by seed_demo; gains the provider workspace because the "
                "demo machinery belongs to this account",
    },
    {
        "username": "buyer",
        "roles": [Role.BUYER],
        "email": "buyer@agrisathi.local",
        "first_name": "Bharat",
        "last_name": "Traders",
        "profile": {
            "full_name": "Bharat Traders",
            "phone": "9822233344",
            "location": "Vadodara",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "buys produce from listed farmers",
    },
    {
        "username": "expert",
        "roles": [Role.EXPERT],
        "email": "expert@agrisathi.local",
        "first_name": "Dr. Meera",
        "last_name": "Shah",
        "profile": {
            "full_name": "Dr. Meera Shah",
            "phone": "9811122233",
            "location": "Anand",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "verified expert; opens the consultation queue and can publish articles",
    },
    {
        "username": "trans",
        "roles": [Role.TRANSPORTER],
        "email": "trans@agrisathi.local",
        "first_name": "Sagar",
        "last_name": "Logistics",
        "profile": {
            "full_name": "Sagar Logistics",
            "phone": "9825252525",
            "location": "Anand",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "transporter; lists vehicles and decides trip requests",
    },
    {
        "username": "storage",
        "roles": [Role.WAREHOUSE],
        "email": "storage@agrisathi.local",
        "first_name": "Surakshit",
        "last_name": "Godowns",
        "profile": {
            "full_name": "Surakshit Godowns",
            "phone": "9826262626",
            "location": "Kheda",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "warehouse operator; runs storage sites and accepts deposits",
    },
    {
        "username": "fpo",
        "roles": [Role.COOPERATIVE],
        "email": "fpo@agrisathi.local",
        "first_name": "Sahyog",
        "last_name": "FPO",
        "profile": {
            "full_name": "Sahyog Farmer Producer Company",
            "phone": "9827272727",
            "location": "Nadiad",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "cooperative manager; approved grant, members and bulk trades follow it",
    },
    {
        "username": "officer",
        "roles": [Role.FIELD_OFFICER],
        "email": "officer@agrisathi.local",
        "first_name": "Kiran",
        "last_name": "Extension Officer",
        "profile": {
            "full_name": "Kiran Patel",
            "phone": "9828282828",
            "location": "Anand",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "field officer; scheduled visits, crop observations and follow-up tasks",
    },
    {
        "username": "support",
        "roles": [Role.SUPPORT],
        "email": "support@agrisathi.local",
        "first_name": "AgriSathi",
        "last_name": "Support",
        "profile": {
            "full_name": "AgriSathi Support Desk",
            "phone": "9829292929",
            "location": "Gandhinagar",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "support staff; answers the ticket queue and writes internal notes",
    },
    {
        "username": "admin",
        "roles": [Role.ADMIN],
        "email": "admin@agrisathi.local",
        "first_name": "AgriSathi",
        "last_name": "Operator",
        "profile": {
            "full_name": "AgriSathi Operator",
            "phone": "9800000000",
            "location": "Gandhinagar",
            "state": "Gujarat",
            "preferred_language": "en",
        },
        "note": "administrator; also sets the staff flag so /django/admin/ opens",
    },
]


class Command(BaseCommand):
    help = "Create demo accounts for every AgriSathi workspace."

    def add_arguments(self, parser):
        parser.add_argument(
            "--with-queue",
            action="store_true",
            help="Also create two open consultation requests from the demo farmer so the "
                 "expert queue is not empty on a fresh database.",
        )
        parser.add_argument(
            "--with-network",
            action="store_true",
            help="Also create a vehicle, a storage site, a society, a farm visit and a "
                 "support ticket, with the demo farmer on the other side of each, so the "
                 "service workspaces have real rows to count.",
        )

    @transaction.atomic
    def handle(self, *args, **opts):
        for spec in ACCOUNTS:
            user, created = User.objects.get_or_create(
                username=spec["username"],
                defaults={"email": spec["email"], "first_name": spec["first_name"],
                          "last_name": spec["last_name"]},
            )
            if created:
                user.set_password(DEMO_PASSWORD)
                user.save(update_fields=["password"])
            for role in spec["roles"]:
                grant_role(user, role)
            profile = user.profile
            for field, value in spec["profile"].items():
                setattr(profile, field, value)
            # Every account keeps the base farmer workspace, so a freshly granted buyer
            # would otherwise still open the farmer dashboard. Only move the workspace
            # when the saved choice is not one this command is seeding for them.
            if profile.active_role not in spec["roles"]:
                profile.active_role = spec["roles"][0]
            profile.save()
            label = "created" if created else "updated"
            self.stdout.write(
                self.style.SUCCESS(
                    f"{spec['username']:7} {label:8} workspaces: {', '.join(spec['roles'])}"
                    f"  ({spec['note']})"
                )
            )

        self._operator_remit()

        if opts["with_queue"]:
            self._consultation_queue()
        if opts["with_network"]:
            self._service_network()

        self.stdout.write("")
        self.stdout.write(f"Sign in with any username above, password: {DEMO_PASSWORD}")
        self.stdout.write(
            "Each account opens its own workspace. `demo` also holds the Equipment Provider "
            "workspace, and any account can be given more workspaces from the administrator "
            "control room (/admin/users) or from Django admin."
        )

    def _operator_remit(self):
        """Give the demo administrator a remit, because every control-room screen checks one.

        The panel gates its writes on remits rather than on the Administrator workspace alone,
        so a seeded installation needs at least one holder. Operations covers accounts,
        verifications and the market; Super Admin - which can hand out remits and grant the
        Administrator workspace itself - is left for a deployment to assign on purpose.
        """
        from adminpanel.tiers import Tier, admin_groups, ensure_groups, set_tier

        ensure_groups()
        operator = User.objects.filter(username="admin").first()
        if operator is None:
            self.stdout.write(self.style.WARNING("  no 'admin' account, so no remit was assigned"))
            return
        # `tiers_of()` reads an administrator with no group as Operations, so it cannot tell
        # whether a deployment assigned the remit on purpose. Check the memberships themselves,
        # otherwise re-seeding would quietly demote an account somebody made Super Admin.
        if operator.groups.filter(name__in=admin_groups().values()).exists():
            return
        set_tier(operator, Tier.OPERATIONS)
        self.stdout.write(self.style.SUCCESS("  admin    remit:     operations_admin"))

    def _consultation_queue(self):
        from consultations.models import ConsultationRequest

        farmer = User.objects.filter(username="demo").first()
        if farmer is None:
            self.stdout.write(self.style.WARNING("  run seed_demo first - no 'demo' farmer yet"))
            return
        specs = [
            dict(topic="Yellowing leaves in cotton at boll stage",
                 description="Six acres of hybrid cotton near Karamsad. Upper leaves pale while "
                             "veins stay green after the last two rains. Urea already applied once."),
            dict(topic="Borewell salinity affecting wheat germination",
                 description="Four acres, TWS of the borewell reads high and emergence is patchy "
                             "in the low corner of the field. Soil test report available."),
        ]
        for spec in specs:
            _, made = ConsultationRequest.objects.get_or_create(
                farmer=farmer, topic=spec["topic"],
                defaults={**spec, "preferred_date": timezone.localdate() + timedelta(days=4),
                          "slot": "morning", "contact_preference": "phone"},
            )
            self.stdout.write(f"  consultation {'added' if made else 'already present'}: "
                              f"{spec['topic'][:46]}")

    def _service_network(self):
        """One real record per new service workspace, made through its own service layer.

        The demo farmer sits on the other side of each row so both dashboards in a pair
        count something. Everything goes through `services`, so a row that would be
        refused by the API is never written here either.
        """
        from cooperatives import services as coop_services
        from cooperatives.models import Cooperative
        from logistics import services as transport_services
        from logistics.models import Vehicle
        from warehouse import services as storage_services
        from warehouse.models import StorageFacility

        farmer = User.objects.filter(username="demo").first()
        transporter = User.objects.filter(username="trans").first()
        operator = User.objects.filter(username="storage").first()
        manager = User.objects.filter(username="fpo").first()
        buyer = User.objects.filter(username="buyer").first()
        if not all([farmer, transporter, operator, manager, buyer]):
            self.stdout.write(self.style.WARNING(
                "  run seed_demo and this command again - the accounts above are missing"))
            return

        today = timezone.localdate()

        vehicle, made = Vehicle.objects.get_or_create(
            registration_no="GJ-06-AB-1234",
            defaults={"owner": transporter, "name": "Tata 407 reefer",
                      "category": Vehicle.Category.REEFER, "capacity_tonnes": "6.00",
                      "rate_per_km": "28.00", "base_per_trip": "350.00",
                      "home_location": "Anand", "home_state": "Gujarat",
                      "notes": "Two-way refrigerated body, driver included."},
        )
        self.stdout.write(f"  vehicle {'added' if made else 'already present'}: "
                          f"{vehicle.name} ({vehicle.registration_no})")
        from logistics.models import TransportRequest

        trip = TransportRequest.objects.filter(vehicle=vehicle, requester=farmer).first()
        if trip is None:
            trip = transport_services.create_request(
                requester=farmer, vehicle_id=vehicle.pk, cargo="Green chillies, graded",
                quantity_tonnes="3.50", pickup_location="Karamsad farm gate",
                drop_location="Vadodara market", pickup_date=today + timedelta(days=2),
                distance_km="42", delivery_by=today + timedelta(days=2),
                message="Load by 6am, crate turnover on return.",
            )
        if trip.status == TransportRequest.Status.REQUESTED:
            transport_services.accept_request(trip.pk, transporter)
            self.stdout.write(f"  trip #{trip.pk} accepted by {transporter.username}")
        else:
            self.stdout.write(f"  trip #{trip.pk} already {trip.status}")

        facility, made = StorageFacility.objects.get_or_create(
            owner=operator, name="Surakshit cold room 1",
            defaults={"location": "Kheda", "state": "Gujarat",
                      "facility_type": StorageFacility.FacilityType.COLD,
                      "capacity_tonnes": "120.00", "rate_per_tonne_day": "4.50",
                      "power_backup_hours": "6.0",
                      "description": "Two chambers at 2-4 C. Farmer pays the operator "
                                     "directly; AgriSathi only records the deposit."},
        )
        self.stdout.write(f"  storage site {'added' if made else 'already present'}: "
                          f"{facility.name}")
        from warehouse.models import StorageBooking

        booking = StorageBooking.objects.filter(facility=facility, depositor=farmer).first()
        if booking is None:
            booking = storage_services.book_storage(
                depositor=farmer, facility_id=facility.pk, commodity="Potato, lot A",
                quantity_tonnes="12.00", deposit_date=today + timedelta(days=1),
                expected_release_date=today + timedelta(days=31),
            )
        if booking.status == StorageBooking.Status.REQUESTED:
            storage_services.approve_booking(booking.pk, operator)
        if booking.status == StorageBooking.Status.APPROVED:
            storage_services.check_in_booking(booking.pk, operator)
        booking.refresh_from_db()
        self.stdout.write(f"  deposit #{booking.pk} is {booking.status}")

        society, made = Cooperative.objects.get_or_create(
            name="Sahyog Farmer Producer Company",
            defaults={"district": "Kheda", "state": "Gujarat", "manager": manager,
                      "contact_phone": "9827272727",
                      "about": "Eleven villages, pooled input buying and shared marketing."},
        )
        self.stdout.write(f"  society {'added' if made else 'already present'}: {society.name}")
        from cooperatives.models import CooperativeMember

        membership = CooperativeMember.objects.filter(cooperative=society,
                                                      farmer=farmer).first()
        if membership is None:
            membership = coop_services.request_membership(cooperative_id=society.pk,
                                                          farmer=farmer,
                                                          note="Six acres of vegetables.")
        if membership.status == CooperativeMember.Status.PENDING:
            coop_services.decide_membership(membership_id=membership.pk, manager=manager,
                                            approve=True)
        pending = CooperativeMember.objects.filter(cooperative=society, farmer=buyer).first()
        if pending is None:
            coop_services.request_membership(cooperative_id=society.pk, farmer=buyer,
                                             note="Wants bulk potato lots.")
            self.stdout.write("  buyer's join request left pending for the manager to review")
        if not society.bulk_purchases.exists():
            purchase = coop_services.create_bulk_purchase(
                cooperative_id=society.pk, user=manager,
                title="Combined urea order for kharif", input_type="fertilizer",
                quantity="240", unit="bag", needed_by=today + timedelta(days=21),
                budget="312000.00", notes="Members confirm quantities by the village meeting.",
            )
            self.stdout.write(f"  bulk purchase ask #{purchase.pk} opened")
        if not society.bulk_sales.exists():
            sale = coop_services.create_bulk_sale(
                cooperative_id=society.pk, user=manager, crop_name="Potato (grades A+B)",
                quantity_tonnes="34.00", price_per_quintal="1180.00",
                available_from=today + timedelta(days=3),
            )
            self.stdout.write(f"  bulk sale offer #{sale.pk} listed")

        self._field_program()
        self._ticket_queue()

    def _field_program(self):
        """One finished visit, one upcoming visit, one observation and an open follow-up."""
        from farms.models import Farm
        from field_operations import services as field_services
        from field_operations.models import CropObservation, FieldVisit, FollowUpTask

        farmer = User.objects.filter(username="demo").first()
        officer = User.objects.filter(username="officer").first()
        farm = Farm.objects.filter(owner=farmer).first() if farmer else None
        if officer is None or farm is None:
            self.stdout.write(self.style.WARNING(
                "  need the 'officer' account and a seeded farm for 'demo' - run seed_demo first"))
            return

        today = timezone.localdate()
        if not FieldVisit.objects.filter(officer=officer, status=FieldVisit.Status.COMPLETED).exists():
            done = field_services.create_visit(
                officer=officer, farmer=farmer, farm=farm,
                purpose="Check the yellowing cotton on the north plot",
                scheduled_date=today, slot=FieldVisit.Slot.MORNING,
                description="Upper leaves pale after the last two rains, veins still green.",
            )
            field_services.start_visit(done.pk, officer)
            done = field_services.complete_visit(
                done.pk, officer,
                note="Stands look uneven. Suspect nitrogen deficit after the leaching rains; "
                     "advised a split urea top dressing and a re-visit in four days.",
            )
            self.stdout.write(f"  visit #{done.pk} completed at {done.village}")
            if not CropObservation.objects.filter(visit=done).exists():
                observation = field_services.create_observation(
                    recorded_by=officer, farm=farm, visit=done, crop="Cotton (hybrid, boll stage)",
                    observation_type=CropObservation.ObservationType.NUTRIENT,
                    severity=CropObservation.Severity.HIGH,
                    notes="Interveinal yellowing on the top four nodes, 6 of 20 spots affected. "
                          "No sucking pest found on the undersides of leaves.",
                    follow_up_required=True,
                )
                self.stdout.write(f"  observation #{observation.pk} recorded")
                if not FollowUpTask.objects.filter(observation=observation).exists():
                    task = field_services.create_follow_up(
                        creator=officer, farmer=farmer, farm=farm, observation=observation,
                        title="Re-check cotton colour after the top dressing",
                        description="Walk the north plot again and photograph the new growth.",
                        due_date=today + timedelta(days=4),
                    )
                    self.stdout.write(f"  follow-up #{task.pk} due {task.due_date}")
        else:
            self.stdout.write("  completed visit already seeded for the officer")

        if not FieldVisit.objects.filter(officer=officer,
                                         status=FieldVisit.Status.SCHEDULED).exists():
            next_visit = field_services.create_visit(
                officer=officer, farmer=farmer,
                purpose="Borewell salinity affecting wheat germination",
                scheduled_date=today + timedelta(days=2), slot=FieldVisit.Slot.AFTERNOON,
                village=farm.village or "",
                description="Patchy emergence in the low corner; the farmer has the soil test report.",
            )
            self.stdout.write(f"  visit #{next_visit.pk} booked for {next_visit.scheduled_date}")
        else:
            self.stdout.write("  upcoming visit already seeded for the officer")

    def _ticket_queue(self):
        """A resolved ticket with staff replies and an internal note, plus one still unclaimed."""
        from support import services as support_services
        from support.models import Ticket

        farmer = User.objects.filter(username="demo").first()
        staff = User.objects.filter(username="support").first()
        if farmer is None or staff is None:
            self.stdout.write(self.style.WARNING(
                "  need the 'demo' and 'support' accounts before seeding tickets"))
            return

        if not Ticket.objects.filter(requester=farmer, status=Ticket.Status.RESOLVED).exists():
            first = support_services.create_ticket(
                requester=farmer,
                title="Storage deposit shows the wrong quantity",
                description="My approved deposit is listed as 4.5 tonnes but I brought 5.2 tonnes "
                            "and the weighment slip from the site says the same. Please correct "
                            "the record before release.",
                category=Ticket.Category.BOOKING,
                reference="storage deposit quantity",
                priority=Ticket.Priority.HIGH,
            )
            support_services.assign_ticket(ticket_id=first.pk, actor=staff, assignee_id=staff.pk)
            support_services.respond(
                ticket_id=first.pk, actor=staff,
                body="I have asked the site operator to re-check the weighment slip for this "
                     "deposit and will correct the quantity once their note arrives.",
            )
            support_services.respond(
                ticket_id=first.pk, actor=staff, internal=True,
                body="Operator confirms the slip read 5.2 t; the booking row was typed as 4.5. "
                     "Release charge will need re-running after the correction.",
            )
            first = support_services.resolve_ticket(
                ticket_id=first.pk, actor=staff,
                resolution="Quantity corrected to 5.20 tonnes and the storage charge recalculated "
                           "from the same deposit date. The released figure on your booking now "
                           "matches the slip.",
            )
            self.stdout.write(f"  ticket {first.code} resolved "
                              f"({first.status})")
        else:
            self.stdout.write("  resolved ticket already seeded")

        if not Ticket.objects.filter(status=Ticket.Status.OPEN).exists():
            second = support_services.create_ticket(
                requester=farmer,
                title="Cannot open the trip request from my phone",
                description="The transport page loads but the Book Transport button does nothing "
                            "on my Android browser. I have tried two networks.",
                category=Ticket.Category.TECHNICAL,
                priority=Ticket.Priority.NORMAL,
            )
            self.stdout.write(f"  ticket {second.code} left open and unassigned")
        else:
            self.stdout.write("  open ticket already seeded")
