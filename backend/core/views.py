from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Appointment, Facility, Patient, AuditEvent, Encounter, PatientAllergy, ClinicalObservation
from .permissions import FacilityAccess
from .serializers import AppointmentSerializer, FacilitySerializer, PatientSerializer, EncounterSerializer, PatientAllergySerializer, ClinicalObservationSerializer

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
    required_permissions_by_method = {"GET": "PATIENT.READ", "POST": "PATIENT.REGISTER"}
    def get_queryset(self):
        qs = Patient.objects.filter(facility=self.request.facility).order_by("family_name", "given_name")
        q = self.request.query_params.get("q")
        if q:
            qs = qs.filter(Q(medical_record_number__icontains=q) | Q(given_name__icontains=q) |
                           Q(family_name__icontains=q) | Q(phone__icontains=q))
        return qs
    def list(self, request, *args, **kwargs):
        AuditEvent.objects.create(facility=request.facility, actor=request.user,
                                  action="PATIENT_LIST_VIEWED", resource_type="Patient",
                                  metadata={"search_used": bool(request.query_params.get("q"))})
        return super().list(request, *args, **kwargs)
    def perform_create(self, serializer):
        patient = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
                                  action="PATIENT_CREATED", resource_type="Patient", resource_id=str(patient.id))

class PatientDetailView(FacilityScopedView, generics.RetrieveUpdateAPIView):
    serializer_class = PatientSerializer
    http_method_names = ["get", "patch", "head", "options"]
    required_permissions_by_method = {"GET": "PATIENT.READ", "PATCH": "PATIENT.UPDATE"}
    def get_queryset(self):
        return Patient.objects.filter(facility=self.request.facility)
    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        AuditEvent.objects.create(facility=request.facility, actor=request.user,
                                  action="PATIENT_RECORD_VIEWED", resource_type="Patient",
                                  resource_id=str(instance.id))
        serializer = self.get_serializer(instance)
        return Response(serializer.data)
    def perform_update(self, serializer):
        patient = serializer.save()
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
                                  action="PATIENT_UPDATED", resource_type="Patient", resource_id=str(patient.id))

class AppointmentListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = AppointmentSerializer
    required_permissions_by_method = {"GET": "APPOINTMENT.READ", "POST": "APPOINTMENT.CREATE"}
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
                                  action="APPOINTMENT_CREATED", resource_type="Appointment", resource_id=str(appt.id))

class DashboardView(FacilityScopedView, APIView):
    required_permissions_by_method = {"GET": "DASHBOARD.READ"}
    def get(self, request):
        facility = request.facility
        AuditEvent.objects.create(facility=facility, actor=request.user,
                                  action="DASHBOARD_VIEWED", resource_type="Facility",
                                  resource_id=str(facility.id))
        return Response({
            "facility": {"id": str(facility.id), "name": facility.name, "currency": facility.currency_code},
            "patients_total": Patient.objects.filter(facility=facility).count(),
            "appointments": list(Appointment.objects.filter(facility=facility).values("status").annotate(total=Count("id")).order_by("status")),
            "generated_at": timezone.now(),
            "note": "Operational counts only; financial statements are sourced from posted accounting journals."
        })


class EncounterListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = EncounterSerializer
    required_permissions_by_method = {"GET": "CLINICAL.ENCOUNTER.READ", "POST": "CLINICAL.ENCOUNTER.CREATE"}
    def get_queryset(self):
        qs = Encounter.objects.filter(facility=self.request.facility).select_related("patient", "clinician")
        patient_id = self.request.query_params.get("patient")
        return qs.filter(patient_id=patient_id) if patient_id else qs
    def perform_create(self, serializer):
        patient = serializer.validated_data["patient"]
        if patient.facility_id != self.request.facility.id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"patient": "Patient does not belong to this facility."})
        obj = serializer.save(facility=self.request.facility, clinician=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="CLINICAL_ENCOUNTER_CREATED", resource_type="Encounter", resource_id=str(obj.id))


class EncounterDetailView(FacilityScopedView, generics.RetrieveUpdateAPIView):
    serializer_class = EncounterSerializer
    http_method_names = ["get", "patch", "head", "options"]
    required_permissions_by_method = {"GET": "CLINICAL.ENCOUNTER.READ", "PATCH": "CLINICAL.ENCOUNTER.UPDATE"}
    def get_queryset(self):
        return Encounter.objects.filter(facility=self.request.facility).select_related("patient")
    def perform_update(self, serializer):
        from rest_framework.exceptions import ValidationError, PermissionDenied
        if serializer.instance.status != Encounter.Status.OPEN:
            raise ValidationError("Only open encounters can be edited. Signed records require a formal amendment workflow.")
        if serializer.instance.clinician_id != self.request.user.id:
            raise PermissionDenied("Only the assigned clinician may edit this encounter.")
        obj = serializer.save()
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="CLINICAL_ENCOUNTER_UPDATED", resource_type="Encounter", resource_id=str(obj.id))


class SignEncounterView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "CLINICAL.ENCOUNTER.SIGN"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied
        with transaction.atomic():
            obj = Encounter.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not obj:
                raise NotFound()
            if obj.status != Encounter.Status.OPEN:
                raise ValidationError("Only open encounters can be signed.")
            if obj.clinician_id != request.user.id:
                raise PermissionDenied("Only the assigned clinician may sign this encounter.")
            obj.status = Encounter.Status.SIGNED
            obj.signed_by = request.user
            obj.signed_at = timezone.now()
            obj.save(update_fields=["status", "signed_by", "signed_at", "updated_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="CLINICAL_ENCOUNTER_SIGNED", resource_type="Encounter", resource_id=str(obj.id))
        return Response(EncounterSerializer(obj).data)


class PatientAllergyListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = PatientAllergySerializer
    required_permissions_by_method = {"GET": "CLINICAL.ALLERGY.READ", "POST": "CLINICAL.ALLERGY.CREATE"}
    def get_queryset(self):
        qs = PatientAllergy.objects.filter(facility=self.request.facility).select_related("patient")
        patient_id = self.request.query_params.get("patient")
        return qs.filter(patient_id=patient_id) if patient_id else qs
    def perform_create(self, serializer):
        patient = serializer.validated_data["patient"]
        if patient.facility_id != self.request.facility.id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"patient": "Patient does not belong to this facility."})
        obj = serializer.save(facility=self.request.facility, recorded_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="PATIENT_ALLERGY_RECORDED", resource_type="PatientAllergy", resource_id=str(obj.id))


class ClinicalObservationListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = ClinicalObservationSerializer
    required_permissions_by_method = {"GET": "CLINICAL.OBSERVATION.READ", "POST": "CLINICAL.OBSERVATION.CREATE"}
    def get_queryset(self):
        qs = ClinicalObservation.objects.filter(facility=self.request.facility).select_related("patient", "encounter")
        patient_id = self.request.query_params.get("patient")
        return qs.filter(patient_id=patient_id) if patient_id else qs
    def perform_create(self, serializer):
        data = serializer.validated_data
        if data["patient"].facility_id != self.request.facility.id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"patient": "Patient does not belong to this facility."})
        encounter = data.get("encounter")
        if encounter and (encounter.facility_id != self.request.facility.id or encounter.patient_id != data["patient"].id):
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"encounter": "Encounter must belong to this facility and patient."})
        obj = serializer.save(facility=self.request.facility, recorded_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="CLINICAL_OBSERVATION_RECORDED", resource_type="ClinicalObservation", resource_id=str(obj.id))
