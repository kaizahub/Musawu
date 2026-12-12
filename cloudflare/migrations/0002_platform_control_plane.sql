PRAGMA foreign_keys = ON;

-- Platform identities are deliberately separate from tenant users and memberships.
CREATE TABLE platform_users (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL UNIQUE COLLATE NOCASE,
  full_name TEXT NOT NULL,
  password_hash TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','SUSPENDED','DISABLED')),
  is_master INTEGER NOT NULL DEFAULT 0 CHECK(is_master IN (0,1)),
  failed_login_count INTEGER NOT NULL DEFAULT 0,
  locked_until TEXT,
  last_login_at TEXT,
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE UNIQUE INDEX idx_platform_single_master ON platform_users(is_master) WHERE is_master=1;

CREATE TABLE platform_roles (
  id TEXT PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  description TEXT,
  is_system INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE platform_permissions (
  code TEXT PRIMARY KEY,
  module TEXT NOT NULL,
  description TEXT NOT NULL
);
CREATE TABLE platform_role_permissions (
  role_id TEXT NOT NULL REFERENCES platform_roles(id),
  permission_code TEXT NOT NULL REFERENCES platform_permissions(code),
  PRIMARY KEY(role_id,permission_code)
);
CREATE TABLE platform_user_roles (
  user_id TEXT NOT NULL REFERENCES platform_users(id),
  role_id TEXT NOT NULL REFERENCES platform_roles(id),
  granted_by TEXT REFERENCES platform_users(id),
  created_at TEXT NOT NULL,
  PRIMARY KEY(user_id,role_id)
);
CREATE TABLE platform_sessions (
  id TEXT PRIMARY KEY,
  user_id TEXT NOT NULL REFERENCES platform_users(id),
  token_hash TEXT NOT NULL UNIQUE,
  expires_at TEXT NOT NULL,
  created_at TEXT NOT NULL,
  last_seen_at TEXT,
  revoked_at TEXT
);
CREATE INDEX idx_platform_sessions_token ON platform_sessions(token_hash,expires_at,revoked_at);
CREATE TABLE platform_audit_events (
  id TEXT PRIMARY KEY,
  actor_user_id TEXT REFERENCES platform_users(id),
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  details_json TEXT NOT NULL DEFAULT '{}',
  request_id TEXT,
  occurred_at TEXT NOT NULL
);

CREATE TABLE tenant_branding (
  tenant_id TEXT PRIMARY KEY REFERENCES tenants(id),
  display_name TEXT,
  logo_object_key TEXT,
  primary_color TEXT NOT NULL DEFAULT '#126b70',
  secondary_color TEXT NOT NULL DEFAULT '#17324d',
  settings_json TEXT NOT NULL DEFAULT '{}',
  updated_at TEXT NOT NULL
);

CREATE TABLE platform_settings (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_by TEXT REFERENCES platform_users(id),
  updated_at TEXT NOT NULL
);

INSERT INTO platform_permissions(code,module,description) VALUES
 ('TENANT.READ','tenants','View tenant accounts'),
 ('TENANT.CREATE','tenants','Create tenant accounts'),
 ('TENANT.UPDATE','tenants','Update tenant status and details'),
 ('TENANT.SUSPEND','tenants','Suspend or reactivate tenant accounts'),
 ('PLATFORM_ADMIN.READ','platform_admins','View platform administrators'),
 ('PLATFORM_ADMIN.CREATE','platform_admins','Create platform administrators'),
 ('PLATFORM_ADMIN.UPDATE','platform_admins','Update delegated platform administrators'),
 ('PLATFORM_ROLE.MANAGE','platform_roles','Manage platform roles and permissions'),
 ('PLATFORM_AUDIT.READ','audit','View platform audit events'),
 ('PLATFORM_SETTINGS.MANAGE','settings','Manage platform settings');

INSERT INTO platform_roles(id,code,name,description,is_system,created_at)
VALUES ('platform-role-master','MASTER_SUPER_ADMIN','Master Super Admin','Unrestricted platform owner',1,datetime('now'));

INSERT INTO platform_role_permissions(role_id,permission_code)
SELECT 'platform-role-master',code FROM platform_permissions;
