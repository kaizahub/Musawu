# Musawu source inventory

Status: initial repository-level inventory, 12 December 2026.
Branch: `feature/cloudflare-native-migration`.

## Repository and release assessment

- Default branch: `main`; it remains unchanged by the Cloudflare migration work.
- Existing application: a single-page HTML/JavaScript interface in `index.html`.
- Existing backend: Django REST Framework under `backend/`, with PostgreSQL as the intended relational database and committed Django migrations 0001–0013.
- Existing interface persistence: browser `localStorage` is used for demo data. The page includes a manual API connection mode, but the interface is not fully API-backed.
- Existing backend is a substantial development foundation, not an accepted production release. Existing README and production roadmap explicitly prohibit live patient data until release gates are met.
- This inventory describes repository source, not a live deployment or a database inspection. No Cloudflare resources or production migration have been created by this commit.

## Django domain model inventory

The current `backend/core/models.py` contains these model classes:

- Identity and tenancy: User, Facility, Role, Permission, RolePermission, Membership, AuditEvent.
- Patient and clinical: Patient, Department, Appointment, Encounter, PatientAllergy, ClinicalObservation.
- Laboratory: LabTestDefinition, LabOrder, LabOrderTest, LabSpecimen, LabResult.
- Finance: ChartOfAccount, AccountingPeriod, JournalEntry, JournalLine, FinancialAccountMapping.
- Human resources: EmployeeProfile, EmploymentContract, WorkShift, ShiftAssignment, AttendanceRecord, LeaveRequest.
- Inventory and pharmacy: InventoryItem, StockLocation, StockBatch, StockMovement, MedicationOrder, MedicationOrderLine, MedicationDispense.
- Inpatient: Ward, Bed, Admission, BedTransfer.
- Revenue cycle and insurance: Invoice, InvoiceLine, PatientPayment, PaymentRefund, InsuranceProvider, InsurancePolicy, InsuranceClaim, InsuranceClaimSettlement.
- Procurement: Supplier, PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine.
- Nursing: NursingCarePlan, NursingCareTask, NursingNote, MedicationAdministration.
- Payroll: PayrollRule, PayrollRun, PayrollItem, PayrollDeductionLine.

The Django source, every migration and the application services remain the authority for field definitions and behavior. This list is not a replacement schema.

## Existing API route families

The current `backend/core/urls.py` exposes route families for:

- Facilities and dashboard.
- Patients and appointments.
- Clinical encounters, signing, allergies and observations.
- Laboratory catalogue, orders, specimens, receipt, results and verification.
- Pharmacy prescriptions, allergy review and dispensing.
- Inventory items, locations, receipts, issues, transfers and stock balances.
- Inpatient wards, beds, admissions, transfers and discharge.
- Billing invoices, issue/void, payments and refunds.
- Insurance providers, policies, claims, submission, decisions and settlements.
- Procurement suppliers, purchase orders, approval and goods receipts.
- Nursing care plans, tasks, task completion, notes and medication administration.
- Finance accounts, periods, journals, posting, reversal and financial statements.
- HR staff, contracts, shifts, attendance and leave.
- Payroll rules, runs and approval.
- Patient, invoice, staff and facility document exports.

A route's existence does not by itself establish complete business rules, UI integration, test coverage or production acceptance.

## Existing automated test groups

The Django test suite contains test classes for facility isolation, clinical workflows, laboratory workflows, double-entry accounting, inventory control, medication dispensing, inpatient workflows, revenue cycle, insurance, procurement, nursing, automatic accounting, HR, document exports, payroll and journal reversal.

The CI history and current workflow must be re-run against the latest branch before any test status is reported as current. Passing development tests is not production approval.

## Known demo and integration gaps

- The browser page labels its environment as a demonstration and uses browser-local storage for records.
- Some browser workflows are connected to the Django API only after the user manually enables API mode.
- The production roadmap records that several clinical, inpatient, laboratory, stock and other screens are not fully API-integrated.
- The browser payment screen is not a payment gateway.
- Current authentication is Django JWT-based; MFA, robust session management, account recovery, hardened audit immutability, private document storage and independent security review remain release requirements.
- Existing backend exports and financial workflows require current test verification and operational controls.
- No production facility configuration, verified email delivery, payment gateway, external security review, clinical sign-off or disaster recovery evidence is established by the repository alone.

## Cloudflare replacement scope

The replacement must use Workers (API and static frontend delivery), D1 (authoritative relational records), R2 (private file objects) and KV only for non-authoritative cache/temporary state. The Cloudflare schema must be designed from all Django models, migrations, constraints, indexes, services, serializers, permissions and tests—not inferred from the base SQL file alone.

## Preservation and acceptance requirements

1. Keep `main`, Django, PostgreSQL and the original interface intact until formal cutover approval.
2. Map every source model, field, constraint, index, relation, route, permission and test to its replacement.
3. Preserve UUIDs, facility ownership, authorship, signatures, timestamps, financial precision, audit history and file references.
4. Implement server-enforced facility isolation and role/permission checks for every protected route.
5. Add MFA, secure session lifecycle, password recovery, rate limiting, audit controls and private R2 access.
6. Build and test every workflow end-to-end; no screen may silently fall back to local demo records.
7. Rehearse import and rollback; reconcile row counts, references, stock, invoices, payments, refunds and ledger balances.
8. Obtain independent security, privacy, clinical and operational approval before real patient data is used.

## Current completion state

This is an initial inventory, not a completed parity matrix. Field-by-field schema mapping, frontend screen-to-endpoint mapping, full permission matrix, test-to-feature mapping and D1 migration rehearsal are still outstanding.
