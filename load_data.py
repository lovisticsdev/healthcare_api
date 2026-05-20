"""Compatibility wrapper for the CSV loader.

Prefer:
    python manage.py load_healthcare_data data/healthcare_dataset.csv --replace
"""

from __future__ import annotations

import os
import sys

import django
from django.core.management import call_command

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()


def main() -> None:
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "data/healthcare_dataset.csv"
    call_command("load_healthcare_data", csv_path, "--replace")


if __name__ == "__main__":
    main()
