"""Load healthcare CSV data into the Django models."""

from __future__ import annotations

import logging
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from typing import Any

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from api.models import Admission, Doctor, Hospital, InsuranceProvider, Patient

logger = logging.getLogger(__name__)

GENDER_MAP = {"Male": "M", "Female": "F", "Other": "O"}
ADMISSION_TYPE_MAP = {"Emergency": "EM", "Urgent": "UR", "Elective": "EL"}
TEST_RESULTS_MAP = {"Normal": "N", "Abnormal": "A", "Inconclusive": "I"}


def calculate_severity(row: dict[str, Any]) -> int:
    if row.get("Admission Type") == "Emergency":
        return 4 if "critical" in str(row.get("Medical Condition", "")).lower() else 3
    severity = 1
    critical_terms = {"severe", "critical", "acute", "emergency", "cancer"}
    if any(term in str(row.get("Medical Condition", "")).lower() for term in critical_terms):
        severity += 2
    return min(max(severity, 1), 4)


def format_room_number(value: Any) -> str:
    try:
        return f"A-{int(value):03d}"
    except (TypeError, ValueError):
        return "A-000"


def format_billing_amount(value: Any) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def generate_medical_number(name: str, index: int) -> str:
    prefix = "".join(ch for ch in str(name) if ch.isalpha())[:3].upper() or "XXX"
    return f"MED{prefix}{index:06d}"


class Command(BaseCommand):
    help = "Load healthcare records from a CSV file."

    def add_arguments(self, parser):
        parser.add_argument("csv_path", nargs="?", default="data/healthcare_dataset.csv")
        parser.add_argument("--limit", type=int, default=10000)
        parser.add_argument("--replace", action="store_true", help="Delete existing healthcare data before import.")

    def handle(self, *args, **options):
        csv_path = Path(options["csv_path"]).resolve()
        if not csv_path.exists():
            raise CommandError(f"CSV file not found: {csv_path}")

        limit = options["limit"]
        replace = options["replace"]
        self.stdout.write(f"Loading {csv_path} with limit={limit} replace={replace}")

        df = pd.read_csv(csv_path, nrows=limit)
        required_columns = {
            "Name",
            "Age",
            "Gender",
            "Blood Type",
            "Medical Condition",
            "Date of Admission",
            "Doctor",
            "Hospital",
            "Insurance Provider",
            "Billing Amount",
            "Room Number",
            "Admission Type",
            "Discharge Date",
            "Medication",
            "Test Results",
        }
        missing = required_columns - set(df.columns)
        if missing:
            raise CommandError(f"CSV is missing required columns: {', '.join(sorted(missing))}")

        processed = 0
        skipped = 0
        with transaction.atomic():
            if replace:
                Admission.objects.all().delete()
                Patient.objects.all().delete()
                Doctor.objects.all().delete()
                Hospital.objects.all().delete()
                InsuranceProvider.objects.all().delete()

            doctor_map = {}
            for idx, doctor_name in enumerate(sorted(df["Doctor"].dropna().unique()), 1):
                doctor, _ = Doctor.objects.get_or_create(
                    name=doctor_name,
                    defaults={"specialty": "General", "license_number": f"AB{idx:06d}"},
                )
                doctor_map[doctor_name] = doctor

            hospital_map = {}
            for hospital_name in sorted(df["Hospital"].dropna().unique()):
                hospital, _ = Hospital.objects.get_or_create(
                    name=hospital_name,
                    defaults={"address": "Unknown", "capacity": 1000, "phone_number": ""},
                )
                hospital_map[hospital_name] = hospital

            insurance_map = {}
            for idx, provider_name in enumerate(sorted(df["Insurance Provider"].dropna().unique()), 1):
                provider, _ = InsuranceProvider.objects.get_or_create(
                    name=provider_name,
                    defaults={
                        "contact_number": "(123) 456-7890",
                        "coverage_type": "STANDARD",
                        "policy_prefix": f"POL{idx:05d}",
                    },
                )
                insurance_map[provider_name] = provider

            for idx, row in df.iterrows():
                try:
                    row_data = row.to_dict()
                    age_days = int(365.25 * int(row_data["Age"]))
                    patient = Patient.objects.create(
                        name=row_data["Name"],
                        date_of_birth=timezone.now().date() - timezone.timedelta(days=age_days),
                        gender=GENDER_MAP.get(row_data["Gender"], "O"),
                        blood_type=row_data["Blood Type"],
                        medical_number=generate_medical_number(row_data["Name"], idx + 1),
                    )
                    admission_date = timezone.make_aware(pd.to_datetime(row_data["Date of Admission"]).to_pydatetime())
                    discharge_date = timezone.make_aware(pd.to_datetime(row_data["Discharge Date"]).to_pydatetime())
                    Admission.objects.create(
                        patient=patient,
                        doctor=doctor_map[row_data["Doctor"]],
                        hospital=hospital_map[row_data["Hospital"]],
                        insurance_provider=insurance_map[row_data["Insurance Provider"]],
                        admission_date=admission_date,
                        discharge_date=discharge_date,
                        admission_type=ADMISSION_TYPE_MAP[row_data["Admission Type"]],
                        severity=calculate_severity(row_data),
                        medical_condition=row_data["Medical Condition"],
                        diagnosis="",
                        medication=row_data["Medication"],
                        test_results=TEST_RESULTS_MAP[row_data["Test Results"]],
                        room_number=format_room_number(row_data["Room Number"]),
                        billing_amount=format_billing_amount(row_data["Billing Amount"]),
                    )
                    processed += 1
                except Exception as exc:  # noqa: BLE001 - log-and-skip importer behavior
                    skipped += 1
                    logger.warning("Skipped row %s: %s", idx, exc)

        self.stdout.write(self.style.SUCCESS(f"Import complete: processed={processed}, skipped={skipped}"))
