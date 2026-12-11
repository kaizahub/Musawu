-- Musawu enterprise finance, inventory control, audit and analytics foundation
-- Migration: 20261211_001
-- PostgreSQL 15+. Apply after database/schema.sql in a fresh development database.
-- This migration defines accounting structures and controlled posting primitives.
-- It does not by itself make an installation production-ready.

BEGIN;

CREATE TABLE fiscal_years (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  code text NOT NULL,
  starts_on date NOT NULL,
  ends_on date NOT NULL,
  status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','CLOSED')),
  UNIQUE (facility_id, code),
  UNIQUE (facility_id, id),
  CHECK (ends_on >= starts_on)
);

CREATE TABLE accounting_periods (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  fiscal_year_id uuid NOT NULL,
  period_number smallint NOT NULL CHECK (period_number BETWEEN 1 AND 13),
  starts_on date NOT NULL,
  ends_on date NOT NULL,
  status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','SOFT_CLOSED','CLOSED')),
  closed_by uuid REFERENCES users(id),
  closed_at timestamptz,
  UNIQUE (facility_id, fiscal_year_id, period_number),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, fiscal_year_id) REFERENCES fiscal_years(facility_id, id),
  CHECK (ends_on >= starts_on),
  CHECK ((status <> 'CLOSED') OR (closed_by IS NOT NULL AND closed_at IS NOT NULL))
);

CREATE TABLE chart_of_accounts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  account_code text NOT NULL,
  account_name text NOT NULL,
  account_type text NOT NULL CHECK (account_type IN ('ASSET','LIABILITY','EQUITY','INCOME','EXPENSE')),
  normal_balance text NOT NULL CHECK (normal_balance IN ('DEBIT','CREDIT')),
  parent_account_id uuid,
  is_control_account boolean NOT NULL DEFAULT false,
  is_system_account boolean NOT NULL DEFAULT false,
  allow_manual_posting boolean NOT NULL DEFAULT true,
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (facility_id, account_code),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, parent_account_id) REFERENCES chart_of_accounts(facility_id, id)
);

CREATE TABLE cost_centres (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  code text NOT NULL,
  name text NOT NULL,
  department_id uuid,
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
  UNIQUE (facility_id, code),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, department_id) REFERENCES departments(facility_id, id)
);

CREATE TABLE journal_entries (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  journal_number text NOT NULL,
  source_module text NOT NULL CHECK (source_module IN ('MANUAL','BILLING','PAYMENTS','PHARMACY','PROCUREMENT','PAYROLL','BANK','OPENING_BALANCE','ASSET','OTHER')),
  source_reference text,
  description text NOT NULL,
  transaction_date date NOT NULL,
  status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','POSTED','REVERSED')),
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  created_by uuid REFERENCES users(id),
  posted_by uuid REFERENCES users(id),
  posted_at timestamptz,
  reversal_of uuid,
  idempotency_key text,
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (facility_id, journal_number),
  UNIQUE (facility_id, id),
  UNIQUE (facility_id, idempotency_key),
  FOREIGN KEY (facility_id, reversal_of) REFERENCES journal_entries(facility_id, id),
  CHECK ((status = 'DRAFT') OR (posted_by IS NOT NULL AND posted_at IS NOT NULL))
);

CREATE TABLE journal_lines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  journal_entry_id uuid NOT NULL,
  line_number integer NOT NULL CHECK (line_number > 0),
  account_id uuid NOT NULL,
  cost_centre_id uuid,
  description text,
  debit numeric(18,2) NOT NULL DEFAULT 0 CHECK (debit >= 0),
  credit numeric(18,2) NOT NULL DEFAULT 0 CHECK (credit >= 0),
  patient_id uuid,
  supplier_reference text,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, journal_entry_id) REFERENCES journal_entries(facility_id, id),
  FOREIGN KEY (facility_id, account_id) REFERENCES chart_of_accounts(facility_id, id),
  FOREIGN KEY (facility_id, cost_centre_id) REFERENCES cost_centres(facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  UNIQUE (facility_id, journal_entry_id, line_number),
  CHECK ((debit > 0 AND credit = 0) OR (credit > 0 AND debit = 0))
);

CREATE TABLE suppliers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  supplier_code text NOT NULL,
  name text NOT NULL,
  tax_identifier text,
  phone text,
  email citext,
  address text,
  payment_terms_days integer NOT NULL DEFAULT 0 CHECK (payment_terms_days >= 0),
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE','BLOCKED')),
  UNIQUE (facility_id, supplier_code),
  UNIQUE (facility_id, id)
);

CREATE TABLE purchase_orders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  supplier_id uuid NOT NULL,
  order_number text NOT NULL,
  order_date date NOT NULL DEFAULT CURRENT_DATE,
  expected_date date,
  status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','SUBMITTED','APPROVED','PART_RECEIVED','RECEIVED','CANCELLED')),
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  total_amount numeric(18,2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
  created_by uuid REFERENCES users(id),
  approved_by uuid REFERENCES users(id),
  approved_at timestamptz,
  UNIQUE (facility_id, order_number),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, supplier_id) REFERENCES suppliers(facility_id, id)
);

CREATE TABLE goods_receipts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  purchase_order_id uuid NOT NULL,
  receipt_number text NOT NULL,
  received_at timestamptz NOT NULL DEFAULT now(),
  received_by uuid REFERENCES users(id),
  status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','CONFIRMED','REVERSED')),
  UNIQUE (facility_id, receipt_number),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, purchase_order_id) REFERENCES purchase_orders(facility_id, id)
);

CREATE TABLE supplier_bills (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  supplier_id uuid NOT NULL,
  purchase_order_id uuid,
  bill_number text NOT NULL,
  supplier_invoice_number text,
  bill_date date NOT NULL,
  due_date date,
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  total_amount numeric(18,2) NOT NULL CHECK (total_amount >= 0),
  status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','APPROVED','PART_PAID','PAID','VOID')),
  journal_entry_id uuid,
  created_by uuid REFERENCES users(id),
  UNIQUE (facility_id, bill_number),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, supplier_id) REFERENCES suppliers(facility_id, id),
  FOREIGN KEY (facility_id, purchase_order_id) REFERENCES purchase_orders(facility_id, id),
  FOREIGN KEY (facility_id, journal_entry_id) REFERENCES journal_entries(facility_id, id)
);

CREATE TABLE bank_accounts (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  account_name text NOT NULL,
  bank_name text NOT NULL,
  account_mask text,
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  ledger_account_id uuid NOT NULL,
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, ledger_account_id) REFERENCES chart_of_accounts(facility_id, id)
);

CREATE TABLE bank_statement_lines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  bank_account_id uuid NOT NULL,
  transaction_date date NOT NULL,
  value_date date,
  external_reference text,
  description text,
  amount numeric(18,2) NOT NULL,
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  matched_journal_line_id uuid,
  reconciliation_status text NOT NULL DEFAULT 'UNMATCHED' CHECK (reconciliation_status IN ('UNMATCHED','MATCHED','IGNORED')),
  imported_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, bank_account_id) REFERENCES bank_accounts(facility_id, id),
  UNIQUE (facility_id, bank_account_id, external_reference)
);

CREATE TABLE audit_report_runs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  report_code text NOT NULL,
  parameters jsonb NOT NULL DEFAULT '{}'::jsonb,
  requested_by uuid REFERENCES users(id),
  requested_at timestamptz NOT NULL DEFAULT now(),
  completed_at timestamptz,
  status text NOT NULL DEFAULT 'QUEUED' CHECK (status IN ('QUEUED','RUNNING','COMPLETED','FAILED')),
  result_file_key text,
  result_sha256 text,
  error_code text
);

CREATE TABLE export_jobs (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  export_type text NOT NULL CHECK (export_type IN ('PDF','DOCX','XLSX','CSV')),
  document_code text NOT NULL,
  parameters jsonb NOT NULL DEFAULT '{}'::jsonb,
  requested_by uuid REFERENCES users(id),
  requested_at timestamptz NOT NULL DEFAULT now(),
  expires_at timestamptz,
  status text NOT NULL DEFAULT 'QUEUED' CHECK (status IN ('QUEUED','RUNNING','COMPLETED','FAILED','EXPIRED')),
  private_object_key text,
  failure_code text
);

-- Protect accounting history from in-place edits/deletes after posting.
CREATE OR REPLACE FUNCTION musawu_guard_posted_journal_line()
RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE v_status text;
BEGIN
  SELECT status INTO v_status FROM journal_entries
   WHERE facility_id = COALESCE(NEW.facility_id, OLD.facility_id)
     AND id = COALESCE(NEW.journal_entry_id, OLD.journal_entry_id)
   FOR UPDATE;
  IF v_status IN ('POSTED','REVERSED') THEN
    RAISE EXCEPTION 'Posted journal lines are immutable; create a reversal journal';
  END IF;
  RETURN COALESCE(NEW, OLD);
END;
$$;
CREATE TRIGGER journal_lines_immutable_after_posting
BEFORE UPDATE OR DELETE ON journal_lines
FOR EACH ROW EXECUTE FUNCTION musawu_guard_posted_journal_line();

CREATE OR REPLACE FUNCTION musawu_post_journal(p_facility_id uuid, p_journal_id uuid, p_actor_id uuid)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE
  v_status text;
  v_date date;
  v_period_status text;
  v_debits numeric(18,2);
  v_credits numeric(18,2);
  v_line_count integer;
BEGIN
  SELECT status, transaction_date INTO v_status, v_date
    FROM journal_entries
   WHERE facility_id = p_facility_id AND id = p_journal_id
   FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Journal not found'; END IF;
  IF v_status <> 'DRAFT' THEN RAISE EXCEPTION 'Only draft journals can be posted'; END IF;

  SELECT status INTO v_period_status
    FROM accounting_periods
   WHERE facility_id = p_facility_id AND v_date BETWEEN starts_on AND ends_on;
  IF NOT FOUND OR v_period_status <> 'OPEN' THEN
    RAISE EXCEPTION 'No open accounting period for journal date';
  END IF;

  SELECT count(*), COALESCE(sum(debit),0), COALESCE(sum(credit),0)
    INTO v_line_count, v_debits, v_credits
    FROM journal_lines
   WHERE facility_id = p_facility_id AND journal_entry_id = p_journal_id;
  IF v_line_count < 2 THEN RAISE EXCEPTION 'A journal requires at least two lines'; END IF;
  IF v_debits <= 0 OR v_debits <> v_credits THEN
    RAISE EXCEPTION 'Journal is not balanced: debits %, credits %', v_debits, v_credits;
  END IF;

  IF EXISTS (
    SELECT 1 FROM journal_lines jl
    JOIN chart_of_accounts ca ON ca.facility_id = jl.facility_id AND ca.id = jl.account_id
    WHERE jl.facility_id = p_facility_id AND jl.journal_entry_id = p_journal_id
      AND (ca.status <> 'ACTIVE' OR NOT ca.allow_manual_posting AND
           (SELECT source_module FROM journal_entries WHERE id=p_journal_id)='MANUAL')
  ) THEN RAISE EXCEPTION 'Journal contains an unavailable or restricted account'; END IF;

  UPDATE journal_entries
     SET status='POSTED', posted_by=p_actor_id, posted_at=now()
   WHERE facility_id=p_facility_id AND id=p_journal_id;
END;
$$;

-- Immutable posted records must be reversed, never edited or deleted.
CREATE OR REPLACE FUNCTION musawu_guard_posted_journal()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status IN ('POSTED','REVERSED') THEN
    IF TG_OP = 'DELETE' THEN RAISE EXCEPTION 'Posted journals cannot be deleted'; END IF;
    IF NEW.status <> 'REVERSED' OR NEW.id <> OLD.id OR NEW.facility_id <> OLD.facility_id THEN
      RAISE EXCEPTION 'Posted journals are immutable; use a reversal';
    END IF;
  END IF;
  RETURN NEW;
END;
$$;
CREATE TRIGGER journal_header_immutable_after_posting
BEFORE UPDATE OR DELETE ON journal_entries
FOR EACH ROW EXECUTE FUNCTION musawu_guard_posted_journal();

CREATE INDEX journal_entries_facility_date_idx ON journal_entries(facility_id, transaction_date DESC) WHERE status='POSTED';
CREATE INDEX journal_lines_account_idx ON journal_lines(facility_id, account_id, journal_entry_id);
CREATE INDEX supplier_bills_due_idx ON supplier_bills(facility_id, due_date) WHERE status IN ('APPROVED','PART_PAID');
CREATE INDEX purchase_orders_status_idx ON purchase_orders(facility_id, status, order_date DESC);
CREATE INDEX audit_runs_facility_idx ON audit_report_runs(facility_id, requested_at DESC);

-- Reporting views include posted journals only. These are the accounting source
-- of truth; dashboards must not calculate profit from invoice totals alone.
CREATE VIEW v_trial_balance AS
SELECT je.facility_id, jl.account_id, ca.account_code, ca.account_name, ca.account_type,
       je.currency_code,
       SUM(jl.debit) AS total_debits,
       SUM(jl.credit) AS total_credits,
       SUM(jl.debit-jl.credit) AS debit_net
  FROM journal_entries je
  JOIN journal_lines jl ON jl.facility_id=je.facility_id AND jl.journal_entry_id=je.id
  JOIN chart_of_accounts ca ON ca.facility_id=jl.facility_id AND ca.id=jl.account_id
 WHERE je.status='POSTED'
 GROUP BY je.facility_id, jl.account_id, ca.account_code, ca.account_name, ca.account_type, je.currency_code;

CREATE VIEW v_profit_and_loss AS
SELECT je.facility_id, jl.cost_centre_id, ca.account_code, ca.account_name,
       je.currency_code,
       SUM(CASE WHEN ca.account_type='INCOME' THEN jl.credit-jl.debit
                WHEN ca.account_type='EXPENSE' THEN jl.debit-jl.credit ELSE 0 END) AS period_amount
  FROM journal_entries je
  JOIN journal_lines jl ON jl.facility_id=je.facility_id AND jl.journal_entry_id=je.id
  JOIN chart_of_accounts ca ON ca.facility_id=jl.facility_id AND ca.id=jl.account_id
 WHERE je.status='POSTED' AND ca.account_type IN ('INCOME','EXPENSE')
 GROUP BY je.facility_id, jl.cost_centre_id, ca.account_code, ca.account_name, je.currency_code;

CREATE VIEW v_stock_position AS
SELECT ib.facility_id, ii.id AS item_id, ii.item_code, ii.name, ii.item_type,
       SUM(ib.quantity_on_hand) AS quantity_on_hand,
       SUM(ib.quantity_on_hand * COALESCE(ib.unit_cost,0)) AS inventory_value,
       MIN(ib.expiry_date) FILTER (WHERE ib.quantity_on_hand > 0) AS nearest_expiry
  FROM inventory_batches ib
  JOIN inventory_items ii ON ii.facility_id=ib.facility_id AND ii.id=ib.item_id
 GROUP BY ib.facility_id, ii.id, ii.item_code, ii.name, ii.item_type;

CREATE VIEW v_audit_financial_exceptions AS
SELECT je.facility_id, je.id AS journal_id, je.journal_number, je.transaction_date,
       je.source_module, je.created_by, je.posted_by, je.posted_at,
       SUM(jl.debit) AS debits, SUM(jl.credit) AS credits,
       COUNT(*) AS line_count
  FROM journal_entries je
  JOIN journal_lines jl ON jl.facility_id=je.facility_id AND jl.journal_entry_id=je.id
 WHERE je.status='POSTED'
 GROUP BY je.facility_id, je.id, je.journal_number, je.transaction_date,
          je.source_module, je.created_by, je.posted_by, je.posted_at
HAVING SUM(jl.debit) <> SUM(jl.credit) OR COUNT(*) < 2;

-- Additional fine-grained permissions. Roles receive only explicit grants
-- through role_permissions after a facility administrator defines policy.
INSERT INTO permissions(code,description) VALUES
 ('FINANCE.READ','View finance dashboards and statements'),
 ('FINANCE.POST_JOURNAL','Post balanced accounting journals'),
 ('FINANCE.APPROVE_PAYMENT','Approve or confirm payments'),
 ('FINANCE.REFUND','Approve refunds subject to dual control'),
 ('FINANCE.CLOSE_PERIOD','Close accounting periods'),
 ('FINANCE.MANAGE_CHART','Manage chart of accounts'),
 ('INVENTORY.RECEIVE','Receive and verify stock'),
 ('INVENTORY.ADJUST','Approve stock adjustments'),
 ('AUDIT.RUN','Generate audit reports'),
 ('AUDIT.EXPORT','Export audit evidence'),
 ('REPORTS.EXPORT','Generate authorised reports and documents'),
 ('CLINICAL.DECISION_SUPPORT','Access governed clinical decision-support features')
ON CONFLICT (code) DO NOTHING;

COMMIT;


-- Harden the posted-header guard: only the status transition performed by the
-- reversal routine is permitted; all other posted header fields stay immutable.
CREATE OR REPLACE FUNCTION musawu_guard_posted_journal()
RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status IN ('POSTED','REVERSED') THEN
    IF TG_OP = 'DELETE' THEN
      RAISE EXCEPTION 'Posted journals cannot be deleted';
    END IF;
    IF OLD.status <> 'POSTED' OR NEW.status <> 'REVERSED'
       OR (to_jsonb(NEW) - 'status') IS DISTINCT FROM (to_jsonb(OLD) - 'status') THEN
      RAISE EXCEPTION 'Posted journals are immutable; use the controlled reversal routine';
    END IF;
  END IF;
  RETURN NEW;
END;
$$;

-- Create a balanced opposite journal in an open period, post it, then mark
-- the source journal reversed. The source journal and its lines remain intact.
CREATE OR REPLACE FUNCTION musawu_reverse_journal(
  p_facility_id uuid,
  p_journal_id uuid,
  p_actor_id uuid,
  p_reversal_number text,
  p_reversal_date date
) RETURNS uuid LANGUAGE plpgsql AS $$
DECLARE
  v_original journal_entries%ROWTYPE;
  v_reversal_id uuid;
BEGIN
  SELECT * INTO v_original
    FROM journal_entries
   WHERE facility_id=p_facility_id AND id=p_journal_id
   FOR UPDATE;
  IF NOT FOUND OR v_original.status <> 'POSTED' THEN
    RAISE EXCEPTION 'Only an existing posted journal can be reversed';
  END IF;
  IF EXISTS (
    SELECT 1 FROM journal_entries
     WHERE facility_id=p_facility_id AND reversal_of=p_journal_id
       AND status IN ('POSTED','REVERSED')
  ) THEN RAISE EXCEPTION 'This journal already has a posted reversal'; END IF;

  INSERT INTO journal_entries(
    facility_id,journal_number,source_module,source_reference,description,
    transaction_date,status,currency_code,created_by,reversal_of
  ) VALUES (
    p_facility_id,p_reversal_number,v_original.source_module,
    v_original.journal_number,'Reversal: ' || v_original.description,
    p_reversal_date,'DRAFT',v_original.currency_code,p_actor_id,p_journal_id
  ) RETURNING id INTO v_reversal_id;

  INSERT INTO journal_lines(
    facility_id,journal_entry_id,line_number,account_id,cost_centre_id,
    description,debit,credit,patient_id,supplier_reference
  )
  SELECT facility_id,v_reversal_id,line_number,account_id,cost_centre_id,
         'Reversal: ' || COALESCE(description,''),credit,debit,patient_id,supplier_reference
    FROM journal_lines
   WHERE facility_id=p_facility_id AND journal_entry_id=p_journal_id
   ORDER BY line_number;

  PERFORM musawu_post_journal(p_facility_id,v_reversal_id,p_actor_id);

  UPDATE journal_entries SET status='REVERSED'
   WHERE facility_id=p_facility_id AND id=p_journal_id;
  RETURN v_reversal_id;
END;
$$;


-- Facility-scope additional cross-module references so a row from one
-- facility cannot be attached to a transaction in another facility.
ALTER TABLE inventory_batches ADD CONSTRAINT inventory_batches_facility_id_id_uq UNIQUE (facility_id,id);
ALTER TABLE stock_movements ADD CONSTRAINT stock_movements_batch_facility_fk
  FOREIGN KEY (facility_id,batch_id) REFERENCES inventory_batches(facility_id,id);
ALTER TABLE journal_lines ADD CONSTRAINT journal_lines_facility_id_id_uq UNIQUE (facility_id,id);
ALTER TABLE bank_statement_lines ADD CONSTRAINT bank_statement_matched_line_facility_fk
  FOREIGN KEY (facility_id,matched_journal_line_id) REFERENCES journal_lines(facility_id,id);

-- At most one reversal journal can be created for a source journal.
CREATE UNIQUE INDEX one_reversal_per_journal
  ON journal_entries(facility_id,reversal_of)
  WHERE reversal_of IS NOT NULL;
