# Musawu Cloudflare API

This Worker is the Cloudflare-native API foundation for Musawu. It uses the existing additive D1 migration at `cloudflare/migrations/0001_initial.sql`. It does not run the legacy Django/PostgreSQL backend.

## Configure

1. Create/select the D1 database named `musawu-db`.
2. Copy its database UUID from Cloudflare D1 Settings and replace `REPLACE_WITH_YOUR_D1_DATABASE_ID` in `cloudflare/worker/wrangler.toml`.
3. In this directory run `npm install`.
4. Configure allowed frontend origins, comma-separated, as a Worker variable:
   `npx wrangler secret put ALLOWED_ORIGINS` is not appropriate for a non-secret; set it under Worker Settings > Variables as exact origins, e.g. `https://your-pages-project.pages.dev`.
5. Apply the existing D1 migration: `npm run db:migrate:remote`.
6. Deploy: `npm run deploy`. The Worker URL is printed by Wrangler.
7. Set the frontend origin in ALLOWED_ORIGINS and redeploy if needed.

## Initial owner setup

Set a temporary high-entropy secret with `npx wrangler secret put BOOTSTRAP_KEY`. Call `POST /api/v1/setup/bootstrap/` once with header `X-Bootstrap-Key` and JSON:
`{ "tenant_name":"Your organisation", "facility_name":"Your hospital", "full_name":"Administrator name", "email":"admin@example.com", "password":"A unique password of at least 12 characters" }`

This creates the first tenant, facility and owner. It does not create fake patients or demo records. Immediately delete the BOOTSTRAP_KEY secret in Worker Settings after successful bootstrap. Do not use real patient records until security, backup, privacy, clinical governance and independent testing release gates are complete.

## API implemented in this foundation

- `GET /api/v1/health/` — checks Worker and D1.
- `POST /api/v1/setup/bootstrap/` — one-time, secret-protected initial owner setup.
- `POST /api/v1/auth/token/` — email/password sign-in, returns a short-lived opaque bearer token.
- `POST /api/v1/auth/logout/` — revokes current session.
- `GET /api/v1/facilities/` — returns the authenticated user's active facilities.
- `GET /api/v1/patients/` and `POST /api/v1/patients/` — facility-scoped patient directory and registration.

Other modules deliberately return HTTP 501 until their D1 workflows, permissions, audit coverage and tests are implemented. They never return invented empty data.

## Security notes

- Passwords are PBKDF2-HMAC-SHA256 hashed with a random salt; plaintext passwords are never stored.
- Session tokens are random and only their SHA-256 hashes are stored in D1. The browser must keep the returned token in memory only.
- Every patient read/write is scoped to the authenticated tenant and facility.
- CORS requires exact origins configured in Worker variables.
- This is an implementation foundation, not a clinical production release. Add MFA, login throttling/lockout, session rotation, full permission enforcement, CSRF protections for cookie auth, complete module workflows, backup/restore drills and security review before live patient care.
Git Builds connected for musawu-api.
