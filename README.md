# Musawu Hospital Management System

Musawu is being developed as a modular hospital information platform for clinics, health centres and hospitals of different sizes. The repository contains a browser demonstration, a PostgreSQL data model and an initial server-side API foundation; it is not yet a production clinical system.

## Current milestone

The repository now includes an initial Django REST Framework API foundation with JWT authentication, facility membership checks, patient and appointment endpoints, role/permission seeding and audit events. It also contains an enterprise finance and audit database migration. It introduces double-entry accounting foundations, controlled journal posting/reversal, supplier and purchasing structures, bank reconciliation structures, audit/export job tracking, and core finance/stock reporting views. See [Finance, audit and management intelligence](docs/FINANCE_AND_AUDIT_INTELLIGENCE.md).

- Responsive hospital operations dashboard.
- Synthetic patient directory and registration.
- Appointment scheduling and status tracking.
- Clinical encounter documentation (not clinical decision support).
- Ward, bed and admission tracking.
- Laboratory order and result-note workflow.
- Pharmacy inventory demonstration.
- Invoice and payment recording demonstration.
- Staff directory, operational summaries and JSON export.
- Browser-local demo persistence.

## Run the browser demonstration

No build tools are required for the initial interface.

1. Download or clone this repository.
2. Open `index.html` in a modern browser.
3. Explore the sample records and create additional fictional records.

The demo stores its records in the browser's `localStorage`. Use the reset option under Governance & settings to restore the original sample data.

## Start the backend locally

The API is under `backend/`. Follow the [API setup guide](backend/README.md) to create a Python environment, install dependencies, generate/apply migrations and run the tests. A local PostgreSQL + API development stack is also provided in `docker-compose.yml`; copy `backend/.env.example` to `backend/.env` first. Do not use the development compose defaults for production.

## Safety and privacy

**This is an early development system, not a production hospital information system.**

- All seeded records are fictional.
- Do not enter real patient, staff, clinical or financial information.
- The new API foundation provides JWT authentication and facility membership checks, but production-grade MFA, full permission administration, encryption/key management, backup/restore, hardened audit immutability and independent security review are still outstanding.
- Clinical notes are documentation examples only. Musawu does not diagnose, triage, prescribe, interpret laboratory results, or replace qualified healthcare professionals.
- The payment screen is a local demonstration and does not process money.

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
