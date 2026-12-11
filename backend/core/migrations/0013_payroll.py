# Configurable payroll rules and approval-controlled payroll runs.
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ("core", "0012_human_resources"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name="PayrollRule", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("code", models.CharField(max_length=40)),
            ("name", models.CharField(max_length=120)),
            ("rate_percent", models.DecimalField(decimal_places=4, default=0, max_digits=7)),
            ("fixed_amount", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
            ("basis", models.CharField(choices=[("BASE_PAY","Contract base pay"),("GROSS_PAY","Gross pay")], default="BASE_PAY", max_length=12)),
            ("employer_contribution", models.BooleanField(default=False)),
            ("effective_from", models.DateField()),
            ("effective_to", models.DateField(blank=True, null=True)),
            ("active", models.BooleanField(default=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_payroll_rules", to=settings.AUTH_USER_MODEL)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payroll_rules", to="core.facility")),
        ], options={"constraints":[
            models.UniqueConstraint(fields=("facility","code","effective_from"), name="uq_pay_rule_fac_code_from"),
            models.CheckConstraint(condition=models.Q(("rate_percent__gte",0),("rate_percent__lte",100)), name="ck_pay_rule_rate_range"),
            models.CheckConstraint(condition=models.Q(("fixed_amount__gte",0)), name="ck_pay_rule_fixed_nonneg"),
            models.CheckConstraint(condition=models.Q(("effective_to__isnull",True),("effective_to__gte",models.F("effective_from")), _connector="OR"), name="ck_pay_rule_dates"),
        ], "indexes":[models.Index(fields=["facility","active","effective_from"], name="core_pay_rule_fac_eff_idx")]}),
        migrations.CreateModel(name="PayrollRun", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("period_start", models.DateField()), ("period_end", models.DateField()),
            ("currency_code", models.CharField(default="UGX", max_length=3)),
            ("status", models.CharField(choices=[("DRAFT","Draft"),("APPROVED","Approved"),("PAID","Paid"),("CANCELLED","Cancelled")], default="DRAFT", max_length=12)),
            ("gross_total", models.DecimalField(decimal_places=2, default=0, max_digits=20)),
            ("deductions_total", models.DecimalField(decimal_places=2, default=0, max_digits=20)),
            ("employer_contributions_total", models.DecimalField(decimal_places=2, default=0, max_digits=20)),
            ("net_total", models.DecimalField(decimal_places=2, default=0, max_digits=20)),
            ("approved_at", models.DateTimeField(blank=True, null=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="approved_payroll_runs", to=settings.AUTH_USER_MODEL)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_payroll_runs", to=settings.AUTH_USER_MODEL)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payroll_runs", to="core.facility")),
        ], options={"constraints":[
            models.UniqueConstraint(fields=("facility","period_start","period_end"), name="uq_pay_run_fac_period"),
            models.CheckConstraint(condition=models.Q(("period_end__gte",models.F("period_start"))), name="ck_pay_run_dates"),
        ], "indexes":[models.Index(fields=["facility","status","period_start"], name="core_pay_run_fac_st_idx")]}),
        migrations.CreateModel(name="PayrollItem", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("base_pay", models.DecimalField(decimal_places=2, max_digits=18)),
            ("gross_pay", models.DecimalField(decimal_places=2, max_digits=18)),
            ("employee_deductions", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
            ("employer_contributions", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
            ("net_pay", models.DecimalField(decimal_places=2, max_digits=18)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("employee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payroll_items", to="core.employeeprofile")),
            ("payroll_run", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="items", to="core.payrollrun")),
        ], options={"constraints":[
            models.UniqueConstraint(fields=("payroll_run","employee"), name="uq_pay_item_run_emp"),
            models.CheckConstraint(condition=models.Q(("base_pay__gte",0),("gross_pay__gte",0),("employee_deductions__gte",0),("employer_contributions__gte",0),("net_pay__gte",0)), name="ck_pay_item_nonnegative"),
        ]}),
        migrations.CreateModel(name="PayrollDeductionLine", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("calculation_base", models.DecimalField(decimal_places=2, max_digits=18)),
            ("rate_percent", models.DecimalField(decimal_places=4, default=0, max_digits=7)),
            ("fixed_amount", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
            ("amount", models.DecimalField(decimal_places=2, max_digits=18)),
            ("employer_contribution", models.BooleanField(default=False)),
            ("payroll_item", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="deduction_lines", to="core.payrollitem")),
            ("rule", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payroll_lines", to="core.payrollrule")),
        ], options={"constraints":[
            models.UniqueConstraint(fields=("payroll_item","rule"), name="uq_pay_line_item_rule"),
            models.CheckConstraint(condition=models.Q(("calculation_base__gte",0),("rate_percent__gte",0),("fixed_amount__gte",0),("amount__gte",0)), name="ck_pay_line_nonnegative"),
        ]}),
    ]
