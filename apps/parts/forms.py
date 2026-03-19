from django import forms
from .models import Part, Category, TechnicalSpecification, AlternatePart
from apps.machines.models import Machine


class PartForm(forms.ModelForm):
    class Meta:
        model = Part
        fields = [
            'eimco_part_number', 'part_number', 'manufacturer_part_number',
            'name', 'description', 'category', 'supplier', 'make', 'model_code',
            'application', 'unit_price', 'currency', 'minimum_order_quantity',
            'lead_time_days', 'last_order_date', 'last_order_number',
            'is_active', 'is_obsolete', 'replacement_part',
        ]
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
            'last_order_date': forms.DateInput(attrs={'type': 'date'}),
            'unit_price': forms.NumberInput(attrs={'step': '0.01'}),
        }


class PartFilterForm(forms.Form):
    """Form for filtering parts list."""
    query = forms.CharField(required=False, widget=forms.TextInput(
        attrs={'placeholder': 'Search parts...', 'class': 'form-control'}
    ))
    category = forms.ModelChoiceField(
        queryset=Category.objects.filter(is_active=True),
        required=False, empty_label='All Categories'
    )
    supplier = forms.CharField(required=False)
    make = forms.CharField(required=False)
    machine = forms.ModelChoiceField(
        queryset=Machine.objects.filter(is_active=True),
        required=False, empty_label='All Machines'
    )
    spec_name = forms.CharField(required=False, widget=forms.TextInput(
        attrs={'placeholder': 'e.g. Pressure', 'class': 'form-control form-control-sm'}
    ))
    spec_value = forms.CharField(required=False, widget=forms.TextInput(
        attrs={'placeholder': 'e.g. 250', 'class': 'form-control form-control-sm'}
    ))
    min_price = forms.DecimalField(required=False, min_value=0, widget=forms.NumberInput(
        attrs={'placeholder': 'Min', 'step': '0.01'}
    ))
    max_price = forms.DecimalField(required=False, min_value=0, widget=forms.NumberInput(
        attrs={'placeholder': 'Max', 'step': '0.01'}
    ))
    is_active = forms.ChoiceField(
        required=False,
        choices=[('', 'All'), ('true', 'Active'), ('false', 'Inactive')],
        widget=forms.Select(),
    )


class TechnicalSpecificationForm(forms.ModelForm):
    class Meta:
        model = TechnicalSpecification
        fields = ['spec_name', 'spec_value', 'numeric_value', 'unit', 'notes']
        widgets = {
            'notes': forms.Textarea(attrs={'rows': 2}),
        }


TechnicalSpecificationFormSet = forms.inlineformset_factory(
    Part, TechnicalSpecification,
    form=TechnicalSpecificationForm,
    extra=3, can_delete=True
)


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ['name', 'code', 'description', 'parent', 'is_active']
        widgets = {
            'description': forms.Textarea(attrs={'rows': 3}),
        }
