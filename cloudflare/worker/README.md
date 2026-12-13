# Musawu Cloudflare API

This is the Cloudflare Workers API and static-asset deployment for Musawu. It uses the D1 database binding named `DB` and the database UUID already configured in `wrangler.toml`.

## Cloudflare Git Builds

Configure the connected Worker with:

- Repository: `kaizahub/Musawu`
- Production branch: `main`
- Root directory: `/cloudflare/worker`
- Build command: `npm run typecheck`
- Deploy command: `npm run deploy`

The deploy script synchronizes the existing hospital workspace to `public/facility.html` and then deploys the Worker and its static assets.

## D1 data safety

The current `musawu-db` has already been populated and its platform-control tables have been created. **Do not run `npm run db:migrate:remote` against this existing database.** The checked-in migrations create tables and are intended for a new, empty database; replaying them against the existing schema can fail with table/index-already-exists errors. Never drop tables or reset the database to resolve a deployment error.

For any future new environment, inspect and back up its D1 database first, then plan migrations separately from application deployment.

## Worker settings

- D1 binding: `DB` → `musawu-db`
- Secret: `BOOTSTRAP_KEY` — set only when initializing the Master Super Admin; remove immediately after successful initialization.
- Variable: `ALLOWED_ORIGINS` — optional comma-separated exact frontend origins if the frontend is hosted on a different origin. Same-origin requests do not need an extra origin entry.

Never put secrets in GitHub files, build logs, screenshots or chat messages.

## Initial Master Super Admin

The one-time endpoint is `POST /api/v1/platform/bootstrap/`, protected by the `X-Bootstrap-Key` header. It requires `email`, `full_name` and a password of at least 14 characters. It creates the platform owner only; it does not create a hospital tenant. After success, delete `BOOTSTRAP_KEY` from the Worker settings.

Do not use the legacy `/api/v1/setup/bootstrap/` endpoint to create the platform owner; that endpoint provisions a tenant owner instead.

## Implemented API foundation

- `GET /api/v1/health/` — Worker and D1 health check.
- `POST /api/v1/platform/bootstrap/` — one-time Master Super Admin initialization.
- `POST /api/v1/platform/auth/token/` — platform administrator sign-in.
- `POST /api/v1/platform/auth/logout/` — revoke platform session.
- `GET /api/v1/platform/me/` — current platform identity and permissions.
- `GET /api/v1/platform/tenants/` and `POST /api/v1/platform/tenants/` — tenant listing and provisioning.
- `POST /api/v1/platform/tenants/status/` — activate/suspend/close a tenant.
- `GET /api/v1/platform/admins/` and `POST /api/v1/platform/admins/` — delegated platform administrators.
- Hospital sign-in, facility listing and limited patient directory/registration endpoints.

Other clinical and operational modules are not yet fully implemented. This repository is an active development foundation, not a clinically validated production hospital system. Do not use real patient records until the remaining workflows, authorization, privacy, security, backup/restore and clinical governance release gates have been completed and independently tested.


## Facility API integration added

The Cloudflare Worker now routes the existing facility interface to D1-backed workflows for appointments, encounter creation/signing, admissions, bed lookup, laboratory orders/specimens/results, inventory item creation and stock lookup, itemised invoices, invoice issuing, payments, and staff profiles. These operations use tenant/facility-scoped queries and permission checks, and write audit events for significant changes.

The additive migration `../migrations/0003_operational_workflows.sql` creates the missing `beds`, `lab_specimens`, and `staff_members` tables, adds the `requires_prescription` inventory flag, and adds the corresponding permissions to existing `TENANT_OWNER` roles. It does not drop or recreate existing tables. After taking a D1 backup and verifying the current schema, apply only this new migration from `cloudflare/worker` with:

```powershell
npm run db:apply-ops
```

Do not run this migration twice if its tables and indexes already exist. Deployment itself does not run database migrations. Configure beds and laboratory test catalogue records using the facility setup forms before using admissions and laboratory ordering; the application does not invent clinical catalogue data. The inventory workspace also supports recording stock receipts into a facility store. Permission-checked CSV exports are available for patients, invoices and staff; use the workspace Print page for PDF output.

The new API routes are not a declaration of clinical readiness. Validate each workflow and permission against a non-production D1 database before any real patient use.