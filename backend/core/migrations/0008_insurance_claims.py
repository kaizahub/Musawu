# Insurance payer, policy, claims and settlement ledger.
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
import django.utils.timezone

class Migration(migrations.Migration):
    dependencies = [
        ("core", "0007_invoice_payment_refund"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name="InsuranceProvider", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("name", models.CharField(max_length=180)), ("provider_code", models.CharField(max_length=60)),
            ("contact_email", models.EmailField(blank=True, max_length=254)),
            ("contact_phone", models.CharField(blank=True, max_length=40)),
            ("active", models.BooleanField(default=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="insurance_providers", to="core.facility")),
        ], options={"ordering": ["name"]}),
        migrations.CreateModel(name="InsurancePolicy", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("policy_number", models.CharField(max_length=100)), ("member_number", models.CharField(blank=True, max_length=100)),
            ("valid_from", models.DateField()), ("valid_to", models.DateField(blank=True, null=True)),
            ("coverage_limit", models.DecimalField(blank=True, decimal_places=2, max_digits=18, null=True)),
            ("active", models.BooleanField(default=True)), ("notes", models.TextField(blank=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="insurance_policies", to="core.facility")),
            ("patient", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="insurance_policies", to="core.patient")),
            ("provider", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="policies", to="core.insuranceprovider")),
        ]),
        migrations.CreateModel(name="InsuranceClaim", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("claim_number", models.CharField(max_length=80)),
            ("status", models.CharField(choices=[("DRAFT","Draft"),("SUBMITTED","Submitted"),("ACCEPTED","Accepted"),("PARTIALLY_APPROVED","Partially approved"),("REJECTED","Rejected"),("PARTIALLY_SETTLED","Partially settled"),("SETTLED","Settled"),("CANCELLED","Cancelled")], default="DRAFT", max_length=24)),
            ("submitted_at", models.DateTimeField(blank=True, null=True)), ("decision_at", models.DateTimeField(blank=True, null=True)),
            ("claimed_amount", models.DecimalField(decimal_places=2, max_digits=18)),
            ("approved_amount", models.DecimalField(decimal_places=2, default=0, max_digits=18)),
            ("insurer_reference", models.CharField(blank=True, max_length=120)), ("decision_notes", models.TextField(blank=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_insurance_claims", to=settings.AUTH_USER_MODEL)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="insurance_claims", to="core.facility")),
            ("invoice", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="insurance_claims", to="core.invoice")),
            ("policy", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="claims", to="core.insurancepolicy")),
        ]),
        migrations.CreateModel(name="InsuranceClaimSettlement", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("settlement_number", models.CharField(max_length=80)),
            ("amount", models.DecimalField(decimal_places=2, max_digits=18)),
            ("method", models.CharField(choices=[("BANK_TRANSFER","Bank transfer"),("MOBILE_MONEY","Mobile money"),("CHEQUE","Cheque"),("OTHER","Other")], max_length=20)),
            ("reference", models.CharField(blank=True, max_length=120)),
            ("received_at", models.DateTimeField(default=django.utils.timezone.now)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("claim", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="settlements", to="core.insuranceclaim")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="insurance_settlements", to="core.facility")),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="recorded_insurance_settlements", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="insuranceprovider", constraint=models.UniqueConstraint(fields=("facility","provider_code"), name="uq_insurer_facility_code")),
        migrations.AddConstraint(model_name="insurancepolicy", constraint=models.UniqueConstraint(fields=("facility","provider","policy_number"), name="uq_policy_facility_provider_number")),
        migrations.AddIndex(model_name="insurancepolicy", index=models.Index(fields=["facility","patient","active"], name="core_policy_fac_pat_active_idx")),
        migrations.AddConstraint(model_name="insuranceclaim", constraint=models.UniqueConstraint(fields=("facility","claim_number"), name="uq_claim_facility_number")),
        migrations.AddConstraint(model_name="insuranceclaim", constraint=models.CheckConstraint(condition=models.Q(claimed_amount__gt=0), name="ck_claim_amount_positive")),
        migrations.AddConstraint(model_name="insuranceclaim", constraint=models.CheckConstraint(condition=models.Q(approved_amount__gte=0), name="ck_claim_approved_nonnegative")),
        migrations.AddIndex(model_name="insuranceclaim", index=models.Index(fields=["facility","status","-created_at"], name="core_claim_fac_status_idx")),
        migrations.AddConstraint(model_name="insuranceclaimsettlement", constraint=models.UniqueConstraint(fields=("facility","settlement_number"), name="uq_ins_settle_fac_number")),
        migrations.AddConstraint(model_name="insuranceclaimsettlement", constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name="ck_ins_settlement_positive")),
        migrations.AddIndex(model_name="insuranceclaimsettlement", index=models.Index(fields=["facility","-received_at"], name="core_ins_set_fac_received_idx")),
    ]
