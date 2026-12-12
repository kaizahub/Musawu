# Cloudflare-native migration plan

Status: approved direction; implementation branch: `feature/cloudflare-native-migration`.

## Non-negotiable migration rules

1. Keep `main`, the existing Django API, PostgreSQL schema, committed migrations and browser demonstration intact while the replacement is built.
2. Do not delete or overwrite the source database, source files, existing IDs, audit events or original attachments.
3. Preserve UUID primary keys and foreign-key relationships wherever possible. Preserve original timestamps, facility ownership, record status, authorship, signatures, verification details and audit history.
4. Use synthetic data only during development. Do not migrate or upload real patient information to a development Cloudflare environment.
5. Do not cut over until schema mapping, row counts, financial totals, relationship checks, tenant-isolation tests, security tests, restore tests and user acceptance tests pass.
6. Keep a tested export and rollback route. The old Django/PostgreSQL system remains the authoritative source until formal cutover approval.

## Target hosting

- Cloudflare Workers: versioned REST API and static application delivery.
- Cloudflare D1: transactional relational application data.
- Cloudflare R2: private documents, reports, images and attachments.
- Cloudflare KV: non-authoritative cache, short-lived challenges and throttling hints only.

D1 is the source of truth for users, memberships, permissions, clinical records, inventory, billing, journals, audit events and sessions. KV must never be the sole store for permissions, balances, patient data or revocable sessions.

## Backend implementation

Use TypeScript on Workers with explicit request validation, domain services, repository/data-access modules, request IDs, structured privacy-safe logs and versioned JSON routes. Use D1 prepared statements and transactions/batches for atomic workflows. Implement conditional updates and uniqueness constraints for stock, beds, payments, refunds, journal posting and other concurrent operations. Do not emulate PostgreSQL row locks by assuming SQLite has identical concurrency behavior; design and test each critical workflow specifically for D1.

Suggested layout:

```
cloudflare/
  worker/
    src/
      index.ts
      router/
      middleware/
      auth/
      security/
      db/
      domain/
        facilities/
        patients/
        appointments/
        clinical/
        laboratory/
        pharmacy/
        inventory/
        inpatient/
        nursing/
        billing/
        finance/
        insurance/
        procurement/
        hr/
        exports/
        audit/
      storage/
      validation/
    migrations/
    tests/
    wrangler.toml
  README.md
docs/
  CLOUDFLARE_MIGRATION.md
```

The directory structure is a target, not a claim that the implementation already exists.

## Functionality preservation inventory

The migration must account for all existing backend workflows and browser screens, including:

- Facilities, users, memberships, roles, permissions and facility isolation.
- Patient registration, demographics, identifiers, duplicate detection and controlled merges.
- Appointments, check-in and scheduling.
- Clinical encounters, signing, amendments, allergies, observations and clinical history.
- Laboratory catalogue, orders, specimens, collection/receipt, results and independent verification.
- Pharmacy prescriptions, allergy review, dispensing and batch/expiry-aware stock decrement.
- Inventory items, locations, receipts, issues, transfers, balances and reorder alerts.
- Wards, beds, admissions, transfers and discharge.
- Nursing assessments, care plans, tasks, notes and medication administration where implemented in the current source.
- Billing invoices, charge lines, receipts, idempotent payments, refunds and voids.
- Chart of accounts, accounting periods, balanced journals, posting, reversals, mappings and financial statements.
- Insurance providers, policies, claims, decisions and settlements.
- Suppliers, purchase orders, approvals and partial/full goods receipts.
- Staff, contracts, shifts, attendance, leave and payroll foundations.
- PDF, DOCX, XLSX and CSV exports where implemented.
- Audit events, browser workflows, dashboards, reports and governance settings.

For every feature, record the existing route/UI, source tables, permissions, business rules, tests, target route/UI, migration mapping and acceptance evidence. A feature is not complete merely because a placeholder screen or endpoint exists.

## Authentication and authorization

Build first-party application authentication without a third-party identity provider:

- Secure password storage using a reviewed password-hashing design and unique salts; never store plaintext passwords.
- Verify existing Django PBKDF2-SHA256 password hashes where technically compatible, then upgrade the hash after successful login. If a legacy hash cannot be safely verified, require a controlled password reset rather than guessing.
- Opaque, random, server-side sessions stored in D1; cookies must be Secure, HttpOnly and SameSite with appropriate CSRF protection.
- Session expiry, rotation, revocation and device/session management.
- TOTP MFA, one-time recovery codes stored only as hashes, and recovery flows protected against account enumeration.
- Rate limits and progressive delays for login, MFA and recovery.
- Facility-scoped RBAC enforced server-side on every request, with least privilege and segregation of duties.
- Audit login, logout, failed authentication, MFA changes, recovery, permission changes, sensitive reads/exports and privileged actions.

Email delivery to arbitrary users is not assumed to be free or available. Do not make email-based password recovery a dependency until a verified delivery method and cost are agreed. Recovery codes and tightly controlled administrator-assisted recovery are initial alternatives; both require auditable safeguards.

## PostgreSQL-to-D1 data preservation

Before designing final D1 migrations, inventory every PostgreSQL table, column, constraint, index, trigger, view, enum, sequence, migration and file reference from the actual repository and source database export.

Migration rules:

- Preserve UUIDs as canonical text identifiers.
- Preserve UTC timestamps in a consistent ISO-8601 representation.
- Preserve money as integer minor units with explicit currency, or another rigorously defined exact representation; never use floating-point arithmetic for money.
- Preserve decimal clinical measurements and quantities with an explicit precision/scale strategy.
- Translate PostgreSQL-specific types, partial indexes, checks, uniqueness rules and foreign keys deliberately; document every non-equivalent behavior.
- Rebuild required indexes and enforce facility-scoped foreign-key relationships.
- Preserve audit chronology and actor references. Never silently regenerate authorship or timestamps.
- Export/import large files separately into private R2 objects; preserve metadata and map old file references to stable R2 object keys.
- Produce signed-off migration manifests with per-table counts, checksums where practical, financial control totals and orphan/reference checks.
- Run a rehearsal against a disposable copy, then a final freeze/export/import/verification window only after approval.

Do not assume that a PostgreSQL schema file alone represents all Django models and migrations. The complete source of truth includes Django models, all committed migrations, data migrations, constraints and application behavior.

## Delivery gates

### Gate 0 — Source inventory
Read all backend models, serializers, views, permissions, tests, migrations, frontend scripts and database migrations. Produce a route/module/table/permission inventory and identify incomplete or demo-only screens.

### Gate 1 — Cloudflare foundation
Create Worker project, D1 schema/migrations, R2 private bucket, KV namespace, environment bindings and deployment workflow. Add health/readiness checks and synthetic fixtures. No patient data.

### Gate 2 — Identity and facility security
Implement login, legacy password verification, sessions, MFA, recovery, facility membership and server-side authorization. Pass negative tests proving users cannot cross facility boundaries.

### Gate 3 — Clinical and operational core
Implement patients, appointments, encounters, allergies, observations, laboratory, pharmacy, inventory and inpatient workflows. Preserve clinical signing and independent verification rules.

### Gate 4 — Finance and administration
Implement billing, idempotent payments/refunds, journals, posting, periods, reports, insurance, procurement, HR/payroll foundations and audit controls. Reconcile money using exact arithmetic.

### Gate 5 — Frontend and files
Connect the existing interface to the new API without losing visible workflows. Migrate local demo state only through an explicit import/export path. Implement private R2 uploads, authorization checks, file size/type validation and expiring downloads.

### Gate 6 — Rehearsal and release
Run unit, integration, end-to-end, security, concurrency, tenant-isolation, migration and restore tests. Compare every table count, key relationships, stock balances, invoice/payment/refund totals and posted ledger balances. Keep the old system available until written cutover approval.

## Known constraints and safety

Cloudflare Free quotas and platform limits apply. A free development deployment is not a guaranteed production service or a substitute for backups, monitoring, independent security review, clinical governance, legal/privacy review and disaster recovery. Do not use real patient data until those requirements are met and the facility has formally approved the deployment.

## Current progress

- [x] Migration direction approved.
- [x] Dedicated feature branch created from `main`.
- [x] Initial migration plan documented.
- [x] Initial repository-level source inventory documented in `docs/SOURCE_INVENTORY.md` (field-level parity inventory remains open).
- [x] Initial Cloudflare Worker project scaffold and identity/tenancy D1 migration committed; not yet deployed or validated against a live D1 database.
- [ ] Full field/constraint/permission/route/test parity inventory.
- [ ] D1 schema and migration tests.
- [ ] Worker authentication, MFA and recovery implementation.
- [ ] Module-by-module parity and acceptance.
- [ ] Data migration rehearsal and reconciliation.
- [ ] Security/clinical review and release approval.
