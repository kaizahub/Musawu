from django.core.management.base import BaseCommand
from core.models import Role, Permission, RolePermission

ROLE_DATA = {
    "PLATFORM_ADMIN": ("Platform administrator", "Platform-level platform governance."),
    "FACILITY_ADMIN": ("Facility administrator", "Facility configuration and delegated administration."),
    "CLINICIAN": ("Clinician", "Authorised clinical workflows."),
    "NURSE": ("Nurse", "Authorised nursing and patient-care workflows."),
    "LAB_TECH": ("Laboratory technologist", "Laboratory processing and verification workflows."),
    "PHARMACIST": ("Pharmacist", "Pharmacy and medicine inventory workflows."),
    "CASHIER": ("Cashier", "Authorised billing and receipt workflows."),
    "RECEPTIONIST": ("Receptionist", "Patient registration and appointment workflows."),
    "AUDITOR": ("Auditor", "Read-only audit and compliance access."),
    "ACCOUNTANT": ("Accountant", "Accounting and financial reporting workflows."),
    "STORE_MANAGER": ("Store manager", "Procurement and stock control workflows."),
    "INSURANCE_OFFICER": ("Insurance officer", "Insurance policy, claims and remittance workflows."),
}
PERMISSION_DATA = {
    "DASHBOARD.READ": "View facility operational dashboard",
    "PATIENT.READ": "Read patient demographic records",
    "PATIENT.REGISTER": "Register patients",
    "PATIENT.UPDATE": "Update patient demographics",
    "APPOINTMENT.READ": "Read appointments",
    "APPOINTMENT.CREATE": "Create appointments",
    "FINANCE.READ": "Read finance reports",
    "AUDIT.READ": "Read audit evidence",
    "CLINICAL.ENCOUNTER.READ": "Read clinical encounters",
    "CLINICAL.ENCOUNTER.CREATE": "Create clinical encounters",
    "CLINICAL.ENCOUNTER.UPDATE": "Update open clinical encounters",
    "CLINICAL.ENCOUNTER.SIGN": "Sign assigned clinical encounters",
    "CLINICAL.ALLERGY.READ": "Read patient allergy records",
    "CLINICAL.ALLERGY.CREATE": "Record patient allergies",
    "CLINICAL.OBSERVATION.READ": "Read clinical observations and vital signs",
    "CLINICAL.OBSERVATION.CREATE": "Record clinical observations and vital signs",
    "LAB.CATALOG.READ": "Read laboratory test catalogue",
    "LAB.CATALOG.MANAGE": "Manage laboratory test catalogue",
    "LAB.ORDER.READ": "Read laboratory orders",
    "LAB.ORDER.CREATE": "Create laboratory orders",
    "LAB.SPECIMEN.READ": "Read specimen tracking records",
    "LAB.SPECIMEN.COLLECT": "Collect laboratory specimens",
    "LAB.SPECIMEN.RECEIVE": "Receive specimens into laboratory",
    "LAB.RESULT.READ": "Read laboratory results",
    "LAB.RESULT.ENTER": "Enter laboratory results",
    "LAB.RESULT.VERIFY": "Independently verify laboratory results",
    "FINANCE.ACCOUNT.READ": "Read chart of accounts",
    "FINANCE.ACCOUNT.MANAGE": "Manage chart of accounts",
    "FINANCE.PERIOD.READ": "Read accounting periods",
    "FINANCE.PERIOD.MANAGE": "Manage accounting periods",
    "FINANCE.PERIOD.CLOSE": "Close accounting periods after validation",
    "FINANCE.JOURNAL.READ": "Read journal entries",
    "FINANCE.JOURNAL.CREATE": "Create draft journal entries",
    "FINANCE.JOURNAL.POST": "Post balanced journal entries",
    "FINANCE.REPORT.READ": "Read financial statements and trial balance",
    "INVENTORY.ITEM.READ": "Read inventory item catalogue",
    "INVENTORY.ITEM.MANAGE": "Manage inventory item catalogue",
    "INVENTORY.LOCATION.READ": "Read stock locations",
    "INVENTORY.LOCATION.MANAGE": "Manage stock locations",
    "INVENTORY.STOCK.READ": "Read stock balances and movements",
    "INVENTORY.STOCK.RECEIVE": "Receive stock into inventory",
    "INVENTORY.STOCK.ISSUE": "Issue stock from inventory",
    "INVENTORY.STOCK.TRANSFER": "Transfer stock between locations",
    "CLINICAL.MEDICATION.CREATE": "Create medication orders",
    "CLINICAL.MEDICATION.ISSUE": "Issue medication orders",
    "PHARMACY.ORDER.READ": "Read medication orders",
    "PHARMACY.ORDER.ALLERGY_REVIEW": "Record pharmacist allergy review",
    "PHARMACY.DISPENSE.CREATE": "Dispense medicines against issued prescriptions",
    "INPATIENT.WARD.READ": "Read ward configuration",
    "INPATIENT.WARD.MANAGE": "Create and manage wards",
    "INPATIENT.BED.READ": "Read bed availability and status",
    "INPATIENT.BED.MANAGE": "Create and manage beds",
    "INPATIENT.ADMISSION.READ": "Read inpatient admissions",
    "INPATIENT.ADMISSION.CREATE": "Admit patients to available beds",
    "INPATIENT.ADMISSION.DISCHARGE": "Discharge admitted patients",
    "INPATIENT.ADMISSION.TRANSFER": "Transfer admitted patients between beds",
    "BILLING.INVOICE.READ": "Read patient invoices",
    "BILLING.INVOICE.CREATE": "Create draft patient invoices",
    "BILLING.INVOICE.ISSUE": "Issue patient invoices",
    "BILLING.INVOICE.VOID": "Void eligible unpaid invoices",
    "BILLING.PAYMENT.READ": "Read patient payments and receipts",
    "BILLING.PAYMENT.RECEIVE": "Record patient and payer payments",
    "BILLING.REFUND.READ": "Read payment refunds",
    "BILLING.REFUND.CREATE": "Create authorised payment refunds",
    "INSURANCE.PROVIDER.READ": "Read insurance providers",
    "INSURANCE.PROVIDER.MANAGE": "Manage insurance providers",
    "INSURANCE.POLICY.READ": "Read insurance policies",
    "INSURANCE.POLICY.MANAGE": "Manage insurance policies",
    "INSURANCE.CLAIM.READ": "Read insurance claims",
    "INSURANCE.CLAIM.CREATE": "Create insurance claims",
    "INSURANCE.CLAIM.SUBMIT": "Submit insurance claims",
    "INSURANCE.CLAIM.DECIDE": "Record insurer claim decisions",
    "INSURANCE.SETTLEMENT.READ": "Read insurance settlements",
    "INSURANCE.SETTLEMENT.RECORD": "Record insurer settlements",
}

GRANTS = {
    "PLATFORM_ADMIN": set(PERMISSION_DATA),
    "FACILITY_ADMIN": set(PERMISSION_DATA),
    "CLINICIAN": {"INPATIENT.WARD.READ","INPATIENT.BED.READ","INPATIENT.ADMISSION.READ","INPATIENT.ADMISSION.CREATE","INPATIENT.ADMISSION.DISCHARGE","INPATIENT.ADMISSION.TRANSFER","DASHBOARD.READ","PATIENT.READ","PATIENT.REGISTER","PATIENT.UPDATE","APPOINTMENT.READ","APPOINTMENT.CREATE","CLINICAL.ENCOUNTER.READ","CLINICAL.ENCOUNTER.CREATE","CLINICAL.ENCOUNTER.UPDATE","CLINICAL.ENCOUNTER.SIGN","CLINICAL.ALLERGY.READ","CLINICAL.ALLERGY.CREATE","CLINICAL.OBSERVATION.READ","CLINICAL.OBSERVATION.CREATE","LAB.CATALOG.READ","LAB.ORDER.READ","LAB.ORDER.CREATE","LAB.RESULT.READ","CLINICAL.MEDICATION.CREATE","CLINICAL.MEDICATION.ISSUE","PHARMACY.ORDER.READ"},
    "NURSE": {"INPATIENT.WARD.READ","INPATIENT.BED.READ","INPATIENT.ADMISSION.READ","DASHBOARD.READ","PATIENT.READ","PATIENT.REGISTER","APPOINTMENT.READ","CLINICAL.ENCOUNTER.READ","CLINICAL.ALLERGY.READ","CLINICAL.OBSERVATION.READ","CLINICAL.OBSERVATION.CREATE"},
    "LAB_TECH": {"DASHBOARD.READ","PATIENT.READ","LAB.CATALOG.READ","LAB.ORDER.READ","LAB.SPECIMEN.READ","LAB.SPECIMEN.COLLECT","LAB.SPECIMEN.RECEIVE","LAB.RESULT.READ","LAB.RESULT.ENTER","LAB.RESULT.VERIFY"},
    "PHARMACIST": {"DASHBOARD.READ","PATIENT.READ","INVENTORY.ITEM.READ","INVENTORY.LOCATION.READ","INVENTORY.STOCK.READ","INVENTORY.STOCK.ISSUE","PHARMACY.ORDER.READ","PHARMACY.ORDER.ALLERGY_REVIEW","PHARMACY.DISPENSE.CREATE","CLINICAL.ALLERGY.READ"},
    "CASHIER": {"DASHBOARD.READ","PATIENT.READ","FINANCE.READ","BILLING.INVOICE.READ","BILLING.INVOICE.CREATE","BILLING.INVOICE.ISSUE","BILLING.PAYMENT.READ","BILLING.PAYMENT.RECEIVE","BILLING.REFUND.READ"},
    "RECEPTIONIST": {"DASHBOARD.READ","PATIENT.READ","PATIENT.REGISTER","PATIENT.UPDATE","APPOINTMENT.READ","APPOINTMENT.CREATE"},
    "AUDITOR": {"DASHBOARD.READ","PATIENT.READ","FINANCE.READ","AUDIT.READ","CLINICAL.ENCOUNTER.READ","CLINICAL.ALLERGY.READ","CLINICAL.OBSERVATION.READ","FINANCE.ACCOUNT.READ","FINANCE.PERIOD.READ","FINANCE.JOURNAL.READ","FINANCE.REPORT.READ"},
    "ACCOUNTANT": {"BILLING.INVOICE.READ","BILLING.PAYMENT.READ","BILLING.REFUND.READ","BILLING.REFUND.CREATE","DASHBOARD.READ","FINANCE.READ","AUDIT.READ","FINANCE.ACCOUNT.READ","FINANCE.ACCOUNT.MANAGE","FINANCE.PERIOD.READ","FINANCE.PERIOD.MANAGE","FINANCE.PERIOD.CLOSE","FINANCE.JOURNAL.READ","FINANCE.JOURNAL.CREATE","FINANCE.JOURNAL.POST","FINANCE.REPORT.READ"},
    "STORE_MANAGER": {"DASHBOARD.READ","INVENTORY.ITEM.READ","INVENTORY.ITEM.MANAGE","INVENTORY.LOCATION.READ","INVENTORY.LOCATION.MANAGE","INVENTORY.STOCK.READ","INVENTORY.STOCK.RECEIVE","INVENTORY.STOCK.ISSUE","INVENTORY.STOCK.TRANSFER"},
    "INSURANCE_OFFICER": {"DASHBOARD.READ","PATIENT.READ","BILLING.INVOICE.READ","INSURANCE.PROVIDER.READ","INSURANCE.PROVIDER.MANAGE","INSURANCE.POLICY.READ","INSURANCE.POLICY.MANAGE","INSURANCE.CLAIM.READ","INSURANCE.CLAIM.CREATE","INSURANCE.CLAIM.SUBMIT","INSURANCE.SETTLEMENT.READ","INSURANCE.SETTLEMENT.RECORD"},
}

class Command(BaseCommand):
    help = "Create Musawu's standard roles, permissions and initial grants."
    def handle(self, *args, **options):
        roles = {}
        for code, (name, description) in ROLE_DATA.items():
            roles[code], _ = Role.objects.update_or_create(code=code, defaults={"name": name, "description": description})
        permissions = {}
        for code, description in PERMISSION_DATA.items():
            permissions[code], _ = Permission.objects.update_or_create(code=code, defaults={"description": description})
        for role_code, permission_codes in GRANTS.items():
            for permission_code in permission_codes:
                RolePermission.objects.get_or_create(role=roles[role_code], permission=permissions[permission_code])
        self.stdout.write(self.style.SUCCESS(f"Seeded {len(roles)} roles and {len(permissions)} permissions."))
