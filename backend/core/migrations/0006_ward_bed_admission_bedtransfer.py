# Generated for Musawu inpatient workflows.
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.utils import timezone

class Migration(migrations.Migration):
    dependencies = [("core", "0005_medicationorder_medicationorderline_and_more"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Ward", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("code", models.CharField(max_length=40)), ("name", models.CharField(max_length=120)),
            ("ward_type", models.CharField(choices=[("GENERAL","General"),("MATERNITY","Maternity"),("PAEDIATRIC","Paediatric"),("SURGICAL","Surgical"),("ICU","Intensive care"),("OTHER","Other")], default="GENERAL", max_length=20)),
            ("active", models.BooleanField(default=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="wards", to="core.facility")),
        ]),
        migrations.CreateModel(name="Bed", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("bed_number", models.CharField(max_length=40)),
            ("status", models.CharField(choices=[("AVAILABLE","Available"),("OCCUPIED","Occupied"),("MAINTENANCE","Maintenance")], default="AVAILABLE", max_length=20)),
            ("active", models.BooleanField(default=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="beds", to="core.facility")),
            ("ward", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="beds", to="core.ward")),
        ]),
        migrations.CreateModel(name="Admission", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("admission_number", models.CharField(max_length=64)),
            ("admitted_at", models.DateTimeField(default=timezone.now)),
            ("admission_reason", models.TextField()),
            ("status", models.CharField(choices=[("ADMITTED","Admitted"),("DISCHARGED","Discharged"),("CANCELLED","Cancelled")], default="ADMITTED", max_length=20)),
            ("discharged_at", models.DateTimeField(blank=True, null=True)),
            ("discharge_summary", models.TextField(blank=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("attending_clinician", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="inpatient_admissions", to=settings.AUTH_USER_MODEL)),
            ("bed", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="admissions", to="core.bed")),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_admissions", to=settings.AUTH_USER_MODEL)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="admissions", to="core.facility")),
            ("patient", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="admissions", to="core.patient")),
        ]),
        migrations.CreateModel(name="BedTransfer", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("reason", models.TextField()), ("transferred_at", models.DateTimeField(auto_now_add=True)),
            ("admission", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="transfers", to="core.admission")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="bed_transfers", to="core.facility")),
            ("from_bed", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="transfers_out", to="core.bed")),
            ("to_bed", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="transfers_in", to="core.bed")),
            ("transferred_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="ward", constraint=models.UniqueConstraint(fields=("facility","code"), name="uq_ward_facility_code")),
        migrations.AddConstraint(model_name="bed", constraint=models.UniqueConstraint(fields=("ward","bed_number"), name="uq_bed_ward_number")),
        migrations.AddIndex(model_name="bed", index=models.Index(fields=["facility","ward","status"], name="core_bed_facility_ward_idx")),
        migrations.AddConstraint(model_name="admission", constraint=models.UniqueConstraint(fields=("facility","admission_number"), name="uq_admission_facility_number")),
        migrations.AddConstraint(model_name="admission", constraint=models.UniqueConstraint(fields=("patient",), condition=models.Q(status="ADMITTED"), name="uq_patient_one_active_admission")),
        migrations.AddConstraint(model_name="admission", constraint=models.UniqueConstraint(fields=("bed",), condition=models.Q(status="ADMITTED"), name="uq_bed_one_active_admission")),
        migrations.AddIndex(model_name="admission", index=models.Index(fields=["facility","status","-admitted_at"], name="core_admission_facilit_1a2b3c_idx")),
    ]
