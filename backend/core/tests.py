from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from .models import User, Facility, Role, Permission, RolePermission, Membership, Patient, AuditEvent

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
