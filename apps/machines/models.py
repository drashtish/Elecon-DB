from django.db import models
from apps.core.models import TimeStampedModel


class Machine(TimeStampedModel):
    """Machines and equipment that use hydraulic components."""
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True, blank=True, null=True)
    machine_type = models.CharField(max_length=100, blank=True)
    manufacturer = models.CharField(max_length=200, blank=True)
    model = models.CharField(max_length=100, blank=True)
    serial_number = models.CharField(max_length=100, blank=True)
    location = models.CharField(max_length=200, blank=True)
    installation_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.code})" if self.code else self.name


class PartMachineAssociation(models.Model):
    """Links parts to machines they are installed in."""
    part = models.ForeignKey(
        'parts.Part', on_delete=models.CASCADE,
        related_name='machine_associations'
    )
    machine = models.ForeignKey(
        Machine, on_delete=models.CASCADE,
        related_name='part_associations'
    )
    quantity_installed = models.IntegerField(default=1)
    position_description = models.CharField(max_length=200, blank=True)
    installation_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        'accounts.User', on_delete=models.SET_NULL,
        null=True, blank=True
    )

    class Meta:
        verbose_name = 'Part-Machine Association'
        verbose_name_plural = 'Part-Machine Associations'
        constraints = [
            models.UniqueConstraint(
                fields=['part', 'machine', 'position_description'],
                name='unique_part_machine_position',
            ),
        ]

    def __str__(self) -> str:
        return f"{self.part} in {self.machine}"
