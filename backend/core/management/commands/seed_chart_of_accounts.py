from django.core.management.base import BaseCommand, CommandError
from core.models import Facility, ChartOfAccount


STANDARD_ACCOUNTS = [
    ("1000", "Cash on hand", "ASSET"),
    ("1010", "Bank accounts", "ASSET"),
    ("1100", "Patient and insurer receivables", "ASSET"),
    ("1200", "Pharmacy inventory", "ASSET"),
    ("1210", "Laboratory consumables inventory", "ASSET"),
    ("1500", "Medical equipment and furniture", "ASSET"),
    ("1590", "Accumulated depreciation", "ASSET"),
    ("2000", "Trade and supplier payables", "LIABILITY"),
    ("2100", "Payroll payable", "LIABILITY"),
    ("2200", "Tax and statutory deductions payable", "LIABILITY"),
    ("2300", "Patient deposits and advances", "LIABILITY"),
    ("3000", "Owner or institutional capital", "EQUITY"),
    ("3100", "Retained earnings", "EQUITY"),
    ("4000", "Consultation and outpatient revenue", "REVENUE"),
    ("4010", "Laboratory and diagnostic revenue", "REVENUE"),
    ("4020", "Pharmacy and medicine sales", "REVENUE"),
    ("4030", "Inpatient and theatre revenue", "REVENUE"),
    ("4040", "Grants and donations", "REVENUE"),
    ("5000", "Staff salaries and benefits", "EXPENSE"),
    ("5010", "Medicines and clinical supplies consumed", "EXPENSE"),
    ("5020", "Laboratory consumables consumed", "EXPENSE"),
    ("5030", "Utilities and communications", "EXPENSE"),
    ("5040", "Rent and premises", "EXPENSE"),
    ("5050", "Depreciation expense", "EXPENSE"),
    ("5060", "Administration and other operating expenses", "EXPENSE"),
]


class Command(BaseCommand):
    help = "Create the standard healthcare chart of accounts for one facility."

    def add_arguments(self, parser):
        parser.add_argument("--facility", required=True, help="Facility UUID.")

    def handle(self, *args, **options):
        try:
            facility = Facility.objects.get(pk=options["facility"])
        except (Facility.DoesNotExist, ValueError):
            raise CommandError("A valid facility UUID is required.")
        created = 0
        for code, name, account_type in STANDARD_ACCOUNTS:
            _, was_created = ChartOfAccount.objects.update_or_create(
                facility=facility, code=code,
                defaults={"name": name, "account_type": account_type, "active": True, "allow_posting": True},
            )
            created += int(was_created)
        self.stdout.write(self.style.SUCCESS(
            f"Standard healthcare chart prepared for {facility.name}; {created} new accounts created."
        ))
