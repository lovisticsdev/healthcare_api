"""ViewSets and API views for the Healthcare API."""

from __future__ import annotations

from django.db import connection
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.db.models.functions import ExtractYear, TruncMonth
from django.utils import timezone
from django.views.generic import TemplateView
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Admission, Doctor, Hospital, InsuranceProvider, Patient
from .serializers import (
    AdmissionReadSerializer,
    AdmissionWriteSerializer,
    DoctorSerializer,
    HospitalSerializer,
    InsuranceProviderSerializer,
    PatientSerializer,
)


class HomeView(TemplateView):
    """Static landing page for the API."""

    template_name = "home.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update({"title": "Healthcare API", "version": "1.1.0"})
        return context


class BaseViewSet(viewsets.ModelViewSet):
    """Base viewset with common filtering, ordering, and error formatting."""

    filter_backends = [DjangoFilterBackend, filters.SearchFilter, filters.OrderingFilter]
    ordering = ["id"]

    def handle_exception(self, exc):
        if isinstance(exc, ValidationError):
            return Response({"detail": exc.detail}, status=status.HTTP_400_BAD_REQUEST)
        return super().handle_exception(exc)


class DoctorViewSet(BaseViewSet):
    """CRUD and analytics for doctors."""

    queryset = Doctor.objects.annotate(
        admission_count=Count("admission"),
        current_patients=Count("admission", filter=Q(admission__discharge_date__isnull=True)),
    )
    serializer_class = DoctorSerializer
    filterset_fields = ["specialty"]
    search_fields = ["name", "specialty", "license_number"]
    ordering_fields = ["name", "admission_count", "current_patients"]
    ordering = ["name"]

    @action(detail=True)
    def performance_metrics(self, request, pk=None):
        doctor = self.get_object()
        start_date = timezone.now() - timezone.timedelta(days=90)
        admissions = doctor.admission_set.all()
        total = admissions.count()
        normal = admissions.filter(test_results="N").count()
        metrics = admissions.aggregate(
            total_patients=Count("patient", distinct=True),
            avg_stay_duration=Avg(F("discharge_date") - F("admission_date")),
            emergency_cases=Count("id", filter=Q(admission_type="EM")),
            avg_severity=Avg("severity"),
        )
        metrics["success_rate"] = round((normal / total) * 100, 2) if total else 0.0
        metrics["monthly_trends"] = list(
            admissions.filter(admission_date__gte=start_date)
            .annotate(month=TruncMonth("admission_date"))
            .values("month")
            .annotate(admissions=Count("id"), avg_severity=Avg("severity"))
            .order_by("month")
        )
        return Response(metrics)

    @action(detail=True)
    def current_patients(self, request, pk=None):
        doctor = self.get_object()
        admissions = doctor.admission_set.filter(discharge_date__isnull=True).select_related("patient").order_by("-admission_date")
        return Response(
            {
                "count": admissions.count(),
                "patients": PatientSerializer([admission.patient for admission in admissions], many=True, context={"request": request}).data,
            }
        )


class HospitalViewSet(BaseViewSet):
    """CRUD and occupancy analytics for hospitals."""

    queryset = Hospital.objects.annotate(
        current_occupancy=Count("admission", filter=Q(admission__discharge_date__isnull=True))
    )
    serializer_class = HospitalSerializer
    filterset_fields = ["capacity"]
    search_fields = ["name", "address"]
    ordering_fields = ["name", "capacity", "current_occupancy"]
    ordering = ["name"]

    @action(detail=True)
    def statistics(self, request, pk=None):
        hospital = self.get_object()
        admissions = hospital.admission_set.all()
        total = admissions.count()
        emergency = admissions.filter(admission_type="EM").count()
        stats = admissions.aggregate(
            total_admissions=Count("id"),
            avg_stay=Avg(F("discharge_date") - F("admission_date")),
            avg_severity=Avg("severity"),
            total_revenue=Sum("billing_amount"),
        )
        stats["emergency_rate"] = round((emergency / total) * 100, 2) if total else 0.0
        stats["admission_types"] = dict(admissions.values_list("admission_type").annotate(count=Count("id")))
        stats["severity_distribution"] = dict(admissions.values_list("severity").annotate(count=Count("id")))
        stats["test_results"] = dict(admissions.values_list("test_results").annotate(count=Count("id")))
        return Response(stats)

    @action(detail=True)
    def occupancy(self, request, pk=None):
        hospital = self.get_object()
        occupancy = list(
            hospital.admission_set.filter(discharge_date__isnull=True)
            .values("room_number")
            .annotate(patient_count=Count("id"), avg_severity=Avg("severity"))
            .order_by("room_number")
        )
        current = len(occupancy)
        return Response(
            {
                "total_capacity": hospital.capacity,
                "current_occupancy": current,
                "occupancy_rate": round((current / hospital.capacity) * 100, 2) if hospital.capacity else 0.0,
                "room_details": occupancy,
            }
        )


class PatientViewSet(BaseViewSet):
    """CRUD and medical-history endpoints for patients."""

    queryset = Patient.objects.all()
    serializer_class = PatientSerializer
    filterset_fields = ["gender", "blood_type"]
    search_fields = ["name", "medical_number"]
    ordering_fields = ["name", "date_of_birth"]
    ordering = ["name"]

    @action(detail=True)
    def medical_history(self, request, pk=None):
        patient = self.get_object()
        admissions = patient.admissions.select_related("doctor", "hospital", "insurance_provider").order_by("-admission_date")
        return Response(
            {
                "summary": {
                    "total_admissions": admissions.count(),
                    "total_hospitals": admissions.values("hospital").distinct().count(),
                    "conditions": list(admissions.values_list("medical_condition", flat=True).distinct()),
                },
                "admissions": AdmissionReadSerializer(admissions, many=True, context={"request": request}).data,
            }
        )

    @action(detail=True)
    def treatment_summary(self, request, pk=None):
        patient = self.get_object()
        admissions = patient.admissions.all()
        summary = admissions.aggregate(
            total_visits=Count("id"),
            total_cost=Sum("billing_amount"),
            avg_stay=Avg(F("discharge_date") - F("admission_date")),
            avg_severity=Avg("severity"),
            emergency_visits=Count("id", filter=Q(admission_type="EM")),
        )
        summary["outcomes"] = dict(admissions.values_list("test_results").annotate(count=Count("id")))
        summary["yearly_trends"] = list(
            admissions.annotate(year=ExtractYear("admission_date"))
            .values("year")
            .annotate(visits=Count("id"), total_cost=Sum("billing_amount"), avg_severity=Avg("severity"))
            .order_by("year")
        )
        return Response(summary)


class AdmissionViewSet(BaseViewSet):
    """CRUD and analytics for admissions."""

    queryset = Admission.objects.select_related("patient", "doctor", "hospital", "insurance_provider")
    filterset_fields = ["admission_type", "severity", "test_results", "hospital", "doctor", "patient"]
    search_fields = ["medical_condition", "room_number", "insurance_claim_number", "patient__name", "doctor__name", "hospital__name"]
    ordering_fields = ["admission_date", "discharge_date", "billing_amount", "severity"]
    ordering = ["-admission_date"]

    def get_serializer_class(self):
        if self.action in {"list", "retrieve"}:
            return AdmissionReadSerializer
        return AdmissionWriteSerializer

    @action(detail=False)
    def analytics(self, request):
        queryset = self.get_queryset()
        total = queryset.count()
        thirty_days_ago = timezone.now() - timezone.timedelta(days=30)
        stats = queryset.aggregate(
            total_admissions=Count("id"),
            active_admissions=Count("id", filter=Q(discharge_date__isnull=True)),
            avg_stay=Avg(F("discharge_date") - F("admission_date")),
            total_billing=Sum("billing_amount"),
            avg_billing=Avg("billing_amount"),
        )
        stats["admission_types"] = dict(queryset.values_list("admission_type").annotate(count=Count("id")))
        stats["monthly_breakdown"] = list(
            queryset.filter(admission_date__gte=thirty_days_ago)
            .annotate(month=TruncMonth("admission_date"))
            .values("month")
            .annotate(count=Count("id"), avg_severity=Avg("severity"), total_billing=Sum("billing_amount"))
            .order_by("month")
        )
        stats["has_data"] = total > 0
        return Response(stats)

    @action(detail=False, methods=["post"])
    def bulk_discharge(self, request):
        condition = (request.data.get("condition") or "").strip()
        if not condition:
            return Response({"condition": "This field is required."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            min_stay_days = int(request.data.get("min_stay_days", 1))
        except (TypeError, ValueError):
            return Response({"min_stay_days": "Must be an integer."}, status=status.HTTP_400_BAD_REQUEST)

        if min_stay_days < 0:
            return Response({"min_stay_days": "Must be zero or greater."}, status=status.HTTP_400_BAD_REQUEST)

        discharge_date = timezone.now()
        eligible = self.get_queryset().filter(
            discharge_date__isnull=True,
            medical_condition__icontains=condition,
            admission_date__lte=discharge_date - timezone.timedelta(days=min_stay_days),
        )
        discharged_count = eligible.update(discharge_date=discharge_date)
        return Response({"status": "success", "discharged_count": discharged_count})


class InsuranceProviderViewSet(BaseViewSet):
    """CRUD and claims analytics for insurance providers."""

    queryset = InsuranceProvider.objects.annotate(
        total_claims=Count("admission"),
        total_amount_covered=Sum("admission__billing_amount"),
    )
    serializer_class = InsuranceProviderSerializer
    filterset_fields = ["coverage_type"]
    search_fields = ["name", "contact_number", "policy_prefix"]
    ordering_fields = ["name", "total_claims", "total_amount_covered"]
    ordering = ["name"]

    @action(detail=True)
    def claims_analysis(self, request, pk=None):
        provider = self.get_object()
        claims = provider.admission_set.all()
        analysis = claims.aggregate(
            total_claims=Count("id"),
            total_amount=Sum("billing_amount"),
            avg_claim_amount=Avg("billing_amount"),
            max_claim=Max("billing_amount"),
            min_claim=Min("billing_amount"),
        )
        analysis["severity_distribution"] = dict(claims.values_list("severity").annotate(count=Count("id")))
        analysis["monthly_trends"] = list(
            claims.annotate(month=TruncMonth("admission_date"))
            .values("month")
            .annotate(claims=Count("id"), total_amount=Sum("billing_amount"), avg_amount=Avg("billing_amount"))
            .order_by("month")
        )
        return Response(analysis)

    @action(detail=True)
    def active_claims(self, request, pk=None):
        provider = self.get_object()
        active_claims = provider.admission_set.filter(discharge_date__isnull=True).select_related("patient", "doctor", "hospital").order_by("-admission_date")
        return Response(
            {
                "count": active_claims.count(),
                "total_pending": active_claims.aggregate(total=Sum("billing_amount"))["total"] or 0,
                "claims": AdmissionReadSerializer(active_claims, many=True, context={"request": request}).data,
            }
        )


class SystemStatsView(APIView):
    """System-wide statistics endpoint."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        total_admissions = Admission.objects.count()
        emergency_count = Admission.objects.filter(admission_type="EM").count()
        stats = {
            "total_patients": Patient.objects.count(),
            "total_doctors": Doctor.objects.count(),
            "total_hospitals": Hospital.objects.count(),
            "total_admissions": total_admissions,
            "active_admissions": Admission.objects.filter(discharge_date__isnull=True).count(),
            "avg_hospital_occupancy": Hospital.objects.annotate(
                occupancy=Count("admission", filter=Q(admission__discharge_date__isnull=True))
            ).aggregate(avg=Avg("occupancy"))["avg"] or 0,
            "emergency_rate": round((emergency_count / total_admissions) * 100, 2) if total_admissions else 0.0,
        }
        return Response(stats)


class HealthCheckView(APIView):
    """Unauthenticated health check endpoint."""

    permission_classes = [AllowAny]

    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
            return Response({"status": "healthy", "database": "connected", "timestamp": timezone.now()})
        except Exception as exc:
            return Response({"status": "unhealthy", "database": "unavailable", "error": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
