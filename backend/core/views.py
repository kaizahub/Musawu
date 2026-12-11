from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Appointment, Facility, Patient, AuditEvent, Encounter, PatientAllergy, ClinicalObservation, LabTestDefinition, LabOrder, LabOrderTest, LabSpecimen, LabResult
from .permissions import FacilityAccess
from .serializers import AppointmentSerializer, FacilitySerializer, PatientSerializer, EncounterSerializer, PatientAllergySerializer, ClinicalObservationSerializer, LabTestDefinitionSerializer, LabOrderSerializer, LabSpecimenSerializer, LabResultSerializer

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


class LabTestDefinitionListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = LabTestDefinitionSerializer
    required_permissions_by_method = {"GET": "LAB.CATALOG.READ", "POST": "LAB.CATALOG.MANAGE"}
    def get_queryset(self):
        qs = LabTestDefinition.objects.filter(facility=self.request.facility).order_by("name")
        active = self.request.query_params.get("active")
        return qs.filter(active=active.lower() == "true") if active and active.lower() in {"true", "false"} else qs
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="LAB_TEST_DEFINITION_CREATED", resource_type="LabTestDefinition", resource_id=str(obj.id))


class LabOrderListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = LabOrderSerializer
    required_permissions_by_method = {"GET": "LAB.ORDER.READ", "POST": "LAB.ORDER.CREATE"}
    def get_queryset(self):
        qs = LabOrder.objects.filter(facility=self.request.facility).select_related("patient").prefetch_related("tests__test_definition").order_by("-ordered_at")
        patient_id = self.request.query_params.get("patient")
        status = self.request.query_params.get("status")
        if patient_id: qs = qs.filter(patient_id=patient_id)
        if status: qs = qs.filter(status=status)
        return qs
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility, ordered_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="LAB_ORDER_CREATED", resource_type="LabOrder", resource_id=str(obj.id))


class LabSpecimenListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = LabSpecimenSerializer
    required_permissions_by_method = {"GET": "LAB.SPECIMEN.READ", "POST": "LAB.SPECIMEN.COLLECT"}
    def get_queryset(self):
        return LabSpecimen.objects.filter(facility=self.request.facility).select_related("order", "order__patient").order_by("-collected_at")
    def perform_create(self, serializer):
        from rest_framework.exceptions import ValidationError
        order = serializer.validated_data["order"]
        if order.facility_id != self.request.facility.id or order.status in {LabOrder.Status.CANCELLED, LabOrder.Status.VERIFIED}:
            raise ValidationError({"order": "Order is unavailable for specimen collection."})
        specimen_type = serializer.validated_data["specimen_type"]
        if not order.tests.filter(test_definition__specimen_type=specimen_type, status=LabOrderTest.Status.ORDERED).exists():
            raise ValidationError({"specimen_type": "This specimen type is not required by any outstanding test in the order."})
        obj = serializer.save(facility=self.request.facility, collected_by=self.request.user)
        order.tests.filter(test_definition__specimen_type=obj.specimen_type).update(status=LabOrderTest.Status.COLLECTED)
        remaining = order.tests.exclude(status=LabOrderTest.Status.CANCELLED).exclude(status=LabOrderTest.Status.COLLECTED).count()
        order.status = LabOrder.Status.PART_COLLECTED if remaining else LabOrder.Status.COLLECTED
        order.save(update_fields=["status"])
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="LAB_SPECIMEN_COLLECTED", resource_type="LabSpecimen", resource_id=str(obj.id))


class ReceiveLabSpecimenView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "LAB.SPECIMEN.RECEIVE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            specimen = LabSpecimen.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not specimen: raise NotFound()
            if specimen.status != LabSpecimen.Status.COLLECTED:
                raise ValidationError("Only collected specimens can be received.")
            specimen.status = LabSpecimen.Status.RECEIVED
            specimen.received_by = request.user
            specimen.received_at = timezone.now()
            specimen.save(update_fields=["status", "received_by", "received_at"])
            specimen.order.tests.filter(test_definition__specimen_type=specimen.specimen_type, status=LabOrderTest.Status.COLLECTED).update(status=LabOrderTest.Status.IN_PROCESS)
            specimen.order.status = LabOrder.Status.IN_PROCESS
            specimen.order.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="LAB_SPECIMEN_RECEIVED", resource_type="LabSpecimen", resource_id=str(specimen.id))
        return Response(LabSpecimenSerializer(specimen).data)


class LabResultListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = LabResultSerializer
    required_permissions_by_method = {"GET": "LAB.RESULT.READ", "POST": "LAB.RESULT.ENTER"}
    def get_queryset(self):
        return LabResult.objects.filter(facility=self.request.facility).select_related("order_test__test_definition", "specimen").order_by("-entered_at")
    def perform_create(self, serializer):
        from rest_framework.exceptions import ValidationError
        test = serializer.validated_data["order_test"]
        specimen = serializer.validated_data.get("specimen")
        if test.order.facility_id != self.request.facility.id or test.status in {LabOrderTest.Status.CANCELLED, LabOrderTest.Status.VERIFIED}:
            raise ValidationError({"order_test": "Test is not available for result entry."})
        if specimen and (specimen.facility_id != self.request.facility.id or specimen.order_id != test.order_id or specimen.status != LabSpecimen.Status.RECEIVED or specimen.specimen_type != test.test_definition.specimen_type):
            raise ValidationError({"specimen": "A received specimen of the required type from this order is required."})
        obj = serializer.save(facility=self.request.facility, entered_by=self.request.user)
        test.status = LabOrderTest.Status.RESULTED
        test.save(update_fields=["status"])
        test.order.status = LabOrder.Status.PART_VERIFIED
        test.order.save(update_fields=["status"])
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="LAB_RESULT_ENTERED", resource_type="LabResult", resource_id=str(obj.id))


class VerifyLabResultView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "LAB.RESULT.VERIFY"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied
        with transaction.atomic():
            result = LabResult.objects.select_for_update().select_related("order_test__order").filter(facility=request.facility, pk=pk).first()
            if not result: raise NotFound()
            if result.status != LabResult.Status.ENTERED:
                raise ValidationError("Only entered results can be verified.")
            if result.entered_by_id == request.user.id:
                raise PermissionDenied("A different authorised laboratory professional must verify this result.")
            result.status = LabResult.Status.VERIFIED
            result.verified_by = request.user
            result.verified_at = timezone.now()
            result.save(update_fields=["status", "verified_by", "verified_at"])
            test = result.order_test
            test.status = LabOrderTest.Status.VERIFIED
            test.save(update_fields=["status"])
            order = test.order
            if not order.tests.exclude(status__in=[LabOrderTest.Status.VERIFIED, LabOrderTest.Status.CANCELLED]).exists():
                order.status = LabOrder.Status.VERIFIED
            else:
                order.status = LabOrder.Status.PART_VERIFIED
            order.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="LAB_RESULT_VERIFIED", resource_type="LabResult", resource_id=str(result.id))
        return Response(LabResultSerializer(result).data)
