# Musawu Hospital Management System

Musawu is being developed as a modular hospital information platform for clinics, health centres and hospitals of different sizes. The repository contains a browser demonstration, a PostgreSQL data model and an initial server-side API foundation; it is not yet a production clinical system.

## Current milestone

The repository now includes a Django REST Framework API foundation with JWT authentication, facility membership checks, role-based permissions and audit events. The server-side workflows cover patient registration, clinical encounters, allergies, vital signs, laboratory orders/specimens/results, independent result verification, clinician-issued medication orders, pharmacist allergy review, batch stock control, double-entry accounting, journal posting, accounting periods, financial reports, and inpatient wards, beds, admissions, bed transfers and discharge. The inpatient and revenue-cycle workflows are covered by automated tests. The latest verified backend CI run passed 23 tests and applied all seven core migrations using SQLite. PostgreSQL CI validation is now being added; its result must pass before PostgreSQL support can be called verified. These are foundations for further implementation, not a claim of production readiness.

- Responsive hospital operations dashboard.
- Synthetic patient directory and registration.
- Appointment scheduling and status tracking.
- Clinical encounter documentation (not clinical decision support).
- Ward, bed, admission, bed-transfer and discharge APIs (backend).
- Laboratory order and result-note workflow.
- Pharmacy inventory demonstration.
- Invoice, payment and refund APIs; the browser billing screen remains a local demonstration.
- Staff directory, operational summaries and JSON export.
- Browser-local demo persistence.

## Run the browser demonstration

No build tools are required for the initial interface.

1. Download or clone this repository.
2. Open `index.html` in a modern browser.
3. Explore the sample records and create additional fictional records.

The demo stores its records in the browser's `localStorage`. Use the reset option under Governance & settings to restore the original sample data.

## Start the backend locally

The API is under `backend/`. Follow the [API setup guide](backend/README.md) to create a Python environment, install dependencies, apply the committed migrations and run the tests. A local PostgreSQL + API development stack is also provided in `docker-compose.yml`; copy `backend/.env.example` to `backend/.env` first. Do not use the development compose defaults for production.


## Clinical documents, reports and printing

The Reports & Insights workspace includes an editable clinical document studio with templates for medical reports, examination forms, sick-leave certificates, referrals, discharge summaries, laboratory reports, fitness-to-work certificates, antenatal reports, immunisation records and patient clinical summaries. Health workers can preview documents, print them or save as PDF through the browser, and download HTML or text copies. The active workspace page can also be printed or downloaded as standalone HTML. Standard dropdowns provide an **Other / write in** field for facility-specific values.

**Important:** the browser document studio is currently a draft-generation utility. It does not save generated documents to the backend, attach them to patient records or apply a verified digital signature. Clinical documents must be reviewed and signed by an authorised professional. Existing authenticated backend PDF/DOCX/XLSX exports cover supported patient, invoice and staff datasets only. See [Reporting and printing guide](docs/REPORTING_AND_PRINTING.md).

## Safety and privacy

**This is an early development system, not a production hospital information system.**

- All seeded records are fictional.
- Do not enter real patient, staff, clinical or financial information.
- The new API foundation provides JWT authentication and facility membership checks, but production-grade MFA, full permission administration, encryption/key management, backup/restore, hardened audit immutability and independent security review are still outstanding.
- Clinical records and prescriptions are created by authorised professionals; Musawu does not autonomously diagnose, triage, prescribe or interpret laboratory results. The current workflows are not a substitute for validated clinical protocols, professional judgement or regulatory approval.
- The browser payment screen is a local demonstration and does not process money. The backend billing API records payment events but is not connected to a payment gateway or automatic general-ledger posting.

## Repository structure

```
Musawu/
├── index.html
├── database/
│   └── schema.sql
├── docs/
│   └── PRODUCTION_ROADMAP.md
└── README.md
```

## Development principles

1. Patient safety and privacy before feature breadth.
2. Least-privilege access and auditable actions.
3. Explicit facility/tenant boundaries.
4. Validated workflows with clear ownership and status transitions.
5. Interoperability through documented, versioned interfaces.
6. Automated tests, migrations, backups and operational monitoring.
7. No AI-generated clinical recommendation in production without clinical governance, validation, monitoring and appropriate regulatory review.

## Next engineering milestones

See [API setup guide](backend/README.md), [Production roadmap](docs/PRODUCTION_ROADMAP.md), [finance and audit design](docs/FINANCE_AND_AUDIT_INTELLIGENCE.md), [base database schema](database/schema.sql), and [enterprise finance migration](database/migrations/20261211_001_enterprise_finance_analytics.sql).
