# Human resources, shift planning, attendance and leave workflows.
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0011_financial_account_mappings"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="EmployeeProfile", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("employee_number", models.CharField(max_length=60)), ("given_name", models.CharField(max_length=100)), ("family_name", models.CharField(max_length=100)),
            ("email", models.EmailField(blank=True, max_length=254)), ("phone", models.CharField(blank=True, max_length=40)), ("designation", models.CharField(max_length=120)),
            ("employment_status", models.CharField(choices=[("ACTIVE","Active"),("ON_LEAVE","On leave"),("SUSPENDED","Suspended"),("ENDED","Employment ended")], default="ACTIVE", max_length=16)),
            ("hire_date", models.DateField()), ("end_date", models.DateField(blank=True, null=True)), ("professional_registration", models.CharField(blank=True, max_length=120)), ("notes", models.TextField(blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_employee_profiles", to=settings.AUTH_USER_MODEL)),
            ("department", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="employees", to="core.department")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="employees", to="core.facility")),
            ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="employee_profiles", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="employeeprofile", constraint=models.UniqueConstraint(fields=("facility","employee_number"), name="uq_employee_fac_number")),
        migrations.AddIndex(model_name="employeeprofile", index=models.Index(fields=["facility","employment_status"], name="core_employ_facilit_54c1e2_idx")),
        migrations.CreateModel(name="EmploymentContract", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)), ("contract_number", models.CharField(max_length=64)), ("start_date", models.DateField()), ("end_date", models.DateField(blank=True, null=True)),
            ("pay_frequency", models.CharField(choices=[("MONTHLY","Monthly"),("WEEKLY","Weekly"),("DAILY","Daily"),("HOURLY","Hourly")], default="MONTHLY", max_length=12)),
            ("base_pay", models.DecimalField(decimal_places=2, max_digits=18)), ("currency_code", models.CharField(default="UGX", max_length=3)),
            ("status", models.CharField(choices=[("DRAFT","Draft"),("ACTIVE","Active"),("ENDED","Ended")], default="DRAFT", max_length=12)), ("approved_at", models.DateTimeField(blank=True, null=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="approved_employment_contracts", to=settings.AUTH_USER_MODEL)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_employment_contracts", to=settings.AUTH_USER_MODEL)),
            ("employee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="contracts", to="core.employeeprofile")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="employment_contracts", to="core.facility")),
        ]),
        migrations.AddConstraint(model_name="employmentcontract", constraint=models.UniqueConstraint(fields=("facility","contract_number"), name="uq_contract_fac_number")),
        migrations.AddConstraint(model_name="employmentcontract", constraint=models.CheckConstraint(condition=models.Q(("base_pay__gte",0)), name="ck_contract_pay_nonnegative")),
        migrations.AddConstraint(model_name="employmentcontract", constraint=models.CheckConstraint(condition=models.Q(("end_date__isnull",True),("end_date__gte",models.F("start_date")), _connector="OR"), name="ck_contract_dates_valid")),
        migrations.CreateModel(name="WorkShift", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)), ("code", models.CharField(max_length=40)), ("name", models.CharField(max_length=100)), ("start_time", models.TimeField()), ("end_time", models.TimeField()), ("grace_minutes", models.PositiveSmallIntegerField(default=0)), ("active", models.BooleanField(default=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="work_shifts", to="core.facility")),
        ]),
        migrations.AddConstraint(model_name="workshift", constraint=models.UniqueConstraint(fields=("facility","code"), name="uq_shift_fac_code")),
        migrations.CreateModel(name="ShiftAssignment", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)), ("shift_date", models.DateField()), ("status", models.CharField(choices=[("SCHEDULED","Scheduled"),("CANCELLED","Cancelled"),("COMPLETED","Completed")], default="SCHEDULED", max_length=12)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("assigned_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_shift_assignments", to=settings.AUTH_USER_MODEL)),
            ("employee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="shift_assignments", to="core.employeeprofile")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="shift_assignments", to="core.facility")),
            ("shift", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="assignments", to="core.workshift")),
        ]),
        migrations.AddConstraint(model_name="shiftassignment", constraint=models.UniqueConstraint(fields=("employee","shift","shift_date"), name="uq_employee_shift_date")),
        migrations.AddIndex(model_name="shiftassignment", index=models.Index(fields=["facility","shift_date","status"], name="core_shift_facilit_1e2b1a_idx")),
        migrations.CreateModel(name="AttendanceRecord", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)), ("attendance_date", models.DateField()), ("check_in", models.DateTimeField(blank=True, null=True)), ("check_out", models.DateTimeField(blank=True, null=True)),
            ("status", models.CharField(choices=[("PRESENT","Present"),("LATE","Late"),("ABSENT","Absent"),("ON_LEAVE","On leave"),("PARTIAL","Partial attendance")], default="PRESENT", max_length=12)), ("notes", models.TextField(blank=True)), ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("assignment", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="attendance_records", to="core.shiftassignment")),
            ("employee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="attendance_records", to="core.employeeprofile")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="attendance_records", to="core.facility")),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="recorded_attendance", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="attendancerecord", constraint=models.UniqueConstraint(fields=("employee","attendance_date","assignment"), name="uq_employee_attendance_shift")),
        migrations.AddIndex(model_name="attendancerecord", index=models.Index(fields=["facility","attendance_date","status"], name="core_att_fac_date_status_idx")),
        migrations.CreateModel(name="LeaveRequest", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)), ("leave_type", models.CharField(choices=[("ANNUAL","Annual"),("SICK","Sick"),("MATERNITY","Maternity"),("PATERNITY","Paternity"),("COMPASSIONATE","Compassionate"),("UNPAID","Unpaid"),("OTHER","Other")], max_length=16)),
            ("start_date", models.DateField()), ("end_date", models.DateField()), ("reason", models.TextField()), ("status", models.CharField(choices=[("PENDING","Pending"),("APPROVED","Approved"),("REJECTED","Rejected"),("CANCELLED","Cancelled")], default="PENDING", max_length=12)), ("reviewed_at", models.DateTimeField(blank=True, null=True)), ("review_notes", models.TextField(blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("employee", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="leave_requests", to="core.employeeprofile")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="leave_requests", to="core.facility")),
            ("reviewed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="reviewed_leave_requests", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="leaverequest", constraint=models.CheckConstraint(condition=models.Q(("end_date__gte",models.F("start_date"))), name="ck_leave_dates_valid")),
        migrations.AddIndex(model_name="leaverequest", index=models.Index(fields=["facility","status","start_date"], name="core_leave_fac_status_idx")),
    ]
