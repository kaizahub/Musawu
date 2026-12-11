from decimal import Decimal
from django.db import IntegrityError, transaction
from django.utils import timezone
from .models import AccountingPeriod, AuditEvent, FinancialAccountMapping, JournalEntry, JournalLine


def post_source_event(facility, actor, event_type, source, amount, entry_date=None):
    """Post a balanced journal once, only when an active facility mapping and open period exist.

    Returns a status dictionary. Missing configuration is explicitly pending; operational
    billing remains available and an audit event records the unposted source event.
    Caller must wrap this in the source transaction.
    """
    amount = Decimal(amount).quantize(Decimal("0.01"))
    if amount <= 0:
        return {"status": "NOT_REQUIRED", "journal_id": None}
    source_type = event_type
    source_id = str(source.pk)
    existing = JournalEntry.objects.filter(facility=facility, source_type=source_type, source_id=source_id).first()
    if existing:
        return {"status": "POSTED" if existing.status == JournalEntry.Status.POSTED else existing.status, "journal_id": str(existing.pk)}
    mapping = FinancialAccountMapping.objects.filter(facility=facility, event_type=event_type, active=True).select_related("debit_account", "credit_account").first()
    posting_date = entry_date or timezone.localdate()
    period = AccountingPeriod.objects.filter(facility=facility, status=AccountingPeriod.Status.OPEN, start_date__lte=posting_date, end_date__gte=posting_date).order_by("start_date").first()
    if not mapping or not period:
        AuditEvent.objects.create(facility=facility, actor=actor, action="ACCOUNTING_POSTING_PENDING", resource_type=source_type, resource_id=source_id, metadata={"reason": "MAPPING_MISSING" if not mapping else "OPEN_PERIOD_MISSING", "amount": str(amount)})
        return {"status": "PENDING_CONFIGURATION" if not mapping else "PENDING_OPEN_PERIOD", "journal_id": None}
    accounts = (mapping.debit_account, mapping.credit_account)
    if any(a.facility_id != facility.id or not a.active or not a.allow_posting for a in accounts):
        AuditEvent.objects.create(facility=facility, actor=actor, action="ACCOUNTING_POSTING_PENDING", resource_type=source_type, resource_id=source_id, metadata={"reason": "MAPPING_ACCOUNT_INVALID", "amount": str(amount)})
        return {"status": "PENDING_INVALID_MAPPING", "journal_id": None}
    entry = JournalEntry.objects.create(facility=facility, period=period, entry_number=f"AUTO-{event_type[:12]}-{source_id[:24]}", entry_date=posting_date, description=f"Automatic posting: {event_type}", source_type=source_type, source_id=source_id, status=JournalEntry.Status.POSTED, created_by=actor, posted_by=actor, posted_at=timezone.now())
    JournalLine.objects.create(entry=entry, account=mapping.debit_account, debit_amount=amount, credit_amount=Decimal("0.00"), description=event_type)
    JournalLine.objects.create(entry=entry, account=mapping.credit_account, debit_amount=Decimal("0.00"), credit_amount=amount, description=event_type)
    AuditEvent.objects.create(facility=facility, actor=actor, action="AUTOMATIC_JOURNAL_POSTED", resource_type="JournalEntry", resource_id=str(entry.pk), metadata={"source_type": source_type, "source_id": source_id, "amount": str(amount)})
    return {"status": "POSTED", "journal_id": str(entry.pk)}
