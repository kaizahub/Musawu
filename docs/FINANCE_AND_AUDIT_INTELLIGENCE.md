# Musawu finance, audit and management intelligence

## Product promise

Musawu is designed to support a single-room clinic, a multi-branch clinic group, a general hospital or a specialist hospital. Facilities enable only the departments and workflows they operate. The platform must not force a small clinic to configure theatre, inpatient wards or complex procurement before it can use outpatient care.

## Accounting is a ledger, not a dashboard estimate

The enterprise finance migration adds:
- Facility-specific fiscal years and accounting periods.
- A configurable chart of accounts and cost centres.
- Double-entry journals with debit/credit balancing before posting.
- Posted journal immutability and reversal-based corrections.
- Supplier, purchase-order, goods-receipt and supplier-bill records.
- Bank accounts and statement-line reconciliation structures.
- Trial-balance, profit-and-loss, stock-position and financial-exception views.
- Audit report and export job tracking.

**Source-of-truth rule:** revenue, expenses, assets, liabilities and equity reported as accounting results must come from posted, balanced journal entries. An invoice is a receivable document; it is not automatically cash income. A payment is not recognised as revenue a second time. Inventory purchases, consumption, expiry, write-off and cost of goods sold require controlled accounting events. Accrual accounting, tax handling and inventory valuation policy must be configured and approved by the facility's qualified accountant.

## Essential business reports

The production reporting service should generate period-filtered, facility-scoped reports with opening balances, movement, closing balances, filters, generated-by identity, generation time, report version and evidence references.

### Finance
1. Profit and loss by month, quarter, year, department and service line.
2. Balance sheet and statement of changes in equity.
3. Trial balance and general ledger detail.
4. Cashbook, bank book and bank reconciliation.
5. Accounts receivable ageing, patient balances and insurer balances.
6. Accounts payable ageing and supplier statements.
7. Cash-flow statement and daily cash position.
8. Revenue by service, clinician, department, payer and payment channel.
9. Discounts, voids, refunds, write-offs and credit-note register.
10. Budget versus actual and variance explanations.
11. Tax summaries and accountant-approved statutory schedules.
12. Journal listing, source-document trace and period-close checklist.

### Inventory and procurement
1. Stock on hand and valuation by store, item and batch.
2. Reorder alerts, stock-out risk and overstock exposure.
3. Near-expiry and expired stock register.
4. Batch traceability: supplier → receipt → batch → issue/dispensing.
5. Stock movement ledger and adjustment approvals.
6. Purchase-order commitments, goods received and supplier invoices.
7. Consumption by department, service and period.
8. Slow-moving, dormant and high-value stock.
9. Physical count variance and shrinkage investigation.
10. Medicine dispensing and returns, subject to pharmacy controls.

### Hospital operations
1. Patient volumes, new versus returning patients and waiting times.
2. Appointment attendance, cancellations and no-show rates.
3. OPD/IPD volumes, admissions, transfers, discharges and length of stay.
4. Bed occupancy, turnover and availability.
5. Theatre utilisation, where enabled.
6. Laboratory turnaround times, rejected specimens and critical-result acknowledgement.
7. Pharmacy dispensing turnaround and stock availability.
8. Revenue cycle: service delivered → charge captured → invoice → payment → reconciliation.
9. Staffing coverage and workload indicators, with privacy safeguards.
10. Data-quality exceptions and incomplete records.

## One-click auditor workspace

An authorised auditor should select a reporting period and scope, then run a standard audit pack. The generated pack should include:
- Executive summary and scope/limitations.
- Trial balance and ledger detail.
- Profit and loss, balance sheet and cash-flow reports.
- Bank reconciliation status and unmatched items.
- Receivables/payables ageing.
- Invoice-to-payment trace and refund/void register.
- Stock valuation, movement, expiry and adjustment reports.
- Purchase order → goods receipt → supplier bill matching exceptions.
- User access and role-change history.
- Sensitive-record access and export history.
- Journal changes, reversals, period-close and approval evidence.
- Exceptions, severity, responsible owner and resolution status.

Reports must never be represented as a statutory independent audit opinion. Musawu produces operational audit evidence and exception schedules; a qualified independent auditor remains responsible for audit conclusions.

## Audit and separation of duties

- Auditors are read-only and cannot edit transactions or approve their own work.
- A creator cannot approve their own high-risk payment, refund, stock adjustment or journal where dual control is required.
- Period closure requires explicit permission and records who closed it and when.
- Posted journals are corrected with linked reversal and replacement entries, not overwritten.
- Every export is itself audited: requester, facility, filters, time, report version, checksum, file expiry and download event.
- Sensitive clinical access is separately audited from financial access.
- Facility scope is enforced by the API and database, never trusted from browser-supplied IDs.

## Document and export centre

The production document service should support:
- PDF: invoices, receipts, discharge summaries, referrals, prescriptions, lab reports, statements, management packs and audit packs.
- DOCX: editable letters, referrals, discharge summaries, meeting reports and configurable templates.
- XLSX: finance schedules, stock reports, operational analytics and audit working papers.
- CSV: controlled data extracts for authorised downstream analysis.
- Print-ready layouts with facility branding, document number, version, date, author, signatures and page numbering.

Generated files belong in private object storage. Downloads use short-lived, authorised links. File generation must use server-side data, permission checks and audit logging. Never put patient data in public URLs or public buckets.

## Intelligence and clinical decision support

### Business intelligence
- Descriptive: what happened?
- Diagnostic: where did the variance or bottleneck occur?
- Predictive: what may happen next, with confidence intervals and model version.
- Prescriptive: what options may improve the outcome, with assumptions and human approval.

Forecasts must show data coverage, assumptions, uncertainty and known exclusions. Financial projections are not guaranteed outcomes. A management recommendation must link to the transactions or operational measures that support it.

### Clinical decision support
Start with transparent, rule-based safety checks such as missing allergy reconciliation, overdue observations, potential duplicate orders and locally approved abnormal-result escalation. Do not infer a diagnosis from incomplete data. Any differential diagnosis, risk score or treatment suggestion requires a documented intended use, clinical owner, representative validation, monitoring, clinician review, incident process and applicable regulatory assessment. The interface must distinguish verified facts, alerts, model suggestions and clinician decisions.

## Scale and configuration

- Multi-facility groups can consolidate reports while preserving facility-level permissions and currency boundaries.
- Small clinics can use a compact configuration with outpatient, billing, pharmacy and basic stock.
- Hospitals can enable inpatient, theatre, emergency, radiology, blood bank, ICU, maternity, theatre, insurance and advanced procurement modules as separate capabilities.
- Each facility configures currency, tax rules, fiscal calendar, numbering, departments, price lists, payer contracts, stores, wards and document templates.
- Multi-currency reports must retain transaction currency and approved conversion-rate provenance; never silently add unlike currencies.

## Release gate

The migration is a database foundation, not a finished accounting product. Before live use, implement and test domain services for journal creation/posting/reversal, invoice and payment posting, inventory valuation, bank reconciliation, period close, report generation, and permissions. Have a qualified accountant approve the chart, accounting policies and statements; have clinical leaders approve patient-care workflows; and complete privacy, security, legal and operational validation.
