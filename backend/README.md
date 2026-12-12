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
python manage.py seed_roles
python manage.py seed_chart_of_accounts --facility <FACILITY_UUID>\npython manage.py createsuperuser
python manage.py test
python manage.py runserver
```

Commit generated migration files to Git. The Docker Compose `--run-syncdb` startup is a development bootstrap only; production releases must use reviewed, committed migrations and a controlled deployment job. Non-debug deployments now require `DATABASE_URL`; SQLite is rejected outside development mode.

## API

- `GET /api/v1/health/` — database readiness probe; returns success only when the API can execute a database query.

- `POST /api/v1/auth/token/` — JWT using username/password.
- `POST /api/v1/auth/token/refresh/` — refresh JWT.
- `GET /api/v1/facilities/` — active facilities available to the signed-in user.
- `GET /api/v1/dashboard/` — selected facility operational counts.
- `GET/POST /api/v1/patients/` — search/register patients.
- `GET/PATCH /api/v1/patients/{uuid}/` — read/update patient demographics.
- `GET/POST /api/v1/appointments/` — list/create appointments.
- `GET/POST /api/v1/clinical/encounters/` — list/create clinical encounters (optional `?patient=<uuid>`).
- `GET/PATCH /api/v1/clinical/encounters/{uuid}/` — read/update an open encounter.
- `POST /api/v1/clinical/encounters/{uuid}/sign/` — sign an encounter as its assigned clinician; signed records are locked.
- `GET/POST /api/v1/clinical/allergies/` — list/record patient allergies (optional patient filter).
- `GET/POST /api/v1/clinical/observations/` — list/record vital signs and observations (optional patient filter). Supported codes: BP_SYS, BP_DIA, PULSE, TEMPERATURE, SPO2, RESP_RATE, HEIGHT, WEIGHT, GLUCOSE.
- `GET/POST /api/v1/laboratory/tests/` — list/create facility-specific laboratory test catalogue entries.
- `GET/POST /api/v1/laboratory/orders/` — list/create orders with multiple test-definition IDs.
- `GET/POST /api/v1/laboratory/specimens/` — list/record specimen collection and accession details.
- `POST /api/v1/laboratory/specimens/{uuid}/receive/` — record laboratory receipt of a collected specimen.
- `GET/POST /api/v1/laboratory/results/` — list/enter test results.
- `POST /api/v1/laboratory/results/{uuid}/verify/` — independent verification; the person entering a result cannot verify that same result.
- `GET/POST /api/v1/finance/accounts/` — facility chart of accounts.
- `GET/POST /api/v1/finance/periods/` — accounting periods.
- `GET/POST /api/v1/finance/journals/` — draft double-entry journals with line-level debit and credit amounts.
- `POST /api/v1/finance/journals/{uuid}/post/` — validate and post a balanced journal into an open period.
- `GET /api/v1/finance/reports/trial-balance/?from=YYYY-MM-DD&to=YYYY-MM-DD` — trial balance from posted journals.
- `GET /api/v1/finance/reports/income-statement/?from=YYYY-MM-DD&to=YYYY-MM-DD` — revenue, expenses and surplus/deficit from posted journals.
- `GET /api/v1/finance/reports/balance-sheet/?as_of=YYYY-MM-DD` — assets, liabilities, equity and current earnings from posted journals.
- `POST /api/v1/finance/periods/{uuid}/close/` — close an open period only after all draft journals are resolved.
- `GET/POST /api/v1/inventory/items/` and `GET/POST /api/v1/inventory/locations/` — manage facility inventory catalogue and stock locations.
- `POST /api/v1/inventory/receipts/` — receive a batch with expiry date, quantity and unit cost.
- `POST /api/v1/inventory/issues/` — issue stock only when the selected batch/location has sufficient balance.
- `POST /api/v1/inventory/transfers/` — transfer stock atomically between facility locations.
- `GET /api/v1/inventory/stock/` — view batch/location balances, stock value and reorder alerts.
- `GET/POST /api/v1/pharmacy/prescriptions/` — read medication orders or create a clinician prescription.
- `POST /api/v1/pharmacy/prescriptions/{uuid}/issue/` — issue a draft prescription by its prescribing clinician.
- `POST /api/v1/pharmacy/prescriptions/{uuid}/allergy-review/` — pharmacist records the allergy review and notes.
- `POST /api/v1/pharmacy/dispenses/` — dispense against an issued prescription, decrementing batch stock transactionally.

For facility-scoped requests send `Authorization: Bearer <access-token>` and `X-Facility-ID: <facility-uuid>`. A facility ID is only a selector; the API verifies active membership on every request.

## Current limitations

This is an initial backend slice, not a production hospital release. It does not yet include user invitation and MFA, token revocation, complete permission administration, formal amendment workflow for signed encounters, prescriptions, laboratory verification, admissions, accounting posting services, bank reconciliation, private document storage, or one-click audit pack generation. Audit event immutability still requires database grants/triggers and a hardened operational pipeline. Run and extend automated tests, review migrations, and complete security/clinical governance before real patient data is used.


## Inpatient workflows

The API now includes facility-scoped ward, bed and admission operations:

- `GET/POST /api/v1/inpatient/wards/` — read and configure wards.
- `GET/POST /api/v1/inpatient/beds/` — list/create beds; filter with `?ward=<uuid>` or `?status=AVAILABLE`.
- `GET/POST /api/v1/inpatient/admissions/` — view active/history admissions and admit a patient to an available bed.
- `POST /api/v1/inpatient/admissions/{id}/transfer/` — move an active admission to another available bed; a reason is mandatory.
- `POST /api/v1/inpatient/admissions/{id}/discharge/` — discharge an active admission; a discharge summary is mandatory.

Every request still requires an authenticated user, an active facility membership and the `X-Facility-ID` header. Inpatient actions have dedicated `INPATIENT.*` permissions. Admission, transfer and discharge operations are transactional, lock the relevant rows, maintain bed status and create audit events. Database constraints prevent a patient having more than one active admission and a bed having more than one active admission.

The current implementation is a backend workflow foundation. It does not yet provide nursing care plans, medication administration records (eMAR), observation escalation, theatre scheduling, ICU charting, discharge billing integration or a full bed-management user interface. These must be built and clinically validated before operational use.


## Revenue cycle: invoices, receipts and refunds

- `GET/POST /api/v1/billing/invoices/` — list facility invoices or create a draft with one or more charge lines.
- `POST /api/v1/billing/invoices/{id}/issue/` — issue a draft invoice.
- `POST /api/v1/billing/invoices/{id}/void/` — void an unpaid invoice with a recorded reason.
- `GET/POST /api/v1/billing/payments/` — list receipts or record a payment against an issued/part-paid invoice. Supply a unique `idempotency_key` to protect against duplicate submissions.
- `GET/POST /api/v1/billing/refunds/` — list or create refunds against a payment; a reason is mandatory and cumulative refunds cannot exceed the original payment.

Invoice line totals are calculated server-side from quantity × unit price. Payment amounts cannot exceed the net outstanding invoice balance. Refunds reduce the net amount paid and update the invoice balance/status. All workflows are facility-scoped, permission-controlled and audited.

**Automatic accounting integration:** invoice issue, receipt and refund events now attempt to post balanced journals using facility-approved mappings. Configure mappings at `GET/POST /api/v1/finance/account-mappings/` with event types `INVOICE_ISSUED`, `PAYMENT_CASH`, `PAYMENT_MOBILE_MONEY`, `PAYMENT_CARD`, `PAYMENT_BANK_TRANSFER`, `PAYMENT_INSURANCE`, `PAYMENT_OTHER` and `PAYMENT_REFUND`. Each mapping specifies one debit and one credit account belonging to the same facility; both must be active posting accounts. The accountant role receives mapping configuration permission; delegate it only under the facility's segregation-of-duties policy.

When an active mapping and open accounting period covering the event date exist, the source transaction and posted journal are created in the same database transaction. Journal source references are unique, so retries do not duplicate entries. If the mapping or open period is missing, the billing event remains recorded and an `ACCOUNTING_POSTING_PENDING` audit event identifies the reason; it is **not** silently treated as posted. Configure receivables/revenue, cash or clearing, and refund accounts only after accountant approval. This is an initial automatic-posting foundation: tax allocation, insurer remittance allocation, bank reconciliation, supplier payables, controlled reversal workflows and independent accountant acceptance remain outstanding.


## Insurance claims API

Insurance records are facility-scoped and require the corresponding `INSURANCE.*` permissions. The `INSURANCE_OFFICER` role is seeded with operational permissions; claim decision authority is deliberately not granted by default and must be delegated by a facility administrator.

- `GET/POST /api/v1/insurance/providers/` — payer/provider directory.
- `GET/POST /api/v1/insurance/policies/` — patient policy/member records; supports `?patient=<uuid>`.
- `GET/POST /api/v1/insurance/claims/` — draft claims; supports `?status=<status>`.
- `POST /api/v1/insurance/claims/{id}/submit/` — submit a draft claim.
- `POST /api/v1/insurance/claims/{id}/decision/` — record ACCEPTED, PARTIALLY_APPROVED or REJECTED payer decisions, including approved amount and reference.
- `GET/POST /api/v1/insurance/settlements/` — record payer remittances; supports `?claim=<uuid>`.

Claim submission checks policy validity. Decisions enforce consistent approved amounts. Settlement records are transactional and cannot exceed the approved outstanding claim amount. Claim and settlement actions create audit events. This is an internal workflow foundation only: it does not connect to insurer clearinghouses, validate eligibility with an external payer, submit electronic claims, or automatically post insurer receivables/cash to the general ledger. Reconciliation and facility-approved account mappings remain required.


## Procurement API

- `GET/POST /api/v1/procurement/suppliers/` — facility supplier directory.
- `GET/POST /api/v1/procurement/purchase-orders/` — create and list draft purchase orders with item lines.
- `POST /api/v1/procurement/purchase-orders/{id}/approve/` — approve a draft order (separate permission).
- `GET/POST /api/v1/procurement/goods-receipts/` — receive all or part of an approved order; filter with `?purchase_order=<uuid>`.

Goods receipt creation locks the purchase order and order lines, checks facility ownership and remaining ordered quantities, creates or validates batch records, and writes stock-in ledger movements at the selected stock location. Partial receipts are supported and order status advances to PARTIALLY_RECEIVED or RECEIVED. Expired stock cannot be received as available inventory. The `PROCUREMENT_OFFICER` role can create orders and receive goods; purchase-order approval is not granted to that role by default, allowing approval to be delegated separately.

This is a procurement and inventory subledger foundation. Supplier invoices, accounts payable, three-way matching, returns, budget controls, contract pricing and automatic general-ledger posting remain outstanding.


## Nursing API

- `GET/POST /api/v1/nursing/care-plans/` — patient care plans; filter with `?patient=<uuid>`.
- `GET/POST /api/v1/nursing/tasks/` — care-plan tasks; filter by `care_plan` or `status`.
- `POST /api/v1/nursing/tasks/{id}/close/` — record COMPLETED or NOT_DONE with an outcome.
- `GET/POST /api/v1/nursing/notes/` — assessments, progress notes, shift handovers and escalations.
- `GET/POST /api/v1/nursing/medication-administrations/` — medication administration chart; filter by patient.

Medication administration records require an issued prescription with a recorded pharmacist allergy review. GIVEN entries record administered time, dose and route; omitted, refused, held or not-given entries require a reason. A unique prescription-line/scheduled-time constraint prevents duplicate scheduled administrations. These are documentation controls, not dose calculation, interaction checking, clinical decision support or proof that a medicine was physically administered. Clinical governance and nurse-led acceptance testing remain mandatory.


## Human resources and staffing API

- `GET/POST /api/v1/hr/staff/` — facility-scoped employee profiles, optionally linked to an active facility user membership.
- `GET/POST /api/v1/hr/contracts/` — create and list draft employment contracts; salary amount, currency, pay frequency and effective dates are recorded.
- `POST /api/v1/hr/contracts/{id}/approve/` — separately approve a draft contract; only active employees may receive an active contract.
- `GET/POST /api/v1/hr/shifts/` — configure shift templates and grace periods.
- `GET/POST /api/v1/hr/shift-assignments/` — roster staff against shift templates and dates.
- `GET/POST /api/v1/hr/attendance/` — record and query attendance, check-in and check-out.
- `GET/POST /api/v1/hr/leave-requests/` — submit and list leave requests.
- `POST /api/v1/hr/leave-requests/{id}/decision/` — approve or reject a pending request with a separate permission.

The `HR_MANAGER` and `HR_OFFICER` roles are seeded with distinct approval rights. HR actions are facility-scoped and audited. These workflows provide personnel, contract, roster, attendance and leave foundations; leave accrual, collective agreements, credential expiry alerts and biometric-clock integrations remain outstanding. A first monthly payroll calculation workflow is now available below, but it is not a certified Uganda payroll/tax engine and does not execute salary payments or post payroll journals. Configure only rates approved by the facility's accountant using current official guidance; Musawu deliberately does not seed PAYE/NSSF rates.


## Journal reversal controls

- `POST /api/v1/finance/journals/{id}/reverse/` — create a new posted reversing journal in an open period, swap every original debit and credit, mark the original as reversed, and write an audit event. Requires `FINANCE.JOURNAL.REVERSE`; only a posted journal can be reversed, and a second reversal is rejected. The original journal lines are not edited or deleted.

## Governed report exports

The API provides synchronous, facility-scoped report downloads in PDF, DOCX and XLSX:

- `GET /api/v1/exports/patients/?format=pdf|docx|xlsx` — minimal patient register (MRN, names, sex, phone, status and registration date).
- `GET /api/v1/exports/invoices/?format=pdf|docx|xlsx` — invoice register with totals, paid amounts and balances.
- `GET /api/v1/exports/staff/?format=pdf|docx|xlsx` — staff directory without salary details.

Access is checked per dataset using `EXPORT.PATIENTS`, `EXPORT.FINANCE` or `EXPORT.HR`; exports are audited and responses use private/no-store cache controls. The current service caps each dataset at 10,000 records and generates the file in the request process. It does not yet use background jobs, private object storage, expiring download links, export history UI, retention automation or a malware-scanned file service. Do not expose these reports through public static storage.


## Browser connection to the backend

The root `index.html` now includes an explicit **Connect API** action. It authenticates against `/api/v1/auth/token/`, retrieves the user's active facilities, applies the selected `X-Facility-ID`, keeps access/refresh tokens in memory only, refreshes an expired access token, and loads patient, appointment, invoice and (when permitted) staff data from the API. Patient registration, appointment booking, invoice issue and payment receipt are sent to the backend in connected mode. Other clinical, inpatient, laboratory and stock screens remain synthetic demo-only and are guarded against creating local records while connected; they must not be mistaken for live records. Disconnecting restores the synthetic demo workspace.

For a separately hosted browser app, install the CORS middleware and set `CORS_ALLOWED_ORIGINS` and `CSRF_TRUSTED_ORIGINS` to the exact trusted HTTPS frontend origins (comma-separated). Do not use a wildcard in production. The deployment must terminate HTTPS at a trusted proxy and forward `X-Forwarded-Proto: https`; the Django setting trusts that header. The browser does not persist JWT tokens to local storage. The API must be deployed over HTTPS with a valid `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, PostgreSQL `DATABASE_URL` and the appropriate CORS origin allowlist.


### Monthly payroll (initial controlled workflow)

- `GET/POST /api/v1/hr/payroll/rules/` — read/configure effective-dated percentage or fixed-amount employee deductions and employer contributions.
- `GET/POST /api/v1/hr/payroll/runs/` — list or calculate a draft payroll for one complete calendar month from active employees with approved monthly contracts.
- `POST /api/v1/hr/payroll/runs/{id}/approve/` — independently approve a non-empty draft run.

Payroll lines preserve the rule, calculation base, rate, fixed amount and calculated amount used for each employee. The calculation rejects deductions greater than gross pay, uses facility currency and records audit events. Payroll rules are not pre-populated with Uganda tax values. This first release supports monthly contracts and flat percentage/fixed rules only; progressive PAYE bands, taxable-benefit treatment, reliefs, employee-specific recurring earnings, leave proration, payslip PDFs, payroll payment execution, statutory filing, payroll-to-GL posting and payment reconciliation are not implemented. Do not treat this as a tax-compliant payroll calculation until the missing rules are validated by a qualified Ugandan payroll professional.


## Database schema source of truth

Django models in `core/models.py` and committed migrations in `core/migrations/` are the only authoritative schema. Do not apply the old standalone SQL draft. See [`docs/DATABASE_SCHEMA.md`](../docs/DATABASE_SCHEMA.md) for PostgreSQL provisioning, connection, migration and release steps. The repository does not contain a live database URL or deployment credentials; these must be configured in the hosting environment.
