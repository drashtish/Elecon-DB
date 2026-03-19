from django import forms
from .models import Machine


class MachineForm(forms.ModelForm):
    class Meta:
        model = Machine
        fields = [
            'name', 'code', 'machine_type', 'manufacturer', 'model',
            'serial_number', 'location', 'installation_date', 'is_active', 'notes',
        ]
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 3}),
            'installation_date': forms.DateInput(attrs={'type': 'date'}),
        }
