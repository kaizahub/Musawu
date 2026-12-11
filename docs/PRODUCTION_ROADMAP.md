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

| Capability | Current repository status |
|---|---|
| Authentication, facility membership and API permission checks | Implemented foundation; production identity/MFA hardening remains |
| Patient and appointment APIs | Implemented foundation |
| Clinical encounters, observations and allergy records | Implemented foundation; clinical governance and amendments remain |
| Laboratory order/specimen/result verification | Implemented foundation |
| Inventory batches, expiry, movements and pharmacy dispensing | Implemented foundation; interaction checking and validated clinical decision support are not present |
| General ledger, posting and basic statements | Implemented foundation; finance integrations and reversal/reconciliation controls remain |
| Ward, bed, admission, transfer and discharge APIs | Implemented and covered by automated workflow tests |
| Browser frontend connected to the authenticated API | Not yet complete; current browser demo remains separate |
| Billing, insurance, refunds and patient statements | Not yet complete |
| Procurement, supplier accounts and purchasing workflow | Not yet complete |
| Nursing eMAR, care plans, theatre, ICU and emergency workflows | Not yet complete |
| HR, payroll, patient portal and interoperability | Not yet complete |
| Document export jobs, notifications and advanced analytics | Not yet complete |
| PostgreSQL integration, security assessment, backup restore and clinical acceptance | Not yet completed |

The latest GitHub Actions backend run completed successfully with 20 automated tests, migration consistency checks and a clean Django system check. That run uses the CI SQLite fallback. It is not evidence of PostgreSQL production readiness, security certification, clinical validation or regulatory compliance.
