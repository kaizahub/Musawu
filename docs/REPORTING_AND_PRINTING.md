# Musawu reporting, clinical documents and print controls

## Purpose

The reporting workspace provides a reusable starting point for facilities that need consistent, editable clinical documents. It is designed to work across clinics, health centres and hospitals without assuming that every facility has the same departments or services.

## Available browser document templates

- General medical report
- Medical examination form
- Sick-leave certificate
- Referral letter
- Discharge summary
- Laboratory report
- Fitness-to-work certificate
- Antenatal report
- Immunisation record
- Patient clinical summary
- Other facility-defined document

The document studio accepts facility identity and contact details, patient identifiers, dates, service/department, responsible professional and registration number, history, findings, clinical impression, investigations, care provided, follow-up, referral destination, leave dates and additional notes. Unused fields are omitted from the generated document.

## Review and signing

A generated document is a draft. It must be checked against the source clinical record, approved and signed by an appropriately authorised health professional. Musawu does not generate a diagnosis, recommend treatment or certify fitness autonomously. The application provides signature and stamp spaces; it does not create a digital professional signature.

## Print and download

- **Print page** prints the currently active workspace page.
- **Download page** saves the active page as a standalone HTML report.
- Clinical document preview supports print and browser **Save as PDF**.
- Clinical documents can be downloaded as HTML or plain text.
- Existing authenticated backend exports provide PDF, DOCX and XLSX for the supported patient, invoice and staff datasets, subject to export permissions.
- Browser print output uses A4 page layout and can be saved as PDF using the browser's print destination.

The document studio is currently browser-side. It does not persist generated clinical documents to the server, attach them to patient records, or provide a controlled document-signing workflow. Do not use it to process identifiable patient information until the facility has approved the deployment, browser/device controls, access policy, retention and privacy arrangements. A production implementation should move document generation to an authenticated API, record an audit event, store files in private object storage, use short-lived authorised downloads and retain signed versions with amendment history.

## Dropdowns and local vocabulary

Standard dropdowns include an **Other / write in** option with a companion text field. This supports facility-specific names and vocabulary while preserving the selected standard value. A free-text value must not be treated as a valid coded clinical terminology, medicine, payment method or statutory category unless the relevant catalogue and validation rules explicitly permit it. Controlled codes must remain governed by facility configuration and clinical policy.

## Production acceptance still required

1. Connect each operational report to facility-scoped, permission-checked API data; do not treat local demo data as a live source.
2. Add server-side templates with versioning, facility branding and language/localisation controls.
3. Add authenticated document creation, audit history, private storage, retention and access logs.
4. Add clinician review/signature, amendment and revocation workflows.
5. Validate all template content and print layouts with clinicians and records officers.
6. Verify PDF/DOCX/XLSX endpoint tests against PostgreSQL and test large exports asynchronously.
7. Complete privacy, legal, clinical safety and security review before live use.

## Current limitations

This release adds the browser document studio and workspace print/download actions. It does not by itself make Musawu production-ready or establish compliance with Ugandan health, privacy or professional requirements. Use synthetic data in development and staging.

## Itemised patient billing

The billing workspace supports itemised invoices rather than a single unexplained amount. Staff can add multiple charge lines to one patient invoice and classify each line as consultation, medicine/drug, laboratory test, procedure, bed/admission, medical supplies, imaging or other. Each line records its description, quantity and unit price; the line total and invoice grand total are calculated from quantity multiplied by unit price.

For medicine charges, staff should record the medicine name, strength, dosage form and quantity supplied (and any locally required batch/dispensing reference in the description or linked dispensing record). This makes the patient's bill readable and supports reconciliation with pharmacy dispensing. Billing is not a substitute for a prescription or a dispensing record.

Invoices created through the connected API send the item descriptions, service category, quantity and unit price to the facility-scoped invoice endpoint, then issue the invoice through the existing issue workflow. The existing API stores invoice lines and calculates their line totals server-side. The invoice detail action produces a printable itemised bill with category, description, quantity, unit price, line total, total charges, payments received and balance due.

The browser demo contains synthetic sample invoices with separate consultation, medicine and laboratory/procedure lines. These are examples only and must not be treated as a facility price list. Each facility must configure its own approved service catalogue and prices.

Current scope note: medicine charges are itemised on the invoice, but the browser invoice editor does not itself dispense stock or decrement pharmacy batches. A production pharmacy-to-billing workflow must create the invoice charge from a verified dispense transaction, link the exact product/batch/expiry and quantity, prevent double charging, and reconcile returns, reversals and refunds. Do not rely on manually typed medicine charges as proof that a medicine was dispensed.
