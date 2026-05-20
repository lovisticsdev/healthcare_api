"""Serializers for the Healthcare API."""

from __future__ import annotations

from django.db.models import Sum
from django.utils import timezone
from rest_framework import serializers

from .models import Admission, Doctor, Hospital, InsuranceProvider, Patient


class BaseNameSerializer(serializers.HyperlinkedModelSerializer):
    """Base serializer for models with common name/timestamp fields."""

    class Meta:
        fields = ["url", "id", "name", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate_name(self, value: str) -> str:
        value = (value or "").strip()
        if not value:
            raise serializers.ValidationError("Name cannot be empty.")
        return value


class DoctorSerializer(BaseNameSerializer):
    """Serializer for doctors and lightweight workload metrics."""

    admission_count = serializers.SerializerMethodField()
    current_patients = serializers.SerializerMethodField()

    class Meta(BaseNameSerializer.Meta):
        model = Doctor
        fields = BaseNameSerializer.Meta.fields + [
            "specialty",
            "license_number",
            "admission_count",
            "current_patients",
        ]

    def get_admission_count(self, obj: Doctor) -> int:
        return getattr(obj, "admission_count", None) or obj.admission_set.count()

    def get_current_patients(self, obj: Doctor) -> int:
        return getattr(obj, "current_patients", None) or obj.admission_set.filter(discharge_date__isnull=True).count()

    def validate_license_number(self, value: str) -> str:
        from .validators import validate_medical_license

        value = (value or "").strip().upper()
        validate_medical_license(value)
        return value


class HospitalSerializer(BaseNameSerializer):
    """Serializer for hospitals and occupancy metrics."""

    current_occupancy = serializers.SerializerMethodField()
    occupancy_rate = serializers.SerializerMethodField()

    class Meta(BaseNameSerializer.Meta):
        model = Hospital
        fields = BaseNameSerializer.Meta.fields + [
            "address",
            "capacity",
            "phone_number",
            "current_occupancy",
            "occupancy_rate",
        ]

    def get_current_occupancy(self, obj: Hospital) -> int:
        return getattr(obj, "current_occupancy", None) or obj.admission_set.filter(discharge_date__isnull=True).count()

    def get_occupancy_rate(self, obj: Hospital) -> float:
        if not obj.capacity:
            return 0.0
        return round((self.get_current_occupancy(obj) / obj.capacity) * 100, 2)

    def validate_phone_number(self, value: str) -> str:
        if value:
            from .validators import validate_phone_number

            validate_phone_number(value)
        return value


class InsuranceProviderSerializer(BaseNameSerializer):
    """Serializer for insurance providers and claim metrics."""

    total_claims = serializers.SerializerMethodField()
    total_amount_covered = serializers.SerializerMethodField()

    class Meta(BaseNameSerializer.Meta):
        model = InsuranceProvider
        fields = BaseNameSerializer.Meta.fields + [
            "contact_number",
            "coverage_type",
            "policy_prefix",
            "total_claims",
            "total_amount_covered",
        ]

    def get_total_claims(self, obj: InsuranceProvider) -> int:
        return getattr(obj, "total_claims", None) or obj.admission_set.count()

    def get_total_amount_covered(self, obj: InsuranceProvider):
        value = getattr(obj, "total_amount_covered", None)
        if value is not None:
            return value
        return obj.admission_set.aggregate(total=Sum("billing_amount"))["total"] or 0


class PatientSerializer(BaseNameSerializer):
    """Serializer for patients."""

    age = serializers.IntegerField(read_only=True)
    admission_history = serializers.SerializerMethodField()

    class Meta(BaseNameSerializer.Meta):
        model = Patient
        fields = BaseNameSerializer.Meta.fields + [
            "date_of_birth",
            "age",
            "gender",
            "blood_type",
            "contact_number",
            "emergency_contact",
            "medical_number",
            "admission_history",
        ]

    def get_admission_history(self, obj: Patient) -> dict:
        admissions = obj.admissions.all()
        last_admission = admissions.order_by("-admission_date").first()
        return {
            "total_admissions": admissions.count(),
            "last_admission": last_admission.admission_date if last_admission else None,
            "conditions": list(admissions.values_list("medical_condition", flat=True).distinct()),
        }

    def validate(self, data):
        if "date_of_birth" in data:
            from .validators import validate_age

            validate_age(data["date_of_birth"])
        return data


class AdmissionWriteSerializer(serializers.HyperlinkedModelSerializer):
    """Write serializer for admission create/update operations."""

    class Meta:
        model = Admission
        fields = [
            "url",
            "id",
            "patient",
            "doctor",
            "hospital",
            "insurance_provider",
            "admission_date",
            "discharge_date",
            "admission_type",
            "severity",
            "medical_condition",
            "diagnosis",
            "medication",
            "test_results",
            "room_number",
            "billing_amount",
            "insurance_claim_number",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]

    def validate(self, data):
        instance = getattr(self, "instance", None)
        admission_date = data.get("admission_date", getattr(instance, "admission_date", None))
        discharge_date = data.get("discharge_date", getattr(instance, "discharge_date", None))
        admission_type = data.get("admission_type", getattr(instance, "admission_type", None))
        severity = data.get("severity", getattr(instance, "severity", None))
        hospital = data.get("hospital", getattr(instance, "hospital", None))

        if admission_date and discharge_date and discharge_date < admission_date:
            raise serializers.ValidationError({"discharge_date": "Discharge date cannot be before admission date."})

        if admission_type == "EM" and severity is not None and int(severity) < 3:
            raise serializers.ValidationError({"severity": "Emergency admissions must have severity 3 or higher."})

        if hospital and discharge_date is None:
            active_patients = hospital.admission_set.filter(discharge_date__isnull=True)
            if instance and instance.pk:
                active_patients = active_patients.exclude(pk=instance.pk)
            if active_patients.count() >= hospital.capacity:
                raise serializers.ValidationError("Hospital is at maximum capacity.")

        return data


class AdmissionReadSerializer(AdmissionWriteSerializer):
    """Read serializer with nested relation details and derived status."""

    patient = PatientSerializer(read_only=True)
    doctor = DoctorSerializer(read_only=True)
    hospital = HospitalSerializer(read_only=True)
    insurance_provider = InsuranceProviderSerializer(read_only=True)
    duration = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta(AdmissionWriteSerializer.Meta):
        fields = AdmissionWriteSerializer.Meta.fields + ["duration", "status"]

    def get_duration(self, obj: Admission):
        if not obj.admission_date:
            return None
        end = obj.discharge_date or timezone.now()
        return max((end - obj.admission_date).days, 0)

    def get_status(self, obj: Admission) -> str:
        return "Discharged" if obj.discharge_date else "Active"


DetailedAdmissionSerializer = AdmissionReadSerializer
AdmissionSerializer = AdmissionWriteSerializer
