# Musawu product and release plan

## Product goal
Musawu is a modular Hospital Management and Health Information System (HMIS) for clinics, health centres and hospitals. It should provide a responsive, low-bandwidth operational workspace with clear facility boundaries, accountable workflows and reliable reporting.

## Product surfaces
- **Public website:** search-engine-readable product information, accessibility, product updates and clear development-status disclosure. Never expose patient or facility operational records here.
- **Authenticated application:** facility-scoped workspaces for authorised staff. All operational data must come from the secured API; browser-local synthetic data is for demonstration only.
- **API:** versioned Django REST Framework endpoints, PostgreSQL persistence, explicit permissions, audit events and documented integrations.

## Core modules
1. Patient registration, identity, duplicate review, appointments, queues and referrals.
2. Clinical encounters, allergies, observations, orders, signed notes and amendments.
3. Laboratory catalogues, orders, specimens, results, verification and critical-result acknowledgement.
4. Pharmacy, formulary, prescriptions, pharmacist review, dispensing and batch/expiry stock.
5. Inpatient wards, beds, admissions, transfers, discharge and nursing workflows.
6. Billing, receipts, refunds, payer policies, claims, remittances and reconciliation.
7. Procurement, suppliers, purchase orders, receiving, stock valuation and accounts payable.
8. General ledger, budgeting, cash/bank reconciliation, financial statements and audit packs.
9. Human resources, credentials, shifts, attendance, leave and governed payroll.
10. Management dashboards, exports, operational analytics and interoperability.

## Non-negotiable engineering standards
- PostgreSQL is the production database; migrations are reviewed, committed and tested against PostgreSQL.
- Enforce facility/tenant scope and permissions on every API request and background job.
- Use MFA for privileged roles, secure recovery, short-lived access tokens and revocation controls.
- Encrypt traffic and sensitive data at rest; keep secrets out of Git and logs.
- Keep audit records tamper-evident and record access, changes, exports, permission changes and financial actions.
- Use private object storage, malware scanning, file validation and expiring authorised downloads.
- Use idempotency and database transactions for payments, stock movements, payroll and journal posting.
- Provide pagination, filtering, search, predictable errors, request IDs and API documentation.
- Meet WCAG 2.2 AA as a target; support keyboard use, screen readers, readable contrast and small screens.
- Optimise for constrained connectivity: small payloads, pagination, compressed assets, graceful loading/error states and no unnecessary polling.
- Automated tests must cover permissions, tenant isolation, workflow transitions, financial invariants and PostgreSQL behaviour.

## Search visibility and privacy
- Index only the public marketing and documentation pages.
- Keep the authenticated application, API, admin, patient records, exports and any facility-specific route out of search indexes.
- Do not publish real patient information, credentials, screenshots containing personal data, or production facility identifiers.
- Configure canonical URLs, sitemap.xml, robots.txt, Open Graph image and Search Console only after the production domain and public route structure are selected.
- Do not use fabricated reviews, customer logos, compliance badges or clinical outcome claims.

## Delivery sequence
### Stage A — Foundation and safe public presence
- Keep the existing browser demo visibly marked as synthetic and non-production.
- Publish the public product page separately from the operational application.
- Add architecture, environment, backup, deployment and security documentation.
- Verify CI on PostgreSQL and add tenant-isolation/security regression tests.

### Stage B — Complete secure operational core
- Finish API-backed patient, appointment, encounter, admission, laboratory, pharmacy and nursing workflows.
- Replace demo-only actions with API workflows before enabling them in connected mode.
- Add MFA, account lifecycle, permission administration, immutable audit controls and secure file handling.
- Complete responsive navigation, accessibility, pagination, validation and error handling.

### Stage C — Financial integrity and integrations
- Complete insurer claims/remittances, procurement/AP, payroll-to-ledger and bank reconciliation.
- Ensure every posting is balanced, idempotent, traceable and reversible.
- Add validated payment gateway callbacks and integration monitoring.

### Stage D — Reporting, interoperability and analytics
- Add governed operational and financial reports, export history and private asynchronous exports.
- Add standards-based interoperability (including FHIR where appropriate) and consent-aware patient access.
- Add descriptive analytics first; any predictive or clinical decision support requires separate governance and validation.

### Stage E — Production acceptance
- Obtain clinician, nursing, pharmacy, laboratory, finance and facility administrator acceptance.
- Complete Ugandan privacy, health-sector and legal review with qualified advisers.
- Complete independent penetration testing, backup restoration and disaster-recovery exercises.
- Rehearse migration, rollback, support, incident response and staff training.
- Go live only after documented approval of all release gates.

## Current release classification
Development prototype / integration in progress. It is not approved for live clinical or financial operations. Public marketing copy must preserve this disclosure until the relevant acceptance gates are completed.
