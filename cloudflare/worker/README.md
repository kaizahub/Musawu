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
