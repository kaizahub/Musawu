# Musawu production roadmap

## 1. Product direction

Build a modular hospital information system for outpatient and inpatient facilities, with clear facility boundaries, reliable workflows, strong auditability and a usable low-bandwidth interface. Start with core hospital operations; add specialist modules only after the core workflows are secure and tested.

## 2. Architecture target

- **Web client:** TypeScript application with accessible, responsive components and route-level code splitting.
- **API:** Versioned REST/JSON service with schema validation, request IDs, idempotency for financial operations and explicit domain services.
- **Database:** PostgreSQL with reviewed migrations, tenant/facility scoping, constraints and tested backup/restore.
- **Identity:** Established OIDC identity provider, MFA for privileged users, short-lived sessions and secure recovery.
- **Files:** Private object storage, malware scanning, content-type validation, signed short-lived downloads and retention rules.
- **Background jobs:** Durable queue for notifications, exports, integrations and scheduled work.
- **Observability:** Structured logs, metrics, traces, alerting and privacy-safe error reporting.
- **Deployment:** Separate development, staging and production environments; secrets manager; infrastructure-as-code; CI checks and rollback strategy.

## 3. Delivery sequence

### Phase 0 — Foundation
- Agree on facility types, target users, deployment model and regulatory obligations.
- Establish coding standards, branching, CI, dependency scanning and migration policy.
- Implement authentication, facility membership and server-side permission checks.
- Define a threat model and data classification.

### Phase 1 — Minimum safe operational core
- Patient registration, duplicate detection and controlled patient merges.
- Appointment scheduling, check-in and queue management.
- Encounter notes with author, timestamps, signing and amendment history.
- Ward, bed, admission, transfer and discharge workflows.
- Audit trail for access to and modification of sensitive records.
- Tested facility isolation and role-based access control.

### Phase 2 — Diagnostics and medicines
- Laboratory orders, specimen lifecycle, result verification and corrections.
- Medicine catalogue, batch/expiry tracking, stock ledger and dispensing.
- Clinical terminology and units governed by a controlled catalogue.
- No automated clinical interpretation until validation and governance are approved.

### Phase 3 — Finance and operations
- Configurable price lists, invoices, receipts, refunds and reconciliation.
- Double-entry general ledger, chart of accounts, fiscal years, periods, cost centres and journal posting/reversal controls.
- Accounts receivable/payable, supplier bills, purchase orders, goods receipts and bank reconciliation.
- Payment provider integration through server-side verified callbacks.
- Batch/expiry-aware inventory valuation, stock counts, consumption and approved write-offs.
- Separation of duties for refunds, write-offs, journal posting and financial approvals.
- Auditor workspace with one-click evidence packs, exception registers and immutable export history.
- PDF, DOCX, XLSX and CSV document generation through private, permission-checked export jobs.

The first database foundation for this phase is in `database/migrations/20261211_001_enterprise_finance_analytics.sql`. It is not yet a complete accounting application: domain APIs, workflows, reconciliation engines, accountant-approved accounting policies and automated tests remain required.

### Phase 4 — Interoperability and patient access
- Standards-based interfaces where appropriate (e.g. HL7 FHIR).
- Consent-aware patient portal and secure document access.
- SMS/email integrations with delivery status, opt-out and privacy controls.
- Insurance and referral integrations subject to partner agreements.

### Phase 5 — Advanced analytics and AI
- Build role- and facility-scoped operational and financial dashboards from governed source data.
- Deliver trial balance, P&L, balance sheet, cash flow, receivables/payables ageing, stock valuation and audit exception packs from posted ledger data.
- Add descriptive, diagnostic and predictive business intelligence with visible assumptions, data coverage and uncertainty.
- Add clinical safety alerts and governed decision support only after a defined intended use, representative validation, clinician oversight, explainability, monitoring, incident handling and applicable regulatory review.
- Do not use a generative model as an autonomous diagnostic or prescribing authority.

## 4. Non-negotiable security controls

- Enforce facility scoping and permissions in the API and database; never trust client-side role checks.
- Use least privilege, MFA for privileged accounts, secure session handling and periodic access reviews.
- Encrypt traffic in transit and sensitive data at rest; manage keys separately.
- Keep secrets out of source control and logs.
- Maintain tamper-evident audit events for record reads, exports, edits, signatures, access changes and financial actions.
- Validate uploads, restrict file types and sizes, scan files and use private storage.
- Rate-limit authentication and sensitive endpoints; protect against CSRF, XSS, SQL injection and IDOR.
- Test backup restoration, disaster recovery, incident response and breach notification processes.
- Define retention, deletion, correction and patient access procedures with legal/privacy review.

## 5. Clinical safety and governance

- Engage practising clinicians, nurses, laboratory professionals and pharmacists in workflow design.
- Define who may create, sign, amend and verify each clinical record.
- Preserve original signed content; amendments must be attributable and traceable.
- Make allergies, medication reconciliation and critical results explicit workflows before introducing decision support.
- Test usability under realistic workload and connectivity conditions.
- Establish clinical incident reporting and change approval.

## 6. Uganda deployment considerations

Before live deployment, obtain qualified legal and privacy advice on applicable Ugandan health, data protection, records-retention, professional and facility requirements. Confirm hosting/data-residency expectations with the facility and relevant authorities. Do not assume that this prototype or its schema alone establishes compliance.

## 7. Definition of done for a production release

- Threat model and privacy impact assessment approved.
- Clinical workflow review and user acceptance testing signed off.
- Automated unit, integration, permission, tenant-isolation and end-to-end tests pass.
- Independent security assessment completed; critical/high findings resolved.
- Backup restore and disaster recovery exercise passed.
- Audit, monitoring, alerting and incident response operational.
- Data migration and rollback rehearsed.
- User training, support ownership and release approval documented.


## 8. Delivery status (updated 11 December 2026)

| Requested priority | Current implementation status | Remaining work before acceptance |
|---|---|---|
| 1. Insurance providers, policies, claims and settlement | **Not implemented.** Billing currently supports patient invoices, payments and refunds only. | Payer/provider and policy master data, eligibility checks, pre-authorisation, claim lines, submission/response lifecycle, remittance allocation, denial/appeal handling, insurer receivables and tests. |
| 2. Procurement, suppliers, purchase orders and goods received | **Partially implemented.** Supplier directory, approved purchase orders, partial/complete goods receipts, batch/expiry capture and stock-ledger integration exist. | Supplier invoices, returns/inspection, three-way invoice/PO/receipt matching, accounts-payable subledger, supplier payments and AP-to-GL posting. |
| 3. Automatic accounting integration with controlled journal posting | **Partially implemented.** Facility account mappings, source-event idempotency, billing-to-ledger posting when a mapping and open period exist, pending-configuration audit events, and balanced reversing journals are implemented. | Add supplier accounts payable, payroll-to-GL postings, insurer remittance matching, bank reconciliation, broader posting coverage, concurrency hardening and independent accountant review. Never silently post to arbitrary accounts. |
| 4. Nursing workflows, medication administration and care plans | **Partially implemented.** Vitals/observations, allergies, inpatient admission and pharmacy dispensing foundations exist. | Nursing assessments, shift handover, care plans, tasks, eMAR administration records, missed-dose reasons, PRN reassessment, escalation and clinical sign-off. |
| 5. HR, staffing and payroll | **Partially implemented.** Facility-scoped employee records, contracts, shifts, attendance, leave and a first monthly payroll calculation/approval workflow exist. Payroll rules are effective-dated and facility-configurable; no statutory rates are seeded. | Progressive PAYE bands, validated Uganda statutory treatment, employee earnings/benefits, leave proration, payslips, payment execution, payroll-to-GL posting, filing, credential expiry and collective-agreement support. Require Ugandan accountant/legal review before operational use. |
| 6. PDF, Word and Excel generation | **Implemented as synchronous backend exports, pending final endpoint-test verification.** Patient, invoice and staff reports support PDF, DOCX and XLSX with dataset permissions, audit events and private/no-store responses; capped at 10,000 records. | Fix and pass endpoint tests; add background jobs, private object storage, expiring downloads, export history, retention controls and richer templates. |
| 7. Browser interface connected to backend | **Partially implemented; demo data removed.** The browser now starts with empty facility state, has no browser persistence or sample records, and requires JWT authentication plus facility selection. It loads patient, appointment, clinical encounter, inpatient admission/bed, laboratory order/catalogue, inventory balance, invoice and staff APIs. It supports API-backed patient, appointment, encounter creation/signing, admission, laboratory order, specimen collection, result entry/independent verification, inventory catalogue, invoice and payment operations, plus appointment status transitions. Per-module API failures are tracked and shown rather than silently treated as empty data. | Complete pharmacy prescription/dispensing, inventory receipts/issues/transfers, admission discharge/transfer, HR workflows, insurance, procurement, finance reports, persistent signed clinical documents, robust facility picker, pagination, role-aware navigation, offline/loading UX, end-to-end tests and accessibility review. Configure exact production CORS origins. |
| 8. PostgreSQL, security and performance validation | **In progress.** Existing CI passed 23 tests and all seven migrations on SQLite. A PostgreSQL 16 service has now been added to CI; its first run is pending. | Confirm PostgreSQL CI passes; add tenant-isolation, concurrency and permission tests; run query/performance tests; review indexes; verify backup/restore; external penetration test; MFA, secrets and storage hardening; clinical and privacy acceptance. |

### Current backend scope verified

- JWT authentication, facility membership checks, role-based permissions and audit events.
- Patient registration, appointments, clinical encounters, allergies and observations.
- Laboratory catalogues, orders, specimens, results and independent verification.
- Inventory items, stock locations, batches, movements and pharmacy dispensing foundations.
- Inpatient wards, beds, admissions, transfers and discharge.
- Chart of accounts, accounting periods, double-entry journal entries, posting and basic financial statements.
- Patient invoices, invoice lines, payments, refunds, facility scoping, audit events and payment idempotency.

The last verified successful PostgreSQL 16 run predates the current payroll, reversal and export endpoint fixes. Those changes must not be treated as verified until the latest PostgreSQL CI run passes migrations and the full test suite. Continue to treat CI as development validation, not a substitute for production database operations, security testing or clinical acceptance.

### Release gates — no shortcuts

1. All requested domain modules must have real persisted models, API workflows, facility-scoped permissions, audit events, migrations and automated tests. A screen mock-up or roadmap entry is not implementation.
2. Billing, insurer settlements, procurement, payroll and stock movements must reconcile to approved ledger accounts. Financial postings must be balanced, traceable, idempotent and reversible through controlled reversal entries.
3. Clinical workflows must be reviewed and accepted by practising clinicians, nurses, pharmacists and laboratory professionals. Software must not autonomously diagnose or prescribe.
4. The frontend must use the authenticated API for operational records. Demo/localStorage data must be clearly separated from real facility data.
5. PDF/DOCX/XLSX exports must be access-controlled, audited and stored privately. Never expose patient documents through public URLs.
6. PostgreSQL migrations, concurrency behaviour, facility isolation, backups and restore must be tested. CI success alone is not a substitute for production operations testing.
7. Complete independent security and privacy reviews and obtain qualified Ugandan legal/regulatory advice before live patient data is introduced.

**Current release classification: development prototype / integration in progress. Not approved for live clinical or financial operations.** All sample data must remain synthetic until the required clinical, security, privacy and operational release gates are signed off.
