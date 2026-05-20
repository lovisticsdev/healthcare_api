# Healthcare API

Healthcare API is a Django REST Framework application for managing healthcare records and analytics across doctors, hospitals, patients, admissions, and insurance providers. It includes authenticated CRUD endpoints, browsable API support, Swagger/ReDoc documentation, CSV import tooling, and focused smoke tests.

## Features

- Authenticated CRUD endpoints for healthcare resources.
- Session and basic authentication through Django REST Framework.
- Filtering, searching, ordering, throttling, and paginated responses.
- Swagger UI at `/docs/` and ReDoc at `/redoc/`.
- Public health check at `/api/v1/health/`.
- System-wide statistics at `/api/v1/stats/`.
- CSV import command for `data/healthcare_dataset.csv`.
- Admin UI styling under `static/admin/`.

## Project Structure

```text
healthcare_api/
|-- api/
|   |-- management/commands/load_healthcare_data.py
|   |-- migrations/
|   |-- templates/
|   |-- models.py
|   |-- serializers.py
|   |-- urls.py
|   |-- views.py
|   `-- tests.py
|-- config/
|   |-- settings.py
|   |-- urls.py
|   |-- asgi.py
|   `-- wsgi.py
|-- data/
|   `-- healthcare_dataset.csv
|-- logs/
|   `-- .gitkeep
|-- scripts/
|   |-- run.ps1
|   `-- run.sh
|-- static/
|-- manage.py
|-- load_data.py
|-- Makefile
|-- requirements.txt
|-- .env.example
`-- README.md
```

## Requirements

- Python 3.10+
- SQLite for local development, configured by default
- Dependencies listed in `requirements.txt`

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Helper scripts are also available:

```bash
bash scripts/run.sh
```

```powershell
.\scripts\run.ps1
```

## Local URLs

```text
Home:      http://127.0.0.1:8000/
API root:  http://127.0.0.1:8000/api/v1/
Swagger:   http://127.0.0.1:8000/docs/
ReDoc:     http://127.0.0.1:8000/redoc/
Admin:     http://127.0.0.1:8000/admin/
Health:    http://127.0.0.1:8000/api/v1/health/
```

## Core Endpoints

```text
/api/v1/doctors/
/api/v1/hospitals/
/api/v1/patients/
/api/v1/admissions/
/api/v1/insurance/
/api/v1/stats/
/api/v1/health/
```

Selected analytics/actions:

```text
/api/v1/doctors/{id}/performance_metrics/
/api/v1/doctors/{id}/current_patients/
/api/v1/hospitals/{id}/statistics/
/api/v1/hospitals/{id}/occupancy/
/api/v1/patients/{id}/medical_history/
/api/v1/patients/{id}/treatment_summary/
/api/v1/admissions/analytics/
/api/v1/admissions/bulk_discharge/
/api/v1/insurance/{id}/claims_analysis/
/api/v1/insurance/{id}/active_claims/
```

Most endpoints require authentication. The health check is public.

## Load Sample Data

```bash
python manage.py load_healthcare_data data/healthcare_dataset.csv --limit 1000 --replace
```

The compatibility wrapper still works:

```bash
python load_data.py data/healthcare_dataset.csv
```

## Tests

```bash
python manage.py test
```

The tests cover model validation, public health checks, authenticated list endpoints, nested admission reads, bulk-discharge validation, and empty-database stats behavior.

## Environment Variables

See `.env.example` for local defaults.

```text
DJANGO_SECRET_KEY
DJANGO_DEBUG
DJANGO_ALLOWED_HOSTS
DJANGO_CORS_ALLOWED_ORIGINS
DJANGO_SQLITE_PATH
DJANGO_LOG_LEVEL
```

## Notes

`db.sqlite3`, `.env`, logs, media uploads, collected static files, cache directories, and Python bytecode are intentionally ignored. The sample CSV in `data/` is tracked because it supports the import workflow.
