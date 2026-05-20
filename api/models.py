"""
Core data models for the Healthcare API.

Defines the database schema and business logic with consistent validation
and standardized choices across all models.
"""

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from decimal import Decimal

from api.validators import validate_medical_license, validate_phone_number, validate_room_number

class BaseNameModel(models.Model):
    """Abstract base model for entities with name fields."""
    
    name = models.CharField(
        max_length=100,
        help_text=_("Full name"),
        db_index=True
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text=_("Record creation timestamp")
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        help_text=_("Last update timestamp")
    )

    class Meta:
        abstract = True
        ordering = ['name']

    def __str__(self):
        return self.name

class Doctor(BaseNameModel):
    """Medical professional providing patient care."""
    
    specialty = models.CharField(
        max_length=100,
        help_text=_("Doctor's medical specialty"),
        db_index=True,
        blank=True
    )
    license_number = models.CharField(
        max_length=8,
        help_text=_("Medical license number (format: AB123456)"),
        unique=True,
        validators=[validate_medical_license],
        db_index=True
    )

    class Meta(BaseNameModel.Meta):
        verbose_name = _("Doctor")
        verbose_name_plural = _("Doctors")
        indexes = [
            models.Index(fields=['specialty', 'license_number'])
        ]

class Hospital(BaseNameModel):
    """Healthcare facility where patients receive treatment."""
    
    address = models.CharField(
        max_length=200,
        help_text=_("Hospital's physical address")
    )
    capacity = models.PositiveIntegerField(
        help_text=_("Total bed capacity"),
        validators=[MinValueValidator(1)],
        db_index=True
    )
    phone_number = models.CharField(
        max_length=20,
        help_text=_("Contact phone number"),
        validators=[validate_phone_number],
        blank=True
    )

    class Meta(BaseNameModel.Meta):
        verbose_name = _("Hospital")
        verbose_name_plural = _("Hospitals")
        indexes = [
            models.Index(fields=['capacity'])
        ]

    def clean(self):
        """Validate hospital data."""
        super().clean()
        if self.capacity < 1:
            raise ValidationError({
                'capacity': _("Capacity must be at least 1")
            })

class InsuranceProvider(BaseNameModel):
    """Organization providing healthcare coverage."""

    COVERAGE_TYPES = [
        ('BASIC', _('Basic')),
        ('STANDARD', _('Standard')),
        ('PREMIUM', _('Premium')),
        ('COMPREHENSIVE', _('Comprehensive'))
    ]
    
    contact_number = models.CharField(
        max_length=20,
        help_text=_("Customer service contact number"),
        validators=[validate_phone_number]
    )
    coverage_type = models.CharField(
        max_length=15,
        choices=COVERAGE_TYPES,
        help_text=_("Type of insurance coverage provided"),
        db_index=True
    )
    policy_prefix = models.CharField(
        max_length=10,
        help_text=_("Prefix used for policy numbers"),
        unique=True
    )

    class Meta(BaseNameModel.Meta):
        verbose_name = _("Insurance Provider")
        verbose_name_plural = _("Insurance Providers")
        indexes = [
            models.Index(fields=['coverage_type'])
        ]

class Patient(BaseNameModel):
    """Individual receiving medical care."""

    GENDER_CHOICES = [
        ('M', _('Male')),
        ('F', _('Female')),
        ('O', _('Other'))
    ]
    
    BLOOD_TYPE_CHOICES = [
        ('A+', 'A+'), ('A-', 'A-'),
        ('B+', 'B+'), ('B-', 'B-'),
        ('AB+', 'AB+'), ('AB-', 'AB-'),
        ('O+', 'O+'), ('O-', 'O-')
    ]

    date_of_birth = models.DateField(
        help_text=_("Patient's date of birth"),
        db_index=True
    )
    gender = models.CharField(
        max_length=1,
        choices=GENDER_CHOICES,
        help_text=_("Patient's gender"),
        db_index=True
    )
    blood_type = models.CharField(
        max_length=3,
        choices=BLOOD_TYPE_CHOICES,
        help_text=_("Patient's blood type"),
        db_index=True
    )
    contact_number = models.CharField(
        max_length=20,
        help_text=_("Primary contact number"),
        validators=[validate_phone_number],
        blank=True
    )
    emergency_contact = models.CharField(
        max_length=100,
        help_text=_("Emergency contact name and number"),
        blank=True
    )
    medical_number = models.CharField(
        max_length=20,
        help_text=_("Unique medical record number"),
        unique=True,
        db_index=True
    )

    class Meta(BaseNameModel.Meta):
        verbose_name = _("Patient")
        verbose_name_plural = _("Patients")
        indexes = [
            models.Index(fields=['date_of_birth', 'gender', 'blood_type'])
        ]

    def clean(self):
        """Validate patient data."""
        super().clean()
        if self.date_of_birth and self.date_of_birth > timezone.now().date():
            raise ValidationError({
                'date_of_birth': _("Date of birth cannot be in the future")
            })

    @property
    def age(self):
        """Calculate patient's current age."""
        if not self.date_of_birth:
            return None
        today = timezone.now().date()
        return (
            today.year - self.date_of_birth.year -
            ((today.month, today.day) < 
             (self.date_of_birth.month, self.date_of_birth.day))
        )

class Admission(models.Model):
    """Record of a patient's hospital stay and treatment."""

    ADMISSION_TYPE_CHOICES = [
        ('EM', _('Emergency')),
        ('UR', _('Urgent')),
        ('EL', _('Elective'))
    ]
    
    TEST_RESULT_CHOICES = [
        ('N', _('Normal')),
        ('A', _('Abnormal')),
        ('I', _('Inconclusive'))
    ]

    SEVERITY_CHOICES = [
        (1, _('Minor')),
        (2, _('Moderate')),
        (3, _('Severe')),
        (4, _('Critical'))
    ]

    # Core relationships
    patient = models.ForeignKey(
        Patient,
        on_delete=models.PROTECT,
        related_name='admissions',
        help_text=_("Patient admitted to the hospital")
    )
    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.PROTECT,
        help_text=_("Primary doctor responsible for care")
    )
    hospital = models.ForeignKey(
        Hospital,
        on_delete=models.PROTECT,
        help_text=_("Admitting hospital")
    )
    insurance_provider = models.ForeignKey(
        InsuranceProvider,
        on_delete=models.PROTECT,
        help_text=_("Insurance provider covering the admission")
    )

    # Admission details
    admission_date = models.DateTimeField(
        help_text=_("Date and time of admission"),
        db_index=True
    )
    discharge_date = models.DateTimeField(
        help_text=_("Date and time of discharge"),
        null=True,
        blank=True,
        db_index=True
    )
    admission_type = models.CharField(
        max_length=2,
        choices=ADMISSION_TYPE_CHOICES,
        help_text=_("Type of admission"),
        db_index=True
    )
    severity = models.IntegerField(
        choices=SEVERITY_CHOICES,
        help_text=_("Severity level of the condition"),
        db_index=True
    )

    # Medical information
    medical_condition = models.CharField(
        max_length=200,
        help_text=_("Primary medical condition being treated"),
        db_index=True
    )
    diagnosis = models.TextField(
        help_text=_("Detailed diagnosis information"),
        blank=True
    )
    medication = models.CharField(
        max_length=200,
        help_text=_("Primary medications prescribed")
    )
    test_results = models.CharField(
        max_length=1,
        choices=TEST_RESULT_CHOICES,
        help_text=_("Overall test results status"),
        db_index=True
    )
    notes = models.TextField(
        help_text=_("Additional medical notes"),
        blank=True
    )

    # Administrative details
    room_number = models.CharField(
        max_length=10,
        help_text=_("Assigned room number (format: A-123)"),
        validators=[validate_room_number]
    )
    billing_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text=_("Total billing amount"),
        validators=[MinValueValidator(Decimal('0.00'))]
    )
    insurance_claim_number = models.CharField(
        max_length=50,
        help_text=_("Insurance claim reference number"),
        unique=True,
        null=True,
        blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-admission_date']
        indexes = [
            models.Index(fields=['admission_date', 'discharge_date']),
            models.Index(fields=['medical_condition', 'test_results']),
            models.Index(fields=['admission_type', 'severity'])
        ]
        verbose_name = _("Admission")
        verbose_name_plural = _("Admissions")

    def __str__(self):
        return f"{self.patient.name} - {self.admission_date:%Y-%m-%d}"

    def clean(self):
        """Validate admission data integrity."""
        super().clean()
        
        # Validate dates
        if self.discharge_date and self.discharge_date < self.admission_date:
            raise ValidationError({
                'discharge_date': _("Discharge date cannot be before admission date")
            })
            
        # Validate severity for emergency admissions
        if self.admission_type == 'EM' and self.severity < 3:
            raise ValidationError({
                'severity': _("Emergency admissions must have severity level 3 or higher")
            })
            
        # Validate hospital capacity
        current_patients = self.hospital.admission_set.filter(
            discharge_date__isnull=True
        ).count()
        if (not self.pk and  # Only check on new admissions
            current_patients >= self.hospital.capacity):
            raise ValidationError(_("Hospital is at maximum capacity"))

    def save(self, *args, **kwargs):
        """Save admission record with validation."""
        self.full_clean()
        super().save(*args, **kwargs)