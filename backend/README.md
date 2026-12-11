# Musawu API foundation

Django REST Framework API with PostgreSQL support, rotating JWT authentication with refresh-token blacklisting, facility membership isolation, patient/appointment endpoints and audit events.

## Local development (Windows PowerShell)

From the repository's `backend` directory:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Set a long random `DJANGO_SECRET_KEY` in `.env`. For a quick local smoke test, remove/comment `DATABASE_URL` to use SQLite. For shared development, configure PostgreSQL.

```powershell
python manage.py makemigrations core
python manage.py migrate
python manage.py seed_roles\npython manage.py createsuperuser
python manage.py test
python manage.py runserver
```

Commit generated migration files to Git. The Docker Compose `--run-syncdb` startup is a development bootstrap only; production releases must use reviewed, committed migrations and a controlled deployment job.

## API

- `POST /api/v1/auth/token/` — JWT using username/password.
- `POST /api/v1/auth/token/refresh/` — refresh JWT.
- `GET /api/v1/facilities/` — active facilities available to the signed-in user.
- `GET /api/v1/dashboard/` — selected facility operational counts.
- `GET/POST /api/v1/patients/` — search/register patients.
- `GET/PATCH /api/v1/patients/{uuid}/` — read/update patient demographics.
- `GET/POST /api/v1/appointments/` — list/create appointments.

For facility-scoped requests send `Authorization: Bearer <access-token>` and `X-Facility-ID: <facility-uuid>`. A facility ID is only a selector; the API verifies active membership on every request.

## Current limitations

This is an initial backend slice, not a production hospital release. It does not yet include user invitation and MFA, token revocation, complete permission administration, encounter signing, prescriptions, laboratory verification, admissions, accounting posting services, bank reconciliation, private document storage, or one-click audit pack generation. Audit event immutability still requires database grants/triggers and a hardened operational pipeline. Run and extend automated tests, review migrations, and complete security/clinical governance before real patient data is used.
