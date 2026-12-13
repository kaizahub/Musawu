# Deploy Musawu on Cloudflare

Musawu uses one Cloudflare Worker origin for the public site, hospital workspace, Master Super Admin portal and API. No API URL is entered into the application.

**Important:** open the URL assigned to the `musawu-api` Worker after deployment. That Worker serves the frontend assets and `/api/*` routes from the same origin. A separate older static-only Worker named `musawu` does not automatically gain the API or D1 bindings; do not use its URL as the application entry point unless it has been explicitly configured to forward requests to `musawu-api`.

## Current application routes

- `/` — public Musawu landing page.
- `/master.html` — separate platform administration portal.
- `/facility.html` — hospital workspace (the existing facility interface).
- `/api/v1/platform/*` — platform identity, tenant provisioning and delegated platform administration.
- `/api/v1/*` — hospital API.

## 1. Confirm and protect D1

The configured database is `musawu-db`. Before applying migrations, open **Cloudflare Dashboard → Storage & Databases → D1 → musawu-db → Console** and inspect:

```sql
SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;
SELECT COUNT(*) AS tenant_count FROM tenants;
SELECT COUNT(*) AS user_count FROM users;
```

If the initial `tenants` table does not exist, the second query will fail; that is expected for a new database. If you already have tables or records, take a D1 backup and inspect them before proceeding. Never drop or replace existing data to make a migration pass.

## 2. Prepare the project on Windows

Pull the latest `main` branch and run:

```powershell
cd E:\Musawu\cloudflare\worker
npm install
```

The repository already contains the D1 database UUID in `wrangler.toml`; do not replace it unless your Cloudflare account shows a different database.

## 3. Preserve the existing D1 schema

The current `musawu-db` database has already been populated, and the platform-control tables have been created and checked manually. **Do not run `npm run db:migrate:remote` against this database.** The checked-in migration files are for provisioning a new, empty D1 database. Replaying their `CREATE TABLE` and index statements against the existing database can fail because the objects already exist.

Use the D1 Console only for read-only verification during this deployment:

```sql
SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;
SELECT COUNT(*) AS tenant_count FROM tenants;
SELECT COUNT(*) AS user_count FROM users;
SELECT name FROM sqlite_master
WHERE type='table'
AND name IN ('platform_users','platform_sessions','platform_roles','platform_permissions','platform_audit_events','tenant_branding')
ORDER BY name;
```

Do not drop, recreate, or reset existing tables to make deployment succeed. Take a D1 backup before any future schema changes. For a separate new environment with an empty database, review and apply migrations as a separate, deliberate setup operation.

## 4. Apply the additive operational migration

The facility API requires additive schema changes for beds, specimen collection, staff profiles and the inventory prescription flag. First take a D1 backup and verify the existing tables. Then, from `cloudflare/worker`, apply only the new migration:

```powershell
npm run db:apply-ops
```

This command applies `0003_operational_workflows.sql` only. Do not replay `0001` or `0002`, and do not drop or recreate existing tables. If the three new tables and indexes are already present, do not run the migration again.

## 5. Configure the one-time setup secret and deploy

Generate a strong random bootstrap secret locally and store it as a Cloudflare Worker secret:

```powershell
npx wrangler secret put BOOTSTRAP_KEY
```

Then deploy:

```powershell
npm run deploy
```

The deployment sync script now copies the existing hospital interface to `facility.html`; it does not overwrite the new public landing page. Wrangler prints the Worker URL.

## 6. Initialize the Master Super Admin once

Use a unique email and a password of at least 14 characters. Keep the bootstrap secret private. Example PowerShell (replace the sample values):

```powershell
$env:MUSAWU_URL = "https://musawu.<your-account-subdomain>.workers.dev"
$env:MUSAWU_BOOTSTRAP_KEY = Read-Host "Enter the temporary BOOTSTRAP_KEY"
$masterEmail = Read-Host "Master Super Admin email"
$masterName = Read-Host "Master Super Admin full name"
$securePassword = Read-Host "Create a strong Master Super Admin password" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($securePassword)
try { $masterPassword = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
$body = @{ email=$masterEmail; full_name=$masterName; password=$masterPassword } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$env:MUSAWU_URL/api/v1/platform/bootstrap/" -Headers @{"X-Bootstrap-Key"=$env:MUSAWU_BOOTSTRAP_KEY} -ContentType "application/json" -Body $body
Remove-Item Env:MUSAWU_BOOTSTRAP_KEY
Remove-Variable masterPassword,body,securePassword
```

The Master Super Admin bootstrap is one-time only. The API refuses a second initialization once the master account exists. After successful initialization, immediately remove the bootstrap secret:

```powershell
npx wrangler secret delete BOOTSTRAP_KEY
```

Do not use the old `/api/v1/setup/bootstrap/` endpoint to create your platform owner. That legacy endpoint provisions a tenant owner, not a Master Super Admin.

## 7. Open the dashboards

Open your Worker URL:

- Public home: `https://YOUR-WORKER-URL/`
- Master portal: `https://YOUR-WORKER-URL/master.html`
- Hospital workspace: `https://YOUR-WORKER-URL/facility.html`

Sign in to the Master portal using the credentials initialized above. Create the first hospital account there; the portal creates the tenant, its facility, branding settings and the first hospital administrator. Give that hospital administrator a unique temporary password and deliver it securely.

## Implemented in this foundation

- Separate platform identities and sessions, distinct from hospital users.
- One-time protected Master Super Admin initialization.
- Public landing page, Master Super Admin portal and separate hospital interface.
- Platform permission records and delegated platform administrator creation.
- Tenant/facility creation with initial hospital administrator and branding metadata.
- Tenant listing and activate/suspend controls.
- Platform audit events for bootstrap and major platform administration actions.
- Tenant users continue to authenticate through the hospital sign-in route, not the platform portal.

## Not yet complete — do not use with real patient data

This is an active development foundation, not a clinically validated production hospital system. The existing hospital API still has unfinished workflows; the portal's branding fields currently store metadata, while actual logo upload requires the private R2 upload workflow. Full tenant-admin staff delegation, facility-side role management, broader platform-admin lifecycle management, MFA, password reset, R2 file handling, backups/restore automation, and the remaining clinical, laboratory, pharmacy, admissions, finance, insurance, procurement, HR and reporting endpoints still require implementation and tests.

Before live clinical use, complete independent security testing, Ugandan privacy/regulatory review, clinical governance, role-by-role authorization tests, audit review, backup/restore drills and formal user acceptance testing. Never use real patient records during development.
