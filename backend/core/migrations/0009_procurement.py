# Supplier purchasing and stock-linked goods receipts.
import uuid
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
import django.utils.timezone

class Migration(migrations.Migration):
    dependencies = [
        ("core", "0008_insurance_claims"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name="Supplier", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("supplier_code", models.CharField(max_length=60)), ("name", models.CharField(max_length=180)),
            ("contact_name", models.CharField(blank=True, max_length=120)), ("email", models.EmailField(blank=True, max_length=254)),
            ("phone", models.CharField(blank=True, max_length=40)), ("address", models.TextField(blank=True)),
            ("tax_identifier", models.CharField(blank=True, max_length=80)), ("active", models.BooleanField(default=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="suppliers", to="core.facility")),
        ], options={"ordering": ["name"]}),
        migrations.CreateModel(name="PurchaseOrder", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("order_number", models.CharField(max_length=80)),
            ("status", models.CharField(choices=[("DRAFT","Draft"),("APPROVED","Approved"),("PARTIALLY_RECEIVED","Partially received"),("RECEIVED","Received"),("CANCELLED","Cancelled")], default="DRAFT", max_length=24)),
            ("order_date", models.DateField(default=django.utils.timezone.localdate)),
            ("expected_date", models.DateField(blank=True, null=True)), ("notes", models.TextField(blank=True)),
            ("approved_at", models.DateTimeField(blank=True, null=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="approved_purchase_orders", to=settings.AUTH_USER_MODEL)),
            ("created_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="created_purchase_orders", to=settings.AUTH_USER_MODEL)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="purchase_orders", to="core.facility")),
            ("supplier", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="purchase_orders", to="core.supplier")),
        ]),
        migrations.CreateModel(name="PurchaseOrderLine", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("description", models.CharField(blank=True, max_length=240)),
            ("quantity_ordered", models.DecimalField(decimal_places=3, max_digits=16)),
            ("quantity_received", models.DecimalField(decimal_places=3, default=0, max_digits=16)),
            ("unit_cost", models.DecimalField(decimal_places=2, max_digits=18)),
            ("item", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="purchase_order_lines", to="core.inventoryitem")),
            ("purchase_order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="lines", to="core.purchaseorder")),
        ]),
        migrations.CreateModel(name="GoodsReceipt", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("receipt_number", models.CharField(max_length=80)), ("supplier_delivery_reference", models.CharField(blank=True, max_length=120)),
            ("received_at", models.DateTimeField(default=django.utils.timezone.now)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("facility", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="goods_receipts", to="core.facility")),
            ("location", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="goods_receipts", to="core.stocklocation")),
            ("purchase_order", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="goods_receipts", to="core.purchaseorder")),
            ("received_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="goods_receipts", to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="GoodsReceiptLine", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("quantity_received", models.DecimalField(decimal_places=3, max_digits=16)),
            ("goods_receipt", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="lines", to="core.goodsreceipt")),
            ("purchase_order_line", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="receipt_lines", to="core.purchaseorderline")),
            ("stock_batch", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="goods_receipt_lines", to="core.stockbatch")),
        ]),
        migrations.AddConstraint(model_name="supplier", constraint=models.UniqueConstraint(fields=("facility","supplier_code"), name="uq_supplier_facility_code")),
        migrations.AddConstraint(model_name="purchaseorder", constraint=models.UniqueConstraint(fields=("facility","order_number"), name="uq_po_facility_number")),
        migrations.AddIndex(model_name="purchaseorder", index=models.Index(fields=["facility","status","-created_at"], name="core_po_fac_status_idx")),
        migrations.AddConstraint(model_name="purchaseorderline", constraint=models.CheckConstraint(condition=models.Q(quantity_ordered__gt=0), name="ck_po_line_qty_positive")),
        migrations.AddConstraint(model_name="purchaseorderline", constraint=models.CheckConstraint(condition=models.Q(quantity_received__gte=0), name="ck_po_line_received_nonnegative")),
        migrations.AddConstraint(model_name="purchaseorderline", constraint=models.CheckConstraint(condition=models.Q(unit_cost__gte=0), name="ck_po_line_cost_nonnegative")),
        migrations.AddConstraint(model_name="goodsreceipt", constraint=models.UniqueConstraint(fields=("facility","receipt_number"), name="uq_grn_facility_number")),
        migrations.AddIndex(model_name="goodsreceipt", index=models.Index(fields=["facility","-received_at"], name="core_grn_fac_received_idx")),
        migrations.AddConstraint(model_name="goodsreceiptline", constraint=models.CheckConstraint(condition=models.Q(quantity_received__gt=0), name="ck_grn_line_qty_positive")),
    ]
