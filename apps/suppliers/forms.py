from django import forms
from .models import Supplier


class SupplierForm(forms.ModelForm):
    class Meta:
        model = Supplier
        fields = [
            'name', 'code', 'contact_person', 'email', 'phone',
            'address', 'city', 'country', 'website', 'payment_terms',
            'lead_time_days', 'is_active', 'notes',
        ]
        widgets = {
            'address': forms.Textarea(attrs={'rows': 3}),
            'notes': forms.Textarea(attrs={'rows': 3}),
        }
