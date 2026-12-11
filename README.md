# Musawu Hospital Management System

Musawu is being developed as a modular, secure hospital information platform. This first repository milestone establishes a responsive browser-based demonstration interface and a PostgreSQL-oriented data model.

## Current milestone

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

## Run locally

No build tools are required for this initial interface.

1. Download or clone this repository.
2. Open `index.html` in a modern browser.
3. Explore the sample records and create additional fictional records.

The demo stores its records in the browser's `localStorage`. Use the reset option under Governance & settings to restore the original sample data.

## Safety and privacy

**This is a demonstration prototype, not a production hospital information system.**

- All seeded records are fictional.
- Do not enter real patient, staff, clinical or financial information.
- There is no production authentication, server-side authorisation, database connection, encryption, backup service, or audit-grade event pipeline.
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

See [Production roadmap](docs/PRODUCTION_ROADMAP.md) and [database schema](database/schema.sql).
