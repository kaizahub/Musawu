# Nursing care plans, notes, tasks and medication administration records.
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [
        ("core", "0009_procurement"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name="NursingCarePlan", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("problem_or_need", models.CharField(max_length=240)), ("goals", models.TextField()),
            ("interventions", models.TextField()), ("review_at", models.DateTimeField(blank=True, null=True)),
            ("status", models.CharField(choices=[("ACTIVE","Active"),("COMPLETED","Completed"),("CANCELLED","Cancelled")], default="ACTIVE", max_length=16)),
            ("created_at", models.DateTimeField(auto_now_add=True)), ("updated_at", models.DateTimeField(auto_now=True)),
            ("admission", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="nursing_care_plans", to="core.admission")),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_nursing_care_plans", to=settings.AUTH_USER_MODEL)),
            ("encounter", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="nursing_care_plans", to="core.encounter")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="nursing_care_plans", to="core.facility")),
            ("patient", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="nursing_care_plans", to="core.patient")),
        ]),
        migrations.CreateModel(name="NursingCareTask", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("description", models.CharField(max_length=240)), ("due_at", models.DateTimeField(blank=True, null=True)),
            ("status", models.CharField(choices=[("PENDING","Pending"),("COMPLETED","Completed"),("NOT_DONE","Not done")], default="PENDING", max_length=16)),
            ("outcome", models.TextField(blank=True)), ("completed_at", models.DateTimeField(blank=True, null=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("assigned_to", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="assigned_nursing_tasks", to=settings.AUTH_USER_MODEL)),
            ("care_plan", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="tasks", to="core.nursingcareplan")),
            ("completed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="completed_nursing_tasks", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="NursingNote", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("note_type", models.CharField(choices=[("ASSESSMENT","Assessment"),("PROGRESS","Progress"),("HANDOVER","Shift handover"),("ESCALATION","Escalation")], max_length=16)),
            ("note", models.TextField()), ("escalation_required", models.BooleanField(default=False)),
            ("escalation_details", models.TextField(blank=True)), ("recorded_at", models.DateTimeField(auto_now_add=True)),
            ("admission", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="nursing_notes", to="core.admission")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="nursing_notes", to="core.facility")),
            ("patient", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="nursing_notes", to="core.patient")),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="nursing_notes", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="MedicationAdministration", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("scheduled_at", models.DateTimeField()), ("administered_at", models.DateTimeField(blank=True, null=True)),
            ("status", models.CharField(choices=[("GIVEN","Given"),("OMITTED","Omitted"),("REFUSED","Refused"),("HELD","Held"),("NOT_GIVEN","Not given")], max_length=16)),
            ("dose_administered", models.CharField(blank=True, max_length=100)), ("route", models.CharField(blank=True, max_length=40)),
            ("reason", models.TextField(blank=True)), ("notes", models.TextField(blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("administered_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="medication_administration_records", to=settings.AUTH_USER_MODEL)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="medication_administrations", to="core.facility")),
            ("order_line", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="administrations", to="core.medicationorderline")),
        ]),
        migrations.AddIndex(model_name="nursingcareplan", index=models.Index(fields=["facility","patient","status"], name="core_nurse_plan_fac_patient_idx")),
        migrations.AddIndex(model_name="nursingnote", index=models.Index(fields=["facility","patient","-recorded_at"], name="core_nurse_note_fac_patient_idx")),
        migrations.AddConstraint(model_name="medicationadministration", constraint=models.UniqueConstraint(fields=("order_line","scheduled_at"), name="uq_mar_orderline_schedule")),
        migrations.AddIndex(model_name="medicationadministration", index=models.Index(fields=["facility","scheduled_at","status"], name="core_mar_fac_schedule_idx")),
    ]
