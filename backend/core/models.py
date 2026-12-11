import uuid
from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone

class User(AbstractUser):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    display_name = models.CharField(max_length=180, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    def save(self, *args, **kwargs):
        if not self.display_name:
            self.display_name = self.get_full_name() or self.username
        super().save(*args, **kwargs)

class Facility(models.Model):
    class Type(models.TextChoices):
        CLINIC = "CLINIC", "Clinic"
        HEALTH_CENTRE = "HEALTH_CENTRE", "Health centre"
        GENERAL_HOSPITAL = "GENERAL_HOSPITAL", "General hospital"
        SPECIALISED_HOSPITAL = "SPECIALISED_HOSPITAL", "Specialised hospital"
        OTHER = "OTHER", "Other"
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        CLOSED = "CLOSED", "Closed"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=200)
    facility_type = models.CharField(max_length=30, choices=Type.choices)
    country_code = models.CharField(max_length=2, default="UG")
    timezone = models.CharField(max_length=64, default="Africa/Kampala")
    currency_code = models.CharField(max_length=3, default="UGX")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    def __str__(self):
        return self.name

class Role(models.Model):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    def __str__(self):
        return self.name

class Permission(models.Model):
    code = models.CharField(max_length=80, unique=True)
    description = models.CharField(max_length=240)
    def __str__(self):
        return self.code

class RolePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="grants")
    permission = models.ForeignKey(Permission, on_delete=models.CASCADE)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["role", "permission"], name="uq_role_permission")]

class Membership(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        ENDED = "ENDED", "Ended"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="facility_memberships")
    role = models.ForeignKey(Role, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "user", "role"], name="uq_facility_user_role")]

class Patient(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        MERGED = "MERGED", "Merged"
        DECEASED = "DECEASED", "Deceased"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="patients")
    medical_record_number = models.CharField(max_length=60)
    given_name = models.CharField(max_length=100)
    middle_name = models.CharField(max_length=100, blank=True)
    family_name = models.CharField(max_length=100)
    date_of_birth = models.DateField(null=True, blank=True)
    sex_at_registration = models.CharField(max_length=20, blank=True)
    phone = models.CharField(max_length=40, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=180, blank=True)
    emergency_contact_phone = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.PROTECT, related_name="registered_patients")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "medical_record_number"], name="uq_patient_facility_mrn")]
        indexes = [models.Index(fields=["facility", "family_name", "given_name"]), models.Index(fields=["facility", "phone"])]

class Department(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT)
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    status = models.CharField(max_length=20, default="ACTIVE")
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "code"], name="uq_department_facility_code")]

class Appointment(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        CONFIRMED = "CONFIRMED", "Confirmed"
        CHECKED_IN = "CHECKED_IN", "Checked in"
        IN_PROGRESS = "IN_PROGRESS", "In progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No show"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="appointments")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="appointments")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT)
    clinician = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField(null=True, blank=True)
    appointment_type = models.CharField(max_length=80)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    reason_for_visit = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_appointments")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "starts_at"]), models.Index(fields=["facility", "status", "starts_at"])]


class AuditEvent(models.Model):
    """Application audit record. Production deployment must restrict UPDATE/DELETE at DB level."""
    id = models.BigAutoField(primary_key=True)
    facility = models.ForeignKey(Facility, null=True, blank=True, on_delete=models.PROTECT, related_name="audit_events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    action = models.CharField(max_length=100)
    resource_type = models.CharField(max_length=100)
    resource_id = models.CharField(max_length=100, blank=True)
    occurred_at = models.DateTimeField(default=timezone.now, db_index=True)
    request_id = models.CharField(max_length=100, blank=True)
    source_ip = models.GenericIPAddressField(null=True, blank=True)
    reason = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "-occurred_at"]), models.Index(fields=["actor", "-occurred_at"])]


class Encounter(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        SIGNED = "SIGNED", "Signed"
        AMENDED = "AMENDED", "Amended"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="encounters")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="encounters")
    clinician = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="clinical_encounters")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN)
    chief_complaint = models.TextField()
    history_present_illness = models.TextField(blank=True)
    examination = models.TextField(blank=True)
    assessment = models.TextField(blank=True)
    plan = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    signed_at = models.DateTimeField(null=True, blank=True)
    signed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="signed_encounters")
    class Meta:
        indexes = [models.Index(fields=["facility", "-created_at"]), models.Index(fields=["patient", "-created_at"])]
    def save(self, *args, **kwargs):
        if self.pk:
            previous = type(self).objects.filter(pk=self.pk).first()
            if previous and previous.status in {self.Status.SIGNED, self.Status.AMENDED}:
                raise ValueError("Signed clinical encounters are immutable; create a documented amendment instead.")
        super().save(*args, **kwargs)


class PatientAllergy(models.Model):
    class Severity(models.TextChoices):
        MILD = "MILD", "Mild"
        MODERATE = "MODERATE", "Moderate"
        SEVERE = "SEVERE", "Severe"
        UNKNOWN = "UNKNOWN", "Unknown"
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        INACTIVE = "INACTIVE", "Inactive"
        UNVERIFIED = "UNVERIFIED", "Unverified"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="patient_allergies")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="allergies")
    allergen = models.CharField(max_length=180)
    reaction = models.TextField(blank=True)
    severity = models.CharField(max_length=20, choices=Severity.choices, default=Severity.UNKNOWN)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.UNVERIFIED)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_allergies")
    recorded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "patient", "status"])]


class ClinicalObservation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="clinical_observations")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="clinical_observations")
    encounter = models.ForeignKey(Encounter, null=True, blank=True, on_delete=models.PROTECT, related_name="observations")
    code = models.CharField(max_length=40)
    display_name = models.CharField(max_length=120)
    value = models.DecimalField(max_digits=12, decimal_places=3)
    unit = models.CharField(max_length=30, blank=True)
    observed_at = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_observations")
    notes = models.TextField(blank=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "patient", "-observed_at"]), models.Index(fields=["encounter", "code"])]

class LabTestDefinition(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="lab_test_definitions")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=160)
    specimen_type = models.CharField(max_length=80)
    default_unit = models.CharField(max_length=40, blank=True)
    reference_range = models.CharField(max_length=160, blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "code"], name="uq_lab_test_facility_code")]
        indexes = [models.Index(fields=["facility", "active", "name"])]


class LabOrder(models.Model):
    class Priority(models.TextChoices):
        ROUTINE = "ROUTINE", "Routine"
        URGENT = "URGENT", "Urgent"
        STAT = "STAT", "Immediate"
    class Status(models.TextChoices):
        ORDERED = "ORDERED", "Ordered"
        PART_COLLECTED = "PART_COLLECTED", "Partially collected"
        COLLECTED = "COLLECTED", "Collected"
        IN_PROCESS = "IN_PROCESS", "In process"
        PART_VERIFIED = "PART_VERIFIED", "Partially verified"
        VERIFIED = "VERIFIED", "Verified"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="lab_orders")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="lab_orders")
    encounter = models.ForeignKey(Encounter, null=True, blank=True, on_delete=models.PROTECT, related_name="lab_orders")
    ordered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="placed_lab_orders")
    priority = models.CharField(max_length=20, choices=Priority.choices, default=Priority.ROUTINE)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.ORDERED)
    clinical_notes = models.TextField(blank=True)
    ordered_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "status", "-ordered_at"]), models.Index(fields=["patient", "-ordered_at"])]


class LabOrderTest(models.Model):
    class Status(models.TextChoices):
        ORDERED = "ORDERED", "Ordered"
        COLLECTED = "COLLECTED", "Collected"
        IN_PROCESS = "IN_PROCESS", "In process"
        RESULTED = "RESULTED", "Result entered"
        VERIFIED = "VERIFIED", "Verified"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(LabOrder, on_delete=models.PROTECT, related_name="tests")
    test_definition = models.ForeignKey(LabTestDefinition, on_delete=models.PROTECT)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ORDERED)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["order", "test_definition"], name="uq_lab_order_test")]


class LabSpecimen(models.Model):
    class Status(models.TextChoices):
        COLLECTED = "COLLECTED", "Collected"
        RECEIVED = "RECEIVED", "Received by laboratory"
        REJECTED = "REJECTED", "Rejected"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="lab_specimens")
    order = models.ForeignKey(LabOrder, on_delete=models.PROTECT, related_name="specimens")
    accession_number = models.CharField(max_length=64)
    specimen_type = models.CharField(max_length=80)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.COLLECTED)
    collected_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="collected_specimens")
    collected_at = models.DateTimeField(default=timezone.now)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="received_specimens")
    received_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "accession_number"], name="uq_lab_specimen_accession")]
        indexes = [models.Index(fields=["facility", "status", "-collected_at"])]


class LabResult(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ENTERED = "ENTERED", "Entered"
        VERIFIED = "VERIFIED", "Verified"
        AMENDED = "AMENDED", "Amended"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="lab_results")
    order_test = models.ForeignKey(LabOrderTest, on_delete=models.PROTECT, related_name="results")
    specimen = models.ForeignKey(LabSpecimen, null=True, blank=True, on_delete=models.PROTECT, related_name="results")
    result_value = models.TextField()
    unit = models.CharField(max_length=40, blank=True)
    reference_range = models.CharField(max_length=160, blank=True)
    abnormal_flag = models.CharField(max_length=20, blank=True)
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default="ENTERED")
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="entered_lab_results")
    entered_at = models.DateTimeField(auto_now_add=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="verified_lab_results")
    verified_at = models.DateTimeField(null=True, blank=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "status", "-entered_at"])]


class ChartOfAccount(models.Model):
    class AccountType(models.TextChoices):
        ASSET = "ASSET", "Asset"
        LIABILITY = "LIABILITY", "Liability"
        EQUITY = "EQUITY", "Equity"
        REVENUE = "REVENUE", "Revenue"
        EXPENSE = "EXPENSE", "Expense"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="chart_of_accounts")
    code = models.CharField(max_length=32)
    name = models.CharField(max_length=160)
    account_type = models.CharField(max_length=20, choices=AccountType.choices)
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    allow_posting = models.BooleanField(default=True)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "code"], name="uq_account_facility_code")]
        indexes = [models.Index(fields=["facility", "account_type", "active"])]


class AccountingPeriod(models.Model):
    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        CLOSED = "CLOSED", "Closed"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="accounting_periods")
    name = models.CharField(max_length=80)
    start_date = models.DateField()
    end_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.OPEN)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="closed_accounting_periods")
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "name"], name="uq_period_facility_name"),
            models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="ck_period_dates_valid"),
        ]
        indexes = [models.Index(fields=["facility", "start_date", "end_date"])]


class JournalEntry(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        POSTED = "POSTED", "Posted"
        REVERSED = "REVERSED", "Reversed"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="journal_entries")
    period = models.ForeignKey(AccountingPeriod, on_delete=models.PROTECT, related_name="journal_entries")
    entry_number = models.CharField(max_length=64)
    entry_date = models.DateField()
    description = models.TextField()
    source_type = models.CharField(max_length=60, blank=True)
    source_id = models.CharField(max_length=100, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_journal_entries")
    created_at = models.DateTimeField(auto_now_add=True)
    posted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="posted_journal_entries")
    posted_at = models.DateTimeField(null=True, blank=True)
    reversal_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="reversals")
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "entry_number"], name="uq_journal_facility_number"), models.UniqueConstraint(fields=["facility", "source_type", "source_id"], condition=models.Q(source_type__gt="", source_id__gt=""), name="uq_journal_source_event")]
        indexes = [models.Index(fields=["facility", "status", "entry_date"]), models.Index(fields=["facility", "entry_date"])]


class JournalLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    entry = models.ForeignKey(JournalEntry, on_delete=models.PROTECT, related_name="lines")
    account = models.ForeignKey(ChartOfAccount, on_delete=models.PROTECT, related_name="journal_lines")
    debit_amount = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    credit_amount = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    description = models.CharField(max_length=240, blank=True)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(debit_amount__gte=0), name="ck_journal_debit_nonnegative"),
            models.CheckConstraint(condition=models.Q(credit_amount__gte=0), name="ck_journal_credit_nonnegative"),
            models.CheckConstraint(condition=(models.Q(debit_amount__gt=0, credit_amount=0) | models.Q(credit_amount__gt=0, debit_amount=0)), name="ck_journal_line_one_side"),
        ]
        indexes = [models.Index(fields=["account", "entry"])]


class FinancialAccountMapping(models.Model):
    """Facility-approved debit/credit accounts for automatic source-event posting."""
    class Event(models.TextChoices):
        INVOICE_ISSUED = "INVOICE_ISSUED", "Invoice issued"
        PAYMENT_CASH = "PAYMENT_CASH", "Cash payment"
        PAYMENT_MOBILE_MONEY = "PAYMENT_MOBILE_MONEY", "Mobile money payment"
        PAYMENT_CARD = "PAYMENT_CARD", "Card payment"
        PAYMENT_BANK_TRANSFER = "PAYMENT_BANK_TRANSFER", "Bank transfer payment"
        PAYMENT_INSURANCE = "PAYMENT_INSURANCE", "Insurance payment"
        PAYMENT_OTHER = "PAYMENT_OTHER", "Other payment"
        PAYMENT_REFUND = "PAYMENT_REFUND", "Payment refund"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="financial_account_mappings")
    event_type = models.CharField(max_length=32, choices=Event.choices)
    debit_account = models.ForeignKey(ChartOfAccount, on_delete=models.PROTECT, related_name="debit_event_mappings")
    credit_account = models.ForeignKey(ChartOfAccount, on_delete=models.PROTECT, related_name="credit_event_mappings")
    active = models.BooleanField(default=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="updated_financial_mappings")
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "event_type"], name="uq_fin_map_fac_event")]
        indexes = [models.Index(fields=["facility", "active"], name="core_fam_fac_active_idx")]


class EmployeeProfile(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        ON_LEAVE = "ON_LEAVE", "On leave"
        SUSPENDED = "SUSPENDED", "Suspended"
        ENDED = "ENDED", "Employment ended"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="employees")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="employee_profiles")
    department = models.ForeignKey(Department, null=True, blank=True, on_delete=models.PROTECT, related_name="employees")
    employee_number = models.CharField(max_length=60)
    given_name = models.CharField(max_length=100)
    family_name = models.CharField(max_length=100)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    designation = models.CharField(max_length=120)
    employment_status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    hire_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    professional_registration = models.CharField(max_length=120, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_employee_profiles")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "employee_number"], name="uq_employee_fac_number")]
        indexes = [models.Index(fields=["facility", "employment_status"], name="core_employ_facilit_54c1e2_idx")]


class EmploymentContract(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ACTIVE = "ACTIVE", "Active"
        ENDED = "ENDED", "Ended"
    class PayFrequency(models.TextChoices):
        MONTHLY = "MONTHLY", "Monthly"
        WEEKLY = "WEEKLY", "Weekly"
        DAILY = "DAILY", "Daily"
        HOURLY = "HOURLY", "Hourly"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="employment_contracts")
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.PROTECT, related_name="contracts")
    contract_number = models.CharField(max_length=64)
    start_date = models.DateField()
    end_date = models.DateField(null=True, blank=True)
    pay_frequency = models.CharField(max_length=12, choices=PayFrequency.choices, default=PayFrequency.MONTHLY)
    base_pay = models.DecimalField(max_digits=18, decimal_places=2)
    currency_code = models.CharField(max_length=3, default="UGX")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="approved_employment_contracts")
    approved_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_employment_contracts")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "contract_number"], name="uq_contract_fac_number"), models.CheckConstraint(condition=models.Q(base_pay__gte=0), name="ck_contract_pay_nonnegative"), models.CheckConstraint(condition=models.Q(end_date__isnull=True) | models.Q(end_date__gte=models.F("start_date")), name="ck_contract_dates_valid")]


class WorkShift(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="work_shifts")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=100)
    start_time = models.TimeField()
    end_time = models.TimeField()
    grace_minutes = models.PositiveSmallIntegerField(default=0)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "code"], name="uq_shift_fac_code")]


class ShiftAssignment(models.Model):
    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        CANCELLED = "CANCELLED", "Cancelled"
        COMPLETED = "COMPLETED", "Completed"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="shift_assignments")
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.PROTECT, related_name="shift_assignments")
    shift = models.ForeignKey(WorkShift, on_delete=models.PROTECT, related_name="assignments")
    shift_date = models.DateField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SCHEDULED)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_shift_assignments")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "shift", "shift_date"], name="uq_employee_shift_date")]
        indexes = [models.Index(fields=["facility", "shift_date", "status"], name="core_shift_facilit_1e2b1a_idx")]


class AttendanceRecord(models.Model):
    class Status(models.TextChoices):
        PRESENT = "PRESENT", "Present"
        LATE = "LATE", "Late"
        ABSENT = "ABSENT", "Absent"
        ON_LEAVE = "ON_LEAVE", "On leave"
        PARTIAL = "PARTIAL", "Partial attendance"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="attendance_records")
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.PROTECT, related_name="attendance_records")
    assignment = models.ForeignKey(ShiftAssignment, null=True, blank=True, on_delete=models.PROTECT, related_name="attendance_records")
    attendance_date = models.DateField()
    check_in = models.DateTimeField(null=True, blank=True)
    check_out = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PRESENT)
    notes = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_attendance")
    recorded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["employee", "attendance_date", "assignment"], name="uq_employee_attendance_shift")]
        indexes = [models.Index(fields=["facility", "attendance_date", "status"], name="core_att_fac_date_status_idx")]


class LeaveRequest(models.Model):
    class LeaveType(models.TextChoices):
        ANNUAL = "ANNUAL", "Annual"
        SICK = "SICK", "Sick"
        MATERNITY = "MATERNITY", "Maternity"
        PATERNITY = "PATERNITY", "Paternity"
        COMPASSIONATE = "COMPASSIONATE", "Compassionate"
        UNPAID = "UNPAID", "Unpaid"
        OTHER = "OTHER", "Other"
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="leave_requests")
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.PROTECT, related_name="leave_requests")
    leave_type = models.CharField(max_length=16, choices=LeaveType.choices)
    start_date = models.DateField()
    end_date = models.DateField()
    reason = models.TextField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="reviewed_leave_requests")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(end_date__gte=models.F("start_date")), name="ck_leave_dates_valid")]
        indexes = [models.Index(fields=["facility", "status", "start_date"], name="core_leave_fac_status_idx")]


class InventoryItem(models.Model):
    class Category(models.TextChoices):
        MEDICINE = "MEDICINE", "Medicine"
        CONSUMABLE = "CONSUMABLE", "Clinical consumable"
        DEVICE = "DEVICE", "Medical device"
        GENERAL = "GENERAL", "General stock"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="inventory_items")
    sku = models.CharField(max_length=48)
    name = models.CharField(max_length=180)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.GENERAL)
    base_unit = models.CharField(max_length=32)
    reorder_level = models.DecimalField(max_digits=16, decimal_places=3, default=0)
    requires_prescription = models.BooleanField(default=False)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "sku"], name="uq_inventory_item_facility_sku")]
        indexes = [models.Index(fields=["facility", "category", "active"])]


class StockLocation(models.Model):
    class LocationType(models.TextChoices):
        MAIN_STORE = "MAIN_STORE", "Main store"
        PHARMACY = "PHARMACY", "Pharmacy"
        WARD = "WARD", "Ward"
        LABORATORY = "LABORATORY", "Laboratory"
        OTHER = "OTHER", "Other"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="stock_locations")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    location_type = models.CharField(max_length=20, choices=LocationType.choices, default=LocationType.OTHER)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "code"], name="uq_stock_location_facility_code")]


class StockBatch(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="stock_batches")
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="batches")
    batch_number = models.CharField(max_length=80)
    expiry_date = models.DateField(null=True, blank=True)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=2)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "item", "batch_number"], name="uq_stock_batch_item_number")]
        indexes = [models.Index(fields=["facility", "item", "expiry_date"])]


class StockMovement(models.Model):
    class Direction(models.TextChoices):
        IN = "IN", "Stock in"
        OUT = "OUT", "Stock out"
    class MovementType(models.TextChoices):
        RECEIPT = "RECEIPT", "Goods receipt"
        ISSUE = "ISSUE", "Issue"
        TRANSFER_IN = "TRANSFER_IN", "Transfer in"
        TRANSFER_OUT = "TRANSFER_OUT", "Transfer out"
        ADJUSTMENT_IN = "ADJUSTMENT_IN", "Positive adjustment"
        ADJUSTMENT_OUT = "ADJUSTMENT_OUT", "Negative adjustment"
        WASTAGE = "WASTAGE", "Wastage"
        RETURN = "RETURN", "Return"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="stock_movements")
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="stock_movements")
    batch = models.ForeignKey(StockBatch, on_delete=models.PROTECT, related_name="movements")
    location = models.ForeignKey(StockLocation, on_delete=models.PROTECT, related_name="movements")
    direction = models.CharField(max_length=8, choices=Direction.choices)
    movement_type = models.CharField(max_length=20, choices=MovementType.choices)
    quantity = models.DecimalField(max_digits=16, decimal_places=3)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=2)
    reference_type = models.CharField(max_length=60, blank=True)
    reference_id = models.CharField(max_length=100, blank=True)
    reason = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="stock_movements")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gt=0), name="ck_stock_movement_quantity_positive")]
        indexes = [models.Index(fields=["facility", "item", "location", "-created_at"]), models.Index(fields=["batch", "location", "-created_at"])]


class MedicationOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        PARTIALLY_DISPENSED = "PARTIALLY_DISPENSED", "Partially dispensed"
        DISPENSED = "DISPENSED", "Dispensed"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="medication_orders")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="medication_orders")
    encounter = models.ForeignKey(Encounter, null=True, blank=True, on_delete=models.PROTECT, related_name="medication_orders")
    prescription_number = models.CharField(max_length=64)
    prescriber = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="prescribed_medication_orders")
    status = models.CharField(max_length=24, choices=Status.choices, default="DRAFT")
    clinical_notes = models.TextField(blank=True)
    allergy_reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="allergy_reviewed_medication_orders")
    allergy_reviewed_at = models.DateTimeField(null=True, blank=True)
    allergy_review_notes = models.TextField(blank=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "prescription_number"], name="uq_prescription_facility_number")]
        indexes = [models.Index(fields=["facility", "status", "-created_at"], name="core_medica_facilit_a8e148_idx"), models.Index(fields=["patient", "-created_at"], name="core_medica_patient_698870_idx")]


class MedicationOrderLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(MedicationOrder, on_delete=models.PROTECT, related_name="lines")
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="prescription_lines")
    dose = models.CharField(max_length=100)
    route = models.CharField(max_length=40)
    frequency = models.CharField(max_length=100)
    duration_days = models.PositiveSmallIntegerField(null=True, blank=True)
    quantity_prescribed = models.DecimalField(max_digits=16, decimal_places=3)
    quantity_dispensed = models.DecimalField(max_digits=16, decimal_places=3, default=0)
    instructions = models.TextField(blank=True)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity_prescribed__gt=0), name="ck_prescribed_quantity_positive"),
            models.CheckConstraint(condition=models.Q(quantity_dispensed__gte=0), name="ck_dispensed_quantity_nonnegative"),
        ]


class MedicationDispense(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order_line = models.ForeignKey(MedicationOrderLine, on_delete=models.PROTECT, related_name="dispenses")
    batch = models.ForeignKey(StockBatch, on_delete=models.PROTECT, related_name="medication_dispenses")
    location = models.ForeignKey(StockLocation, on_delete=models.PROTECT, related_name="medication_dispenses")
    stock_movement = models.OneToOneField(StockMovement, on_delete=models.PROTECT, related_name="medication_dispense")
    quantity = models.DecimalField(max_digits=16, decimal_places=3)
    dispensed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="medication_dispenses")
    dispensed_at = models.DateTimeField(auto_now_add=True)


class Ward(models.Model):
    class WardType(models.TextChoices):
        GENERAL = "GENERAL", "General"
        MATERNITY = "MATERNITY", "Maternity"
        PAEDIATRIC = "PAEDIATRIC", "Paediatric"
        SURGICAL = "SURGICAL", "Surgical"
        ICU = "ICU", "Intensive care"
        OTHER = "OTHER", "Other"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="wards")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    ward_type = models.CharField(max_length=20, choices=WardType.choices, default=WardType.GENERAL)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "code"], name="uq_ward_facility_code")]


class Bed(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        OCCUPIED = "OCCUPIED", "Occupied"
        MAINTENANCE = "MAINTENANCE", "Maintenance"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="beds")
    ward = models.ForeignKey(Ward, on_delete=models.PROTECT, related_name="beds")
    bed_number = models.CharField(max_length=40)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    active = models.BooleanField(default=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["ward", "bed_number"], name="uq_bed_ward_number")]


class Admission(models.Model):
    class Status(models.TextChoices):
        ADMITTED = "ADMITTED", "Admitted"
        DISCHARGED = "DISCHARGED", "Discharged"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="admissions")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="admissions")
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="admissions")
    admission_number = models.CharField(max_length=64)
    admitted_at = models.DateTimeField(default=timezone.now)
    admission_reason = models.TextField()
    attending_clinician = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="inpatient_admissions")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ADMITTED)
    discharged_at = models.DateTimeField(null=True, blank=True)
    discharge_summary = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_admissions")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "admission_number"], name="uq_admission_facility_number"),
            models.UniqueConstraint(fields=["patient"], condition=models.Q(status="ADMITTED"), name="uq_patient_one_active_admission"),
            models.UniqueConstraint(fields=["bed"], condition=models.Q(status="ADMITTED"), name="uq_bed_one_active_admission"),
        ]



class BedTransfer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="bed_transfers")
    admission = models.ForeignKey(Admission, on_delete=models.PROTECT, related_name="transfers")
    from_bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="transfers_out")
    to_bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="transfers_in")
    reason = models.TextField()
    transferred_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    transferred_at = models.DateTimeField(auto_now_add=True)


class Invoice(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially paid"
        PAID = "PAID", "Paid"
        VOID = "VOID", "Void"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="invoices")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="invoices")
    invoice_number = models.CharField(max_length=64)
    issued_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_invoices")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "invoice_number"], name="uq_invoice_facility_number")]
        indexes = [models.Index(fields=["facility", "status", "-created_at"], name="core_invoic_facilit_b8adcf_idx"), models.Index(fields=["patient", "-created_at"], name="core_invoic_patient_8c4bb1_idx")]
        indexes = [models.Index(fields=["facility", "status", "-created_at"]), models.Index(fields=["patient", "-created_at"])]


class InvoiceLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="lines")
    service_code = models.CharField(max_length=60, blank=True)
    description = models.CharField(max_length=240)
    quantity = models.DecimalField(max_digits=14, decimal_places=3)
    unit_price = models.DecimalField(max_digits=18, decimal_places=2)
    line_total = models.DecimalField(max_digits=20, decimal_places=2)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gt=0), name="ck_invoice_line_qty_positive"),
            models.CheckConstraint(condition=models.Q(unit_price__gte=0), name="ck_invoice_line_price_nonnegative"),
            models.CheckConstraint(condition=models.Q(line_total__gte=0), name="ck_invoice_line_total_nonnegative"),
        ]


class PatientPayment(models.Model):
    class Method(models.TextChoices):
        CASH = "CASH", "Cash"
        MOBILE_MONEY = "MOBILE_MONEY", "Mobile money"
        CARD = "CARD", "Card"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank transfer"
        INSURANCE = "INSURANCE", "Insurance"
        OTHER = "OTHER", "Other"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="patient_payments")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="payments")
    receipt_number = models.CharField(max_length=64)
    idempotency_key = models.CharField(max_length=100)
    amount = models.DecimalField(max_digits=20, decimal_places=2)
    method = models.CharField(max_length=20, choices=Method.choices)
    reference = models.CharField(max_length=120, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="received_patient_payments")
    received_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "receipt_number"], name="uq_payment_facility_receipt"),
            models.UniqueConstraint(fields=["facility", "idempotency_key"], name="uq_payment_facility_idempotency"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="ck_patient_payment_positive"),
        ]
        indexes = [models.Index(fields=["facility", "-received_at"], name="core_payment_fac_received_idx"), models.Index(fields=["invoice", "-received_at"], name="core_pay_inv_rcv_idx")]


class PaymentRefund(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="payment_refunds")
    payment = models.ForeignKey(PatientPayment, on_delete=models.PROTECT, related_name="refunds")
    refund_number = models.CharField(max_length=64)
    amount = models.DecimalField(max_digits=20, decimal_places=2)
    reason = models.TextField()
    refunded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="issued_payment_refunds")
    refunded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "refund_number"], name="uq_refund_facility_number"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="ck_payment_refund_positive"),
        ]


class InsuranceProvider(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="insurance_providers")
    name = models.CharField(max_length=180)
    provider_code = models.CharField(max_length=60)
    contact_email = models.EmailField(blank=True)
    contact_phone = models.CharField(max_length=40, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "provider_code"], name="uq_insurer_facility_code")]
        ordering = ["name"]


class InsurancePolicy(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="insurance_policies")
    provider = models.ForeignKey(InsuranceProvider, on_delete=models.PROTECT, related_name="policies")
    policy_number = models.CharField(max_length=100)
    member_number = models.CharField(max_length=100, blank=True)
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="insurance_policies")
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)
    coverage_limit = models.DecimalField(max_digits=18, decimal_places=2, null=True, blank=True)
    active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "provider", "policy_number"], name="uq_policy_facility_provider_number")]
        indexes = [models.Index(fields=["facility", "patient", "active"], name="core_policy_fac_pat_active_idx")]


class InsuranceClaim(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        SUBMITTED = "SUBMITTED", "Submitted"
        ACCEPTED = "ACCEPTED", "Accepted"
        PARTIALLY_APPROVED = "PARTIALLY_APPROVED", "Partially approved"
        REJECTED = "REJECTED", "Rejected"
        PARTIALLY_SETTLED = "PARTIALLY_SETTLED", "Partially settled"
        SETTLED = "SETTLED", "Settled"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="insurance_claims")
    policy = models.ForeignKey(InsurancePolicy, on_delete=models.PROTECT, related_name="claims")
    invoice = models.ForeignKey(Invoice, on_delete=models.PROTECT, related_name="insurance_claims")
    claim_number = models.CharField(max_length=80)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    submitted_at = models.DateTimeField(null=True, blank=True)
    decision_at = models.DateTimeField(null=True, blank=True)
    claimed_amount = models.DecimalField(max_digits=18, decimal_places=2)
    approved_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    insurer_reference = models.CharField(max_length=120, blank=True)
    decision_notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_insurance_claims")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "claim_number"], name="uq_claim_facility_number"),
            models.CheckConstraint(condition=models.Q(claimed_amount__gt=0), name="ck_claim_amount_positive"),
            models.CheckConstraint(condition=models.Q(approved_amount__gte=0), name="ck_claim_approved_nonnegative"),
        ]
        indexes = [models.Index(fields=["facility", "status", "-created_at"], name="core_claim_fac_status_idx")]


class InsuranceClaimSettlement(models.Model):
    class Method(models.TextChoices):
        BANK_TRANSFER = "BANK_TRANSFER", "Bank transfer"
        MOBILE_MONEY = "MOBILE_MONEY", "Mobile money"
        CHEQUE = "CHEQUE", "Cheque"
        OTHER = "OTHER", "Other"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="insurance_settlements")
    claim = models.ForeignKey(InsuranceClaim, on_delete=models.PROTECT, related_name="settlements")
    settlement_number = models.CharField(max_length=80)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    method = models.CharField(max_length=20, choices=Method.choices)
    reference = models.CharField(max_length=120, blank=True)
    received_at = models.DateTimeField(default=timezone.now)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="recorded_insurance_settlements")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "settlement_number"], name="uq_ins_settle_fac_number"),
            models.CheckConstraint(condition=models.Q(amount__gt=0), name="ck_ins_settlement_positive"),
        ]
        indexes = [models.Index(fields=["facility", "-received_at"], name="core_ins_set_fac_received_idx")]


class Supplier(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="suppliers")
    supplier_code = models.CharField(max_length=60)
    name = models.CharField(max_length=180)
    contact_name = models.CharField(max_length=120, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    address = models.TextField(blank=True)
    tax_identifier = models.CharField(max_length=80, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "supplier_code"], name="uq_supplier_facility_code")]
        ordering = ["name"]


class PurchaseOrder(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        APPROVED = "APPROVED", "Approved"
        PARTIALLY_RECEIVED = "PARTIALLY_RECEIVED", "Partially received"
        RECEIVED = "RECEIVED", "Received"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="purchase_orders")
    supplier = models.ForeignKey(Supplier, on_delete=models.PROTECT, related_name="purchase_orders")
    order_number = models.CharField(max_length=80)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT)
    order_date = models.DateField(default=timezone.localdate)
    expected_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_purchase_orders")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="approved_purchase_orders")
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "order_number"], name="uq_po_facility_number")]
        indexes = [models.Index(fields=["facility", "status", "-created_at"], name="core_po_fac_status_idx")]


class PurchaseOrderLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="lines")
    item = models.ForeignKey(InventoryItem, on_delete=models.PROTECT, related_name="purchase_order_lines")
    description = models.CharField(max_length=240, blank=True)
    quantity_ordered = models.DecimalField(max_digits=16, decimal_places=3)
    quantity_received = models.DecimalField(max_digits=16, decimal_places=3, default=0)
    unit_cost = models.DecimalField(max_digits=18, decimal_places=2)
    class Meta:
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity_ordered__gt=0), name="ck_po_line_qty_positive"),
            models.CheckConstraint(condition=models.Q(quantity_received__gte=0), name="ck_po_line_received_nonnegative"),
            models.CheckConstraint(condition=models.Q(unit_cost__gte=0), name="ck_po_line_cost_nonnegative"),
        ]


class GoodsReceipt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="goods_receipts")
    purchase_order = models.ForeignKey(PurchaseOrder, on_delete=models.PROTECT, related_name="goods_receipts")
    location = models.ForeignKey(StockLocation, on_delete=models.PROTECT, related_name="goods_receipts")
    receipt_number = models.CharField(max_length=80)
    supplier_delivery_reference = models.CharField(max_length=120, blank=True)
    received_at = models.DateTimeField(default=timezone.now)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="goods_receipts")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["facility", "receipt_number"], name="uq_grn_facility_number")]
        indexes = [models.Index(fields=["facility", "-received_at"], name="core_grn_fac_received_idx")]


class GoodsReceiptLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    goods_receipt = models.ForeignKey(GoodsReceipt, on_delete=models.PROTECT, related_name="lines")
    purchase_order_line = models.ForeignKey(PurchaseOrderLine, on_delete=models.PROTECT, related_name="receipt_lines")
    stock_batch = models.ForeignKey(StockBatch, on_delete=models.PROTECT, related_name="goods_receipt_lines")
    quantity_received = models.DecimalField(max_digits=16, decimal_places=3)
    class Meta:
        constraints = [models.CheckConstraint(condition=models.Q(quantity_received__gt=0), name="ck_grn_line_qty_positive")]


class NursingCarePlan(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="nursing_care_plans")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="nursing_care_plans")
    admission = models.ForeignKey(Admission, null=True, blank=True, on_delete=models.PROTECT, related_name="nursing_care_plans")
    encounter = models.ForeignKey(Encounter, null=True, blank=True, on_delete=models.PROTECT, related_name="nursing_care_plans")
    problem_or_need = models.CharField(max_length=240)
    goals = models.TextField()
    interventions = models.TextField()
    review_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_nursing_care_plans")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "patient", "status"], name="core_ncp_fac_pat_st_idx")]


class NursingCareTask(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        COMPLETED = "COMPLETED", "Completed"
        NOT_DONE = "NOT_DONE", "Not done"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    care_plan = models.ForeignKey(NursingCarePlan, on_delete=models.PROTECT, related_name="tasks")
    description = models.CharField(max_length=240)
    due_at = models.DateTimeField(null=True, blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="assigned_nursing_tasks")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    outcome = models.TextField(blank=True)
    completed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="completed_nursing_tasks")
    completed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class NursingNote(models.Model):
    class NoteType(models.TextChoices):
        ASSESSMENT = "ASSESSMENT", "Assessment"
        PROGRESS = "PROGRESS", "Progress"
        HANDOVER = "HANDOVER", "Shift handover"
        ESCALATION = "ESCALATION", "Escalation"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="nursing_notes")
    patient = models.ForeignKey(Patient, on_delete=models.PROTECT, related_name="nursing_notes")
    admission = models.ForeignKey(Admission, null=True, blank=True, on_delete=models.PROTECT, related_name="nursing_notes")
    note_type = models.CharField(max_length=16, choices=NoteType.choices)
    note = models.TextField()
    escalation_required = models.BooleanField(default=False)
    escalation_details = models.TextField(blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="nursing_notes")
    recorded_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        indexes = [models.Index(fields=["facility", "patient", "-recorded_at"], name="core_nn_fac_pat_dt_idx")]


class MedicationAdministration(models.Model):
    class Status(models.TextChoices):
        GIVEN = "GIVEN", "Given"
        OMITTED = "OMITTED", "Omitted"
        REFUSED = "REFUSED", "Refused"
        HELD = "HELD", "Held"
        NOT_GIVEN = "NOT_GIVEN", "Not given"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="medication_administrations")
    order_line = models.ForeignKey(MedicationOrderLine, on_delete=models.PROTECT, related_name="administrations")
    scheduled_at = models.DateTimeField()
    administered_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices)
    dose_administered = models.CharField(max_length=100, blank=True)
    route = models.CharField(max_length=40, blank=True)
    reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    administered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="medication_administration_records")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [models.UniqueConstraint(fields=["order_line", "scheduled_at"], name="uq_mar_orderline_schedule")]
        indexes = [models.Index(fields=["facility", "scheduled_at", "status"], name="core_mar_fac_schedule_idx")]


class PayrollRule(models.Model):
    """Facility-configured, effective-dated payroll deduction/contribution rule.

    Rates are deliberately configured by the facility's authorised finance team.
    Musawu does not ship unverified Uganda tax/NSSF rates.
    """
    class Basis(models.TextChoices):
        BASE_PAY = "BASE_PAY", "Contract base pay"
        GROSS_PAY = "GROSS_PAY", "Gross pay"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="payroll_rules")
    code = models.CharField(max_length=40)
    name = models.CharField(max_length=120)
    rate_percent = models.DecimalField(max_digits=7, decimal_places=4, default=0)
    fixed_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    basis = models.CharField(max_length=12, choices=Basis.choices, default=Basis.BASE_PAY)
    employer_contribution = models.BooleanField(default=False)
    effective_from = models.DateField()
    effective_to = models.DateField(null=True, blank=True)
    active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_payroll_rules")
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "code", "effective_from"], name="uq_pay_rule_fac_code_from"),
            models.CheckConstraint(condition=models.Q(rate_percent__gte=0) & models.Q(rate_percent__lte=100), name="ck_pay_rule_rate_range"),
            models.CheckConstraint(condition=models.Q(fixed_amount__gte=0), name="ck_pay_rule_fixed_nonneg"),
            models.CheckConstraint(condition=models.Q(effective_to__isnull=True) | models.Q(effective_to__gte=models.F("effective_from")), name="ck_pay_rule_dates"),
        ]
        indexes = [models.Index(fields=["facility", "active", "effective_from"], name="core_pay_rule_fac_eff_idx")]


class PayrollRun(models.Model):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        APPROVED = "APPROVED", "Approved"
        PAID = "PAID", "Paid"
        CANCELLED = "CANCELLED", "Cancelled"
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="payroll_runs")
    period_start = models.DateField()
    period_end = models.DateField()
    currency_code = models.CharField(max_length=3, default="UGX")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.DRAFT)
    gross_total = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    deductions_total = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    employer_contributions_total = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    net_total = models.DecimalField(max_digits=20, decimal_places=2, default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="created_payroll_runs")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="approved_payroll_runs")
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["facility", "period_start", "period_end"], name="uq_pay_run_fac_period"),
            models.CheckConstraint(condition=models.Q(period_end__gte=models.F("period_start")), name="ck_pay_run_dates"),
        ]
        indexes = [models.Index(fields=["facility", "status", "period_start"], name="core_pay_run_fac_st_idx")]


class PayrollItem(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payroll_run = models.ForeignKey(PayrollRun, on_delete=models.PROTECT, related_name="items")
    employee = models.ForeignKey(EmployeeProfile, on_delete=models.PROTECT, related_name="payroll_items")
    base_pay = models.DecimalField(max_digits=18, decimal_places=2)
    gross_pay = models.DecimalField(max_digits=18, decimal_places=2)
    employee_deductions = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    employer_contributions = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    net_pay = models.DecimalField(max_digits=18, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["payroll_run", "employee"], name="uq_pay_item_run_emp"),
            models.CheckConstraint(condition=models.Q(base_pay__gte=0) & models.Q(gross_pay__gte=0) & models.Q(employee_deductions__gte=0) & models.Q(employer_contributions__gte=0) & models.Q(net_pay__gte=0), name="ck_pay_item_nonnegative"),
        ]


class PayrollDeductionLine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    payroll_item = models.ForeignKey(PayrollItem, on_delete=models.PROTECT, related_name="deduction_lines")
    rule = models.ForeignKey(PayrollRule, on_delete=models.PROTECT, related_name="payroll_lines")
    calculation_base = models.DecimalField(max_digits=18, decimal_places=2)
    rate_percent = models.DecimalField(max_digits=7, decimal_places=4, default=0)
    fixed_amount = models.DecimalField(max_digits=18, decimal_places=2, default=0)
    amount = models.DecimalField(max_digits=18, decimal_places=2)
    employer_contribution = models.BooleanField(default=False)
    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["payroll_item", "rule"], name="uq_pay_line_item_rule"),
            models.CheckConstraint(condition=models.Q(calculation_base__gte=0) & models.Q(rate_percent__gte=0) & models.Q(fixed_amount__gte=0) & models.Q(amount__gte=0), name="ck_pay_line_nonnegative"),
        ]
