from datetime import timedelta
from decimal import Decimal
from django.test import TestCase
from django.utils import timezone
from django.urls import reverse, resolve
from rest_framework.test import APIClient
from .models import User, Facility, Role, Permission, RolePermission, Membership, Patient, AuditEvent, LabTestDefinition, LabOrder, LabSpecimen, LabResult, ChartOfAccount, AccountingPeriod, JournalEntry, JournalLine, InventoryItem, StockLocation, StockBatch, StockMovement, MedicationOrder, MedicationOrderLine, MedicationDispense

class DatabaseHealthCheckTests(TestCase):
    def test_health_endpoint_confirms_database_readiness(self):
        response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"status": "ok", "database": "ok"})


class FacilityIsolationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="clinicuser", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="RECEPTIONIST", name="Receptionist")
        read_permission = Permission.objects.create(code="PATIENT.READ", description="Read patient records")
        RolePermission.objects.create(role=self.role, permission=read_permission)
        self.a = Facility.objects.create(code="clinic-a", name="Clinic A", facility_type="CLINIC")
        self.b = Facility.objects.create(code="clinic-b", name="Clinic B", facility_type="CLINIC")
        Membership.objects.create(facility=self.a, user=self.user, role=self.role)
        self.patient_b = Patient.objects.create(facility=self.b, medical_record_number="B-001",
                                                given_name="Test", family_name="Patient")
        self.client = APIClient()
        self.client.force_authenticate(self.user)

    def test_user_cannot_list_another_facility_patients(self):
        response = self.client.get("/api/v1/patients/", HTTP_X_FACILITY_ID=str(self.a.id))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_user_cannot_select_facility_without_membership(self):
        response = self.client.get("/api/v1/patients/", HTTP_X_FACILITY_ID=str(self.b.id))
        self.assertEqual(response.status_code, 403)

    def test_user_cannot_read_foreign_patient_by_id(self):
        response = self.client.get(f"/api/v1/patients/{self.patient_b.id}/", HTTP_X_FACILITY_ID=str(self.a.id))
        self.assertEqual(response.status_code, 404)


class ClinicalWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="clinician", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="CLINICIAN", name="Clinician")
        codes = [
            "CLINICAL.ENCOUNTER.READ", "CLINICAL.ENCOUNTER.CREATE",
            "CLINICAL.ENCOUNTER.UPDATE", "CLINICAL.ENCOUNTER.SIGN",
            "CLINICAL.ALLERGY.READ", "CLINICAL.ALLERGY.CREATE",
            "CLINICAL.OBSERVATION.READ", "CLINICAL.OBSERVATION.CREATE",
        ]
        for code in codes:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="clinical-unit", name="Clinical Unit", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="C-001",
            given_name="Synthetic", family_name="Patient")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_clinician_can_create_and_sign_own_encounter(self):
        response = self.client.post("/api/v1/clinical/encounters/", {
            "patient": str(self.patient.id), "chief_complaint": "Synthetic test complaint",
            "history_present_illness": "Synthetic history"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        encounter_id = response.data["id"]
        signed = self.client.post(f"/api/v1/clinical/encounters/{encounter_id}/sign/", {}, format="json", **self.headers)
        self.assertEqual(signed.status_code, 200)
        self.assertEqual(signed.data["status"], "SIGNED")

    def test_signed_encounter_cannot_be_edited(self):
        created = self.client.post("/api/v1/clinical/encounters/", {
            "patient": str(self.patient.id), "chief_complaint": "Synthetic complaint"
        }, format="json", **self.headers)
        encounter_id = created.data["id"]
        self.client.post(f"/api/v1/clinical/encounters/{encounter_id}/sign/", {}, format="json", **self.headers)
        changed = self.client.patch(f"/api/v1/clinical/encounters/{encounter_id}/", {
            "assessment": "Attempted change"
        }, format="json", **self.headers)
        self.assertEqual(changed.status_code, 400)

    def test_vital_sign_observation_is_saved_and_audited(self):
        response = self.client.post("/api/v1/clinical/observations/", {
            "patient": str(self.patient.id), "code": "PULSE", "display_name": "Pulse",
            "value": "72", "unit": "bpm"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        self.assertTrue(AuditEvent.objects.filter(action="CLINICAL_OBSERVATION_RECORDED").exists())

    def test_allergy_cannot_be_created_for_another_facility_patient(self):
        other = Facility.objects.create(code="other-clinic", name="Other Clinic", facility_type="CLINIC")
        foreign_patient = Patient.objects.create(facility=other, medical_record_number="X-001",
            given_name="Foreign", family_name="Patient")
        response = self.client.post("/api/v1/clinical/allergies/", {
            "patient": str(foreign_patient.id), "allergen": "Penicillin", "severity": "SEVERE"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)


class LaboratoryWorkflowTests(TestCase):
    def setUp(self):
        self.lab_role = Role.objects.create(code="LAB_TECH", name="Laboratory professional")
        permissions = ["LAB.ORDER.READ", "LAB.ORDER.CREATE", "LAB.SPECIMEN.READ",
            "LAB.SPECIMEN.COLLECT", "LAB.SPECIMEN.RECEIVE", "LAB.RESULT.READ",
            "LAB.RESULT.ENTER", "LAB.RESULT.VERIFY"]
        for code in permissions:
            perm = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.lab_role, permission=perm)
        self.facility = Facility.objects.create(code="lab-unit", name="Laboratory Unit", facility_type="GENERAL_HOSPITAL")
        self.entering_user = User.objects.create_user(username="lab-entry", password="Strong-Test-Password-42")
        self.verifying_user = User.objects.create_user(username="lab-verifier", password="Strong-Test-Password-42")
        Membership.objects.create(facility=self.facility, user=self.entering_user, role=self.lab_role)
        Membership.objects.create(facility=self.facility, user=self.verifying_user, role=self.lab_role)
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="LAB-001",
            given_name="Synthetic", family_name="Laboratory Patient")
        self.test_definition = LabTestDefinition.objects.create(facility=self.facility, code="CBC",
            name="Full blood count", specimen_type="EDTA_BLOOD", default_unit="10^9/L")
        self.client = APIClient()
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_lab_order_specimen_result_and_independent_verification(self):
        self.client.force_authenticate(self.entering_user)
        order_response = self.client.post("/api/v1/laboratory/orders/", {
            "patient": str(self.patient.id), "priority": "ROUTINE",
            "test_definition_ids": [str(self.test_definition.id)]
        }, format="json", **self.headers)
        self.assertEqual(order_response.status_code, 201)
        order_id = order_response.data["id"]
        test_id = order_response.data["tests"][0]["id"]

        specimen_response = self.client.post("/api/v1/laboratory/specimens/", {
            "order": order_id, "accession_number": "ACC-0001", "specimen_type": "EDTA_BLOOD"
        }, format="json", **self.headers)
        self.assertEqual(specimen_response.status_code, 201)
        specimen_id = specimen_response.data["id"]

        received = self.client.post(f"/api/v1/laboratory/specimens/{specimen_id}/receive/",
            {}, format="json", **self.headers)
        self.assertEqual(received.status_code, 200)

        result_response = self.client.post("/api/v1/laboratory/results/", {
            "order_test": test_id, "specimen": specimen_id, "result_value": "Synthetic result",
            "unit": "10^9/L", "reference_range": "See validated laboratory reference"
        }, format="json", **self.headers)
        self.assertEqual(result_response.status_code, 201)
        result_id = result_response.data["id"]

        self.client.force_authenticate(self.verifying_user)
        verified = self.client.post(f"/api/v1/laboratory/results/{result_id}/verify/",
            {}, format="json", **self.headers)
        self.assertEqual(verified.status_code, 200)
        self.assertEqual(verified.data["status"], "VERIFIED")
        self.assertTrue(AuditEvent.objects.filter(action="LAB_RESULT_VERIFIED").exists())

    def test_result_cannot_be_verified_by_the_person_who_entered_it(self):
        self.client.force_authenticate(self.entering_user)
        # A result cannot be verified by its own author; the API enforces independent review.
        order = LabOrder.objects.create(facility=self.facility, patient=self.patient, ordered_by=self.entering_user)
        order_test = order.tests.create(test_definition=self.test_definition)
        result = LabResult.objects.create(facility=self.facility, order_test=order_test,
            result_value="Synthetic", entered_by=self.entering_user)
        response = self.client.post(f"/api/v1/laboratory/results/{result.id}/verify/",
            {}, format="json", **self.headers)
        self.assertEqual(response.status_code, 403)


class DoubleEntryAccountingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="accountant", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="ACCOUNTANT", name="Accountant")
        codes = ["FINANCE.ACCOUNT.READ", "FINANCE.ACCOUNT.MANAGE", "FINANCE.PERIOD.READ",
            "FINANCE.PERIOD.MANAGE", "FINANCE.PERIOD.CLOSE", "FINANCE.JOURNAL.READ", "FINANCE.JOURNAL.CREATE",
            "FINANCE.JOURNAL.POST", "FINANCE.REPORT.READ"]
        for code in codes:
            perm = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=perm)
        self.facility = Facility.objects.create(code="finance-unit", name="Finance Unit", facility_type="GENERAL_HOSPITAL")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.cash = ChartOfAccount.objects.create(facility=self.facility, code="1000", name="Cash at bank", account_type="ASSET")
        self.revenue = ChartOfAccount.objects.create(facility=self.facility, code="4000", name="Patient service revenue", account_type="REVENUE")
        self.period = AccountingPeriod.objects.create(facility=self.facility, name="FY2026",
            start_date="2026-01-01", end_date="2026-12-31")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_balanced_journal_posts_and_flows_into_reports(self):
        created = self.client.post("/api/v1/finance/journals/", {
            "entry_number": "JV-2026-0001", "period": str(self.period.id),
            "entry_date": "2026-12-11", "description": "Synthetic patient service revenue",
            "lines": [
                {"account": str(self.cash.id), "debit_amount": "1000.00", "credit_amount": "0.00"},
                {"account": str(self.revenue.id), "debit_amount": "0.00", "credit_amount": "1000.00"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(created.status_code, 201)
        posted = self.client.post(f"/api/v1/finance/journals/{created.data['id']}/post/",
            {}, format="json", **self.headers)
        self.assertEqual(posted.status_code, 200)
        self.assertEqual(posted.data["status"], "POSTED")
        trial = self.client.get("/api/v1/finance/reports/trial-balance/?from=2026-01-01&to=2026-12-31", **self.headers)
        self.assertEqual(trial.status_code, 200)
        self.assertTrue(trial.data["balanced"])
        income = self.client.get("/api/v1/finance/reports/income-statement/?from=2026-01-01&to=2026-12-31", **self.headers)
        self.assertEqual(income.data["revenue"], "1000.00")
        self.assertEqual(income.data["net_surplus_or_deficit"], "1000.00")
        balance_sheet = self.client.get("/api/v1/finance/reports/balance-sheet/?as_of=2026-12-31", **self.headers)
        self.assertEqual(balance_sheet.status_code, 200)
        self.assertTrue(balance_sheet.data["balanced"])

    def test_unbalanced_journal_cannot_be_posted(self):
        created = self.client.post("/api/v1/finance/journals/", {
            "entry_number": "JV-2026-0002", "period": str(self.period.id),
            "entry_date": "2026-12-11", "description": "Unbalanced synthetic journal",
            "lines": [
                {"account": str(self.cash.id), "debit_amount": "1000.00", "credit_amount": "0.00"},
                {"account": str(self.revenue.id), "debit_amount": "0.00", "credit_amount": "900.00"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(created.status_code, 201)
        posted = self.client.post(f"/api/v1/finance/journals/{created.data['id']}/post/",
            {}, format="json", **self.headers)
        self.assertEqual(posted.status_code, 400)
        self.assertEqual(JournalEntry.objects.get(pk=created.data["id"]).status, "DRAFT")

    def test_journal_cannot_be_posted_to_closed_period(self):
        self.period.status = AccountingPeriod.Status.CLOSED
        self.period.save()
        created = self.client.post("/api/v1/finance/journals/", {
            "entry_number": "JV-2026-0003", "period": str(self.period.id),
            "entry_date": "2026-12-11", "description": "Closed period journal",
            "lines": [
                {"account": str(self.cash.id), "debit_amount": "100.00", "credit_amount": "0.00"},
                {"account": str(self.revenue.id), "debit_amount": "0.00", "credit_amount": "100.00"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(created.status_code, 201)
        posted = self.client.post(f"/api/v1/finance/journals/{created.data['id']}/post/",
            {}, format="json", **self.headers)
        self.assertEqual(posted.status_code, 400)


    def test_accounting_period_cannot_close_with_draft_journals(self):
        JournalEntry.objects.create(facility=self.facility, period=self.period, entry_number="DRAFT-1",
            entry_date="2026-12-11", description="Unresolved draft", created_by=self.user)
        response = self.client.post(f"/api/v1/finance/periods/{self.period.id}/close/",
            {}, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(AccountingPeriod.objects.get(pk=self.period.id).status, "OPEN")

    def test_accounting_period_can_close_when_no_draft_journals_remain(self):
        response = self.client.post(f"/api/v1/finance/periods/{self.period.id}/close/",
            {}, format="json", **self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "CLOSED")


class InventoryControlTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="storekeeper", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="STORE_MANAGER", name="Store manager")
        codes = ["INVENTORY.ITEM.READ", "INVENTORY.ITEM.MANAGE", "INVENTORY.LOCATION.READ",
            "INVENTORY.LOCATION.MANAGE", "INVENTORY.STOCK.READ", "INVENTORY.STOCK.RECEIVE",
            "INVENTORY.STOCK.ISSUE", "INVENTORY.STOCK.TRANSFER"]
        for code in codes:
            perm = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=perm)
        self.facility = Facility.objects.create(code="inventory-unit", name="Inventory Unit", facility_type="GENERAL_HOSPITAL")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.item = InventoryItem.objects.create(facility=self.facility, sku="AMOX-500",
            name="Amoxicillin 500 mg", category="MEDICINE", base_unit="capsule", reorder_level="20")
        self.store = StockLocation.objects.create(facility=self.facility, code="MAIN", name="Main store", location_type="MAIN_STORE")
        self.pharmacy = StockLocation.objects.create(facility=self.facility, code="PHARM", name="Pharmacy", location_type="PHARMACY")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_receipt_issue_and_transfer_preserve_stock_balance(self):
        received = self.client.post("/api/v1/inventory/receipts/", {
            "item": str(self.item.id), "location": str(self.store.id), "batch_number": "BATCH-001",
            "expiry_date": "2027-12-31", "unit_cost": "100.00", "quantity": "100"
        }, format="json", **self.headers)
        self.assertEqual(received.status_code, 201)
        batch_id = received.data["batch_id"]
        issued = self.client.post("/api/v1/inventory/issues/", {
            "batch": batch_id, "location": str(self.store.id), "quantity": "10", "reason": "Synthetic issue"
        }, format="json", **self.headers)
        self.assertEqual(issued.status_code, 200)
        transferred = self.client.post("/api/v1/inventory/transfers/", {
            "batch": batch_id, "from_location": str(self.store.id), "to_location": str(self.pharmacy.id),
            "quantity": "30", "reason": "Replenish pharmacy"
        }, format="json", **self.headers)
        self.assertEqual(transferred.status_code, 200)
        balances = self.client.get("/api/v1/inventory/stock/", **self.headers)
        self.assertEqual(balances.status_code, 200)
        quantities = {row["location"]: row["quantity"] for row in balances.data["rows"]}
        self.assertEqual(quantities["Main store"], "60.000")
        self.assertEqual(quantities["Pharmacy"], "30.000")

    def test_issue_cannot_create_negative_stock(self):
        received = self.client.post("/api/v1/inventory/receipts/", {
            "item": str(self.item.id), "location": str(self.store.id), "batch_number": "BATCH-002",
            "unit_cost": "50.00", "quantity": "5"
        }, format="json", **self.headers)
        response = self.client.post("/api/v1/inventory/issues/", {
            "batch": received.data["batch_id"], "location": str(self.store.id), "quantity": "6"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(StockMovement.objects.filter(batch_id=received.data["batch_id"], direction="OUT").count(), 0)


    def test_expired_batch_cannot_be_issued(self):
        received = self.client.post("/api/v1/inventory/receipts/", {
            "item": str(self.item.id), "location": str(self.store.id), "batch_number": "EXPIRED-001",
            "expiry_date": "2020-01-01", "unit_cost": "20.00", "quantity": "10"
        }, format="json", **self.headers)
        self.assertEqual(received.status_code, 201)
        response = self.client.post("/api/v1/inventory/issues/", {
            "batch": received.data["batch_id"], "location": str(self.store.id), "quantity": "1"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)


class MedicationDispensingTests(TestCase):
    def setUp(self):
        self.clinician = User.objects.create_user(username="prescriber", password="Strong-Test-Password-42")
        self.pharmacist = User.objects.create_user(username="dispensing-pharmacist", password="Strong-Test-Password-42")
        self.clinician_role = Role.objects.create(code="CLINICIAN", name="Clinician")
        self.pharmacist_role = Role.objects.create(code="PHARMACIST", name="Pharmacist")
        for code in ["CLINICAL.MEDICATION.CREATE", "CLINICAL.MEDICATION.ISSUE"]:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.clinician_role, permission=permission)
        for code in ["PHARMACY.ORDER.READ", "PHARMACY.ORDER.ALLERGY_REVIEW", "PHARMACY.DISPENSE.CREATE"]:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.pharmacist_role, permission=permission)
        self.facility = Facility.objects.create(code="pharmacy-unit", name="Pharmacy Unit", facility_type="GENERAL_HOSPITAL")
        Membership.objects.create(facility=self.facility, user=self.clinician, role=self.clinician_role)
        Membership.objects.create(facility=self.facility, user=self.pharmacist, role=self.pharmacist_role)
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="RX-001",
            given_name="Synthetic", family_name="Patient")
        self.medicine = InventoryItem.objects.create(facility=self.facility, sku="PARA-500",
            name="Paracetamol 500 mg", category="MEDICINE", base_unit="tablet", reorder_level="10", requires_prescription=True)
        self.location = StockLocation.objects.create(facility=self.facility, code="PHARM-RX", name="Dispensary", location_type="PHARMACY")
        self.batch = StockBatch.objects.create(facility=self.facility, item=self.medicine,
            batch_number="RX-BATCH-01", expiry_date="2027-12-31", unit_cost="20.00")
        StockMovement.objects.create(facility=self.facility, item=self.medicine, batch=self.batch,
            location=self.location, direction="IN", movement_type="RECEIPT", quantity="20",
            unit_cost="20.00", created_by=self.clinician)
        self.client = APIClient()
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_prescription_requires_review_and_dispense_decrements_stock(self):
        self.client.force_authenticate(self.clinician)
        created = self.client.post("/api/v1/pharmacy/prescriptions/", {
            "prescription_number": "RX-2026-001", "patient": str(self.patient.id),
            "clinical_notes": "Synthetic test prescription",
            "lines": [{"item": str(self.medicine.id), "dose": "500 mg", "route": "Oral",
                "frequency": "As prescribed", "duration_days": 3, "quantity_prescribed": "6",
                "instructions": "Synthetic test instructions"}]
        }, format="json", **self.headers)
        self.assertEqual(created.status_code, 201)
        order_id = created.data["id"]
        line_id = created.data["lines"][0]["id"]
        issued = self.client.post(f"/api/v1/pharmacy/prescriptions/{order_id}/issue/",
            {}, format="json", **self.headers)
        self.assertEqual(issued.status_code, 200)

        self.client.force_authenticate(self.pharmacist)
        dispense_payload = {"order_line": line_id, "batch": str(self.batch.id),
            "location": str(self.location.id), "quantity": "6"}
        blocked = self.client.post("/api/v1/pharmacy/dispenses/", dispense_payload,
            format="json", **self.headers)
        self.assertEqual(blocked.status_code, 400)

        review = self.client.post(f"/api/v1/pharmacy/prescriptions/{order_id}/allergy-review/",
            {"review_notes": "Synthetic allergy record review completed; pharmacist confirmation recorded."},
            format="json", **self.headers)
        self.assertEqual(review.status_code, 200)
        dispensed = self.client.post("/api/v1/pharmacy/dispenses/", dispense_payload,
            format="json", **self.headers)
        self.assertEqual(dispensed.status_code, 201)
        self.assertEqual(dispensed.data["order_status"], "DISPENSED")
        self.assertEqual(StockMovement.objects.filter(batch=self.batch, direction="OUT").count(), 1)


from .models import Ward, Bed, Admission, BedTransfer

class InpatientWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="inpatient-clinician", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="INPATIENT_TEST", name="Inpatient test role")
        codes = ["INPATIENT.WARD.READ","INPATIENT.WARD.MANAGE","INPATIENT.BED.READ","INPATIENT.BED.MANAGE",
                 "INPATIENT.ADMISSION.READ","INPATIENT.ADMISSION.CREATE","INPATIENT.ADMISSION.DISCHARGE","INPATIENT.ADMISSION.TRANSFER"]
        for code in codes:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="inpatient-unit", name="Inpatient Unit", facility_type="GENERAL_HOSPITAL")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="IP-001",
            given_name="Synthetic", family_name="Inpatient")
        self.ward = Ward.objects.create(facility=self.facility, code="GEN", name="General Ward")
        self.bed1 = Bed.objects.create(facility=self.facility, ward=self.ward, bed_number="G-01")
        self.bed2 = Bed.objects.create(facility=self.facility, ward=self.ward, bed_number="G-02")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_admission_occupies_bed_and_prevents_duplicate_admission(self):
        response = self.client.post("/api/v1/inpatient/admissions/", {
            "admission_number": "ADM-SYN-001", "patient": str(self.patient.id), "bed": str(self.bed1.id),
            "admission_reason": "Synthetic test admission"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201)
        self.bed1.refresh_from_db()
        self.assertEqual(self.bed1.status, Bed.Status.OCCUPIED)
        duplicate = self.client.post("/api/v1/inpatient/admissions/", {
            "admission_number": "ADM-SYN-002", "patient": str(self.patient.id), "bed": str(self.bed2.id),
            "admission_reason": "Synthetic duplicate admission"
        }, format="json", **self.headers)
        self.assertEqual(duplicate.status_code, 400)

    def test_transfer_and_discharge_release_beds_and_keep_history(self):
        admission = Admission.objects.create(facility=self.facility, patient=self.patient, bed=self.bed1,
            admission_number="ADM-SYN-003", admission_reason="Synthetic test", created_by=self.user)
        self.bed1.status = Bed.Status.OCCUPIED
        self.bed1.save(update_fields=["status"])
        moved = self.client.post(f"/api/v1/inpatient/admissions/{admission.id}/transfer/",
            {"to_bed": str(self.bed2.id), "reason": "Synthetic transfer reason"}, format="json", **self.headers)
        self.assertEqual(moved.status_code, 200)
        admission.refresh_from_db()
        self.bed1.refresh_from_db()
        self.bed2.refresh_from_db()
        self.assertEqual(admission.bed_id, self.bed2.id)
        self.assertEqual(self.bed1.status, Bed.Status.AVAILABLE)
        self.assertEqual(self.bed2.status, Bed.Status.OCCUPIED)
        self.assertEqual(BedTransfer.objects.filter(admission=admission).count(), 1)
        discharged = self.client.post(f"/api/v1/inpatient/admissions/{admission.id}/discharge/",
            {"discharge_summary": "Synthetic discharge summary"}, format="json", **self.headers)
        self.assertEqual(discharged.status_code, 200)
        self.bed2.refresh_from_db()
        self.assertEqual(self.bed2.status, Bed.Status.AVAILABLE)
        self.assertEqual(discharged.data["status"], "DISCHARGED")


from .models import Invoice, InvoiceLine, PatientPayment, PaymentRefund

class RevenueCycleTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="cashier-billing", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="CASHIER_BILLING", name="Billing cashier")
        codes = ["BILLING.INVOICE.READ","BILLING.INVOICE.CREATE","BILLING.INVOICE.ISSUE",
                 "BILLING.PAYMENT.READ","BILLING.PAYMENT.RECEIVE","BILLING.REFUND.READ","BILLING.REFUND.CREATE"]
        for code in codes:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="billing-unit", name="Billing Unit", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="BILL-001",
            given_name="Synthetic", family_name="Billing")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def create_and_issue_invoice(self):
        response = self.client.post("/api/v1/billing/invoices/", {
            "invoice_number": "INV-SYN-001", "patient": str(self.patient.id),
            "notes": "Synthetic test invoice", "lines": [
                {"service_code": "CONSULT", "description": "Synthetic consultation", "quantity": "1", "unit_price": "50000.00"},
                {"service_code": "LAB", "description": "Synthetic laboratory service", "quantity": "2", "unit_price": "10000.00"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201, response.data)
        issued = self.client.post(f"/api/v1/billing/invoices/{response.data['id']}/issue/", {}, format="json", **self.headers)
        self.assertEqual(issued.status_code, 200, issued.data)
        return issued.data

    def test_invoice_payment_idempotency_and_refund(self):
        invoice = self.create_and_issue_invoice()
        self.assertEqual(str(invoice["subtotal"]), "70000.00")
        payment_data = {"invoice": invoice["id"], "receipt_number": "RCT-SYN-001", "idempotency_key": "test-payment-001",
                        "amount": "40000.00", "method": "CASH", "reference": "Synthetic"}
        first = self.client.post("/api/v1/billing/payments/", payment_data, format="json", **self.headers)
        self.assertEqual(first.status_code, 201, first.data)
        repeated = self.client.post("/api/v1/billing/payments/", payment_data, format="json", **self.headers)
        self.assertEqual(repeated.status_code, 200, repeated.data)
        self.assertEqual(PatientPayment.objects.filter(facility=self.facility).count(), 1)
        refund = self.client.post("/api/v1/billing/refunds/", {
            "payment": first.data["id"], "refund_number": "REF-SYN-001", "amount": "10000.00",
            "reason": "Synthetic test refund"
        }, format="json", **self.headers)
        self.assertEqual(refund.status_code, 201, refund.data)
        invoice_detail = self.client.get("/api/v1/billing/invoices/", **self.headers)
        self.assertEqual(invoice_detail.status_code, 200)
        self.assertEqual(str(invoice_detail.data[0]["paid_total"]), "30000.00")
        self.assertEqual(str(invoice_detail.data[0]["balance_due"]), "40000.00")

    def test_payment_cannot_exceed_balance_and_refund_cannot_exceed_payment(self):
        invoice = self.create_and_issue_invoice()
        too_much = self.client.post("/api/v1/billing/payments/", {
            "invoice": invoice["id"], "receipt_number": "RCT-SYN-002", "idempotency_key": "test-payment-002",
            "amount": "80000.00", "method": "CASH"
        }, format="json", **self.headers)
        self.assertEqual(too_much.status_code, 400)
        payment = PatientPayment.objects.create(facility=self.facility, invoice_id=invoice["id"],
            receipt_number="RCT-SYN-003", idempotency_key="direct-test-payment", amount="20000.00",
            method="CASH", received_by=self.user)
        too_much_refund = self.client.post("/api/v1/billing/refunds/", {
            "payment": str(payment.id), "refund_number": "REF-SYN-002", "amount": "25000.00",
            "reason": "Synthetic excessive refund"
        }, format="json", **self.headers)
        self.assertEqual(too_much_refund.status_code, 400)


    def test_full_payment_retry_remains_idempotent_after_invoice_is_paid(self):
        invoice = self.create_and_issue_invoice()
        payload = {"invoice": invoice["id"], "receipt_number": "RCT-SYN-FULL", "idempotency_key": "test-payment-full",
                   "amount": "70000.00", "method": "MOBILE_MONEY", "reference": "SYNTHETIC-REF"}
        first = self.client.post("/api/v1/billing/payments/", payload, format="json", **self.headers)
        self.assertEqual(first.status_code, 201, first.data)
        retry = self.client.post("/api/v1/billing/payments/", payload, format="json", **self.headers)
        self.assertEqual(retry.status_code, 200, retry.data)
        self.assertEqual(PatientPayment.objects.filter(invoice_id=invoice["id"]).count(), 1)
        changed = {**payload, "amount": "69000.00"}
        conflict = self.client.post("/api/v1/billing/payments/", changed, format="json", **self.headers)
        self.assertEqual(conflict.status_code, 409)


from .models import InsuranceProvider, InsurancePolicy, InsuranceClaim, InsuranceClaimSettlement, Invoice, InvoiceLine

class InsuranceWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="insurance-officer", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="INSURANCE_TEST", name="Insurance test role")
        permissions = [
            "INSURANCE.PROVIDER.READ", "INSURANCE.PROVIDER.MANAGE", "INSURANCE.POLICY.READ",
            "INSURANCE.POLICY.MANAGE", "INSURANCE.CLAIM.READ", "INSURANCE.CLAIM.CREATE",
            "INSURANCE.CLAIM.SUBMIT", "INSURANCE.CLAIM.DECIDE",
            "INSURANCE.SETTLEMENT.READ", "INSURANCE.SETTLEMENT.RECORD",
        ]
        for code in permissions:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="insurer-test", name="Insurance Test Facility", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="INS-001",
            given_name="Synthetic", family_name="Insured")
        self.provider = InsuranceProvider.objects.create(facility=self.facility, name="Synthetic Health Cover",
            provider_code="SYN-COVER")
        self.policy = InsurancePolicy.objects.create(facility=self.facility, provider=self.provider,
            policy_number="POL-SYN-001", member_number="MEM-SYN-001", patient=self.patient,
            valid_from=timezone.localdate() - timedelta(days=30), valid_to=timezone.localdate() + timedelta(days=30),
            coverage_limit="1000.00")
        self.invoice = Invoice.objects.create(facility=self.facility, patient=self.patient,
            invoice_number="INV-INS-SYN-001", status="ISSUED", created_by=self.user)
        InvoiceLine.objects.create(invoice=self.invoice, description="Synthetic covered service",
            quantity="1", unit_price="1000.00", line_total="1000.00")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_claim_submission_decision_and_partial_settlement_lifecycle(self):
        created = self.client.post("/api/v1/insurance/claims/", {
            "claim_number": "CLM-SYN-001", "policy": str(self.policy.id),
            "invoice": str(self.invoice.id), "claimed_amount": "900.00"
        }, format="json", **self.headers)
        self.assertEqual(created.status_code, 201, created.data)
        claim_id = created.data["id"]
        submitted = self.client.post(f"/api/v1/insurance/claims/{claim_id}/submit/", {}, format="json", **self.headers)
        self.assertEqual(submitted.status_code, 200, submitted.data)
        decision = self.client.post(f"/api/v1/insurance/claims/{claim_id}/decision/", {
            "decision": "PARTIALLY_APPROVED", "approved_amount": "800.00",
            "insurer_reference": "SYN-REMIT-001", "decision_notes": "Synthetic partial approval"
        }, format="json", **self.headers)
        self.assertEqual(decision.status_code, 200, decision.data)
        first = self.client.post("/api/v1/insurance/settlements/", {
            "claim": claim_id, "settlement_number": "SET-SYN-001", "amount": "300.00",
            "method": "BANK_TRANSFER", "reference": "SYN-BANK-001"
        }, format="json", **self.headers)
        self.assertEqual(first.status_code, 201, first.data)
        over = self.client.post("/api/v1/insurance/settlements/", {
            "claim": claim_id, "settlement_number": "SET-SYN-OVER", "amount": "501.00",
            "method": "BANK_TRANSFER"
        }, format="json", **self.headers)
        self.assertEqual(over.status_code, 400)
        second = self.client.post("/api/v1/insurance/settlements/", {
            "claim": claim_id, "settlement_number": "SET-SYN-002", "amount": "500.00",
            "method": "MOBILE_MONEY"
        }, format="json", **self.headers)
        self.assertEqual(second.status_code, 201, second.data)
        claim = InsuranceClaim.objects.get(pk=claim_id)
        self.assertEqual(claim.status, InsuranceClaim.Status.SETTLED)
        self.assertEqual(sum(x.amount for x in claim.settlements.all()), Decimal("800.00"))

    def test_claim_cannot_be_created_for_another_facility_invoice_or_patient(self):
        other_patient = Patient.objects.create(facility=self.facility, medical_record_number="INS-002",
            given_name="Different", family_name="Patient")
        other_invoice = Invoice.objects.create(facility=self.facility, patient=other_patient,
            invoice_number="INV-INS-SYN-002", status="ISSUED", created_by=self.user)
        InvoiceLine.objects.create(invoice=other_invoice, description="Synthetic service",
            quantity="1", unit_price="100.00", line_total="100.00")
        response = self.client.post("/api/v1/insurance/claims/", {
            "claim_number": "CLM-SYN-002", "policy": str(self.policy.id),
            "invoice": str(other_invoice.id), "claimed_amount": "100.00"
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)


from .models import Supplier, PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine, StockLocation, StockBatch, StockMovement

class ProcurementWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="procurement-officer", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="PROCUREMENT_TEST", name="Procurement test role")
        permissions = ["PROCUREMENT.SUPPLIER.READ", "PROCUREMENT.SUPPLIER.MANAGE", "PROCUREMENT.PO.READ",
            "PROCUREMENT.PO.CREATE", "PROCUREMENT.PO.APPROVE", "PROCUREMENT.GRN.READ", "PROCUREMENT.GRN.RECEIVE"]
        for code in permissions:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="procurement-test", name="Procurement Test Facility", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.supplier = Supplier.objects.create(facility=self.facility, supplier_code="SUP-SYN-01", name="Synthetic Medical Supplier")
        self.item = InventoryItem.objects.create(facility=self.facility, sku="SYN-GLOVE", name="Synthetic examination gloves",
            category="CONSUMABLE", base_unit="box")
        self.location = StockLocation.objects.create(facility=self.facility, code="MAIN", name="Main store")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def create_approved_order(self):
        response = self.client.post("/api/v1/procurement/purchase-orders/", {
            "order_number": "PO-SYN-001", "supplier": str(self.supplier.id),
            "notes": "Synthetic test order", "lines": [
                {"item": str(self.item.id), "description": "Synthetic gloves", "quantity_ordered": "10.000", "unit_cost": "2500.00"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 201, response.data)
        order_id = response.data["id"]
        approved = self.client.post(f"/api/v1/procurement/purchase-orders/{order_id}/approve/", {}, format="json", **self.headers)
        self.assertEqual(approved.status_code, 200, approved.data)
        return order_id, approved.data["lines"][0]["id"]

    def test_partial_goods_receipts_update_stock_and_complete_order(self):
        order_id, line_id = self.create_approved_order()
        first = self.client.post("/api/v1/procurement/goods-receipts/", {
            "purchase_order": order_id, "location": str(self.location.id), "receipt_number": "GRN-SYN-001",
            "supplier_delivery_reference": "DEL-SYN-001", "lines": [
                {"purchase_order_line": line_id, "quantity_received": "4.000", "batch_number": "BATCH-SYN-01"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(first.status_code, 201, first.data)
        order = PurchaseOrder.objects.get(pk=order_id)
        self.assertEqual(order.status, PurchaseOrder.Status.PARTIALLY_RECEIVED)
        second = self.client.post("/api/v1/procurement/goods-receipts/", {
            "purchase_order": order_id, "location": str(self.location.id), "receipt_number": "GRN-SYN-002",
            "lines": [
                {"purchase_order_line": line_id, "quantity_received": "6.000", "batch_number": "BATCH-SYN-02"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(second.status_code, 201, second.data)
        order.refresh_from_db()
        self.assertEqual(order.status, PurchaseOrder.Status.RECEIVED)
        self.assertEqual(StockMovement.objects.filter(facility=self.facility, movement_type="RECEIPT").count(), 2)
        self.assertEqual(sum(x.quantity for x in StockMovement.objects.filter(facility=self.facility, item=self.item)), Decimal("10.000"))

    def test_receipt_cannot_exceed_ordered_quantity(self):
        order_id, line_id = self.create_approved_order()
        response = self.client.post("/api/v1/procurement/goods-receipts/", {
            "purchase_order": order_id, "location": str(self.location.id), "receipt_number": "GRN-SYN-OVER",
            "lines": [
                {"purchase_order_line": line_id, "quantity_received": "11.000", "batch_number": "BATCH-SYN-OVER"}
            ]
        }, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(GoodsReceipt.objects.filter(purchase_order_id=order_id).count(), 0)


from .models import NursingCarePlan, NursingCareTask, NursingNote, MedicationAdministration

class NursingWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="nurse-workflow", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="NURSE_TEST", name="Nurse test role")
        permissions = ["NURSING.CAREPLAN.READ", "NURSING.CAREPLAN.CREATE", "NURSING.TASK.READ",
            "NURSING.TASK.CREATE", "NURSING.TASK.COMPLETE", "NURSING.NOTE.READ",
            "NURSING.NOTE.CREATE", "NURSING.MAR.READ", "NURSING.MAR.RECORD"]
        for code in permissions:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="nursing-test", name="Nursing Test Facility", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="NUR-001",
            given_name="Synthetic", family_name="Patient")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_care_plan_task_completion_and_escalation_note(self):
        plan = self.client.post("/api/v1/nursing/care-plans/", {
            "patient": str(self.patient.id), "problem_or_need": "Synthetic mobility support",
            "goals": "Patient mobilises safely with assistance.", "interventions": "Assist with transfers and document tolerance."
        }, format="json", **self.headers)
        self.assertEqual(plan.status_code, 201, plan.data)
        task = self.client.post("/api/v1/nursing/tasks/", {
            "care_plan": plan.data["id"], "description": "Synthetic assisted mobilisation"
        }, format="json", **self.headers)
        self.assertEqual(task.status_code, 201, task.data)
        closed = self.client.post(f"/api/v1/nursing/tasks/{task.data['id']}/close/", {
            "status": "COMPLETED", "outcome": "Synthetic task completed and documented."
        }, format="json", **self.headers)
        self.assertEqual(closed.status_code, 200, closed.data)
        self.assertEqual(closed.data["status"], "COMPLETED")
        bad_note = self.client.post("/api/v1/nursing/notes/", {
            "patient": str(self.patient.id), "note_type": "ESCALATION", "note": "Synthetic escalation note",
            "escalation_required": True
        }, format="json", **self.headers)
        self.assertEqual(bad_note.status_code, 400)
        good_note = self.client.post("/api/v1/nursing/notes/", {
            "patient": str(self.patient.id), "note_type": "ESCALATION", "note": "Synthetic escalation note",
            "escalation_required": True, "escalation_details": "Synthetic reason requiring clinician review."
        }, format="json", **self.headers)
        self.assertEqual(good_note.status_code, 201, good_note.data)

    def test_mar_requires_issued_pharmacist_reviewed_prescription(self):
        item = InventoryItem.objects.create(facility=self.facility, sku="NUR-MED-01", name="Synthetic medicine",
            category="MEDICINE", base_unit="tablet", requires_prescription=True)
        order = MedicationOrder.objects.create(facility=self.facility, patient=self.patient,
            prescription_number="RX-NUR-001", prescriber=self.user, status=MedicationOrder.Status.ISSUED,
            allergy_reviewed_by=self.user, allergy_reviewed_at=timezone.now(), allergy_review_notes="Synthetic pharmacist review")
        line = MedicationOrderLine.objects.create(order=order, item=item, dose="1 tablet",
            route="ORAL", frequency="Once daily", quantity_prescribed="5.000")
        record = self.client.post("/api/v1/nursing/medication-administrations/", {
            "order_line": str(line.id), "scheduled_at": timezone.now().isoformat(),
            "status": "GIVEN", "notes": "Synthetic administration record"
        }, format="json", **self.headers)
        self.assertEqual(record.status_code, 201, record.data)
        self.assertEqual(record.data["dose_administered"], "1 tablet")
        self.assertEqual(record.data["route"], "ORAL")
        not_given = self.client.post("/api/v1/nursing/medication-administrations/", {
            "order_line": str(line.id), "scheduled_at": (timezone.now() + timedelta(hours=8)).isoformat(),
            "status": "HELD"
        }, format="json", **self.headers)
        self.assertEqual(not_given.status_code, 400)


from .models import FinancialAccountMapping, Invoice
from .accounting_services import post_source_event

class AutomaticAccountingTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="accounting-automation", password="Strong-Test-Password-42")
        self.facility = Facility.objects.create(code="auto-finance-test", name="Automatic Finance Test", facility_type="CLINIC")
        self.patient = Patient.objects.create(facility=self.facility, medical_record_number="AUTO-001", given_name="Synthetic", family_name="Patient")
        self.role = Role.objects.create(code="AUTO_FINANCE_TEST", name="Automatic finance test")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.receivable = ChartOfAccount.objects.create(facility=self.facility, code="1100", name="Accounts receivable", account_type="ASSET")
        self.revenue = ChartOfAccount.objects.create(facility=self.facility, code="4000", name="Service revenue", account_type="REVENUE")
        self.cash = ChartOfAccount.objects.create(facility=self.facility, code="1000", name="Cash", account_type="ASSET")
        today = timezone.localdate()
        self.period = AccountingPeriod.objects.create(facility=self.facility, name="Current synthetic period", start_date=today.replace(day=1), end_date=(today.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1))

    def test_invoice_event_posts_balanced_journal_once(self):
        mapping = FinancialAccountMapping.objects.create(facility=self.facility, event_type="INVOICE_ISSUED", debit_account=self.receivable, credit_account=self.revenue, updated_by=self.user)
        invoice = Invoice.objects.create(facility=self.facility, patient=self.patient, invoice_number="AUTO-INV-001", status="ISSUED", created_by=self.user)
        result = post_source_event(self.facility, self.user, "INVOICE_ISSUED", invoice, Decimal("125000.00"), timezone.localdate())
        repeated = post_source_event(self.facility, self.user, "INVOICE_ISSUED", invoice, Decimal("125000.00"), timezone.localdate())
        self.assertEqual(result["status"], "POSTED")
        self.assertEqual(repeated["journal_id"], result["journal_id"])
        entry = JournalEntry.objects.get(pk=result["journal_id"])
        self.assertEqual(entry.status, JournalEntry.Status.POSTED)
        self.assertEqual(sum(x.debit_amount for x in entry.lines.all()), Decimal("125000.00"))
        self.assertEqual(sum(x.credit_amount for x in entry.lines.all()), Decimal("125000.00"))
        self.assertEqual(JournalEntry.objects.filter(source_type="INVOICE_ISSUED", source_id=str(invoice.pk)).count(), 1)

    def test_missing_mapping_leaves_explicit_pending_audit_without_journal(self):
        invoice = Invoice.objects.create(facility=self.facility, patient=self.patient, invoice_number="AUTO-INV-002", status="ISSUED", created_by=self.user)
        result = post_source_event(self.facility, self.user, "INVOICE_ISSUED", invoice, Decimal("50000.00"), timezone.localdate())
        self.assertEqual(result["status"], "PENDING_CONFIGURATION")
        self.assertFalse(JournalEntry.objects.filter(source_id=str(invoice.pk)).exists())
        self.assertTrue(AuditEvent.objects.filter(facility=self.facility, action="ACCOUNTING_POSTING_PENDING", resource_id=str(invoice.pk)).exists())


from .models import EmployeeProfile, EmploymentContract, WorkShift, ShiftAssignment, AttendanceRecord, LeaveRequest

class HumanResourcesWorkflowTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="hr-workflow-user", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="HR_WORKFLOW_TEST", name="HR workflow test")
        codes = ["HR.STAFF.READ","HR.STAFF.MANAGE","HR.CONTRACT.READ","HR.CONTRACT.MANAGE","HR.CONTRACT.APPROVE","HR.SHIFT.READ","HR.SHIFT.MANAGE","HR.ATTENDANCE.READ","HR.ATTENDANCE.RECORD","HR.LEAVE.READ","HR.LEAVE.REQUEST","HR.LEAVE.APPROVE"]
        for code in codes:
            perm = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=perm)
        self.facility = Facility.objects.create(code="hr-workflow-test", name="HR Workflow Test", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_employee_contract_approval_and_shift_attendance(self):
        employee = self.client.post("/api/v1/hr/staff/", {
            "employee_number": "EMP-SYN-001", "given_name": "Synthetic", "family_name": "Nurse",
            "designation": "Nurse", "hire_date": timezone.localdate().isoformat()
        }, format="json", **self.headers)
        self.assertEqual(employee.status_code, 201, employee.data)
        contract = self.client.post("/api/v1/hr/contracts/", {
            "employee": employee.data["id"], "contract_number": "CON-SYN-001",
            "start_date": timezone.localdate().isoformat(), "pay_frequency": "MONTHLY", "base_pay": "850000.00", "currency_code": "UGX"
        }, format="json", **self.headers)
        self.assertEqual(contract.status_code, 201, contract.data)
        approved = self.client.post(f"/api/v1/hr/contracts/{contract.data['id']}/approve/", {}, format="json", **self.headers)
        self.assertEqual(approved.status_code, 200, approved.data)
        shift = self.client.post("/api/v1/hr/shifts/", {
            "code": "DAY", "name": "Day shift", "start_time": "08:00:00", "end_time": "17:00:00", "grace_minutes": 10
        }, format="json", **self.headers)
        self.assertEqual(shift.status_code, 201, shift.data)
        assignment = self.client.post("/api/v1/hr/shift-assignments/", {
            "employee": employee.data["id"], "shift": shift.data["id"], "shift_date": timezone.localdate().isoformat()
        }, format="json", **self.headers)
        self.assertEqual(assignment.status_code, 201, assignment.data)
        attendance = self.client.post("/api/v1/hr/attendance/", {
            "employee": employee.data["id"], "assignment": assignment.data["id"], "attendance_date": timezone.localdate().isoformat(),
            "check_in": timezone.now().isoformat(), "status": "PRESENT"
        }, format="json", **self.headers)
        self.assertEqual(attendance.status_code, 201, attendance.data)

    def test_leave_request_requires_decision_and_cannot_be_decided_twice(self):
        employee = EmployeeProfile.objects.create(facility=self.facility, employee_number="EMP-SYN-002", given_name="Synthetic", family_name="Staff", designation="Technician", hire_date=timezone.localdate(), created_by=self.user)
        leave = self.client.post("/api/v1/hr/leave-requests/", {
            "employee": str(employee.id), "leave_type": "ANNUAL", "start_date": timezone.localdate().isoformat(),
            "end_date": (timezone.localdate() + timedelta(days=3)).isoformat(), "reason": "Synthetic annual leave request"
        }, format="json", **self.headers)
        self.assertEqual(leave.status_code, 201, leave.data)
        decision = self.client.post(f"/api/v1/hr/leave-requests/{leave.data['id']}/decision/", {
            "decision": "APPROVED", "review_notes": "Synthetic approval"
        }, format="json", **self.headers)
        self.assertEqual(decision.status_code, 200, decision.data)
        repeated = self.client.post(f"/api/v1/hr/leave-requests/{leave.data['id']}/decision/", {
            "decision": "REJECTED"
        }, format="json", **self.headers)
        self.assertEqual(repeated.status_code, 400)


class DocumentExportTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="export-user", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="EXPORT_TEST", name="Export test role")
        permission = Permission.objects.create(code="EXPORT.PATIENTS", description="Export patient register")
        RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="export-test", name="Export Test Facility", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        Patient.objects.create(facility=self.facility, medical_record_number="EXP-SYN-001", given_name="Synthetic", family_name="Patient", phone="0700000000")
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_patient_register_exports_to_pdf_docx_and_xlsx_with_audit(self):
        expected = {
            "pdf": "application/pdf",
            "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        }
        for fmt, content_type in expected.items():
            export_url = reverse("export-patients")
            response = self.client.get(export_url + f"?format={fmt}", **self.headers)
            self.assertEqual(response.status_code, 200, {"url": export_url, "resolver": resolve(export_url).func.view_class.__name__, "response": response.content[:1000]})
            self.assertEqual(response["Content-Type"], content_type)
            self.assertTrue(len(response.content) > 100)
            self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(AuditEvent.objects.filter(facility=self.facility, action="DATA_EXPORT_GENERATED").count(), 3)

    def test_export_requires_dataset_permission(self):
        export_url = reverse("export-invoices")
        response = self.client.get(export_url + "?format=xlsx", **self.headers)
        self.assertEqual(response.status_code, 403, {"url": export_url, "resolver": resolve(export_url).func.view_class.__name__, "response": response.content[:1000]})


class PayrollWorkflowTests(TestCase):
    def setUp(self):
        from datetime import date
        from .models import EmployeeProfile, EmploymentContract
        self.user = User.objects.create_user(username="payroll-user", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="PAYROLL_TEST", name="Payroll test role")
        codes = ["HR.PAYROLL.RULE.READ","HR.PAYROLL.RULE.MANAGE","HR.PAYROLL.RUN.READ","HR.PAYROLL.RUN.CREATE","HR.PAYROLL.RUN.APPROVE"]
        for code in codes:
            permission = Permission.objects.create(code=code, description=code)
            RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="payroll-test", name="Payroll Test Facility", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.employee = EmployeeProfile.objects.create(facility=self.facility, employee_number="EMP-001", given_name="Synthetic", family_name="Worker", designation="Nurse", hire_date=date(2025,1,1), created_by=self.user)
        EmploymentContract.objects.create(facility=self.facility, employee=self.employee, contract_number="CON-001", start_date=date(2025,1,1), pay_frequency="MONTHLY", base_pay=Decimal("1000000.00"), currency_code="UGX", status="ACTIVE", created_by=self.user)
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID": str(self.facility.id)}

    def test_monthly_payroll_uses_configured_effective_dated_rules_and_requires_approval(self):
        from datetime import date
        from .models import PayrollRule, PayrollRun, PayrollItem
        PayrollRule.objects.create(facility=self.facility, code="STAFF_DEDUCTION", name="Configured employee deduction", rate_percent=5, effective_from=date(2026,1,1), created_by=self.user)
        PayrollRule.objects.create(facility=self.facility, code="EMPLOYER_CONTRIB", name="Configured employer contribution", rate_percent=10, employer_contribution=True, effective_from=date(2026,1,1), created_by=self.user)
        response = self.client.post("/api/v1/hr/payroll/runs/", {"period_start":"2026-01-01","period_end":"2026-01-31"}, format="json", **self.headers)
        self.assertEqual(response.status_code, 201, response.content[:1000])
        run = PayrollRun.objects.get(facility=self.facility, period_start=date(2026,1,1))
        item = PayrollItem.objects.get(payroll_run=run, employee=self.employee)
        self.assertEqual(item.gross_pay, Decimal("1000000.00"))
        self.assertEqual(item.employee_deductions, Decimal("50000.00"))
        self.assertEqual(item.employer_contributions, Decimal("100000.00"))
        self.assertEqual(item.net_pay, Decimal("950000.00"))
        self.assertEqual(run.status, PayrollRun.Status.DRAFT)
        approved = self.client.post(f"/api/v1/hr/payroll/runs/{run.id}/approve/", {}, format="json", **self.headers)
        self.assertEqual(approved.status_code, 200, approved.content[:1000])
        run.refresh_from_db()
        self.assertEqual(run.status, PayrollRun.Status.APPROVED)
        self.assertEqual(AuditEvent.objects.filter(facility=self.facility, action="PAYROLL_RUN_APPROVED").count(), 1)

    def test_payroll_rejects_partial_month_period(self):
        response = self.client.post("/api/v1/hr/payroll/runs/", {"period_start":"2026-01-02","period_end":"2026-01-31"}, format="json", **self.headers)
        self.assertEqual(response.status_code, 400)


class JournalReversalTests(TestCase):
    def setUp(self):
        from datetime import date
        self.user = User.objects.create_user(username="reversal-user", password="Strong-Test-Password-42")
        self.role = Role.objects.create(code="REVERSAL_TEST", name="Reversal test role")
        permission = Permission.objects.create(code="FINANCE.JOURNAL.REVERSE", description="Reverse posted journals")
        RolePermission.objects.create(role=self.role, permission=permission)
        self.facility = Facility.objects.create(code="reversal-test", name="Reversal Test Facility", facility_type="CLINIC")
        Membership.objects.create(facility=self.facility, user=self.user, role=self.role)
        self.period = AccountingPeriod.objects.create(facility=self.facility, name="FY2026", start_date=date(2026,1,1), end_date=date(2026,12,31))
        self.cash = ChartOfAccount.objects.create(facility=self.facility, code="1000", name="Cash", account_type="ASSET")
        self.revenue = ChartOfAccount.objects.create(facility=self.facility, code="4000", name="Revenue", account_type="REVENUE")
        self.entry = JournalEntry.objects.create(facility=self.facility, period=self.period, entry_number="JRN-001", entry_date=date(2026,1,15), description="Synthetic test journal", status="POSTED", created_by=self.user, posted_by=self.user, posted_at=timezone.now())
        JournalLine.objects.create(entry=self.entry, account=self.cash, debit_amount=Decimal("250000.00"), credit_amount=Decimal("0.00"))
        JournalLine.objects.create(entry=self.entry, account=self.revenue, debit_amount=Decimal("0.00"), credit_amount=Decimal("250000.00"))
        self.client = APIClient()
        self.client.force_authenticate(self.user)
        self.headers = {"HTTP_X_FACILITY_ID":str(self.facility.id)}

    def test_posted_journal_reverses_once_with_swapped_lines(self):
        response = self.client.post(f"/api/v1/finance/journals/{self.entry.id}/reverse/", {"reversal_date":"2026-02-01","reason":"Synthetic correction"}, format="json", **self.headers)
        self.assertEqual(response.status_code,201,response.content[:1000])
        self.entry.refresh_from_db()
        self.assertEqual(self.entry.status,JournalEntry.Status.REVERSED)
        reversal = JournalEntry.objects.get(reversal_of=self.entry)
        lines = list(reversal.lines.order_by("account__code"))
        self.assertEqual(sum((x.debit_amount for x in lines),Decimal("0.00")),Decimal("250000.00"))
        self.assertEqual(sum((x.credit_amount for x in lines),Decimal("0.00")),Decimal("250000.00"))
        again = self.client.post(f"/api/v1/finance/journals/{self.entry.id}/reverse/", {"reversal_date":"2026-02-01"}, format="json", **self.headers)
        self.assertEqual(again.status_code,400)
