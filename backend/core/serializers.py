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
