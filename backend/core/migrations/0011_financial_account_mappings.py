# Facility-controlled automatic accounting mappings and source-event idempotency.
import django.db.models.deletion
import uuid
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("core", "0010_nursing_workflows"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="FinancialAccountMapping", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("event_type", models.CharField(max_length=32, choices=[("INVOICE_ISSUED","Invoice issued"),("PAYMENT_CASH","Cash payment"),("PAYMENT_MOBILE_MONEY","Mobile money payment"),("PAYMENT_CARD","Card payment"),("PAYMENT_BANK_TRANSFER","Bank transfer payment"),("PAYMENT_INSURANCE","Insurance payment"),("PAYMENT_OTHER","Other payment"),("PAYMENT_REFUND","Payment refund")])),
            ("active", models.BooleanField(default=True)), ("updated_at", models.DateTimeField(auto_now=True)),
            ("debit_account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="debit_event_mappings", to="core.chartofaccount")),
            ("credit_account", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="credit_event_mappings", to="core.chartofaccount")),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="financial_account_mappings", to="core.facility")),
            ("updated_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="updated_financial_mappings", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.AddConstraint(model_name="financialaccountmapping", constraint=models.UniqueConstraint(fields=("facility","event_type"), name="uq_fin_map_fac_event")),
        migrations.AddIndex(model_name="financialaccountmapping", index=models.Index(fields=["facility","active"], name="core_fam_fac_active_idx")),
        migrations.AddConstraint(model_name="journalentry", constraint=models.UniqueConstraint(condition=models.Q(source_type__gt="", source_id__gt=""), fields=("facility","source_type","source_id"), name="uq_journal_source_event")),
    ]
