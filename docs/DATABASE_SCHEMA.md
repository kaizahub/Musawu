# Musawu database schema and connection

## One source of truth

**The Django ORM models and committed Django migrations are the authoritative database schema.** The production database must be PostgreSQL. Do not apply the old hand-written `database/schema.sql` to a Django-managed database.

Authoritative source files:

- Models: `backend/core/models.py`
- Migrations: `backend/core/migrations/`
- Django settings: `backend/config/settings.py`
- API routes: `backend/config/urls.py` and `backend/core/urls.py`

The current migration chain contains migrations `0001_initial` through `0013_payroll`. CI checks for model/migration drift, applies the migrations to PostgreSQL, seeds role permissions and runs the backend tests against PostgreSQL.

## Data domains

The current Django schema contains these main entities:

| Domain | Main entities |
|---|---|
| Identity and tenancy | User, Facility, Membership, Role, Permission, RolePermission |
| Patient administration | Patient, Department, Appointment |
| Clinical records | Encounter, PatientAllergy, ClinicalObservation, AuditEvent |
| Laboratory | LabTestDefinition, LabOrder, LabOrderTest, LabSpecimen, LabResult |
| Pharmacy and inventory | MedicationOrder, MedicationOrderLine, MedicationDispense, InventoryItem, StockLocation, StockBatch, StockMovement |
| Inpatient | Ward, Bed, Admission, BedTransfer |
| Billing and insurance | Invoice, InvoiceLine, PatientPayment, PaymentRefund, InsuranceProvider, InsurancePolicy, InsuranceClaim, InsuranceClaimSettlement |
| Accounting | ChartOfAccount, AccountingPeriod, JournalEntry, JournalLine, FinancialAccountMapping |
| Procurement | Supplier, PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine |
| Nursing | NursingCarePlan, NursingCareTask, NursingNote, MedicationAdministration |
| Human resources | EmployeeProfile, EmploymentContract, WorkShift, ShiftAssignment, AttendanceRecord, LeaveRequest, PayrollRule, PayrollRun, PayrollItem, PayrollDeductionLine |

Every facility-owned clinical, financial and operational record must be scoped to a facility. API requests identify the selected facility using `X-Facility-ID`; the backend verifies the user's active membership and permissions. The header is not itself an authorization mechanism.

## Create and connect the PostgreSQL database

1. Create a PostgreSQL database and a dedicated application database user.
2. Configure the backend environment with:
   - `DJANGO_DEBUG=false`
   - a unique, high-entropy `DJANGO_SECRET_KEY`
   - `DATABASE_URL=postgres://USER:PASSWORD@HOST:5432/DATABASE`
   - exact `DJANGO_ALLOWED_HOSTS`
   - exact `CORS_ALLOWED_ORIGINS` for the deployed frontend
   - exact `CSRF_TRUSTED_ORIGINS` where required
3. Keep database credentials and secrets in the hosting provider's secret manager. Never commit them.
4. Deploy the backend and run the committed migrations as a controlled release step:

```powershell
cd backend
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
python manage.py migrate --noinput
python manage.py seed_roles
```

5. Create the initial platform administrator securely, create the first facility, and assign a facility membership and least-privilege role. Do not create default production passwords or public registration that grants administrator access.
6. Verify database readiness at `GET /api/v1/health/`. A healthy response requires a successful database query.
7. Verify login at `POST /api/v1/auth/token/`, list memberships at `GET /api/v1/facilities/`, then use the selected facility ID in `X-Facility-ID` for facility API calls.

## Frontend connection

The frontend is `index.html`. Its connection workflow accepts the deployed API base URL, checks `/api/v1/health/` before attempting authentication, signs in to the API, loads the user's active facilities and then loads facility records through authenticated API calls.

The frontend cannot connect to a database directly. All database reads and writes must go through the Django API. Do not put a PostgreSQL connection string, database password or privileged service credential in browser code.

## Local development only

For local development, copy `backend/.env.example` to `backend/.env`, set `DJANGO_DEBUG=true`, install `backend/requirements.txt`, then run migrations and the development server. SQLite is allowed only for local development or isolated tests. Shared testing and production must use PostgreSQL.

## Schema change procedure

For every schema change:

1. Update the Django model.
2. Generate a migration with `python manage.py makemigrations`.
3. Review the migration for data safety, constraints, indexes and reversibility.
4. Commit the model and migration together.
5. Run `python manage.py makemigrations --check --dry-run`, apply migrations to PostgreSQL and run the full test suite.
6. Back up production before applying a migration and use a reviewed deployment procedure.

Never edit a live database schema manually to bypass migrations. Never use `migrate --run-syncdb` as a production schema deployment process.

## Current connection status

Repository code and migrations do not mean a live database has already been provisioned or connected. A real connection requires a PostgreSQL instance, its private `DATABASE_URL`, backend hosting/environment variables, frontend origin/CORS configuration, and initial administrator/facility setup. These deployment secrets are intentionally not stored in this repository.
