from django.db import models
from datetime import date
from django.db.models import Sum
from imagekit.models import ImageSpecField
from imagekit.processors import ResizeToFit


class Audit(models.Model):
    """Represents a single waste audit session for one customer on one date."""

    uniqueRef = models.CharField(max_length=255, unique=True)
    customer = models.CharField(max_length=255)
    date = models.DateField(default=date.today)
    auditor = models.CharField(max_length=255)

    def save(self, *args, **kwargs) -> None:
        """Auto-generate a unique reference from customer name + date.

        Appends an incrementing suffix (_1, _2, …) if a collision is found.
        """
        original_unique_ref = f'{self.customer}{self.date}'
        self.uniqueRef = original_unique_ref
        counter = 1

        while Audit.objects.filter(uniqueRef=self.uniqueRef).exclude(pk=self.pk).exists():
            self.uniqueRef = f'{original_unique_ref}_{counter}'
            counter += 1

        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return self.uniqueRef


class Container(models.Model):
    """A single waste container (bag or bin) audited within an Audit."""

    TYPE_CHOICES = (
        ('Bag', 'Bag'),
        ('Bin', 'Bin'),
    )
    STREAM_CHOICES = (
        ('DMR', 'DMR'),
        ('GW', 'GW'),
        ('Coffee or Food', 'Coffee or Food'),
        ('Cardboard', 'Cardboard'),
        ('Single Stream', 'Single Stream'),
    )

    audit = models.ForeignKey('Audit', on_delete=models.CASCADE)
    container_type = models.CharField(max_length=5, choices=TYPE_CHOICES)
    container_stream = models.CharField(max_length=25, choices=STREAM_CHOICES)
    weight = models.FloatField(default=0)
    displayed = models.BooleanField(default=False)

    def get_other_waste_weight(self) -> float:
        """Return the total weight of Other Waste outputs for this container."""
        return (
            self.auditoutput_set.filter(type='Other Waste')
            .aggregate(total=Sum('weight'))['total'] or 0
        )

    def photo_upload_to(self, filename: str) -> str:
        """Build an upload path that includes audit ref, container type/stream, and index."""
        existing_containers = Container.objects.filter(
            audit=self.audit,
            container_type=self.container_type,
            container_stream=self.container_stream,
        ).count()
        suffix = f"_{existing_containers + 1}" if existing_containers else ""
        return f'{self.audit.uniqueRef}/{self.container_type}_{self.container_stream}{suffix}/{filename}'

    # Photo fields — auto-thumbnailed to 800×800 JPEG at 50% quality
    photo = models.ImageField(upload_to=photo_upload_to)
    photo_thumbnail = ImageSpecField(
        source='photo',
        processors=[ResizeToFit(800, 800)],
        format='JPEG',
        options={'quality': 50},
    )

    photo2 = models.ImageField(upload_to=photo_upload_to, blank=True, null=True)
    photo2_thumbnail = ImageSpecField(
        source='photo2',
        processors=[ResizeToFit(800, 800)],
        format='JPEG',
        options={'quality': 50},
    )

    def __str__(self) -> str:
        return f'{self.audit.uniqueRef} — {self.container_type} ({self.container_stream})'


class AuditOutput(models.Model):
    """A single material-type weight entry for one container."""

    OUTPUT_CHOICES = (
        ('Paper', 'Paper'),
        ('Cardboard', 'Cardboard'),
        ('Paper Cups', 'Paper Cups'),
        ('Paper Towels', 'Paper Towels'),
        ('Cans', 'Cans'),
        ('Flexible Plastics', 'Flexible Plastics'),
        ('Textiles', 'Textiles'),
        ('Food or Coffee', 'Food or Coffee'),
        ('PET', 'PET'),
        ('Coat Hangers', 'Coat Hangers'),
        ('Beverage Cartons', 'Beverage Cartons'),
        ('Compostable Packaging', 'Compostable Packaging'),
        ('Haz Waste', 'Haz Waste'),
        ('Glass', 'Glass'),
        ('Other Waste', 'Other Waste'),
    )

    container = models.ForeignKey(Container, on_delete=models.CASCADE)
    type = models.CharField(max_length=25, choices=OUTPUT_CHOICES)
    weight = models.FloatField(default=0, blank=True, null=True)

    def __str__(self) -> str:
        return f'{self.container} — {self.type}: {self.weight}g'
