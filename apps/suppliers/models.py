from django.db import models
from apps.core.models import TimeStampedModel


class Supplier(TimeStampedModel):
    """Supplier/vendor information."""
    name = models.CharField(max_length=200)
    code = models.CharField(max_length=50, unique=True, blank=True, null=True)
    contact_person = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True, default='India')
    website = models.URLField(blank=True)
    payment_terms = models.CharField(max_length=100, blank=True)
    lead_time_days = models.IntegerField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name

    @property
    def parts_count(self):
        return self.parts.count()
