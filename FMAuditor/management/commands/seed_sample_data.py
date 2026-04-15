"""Management command to populate the database with realistic fake audit data.

Usage:
    python manage.py seed_sample_data           # add 10 sample audits
    python manage.py seed_sample_data --clear   # wipe all data first, then seed
    python manage.py seed_sample_data --count 5 # seed N audits

Photos are NOT created (media files are gitignored).  The Container.photo
field is left blank so the app can still be browsed at the list/check/summary
views without needing actual image files on disk.

All customer names, auditor names, and weight values are fictional.
"""

import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand

from FMAuditor.models import Audit, AuditOutput, Container


# ---------------------------------------------------------------------------
# Fake data tables
# ---------------------------------------------------------------------------

CUSTOMERS = [
    "Greenleaf Co-working",
    "Northside Cafe",
    "Metro Office Hub",
    "The Brasserie",
    "Harbour Tech Campus",
    "Bloom Florist",
    "Eastside Hotel",
    "Riverside School",
    "City Gym & Spa",
    "Apex Retail Park",
    "Waverly Publishing",
    "Urban Bites Kitchen",
]

AUDITORS = [
    "Mateusz Kozinski",
    "Sam Rivera",
    "Jordan Lee",
    "Alex Patel",
]

# Weights (grams) that feel realistic for bag/bin audits
BAG_WEIGHT_RANGE = (800, 4500)
BIN_WEIGHT_RANGE = (5000, 25000)

# Stream mix per audit — more realistic than fully random
STREAM_PROFILES = [
    ["DMR", "DMR", "DMR", "GW", "GW"],
    ["DMR", "DMR", "GW", "GW", "Cardboard"],
    ["DMR", "GW", "GW", "Coffee or Food", "Coffee or Food"],
    ["Single Stream", "Single Stream", "GW", "GW", "Cardboard"],
    ["DMR", "DMR", "DMR", "GW", "Coffee or Food"],
]

# Materials that are "correct" per stream (main recyclables)
CORRECT_BY_STREAM: dict[str, list[str]] = {
    "DMR": ["Paper", "Cardboard", "Cans", "PET", "Beverage Cartons"],
    "GW": ["Food or Coffee", "Textiles", "Paper", "Cardboard"],
    "Coffee or Food": ["Food or Coffee"],
    "Cardboard": ["Cardboard"],
    "Single Stream": ["Paper", "Cans", "PET", "Flexible Plastics", "Cardboard"],
}

CONTAMINANTS_BY_STREAM: dict[str, list[str]] = {
    "DMR": ["Textiles", "Food or Coffee", "Glass", "Paper Cups", "Paper Towels", "Haz Waste"],
    "GW": ["Haz Waste"],
    "Coffee or Food": ["Paper", "Cardboard", "PET", "Cans", "Glass"],
    "Cardboard": ["Paper", "Food or Coffee", "Cans", "Glass", "Flexible Plastics"],
    "Single Stream": ["Textiles", "Food or Coffee", "Glass", "Haz Waste"],
}


def _random_date(days_back: int = 365) -> date:
    return date.today() - timedelta(days=random.randint(0, days_back))


def _make_outputs(container: Container, weight: float) -> None:
    """Create realistic AuditOutput records for a container.

    Distributes weight among correct material types (80–95 %) and
    adds a small contamination fraction (5–20 %).  The remainder is
    allocated to Other Waste as the backend would do during a real audit.
    """
    stream = container.container_stream
    correct_types = CORRECT_BY_STREAM.get(stream, ["Paper"])
    contaminant_types = CONTAMINANTS_BY_STREAM.get(stream, ["Other Waste"])

    contamination_fraction = random.uniform(0.03, 0.22)
    contaminated_weight = weight * contamination_fraction
    clean_weight = weight - contaminated_weight

    # Distribute clean weight across 1–3 correct types
    chosen_correct = random.sample(correct_types, min(random.randint(1, 3), len(correct_types)))
    splits = sorted([random.uniform(0.1, 0.9) for _ in range(len(chosen_correct) - 1)] + [0, 1])
    for i, mat_type in enumerate(chosen_correct):
        portion = (splits[i + 1] - splits[i]) * clean_weight
        if portion > 5:
            AuditOutput.objects.create(container=container, type=mat_type, weight=round(portion, 1))

    # Add one contaminant (or none if very clean)
    if contaminated_weight > 20 and contaminant_types:
        contaminant = random.choice(contaminant_types)
        AuditOutput.objects.create(container=container, type=contaminant, weight=round(contaminated_weight, 1))

    # Flexible plastics tare (44 g for bags)
    if container.container_type == "Bag":
        fp, created = AuditOutput.objects.get_or_create(
            container=container, type="Flexible Plastics",
            defaults={"weight": 44}
        )
        if not created:
            fp.weight = round(fp.weight + 44, 1)
            fp.save()


class Command(BaseCommand):
    help = "Seed the database with realistic fake audit data for portfolio/demo use."

    def add_arguments(self, parser):
        parser.add_argument(
            "--count", type=int, default=10,
            help="Number of fake audits to create (default: 10)",
        )
        parser.add_argument(
            "--clear", action="store_true",
            help="Delete ALL existing Audit/Container/AuditOutput data before seeding",
        )

    def handle(self, *args, **options):
        if options["clear"]:
            count_before = Audit.objects.count()
            AuditOutput.objects.all().delete()
            Container.objects.all().delete()
            Audit.objects.all().delete()
            self.stdout.write(self.style.WARNING(
                f"Cleared {count_before} existing audit(s) and all related records."
            ))

        n = options["count"]
        created_audits = 0

        for i in range(n):
            customer = random.choice(CUSTOMERS)
            auditor = random.choice(AUDITORS)
            audit_date = _random_date(days_back=400)

            audit = Audit(customer=customer, date=audit_date, auditor=auditor)
            audit.save()  # triggers uniqueRef generation

            stream_profile = random.choice(STREAM_PROFILES)
            num_containers = random.randint(4, len(stream_profile) + 3)

            for j in range(num_containers):
                stream = stream_profile[j % len(stream_profile)]
                ctype = "Bin" if stream in ("GW", "Cardboard") and random.random() > 0.6 else "Bag"
                weight_range = BIN_WEIGHT_RANGE if ctype == "Bin" else BAG_WEIGHT_RANGE
                weight = round(random.uniform(*weight_range), 1)

                container = Container.objects.create(
                    audit=audit,
                    container_type=ctype,
                    container_stream=stream,
                    weight=weight,
                    displayed=True,
                    # photo left blank — media files are gitignored
                )

                _make_outputs(container, weight)

            created_audits += 1
            self.stdout.write(f"  Created audit {audit.uniqueRef} ({num_containers} containers)")

        self.stdout.write(self.style.SUCCESS(
            f"\nDone. Created {created_audits} fake audit(s)."
        ))
        self.stdout.write(
            "Note: container photos are not generated — "
            "the app will display broken image links on photo-dependent pages."
        )
