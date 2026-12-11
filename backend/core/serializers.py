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
