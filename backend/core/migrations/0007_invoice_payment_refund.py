# Revenue-cycle billing, payment and refund records.
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0006_ward_bed_admission_bedtransfer"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Invoice", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("invoice_number", models.CharField(max_length=64)), ("issued_at", models.DateTimeField(blank=True, null=True)),
            ("due_date", models.DateField(blank=True, null=True)), ("status", models.CharField(choices=[("DRAFT","Draft"),("ISSUED","Issued"),("PARTIALLY_PAID","Partially paid"),("PAID","Paid"),("VOID","Void")], default="DRAFT", max_length=20)),
            ("notes", models.TextField(blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_invoices", to=settings.AUTH_USER_MODEL)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="invoices", to="core.facility")),
            ("patient", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="invoices", to="core.patient")),
        ]),
        migrations.CreateModel(name="InvoiceLine", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("service_code", models.CharField(blank=True, max_length=60)), ("description", models.CharField(max_length=240)),
            ("quantity", models.DecimalField(decimal_places=3, max_digits=14)), ("unit_price", models.DecimalField(decimal_places=2, max_digits=18)),
            ("line_total", models.DecimalField(decimal_places=2, max_digits=20)),
            ("invoice", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="lines", to="core.invoice")),
        ]),
        migrations.CreateModel(name="PatientPayment", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("receipt_number", models.CharField(max_length=64)), ("idempotency_key", models.CharField(max_length=100)),
            ("amount", models.DecimalField(decimal_places=2, max_digits=20)),
            ("method", models.CharField(choices=[("CASH","Cash"),("MOBILE_MONEY","Mobile money"),("CARD","Card"),("BANK_TRANSFER","Bank transfer"),("INSURANCE","Insurance"),("OTHER","Other")], max_length=20)),
            ("reference", models.CharField(blank=True, max_length=120)), ("received_at", models.DateTimeField(auto_now_add=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="patient_payments", to="core.facility")),
            ("invoice", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payments", to="core.invoice")),
            ("received_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="received_patient_payments", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="PaymentRefund", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("refund_number", models.CharField(max_length=64)), ("amount", models.DecimalField(decimal_places=2, max_digits=20)),
            ("reason", models.TextField()), ("refunded_at", models.DateTimeField(auto_now_add=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="payment_refunds", to="core.facility")),
            ("payment", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="refunds", to="core.patientpayment")),
            ("refunded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="issued_payment_refunds", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="invoice", constraint=models.UniqueConstraint(fields=("facility","invoice_number"), name="uq_invoice_facility_number")),
        migrations.AddIndex(model_name="invoice", index=models.Index(fields=["facility","status","-created_at"], name="core_invoice_fac_status_idx")),
        migrations.AddIndex(model_name="invoice", index=models.Index(fields=["patient","-created_at"], name="core_invoice_patient_created_idx")),
        migrations.AddIndex(model_name="patientpayment", index=models.Index(fields=["facility","-received_at"], name="core_payment_fac_received_idx")),
        migrations.AddIndex(model_name="patientpayment", index=models.Index(fields=["invoice","-received_at"], name="core_payment_invoice_received_idx")),
        migrations.AddConstraint(model_name="invoiceline", constraint=models.CheckConstraint(condition=models.Q(quantity__gt=0), name="ck_invoice_line_qty_positive")),
        migrations.AddConstraint(model_name="invoiceline", constraint=models.CheckConstraint(condition=models.Q(unit_price__gte=0), name="ck_invoice_line_price_nonnegative")),
        migrations.AddConstraint(model_name="invoiceline", constraint=models.CheckConstraint(condition=models.Q(line_total__gte=0), name="ck_invoice_line_total_nonnegative")),
        migrations.AddConstraint(model_name="patientpayment", constraint=models.UniqueConstraint(fields=("facility","receipt_number"), name="uq_payment_facility_receipt")),
        migrations.AddConstraint(model_name="patientpayment", constraint=models.UniqueConstraint(fields=("facility","idempotency_key"), name="uq_payment_facility_idempotency")),
        migrations.AddConstraint(model_name="patientpayment", constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name="ck_patient_payment_positive")),
        migrations.AddConstraint(model_name="paymentrefund", constraint=models.UniqueConstraint(fields=("facility","refund_number"), name="uq_refund_facility_number")),
        migrations.AddConstraint(model_name="paymentrefund", constraint=models.CheckConstraint(condition=models.Q(amount__gt=0), name="ck_payment_refund_positive")),
    ]
