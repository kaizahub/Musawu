# Deploy Musawu on Cloudflare

This guide deploys the frontend and initial API from one Cloudflare Worker origin. The browser therefore uses a same-origin `/api/v1` path; users do not enter an API URL or GitHub URL.

## 1. Confirm the D1 database

In Cloudflare Dashboard, open **Storage & Databases → D1 SQL Database → musawu-db → Settings** and copy the database UUID.

Before running migrations, inspect the database in the D1 Console:

```sql
SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;
```

If you previously ran the example SQL and created a `departments` table, inspect it before proceeding:

```sql
PRAGMA table_info(departments);
SELECT * FROM departments LIMIT 20;
```

Do not drop, overwrite or rename existing tables without checking whether they contain data. If the database contains test tables or records, take a backup and reconcile them before applying the Musawu migration. The initial migration is not a data-import script.

## 2. Prepare the Worker on your Windows PC

Pull the latest `main` branch, open PowerShell, then run:

```powershell
cd path\to\Musawu\cloudflare\worker
npm install
```

Open `wrangler.toml` and replace:

```toml
database_id = "REPLACE_WITH_YOUR_D1_DATABASE_ID"
```

with the actual UUID copied from D1 Settings. Keep the database name as `musawu-db` and the binding name as `DB`.

## 3. Apply the D1 migration

After confirming the database is empty or its existing contents have been safely reconciled:

```powershell
npm run db:migrate:remote
```

Check the migration result in the terminal and verify that the tables appear in the D1 Console. Do not run the Django migrations under `backend/` against D1.

## 4. Set the one-time bootstrap secret and deploy

Generate a long random secret and set it in your Worker:

```powershell
npx wrangler secret put BOOTSTRAP_KEY
```

Paste the secret when prompted. Do not put it in GitHub, source files, screenshots or chat.

Deploy:

```powershell
npm run deploy
```

The command synchronises the root `index.html` into `cloudflare/worker/public/` and deploys the Worker. Wrangler prints the Worker URL, normally shaped like:

```text
https://musawu.<your-account-subdomain>.workers.dev
```

Open that URL. The application and API share the same origin, so the frontend does not need a manually-entered API URL.

## 5. Create the first tenant, facility and owner

In PowerShell, set the Worker URL and the same bootstrap secret you configured in Cloudflare:

```powershell
$env:MUSAWU_URL = "https://musawu.<your-account-subdomain>.workers.dev"
$env:MUSAWU_BOOTSTRAP_KEY = "paste-your-temporary-secret-here"
$body = @{
  tenant_name = "Your organisation"
  facility_name = "Your hospital"
  full_name = "Administrator full name"
  email = "admin@example.com"
  password = "Use-a-unique-password-at-least-12-characters"
} | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$env:MUSAWU_URL/api/v1/setup/bootstrap/" -Headers @{"X-Bootstrap-Key"=$env:MUSAWU_BOOTSTRAP_KEY} -ContentType "application/json" -Body $body
Remove-Item Env:MUSAWU_BOOTSTRAP_KEY
```

Replace the sample organisation, facility, name and email values. Use a unique strong password. This creates the initial owner only; it does not create demo patients.

Immediately remove the one-time secret from Cloudflare after successful setup:

```powershell
npx wrangler secret delete BOOTSTRAP_KEY
```

## 6. Sign in and verify

1. Reload the Worker URL.
2. Click **Connect / sign in**.
3. Enter the owner email and password you created.
4. The app checks the Worker and D1 health endpoint, then loads facility-scoped patient records.
5. Register one non-sensitive test patient only in a controlled test environment and verify that it appears after a reload.

## Current implementation boundary

The first deployment provides the Worker, D1 health, initial owner bootstrap, sign-in, facility membership and patient list/registration. Appointment, clinical, admissions, laboratory, pharmacy, inventory, billing, insurance, accounting, procurement, HR, documents and advanced reporting workflows still need implementation and tests. Those endpoints deliberately return HTTP 501. Do not use this initial deployment for real patient care or live clinical records.

Before production use, complete permission enforcement for every operation, MFA, login throttling, private R2 document storage, backups and restore tests, audit review, independent penetration testing, Ugandan privacy/regulatory review, clinical governance and formal user acceptance testing.
