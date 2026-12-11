from decimal import Decimal
from django.utils import timezone
from rest_framework import serializers
from .models import Facility, Patient, Appointment

class FacilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Facility
        fields = ["id", "code", "name", "facility_type", "country_code", "timezone", "currency_code"]

class PatientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Patient
        fields = ["id", "medical_record_number", "given_name", "middle_name", "family_name",
                  "date_of_birth", "sex_at_registration", "phone", "email", "address",
                  "emergency_contact_name", "emergency_contact_phone", "status", "created_at"]
        read_only_fields = ["id", "status", "created_at"]
    def validate_sex_at_registration(self, value):
        allowed = {"", "FEMALE", "MALE", "INTERSEX", "UNKNOWN", "NOT_RECORDED"}
        if value not in allowed:
            raise serializers.ValidationError("Select a supported value.")
        return value

class AppointmentSerializer(serializers.ModelSerializer):
    patient_name = serializers.SerializerMethodField()
    class Meta:
        model = Appointment
        fields = ["id", "patient", "patient_name", "department", "clinician", "starts_at",
                  "ends_at", "appointment_type", "status", "reason_for_visit", "created_at"]
        read_only_fields = ["id", "status", "created_at", "patient_name"]
    def get_patient_name(self, obj):
        return f"{obj.patient.given_name} {obj.patient.family_name}"
    def validate(self, attrs):
        if attrs.get("ends_at") and attrs.get("starts_at") and attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError({"ends_at": "Must be later than the start time."})
        return attrs


from .models import Encounter, PatientAllergy, ClinicalObservation

class EncounterSerializer(serializers.ModelSerializer):
    patient_name = serializers.SerializerMethodField()
    class Meta:
        model = Encounter
        fields = ["id", "patient", "patient_name", "clinician", "status", "chief_complaint", "history_present_illness", "examination", "assessment", "plan", "created_at", "updated_at", "signed_at", "signed_by"]
        read_only_fields = ["id", "clinician", "status", "created_at", "updated_at", "signed_at", "signed_by", "patient_name"]
    def get_patient_name(self, obj):
        return f"{obj.patient.given_name} {obj.patient.family_name}"
    def validate_patient(self, patient):
        request = self.context.get("request")
        if request and patient.facility_id != request.facility.id:
            raise serializers.ValidationError("Patient does not belong to the selected facility.")
        return patient

class PatientAllergySerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientAllergy
        fields = ["id", "patient", "allergen", "reaction", "severity", "status", "notes", "recorded_by", "recorded_at"]
        read_only_fields = ["id", "status", "recorded_by", "recorded_at"]

class ClinicalObservationSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClinicalObservation
        fields = ["id", "patient", "encounter", "code", "display_name", "value", "unit", "observed_at", "recorded_by", "notes"]
        read_only_fields = ["id", "recorded_by"]
    def validate_code(self, value):
        allowed = {"BP_SYS", "BP_DIA", "PULSE", "TEMPERATURE", "SPO2", "RESP_RATE", "HEIGHT", "WEIGHT", "GLUCOSE"}
        if value not in allowed:
            raise serializers.ValidationError("Use a supported observation code.")
        return value


from .models import LabTestDefinition, LabOrder, LabOrderTest, LabSpecimen, LabResult

class LabTestDefinitionSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabTestDefinition
        fields = ["id", "code", "name", "specimen_type", "default_unit", "reference_range", "active"]
        read_only_fields = ["id"]

class LabOrderTestSerializer(serializers.ModelSerializer):
    test_name = serializers.CharField(source="test_definition.name", read_only=True)
    class Meta:
        model = LabOrderTest
        fields = ["id", "test_definition", "test_name", "status"]
        read_only_fields = ["id", "status", "test_name"]

class LabOrderSerializer(serializers.ModelSerializer):
    tests = LabOrderTestSerializer(many=True, read_only=True)
    test_definition_ids = serializers.ListField(child=serializers.UUIDField(), write_only=True, allow_empty=False)
    patient_name = serializers.SerializerMethodField()
    class Meta:
        model = LabOrder
        fields = ["id", "patient", "patient_name", "encounter", "priority", "status", "clinical_notes", "ordered_at", "tests", "test_definition_ids"]
        read_only_fields = ["id", "status", "ordered_at", "tests", "patient_name"]
    def get_patient_name(self, obj):
        return f"{obj.patient.given_name} {obj.patient.family_name}"
    def validate(self, attrs):
        request = self.context.get("request")
        patient = attrs.get("patient")
        encounter = attrs.get("encounter")
        if request and patient.facility_id != request.facility.id:
            raise serializers.ValidationError({"patient": "Patient belongs to another facility."})
        if encounter and (encounter.facility_id != request.facility.id or encounter.patient_id != patient.id):
            raise serializers.ValidationError({"encounter": "Encounter must match this facility and patient."})
        ids = attrs.get("test_definition_ids", [])
        definitions = LabTestDefinition.objects.filter(facility=request.facility, active=True, id__in=ids)
        if definitions.count() != len(set(ids)):
            raise serializers.ValidationError({"test_definition_ids": "One or more tests are inactive, duplicated or unavailable at this facility."})
        return attrs
    def create(self, validated_data):
        ids = validated_data.pop("test_definition_ids")
        order = LabOrder.objects.create(**validated_data)
        LabOrderTest.objects.bulk_create([LabOrderTest(order=order, test_definition_id=item) for item in ids])
        return order

class LabSpecimenSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabSpecimen
        fields = ["id", "order", "accession_number", "specimen_type", "status", "collected_by", "collected_at", "received_by", "received_at", "rejection_reason"]
        read_only_fields = ["id", "status", "collected_by", "collected_at", "received_by", "received_at"]

class LabResultSerializer(serializers.ModelSerializer):
    test_name = serializers.CharField(source="order_test.test_definition.name", read_only=True)
    class Meta:
        model = LabResult
        fields = ["id", "order_test", "test_name", "specimen", "result_value", "unit", "reference_range", "abnormal_flag", "notes", "status", "entered_by", "entered_at", "verified_by", "verified_at"]
        read_only_fields = ["id", "status", "entered_by", "entered_at", "verified_by", "verified_at", "test_name"]


from .models import ChartOfAccount, AccountingPeriod, JournalEntry, JournalLine

class ChartOfAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChartOfAccount
        fields = ["id", "code", "name", "account_type", "parent", "allow_posting", "active"]
        read_only_fields = ["id"]
    def validate_parent(self, parent):
        request = self.context.get("request")
        if parent and request and parent.facility_id != request.facility.id:
            raise serializers.ValidationError("Parent account belongs to another facility.")
        return parent


class AccountingPeriodSerializer(serializers.ModelSerializer):
    class Meta:
        model = AccountingPeriod
        fields = ["id", "name", "start_date", "end_date", "status", "closed_at", "closed_by"]
        read_only_fields = ["id", "status", "closed_at", "closed_by"]
    def validate(self, attrs):
        if attrs.get("end_date") and attrs.get("start_date") and attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": "Must be on or after the start date."})
        return attrs


class JournalLineSerializer(serializers.ModelSerializer):
    account_code = serializers.CharField(source="account.code", read_only=True)
    account_name = serializers.CharField(source="account.name", read_only=True)
    class Meta:
        model = JournalLine
        fields = ["id", "account", "account_code", "account_name", "debit_amount", "credit_amount", "description"]
        read_only_fields = ["id", "account_code", "account_name"]
    def validate(self, attrs):
        debit = attrs.get("debit_amount", 0)
        credit = attrs.get("credit_amount", 0)
        if (debit > 0 and credit > 0) or (debit == 0 and credit == 0):
            raise serializers.ValidationError("Each journal line must contain either a positive debit or a positive credit, not both.")
        return attrs


class JournalEntrySerializer(serializers.ModelSerializer):
    lines = JournalLineSerializer(many=True)
    class Meta:
        model = JournalEntry
        fields = ["id", "entry_number", "period", "entry_date", "description", "source_type", "source_id",
                  "status", "created_by", "created_at", "posted_by", "posted_at", "reversal_of", "lines"]
        read_only_fields = ["id", "status", "created_by", "created_at", "posted_by", "posted_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        period = attrs.get("period")
        if request and period.facility_id != request.facility.id:
            raise serializers.ValidationError({"period": "Accounting period belongs to another facility."})
        entry_date = attrs.get("entry_date")
        if period and entry_date and not (period.start_date <= entry_date <= period.end_date):
            raise serializers.ValidationError({"entry_date": "Entry date must fall within the selected accounting period."})
        for line in attrs.get("lines", []):
            account = line["account"]
            if request and account.facility_id != request.facility.id:
                raise serializers.ValidationError({"lines": "Every account must belong to this facility."})
            if not account.active or not account.allow_posting:
                raise serializers.ValidationError({"lines": f"Account {account.code} is inactive or is a non-posting header account."})
        return attrs
    def create(self, validated_data):
        lines = validated_data.pop("lines")
        entry = JournalEntry.objects.create(**validated_data)
        JournalLine.objects.bulk_create([JournalLine(entry=entry, **line) for line in lines])
        return entry


from .models import InventoryItem, StockLocation, StockBatch, StockMovement

class InventoryItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InventoryItem
        fields = ["id", "sku", "name", "category", "base_unit", "reorder_level", "requires_prescription", "active"]
        read_only_fields = ["id"]

class StockLocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockLocation
        fields = ["id", "code", "name", "location_type", "active"]
        read_only_fields = ["id"]

class StockReceiptSerializer(serializers.Serializer):
    item = serializers.UUIDField()
    location = serializers.UUIDField()
    batch_number = serializers.CharField(max_length=80)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    unit_cost = serializers.DecimalField(max_digits=18, decimal_places=2, min_value=0)
    quantity = serializers.DecimalField(max_digits=16, decimal_places=3, min_value=0.001)
    reason = serializers.CharField(required=False, allow_blank=True)

class StockIssueSerializer(serializers.Serializer):
    batch = serializers.UUIDField()
    location = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=16, decimal_places=3, min_value=0.001)
    reason = serializers.CharField(required=False, allow_blank=True)
    reference_type = serializers.CharField(required=False, allow_blank=True, max_length=60)
    reference_id = serializers.CharField(required=False, allow_blank=True, max_length=100)

class StockTransferSerializer(serializers.Serializer):
    batch = serializers.UUIDField()
    from_location = serializers.UUIDField()
    to_location = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=16, decimal_places=3, min_value=0.001)
    reason = serializers.CharField(required=False, allow_blank=True)
    def validate(self, attrs):
        if attrs["from_location"] == attrs["to_location"]:
            raise serializers.ValidationError("Source and destination locations must be different.")
        return attrs


from .models import MedicationOrder, MedicationOrderLine, MedicationDispense

class MedicationOrderLineSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    class Meta:
        model = MedicationOrderLine
        fields = ["id", "item", "item_name", "dose", "route", "frequency", "duration_days",
                  "quantity_prescribed", "quantity_dispensed", "instructions"]
        read_only_fields = ["id", "quantity_dispensed", "item_name"]


class MedicationOrderSerializer(serializers.ModelSerializer):
    lines = MedicationOrderLineSerializer(many=True)
    patient_name = serializers.SerializerMethodField()
    class Meta:
        model = MedicationOrder
        fields = ["id", "prescription_number", "patient", "patient_name", "encounter", "status",
                  "clinical_notes", "allergy_reviewed_by", "allergy_reviewed_at", "allergy_review_notes",
                  "prescriber", "issued_at", "created_at", "lines"]
        read_only_fields = ["id", "status", "allergy_reviewed_by", "allergy_reviewed_at",
                            "allergy_review_notes", "prescriber", "issued_at", "created_at", "patient_name"]
    def get_patient_name(self, obj):
        return f"{obj.patient.given_name} {obj.patient.family_name}"
    def validate(self, attrs):
        request = self.context.get("request")
        patient = attrs.get("patient")
        encounter = attrs.get("encounter")
        if request and patient.facility_id != request.facility.id:
            raise serializers.ValidationError({"patient": "Patient belongs to another facility."})
        if encounter and (encounter.facility_id != request.facility.id or encounter.patient_id != patient.id):
            raise serializers.ValidationError({"encounter": "Encounter must match this facility and patient."})
        lines = attrs.get("lines", [])
        if not lines:
            raise serializers.ValidationError({"lines": "At least one medication is required."})
        for line in lines:
            item = line["item"]
            if request and item.facility_id != request.facility.id:
                raise serializers.ValidationError({"lines": "Every medicine must belong to this facility."})
            if item.category != InventoryItem.Category.MEDICINE or not item.active:
                raise serializers.ValidationError({"lines": f"{item.name} is not an active medicine item."})
        return attrs
    def create(self, validated_data):
        lines = validated_data.pop("lines")
        order = MedicationOrder.objects.create(**validated_data)
        MedicationOrderLine.objects.bulk_create([MedicationOrderLine(order=order, **line) for line in lines])
        return order


class MedicationDispenseSerializer(serializers.Serializer):
    order_line = serializers.UUIDField()
    batch = serializers.UUIDField()
    location = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=16, decimal_places=3, min_value=0.001)


from .models import Ward, Bed, Admission

class WardSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ward
        fields = ["id", "code", "name", "ward_type", "active"]
        read_only_fields = ["id"]

class BedSerializer(serializers.ModelSerializer):
    ward_name = serializers.CharField(source="ward.name", read_only=True)
    class Meta:
        model = Bed
        fields = ["id", "ward", "ward_name", "bed_number", "status", "active"]
        read_only_fields = ["id", "status"]
    def validate_ward(self, ward):
        request = self.context.get("request")
        if request and ward.facility_id != request.facility.id:
            raise serializers.ValidationError("Ward belongs to another facility.")
        return ward

class AdmissionSerializer(serializers.ModelSerializer):
    patient_name = serializers.SerializerMethodField()
    bed_number = serializers.CharField(source="bed.bed_number", read_only=True)
    ward_name = serializers.CharField(source="bed.ward.name", read_only=True)
    class Meta:
        model = Admission
        fields = ["id", "admission_number", "patient", "patient_name", "bed", "bed_number", "ward_name",
                  "admitted_at", "admission_reason", "attending_clinician", "status",
                  "discharged_at", "discharge_summary", "created_at"]
        read_only_fields = ["id", "status", "discharged_at", "discharge_summary", "created_at", "patient_name", "bed_number", "ward_name"]
    def get_patient_name(self, obj):
        return f"{obj.patient.given_name} {obj.patient.family_name}"
    def validate(self, attrs):
        request = self.context.get("request")
        patient, bed = attrs.get("patient"), attrs.get("bed")
        if request and patient.facility_id != request.facility.id:
            raise serializers.ValidationError({"patient": "Patient belongs to another facility."})
        if request and (bed.facility_id != request.facility.id or bed.ward.facility_id != request.facility.id):
            raise serializers.ValidationError({"bed": "Bed must belong to this facility."})
        if bed and (not bed.active or bed.status != Bed.Status.AVAILABLE):
            raise serializers.ValidationError({"bed": "Selected bed is not available."})
        if patient and Admission.objects.filter(patient=patient, status=Admission.Status.ADMITTED).exists():
            raise serializers.ValidationError({"patient": "Patient already has an active admission."})
        return attrs


from .models import Invoice, InvoiceLine, PatientPayment, PaymentRefund

class InvoiceLineInputSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["id", "service_code", "description", "quantity", "unit_price", "line_total"]
        read_only_fields = ["id", "line_total"]
    def validate_quantity(self, value):
        if value <= 0: raise serializers.ValidationError("Quantity must be greater than zero.")
        return value
    def validate_unit_price(self, value):
        if value < 0: raise serializers.ValidationError("Unit price cannot be negative.")
        return value


class InvoiceSerializer(serializers.ModelSerializer):
    lines = InvoiceLineInputSerializer(many=True)
    patient_name = serializers.SerializerMethodField()
    subtotal = serializers.SerializerMethodField()
    paid_total = serializers.SerializerMethodField()
    refunded_total = serializers.SerializerMethodField()
    balance_due = serializers.SerializerMethodField()
    class Meta:
        model = Invoice
        fields = ["id", "invoice_number", "patient", "patient_name", "issued_at", "due_date", "status",
                  "notes", "lines", "subtotal", "paid_total", "refunded_total", "balance_due", "created_at"]
        read_only_fields = ["id", "status", "issued_at", "created_at", "patient_name", "subtotal", "paid_total", "refunded_total", "balance_due"]
    def get_patient_name(self, obj):
        return f"{obj.patient.given_name} {obj.patient.family_name}"
    def get_subtotal(self, obj):
        return sum((line.line_total for line in obj.lines.all()), Decimal("0.00"))
    def get_paid_total(self, obj):
        return sum((p.amount - sum((r.amount for r in p.refunds.all()), Decimal("0.00")) for p in obj.payments.all()), Decimal("0.00"))
    def get_refunded_total(self, obj):
        return sum((r.amount for p in obj.payments.all() for r in p.refunds.all()), Decimal("0.00"))
    def get_balance_due(self, obj):
        return self.get_subtotal(obj) - self.get_paid_total(obj)
    def validate(self, attrs):
        request = self.context.get("request")
        patient = attrs.get("patient")
        if request and patient and patient.facility_id != request.facility.id:
            raise serializers.ValidationError({"patient": "Patient must belong to the selected facility."})
        if self.instance and self.instance.status != Invoice.Status.DRAFT:
            raise serializers.ValidationError("Only draft invoices can be edited.")
        if not attrs.get("lines") and not (self.instance and self.instance.lines.exists()):
            raise serializers.ValidationError({"lines": "At least one invoice line is required."})
        return attrs
    def create(self, validated_data):
        lines = validated_data.pop("lines")
        invoice = Invoice.objects.create(**validated_data)
        for line in lines:
            quantity, price = line["quantity"], line["unit_price"]
            line["line_total"] = (quantity * price).quantize(Decimal("0.01"))
            InvoiceLine.objects.create(invoice=invoice, **line)
        return invoice
    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        for key, value in validated_data.items(): setattr(instance, key, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            for line in lines:
                line["line_total"] = (line["quantity"] * line["unit_price"]).quantize(Decimal("0.01"))
                InvoiceLine.objects.create(invoice=instance, **line)
        return instance


class PatientPaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = PatientPayment
        fields = ["id", "invoice", "receipt_number", "idempotency_key", "amount", "method", "reference", "received_at"]
        read_only_fields = ["id", "received_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        invoice = attrs["invoice"]
        if request and invoice.facility_id != request.facility.id:
            raise serializers.ValidationError({"invoice": "Invoice belongs to another facility."})
        if attrs["amount"] <= 0:
            raise serializers.ValidationError({"amount": "Payment must be greater than zero."})
        return attrs


class PaymentRefundSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentRefund
        fields = ["id", "payment", "refund_number", "amount", "reason", "refunded_at"]
        read_only_fields = ["id", "refunded_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        payment = attrs["payment"]
        if request and payment.facility_id != request.facility.id:
            raise serializers.ValidationError({"payment": "Payment belongs to another facility."})
        if not attrs.get("reason", "").strip():
            raise serializers.ValidationError({"reason": "A refund reason is required."})
        return attrs


from .models import InsuranceProvider, InsurancePolicy, InsuranceClaim, InsuranceClaimSettlement

class InsuranceProviderSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsuranceProvider
        fields = ["id", "name", "provider_code", "contact_email", "contact_phone", "active", "created_at"]
        read_only_fields = ["id", "created_at"]


class InsurancePolicySerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="provider.name", read_only=True)
    patient_name = serializers.SerializerMethodField()
    class Meta:
        model = InsurancePolicy
        fields = ["id", "provider", "provider_name", "policy_number", "member_number", "patient",
                  "patient_name", "valid_from", "valid_to", "coverage_limit", "active", "notes", "created_at"]
        read_only_fields = ["id", "created_at", "provider_name", "patient_name"]
    def get_patient_name(self, obj):
        return f"{obj.patient.given_name} {obj.patient.family_name}"
    def validate(self, attrs):
        request = self.context.get("request")
        if request:
            provider = attrs.get("provider", getattr(self.instance, "provider", None))
            patient = attrs.get("patient", getattr(self.instance, "patient", None))
            if provider and provider.facility_id != request.facility.id:
                raise serializers.ValidationError({"provider": "Provider belongs to another facility."})
            if patient and patient.facility_id != request.facility.id:
                raise serializers.ValidationError({"patient": "Patient belongs to another facility."})
        start = attrs.get("valid_from", getattr(self.instance, "valid_from", None))
        end = attrs.get("valid_to", getattr(self.instance, "valid_to", None))
        if start and end and end < start:
            raise serializers.ValidationError({"valid_to": "Policy end date cannot precede its start date."})
        limit = attrs.get("coverage_limit", getattr(self.instance, "coverage_limit", None))
        if limit is not None and limit < 0:
            raise serializers.ValidationError({"coverage_limit": "Coverage limit cannot be negative."})
        return attrs


class InsuranceClaimSerializer(serializers.ModelSerializer):
    provider_name = serializers.CharField(source="policy.provider.name", read_only=True)
    policy_number = serializers.CharField(source="policy.policy_number", read_only=True)
    settled_amount = serializers.SerializerMethodField()
    outstanding_approved = serializers.SerializerMethodField()
    class Meta:
        model = InsuranceClaim
        fields = ["id", "claim_number", "policy", "provider_name", "policy_number", "invoice",
                  "status", "claimed_amount", "approved_amount", "settled_amount", "outstanding_approved",
                  "submitted_at", "decision_at", "insurer_reference", "decision_notes", "created_at"]
        read_only_fields = ["id", "status", "approved_amount", "settled_amount", "outstanding_approved",
                            "submitted_at", "decision_at", "created_at", "insurer_reference", "decision_notes",
                            "provider_name", "policy_number"]
    def get_settled_amount(self, obj):
        return sum((x.amount for x in obj.settlements.all()), Decimal("0.00"))
    def get_outstanding_approved(self, obj):
        return obj.approved_amount - self.get_settled_amount(obj)
    def validate(self, attrs):
        request = self.context.get("request")
        policy = attrs.get("policy", getattr(self.instance, "policy", None))
        invoice = attrs.get("invoice", getattr(self.instance, "invoice", None))
        amount = attrs.get("claimed_amount", getattr(self.instance, "claimed_amount", None))
        if request and policy and (policy.facility_id != request.facility.id or invoice and invoice.facility_id != request.facility.id):
            raise serializers.ValidationError("Policy and invoice must belong to this facility.")
        if policy and invoice and policy.patient_id != invoice.patient_id:
            raise serializers.ValidationError({"policy": "Policy holder must match the invoice patient."})
        if amount is not None and amount <= 0:
            raise serializers.ValidationError({"claimed_amount": "Claim amount must be greater than zero."})
        if self.instance and self.instance.status != InsuranceClaim.Status.DRAFT:
            raise serializers.ValidationError("Only draft claims can be edited.")
        if policy and (not policy.active or policy.valid_from > timezone.localdate() or policy.valid_to and policy.valid_to < timezone.localdate()):
            raise serializers.ValidationError({"policy": "Policy is inactive or outside its validity dates."})
        return attrs


class InsuranceClaimSettlementSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsuranceClaimSettlement
        fields = ["id", "claim", "settlement_number", "amount", "method", "reference", "received_at", "created_at"]
        read_only_fields = ["id", "received_at", "created_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        claim = attrs["claim"]
        if request and claim.facility_id != request.facility.id:
            raise serializers.ValidationError({"claim": "Claim belongs to another facility."})
        if attrs["amount"] <= 0:
            raise serializers.ValidationError({"amount": "Settlement must be greater than zero."})
        return attrs


from .models import Supplier, PurchaseOrder, PurchaseOrderLine, GoodsReceipt, GoodsReceiptLine

class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = ["id", "supplier_code", "name", "contact_name", "email", "phone", "address", "tax_identifier", "active", "created_at"]
        read_only_fields = ["id", "created_at"]


class PurchaseOrderLineInputSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    class Meta:
        model = PurchaseOrderLine
        fields = ["id", "item", "item_name", "description", "quantity_ordered", "quantity_received", "unit_cost"]
        read_only_fields = ["id", "item_name", "quantity_received"]
    def validate(self, attrs):
        request = self.context.get("request")
        item = attrs.get("item")
        if request and item and item.facility_id != request.facility.id:
            raise serializers.ValidationError({"item": "Inventory item belongs to another facility."})
        if attrs.get("quantity_ordered", 0) <= 0 or attrs.get("unit_cost", 0) < 0:
            raise serializers.ValidationError("Quantity must be positive and unit cost cannot be negative.")
        return attrs


class PurchaseOrderSerializer(serializers.ModelSerializer):
    lines = PurchaseOrderLineInputSerializer(many=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    total_amount = serializers.SerializerMethodField()
    class Meta:
        model = PurchaseOrder
        fields = ["id", "order_number", "supplier", "supplier_name", "status", "order_date", "expected_date",
                  "notes", "lines", "total_amount", "approved_at", "created_at"]
        read_only_fields = ["id", "status", "supplier_name", "total_amount", "approved_at", "created_at"]
    def get_total_amount(self, obj):
        return sum((line.quantity_ordered * line.unit_cost for line in obj.lines.all()), Decimal("0.00"))
    def validate(self, attrs):
        request = self.context.get("request")
        supplier = attrs.get("supplier", getattr(self.instance, "supplier", None))
        if request and supplier and supplier.facility_id != request.facility.id:
            raise serializers.ValidationError({"supplier": "Supplier belongs to another facility."})
        if self.instance and self.instance.status != PurchaseOrder.Status.DRAFT:
            raise serializers.ValidationError("Only draft purchase orders can be edited.")
        if not attrs.get("lines") and not (self.instance and self.instance.lines.exists()):
            raise serializers.ValidationError({"lines": "At least one order line is required."})
        return attrs
    def create(self, validated_data):
        lines = validated_data.pop("lines")
        order = PurchaseOrder.objects.create(**validated_data)
        for line in lines: PurchaseOrderLine.objects.create(purchase_order=order, **line)
        return order
    def update(self, instance, validated_data):
        lines = validated_data.pop("lines", None)
        for key, value in validated_data.items(): setattr(instance, key, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            for line in lines: PurchaseOrderLine.objects.create(purchase_order=instance, **line)
        return instance


class GoodsReceiptLineInputSerializer(serializers.Serializer):
    purchase_order_line = serializers.UUIDField()
    quantity_received = serializers.DecimalField(max_digits=16, decimal_places=3)
    batch_number = serializers.CharField(max_length=80)
    expiry_date = serializers.DateField(required=False, allow_null=True)
    def validate_quantity_received(self, value):
        if value <= 0: raise serializers.ValidationError("Received quantity must be positive.")
        return value


class GoodsReceiptCreateSerializer(serializers.Serializer):
    purchase_order = serializers.UUIDField()
    location = serializers.UUIDField()
    receipt_number = serializers.CharField(max_length=80)
    supplier_delivery_reference = serializers.CharField(required=False, allow_blank=True)
    lines = GoodsReceiptLineInputSerializer(many=True)
    def validate(self, attrs):
        if not attrs.get("lines"): raise serializers.ValidationError({"lines": "At least one received line is required."})
        return attrs


class GoodsReceiptSerializer(serializers.ModelSerializer):
    class Meta:
        model = GoodsReceipt
        fields = ["id", "purchase_order", "location", "receipt_number", "supplier_delivery_reference", "received_at", "created_at"]
        read_only_fields = ["id", "received_at", "created_at"]


from .models import NursingCarePlan, NursingCareTask, NursingNote, MedicationAdministration, Membership, MedicationOrder

class NursingCarePlanSerializer(serializers.ModelSerializer):
    tasks = serializers.SerializerMethodField()
    class Meta:
        model = NursingCarePlan
        fields = ["id", "patient", "admission", "encounter", "problem_or_need", "goals",
                  "interventions", "review_at", "status", "tasks", "created_at", "updated_at"]
        read_only_fields = ["id", "status", "tasks", "created_at", "updated_at"]
    def get_tasks(self, obj):
        return NursingCareTaskSerializer(obj.tasks.all(), many=True, context=self.context).data
    def validate(self, attrs):
        request = self.context.get("request")
        patient = attrs.get("patient", getattr(self.instance, "patient", None))
        admission = attrs.get("admission", getattr(self.instance, "admission", None))
        encounter = attrs.get("encounter", getattr(self.instance, "encounter", None))
        if request and patient and patient.facility_id != request.facility.id:
            raise serializers.ValidationError({"patient": "Patient belongs to another facility."})
        if admission and (admission.patient_id != patient.id or request and admission.facility_id != request.facility.id):
            raise serializers.ValidationError({"admission": "Admission must belong to this patient and facility."})
        if encounter and (encounter.patient_id != patient.id or request and encounter.facility_id != request.facility.id):
            raise serializers.ValidationError({"encounter": "Encounter must belong to this patient and facility."})
        return attrs


class NursingCareTaskSerializer(serializers.ModelSerializer):
    class Meta:
        model = NursingCareTask
        fields = ["id", "care_plan", "description", "due_at", "assigned_to", "status", "outcome", "completed_by", "completed_at", "created_at"]
        read_only_fields = ["id", "status", "outcome", "completed_by", "completed_at", "created_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        plan = attrs.get("care_plan")
        assignee = attrs.get("assigned_to")
        if request and plan and plan.facility_id != request.facility.id:
            raise serializers.ValidationError({"care_plan": "Care plan belongs to another facility."})
        if request and assignee and not Membership.objects.filter(facility=request.facility, user=assignee, status="ACTIVE").exists():
            raise serializers.ValidationError({"assigned_to": "Assigned user must be an active member of this facility."})
        return attrs


class NursingNoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = NursingNote
        fields = ["id", "patient", "admission", "note_type", "note", "escalation_required", "escalation_details", "recorded_by", "recorded_at"]
        read_only_fields = ["id", "recorded_by", "recorded_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        patient = attrs["patient"]
        admission = attrs.get("admission")
        if request and patient.facility_id != request.facility.id:
            raise serializers.ValidationError({"patient": "Patient belongs to another facility."})
        if admission and (admission.patient_id != patient.id or request and admission.facility_id != request.facility.id):
            raise serializers.ValidationError({"admission": "Admission must belong to this patient and facility."})
        if attrs.get("escalation_required") and not attrs.get("escalation_details", "").strip():
            raise serializers.ValidationError({"escalation_details": "Document the escalation concern."})
        return attrs


class MedicationAdministrationSerializer(serializers.ModelSerializer):
    patient_id = serializers.UUIDField(source="order_line.order.patient_id", read_only=True)
    prescribed_dose = serializers.CharField(source="order_line.dose", read_only=True)
    prescribed_route = serializers.CharField(source="order_line.route", read_only=True)
    class Meta:
        model = MedicationAdministration
        fields = ["id", "order_line", "patient_id", "prescribed_dose", "prescribed_route",
                  "scheduled_at", "administered_at", "status", "dose_administered", "route", "reason", "notes", "administered_by", "created_at"]
        read_only_fields = ["id", "patient_id", "prescribed_dose", "prescribed_route", "administered_by", "created_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        line = attrs["order_line"]
        order = line.order
        if request and order.facility_id != request.facility.id:
            raise serializers.ValidationError({"order_line": "Prescription belongs to another facility."})
        if order.status != MedicationOrder.Status.ISSUED:
            raise serializers.ValidationError({"order_line": "Only issued prescriptions can be recorded on the administration chart."})
        if not order.allergy_reviewed_at:
            raise serializers.ValidationError({"order_line": "A pharmacist allergy review must be recorded before administration."})
        status = attrs["status"]
        if status != MedicationAdministration.Status.GIVEN and not attrs.get("reason", "").strip():
            raise serializers.ValidationError({"reason": "A reason is required when a dose is not given."})
        if status == MedicationAdministration.Status.GIVEN:
            if not attrs.get("administered_at"):
                attrs["administered_at"] = timezone.now()
            if not attrs.get("dose_administered"):
                attrs["dose_administered"] = line.dose
            if not attrs.get("route"):
                attrs["route"] = line.route
        return attrs


from .models import FinancialAccountMapping

class FinancialAccountMappingSerializer(serializers.ModelSerializer):
    class Meta:
        model = FinancialAccountMapping
        fields = ["id", "event_type", "debit_account", "credit_account", "active", "updated_at"]
        read_only_fields = ["id", "updated_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        debit = attrs.get("debit_account")
        credit = attrs.get("credit_account")
        if debit and credit and debit.pk == credit.pk:
            raise serializers.ValidationError("Debit and credit accounts must be different.")
        if request:
            for field, account in (("debit_account", debit), ("credit_account", credit)):
                if account and (account.facility_id != request.facility.id or not account.active or not account.allow_posting):
                    raise serializers.ValidationError({field: "Choose an active posting account from this facility."})
        return attrs


from .models import EmployeeProfile, EmploymentContract, WorkShift, ShiftAssignment, AttendanceRecord, LeaveRequest, PayrollRule, PayrollRun, PayrollItem, PayrollDeductionLine, Membership

class EmployeeProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmployeeProfile
        fields = ["id", "user", "department", "employee_number", "given_name", "family_name", "email", "phone", "designation", "employment_status", "hire_date", "end_date", "professional_registration", "notes", "created_at"]
        read_only_fields = ["id", "employment_status", "created_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        if request:
            department = attrs.get("department")
            if department and department.facility_id != request.facility.id:
                raise serializers.ValidationError({"department": "Department belongs to another facility."})
            user = attrs.get("user")
            if user and not Membership.objects.filter(facility=request.facility, user=user, status="ACTIVE").exists():
                raise serializers.ValidationError({"user": "Linked user must have an active membership in this facility."})
        if attrs.get("end_date") and attrs.get("hire_date") and attrs["end_date"] < attrs["hire_date"]:
            raise serializers.ValidationError({"end_date": "Employment end date cannot precede hire date."})
        return attrs

class EmploymentContractSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmploymentContract
        fields = ["id", "employee", "contract_number", "start_date", "end_date", "pay_frequency", "base_pay", "currency_code", "status", "approved_by", "approved_at", "created_at"]
        read_only_fields = ["id", "status", "approved_by", "approved_at", "created_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        employee = attrs.get("employee")
        if request and employee and employee.facility_id != request.facility.id:
            raise serializers.ValidationError({"employee": "Employee belongs to another facility."})
        if attrs.get("end_date") and attrs.get("start_date") and attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": "Contract end date cannot precede its start date."})
        return attrs

class WorkShiftSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkShift
        fields = ["id", "code", "name", "start_time", "end_time", "grace_minutes", "active"]
        read_only_fields = ["id"]

class ShiftAssignmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ShiftAssignment
        fields = ["id", "employee", "shift", "shift_date", "status", "assigned_by", "created_at"]
        read_only_fields = ["id", "status", "assigned_by", "created_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        if request:
            if attrs["employee"].facility_id != request.facility.id or attrs["shift"].facility_id != request.facility.id:
                raise serializers.ValidationError("Employee and shift must belong to the selected facility.")
            if not attrs["shift"].active:
                raise serializers.ValidationError({"shift": "Cannot assign an inactive shift."})
        return attrs

class AttendanceRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = AttendanceRecord
        fields = ["id", "employee", "assignment", "attendance_date", "check_in", "check_out", "status", "notes", "recorded_by", "recorded_at"]
        read_only_fields = ["id", "recorded_by", "recorded_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        employee, assignment = attrs.get("employee"), attrs.get("assignment")
        if request and employee and employee.facility_id != request.facility.id:
            raise serializers.ValidationError({"employee": "Employee belongs to another facility."})
        if assignment and (assignment.employee_id != employee.id or assignment.facility_id != request.facility.id):
            raise serializers.ValidationError({"assignment": "Assignment must belong to this employee and facility."})
        if attrs.get("check_out") and attrs.get("check_in") and attrs["check_out"] < attrs["check_in"]:
            raise serializers.ValidationError({"check_out": "Check-out cannot precede check-in."})
        return attrs

class LeaveRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = LeaveRequest
        fields = ["id", "employee", "leave_type", "start_date", "end_date", "reason", "status", "reviewed_by", "reviewed_at", "review_notes", "created_at"]
        read_only_fields = ["id", "status", "reviewed_by", "reviewed_at", "review_notes", "created_at"]
    def validate(self, attrs):
        request = self.context.get("request")
        employee = attrs.get("employee")
        if request and employee and employee.facility_id != request.facility.id:
            raise serializers.ValidationError({"employee": "Employee belongs to another facility."})
        if attrs.get("end_date") and attrs.get("start_date") and attrs["end_date"] < attrs["start_date"]:
            raise serializers.ValidationError({"end_date": "Leave end date cannot precede start date."})
        if not attrs.get("reason", "").strip():
            raise serializers.ValidationError({"reason": "A reason is required."})
        return attrs


class PayrollRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = PayrollRule
        fields = ["id","code","name","rate_percent","fixed_amount","basis","employer_contribution","effective_from","effective_to","active","created_at"]
        read_only_fields = ["id","created_at"]
    def validate(self, attrs):
        if attrs.get("rate_percent", Decimal("0")) == 0 and attrs.get("fixed_amount", Decimal("0")) == 0:
            raise serializers.ValidationError("Set a non-zero percentage or fixed amount.")
        if attrs.get("effective_to") and attrs.get("effective_from") and attrs["effective_to"] < attrs["effective_from"]:
            raise serializers.ValidationError({"effective_to":"Effective end date cannot precede the start date."})
        return attrs


class PayrollDeductionLineSerializer(serializers.ModelSerializer):
    rule_code = serializers.CharField(source="rule.code", read_only=True)
    rule_name = serializers.CharField(source="rule.name", read_only=True)
    class Meta:
        model = PayrollDeductionLine
        fields = ["id","rule_code","rule_name","calculation_base","rate_percent","fixed_amount","amount","employer_contribution"]


class PayrollItemSerializer(serializers.ModelSerializer):
    employee_number = serializers.CharField(source="employee.employee_number", read_only=True)
    employee_name = serializers.SerializerMethodField()
    deduction_lines = PayrollDeductionLineSerializer(many=True, read_only=True)
    class Meta:
        model = PayrollItem
        fields = ["id","employee","employee_number","employee_name","base_pay","gross_pay","employee_deductions","employer_contributions","net_pay","deduction_lines"]
    def get_employee_name(self,obj):
        return f"{obj.employee.given_name} {obj.employee.family_name}"


class PayrollRunSerializer(serializers.ModelSerializer):
    items = PayrollItemSerializer(many=True, read_only=True)
    class Meta:
        model = PayrollRun
        fields = ["id","period_start","period_end","currency_code","status","gross_total","deductions_total","employer_contributions_total","net_total","items","created_at","approved_by","approved_at"]
        read_only_fields = fields
