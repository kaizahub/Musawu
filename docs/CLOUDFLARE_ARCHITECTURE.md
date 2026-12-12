# Musawu Cloudflare-only Architecture Blueprint

## Objective
A configurable multi-tenant health-facility operating system for clinics, health centres, hospitals, diagnostic centres and specialist practices. One tenant may operate multiple facilities and departments. The platform unifies electronic medical records, facility operations, pharmacy, inventory, POS, revenue cycle, accounting, audit and owner analytics.

## Target runtime
- Frontend: Cloudflare Pages or Workers Static Assets.
- Backend/API: TypeScript Cloudflare Worker.
- Relational database: Cloudflare D1, versioned SQL migrations.
- Private documents and media: private Cloudflare R2 bucket; all access mediated by Worker.
- Authentication: built into the Worker; D1 identity records and hashed opaque sessions.
- Background processing: Cloudflare Queues and Workflows.
- Cache: Workers KV only for suitable short-lived or read-heavy data; D1 remains authoritative.
- Operational metrics: Analytics Engine; financial/clinical analytics must reconcile to D1 source records.
- Abuse controls: Turnstile, rate limits and application-level throttling.
- Secrets: Cloudflare Worker secrets and bindings, never committed or exposed to browser code.

No Oracle VM, Render, external database, external authentication provider or external file store is part of this target architecture.

## Tenancy and data access
Start with one shared D1 database. Every tenant-owned record carries tenant_id and facility_id where relevant. Tenant means the customer organisation; facility means a hospital or clinic; departments and service points belong to facilities.

Every request resolves a user from a secure session, validates active membership in the selected facility, checks a permission code, and scopes every read and write by authenticated tenant and facility. Never trust tenant_id, facility_id, role, price, balance, stock quantity or actor identity supplied by the browser. D1 does not provide PostgreSQL-style row-level security, so enforce isolation in central route guards, repository functions, composite foreign keys, and automated cross-tenant tests. Use prepared statements and bound parameters.

The SQL migration in cloudflare/migrations is the Cloudflare schema foundation, not proof that all workflows exist or that a production database has been provisioned. Extend it only through additive numbered migrations. Preserve records with status transitions and amendment/reversal records rather than destructive edits.

## Built-in authentication
1. Tenant registration creates an organisation application. Platform approval activates the tenant and first facility.
2. Invite the first tenant owner through a single-use, expiring invitation.
3. Store only a vetted password-hash output, never plaintext or reversible passwords. Use a password-hashing implementation supported in Workers and reviewed for its CPU cost.
4. Generate cryptographically random opaque session tokens. Store only token hashes in D1. Deliver raw tokens only as Secure, HttpOnly, SameSite cookies.
5. Rotate/revoke sessions on logout, password reset, privilege changes, suspension and suspicious activity.
6. Protect state-changing requests with CSRF tokens and strict origin checks. Add Turnstile and rate limits to registration, login and password reset.
7. Enforce MFA for platform administrators and tenant owners; support TOTP/WebAuthn and recovery codes.
8. Log authentication outcomes without storing passwords, raw tokens or sensitive secrets.

Authentication is not authorisation. Every action also requires a facility membership and permission check. Platform super-administrator authority is separate from tenant roles and cannot be granted by a tenant administrator.

## Permission catalogue
Use permission codes rather than hard-coded role names. Examples:
- PATIENT.READ / CREATE / UPDATE / EXPORT
- CLINICAL.ENCOUNTER.CREATE / SIGN / AMEND
- DIAGNOSIS.MANAGE, PRESCRIPTION.CREATE, PHARMACY.DISPENSE
- LAB.ORDER / RESULT.ENTER / RESULT.VERIFY
- BILLING.INVOICE.CREATE / PAYMENT.RECEIVE / REFUND.APPROVE
- INVENTORY.RECEIVE / TRANSFER / COUNT.APPROVE
- FINANCE.JOURNAL.CREATE / JOURNAL.POST / PERIOD.CLOSE
- REPORT.VIEW / REPORT.EXPORT / AUDIT.VIEW / USER.MANAGE / FACILITY.CONFIGURE

Configurable roles should include platform super administrator, tenant owner, facility administrator, medical director, clinician, nurse, pharmacist, laboratory scientist, receptionist, cashier, accountant, auditor, procurement officer, storekeeper, HR officer and read-only reviewer. Roles are templates; permissions can be customised per tenant and facility with safe platform-level boundaries.

## Clinical and facility modules
### Patient and clinical record
Master patient index, duplicate detection, demographics, identifiers, contacts, next of kin, consent, merge workflow, appointments, triage, vitals, longitudinal problems, encounters, history, examination, assessment, plan, coded diagnoses, allergies, medications, immunisations, observations, referrals and follow-up tasks.

Clinical terminology must support configurable local free-text entries plus optional standard coding catalogues such as ICD-10/11 and SNOMED CT where licensed and available. Do not force a closed dropdown: searchable catalogue selection and a clearly labelled free-text option should coexist.

Signing locks the original encounter. Corrections create amendments with author, time, reason and preserved prior content. No silent overwrites of signed clinical information.

### Medical templates and documents
Build a versioned template designer with writable fields, sections, checkboxes, repeatable rows, signatures, facility branding and configurable print layouts. Include outpatient consultation, SOAP, triage, history and physical, diagnosis sheet, prescription, medication administration, laboratory request/result, imaging request/report, referral, admission, progress note, nursing assessment/care plan, discharge summary, sick leave, medical certificate, fitness-to-work, insurance medical report, death summary, procedure and consent forms.

Generated documents preserve the exact template version and data snapshot, creator, signer and timestamps. Provide print-friendly HTML first, then tested PDF and DOCX generation through a controlled Worker/Queue workflow, with files stored privately in R2. Do not advertise Word export until a real DOCX generator has been implemented and verified.

### Pharmacy, stock, purchasing and POS
Medicine and non-medicine catalogues, unit conversions, batch/lot, expiry, supplier, multiple stock locations, reorder thresholds, FEFO dispensing, prescription review, allergy checks, reservations, issue, returns, wastage, transfers, recalls and stock counts.

POS should include quotations, sales orders, itemised invoices, receipts, discounts with approval, returns, refunds, cash sessions, till shifts and reconciliation. Purchasing includes requisitions, purchase orders, approvals, goods received notes, supplier invoices and payable tracking.

No stock change without a stock movement. No posted sale or payment should be edited in place; reverse and reissue. Stock count supports blind count, independent recount, variance reason, approval and controlled adjustment.

### Accounting and owner audit
Configurable chart of accounts and accounting periods; double-entry general ledger; automatic posting rules for invoices, payments, refunds, dispensing, stock receipts, payroll, insurance settlement and expenses.

Reports: trial balance, profit and loss, balance sheet, cash flow, general ledger, receivables/payables ageing, bank reconciliation, cashbook, budget versus actual, cost centre and facility comparison. Posted entries are immutable; corrections use reversing journals. Enforce segregation of duties between creator, approver and poster. Closing a period blocks ordinary posting.

Owner analytics: revenue, collections, outstanding balances, payer mix, gross margin, medicine consumption, stock expiry, shrinkage, operating costs, payroll ratio, cash position, service volumes, clinician activity and branch comparison. Every metric must disclose its date range, filters, definition, refresh time and drill-through source. Dashboards must reconcile to source transactions and ledger balances.

### Audit centre
Append-only application audit events for sensitive chart access, create/update/sign/amend/export, voids, discounts, refunds, stock adjustments, journal posting, period closure, privilege changes and failed logins. Provide filters by actor, facility, resource, action and time. Audit access itself is audited.

## Multi-tenant security requirements
- Central requireSession, requireMembership, requirePermission and tenant-scoped repository helpers.
- Revalidate facility membership on every request.
- Cross-tenant negative tests for every list, search, detail, export, report and file route.
- Private R2 buckets; random object keys; no patient names or identifiers in keys.
- Short-lived download authorisation through Worker; log sensitive downloads.
- Encrypt transport and sensitive identifiers; rotate secrets and keys.
- Backups, restore drills, retention policy, legal holds, incident response and breach notification are release requirements.
- Never use real patient records in development, preview deployments or CI.

## Critical invariants
- Store money as integer minor units and currency code, never floating point.
- Every posted journal balances: total debits equal total credits.
- Every payment is allocated to an invoice or unapplied-cash account.
- Refunds require original payment, reason and approval.
- Stock changes are movement-ledger events; dispensing cannot exceed eligible unexpired stock.
- Signed encounters are immutable; amendments preserve original versions.
- Use idempotency keys for payment, dispensing, invoice issue and journal posting.
- Normal application roles cannot delete audit history.

## Delivery sequence
1. Worker project, D1 migrations, health endpoint, secure built-in authentication and tenant/facility bootstrap.
2. Permission engine, audit service, facility settings, users and role administration.
3. Patient index, appointments, triage, encounters, diagnoses, allergies and observations.
4. Template engine, document generation, printing, PDF/DOCX exports and R2 access controls.
5. Laboratory, imaging, pharmacy, stock, procurement and inpatient workflows.
6. Billing, POS, payments, refunds, insurance and accounting auto-posting.
7. Owner analytics, audit dashboards, reconciliation, scheduled reports and alerts.
8. Interoperability, patient portal, mobile workflows and external integrations.

Every stage requires unit, integration, tenant-isolation, permission, audit and migration tests plus a complete end-to-end workflow before it is called complete.

## Existing repository transition
The repository currently contains Django/Python backend code and migrations. These are not compatible with D1. Keep the legacy source and any existing data intact during the transition. Do not deploy Django as the production runtime for this Cloudflare-only direction, do not run its migration history against D1, and do not delete the old code or data until an export, mapping, reconciliation and rollback plan is verified.

## Production release gates
Deployment alone does not make Musawu production-ready. Release requires verified authentication, tenant isolation, backups and restore, audit integrity, accounting reconciliation, clinical signing/amendment rules, document output verification, accessibility, performance testing, security review, privacy/legal review for each operating country and support procedures.
