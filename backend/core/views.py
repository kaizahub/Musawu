from django.db.models import Count
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Appointment, Facility, Patient, AuditEvent
from .permissions import FacilityAccess
from .serializers import AppointmentSerializer, FacilitySerializer, PatientSerializer

class MyFacilitiesView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        facilities = Facility.objects.filter(
            memberships__user=request.user, memberships__status="ACTIVE", status="ACTIVE"
        ).distinct()
        return Response(FacilitySerializer(facilities, many=True).data)

class FacilityScopedView:
    permission_classes = [IsAuthenticated, FacilityAccess]

class PatientListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = PatientSerializer
    search_fields = ["medical_record_number", "given_name", "family_name", "phone"]
    def get_queryset(self):
        qs = Patient.objects.filter(facility=self.request.facility).order_by("family_name", "given_name")
        q = self.request.query_params.get("q")
        if q:
            from django.db.models import Q
            qs = qs.filter(Q(medical_record_number__icontains=q) | Q(given_name__icontains=q) |
                           Q(family_name__icontains=q) | Q(phone__icontains=q))
        return qs
    def perform_create(self, serializer):
        patient = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
                                  action="PATIENT_CREATED", resource_type="Patient",
                                  resource_id=str(patient.id))

class PatientDetailView(FacilityScopedView, generics.RetrieveUpdateAPIView):
    serializer_class = PatientSerializer
    http_method_names = ["get", "patch", "head", "options"]
    def get_queryset(self):
        return Patient.objects.filter(facility=self.request.facility)
    def perform_update(self, serializer):
        patient = serializer.save()
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
                                  action="PATIENT_UPDATED", resource_type="Patient",
                                  resource_id=str(patient.id))

class AppointmentListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = AppointmentSerializer
    def get_queryset(self):
        return Appointment.objects.filter(facility=self.request.facility).select_related("patient").order_by("starts_at")
    def perform_create(self, serializer):
        patient = serializer.validated_data["patient"]
        if patient.facility_id != self.request.facility.id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"patient": "Patient does not belong to the selected facility."})
        department = serializer.validated_data.get("department")
        if department and department.facility_id != self.request.facility.id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"department": "Department does not belong to the selected facility."})
        appt = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
                                  action="APPOINTMENT_CREATED", resource_type="Appointment",
                                  resource_id=str(appt.id))

class DashboardView(FacilityScopedView, APIView):
    def get(self, request):
        facility = request.facility
        return Response({
            "facility": {"id": str(facility.id), "name": facility.name, "currency": facility.currency_code},
            "patients_total": Patient.objects.filter(facility=facility).count(),
            "appointments": Appointment.objects.filter(facility=facility).values("status").annotate(total=Count("id")).order_by("status"),
            "generated_at": __import__("django.utils.timezone", fromlist=["now"]).now(),
            "note": "Operational counts only; financial statements are sourced from posted accounting journals."
        })
