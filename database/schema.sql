-- Musawu Hospital Management System
-- PostgreSQL foundation schema. Apply only to a new development database.
-- Production deployment requires reviewed migrations, access policies and security testing.
BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;

CREATE TABLE facilities (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code text NOT NULL UNIQUE,
  name text NOT NULL,
  facility_type text NOT NULL CHECK (facility_type IN ('CLINIC','HEALTH_CENTRE','GENERAL_HOSPITAL','SPECIALISED_HOSPITAL','OTHER')),
  country_code char(2) NOT NULL DEFAULT 'UG',
  timezone text NOT NULL DEFAULT 'Africa/Kampala',
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','SUSPENDED','CLOSED')),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

-- Identity is expected to be provided by a vetted identity provider in production.
-- Never store plaintext passwords in this application schema.
CREATE TABLE users (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  external_identity_id text UNIQUE,
  email citext UNIQUE,
  phone text,
  display_name text NOT NULL,
  status text NOT NULL DEFAULT 'INVITED' CHECK (status IN ('INVITED','ACTIVE','LOCKED','DISABLED')),
  last_login_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE roles (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code text NOT NULL UNIQUE,
  name text NOT NULL,
  description text
);

CREATE TABLE permissions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  code text NOT NULL UNIQUE,
  description text NOT NULL
);

CREATE TABLE role_permissions (
  role_id uuid NOT NULL REFERENCES roles(id) ON DELETE CASCADE,
  permission_id uuid NOT NULL REFERENCES permissions(id) ON DELETE CASCADE,
  PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE facility_memberships (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  user_id uuid NOT NULL REFERENCES users(id),
  role_id uuid NOT NULL REFERENCES roles(id),
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','SUSPENDED','ENDED')),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (facility_id, user_id, role_id)
);

CREATE TABLE patients (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  medical_record_number text NOT NULL,
  given_name text NOT NULL,
  middle_name text,
  family_name text NOT NULL,
  date_of_birth date,
  sex_at_registration text CHECK (sex_at_registration IN ('FEMALE','MALE','INTERSEX','UNKNOWN','NOT_RECORDED')),
  phone text,
  email text,
  address text,
  emergency_contact_name text,
  emergency_contact_phone text,
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE','MERGED','DECEASED')),
  created_by uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  updated_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (facility_id, medical_record_number),
  UNIQUE (facility_id, id)
);

CREATE TABLE patient_identifiers (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  patient_id uuid NOT NULL,
  identifier_type text NOT NULL,
  identifier_value text NOT NULL,
  issuing_authority text,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  UNIQUE (facility_id, identifier_type, identifier_value)
);

CREATE TABLE departments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  code text NOT NULL,
  name text NOT NULL,
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
  UNIQUE (facility_id, code),
  UNIQUE (facility_id, id)
);

CREATE TABLE appointments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  patient_id uuid NOT NULL,
  department_id uuid,
  clinician_user_id uuid REFERENCES users(id),
  starts_at timestamptz NOT NULL,
  ends_at timestamptz,
  appointment_type text NOT NULL,
  status text NOT NULL DEFAULT 'SCHEDULED' CHECK (status IN ('SCHEDULED','CONFIRMED','CHECKED_IN','IN_PROGRESS','COMPLETED','CANCELLED','NO_SHOW')),
  reason_for_visit text,
  created_by uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  FOREIGN KEY (facility_id, department_id) REFERENCES departments(facility_id, id),
  CHECK (ends_at IS NULL OR ends_at > starts_at)
);

CREATE TABLE encounters (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  patient_id uuid NOT NULL,
  appointment_id uuid,
  clinician_user_id uuid REFERENCES users(id),
  encounter_type text NOT NULL,
  status text NOT NULL DEFAULT 'OPEN' CHECK (status IN ('OPEN','SIGNED','AMENDED','CANCELLED')),
  chief_concern text,
  clinical_notes text,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  signed_at timestamptz,
  created_by uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  FOREIGN KEY (facility_id, appointment_id) REFERENCES appointments(facility_id, id),
  CHECK ((status <> 'SIGNED') OR signed_at IS NOT NULL)
);

CREATE TABLE observations (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  patient_id uuid NOT NULL,
  encounter_id uuid,
  code text NOT NULL,
  display_name text NOT NULL,
  value_numeric numeric(14,4),
  value_text text,
  unit text,
  reference_range text,
  observed_at timestamptz NOT NULL DEFAULT now(),
  recorded_by uuid REFERENCES users(id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  FOREIGN KEY (facility_id, encounter_id) REFERENCES encounters(facility_id, id),
  CHECK (value_numeric IS NOT NULL OR value_text IS NOT NULL)
);

CREATE TABLE wards (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  code text NOT NULL,
  name text NOT NULL,
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
  UNIQUE (facility_id, code),
  UNIQUE (facility_id, id)
);

CREATE TABLE beds (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  ward_id uuid NOT NULL,
  bed_code text NOT NULL,
  status text NOT NULL DEFAULT 'AVAILABLE' CHECK (status IN ('AVAILABLE','OCCUPIED','CLEANING','BLOCKED')),
  UNIQUE (facility_id, ward_id, bed_code),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, ward_id) REFERENCES wards(facility_id, id)
);

CREATE TABLE admissions (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  patient_id uuid NOT NULL,
  bed_id uuid NOT NULL,
  admitted_at timestamptz NOT NULL DEFAULT now(),
  discharged_at timestamptz,
  admission_reason text,
  status text NOT NULL DEFAULT 'ADMITTED' CHECK (status IN ('ADMITTED','TRANSFERRED','DISCHARGED','CANCELLED')),
  admitted_by uuid REFERENCES users(id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  FOREIGN KEY (facility_id, bed_id) REFERENCES beds(facility_id, id),
  CHECK (discharged_at IS NULL OR discharged_at >= admitted_at)
);
CREATE UNIQUE INDEX one_active_admission_per_bed ON admissions(bed_id) WHERE status = 'ADMITTED';

CREATE TABLE laboratory_orders (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  patient_id uuid NOT NULL,
  encounter_id uuid,
  order_code text NOT NULL,
  test_code text NOT NULL,
  test_name text NOT NULL,
  priority text NOT NULL DEFAULT 'ROUTINE' CHECK (priority IN ('ROUTINE','URGENT','STAT')),
  status text NOT NULL DEFAULT 'ORDERED' CHECK (status IN ('ORDERED','COLLECTED','IN_PROCESS','COMPLETED','CANCELLED')),
  ordered_by uuid REFERENCES users(id),
  ordered_at timestamptz NOT NULL DEFAULT now(),
  UNIQUE (facility_id, order_code),
  UNIQUE (facility_id, id),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  FOREIGN KEY (facility_id, encounter_id) REFERENCES encounters(facility_id, id)
);

CREATE TABLE laboratory_results (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  order_id uuid NOT NULL,
  result_value text NOT NULL,
  unit text,
  reference_range text,
  abnormal_flag text CHECK (abnormal_flag IN ('LOW','NORMAL','HIGH','CRITICAL','UNKNOWN')),
  performed_by uuid REFERENCES users(id),
  verified_by uuid REFERENCES users(id),
  performed_at timestamptz,
  verified_at timestamptz,
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, order_id) REFERENCES laboratory_orders(facility_id, id)
);

CREATE TABLE inventory_items (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  item_code text NOT NULL,
  name text NOT NULL,
  item_type text NOT NULL CHECK (item_type IN ('MEDICINE','CONSUMABLE','EQUIPMENT','OTHER')),
  unit_of_measure text NOT NULL,
  reorder_level numeric(14,3) NOT NULL DEFAULT 0 CHECK (reorder_level >= 0),
  status text NOT NULL DEFAULT 'ACTIVE' CHECK (status IN ('ACTIVE','INACTIVE')),
  UNIQUE (facility_id, item_code),
  UNIQUE (facility_id, id)
);

CREATE TABLE inventory_batches (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  item_id uuid NOT NULL,
  batch_number text NOT NULL,
  expiry_date date,
  quantity_on_hand numeric(14,3) NOT NULL DEFAULT 0 CHECK (quantity_on_hand >= 0),
  unit_cost numeric(14,2),
  received_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, item_id) REFERENCES inventory_items(facility_id, id),
  UNIQUE (facility_id, item_id, batch_number)
);

CREATE TABLE stock_movements (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  batch_id uuid NOT NULL REFERENCES inventory_batches(id),
  movement_type text NOT NULL CHECK (movement_type IN ('RECEIPT','ISSUE','ADJUSTMENT','RETURN','DISPOSAL')),
  quantity numeric(14,3) NOT NULL CHECK (quantity > 0),
  reference_type text,
  reference_id uuid,
  reason text,
  performed_by uuid REFERENCES users(id),
  occurred_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE invoices (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  patient_id uuid NOT NULL,
  invoice_number text NOT NULL,
  status text NOT NULL DEFAULT 'DRAFT' CHECK (status IN ('DRAFT','ISSUED','PART_PAID','PAID','VOID','REFUNDED')),
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  subtotal numeric(14,2) NOT NULL DEFAULT 0 CHECK (subtotal >= 0),
  tax_amount numeric(14,2) NOT NULL DEFAULT 0 CHECK (tax_amount >= 0),
  total_amount numeric(14,2) NOT NULL DEFAULT 0 CHECK (total_amount >= 0),
  issued_at timestamptz,
  due_at timestamptz,
  created_by uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, patient_id) REFERENCES patients(facility_id, id),
  UNIQUE (facility_id, invoice_number),
  UNIQUE (facility_id, id)
);

CREATE TABLE invoice_lines (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  invoice_id uuid NOT NULL REFERENCES invoices(id),
  description text NOT NULL,
  quantity numeric(14,3) NOT NULL CHECK (quantity > 0),
  unit_price numeric(14,2) NOT NULL CHECK (unit_price >= 0),
  line_total numeric(14,2) NOT NULL CHECK (line_total >= 0)
);

CREATE TABLE payments (
  id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  facility_id uuid NOT NULL REFERENCES facilities(id),
  invoice_id uuid NOT NULL,
  payment_reference text,
  payment_method text NOT NULL CHECK (payment_method IN ('CASH','CARD','BANK_TRANSFER','MOBILE_MONEY','INSURANCE','OTHER')),
  amount numeric(14,2) NOT NULL CHECK (amount > 0),
  currency_code char(3) NOT NULL DEFAULT 'UGX',
  status text NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING','CONFIRMED','FAILED','REVERSED','REFUNDED')),
  received_at timestamptz,
  recorded_by uuid REFERENCES users(id),
  created_at timestamptz NOT NULL DEFAULT now(),
  FOREIGN KEY (facility_id, invoice_id) REFERENCES invoices(facility_id, id)
);

-- Append-only application audit events. Enforce append-only behaviour in the
-- production database with restricted grants and a dedicated writer role.
CREATE TABLE audit_events (
  id bigserial PRIMARY KEY,
  facility_id uuid REFERENCES facilities(id),
  actor_user_id uuid REFERENCES users(id),
  action text NOT NULL,
  resource_type text NOT NULL,
  resource_id text,
  occurred_at timestamptz NOT NULL DEFAULT now(),
  request_id text,
  source_ip inet,
  reason text,
  metadata jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE INDEX audit_events_facility_time_idx ON audit_events(facility_id, occurred_at DESC);
CREATE INDEX patients_facility_name_idx ON patients(facility_id, family_name, given_name);
CREATE INDEX appointments_facility_start_idx ON appointments(facility_id, starts_at);
CREATE INDEX encounters_patient_time_idx ON encounters(patient_id, occurred_at DESC);
CREATE INDEX lab_orders_facility_status_idx ON laboratory_orders(facility_id, status, ordered_at);
CREATE INDEX invoices_facility_status_idx ON invoices(facility_id, status, created_at DESC);

INSERT INTO roles(code,name,description) VALUES
 ('PLATFORM_ADMIN','Platform administrator','Platform-level technical governance; tightly controlled.'),
 ('FACILITY_ADMIN','Facility administrator','Facility configuration and delegated administration.'),
 ('CLINICIAN','Clinician','Authorised clinical documentation and care workflows.'),
 ('NURSE','Nurse','Authorised nursing and patient-care workflows.'),
 ('LAB_TECH','Laboratory technologist','Laboratory order processing and result entry.'),
 ('PHARMACIST','Pharmacist','Pharmacy and inventory workflows.'),
 ('CASHIER','Cashier','Billing and payment workflows.'),
 ('RECEPTIONIST','Receptionist','Patient registration and appointment workflows.'),
 ('AUDITOR','Auditor','Read-only audit and compliance access.')
ON CONFLICT (code) DO NOTHING;

COMMIT;
