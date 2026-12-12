# Musawu Cloudflare application

This is the new TypeScript Cloudflare Worker foundation for the Musawu migration.

## Target architecture

- Cloudflare Workers: API and static application delivery.
- D1: authoritative relational data.
- R2: private patient and facility documents, reports and uploads.
- KV: cache and short-lived non-authoritative state only.

## Current implementation status

The current commit contains only:
- Worker health endpoint: `GET /api/health`.
- D1 readiness endpoint: `GET /api/ready`.
- Explicit-origin CORS handling and baseline response security headers.
- Initial D1 identity/tenancy tables: users, facilities, roles, permissions, role permissions, memberships, sessions and audit events.

Authentication, MFA, facility authorization middleware, clinical modules, finance, the replacement frontend, file workflows and migration tooling are not implemented yet. Do not use this Worker for real patient or financial data.

## Local setup

Requires Node.js and npm.

1. Install dependencies: `npm install`.
2. Create a D1 database named `musawu` in your Cloudflare account.
3. Create an R2 bucket named `musawu-private-files`.
4. Create a KV namespace for Musawu.
5. Replace the D1 and KV placeholder IDs in `wrangler.toml` with the IDs returned by Cloudflare.
6. Apply the migration to a local disposable database: `npx wrangler d1 migrations apply musawu --local`.
7. Start the local Worker: `npm run dev`.

Do not create or import real patient data during this foundation stage.

## Deployment

Only deploy after the bindings exist and the migration has been tested. Configure production origins and environment values separately from local development. Secrets must be added with Wrangler secrets; never commit secrets to this repository.

The static frontend will be added to this same Worker project after its API contracts and authentication model are ready. The existing Django/PostgreSQL application remains intact until a tested replacement and formal cutover approval exist.
