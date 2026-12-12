# Musawu database schema and migration status

## Current direction

Musawu is migrating to a Cloudflare-only runtime. The target production database is Cloudflare D1 (SQLite), connected to the Cloudflare Worker through the `DB` binding. The current D1 schema foundation is `cloudflare/migrations/0001_initial.sql`; the Worker implementation is in `cloudflare/worker/src/index.ts`.

The Django models and migrations under `backend/` describe the retained legacy PostgreSQL implementation. They are **not** the schema to apply to D1. Do not run Django migrations against D1, and do not delete the legacy database or source while migration and reconciliation remain incomplete.

## Cloudflare database

- D1 database name: `musawu-db`
- Worker binding: `DB`
- D1 migration directory: `cloudflare/migrations/`
- Wrangler configuration: `cloudflare/worker/wrangler.toml`
- Worker and frontend deployment guide: `cloudflare/worker/README.md`

Before applying the initial migration, inspect the D1 database for existing tables. If you previously executed test SQL (for example, a manually-created `departments` table), stop and inspect its schema and data first. Do not drop or overwrite existing tables to make the migration pass. Take a D1 backup before any schema change.

From `cloudflare/worker/`, after installing dependencies and replacing the database ID in `wrangler.toml`, apply the reviewed migration with:

```powershell
npm run db:migrate:remote
```

Then deploy the Worker:

```powershell
npm run deploy
```

The deployment script first copies the maintained root `index.html` into the Worker static-assets directory and then deploys the Worker.

## Current API coverage

Implemented in the initial Worker foundation:
- `GET /api/v1/health/`
- `POST /api/v1/setup/bootstrap/` (temporary secret-protected first owner setup)
- `POST /api/v1/auth/token/`
- `POST /api/v1/auth/logout/`
- `GET /api/v1/facilities/`
- `GET /api/v1/patients/`
- `POST /api/v1/patients/`

Other modules are deliberately not represented as complete. Their routes return HTTP 501 until D1 operations, authorization rules, audit coverage, validation and tests are implemented.

## Legacy database and data preservation

The PostgreSQL schema in `backend/core/models.py` and `backend/core/migrations/` contains a broader set of legacy workflows than the current D1 implementation. Moving to D1 requires a planned export, field mapping, transformation, reconciliation, validation and rollback. Do not point the old Django backend at D1. Do not delete or abandon the old PostgreSQL data until the migration has been reconciled and approved.

## Production safeguards

Do not use real patient data until the Worker has completed all required module workflows, robust permission enforcement, MFA for privileged users, login abuse protection, secure private document storage, backups and tested restoration, audit-integrity review, independent security testing, privacy/legal review in the operating jurisdiction, clinical governance and formal user acceptance testing.
