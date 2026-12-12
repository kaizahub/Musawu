# Musawu — Health Facility Management Platform

Musawu is a multi-facility health information system for clinics, health centres and hospitals. The application is designed around authenticated, facility-scoped server records. The browser interface does not contain demo patients, sample transactions or local fallback records.

## Current release status

**Cloudflare implementation in active development; no live clinical release is approved.**

The repository contains Django backend code and committed PostgreSQL migrations, but that does not mean a live PostgreSQL database or hosted API has already been provisioned. The Cloudflare Worker serves the public site, Master Super Admin portal, hospital workspace and API from one origin. The browser does not ask users to enter an API URL or GitHub URL. See [Cloudflare deployment](cloudflare/worker/DEPLOYMENT.md).

The browser interface now requires an authenticated API session before facility records can be viewed or changed. It does not initialise sample records, persist patient data in browser storage, or silently create simulated records when the API is unavailable.

The Django REST Framework backend includes JWT authentication, facility membership checks, role-based permissions, audit events and API foundations for:

- Patient registration and demographic records.
- Appointment scheduling and status transitions.
- Clinical encounters, allergy records and observations.
- Laboratory test catalogues, orders, specimens and independently verified results.
- Pharmacy prescriptions, allergy review and dispensing.
- Inventory items, stock locations, batch receipts, issues, transfers and stock balances.
- Inpatient wards, beds, admissions, transfers and discharge.
- Itemised invoices, payments, refunds and insurance workflows.
- Staff profiles, contracts, shifts, attendance, leave and payroll.
- Procurement, suppliers, purchase orders and goods receipts.
- Double-entry accounting, journals, accounting periods and financial statements.
- Permission-checked PDF, DOCX and XLSX exports for supported datasets.

**Important implementation limitation:** not every backend workflow is yet connected to a complete browser workflow. The interface loads the major facility datasets where the signed-in user's permissions allow it. A module whose API is unavailable or denied must not be treated as an empty or successfully operational module. Clinical document templates in the browser are draft-generation tools; they do not yet persist signed documents to the patient record. Payment recording is an API ledger event, not a payment-gateway integration. These limitations must be closed and tested before live use.

## Cloudflare-only target architecture

The approved forward architecture is Cloudflare-native: Workers for the API and built-in authentication, D1 for relational data, R2 for private documents, Queues and Workflows for background processing, KV for appropriate cache/session support, and Pages or Workers Static Assets for delivery. See [Cloudflare architecture and product blueprint](docs/CLOUDFLARE_ARCHITECTURE.md) and the initial [D1 schema migration](cloudflare/migrations/0001_initial.sql).

The Django/PostgreSQL implementation described below is the legacy implementation being transitioned. It is not the target production runtime for the Cloudflare-only direction. Do not deploy a new Django server, apply Django migrations to D1, or delete existing data during this transition. The D1 schema is a foundation; it is not evidence that the Cloudflare Worker, live database, authentication or workflows have already been deployed.

## Current Cloudflare implementation

The repository includes a Cloudflare Worker application under `cloudflare/worker/`. It serves a public landing page (`/`), a separate Master Super Admin portal (`/master.html`), and the hospital workspace (`/facility.html`) from one origin. The Worker binds to D1 and includes:
- A separate platform identity, session, role and permission model that is not mixed with hospital user accounts.
- One-time, secret-protected Master Super Admin initialization.
- Platform tenant/facility provisioning with initial hospital administrator and branding metadata.
- Delegated platform administrator creation with permission-bounded delegation.
- Tenant listing and activation/suspension controls with platform audit events.
- PBKDF2 password hashing and opaque, hashed bearer sessions for platform and facility sign-in.
- Facility membership selection and facility-scoped patient list/registration.
- A deployment sync that publishes the existing hospital interface as `facility.html` without overwriting the public landing page.

This is an active foundation, **not a completed or clinically validated hospital backend**. Appointment, clinical, inpatient, laboratory, pharmacy/inventory, billing, finance, HR and reporting endpoints remain unimplemented and return HTTP 501 rather than pretending to be operational. Do not use real patient records or live clinical operations yet. Follow the [step-by-step Cloudflare deployment guide](cloudflare/worker/DEPLOYMENT.md) and the [Worker API reference](cloudflare/worker/README.md).

## Legacy implementation retained during migration

- Legacy frontend/backend history: Django and Django REST Framework under `backend/`.
- Legacy database: PostgreSQL migrations under `backend/core/migrations/`.
- Cloudflare target database: D1 migration under `cloudflare/migrations/`.
- Existing legacy source and data must be retained until export, mapping, reconciliation and rollback are verified.

## Local development

1. Clone the repository.
2. Configure the backend using [backend/README.md](backend/README.md).
3. Create a PostgreSQL database for shared testing.
4. Set a strong secret key, database URL, allowed hosts, CORS origins and CSRF trusted origins in the backend environment.
5. Apply committed migrations and initialise permission roles.
6. Run automated tests.
7. Serve the frontend over HTTPS and connect it to the API. Do not open the browser interface with real patient data against an unreviewed development server.

Do not use development compose defaults for production. Never commit secrets, database dumps, patient information or production credentials.

## Clinical documents, reports and printing

The Reports & Insights workspace contains editable templates for medical reports, examination forms, sick-leave certificates, referrals, discharge summaries, laboratory reports, fitness-to-work certificates, antenatal reports, immunisation records and patient clinical summaries. Documents can be previewed, printed or saved as PDF through the browser, and downloaded as HTML or text.

These are draft documents only. They are not yet persisted in the backend, attached to patient records, digitally signed or protected by server-side document versioning. A qualified professional must verify and authorise every clinical statement before use. See [docs/REPORTING_AND_PRINTING.md](docs/REPORTING_AND_PRINTING.md).

## Security, privacy and clinical governance

**Do not deploy this repository for live patient care until all release gates below are completed.** A production-only interface does not itself make the application production-ready.

Outstanding release gates include:

- Complete Cloudflare Worker module workflows and D1 migration verification.
- Complete API/UI workflows with permission-aware navigation and error states.
- MFA and privileged-account security review.
- Encryption/key-management review and secure private file storage.
- Tamper-evident audit review, access/export audit coverage and retention policy.
- Tested backup restoration, disaster recovery and incident response.
- Independent penetration testing and remediation of critical/high findings.
- Clinical workflow review, clinical safety testing and formal user acceptance.
- Ugandan privacy, health-record, professional and facility regulatory review.
- Operational monitoring, support ownership, staff training and rollback procedures.

Musawu must not autonomously diagnose, triage, prescribe or interpret laboratory results. Clinical decisions remain the responsibility of qualified health professionals using approved facility protocols.

## Development principles

1. No fictional records or browser-only persistence in the production interface.
2. No silent local fallback when an API request fails.
3. Facility isolation and least-privilege permissions enforced server-side.
4. Every clinically or financially significant action must be auditable.
5. Signed clinical records must be protected from silent modification.
6. No payment success claim without verified payment-provider confirmation.
7. No production release without automated tests, clinical acceptance and security review.

## Key project documentation

- [API setup and endpoint guide](backend/README.md)
- [Production roadmap](docs/PRODUCTION_ROADMAP.md)
- [Reporting and printing](docs/REPORTING_AND_PRINTING.md)
- [Finance and audit design](docs/FINANCE_AND_AUDIT_INTELLIGENCE.md)
- [Database schema and connection guide](docs/DATABASE_SCHEMA.md)
- [Legacy SQL warning](database/schema.sql) (not executable; do not apply)