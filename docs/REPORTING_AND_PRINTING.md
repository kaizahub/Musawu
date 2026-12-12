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
