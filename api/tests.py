"""Focused smoke tests for the Healthcare API."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Admission, Doctor, Hospital, InsuranceProvider, Patient


class HealthcareTestDataMixin:
    def create_healthcare_data(self):
        self.hospital = Hospital.objects.create(
            name="Test Hospital",
            address="123 Test Street",
            capacity=10,
            phone_number="(123) 456-7890",
        )
        self.doctor = Doctor.objects.create(
            name="Dr. Test",
            specialty="General",
            license_number="AB123456",
        )
        self.insurance = InsuranceProvider.objects.create(
            name="Test Insurance",
            contact_number="(123) 456-7890",
            coverage_type="BASIC",
            policy_prefix="TST",
        )
        self.patient = Patient.objects.create(
            name="John Doe",
            date_of_birth=date(1990, 1, 1),
            gender="M",
            blood_type="A+",
            medical_number="MED123456",
        )
        self.admission = Admission.objects.create(
            patient=self.patient,
            doctor=self.doctor,
            hospital=self.hospital,
            insurance_provider=self.insurance,
            admission_date=timezone.now(),
            admission_type="EM",
            severity=4,
            medical_condition="Test Condition",
            medication="Test Medication",
            test_results="N",
            room_number="A-123",
            billing_amount=Decimal("1000.00"),
        )


class ModelValidationTests(HealthcareTestDataMixin, TestCase):
    def setUp(self):
        self.create_healthcare_data()

    def test_patient_age_property(self):
        self.assertGreaterEqual(self.patient.age, 0)

    def test_future_date_of_birth_is_invalid(self):
        patient = Patient(
            name="Future Patient",
            date_of_birth=timezone.now().date() + timezone.timedelta(days=1),
            gender="M",
            blood_type="A+",
            medical_number="MED999999",
        )
        with self.assertRaises(ValidationError):
            patient.full_clean()

    def test_emergency_requires_high_severity(self):
        admission = Admission(
            patient=self.patient,
            doctor=self.doctor,
            hospital=self.hospital,
            insurance_provider=self.insurance,
            admission_date=timezone.now(),
            admission_type="EM",
            severity=1,
            medical_condition="Emergency test",
            medication="Medication",
            test_results="N",
            room_number="A-124",
            billing_amount=Decimal("1000.00"),
        )
        with self.assertRaises(ValidationError):
            admission.full_clean()


class HealthcareAPITests(HealthcareTestDataMixin, APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="tester", password="testpass12345")
        self.client.force_authenticate(user=self.user)
        self.create_healthcare_data()

    def test_health_check_is_public(self):
        self.client.force_authenticate(user=None)
        response = self.client.get(reverse("health-check"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["status"], "healthy")

    def test_list_endpoints(self):
        for name in ["doctor-list", "hospital-list", "patient-list", "admission-list"]:
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, status.HTTP_200_OK, name)
            self.assertIn("results", response.data)

    def test_admission_detail_uses_nested_read_serializer(self):
        response = self.client.get(reverse("admission-detail", args=[self.admission.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["patient"]["name"], self.patient.name)

    def test_bulk_discharge_validates_condition(self):
        response = self.client.post(reverse("admission-bulk-discharge"), {"min_stay_days": 0}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_system_stats_handles_empty_database_after_delete(self):
        Admission.objects.all().delete()
        response = self.client.get(reverse("system-stats"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["emergency_rate"], 0.0)
