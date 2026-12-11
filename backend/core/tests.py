from datetime import timedelta
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from .models import User, Facility, Role, Permission, RolePermission, Membership, Patient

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
