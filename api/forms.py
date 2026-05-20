"""
Forms for the Healthcare API.

Provides form validation and processing for:
- Data entry
- Updates
- Complex operations
"""

from django import forms
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from .models import Doctor, Patient, Admission
from . import validators

class PatientForm(forms.ModelForm):
    """Form for creating and updating patient records."""
    
    class Meta:
        model = Patient
        fields = '__all__'

    def clean(self):
        """Validate patient data."""
        cleaned_data = super().clean()
        
        # Validate date of birth
        if 'date_of_birth' in cleaned_data:
            validators.validate_age(cleaned_data['date_of_birth'])
            validators.validate_future_date(cleaned_data['date_of_birth'])
            
        # Validate contact numbers
        if 'contact_number' in cleaned_data:
            validators.validate_phone_number(cleaned_data['contact_number'])
            
        return cleaned_data

class DoctorForm(forms.ModelForm):
    """Form for managing doctor information."""
    
    class Meta:
        model = Doctor
        fields = '__all__'

    def clean_license_number(self):
        """Validate medical license number."""
        license_number = self.cleaned_data.get('license_number')
        if license_number:
            validators.validate_medical_license(license_number)
        return license_number

class AdmissionForm(forms.ModelForm):
    """Form for managing patient admissions."""
    
    class Meta:
        model = Admission
        fields = '__all__'

    def clean(self):
        """Validate admission data."""
        cleaned_data = super().clean()
        
        # Validate dates
        admission_date = cleaned_data.get('admission_date')
        discharge_date = cleaned_data.get('discharge_date')
        
        if admission_date and discharge_date:
            if discharge_date < admission_date:
                raise ValidationError({
                    'discharge_date': _(
                        "Discharge date cannot be before admission date"
                    )
                })
                
        # Validate room number
        if 'room_number' in cleaned_data:
            validators.validate_room_number(cleaned_data['room_number'])
            
        # Validate billing amount
        if 'billing_amount' in cleaned_data:
            validators.validate_positive(cleaned_data['billing_amount'])
            
        return cleaned_data

    def clean_severity(self):
        """Validate severity matches admission type."""
        severity = self.cleaned_data.get('severity')
        admission_type = self.cleaned_data.get('admission_type')
        
        if admission_type == 'EM' and severity < 3:
            raise ValidationError(
                _("Emergency admissions must have severity level 3 or higher")
            )
            
        return severity