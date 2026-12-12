from .accounting_services import post_source_event
from .document_exports import render_export
from decimal import Decimal
from datetime import date
from django.http import HttpResponse
from django.db import transaction
from django.db import connection
from rest_framework.permissions import AllowAny
from django.db.models import Count, Q, Sum, F
from django.utils import timezone
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Appointment, Facility, Membership, Patient, AuditEvent, Encounter, PatientAllergy, ClinicalObservation, LabTestDefinition, LabOrder, LabOrderTest, LabSpecimen, LabResult, ChartOfAccount, AccountingPeriod, JournalEntry, JournalLine, FinancialAccountMapping, Invoice, InvoiceLine, PatientPayment, PaymentRefund, RolePermission, InventoryItem, StockLocation, StockBatch, StockMovement, MedicationOrder, MedicationOrderLine, MedicationDispense, InsuranceProvider, InsurancePolicy, InsuranceClaim, InsuranceClaimSettlement, Supplier, PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine, NursingCarePlan, NursingCareTask, NursingNote, MedicationAdministration, EmployeeProfile, EmploymentContract, WorkShift, ShiftAssignment, AttendanceRecord, LeaveRequest, PayrollRule, PayrollRun, PayrollItem, PayrollDeductionLine
from .permissions import FacilityAccess
from .serializers import AppointmentSerializer, FacilitySerializer, PatientSerializer, EncounterSerializer, PatientAllergySerializer, ClinicalObservationSerializer, LabTestDefinitionSerializer, LabOrderSerializer, LabSpecimenSerializer, LabResultSerializer, ChartOfAccountSerializer, AccountingPeriodSerializer, JournalEntrySerializer, FinancialAccountMappingSerializer, InventoryItemSerializer, StockLocationSerializer, StockReceiptSerializer, StockIssueSerializer, StockTransferSerializer, MedicationOrderSerializer, MedicationDispenseSerializer, InsuranceProviderSerializer, InsurancePolicySerializer, InsuranceClaimSerializer, InsuranceClaimSettlementSerializer, SupplierSerializer, PurchaseOrderSerializer, GoodsReceiptCreateSerializer, GoodsReceiptSerializer, NursingCarePlanSerializer, NursingCareTaskSerializer, NursingNoteSerializer, MedicationAdministrationSerializer, EmployeeProfileSerializer, EmploymentContractSerializer, WorkShiftSerializer, ShiftAssignmentSerializer, AttendanceRecordSerializer, LeaveRequestSerializer, PayrollRuleSerializer, PayrollRunSerializer

class HealthCheckView(APIView):
    """Minimal readiness probe; never returns infrastructure secrets."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        from django.db import DatabaseError
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
                cursor.fetchone()
        except DatabaseError:
            return Response({"status": "unavailable", "database": "unavailable"}, status=503)
        return Response({"status": "ok", "database": "ok"})


class MyFacilitiesView(APIView):
    permission_classes = [IsAuthenticated]
    def get(self, request):
        facilities = Facility.objects.filter(
            memberships__user=request.user, memberships__status="ACTIVE", status="ACTIVE"
        ).distinct()
        return Response(FacilitySerializer(facilities, many=True).data)

class FacilityScopedView:
    permission_classes = [IsAuthenticated, FacilityAccess]


class FacilityDocumentExportView(APIView):
    """Generate a permission-checked facility report in PDF, DOCX or XLSX."""
    permission_classes = [IsAuthenticated]
    dataset = None
    def get(self, request, *args, **kwargs):
        dataset = kwargs.get("dataset") or self.dataset
        from rest_framework.exceptions import PermissionDenied, ValidationError
        import uuid
        try:
            facility_id = uuid.UUID(request.headers.get("X-Facility-ID", ""))
        except (ValueError, TypeError, AttributeError):
            raise PermissionDenied("Select an active facility membership.")
        membership = Membership.objects.filter(facility_id=facility_id, user=request.user, status="ACTIVE", facility__status="ACTIVE").select_related("facility", "role").first()
        if not membership:
            raise PermissionDenied("Select an active facility membership.")
        request.facility, request.membership = membership.facility, membership
        permission = {"patients": "EXPORT.PATIENTS", "invoices": "EXPORT.FINANCE", "staff": "EXPORT.HR"}.get(dataset)
        if not permission or not RolePermission.objects.filter(role=request.membership.role, permission__code=permission).exists():
            raise PermissionDenied("You do not have permission to export this dataset.")
        fmt = request.query_params.get("format", "xlsx").lower()
        if fmt not in {"pdf", "docx", "xlsx"}:
            raise ValidationError({"format": "Choose pdf, docx or xlsx."})
        if dataset == "patients":
            records = list(Patient.objects.filter(facility=request.facility).order_by("medical_record_number").values_list("medical_record_number", "given_name", "family_name", "sex_at_registration", "phone", "status", "created_at")[:10000])
            headers = ["MRN", "Given name", "Family name", "Sex", "Phone", "Status", "Registered"]
            rows = [[str(x) if i == 6 else x for i, x in enumerate(row)] for row in records]
            title = "Patient register"
        elif dataset == "invoices":
            records = Invoice.objects.filter(facility=request.facility).select_related("patient").prefetch_related("lines", "payments__refunds").order_by("-created_at")[:10000]
            headers = ["Invoice", "Patient", "Status", "Total", "Paid", "Balance", "Created"]
            rows = []
            for inv in records:
                total = sum((line.line_total for line in inv.lines.all()), Decimal("0.00"))
                paid = sum((pay.amount - sum((ref.amount for ref in pay.refunds.all()), Decimal("0.00")) for pay in inv.payments.all()), Decimal("0.00"))
                rows.append([inv.invoice_number, f"{inv.patient.given_name} {inv.patient.family_name}", inv.status, str(total), str(paid), str(total-paid), inv.created_at.isoformat()])
            title = "Invoice register"
        else:
            records = EmployeeProfile.objects.filter(facility=request.facility).select_related("department").order_by("employee_number")[:10000]
            headers = ["Employee number", "Given name", "Family name", "Designation", "Department", "Status", "Hire date"]
            rows = [[x.employee_number, x.given_name, x.family_name, x.designation, x.department.name if x.department else "", x.employment_status, x.hire_date.isoformat()] for x in records]
            title = "Staff directory"
        content, content_type, extension = render_export(title, headers, rows, fmt)
        filename = f"{request.facility.code}-{dataset}.{extension}"
        AuditEvent.objects.create(facility=request.facility, actor=request.user, action="DATA_EXPORT_GENERATED", resource_type="Export", resource_id=dataset, metadata={"format": fmt, "record_count": len(rows)})
        response = HttpResponse(content, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response


class PatientRegisterExportView(FacilityDocumentExportView):
    dataset = "patients"


class InvoiceRegisterExportView(FacilityDocumentExportView):
    dataset = "invoices"


class StaffDirectoryExportView(FacilityDocumentExportView):
    dataset = "staff"



from rest_framework.decorators import api_view, permission_classes

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def export_patients(request):
    return FacilityDocumentExportView().get(request, dataset="patients")

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def export_invoices(request):
    return FacilityDocumentExportView().get(request, dataset="invoices")

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def export_staff(request):
    return FacilityDocumentExportView().get(request, dataset="staff")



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


class AppointmentStatusView(FacilityScopedView, APIView):
    """Change an appointment's workflow status with facility scoping and audit."""
    required_permissions_by_method = {"POST": "APPOINTMENT.UPDATE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        allowed = {value for value, label in Appointment.Status.choices}
        status = str(request.data.get("status", "")).upper()
        if status not in allowed:
            raise ValidationError({"status": f"Choose one of: {', '.join(sorted(allowed))}."})
        with transaction.atomic():
            appointment = Appointment.objects.select_for_update().filter(
                facility=request.facility, pk=pk
            ).first()
            if not appointment:
                raise NotFound()
            previous = appointment.status
            appointment.status = status
            appointment.save(update_fields=["status"])
            AuditEvent.objects.create(
                facility=request.facility, actor=request.user,
                action="APPOINTMENT_STATUS_CHANGED", resource_type="Appointment",
                resource_id=str(appointment.id),
                metadata={"from": previous, "to": status},
            )
        return Response(AppointmentSerializer(appointment).data)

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


class ChartOfAccountListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = ChartOfAccountSerializer
    required_permissions_by_method = {"GET": "FINANCE.ACCOUNT.READ", "POST": "FINANCE.ACCOUNT.MANAGE"}
    def get_queryset(self):
        return ChartOfAccount.objects.filter(facility=self.request.facility).select_related("parent").order_by("code")
    def perform_create(self, serializer):
        account = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="ACCOUNT_CREATED", resource_type="ChartOfAccount", resource_id=str(account.id))


class AccountingPeriodListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = AccountingPeriodSerializer
    required_permissions_by_method = {"GET": "FINANCE.PERIOD.READ", "POST": "FINANCE.PERIOD.MANAGE"}
    def get_queryset(self):
        return AccountingPeriod.objects.filter(facility=self.request.facility).order_by("-start_date")
    def perform_create(self, serializer):
        period = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="ACCOUNTING_PERIOD_CREATED", resource_type="AccountingPeriod", resource_id=str(period.id))


class JournalEntryListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = JournalEntrySerializer
    required_permissions_by_method = {"GET": "FINANCE.JOURNAL.READ", "POST": "FINANCE.JOURNAL.CREATE"}
    def get_queryset(self):
        qs = JournalEntry.objects.filter(facility=self.request.facility).prefetch_related("lines__account").order_by("-entry_date", "-created_at")
        status = self.request.query_params.get("status")
        period_id = self.request.query_params.get("period")
        if status: qs = qs.filter(status=status)
        if period_id: qs = qs.filter(period_id=period_id)
        return qs
    def perform_create(self, serializer):
        entry = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="JOURNAL_DRAFT_CREATED", resource_type="JournalEntry", resource_id=str(entry.id))


class PostJournalEntryView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "FINANCE.JOURNAL.POST"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            entry = JournalEntry.objects.select_for_update().select_related("period").filter(facility=request.facility, pk=pk).first()
            if not entry: raise NotFound()
            if entry.status != JournalEntry.Status.DRAFT:
                raise ValidationError("Only draft journal entries can be posted.")
            period = AccountingPeriod.objects.select_for_update().get(pk=entry.period_id, facility=request.facility)
            if period.status != AccountingPeriod.Status.OPEN:
                raise ValidationError("The accounting period is closed.")
            if not (period.start_date <= entry.entry_date <= period.end_date):
                raise ValidationError("Journal date is outside the accounting period.")
            lines = list(entry.lines.select_related("account"))
            if len(lines) < 2:
                raise ValidationError("A journal must contain at least two lines.")
            if any(line.account.facility_id != request.facility.id or not line.account.active or not line.account.allow_posting for line in lines):
                raise ValidationError("Every journal line must use an active posting account belonging to this facility.")
            debits = sum((line.debit_amount for line in lines), Decimal("0.00"))
            credits = sum((line.credit_amount for line in lines), Decimal("0.00"))
            if debits <= 0 or debits != credits:
                raise ValidationError({"journal": "The journal must balance: total debits must equal total credits and be greater than zero."})
            now = timezone.now()
            JournalEntry.objects.filter(pk=entry.pk).update(status=JournalEntry.Status.POSTED, posted_by=request.user, posted_at=now)
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="JOURNAL_POSTED", resource_type="JournalEntry", resource_id=str(entry.id), metadata={"debits": str(debits), "credits": str(credits)})
            entry.refresh_from_db()
        return Response(JournalEntrySerializer(entry).data)



class FinancialAccountMappingListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = FinancialAccountMappingSerializer
    required_permissions_by_method = {"GET": "FINANCE.MAPPING.READ", "POST": "FINANCE.MAPPING.MANAGE"}
    def get_queryset(self):
        return FinancialAccountMapping.objects.filter(facility=self.request.facility).select_related("debit_account", "credit_account").order_by("event_type")
    def perform_create(self, serializer):
        mapping = serializer.save(facility=self.request.facility, updated_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="FINANCIAL_ACCOUNT_MAPPING_CREATED", resource_type="FinancialAccountMapping", resource_id=str(mapping.id), metadata={"event_type": mapping.event_type})


class TrialBalanceView(FacilityScopedView, APIView):
    required_permissions_by_method = {"GET": "FINANCE.REPORT.READ"}
    def get(self, request):
        from django.utils.dateparse import parse_date
        start = parse_date(request.query_params.get("from", ""))
        end = parse_date(request.query_params.get("to", ""))
        if not start or not end or end < start:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"date_range": "Provide valid from and to dates, with to on or after from."})
        lines = JournalLine.objects.filter(entry__facility=request.facility, entry__status=JournalEntry.Status.POSTED, entry__entry_date__range=(start, end)).select_related("account")
        totals = {}
        for line in lines:
            row = totals.setdefault(str(line.account_id), {"account_code": line.account.code, "account_name": line.account.name, "account_type": line.account.account_type, "debit": Decimal("0.00"), "credit": Decimal("0.00")})
            row["debit"] += line.debit_amount
            row["credit"] += line.credit_amount
        rows = [{**v, "debit": str(v["debit"]), "credit": str(v["credit"]), "net_debit": str(v["debit"] - v["credit"])} for v in sorted(totals.values(), key=lambda x:x["account_code"])]
        total_debits = sum((v["debit"] for v in totals.values()), Decimal("0.00"))
        total_credits = sum((v["credit"] for v in totals.values()), Decimal("0.00"))
        AuditEvent.objects.create(facility=request.facility, actor=request.user, action="TRIAL_BALANCE_GENERATED", resource_type="FinancialReport", metadata={"from": start.isoformat(), "to": end.isoformat()})
        return Response({"from": start, "to": end, "currency": request.facility.currency_code, "rows": rows, "total_debits": str(total_debits), "total_credits": str(total_credits), "balanced": total_debits == total_credits})


class IncomeStatementView(FacilityScopedView, APIView):
    required_permissions_by_method = {"GET": "FINANCE.REPORT.READ"}
    def get(self, request):
        from django.utils.dateparse import parse_date
        start = parse_date(request.query_params.get("from", ""))
        end = parse_date(request.query_params.get("to", ""))
        if not start or not end or end < start:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"date_range": "Provide valid from and to dates, with to on or after from."})
        lines = JournalLine.objects.filter(entry__facility=request.facility, entry__status=JournalEntry.Status.POSTED, entry__entry_date__range=(start, end), account__account_type__in=[ChartOfAccount.AccountType.REVENUE, ChartOfAccount.AccountType.EXPENSE]).select_related("account")
        totals = {}
        for line in lines:
            row = totals.setdefault(str(line.account_id), {"account_code": line.account.code, "account_name": line.account.name, "account_type": line.account.account_type, "debit": Decimal("0.00"), "credit": Decimal("0.00")})
            row["debit"] += line.debit_amount
            row["credit"] += line.credit_amount
        revenue = sum((v["credit"] - v["debit"] for v in totals.values() if v["account_type"] == "REVENUE"), Decimal("0.00"))
        expenses = sum((v["debit"] - v["credit"] for v in totals.values() if v["account_type"] == "EXPENSE"), Decimal("0.00"))
        rows = [{**v, "debit": str(v["debit"]), "credit": str(v["credit"])} for v in sorted(totals.values(), key=lambda x:x["account_code"])]
        AuditEvent.objects.create(facility=request.facility, actor=request.user, action="INCOME_STATEMENT_GENERATED", resource_type="FinancialReport", metadata={"from": start.isoformat(), "to": end.isoformat()})
        return Response({"from": start, "to": end, "currency": request.facility.currency_code, "revenue": str(revenue), "expenses": str(expenses), "net_surplus_or_deficit": str(revenue-expenses), "rows": rows})


class CloseAccountingPeriodView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "FINANCE.PERIOD.CLOSE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            period = AccountingPeriod.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not period: raise NotFound()
            if period.status != AccountingPeriod.Status.OPEN:
                raise ValidationError("Only open accounting periods can be closed.")
            if JournalEntry.objects.filter(facility=request.facility, period=period, status=JournalEntry.Status.DRAFT).exists():
                raise ValidationError("Resolve or cancel every draft journal before closing this period.")
            period.status = AccountingPeriod.Status.CLOSED
            period.closed_by = request.user
            period.closed_at = timezone.now()
            period.save(update_fields=["status", "closed_by", "closed_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="ACCOUNTING_PERIOD_CLOSED", resource_type="AccountingPeriod", resource_id=str(period.id))
        return Response(AccountingPeriodSerializer(period).data)


class BalanceSheetView(FacilityScopedView, APIView):
    required_permissions_by_method = {"GET": "FINANCE.REPORT.READ"}
    def get(self, request):
        from django.utils.dateparse import parse_date
        as_of = parse_date(request.query_params.get("as_of", ""))
        if not as_of:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"as_of": "Provide a valid as_of date in YYYY-MM-DD format."})
        lines = JournalLine.objects.filter(entry__facility=request.facility, entry__status=JournalEntry.Status.POSTED, entry__entry_date__lte=as_of, account__account_type__in=[ChartOfAccount.AccountType.ASSET, ChartOfAccount.AccountType.LIABILITY, ChartOfAccount.AccountType.EQUITY]).select_related("account")
        balances = {}
        for line in lines:
            row = balances.setdefault(str(line.account_id), {"account_code": line.account.code, "account_name": line.account.name, "account_type": line.account.account_type, "debit": Decimal("0.00"), "credit": Decimal("0.00")})
            row["debit"] += line.debit_amount
            row["credit"] += line.credit_amount
        assets = sum((v["debit"] - v["credit"] for v in balances.values() if v["account_type"] == "ASSET"), Decimal("0.00"))
        liabilities = sum((v["credit"] - v["debit"] for v in balances.values() if v["account_type"] == "LIABILITY"), Decimal("0.00"))
        equity = sum((v["credit"] - v["debit"] for v in balances.values() if v["account_type"] == "EQUITY"), Decimal("0.00"))
        performance = JournalLine.objects.filter(entry__facility=request.facility, entry__status=JournalEntry.Status.POSTED, entry__entry_date__lte=as_of, account__account_type__in=[ChartOfAccount.AccountType.REVENUE, ChartOfAccount.AccountType.EXPENSE])
        current_earnings = Decimal("0.00")
        for line in performance.select_related("account"):
            if line.account.account_type == ChartOfAccount.AccountType.REVENUE:
                current_earnings += line.credit_amount - line.debit_amount
            else:
                current_earnings -= line.debit_amount - line.credit_amount
        total_equity_and_liabilities = liabilities + equity + current_earnings
        AuditEvent.objects.create(facility=request.facility, actor=request.user, action="BALANCE_SHEET_GENERATED", resource_type="FinancialReport", metadata={"as_of": as_of.isoformat()})
        rows = [{**v, "debit": str(v["debit"]), "credit": str(v["credit"])} for v in sorted(balances.values(), key=lambda x:x["account_code"])]
        return Response({"as_of": as_of, "currency": request.facility.currency_code, "total_assets": str(assets), "total_liabilities": str(liabilities), "equity_before_current_earnings": str(equity), "current_earnings": str(current_earnings), "total_equity_and_liabilities": str(total_equity_and_liabilities), "balanced": assets == total_equity_and_liabilities, "rows": rows})


class InventoryItemListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = InventoryItemSerializer
    required_permissions_by_method = {"GET": "INVENTORY.ITEM.READ", "POST": "INVENTORY.ITEM.MANAGE"}
    def get_queryset(self):
        return InventoryItem.objects.filter(facility=self.request.facility).order_by("name")
    def perform_create(self, serializer):
        item = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="INVENTORY_ITEM_CREATED", resource_type="InventoryItem", resource_id=str(item.id))


class StockLocationListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = StockLocationSerializer
    required_permissions_by_method = {"GET": "INVENTORY.LOCATION.READ", "POST": "INVENTORY.LOCATION.MANAGE"}
    def get_queryset(self):
        return StockLocation.objects.filter(facility=self.request.facility).order_by("name")
    def perform_create(self, serializer):
        location = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="STOCK_LOCATION_CREATED", resource_type="StockLocation", resource_id=str(location.id))


class StockReceiptView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "INVENTORY.STOCK.RECEIVE"}
    def post(self, request):
        from rest_framework.exceptions import ValidationError
        serializer = StockReceiptSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            item = InventoryItem.objects.select_for_update().filter(facility=request.facility, pk=data["item"], active=True).first()
            location = StockLocation.objects.filter(facility=request.facility, pk=data["location"], active=True).first()
            if not item or not location:
                raise ValidationError("Select an active inventory item and stock location belonging to this facility.")
            batch, created = StockBatch.objects.get_or_create(
                facility=request.facility, item=item, batch_number=data["batch_number"],
                defaults={"expiry_date": data.get("expiry_date"), "unit_cost": data["unit_cost"]},
            )
            if not created and (batch.expiry_date != data.get("expiry_date") or batch.unit_cost != data["unit_cost"]):
                raise ValidationError("An existing batch number cannot be reused with different expiry or unit cost details.")
            movement = StockMovement.objects.create(facility=request.facility, item=item, batch=batch,
                location=location, direction=StockMovement.Direction.IN, movement_type=StockMovement.MovementType.RECEIPT,
                quantity=data["quantity"], unit_cost=data["unit_cost"], reason=data.get("reason", ""),
                reference_type="GOODS_RECEIPT", created_by=request.user)
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="STOCK_RECEIVED", resource_type="StockMovement", resource_id=str(movement.id), metadata={"batch": batch.batch_number, "quantity": str(movement.quantity)})
        return Response({"movement_id": str(movement.id), "batch_id": str(batch.id), "item": item.name, "quantity_received": str(movement.quantity)}, status=201)


class StockIssueView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "INVENTORY.STOCK.ISSUE"}
    def post(self, request):
        from rest_framework.exceptions import ValidationError
        serializer = StockIssueSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            batch = StockBatch.objects.select_for_update().filter(facility=request.facility, pk=data["batch"], active=True).select_related("item").first()
            location = StockLocation.objects.filter(facility=request.facility, pk=data["location"], active=True).first()
            if not batch or not location:
                raise ValidationError("Select an active batch and location belonging to this facility.")
            if not batch.item.active:
                raise ValidationError("Inactive inventory items cannot be issued.")
            if batch.expiry_date and batch.expiry_date < timezone.localdate():
                raise ValidationError("Expired stock cannot be issued. Quarantine or write it off under an authorised process.")
            totals = StockMovement.objects.filter(batch=batch, location=location).aggregate(
                incoming=Sum("quantity", filter=Q(direction=StockMovement.Direction.IN)),
                outgoing=Sum("quantity", filter=Q(direction=StockMovement.Direction.OUT)))
            available = (totals["incoming"] or Decimal("0")) - (totals["outgoing"] or Decimal("0"))
            if data["quantity"] > available:
                raise ValidationError({"quantity": f"Insufficient stock. Available quantity: {available}."})
            movement = StockMovement.objects.create(facility=request.facility, item=batch.item, batch=batch,
                location=location, direction=StockMovement.Direction.OUT, movement_type=StockMovement.MovementType.ISSUE,
                quantity=data["quantity"], unit_cost=batch.unit_cost, reference_type=data.get("reference_type", ""),
                reference_id=data.get("reference_id", ""), reason=data.get("reason", ""), created_by=request.user)
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="STOCK_ISSUED", resource_type="StockMovement", resource_id=str(movement.id), metadata={"batch": batch.batch_number, "quantity": str(movement.quantity)})
        return Response({"movement_id": str(movement.id), "quantity_issued": str(movement.quantity), "remaining_quantity": str((available-data["quantity"]).quantize(Decimal("0.001")))})


class StockTransferView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "INVENTORY.STOCK.TRANSFER"}
    def post(self, request):
        from rest_framework.exceptions import ValidationError
        serializer = StockTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            batch = StockBatch.objects.select_for_update().filter(facility=request.facility, pk=data["batch"], active=True).select_related("item").first()
            source = StockLocation.objects.filter(facility=request.facility, pk=data["from_location"], active=True).first()
            destination = StockLocation.objects.filter(facility=request.facility, pk=data["to_location"], active=True).first()
            if not batch or not source or not destination:
                raise ValidationError("Batch and both locations must belong to this facility and be active.")
            totals = StockMovement.objects.filter(batch=batch, location=source).aggregate(
                incoming=Sum("quantity", filter=Q(direction=StockMovement.Direction.IN)),
                outgoing=Sum("quantity", filter=Q(direction=StockMovement.Direction.OUT)))
            available = (totals["incoming"] or Decimal("0")) - (totals["outgoing"] or Decimal("0"))
            if data["quantity"] > available:
                raise ValidationError({"quantity": f"Insufficient stock at source. Available quantity: {available}."})
            common = {"facility": request.facility, "item": batch.item, "batch": batch,
                "quantity": data["quantity"], "unit_cost": batch.unit_cost, "reference_type": "STOCK_TRANSFER",
                "reference_id": "", "reason": data.get("reason", ""), "created_by": request.user}
            outgoing = StockMovement.objects.create(location=source, direction=StockMovement.Direction.OUT,
                movement_type=StockMovement.MovementType.TRANSFER_OUT, **common)
            incoming = StockMovement.objects.create(location=destination, direction=StockMovement.Direction.IN,
                movement_type=StockMovement.MovementType.TRANSFER_IN, **common)
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="STOCK_TRANSFERRED", resource_type="StockMovement", resource_id=str(outgoing.id), metadata={"incoming_movement": str(incoming.id), "quantity": str(data["quantity"])})
        return Response({"outgoing_movement_id": str(outgoing.id), "incoming_movement_id": str(incoming.id), "quantity_transferred": str(data["quantity"])})


class StockBalanceView(FacilityScopedView, APIView):
    required_permissions_by_method = {"GET": "INVENTORY.STOCK.READ"}
    def get(self, request):
        batches = StockBatch.objects.filter(facility=request.facility, active=True).select_related("item").order_by("item__name", "expiry_date")
        location_id = request.query_params.get("location")
        if location_id:
            batches = batches.filter(movements__location_id=location_id).distinct()
        movements = StockMovement.objects.filter(facility=request.facility)
        if location_id:
            movements = movements.filter(location_id=location_id)
        grouped = movements.values("batch_id", "location_id", "direction").annotate(total=Sum("quantity"))
        quantities = {}
        for row in grouped:
            key = (str(row["batch_id"]), str(row["location_id"]))
            quantities.setdefault(key, Decimal("0"))
            quantities[key] += row["total"] if row["direction"] == StockMovement.Direction.IN else -row["total"]
        locations = StockLocation.objects.filter(facility=request.facility, active=True)
        if location_id:
            locations = locations.filter(pk=location_id)
        rows, item_totals = [], {}
        for batch in batches:
            for location in locations:
                quantity = quantities.get((str(batch.id), str(location.id)), Decimal("0"))
                if quantity <= 0:
                    continue
                rows.append({"item_id": str(batch.item_id), "item": batch.item.name, "sku": batch.item.sku,
                    "batch_id": str(batch.id), "batch_number": batch.batch_number, "expiry_date": batch.expiry_date,
                    "location_id": str(location.id), "location": location.name, "quantity": str(quantity.quantize(Decimal("0.001"))),
                    "unit": batch.item.base_unit, "unit_cost": str(batch.unit_cost), "stock_value": str((quantity*batch.unit_cost).quantize(Decimal("0.01"))), "expired": bool(batch.expiry_date and batch.expiry_date < timezone.localdate())})
                item_totals[str(batch.item_id)] = item_totals.get(str(batch.item_id), Decimal("0")) + quantity
        for row in rows:
            row["reorder_alert"] = item_totals[row["item_id"]] <= next(b.item.reorder_level for b in batches if str(b.item_id) == row["item_id"])
        AuditEvent.objects.create(facility=request.facility, actor=request.user, action="STOCK_BALANCE_VIEWED", resource_type="InventoryReport", metadata={"location": location_id or "ALL"})
        return Response({"currency": request.facility.currency_code, "rows": rows, "items_below_reorder_level": sorted({row["item"] for row in rows if row["reorder_alert"]})})


class MedicationOrderListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = MedicationOrderSerializer
    required_permissions_by_method = {"GET": "PHARMACY.ORDER.READ", "POST": "CLINICAL.MEDICATION.CREATE"}
    def get_queryset(self):
        qs = MedicationOrder.objects.filter(facility=self.request.facility).select_related("patient", "prescriber").prefetch_related("lines__item").order_by("-created_at")
        patient_id = self.request.query_params.get("patient")
        if patient_id: qs = qs.filter(patient_id=patient_id)
        return qs
    def perform_create(self, serializer):
        order = serializer.save(facility=self.request.facility, prescriber=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="MEDICATION_ORDER_CREATED", resource_type="MedicationOrder", resource_id=str(order.id))


class IssueMedicationOrderView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "CLINICAL.MEDICATION.ISSUE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError, PermissionDenied
        with transaction.atomic():
            order = MedicationOrder.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not order: raise NotFound()
            if order.prescriber_id != request.user.id:
                raise PermissionDenied("Only the prescribing clinician may issue this medication order.")
            if order.status != MedicationOrder.Status.DRAFT:
                raise ValidationError("Only draft medication orders can be issued.")
            if not order.lines.exists():
                raise ValidationError("A medication order must contain at least one medicine.")
            order.status = MedicationOrder.Status.ISSUED
            order.issued_at = timezone.now()
            order.save(update_fields=["status", "issued_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="MEDICATION_ORDER_ISSUED", resource_type="MedicationOrder", resource_id=str(order.id))
        return Response(MedicationOrderSerializer(order).data)


class ReviewMedicationAllergiesView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "PHARMACY.ORDER.ALLERGY_REVIEW"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        notes = str(request.data.get("review_notes", "")).strip()
        if not notes:
            raise ValidationError({"review_notes": "Record what was checked during the allergy review."})
        with transaction.atomic():
            order = MedicationOrder.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not order: raise NotFound()
            if order.status not in {MedicationOrder.Status.ISSUED, MedicationOrder.Status.PARTIALLY_DISPENSED}:
                raise ValidationError("Only issued medication orders can undergo pharmacy review.")
            if order.prescriber_id == request.user.id:
                from rest_framework.exceptions import PermissionDenied
                raise PermissionDenied("The prescribing clinician cannot perform the independent pharmacy allergy review.")
            order.allergy_reviewed_by = request.user
            order.allergy_reviewed_at = timezone.now()
            order.allergy_review_notes = notes
            order.save(update_fields=["allergy_reviewed_by", "allergy_reviewed_at", "allergy_review_notes"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="MEDICATION_ALLERGY_REVIEW_RECORDED", resource_type="MedicationOrder", resource_id=str(order.id))
        return Response(MedicationOrderSerializer(order).data)


class DispenseMedicationView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "PHARMACY.DISPENSE.CREATE"}
    def post(self, request):
        from rest_framework.exceptions import NotFound, ValidationError
        serializer = MedicationDispenseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            line = MedicationOrderLine.objects.select_for_update().select_related("order", "item").filter(pk=data["order_line"], order__facility=request.facility).first()
            if not line: raise NotFound()
            order = MedicationOrder.objects.select_for_update().get(pk=line.order_id)
            if order.status not in {MedicationOrder.Status.ISSUED, MedicationOrder.Status.PARTIALLY_DISPENSED}:
                raise ValidationError("Only issued medication orders can be dispensed.")
            if not order.allergy_reviewed_at:
                raise ValidationError("A pharmacist must record the allergy review before dispensing.")
            batch = StockBatch.objects.select_for_update().filter(facility=request.facility, pk=data["batch"], active=True).select_related("item").first()
            location = StockLocation.objects.filter(facility=request.facility, pk=data["location"], active=True).first()
            if not batch or not location or batch.item_id != line.item_id:
                raise ValidationError("Select an active batch of the prescribed medicine and an active facility location.")
            if batch.expiry_date and batch.expiry_date < timezone.localdate():
                raise ValidationError("Expired medicine cannot be dispensed.")
            remaining = line.quantity_prescribed - line.quantity_dispensed
            if data["quantity"] > remaining:
                raise ValidationError({"quantity": f"Quantity exceeds the unfilled prescription balance of {remaining}."})
            totals = StockMovement.objects.filter(batch=batch, location=location).aggregate(
                incoming=Sum("quantity", filter=Q(direction=StockMovement.Direction.IN)),
                outgoing=Sum("quantity", filter=Q(direction=StockMovement.Direction.OUT)))
            available = (totals["incoming"] or Decimal("0")) - (totals["outgoing"] or Decimal("0"))
            if data["quantity"] > available:
                raise ValidationError({"quantity": f"Insufficient stock. Available quantity: {available}."})
            movement = StockMovement.objects.create(facility=request.facility, item=line.item, batch=batch,
                location=location, direction=StockMovement.Direction.OUT, movement_type=StockMovement.MovementType.ISSUE,
                quantity=data["quantity"], unit_cost=batch.unit_cost, reference_type="MEDICATION_DISPENSE",
                reference_id=str(order.id), reason="Prescription dispense", created_by=request.user)
            dispense = MedicationDispense.objects.create(order_line=line, batch=batch, location=location,
                stock_movement=movement, quantity=data["quantity"], dispensed_by=request.user)
            line.quantity_dispensed += data["quantity"]
            line.save(update_fields=["quantity_dispensed"])
            if not order.lines.filter(quantity_dispensed__lt=F("quantity_prescribed")).exists():
                order.status = MedicationOrder.Status.DISPENSED
            else:
                order.status = MedicationOrder.Status.PARTIALLY_DISPENSED
            order.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="MEDICATION_DISPENSED", resource_type="MedicationDispense", resource_id=str(dispense.id), metadata={"prescription": str(order.id), "quantity": str(dispense.quantity)})
        return Response({"dispense_id": str(dispense.id), "prescription_number": order.prescription_number,
            "medicine": line.item.name, "quantity_dispensed": str(dispense.quantity),
            "remaining_prescription_quantity": str(line.quantity_prescribed-line.quantity_dispensed),
            "order_status": order.status}, status=201)


from .models import Ward, Bed, Admission, BedTransfer
from .serializers import WardSerializer, BedSerializer, AdmissionSerializer

class WardListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = WardSerializer
    required_permissions_by_method = {"GET": "INPATIENT.WARD.READ", "POST": "INPATIENT.WARD.MANAGE"}
    def get_queryset(self):
        return Ward.objects.filter(facility=self.request.facility).order_by("name")
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="WARD_CREATED", resource_type="Ward", resource_id=str(obj.id))


class BedListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = BedSerializer
    required_permissions_by_method = {"GET": "INPATIENT.BED.READ", "POST": "INPATIENT.BED.MANAGE"}
    def get_queryset(self):
        qs = Bed.objects.filter(facility=self.request.facility).select_related("ward").order_by("ward__name", "bed_number")
        ward_id = self.request.query_params.get("ward")
        status = self.request.query_params.get("status")
        if ward_id: qs = qs.filter(ward_id=ward_id)
        if status: qs = qs.filter(status=status)
        return qs
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="BED_CREATED", resource_type="Bed", resource_id=str(obj.id))


class AdmissionListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = AdmissionSerializer
    required_permissions_by_method = {"GET": "INPATIENT.ADMISSION.READ", "POST": "INPATIENT.ADMISSION.CREATE"}
    def get_queryset(self):
        qs = Admission.objects.filter(facility=self.request.facility).select_related("patient", "bed", "bed__ward").order_by("-admitted_at")
        status, patient = self.request.query_params.get("status"), self.request.query_params.get("patient")
        if status: qs = qs.filter(status=status)
        if patient: qs = qs.filter(patient_id=patient)
        return qs
    def create(self, request, *args, **kwargs):
        from rest_framework.exceptions import ValidationError
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            bed = Bed.objects.select_for_update().filter(facility=request.facility, pk=data["bed"].id, active=True).first()
            patient = Patient.objects.select_for_update().filter(facility=request.facility, pk=data["patient"].id).first()
            if not bed or not patient: raise ValidationError("Patient and bed must belong to this facility.")
            if bed.status != Bed.Status.AVAILABLE or Admission.objects.filter(bed=bed, status=Admission.Status.ADMITTED).exists():
                raise ValidationError({"bed": "Bed is no longer available."})
            if Admission.objects.filter(patient=patient, status=Admission.Status.ADMITTED).exists():
                raise ValidationError({"patient": "Patient already has an active admission."})
            admission = serializer.save(facility=request.facility, created_by=request.user)
            bed.status = Bed.Status.OCCUPIED
            bed.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="PATIENT_ADMITTED", resource_type="Admission", resource_id=str(admission.id), metadata={"bed": str(bed.id)})
        return Response(self.get_serializer(admission).data, status=201)


class DischargeAdmissionView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "INPATIENT.ADMISSION.DISCHARGE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        summary = str(request.data.get("discharge_summary", "")).strip()
        if not summary: raise ValidationError({"discharge_summary": "A discharge summary is required."})
        with transaction.atomic():
            admission = Admission.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not admission: raise NotFound()
            if admission.status != Admission.Status.ADMITTED: raise ValidationError("Only an active admission can be discharged.")
            bed = Bed.objects.select_for_update().get(pk=admission.bed_id, facility=request.facility)
            admission.status, admission.discharged_at, admission.discharge_summary = Admission.Status.DISCHARGED, timezone.now(), summary
            admission.save(update_fields=["status", "discharged_at", "discharge_summary"])
            bed.status = Bed.Status.AVAILABLE
            bed.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="PATIENT_DISCHARGED", resource_type="Admission", resource_id=str(admission.id))
        return Response(AdmissionSerializer(admission).data)


class TransferAdmissionView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "INPATIENT.ADMISSION.TRANSFER"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        destination_id, reason = request.data.get("to_bed"), str(request.data.get("reason", "")).strip()
        if not destination_id or not reason: raise ValidationError({"to_bed": "Destination bed and transfer reason are required."})
        with transaction.atomic():
            admission = Admission.objects.select_for_update().filter(facility=request.facility, pk=pk, status=Admission.Status.ADMITTED).first()
            if not admission: raise NotFound()
            beds = list(Bed.objects.select_for_update().filter(facility=request.facility, pk__in=[admission.bed_id, destination_id]).order_by("id"))
            by_id = {str(b.id): b for b in beds}
            source, destination = by_id.get(str(admission.bed_id)), by_id.get(str(destination_id))
            if not source or not destination or source.id == destination.id: raise ValidationError("Select a different destination bed within this facility.")
            if not destination.active or destination.status != Bed.Status.AVAILABLE or Admission.objects.filter(bed=destination, status=Admission.Status.ADMITTED).exists():
                raise ValidationError({"to_bed": "Destination bed is not available."})
            transfer = BedTransfer.objects.create(facility=request.facility, admission=admission, from_bed=source, to_bed=destination, reason=reason, transferred_by=request.user)
            source.status, destination.status = Bed.Status.AVAILABLE, Bed.Status.OCCUPIED
            source.save(update_fields=["status"])
            destination.save(update_fields=["status"])
            admission.bed = destination
            admission.save(update_fields=["bed"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="INPATIENT_BED_TRANSFERRED", resource_type="BedTransfer", resource_id=str(transfer.id))
        return Response({"transfer_id": str(transfer.id), "admission": AdmissionSerializer(admission).data})


from .models import Invoice, InvoiceLine, PatientPayment, PaymentRefund
from .serializers import InvoiceSerializer, PatientPaymentSerializer, PaymentRefundSerializer


class InvoiceListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = InvoiceSerializer
    required_permissions_by_method = {"GET": "BILLING.INVOICE.READ", "POST": "BILLING.INVOICE.CREATE"}
    def get_queryset(self):
        qs = Invoice.objects.filter(facility=self.request.facility).select_related("patient").prefetch_related("lines", "payments__refunds").order_by("-created_at")
        status, patient = self.request.query_params.get("status"), self.request.query_params.get("patient")
        if status: qs = qs.filter(status=status)
        if patient: qs = qs.filter(patient_id=patient)
        return qs
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            invoice = serializer.save(facility=request.facility, created_by=request.user)
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="INVOICE_DRAFT_CREATED",
                resource_type="Invoice", resource_id=str(invoice.id))
        return Response(self.get_serializer(invoice).data, status=201)


class IssueInvoiceView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "BILLING.INVOICE.ISSUE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not invoice: raise NotFound()
            if invoice.status != Invoice.Status.DRAFT: raise ValidationError("Only draft invoices can be issued.")
            if not invoice.lines.exists(): raise ValidationError("An invoice must contain at least one line.")
            invoice.status, invoice.issued_at = Invoice.Status.ISSUED, timezone.now()
            invoice.save(update_fields=["status", "issued_at"])
            accounting_result = post_source_event(request.facility, request.user, "INVOICE_ISSUED", invoice, sum((line.line_total for line in invoice.lines.all()), Decimal("0.00")), invoice.issued_at.date())
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="INVOICE_ISSUED",
                resource_type="Invoice", resource_id=str(invoice.id))
        return Response(InvoiceSerializer(invoice, context={"request": request}).data)


class VoidInvoiceView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "BILLING.INVOICE.VOID"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        reason = str(request.data.get("reason", "")).strip()
        if not reason: raise ValidationError({"reason": "A void reason is required."})
        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not invoice: raise NotFound()
            if invoice.status not in {Invoice.Status.DRAFT, Invoice.Status.ISSUED} or invoice.payments.exists():
                raise ValidationError("Only an unpaid draft or issued invoice can be voided.")
            invoice.status = Invoice.Status.VOID
            invoice.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="INVOICE_VOIDED",
                resource_type="Invoice", resource_id=str(invoice.id), reason=reason)
        return Response({"id": str(invoice.id), "status": invoice.status})


class PatientPaymentListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = PatientPaymentSerializer
    required_permissions_by_method = {"GET": "BILLING.PAYMENT.READ", "POST": "BILLING.PAYMENT.RECEIVE"}
    def get_queryset(self):
        qs = PatientPayment.objects.filter(facility=self.request.facility).select_related("invoice", "invoice__patient").prefetch_related("refunds").order_by("-received_at")
        invoice = self.request.query_params.get("invoice")
        if invoice: qs = qs.filter(invoice_id=invoice)
        return qs
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            invoice = Invoice.objects.select_for_update().filter(facility=request.facility, pk=data["invoice"].id).first()
            if not invoice: return Response({"detail": "Invoice not found."}, status=404)
            existing = PatientPayment.objects.filter(facility=request.facility, idempotency_key=data["idempotency_key"]).first()
            if existing:
                if existing.invoice_id != invoice.id or existing.amount != data["amount"] or existing.method != data["method"]:
                    return Response({"detail": "Idempotency key was already used for a different payment."}, status=409)
                return Response(self.get_serializer(existing).data, status=200)
            if invoice.status not in {Invoice.Status.ISSUED, Invoice.Status.PARTIALLY_PAID}:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"invoice": "Invoice is not open for payment."})
            total = sum((line.line_total for line in invoice.lines.all()), Decimal("0.00"))
            gross_paid = sum((p.amount for p in invoice.payments.all()), Decimal("0.00"))
            refunds = sum((r.amount for p in invoice.payments.all() for r in p.refunds.all()), Decimal("0.00"))
            outstanding = total - (gross_paid - refunds)
            if data["amount"] > outstanding:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"amount": "Payment exceeds the outstanding invoice balance."})
            payment = PatientPayment.objects.create(facility=request.facility, invoice=invoice,
                receipt_number=data["receipt_number"], idempotency_key=data["idempotency_key"], amount=data["amount"],
                method=data["method"], reference=data.get("reference", ""), received_by=request.user)
            net_paid = gross_paid + payment.amount - refunds
            invoice.status = Invoice.Status.PAID if net_paid == total else Invoice.Status.PARTIALLY_PAID
            invoice.save(update_fields=["status"])
            accounting_result = post_source_event(request.facility, request.user, "PAYMENT_" + payment.method, payment, payment.amount, payment.received_at.date())
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="PATIENT_PAYMENT_RECEIVED",
                resource_type="PatientPayment", resource_id=str(payment.id),
                metadata={"invoice_id": str(invoice.id), "amount": str(payment.amount), "method": payment.method})
        return Response(self.get_serializer(payment).data, status=201)


class PaymentRefundListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = PaymentRefundSerializer
    required_permissions_by_method = {"GET": "BILLING.REFUND.READ", "POST": "BILLING.REFUND.CREATE"}
    def get_queryset(self):
        return PaymentRefund.objects.filter(facility=self.request.facility).select_related("payment", "payment__invoice").order_by("-refunded_at")
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            payment = PatientPayment.objects.select_for_update().filter(facility=request.facility, pk=data["payment"].id).first()
            if not payment: 
                from rest_framework.exceptions import NotFound
                raise NotFound()
            already_refunded = sum((r.amount for r in payment.refunds.all()), Decimal("0.00"))
            if data["amount"] > payment.amount - already_refunded:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"amount": "Refund exceeds the unrefunded payment amount."})
            refund = PaymentRefund.objects.create(facility=request.facility, payment=payment,
                refund_number=data["refund_number"], amount=data["amount"], reason=data["reason"], refunded_by=request.user)
            invoice = Invoice.objects.select_for_update().get(pk=payment.invoice_id, facility=request.facility)
            gross_paid = sum((p.amount for p in invoice.payments.all()), Decimal("0.00"))
            refunds = sum((r.amount for p in invoice.payments.all() for r in p.refunds.all()), Decimal("0.00"))
            total = sum((line.line_total for line in invoice.lines.all()), Decimal("0.00"))
            net_paid = gross_paid - refunds
            if invoice.status != Invoice.Status.VOID:
                invoice.status = Invoice.Status.PAID if net_paid == total else (Invoice.Status.PARTIALLY_PAID if net_paid > 0 else Invoice.Status.ISSUED)
                invoice.save(update_fields=["status"])
            accounting_result = post_source_event(request.facility, request.user, "PAYMENT_REFUND", refund, refund.amount, refund.refunded_at.date())
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="PATIENT_PAYMENT_REFUNDED",
                resource_type="PaymentRefund", resource_id=str(refund.id),
                metadata={"payment_id": str(payment.id), "invoice_id": str(invoice.id), "amount": str(refund.amount)})
        return Response(self.get_serializer(refund).data, status=201)


class InsuranceProviderListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = InsuranceProviderSerializer
    required_permissions_by_method = {"GET": "INSURANCE.PROVIDER.READ", "POST": "INSURANCE.PROVIDER.MANAGE"}
    def get_queryset(self):
        return InsuranceProvider.objects.filter(facility=self.request.facility).order_by("name")
    def perform_create(self, serializer):
        provider = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
            action="INSURANCE_PROVIDER_CREATED", resource_type="InsuranceProvider", resource_id=str(provider.id))


class InsurancePolicyListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = InsurancePolicySerializer
    required_permissions_by_method = {"GET": "INSURANCE.POLICY.READ", "POST": "INSURANCE.POLICY.MANAGE"}
    def get_queryset(self):
        qs = InsurancePolicy.objects.filter(facility=self.request.facility).select_related("provider", "patient")
        patient = self.request.query_params.get("patient")
        return qs.filter(patient_id=patient) if patient else qs
    def perform_create(self, serializer):
        policy = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
            action="INSURANCE_POLICY_CREATED", resource_type="InsurancePolicy", resource_id=str(policy.id))


class InsuranceClaimListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = InsuranceClaimSerializer
    required_permissions_by_method = {"GET": "INSURANCE.CLAIM.READ", "POST": "INSURANCE.CLAIM.CREATE"}
    def get_queryset(self):
        qs = InsuranceClaim.objects.filter(facility=self.request.facility).select_related("policy", "policy__provider", "invoice").prefetch_related("settlements").order_by("-created_at")
        status = self.request.query_params.get("status")
        return qs.filter(status=status) if status else qs
    def perform_create(self, serializer):
        policy, invoice = serializer.validated_data["policy"], serializer.validated_data["invoice"]
        if invoice.patient_id != policy.patient_id:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"invoice": "Invoice patient does not match the insured patient."})
        invoice_total = sum((line.line_total for line in invoice.lines.all()), Decimal("0.00"))
        if serializer.validated_data["claimed_amount"] > invoice_total:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"claimed_amount": "Claim cannot exceed the invoice total."})
        claim = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
            action="INSURANCE_CLAIM_CREATED", resource_type="InsuranceClaim", resource_id=str(claim.id))


class SubmitInsuranceClaimView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "INSURANCE.CLAIM.SUBMIT"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            claim = InsuranceClaim.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not claim: raise NotFound()
            if claim.status != InsuranceClaim.Status.DRAFT:
                raise ValidationError("Only draft claims can be submitted.")
            if claim.policy.valid_from > timezone.localdate() or claim.policy.valid_to and claim.policy.valid_to < timezone.localdate() or not claim.policy.active:
                raise ValidationError("The insurance policy is not currently valid.")
            claim.status, claim.submitted_at = InsuranceClaim.Status.SUBMITTED, timezone.now()
            claim.save(update_fields=["status", "submitted_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="INSURANCE_CLAIM_SUBMITTED", resource_type="InsuranceClaim", resource_id=str(claim.id))
        return Response(InsuranceClaimSerializer(claim, context={"request": request}).data)


class DecideInsuranceClaimView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "INSURANCE.CLAIM.DECIDE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        decision = str(request.data.get("decision", "")).upper()
        reference = str(request.data.get("insurer_reference", "")).strip()
        notes = str(request.data.get("decision_notes", "")).strip()
        try: approved = Decimal(str(request.data.get("approved_amount", "0")))
        except Exception: raise ValidationError({"approved_amount": "Enter a valid amount."})
        if decision not in {"ACCEPTED", "PARTIALLY_APPROVED", "REJECTED"}:
            raise ValidationError({"decision": "Choose ACCEPTED, PARTIALLY_APPROVED or REJECTED."})
        with transaction.atomic():
            claim = InsuranceClaim.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not claim: raise NotFound()
            if claim.status != InsuranceClaim.Status.SUBMITTED:
                raise ValidationError("Only submitted claims can receive a payer decision.")
            if approved < 0 or approved > claim.claimed_amount:
                raise ValidationError({"approved_amount": "Approved amount must be between zero and the claimed amount."})
            if decision == "ACCEPTED" and approved != claim.claimed_amount:
                raise ValidationError({"approved_amount": "An accepted claim must approve the full claimed amount."})
            if decision == "PARTIALLY_APPROVED" and not (0 < approved < claim.claimed_amount):
                raise ValidationError({"approved_amount": "A partial approval must be greater than zero and below the claimed amount."})
            if decision == "REJECTED" and approved != 0:
                raise ValidationError({"approved_amount": "A rejected claim must have zero approved amount."})
            claim.status, claim.approved_amount = decision, approved
            claim.decision_at, claim.insurer_reference, claim.decision_notes = timezone.now(), reference, notes
            claim.save(update_fields=["status", "approved_amount", "decision_at", "insurer_reference", "decision_notes"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="INSURANCE_CLAIM_DECIDED", resource_type="InsuranceClaim", resource_id=str(claim.id),
                metadata={"decision": decision, "approved_amount": str(approved), "insurer_reference": reference})
        return Response(InsuranceClaimSerializer(claim, context={"request": request}).data)


class InsuranceSettlementListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = InsuranceClaimSettlementSerializer
    required_permissions_by_method = {"GET": "INSURANCE.SETTLEMENT.READ", "POST": "INSURANCE.SETTLEMENT.RECORD"}
    def get_queryset(self):
        qs = InsuranceClaimSettlement.objects.filter(facility=self.request.facility).select_related("claim")
        claim = self.request.query_params.get("claim")
        return qs.filter(claim_id=claim).order_by("-received_at") if claim else qs.order_by("-received_at")
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            claim = InsuranceClaim.objects.select_for_update().filter(facility=request.facility, pk=data["claim"].id).first()
            if not claim:
                from rest_framework.exceptions import NotFound
                raise NotFound()
            if claim.status not in {InsuranceClaim.Status.ACCEPTED, InsuranceClaim.Status.PARTIALLY_APPROVED, InsuranceClaim.Status.PARTIALLY_SETTLED}:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"claim": "Only approved claims can receive settlements."})
            settled = sum((item.amount for item in claim.settlements.all()), Decimal("0.00"))
            if data["amount"] > claim.approved_amount - settled:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"amount": "Settlement exceeds the outstanding approved amount."})
            settlement = InsuranceClaimSettlement.objects.create(facility=request.facility, claim=claim,
                settlement_number=data["settlement_number"], amount=data["amount"], method=data["method"],
                reference=data.get("reference", ""), recorded_by=request.user)
            new_total = settled + settlement.amount
            claim.status = InsuranceClaim.Status.SETTLED if new_total == claim.approved_amount else InsuranceClaim.Status.PARTIALLY_SETTLED
            claim.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="INSURANCE_CLAIM_SETTLED", resource_type="InsuranceClaimSettlement", resource_id=str(settlement.id),
                metadata={"claim_id": str(claim.id), "amount": str(settlement.amount), "cumulative_settled": str(new_total)})
        return Response(self.get_serializer(settlement).data, status=201)


class SupplierListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = SupplierSerializer
    required_permissions_by_method = {"GET": "PROCUREMENT.SUPPLIER.READ", "POST": "PROCUREMENT.SUPPLIER.MANAGE"}
    def get_queryset(self):
        return Supplier.objects.filter(facility=self.request.facility).order_by("name")
    def perform_create(self, serializer):
        supplier = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
            action="SUPPLIER_CREATED", resource_type="Supplier", resource_id=str(supplier.id))


class PurchaseOrderListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = PurchaseOrderSerializer
    required_permissions_by_method = {"GET": "PROCUREMENT.PO.READ", "POST": "PROCUREMENT.PO.CREATE"}
    def get_queryset(self):
        return PurchaseOrder.objects.filter(facility=self.request.facility).select_related("supplier").prefetch_related("lines__item").order_by("-created_at")
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        supplier = serializer.validated_data["supplier"]
        if not supplier.active:
            from rest_framework.exceptions import ValidationError
            raise ValidationError({"supplier": "Inactive suppliers cannot receive new purchase orders."})
        with transaction.atomic():
            order = serializer.save(facility=request.facility, created_by=request.user)
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="PURCHASE_ORDER_CREATED", resource_type="PurchaseOrder", resource_id=str(order.id))
        return Response(self.get_serializer(order).data, status=201)


class ApprovePurchaseOrderView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "PROCUREMENT.PO.APPROVE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            order = PurchaseOrder.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not order: raise NotFound()
            if order.status != PurchaseOrder.Status.DRAFT:
                raise ValidationError("Only draft purchase orders can be approved.")
            if not order.lines.exists():
                raise ValidationError("A purchase order must contain at least one line.")
            order.status, order.approved_by, order.approved_at = PurchaseOrder.Status.APPROVED, request.user, timezone.now()
            order.save(update_fields=["status", "approved_by", "approved_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="PURCHASE_ORDER_APPROVED", resource_type="PurchaseOrder", resource_id=str(order.id))
        return Response(PurchaseOrderSerializer(order, context={"request": request}).data)


class GoodsReceiptListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = GoodsReceiptSerializer
    required_permissions_by_method = {"GET": "PROCUREMENT.GRN.READ", "POST": "PROCUREMENT.GRN.RECEIVE"}
    def get_queryset(self):
        qs = GoodsReceipt.objects.filter(facility=self.request.facility).select_related("purchase_order", "location").prefetch_related("lines")
        order = self.request.query_params.get("purchase_order")
        return qs.filter(purchase_order_id=order).order_by("-received_at") if order else qs.order_by("-received_at")
    def create(self, request, *args, **kwargs):
        serializer = GoodsReceiptCreateSerializer(data=request.data, context={"request": request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        with transaction.atomic():
            order = PurchaseOrder.objects.select_for_update().filter(facility=request.facility, pk=data["purchase_order"]).first()
            location = StockLocation.objects.select_for_update().filter(facility=request.facility, pk=data["location"], active=True).first()
            if not order or not location:
                from rest_framework.exceptions import NotFound
                raise NotFound("Purchase order or stock location not found in this facility.")
            if order.status not in {PurchaseOrder.Status.APPROVED, PurchaseOrder.Status.PARTIALLY_RECEIVED}:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"purchase_order": "Goods can only be received against an approved, open order."})
            receipt = GoodsReceipt.objects.create(facility=request.facility, purchase_order=order, location=location,
                receipt_number=data["receipt_number"], supplier_delivery_reference=data.get("supplier_delivery_reference", ""),
                received_by=request.user)
            touched = set()
            for line_data in data["lines"]:
                line = PurchaseOrderLine.objects.select_for_update().select_related("item").filter(
                    pk=line_data["purchase_order_line"], purchase_order=order).first()
                if not line:
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError({"lines": "Every received line must belong to the selected purchase order."})
                qty = line_data["quantity_received"]
                if line.quantity_received + qty > line.quantity_ordered:
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError({"quantity_received": f"Receipt exceeds outstanding quantity for item {line.item.sku}."})
                expiry = line_data.get("expiry_date")
                if expiry and expiry < timezone.localdate():
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError({"expiry_date": "Expired stock cannot be accepted into available inventory."})
                batch_number = line_data["batch_number"]
                batch, created = StockBatch.objects.get_or_create(
                    facility=request.facility, item=line.item, batch_number=batch_number,
                    defaults={"expiry_date": expiry, "unit_cost": line.unit_cost})
                if not created and (batch.expiry_date != expiry or batch.unit_cost != line.unit_cost):
                    from rest_framework.exceptions import ValidationError
                    raise ValidationError({"batch_number": "Existing batch has different expiry or cost details."})
                receipt_line = GoodsReceiptLine.objects.create(goods_receipt=receipt, purchase_order_line=line,
                    stock_batch=batch, quantity_received=qty)
                StockMovement.objects.create(facility=request.facility, item=line.item, batch=batch, location=location,
                    direction=StockMovement.Direction.IN, movement_type=StockMovement.MovementType.RECEIPT,
                    quantity=qty, unit_cost=line.unit_cost, reference_type="GoodsReceipt",
                    reference_id=str(receipt.id), reason=f"Purchase order {order.order_number}",
                    created_by=request.user)
                line.quantity_received += qty
                line.save(update_fields=["quantity_received"])
                touched.add(line.id)
            lines = list(order.lines.all())
            order.status = PurchaseOrder.Status.RECEIVED if all(x.quantity_received >= x.quantity_ordered for x in lines) else PurchaseOrder.Status.PARTIALLY_RECEIVED
            order.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="GOODS_RECEIVED", resource_type="GoodsReceipt", resource_id=str(receipt.id),
                metadata={"purchase_order": order.order_number, "line_count": len(touched)})
        return Response(GoodsReceiptSerializer(receipt).data, status=201)



class EmployeeProfileListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = EmployeeProfileSerializer
    required_permissions_by_method = {"GET": "HR.STAFF.READ", "POST": "HR.STAFF.MANAGE"}
    def get_queryset(self):
        qs = EmployeeProfile.objects.filter(facility=self.request.facility).select_related("department", "user").order_by("employee_number")
        status = self.request.query_params.get("status")
        if status: qs = qs.filter(employment_status=status)
        return qs
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="HR_EMPLOYEE_CREATED", resource_type="EmployeeProfile", resource_id=str(obj.id))

class EmploymentContractListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = EmploymentContractSerializer
    required_permissions_by_method = {"GET": "HR.CONTRACT.READ", "POST": "HR.CONTRACT.MANAGE"}
    def get_queryset(self):
        return EmploymentContract.objects.filter(facility=self.request.facility).select_related("employee").order_by("-created_at")
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="HR_CONTRACT_DRAFT_CREATED", resource_type="EmploymentContract", resource_id=str(obj.id))

class ApproveEmploymentContractView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "HR.CONTRACT.APPROVE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            obj = EmploymentContract.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not obj: raise NotFound()
            if obj.status != EmploymentContract.Status.DRAFT: raise ValidationError("Only draft contracts can be approved.")
            if obj.employee.employment_status != EmployeeProfile.Status.ACTIVE: raise ValidationError("Only active employees can receive an active contract.")
            obj.status, obj.approved_by, obj.approved_at = EmploymentContract.Status.ACTIVE, request.user, timezone.now()
            obj.save(update_fields=["status", "approved_by", "approved_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="HR_CONTRACT_APPROVED", resource_type="EmploymentContract", resource_id=str(obj.id))
        return Response(EmploymentContractSerializer(obj).data)

class WorkShiftListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = WorkShiftSerializer
    required_permissions_by_method = {"GET": "HR.SHIFT.READ", "POST": "HR.SHIFT.MANAGE"}
    def get_queryset(self): return WorkShift.objects.filter(facility=self.request.facility).order_by("start_time")
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="HR_SHIFT_CREATED", resource_type="WorkShift", resource_id=str(obj.id))

class ShiftAssignmentListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = ShiftAssignmentSerializer
    required_permissions_by_method = {"GET": "HR.SHIFT.READ", "POST": "HR.SHIFT.MANAGE"}
    def get_queryset(self):
        qs = ShiftAssignment.objects.filter(facility=self.request.facility).select_related("employee", "shift").order_by("-shift_date")
        day = self.request.query_params.get("date")
        return qs.filter(shift_date=day) if day else qs
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility, assigned_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="HR_SHIFT_ASSIGNED", resource_type="ShiftAssignment", resource_id=str(obj.id))

class AttendanceRecordListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = AttendanceRecordSerializer
    required_permissions_by_method = {"GET": "HR.ATTENDANCE.READ", "POST": "HR.ATTENDANCE.RECORD"}
    def get_queryset(self):
        qs = AttendanceRecord.objects.filter(facility=self.request.facility).select_related("employee", "assignment").order_by("-attendance_date")
        day = self.request.query_params.get("date")
        return qs.filter(attendance_date=day) if day else qs
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility, recorded_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="HR_ATTENDANCE_RECORDED", resource_type="AttendanceRecord", resource_id=str(obj.id))

class LeaveRequestListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = LeaveRequestSerializer
    required_permissions_by_method = {"GET": "HR.LEAVE.READ", "POST": "HR.LEAVE.REQUEST"}
    def get_queryset(self):
        qs = LeaveRequest.objects.filter(facility=self.request.facility).select_related("employee", "reviewed_by").order_by("-created_at")
        status = self.request.query_params.get("status")
        return qs.filter(status=status) if status else qs
    def perform_create(self, serializer):
        obj = serializer.save(facility=self.request.facility)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="HR_LEAVE_REQUESTED", resource_type="LeaveRequest", resource_id=str(obj.id))

class DecideLeaveRequestView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "HR.LEAVE.APPROVE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        decision = request.data.get("decision")
        if decision not in {LeaveRequest.Status.APPROVED, LeaveRequest.Status.REJECTED}: raise ValidationError({"decision": "Choose APPROVED or REJECTED."})
        with transaction.atomic():
            obj = LeaveRequest.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not obj: raise NotFound()
            if obj.status != LeaveRequest.Status.PENDING: raise ValidationError("Only pending leave requests can be decided.")
            obj.status, obj.reviewed_by, obj.reviewed_at = decision, request.user, timezone.now()
            obj.review_notes = str(request.data.get("review_notes", "")).strip()
            obj.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_notes"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="HR_LEAVE_DECIDED", resource_type="LeaveRequest", resource_id=str(obj.id), metadata={"decision": decision})
        return Response(LeaveRequestSerializer(obj).data)


class NursingCarePlanListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = NursingCarePlanSerializer
    required_permissions_by_method = {"GET": "NURSING.CAREPLAN.READ", "POST": "NURSING.CAREPLAN.CREATE"}
    def get_queryset(self):
        qs = NursingCarePlan.objects.filter(facility=self.request.facility).select_related("patient", "admission", "encounter").prefetch_related("tasks")
        patient = self.request.query_params.get("patient")
        return qs.filter(patient_id=patient).order_by("-created_at") if patient else qs.order_by("-created_at")
    def perform_create(self, serializer):
        plan = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
            action="NURSING_CARE_PLAN_CREATED", resource_type="NursingCarePlan", resource_id=str(plan.id))


class NursingCareTaskListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = NursingCareTaskSerializer
    required_permissions_by_method = {"GET": "NURSING.TASK.READ", "POST": "NURSING.TASK.CREATE"}
    def get_queryset(self):
        qs = NursingCareTask.objects.filter(care_plan__facility=self.request.facility).select_related("care_plan", "assigned_to")
        plan = self.request.query_params.get("care_plan")
        status = self.request.query_params.get("status")
        if plan: qs = qs.filter(care_plan_id=plan)
        if status: qs = qs.filter(status=status)
        return qs.order_by("due_at", "created_at")
    def perform_create(self, serializer):
        task = serializer.save()
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
            action="NURSING_TASK_CREATED", resource_type="NursingCareTask", resource_id=str(task.id))


class CompleteNursingTaskView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST": "NURSING.TASK.COMPLETE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        status = str(request.data.get("status", "COMPLETED")).upper()
        outcome = str(request.data.get("outcome", "")).strip()
        if status not in {"COMPLETED", "NOT_DONE"}:
            raise ValidationError({"status": "Choose COMPLETED or NOT_DONE."})
        if not outcome:
            raise ValidationError({"outcome": "Record the task outcome."})
        with transaction.atomic():
            task = NursingCareTask.objects.select_for_update().filter(care_plan__facility=request.facility, pk=pk).first()
            if not task: raise NotFound()
            if task.status != NursingCareTask.Status.PENDING:
                raise ValidationError("Only pending tasks can be completed.")
            task.status, task.outcome = status, outcome
            task.completed_by, task.completed_at = request.user, timezone.now()
            task.save(update_fields=["status", "outcome", "completed_by", "completed_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="NURSING_TASK_CLOSED", resource_type="NursingCareTask", resource_id=str(task.id),
                metadata={"status": status})
        return Response(NursingCareTaskSerializer(task).data)


class NursingNoteListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = NursingNoteSerializer
    required_permissions_by_method = {"GET": "NURSING.NOTE.READ", "POST": "NURSING.NOTE.CREATE"}
    def get_queryset(self):
        qs = NursingNote.objects.filter(facility=self.request.facility).select_related("patient", "admission", "recorded_by")
        patient = self.request.query_params.get("patient")
        return qs.filter(patient_id=patient).order_by("-recorded_at") if patient else qs.order_by("-recorded_at")
    def perform_create(self, serializer):
        note = serializer.save(facility=self.request.facility, recorded_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user,
            action="NURSING_NOTE_RECORDED", resource_type="NursingNote", resource_id=str(note.id),
            metadata={"note_type": note.note_type, "escalation_required": note.escalation_required})


class MedicationAdministrationListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = MedicationAdministrationSerializer
    required_permissions_by_method = {"GET": "NURSING.MAR.READ", "POST": "NURSING.MAR.RECORD"}
    def get_queryset(self):
        qs = MedicationAdministration.objects.filter(facility=self.request.facility).select_related("order_line", "order_line__order", "administered_by")
        patient = self.request.query_params.get("patient")
        if patient: qs = qs.filter(order_line__order__patient_id=patient)
        return qs.order_by("-scheduled_at")
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        line = serializer.validated_data["order_line"]
        with transaction.atomic():
            locked = MedicationOrderLine.objects.select_for_update().select_related("order").get(pk=line.pk)
            # Recheck issue and pharmacist review while holding the prescription-line lock.
            if locked.order.facility_id != request.facility.id or locked.order.status != MedicationOrder.Status.ISSUED or not locked.order.allergy_reviewed_at:
                from rest_framework.exceptions import ValidationError
                raise ValidationError({"order_line": "Prescription is not eligible for administration recording."})
            record = serializer.save(facility=request.facility, administered_by=request.user)
            AuditEvent.objects.create(facility=request.facility, actor=request.user,
                action="MEDICATION_ADMINISTRATION_RECORDED", resource_type="MedicationAdministration", resource_id=str(record.id),
                metadata={"order_line": str(locked.id), "status": record.status, "scheduled_at": record.scheduled_at.isoformat()})
        return Response(self.get_serializer(record).data, status=201)


class PayrollRuleListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = PayrollRuleSerializer
    required_permissions_by_method = {"GET":"HR.PAYROLL.RULE.READ","POST":"HR.PAYROLL.RULE.MANAGE"}
    def get_queryset(self):
        return PayrollRule.objects.filter(facility=self.request.facility).order_by("code","-effective_from")
    def perform_create(self, serializer):
        rule = serializer.save(facility=self.request.facility, created_by=self.request.user)
        AuditEvent.objects.create(facility=self.request.facility, actor=self.request.user, action="PAYROLL_RULE_CREATED", resource_type="PayrollRule", resource_id=str(rule.id))


class PayrollRunListCreateView(FacilityScopedView, generics.ListCreateAPIView):
    serializer_class = PayrollRunSerializer
    required_permissions_by_method = {"GET":"HR.PAYROLL.RUN.READ","POST":"HR.PAYROLL.RUN.CREATE"}
    def get_queryset(self):
        return PayrollRun.objects.filter(facility=self.request.facility).prefetch_related("items__employee","items__deduction_lines__rule").order_by("-period_start")
    def create(self, request, *args, **kwargs):
        from calendar import monthrange
        from datetime import date
        from decimal import ROUND_HALF_UP
        from rest_framework.exceptions import ValidationError
        try:
            start = date.fromisoformat(request.data.get("period_start",""))
            end = date.fromisoformat(request.data.get("period_end",""))
        except (TypeError, ValueError):
            raise ValidationError({"period":"Provide valid ISO period_start and period_end dates."})
        expected_end = date(start.year, start.month, monthrange(start.year,start.month)[1])
        if start.day != 1 or end != expected_end:
            raise ValidationError({"period":"Payroll runs currently require one complete calendar month."})
        with transaction.atomic():
            run, created = PayrollRun.objects.get_or_create(
                facility=request.facility, period_start=start, period_end=end,
                defaults={"created_by":request.user,"currency_code":request.facility.currency_code or "UGX"}
            )
            if not created:
                raise ValidationError({"period":"A payroll run already exists for this facility and month."})
            rules = list(PayrollRule.objects.select_for_update().filter(
                facility=request.facility, active=True, effective_from__lte=start
            ).filter(Q(effective_to__isnull=True)|Q(effective_to__gte=end)).order_by("code"))
            employees = EmployeeProfile.objects.filter(facility=request.facility, employment_status=EmployeeProfile.Status.ACTIVE).order_by("employee_number")
            gross_total = deductions_total = employer_total = net_total = Decimal("0.00")
            count = 0
            for employee in employees:
                contract = EmploymentContract.objects.select_for_update().filter(
                    facility=request.facility, employee=employee, status=EmploymentContract.Status.ACTIVE,
                    start_date__lte=start
                ).filter(Q(end_date__isnull=True)|Q(end_date__gte=end)).order_by("-start_date").first()
                if not contract:
                    continue
                if contract.pay_frequency != EmploymentContract.PayFrequency.MONTHLY:
                    raise ValidationError({"pay_frequency":f"Employee {employee.employee_number} has a non-monthly contract; this payroll engine currently accepts monthly contracts only."})
                gross = Decimal(contract.base_pay).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                item = PayrollItem.objects.create(payroll_run=run, employee=employee, base_pay=gross, gross_pay=gross, net_pay=gross)
                employee_deductions = employer_contributions = Decimal("0.00")
                for rule in rules:
                    base = gross if rule.basis == PayrollRule.Basis.GROSS_PAY else Decimal(contract.base_pay)
                    amount = (base * Decimal(rule.rate_percent) / Decimal("100") + Decimal(rule.fixed_amount)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
                    if amount <= 0:
                        continue
                    PayrollDeductionLine.objects.create(payroll_item=item, rule=rule, calculation_base=base, rate_percent=rule.rate_percent, fixed_amount=rule.fixed_amount, amount=amount, employer_contribution=rule.employer_contribution)
                    if rule.employer_contribution:
                        employer_contributions += amount
                    else:
                        employee_deductions += amount
                if employee_deductions > gross:
                    raise ValidationError({"deductions":f"Configured deductions exceed gross pay for employee {employee.employee_number}."})
                item.employee_deductions = employee_deductions
                item.employer_contributions = employer_contributions
                item.net_pay = gross - employee_deductions
                item.save(update_fields=["employee_deductions","employer_contributions","net_pay"])
                gross_total += gross
                deductions_total += employee_deductions
                employer_total += employer_contributions
                net_total += item.net_pay
                count += 1
            if count == 0:
                raise ValidationError({"employees":"No active employee has an approved monthly contract covering the complete payroll month."})
            run.gross_total, run.deductions_total = gross_total, deductions_total
            run.employer_contributions_total, run.net_total = employer_total, net_total
            run.save(update_fields=["gross_total","deductions_total","employer_contributions_total","net_total"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="PAYROLL_RUN_CREATED", resource_type="PayrollRun", resource_id=str(run.id), metadata={"employees":count,"gross":str(gross_total),"deductions":str(deductions_total),"net":str(net_total)})
        return Response(PayrollRunSerializer(run).data, status=201)


class ApprovePayrollRunView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST":"HR.PAYROLL.RUN.APPROVE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        with transaction.atomic():
            run = PayrollRun.objects.select_for_update().filter(facility=request.facility,pk=pk).first()
            if not run: raise NotFound()
            if run.status != PayrollRun.Status.DRAFT: raise ValidationError("Only draft payroll runs can be approved.")
            if not run.items.exists(): raise ValidationError("Cannot approve an empty payroll run.")
            run.status, run.approved_by, run.approved_at = PayrollRun.Status.APPROVED, request.user, timezone.now()
            run.save(update_fields=["status","approved_by","approved_at"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="PAYROLL_RUN_APPROVED", resource_type="PayrollRun", resource_id=str(run.id), metadata={"net_total":str(run.net_total)})
        return Response(PayrollRunSerializer(run).data)


class ReverseJournalEntryView(FacilityScopedView, APIView):
    required_permissions_by_method = {"POST":"FINANCE.JOURNAL.REVERSE"}
    def post(self, request, pk):
        from rest_framework.exceptions import NotFound, ValidationError
        reversal_date = request.data.get("reversal_date") or timezone.localdate()
        try:
            reversal_date = date.fromisoformat(str(reversal_date))
        except (TypeError, ValueError):
            raise ValidationError({"reversal_date":"Use an ISO date (YYYY-MM-DD)."})
        with transaction.atomic():
            original = JournalEntry.objects.select_for_update().filter(facility=request.facility, pk=pk).first()
            if not original: raise NotFound()
            if original.status != JournalEntry.Status.POSTED:
                raise ValidationError("Only posted journals can be reversed.")
            if original.reversals.exists():
                raise ValidationError("This journal has already been reversed.")
            period = AccountingPeriod.objects.select_for_update().filter(
                facility=request.facility, status=AccountingPeriod.Status.OPEN,
                start_date__lte=reversal_date, end_date__gte=reversal_date
            ).first()
            if not period:
                raise ValidationError("A reversal requires an open accounting period covering the reversal date.")
            lines = list(original.lines.select_related("account"))
            if len(lines) < 2:
                raise ValidationError("The original journal has no valid lines to reverse.")
            reversal = JournalEntry.objects.create(
                facility=request.facility, period=period,
                entry_number=f"REV-{original.entry_number}"[:64],
                entry_date=reversal_date, description=f"Reversal of {original.entry_number}: {request.data.get('reason','')}",
                source_type="JOURNAL_REVERSAL", source_id=str(original.id),
                status=JournalEntry.Status.POSTED, created_by=request.user,
                posted_by=request.user, posted_at=timezone.now(), reversal_of=original
            )
            for line in lines:
                JournalLine.objects.create(entry=reversal, account=line.account, debit_amount=line.credit_amount, credit_amount=line.debit_amount, description=f"Reversal: {line.description}"[:240])
            original.status = JournalEntry.Status.REVERSED
            original.save(update_fields=["status"])
            AuditEvent.objects.create(facility=request.facility, actor=request.user, action="JOURNAL_REVERSED", resource_type="JournalEntry", resource_id=str(original.id), metadata={"reversal_id":str(reversal.id),"reason":str(request.data.get("reason",""))[:500]})
        return Response(JournalEntrySerializer(reversal).data, status=201)
