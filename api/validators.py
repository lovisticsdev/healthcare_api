"""
Custom validators for the Healthcare API.

Provides standardized validation logic for healthcare-specific data.
"""

import re
from datetime import date
from django.core.exceptions import ValidationError
from django.utils.translation import gettext_lazy as _
from django.utils import timezone

def validate_future_date(value):
    """Ensure date is not in the future."""
    if value > timezone.now().date():
        raise ValidationError(
            _("%(value)s is in the future"),
            params={'value': value}
        )

def validate_phone_number(value):
    """
    Validate phone number format.
    
    Accepts formats:
    - +1-234-567-8901
    - (123) 456-7890
    - 123.456.7890
    """
    patterns = [
        r'^\+\d{1,3}-\d{3}-\d{3}-\d{4}$',
        r'^\(\d{3}\)\s\d{3}-\d{4}$',
        r'^\d{3}\.\d{3}\.\d{4}$'
    ]
    
    if not value or not any(re.match(pattern, value) for pattern in patterns):
        raise ValidationError(_("Invalid phone number format"))

def validate_room_number(value):
    """
    Validate room number format.
    
    Format: Letter-Number (e.g., 'A-123', '2B-45')
    """
    if not re.match(r'^[A-Z0-9]-\d{1,3}$', value):
        raise ValidationError(
            _("Invalid room number format. Use format like 'A-123' or '2B-45'")
        )

def validate_medical_license(value):
    """
    Validate medical license number format.
    
    Format: Two letters followed by 6 digits (e.g., 'AB123456')
    """
    if not re.match(r'^[A-Z]{2}\d{6}$', value):
        raise ValidationError(
            _("Invalid medical license format. Use format like 'AB123456'")
        )

def validate_age(birth_date):
    """
    Validate reasonable age range (0-150 years).
    
    Args:
        birth_date: Date of birth to validate
    Raises:
        ValidationError: If age is outside valid range
    """
    if not birth_date:
        return
        
    today = date.today()
    age = (today.year - birth_date.year - 
           ((today.month, today.day) < 
            (birth_date.month, birth_date.day)))
    
    if age < 0 or age > 150:
        raise ValidationError(_("Age must be between 0 and 150 years"))
