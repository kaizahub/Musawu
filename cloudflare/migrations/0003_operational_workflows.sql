PRAGMA foreign_keys = ON;

-- Additive operational tables missing from the original Cloudflare schema.
-- Safe for an existing D1 database: no existing tables or records are dropped.
ALTER TABLE inventory_items ADD COLUMN requires_prescription INTEGER NOT NULL DEFAULT 0;

CREATE TABLE IF NOT EXISTS beds (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  facility_id TEXT NOT NULL,
  ward_name TEXT NOT NULL,
  bed_number TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'AVAILABLE' CHECK(status IN ('AVAILABLE','OCCUPIED','MAINTENANCE','CLOSED')),
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(facility_id, ward_name, bed_number),
  FOREIGN KEY(facility_id,tenant_id) REFERENCES facilities(id,tenant_id)
);
CREATE INDEX IF NOT EXISTS idx_beds_facility_status ON beds(tenant_id,facility_id,status);

CREATE TABLE IF NOT EXISTS lab_specimens (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  facility_id TEXT NOT NULL,
  lab_order_id TEXT NOT NULL,
  accession_number TEXT NOT NULL,
  specimen_type TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'COLLECTED',
  collected_by TEXT NOT NULL,
  collected_at TEXT NOT NULL,
  UNIQUE(facility_id,accession_number),
  FOREIGN KEY(lab_order_id) REFERENCES lab_orders(id)
);
CREATE INDEX IF NOT EXISTS idx_lab_specimens_order ON lab_specimens(tenant_id,facility_id,lab_order_id);

CREATE TABLE IF NOT EXISTS staff_members (
  id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  facility_id TEXT NOT NULL,
  employee_number TEXT NOT NULL,
  given_name TEXT NOT NULL,
  family_name TEXT NOT NULL,
  designation TEXT NOT NULL,
  department_id TEXT,
  email TEXT,
  phone TEXT,
  professional_registration TEXT,
  employment_status TEXT NOT NULL DEFAULT 'ACTIVE',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  UNIQUE(facility_id,employee_number),
  FOREIGN KEY(facility_id,tenant_id) REFERENCES facilities(id,tenant_id),
  FOREIGN KEY(department_id) REFERENCES departments(id)
);
CREATE INDEX IF NOT EXISTS idx_staff_facility ON staff_members(tenant_id,facility_id,employment_status);

INSERT OR IGNORE INTO permissions(code,module,description) VALUES
 ('APPOINTMENT.CREATE','appointments','Create appointments'),
 ('APPOINTMENT.UPDATE','appointments','Update appointment status'),
 ('CLINICAL.CREATE','clinical','Create clinical encounters'),
 ('CLINICAL.SIGN','clinical','Sign clinical encounters'),
 ('INPATIENT.READ','inpatient','View admissions and beds'),
 ('INPATIENT.CREATE','inpatient','Admit patients'),
 ('LAB.READ','laboratory','View laboratory orders and results'),
 ('LAB.CREATE','laboratory','Create laboratory orders and collect specimens'),
 ('LAB.RESULT','laboratory','Enter laboratory results'),
 ('LAB.VERIFY','laboratory','Verify laboratory results'),
 ('INVENTORY.READ','inventory','View inventory and stock'),
 ('INVENTORY.MANAGE','inventory','Manage inventory items'),
 ('BILLING.READ','billing','View invoices and payments'),
 ('BILLING.CREATE','billing','Create invoices and record payments'),
 ('HR.READ','human_resources','View staff profiles'),
 ('HR.MANAGE','human_resources','Manage staff profiles');

INSERT OR IGNORE INTO role_permissions(role_id,permission_code)
SELECT r.id,p.code FROM roles r CROSS JOIN permissions p
WHERE r.code='TENANT_OWNER'
AND p.code IN ('APPOINTMENT.CREATE','APPOINTMENT.UPDATE','CLINICAL.CREATE','CLINICAL.SIGN','INPATIENT.READ','INPATIENT.CREATE','LAB.READ','LAB.CREATE','LAB.RESULT','LAB.VERIFY','INVENTORY.READ','INVENTORY.MANAGE','BILLING.READ','BILLING.CREATE','HR.READ','HR.MANAGE');
