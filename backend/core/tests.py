from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from .models import User, Facility, Role, Permission, RolePermission, Membership, Patient, AuditEvent, LabTestDefinition, LabOrder, LabSpecimen, LabResult, ChartOfAccount, AccountingPeriod, JournalEntry, JournalLine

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
