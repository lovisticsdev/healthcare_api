"""
Django admin customization for the Healthcare API.

Implements optimized list displays, filters, and actions
with proper data display and navigation.
"""

from django.contrib import admin
from django.db.models import Avg, Count, Sum, Q
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _

from .models import Doctor, Hospital, InsuranceProvider, Patient, Admission
from django.db.models import Max
from django.urls import reverse
from django.contrib import messages

@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    """Admin interface for Doctor model."""
    
    list_display = [
        'name', 'specialty', 'license_number',
        'active_patients', 'total_admissions',
        'success_rate'
    ]
    list_filter = ['specialty']
    search_fields = ['name', 'license_number']
    ordering = ['name']
    
    def get_queryset(self, request):
        """Optimize queryset with annotations."""
        return super().get_queryset(request).annotate(
            active_count=Count(
                'admission',
                filter=Q(admission__discharge_date__isnull=True)
            ),
            total_count=Count('admission'),
            successful=Count(
                'admission',
                filter=Q(admission__test_results='N')
            )
        )
    
    def active_patients(self, obj):
        """Display number of active patients."""
        return format_html(
            '<a href="{}?doctor__id__exact={}&discharge_date__isnull=True">{}</a>',
            '../admission/',
            obj.id,
            obj.active_count
        )
    active_patients.admin_order_field = 'active_count'
    
    def total_admissions(self, obj):
        """Display total number of admissions."""
        return format_html(
            '<a href="{}?doctor__id__exact={}">{}</a>',
            '../admission/',
            obj.id,
            obj.total_count
        )
    total_admissions.admin_order_field = 'total_count'
    
    def success_rate(self, obj):
        """Calculate and display success rate."""
        if obj.total_count:
            rate = (obj.successful / obj.total_count) * 100
            return f"{rate:.1f}%"
        return "N/A"
    success_rate.admin_order_field = 'successful'

@admin.register(Hospital)
class HospitalAdmin(admin.ModelAdmin):
    """Admin interface for Hospital model."""
    
    list_display = [
        'name', 'address', 'capacity',
        'current_occupancy', 'occupancy_rate',
        'emergency_rate'
    ]
    list_filter = [
        'capacity',
        'admission__admission_type',
    ]
    search_fields = ['name', 'address']
    ordering = ['name']
    
    def get_queryset(self, request):
        """Optimize queryset with annotations."""
        return super().get_queryset(request).annotate(
            current_count=Count(
                'admission',
                filter=Q(admission__discharge_date__isnull=True)
            ),
            total_admissions=Count('admission'),
            emergency_count=Count(
                'admission',
                filter=Q(admission__admission_type='EM')
            )
        )
    
    def current_occupancy(self, obj):
        """Display current occupancy with link."""
        return format_html(
            '<a href="{}?hospital__id__exact={}&discharge_date__isnull=True">{}</a>',
            '../admission/',
            obj.id,
            obj.current_count
        )
    current_occupancy.admin_order_field = 'current_count'
    
    def occupancy_rate(self, obj):
        """Calculate and display occupancy rate."""
        if obj.capacity and obj.current_count is not None:
            rate = (obj.current_count / obj.capacity) * 100
            if rate < 75:
                color = 'green'
            elif rate < 90:
                color = 'orange'
            else:
                color = 'red'
            # Convert to string first to avoid format_html issues
            rate_str = '{:.1f}'.format(rate)
            return format_html(
                '<span style="color: {}">{}</span>%',
                color,
                rate_str
            )
        return "N/A"
    
    def emergency_rate(self, obj):
        """Calculate and display emergency admission rate."""
        if obj.total_admissions and obj.emergency_count is not None:
            rate = (obj.emergency_count / obj.total_admissions) * 100
            # Convert to string first
            return '{:.1f}%'.format(rate)
        return "N/A"
    emergency_rate.admin_order_field = 'emergency_count'

    class Media:
        css = {
            'all': ('admin/css/custom_healthcare.css',)
        }
        js = ('admin/js/custom_healthcare.js',)

@admin.register(InsuranceProvider)
class InsuranceProviderAdmin(admin.ModelAdmin):
    """Admin interface for InsuranceProvider model."""
    
    list_display = [
        'name', 'contact_number', 'coverage_type',
        'total_claims', 'avg_claim_amount',
        'total_amount'
    ]
    list_filter = ['coverage_type']
    search_fields = ['name', 'policy_prefix']
    ordering = ['name']
    
    def get_queryset(self, request):
        """Optimize queryset with annotations."""
        return super().get_queryset(request).annotate(
            claims_count=Count('admission'),
            total_billed=Sum('admission__billing_amount'),
            avg_amount=Avg('admission__billing_amount')
        )
    
    def total_claims(self, obj):
        """Display total number of claims."""
        return format_html(
            '<a href="{}?insurance_provider__id__exact={}">{}</a>',
            '../admission/',
            obj.id,
            obj.claims_count
        )
    total_claims.admin_order_field = 'claims_count'
    
    def avg_claim_amount(self, obj):
        """Display average claim amount."""
        if obj.avg_amount:
            return f"${obj.avg_amount:.2f}"
        return "N/A"
    avg_claim_amount.admin_order_field = 'avg_amount'
    
    def total_amount(self, obj):
        """Display total amount billed."""
        if obj.total_billed:
            return f"${obj.total_billed:.2f}"

@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    """Admin interface for Patient model."""
    
    list_display = [
        'name', 'age_display', 'gender', 'blood_type',
        'total_admissions', 'last_visit', 'total_costs'
    ]
    list_filter = [
        'gender', 'blood_type',
        ('admissions__admission_date', admin.DateFieldListFilter),
    ]
    search_fields = ['name', 'medical_number', 'contact_number']
    readonly_fields = ['age_display']
    ordering = ['name']
    
    def get_queryset(self, request):
        """Optimize queryset with annotations."""
        return super().get_queryset(request).annotate(
            admission_count=Count('admissions'),
            total_spent=Sum('admissions__billing_amount'),
            latest_visit=Max('admissions__admission_date')
        )
    
    def age_display(self, obj):
        """Calculate and display patient age."""
        return obj.age
    age_display.short_description = _("Age")
    age_display.admin_order_field = 'date_of_birth'
    
    def total_admissions(self, obj):
        """Display total number of admissions with link."""
        return format_html(
            '<a href="{}?patient__id__exact={}">{}</a>',
            '../admission/',
            obj.id,
            obj.admission_count
        )
    total_admissions.admin_order_field = 'admission_count'
    
    def last_visit(self, obj):
        """Display date of last admission."""
        if obj.latest_visit:
            return format_html(
                '<a href="{}?patient__id__exact={}&admission_date__date={}">{}</a>',
                '../admission/',
                obj.id,
                obj.latest_visit.strftime('%Y-%m-%d'),
                obj.latest_visit.strftime('%Y-%m-%d')
            )
        return "No visits"
    last_visit.admin_order_field = 'latest_visit'
    
    def total_costs(self, obj):
        """Display total costs for all admissions."""
        if obj.total_spent:
            return f"${obj.total_spent:.2f}"
        return "$0.00"
    total_costs.admin_order_field = 'total_spent'

@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    """Admin interface for Admission model."""
    
    list_display = [
        'patient_link', 'doctor_link', 'hospital_link',
        'admission_date', 'status', 'admission_type',
        'severity_display', 'billing_display'
    ]
    list_filter = [
        'admission_type', 'severity', 'test_results',
        ('hospital', admin.RelatedFieldListFilter),
        ('doctor', admin.RelatedFieldListFilter),
        ('admission_date', admin.DateFieldListFilter),
        ('discharge_date', admin.DateFieldListFilter)
    ]
    search_fields = [
        'patient__name', 'doctor__name', 'medical_condition',
        'room_number', 'insurance_claim_number'
    ]
    autocomplete_fields = [
        'patient', 'doctor', 'hospital', 'insurance_provider'
    ]
    readonly_fields = ['created_at', 'updated_at', 'duration_display']
    ordering = ['-admission_date']
    
    fieldsets = (
        (_('Patient Information'), {
            'fields': (
                'patient', 'medical_condition', 'diagnosis',
                'severity', 'test_results'
            )
        }),
        (_('Care Details'), {
            'fields': (
                'doctor', 'hospital', 'admission_type',
                'room_number', 'medication', 'notes'
            )
        }),
        (_('Dates and Duration'), {
            'fields': (
                'admission_date', 'discharge_date', 'duration_display'
            )
        }),
        (_('Billing Information'), {
            'fields': (
                'insurance_provider', 'insurance_claim_number',
                'billing_amount'
            )
        }),
        (_('System Information'), {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        })
    )
    
    def get_queryset(self, request):
        """Optimize queryset with related fields."""
        return super().get_queryset(request).select_related(
            'patient', 'doctor', 'hospital', 'insurance_provider'
        )
    
    def patient_link(self, obj):
        """Display patient name with link."""
        return format_html(
            '<a href="{}">{}</a>',
            reverse('admin:api_patient_change', args=[obj.patient.id]),
            obj.patient.name
        )
    patient_link.admin_order_field = 'patient__name'
    patient_link.short_description = _("Patient")
    
    def doctor_link(self, obj):
        """Display doctor name with link."""
        return format_html(
            '<a href="{}">{}</a>',
            reverse('admin:api_doctor_change', args=[obj.doctor.id]),
            obj.doctor.name
        )
    doctor_link.admin_order_field = 'doctor__name'
    doctor_link.short_description = _("Doctor")
    
    def hospital_link(self, obj):
        """Display hospital name with link."""
        return format_html(
            '<a href="{}">{}</a>',
            reverse('admin:api_hospital_change', args=[obj.hospital.id]),
            obj.hospital.name
        )
    hospital_link.admin_order_field = 'hospital__name'
    hospital_link.short_description = _("Hospital")
    
    def status(self, obj):
        """Display admission status with color coding."""
        if obj.discharge_date:
            return format_html(
                '<span style="color: green;">Discharged</span>'
            )
        return format_html(
            '<span style="color: blue;">Active</span>'
        )
    
    def severity_display(self, obj):
        """Display severity level with color coding."""
        colors = {
            1: 'green',
            2: 'blue',
            3: 'orange',
            4: 'red'
        }
        return format_html(
            '<span style="color: {}">{}</span>',
            colors.get(obj.severity, 'black'),
            obj.get_severity_display()
        )
    severity_display.admin_order_field = 'severity'
    severity_display.short_description = _("Severity")
    
    def duration_display(self, obj):
        """Calculate and display admission duration."""
        if obj.discharge_date:
            duration = (obj.discharge_date - obj.admission_date).days
            return f"{duration} days"
        elif obj.admission_date:
            duration = (timezone.now() - obj.admission_date).days
            return f"{duration} days (ongoing)"
        return "N/A"
    duration_display.short_description = _("Duration")
    
    def billing_display(self, obj):
        """Format billing amount as currency."""
        return f"${obj.billing_amount:,.2f}"
    billing_display.admin_order_field = 'billing_amount'
    billing_display.short_description = _("Billing Amount")

    def save_model(self, request, obj, form, change):
        """Add custom validation before saving."""
        if obj.admission_type == 'EM' and obj.severity < 3:
            messages.error(
                request,
                _("Emergency admissions must have severity level 3 or higher")
            )
            return
        super().save_model(request, obj, form, change)

    class Media:
        css = {
            'all': ('admin/css/custom_healthcare.css',)
        }
        js = ('admin/js/custom_healthcare.js',)