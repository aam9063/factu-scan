# Delta for backend-runtime

## ADDED Requirements

### Requirement: Configuration via Environment Variables

The backend MUST load all secrets and environment-specific values from
environment variables (never hardcoded), including at minimum: database
connection string, `GEMINI_API_KEY`, JWT signing secret, and JWT token
lifetime. The system MUST fail fast at startup with a clear error if a
required variable is missing.

#### Scenario: Missing required env var fails startup

- GIVEN the database connection string env var is unset
- WHEN the application starts
- THEN startup MUST fail with an explicit error naming the missing variable

### Requirement: Direct Connection to Existing Supabase Postgres

The backend MUST connect directly to the existing Supabase-hosted Postgres
database as a Postgres role (not via PostgREST/anon key). No data migration
MUST occur — the live `albaranes` table and its data remain in place and
row count MUST be unchanged by connecting the new backend.

#### Scenario: Backend reads existing production rows unchanged

- GIVEN the live `albaranes` table with existing rows
- WHEN the backend connects and lists albaranes
- THEN the row count and field values MUST match what PostgREST returned before the migration

### Requirement: Non-Destructive Alembic Baseline

Alembic MUST be initialized with a baseline (no-op) migration that stamps
the current live schema state without altering or dropping any existing
column, table, constraint, or index. Alembic autogenerate output MUST be
hand-reviewed before being applied; the system MUST NOT run destructive DDL
(`DROP COLUMN`, `ALTER COLUMN TYPE` narrowing, `DROP TABLE`) against the
production database as part of this migration.

#### Scenario: Baseline stamp is a no-op

- GIVEN the live Supabase schema as-is
- WHEN the baseline Alembic revision is applied
- THEN no `DROP`, destructive `ALTER`, or data-altering statement MUST be present in the generated migration script

#### Scenario: Future migrations preserve backward compatibility

- WHEN any new Alembic revision is authored
- THEN it MUST NOT drop or narrow-alter any column still read by the existing `supabase-js` frontend path (kept live until cutover per the rollback plan)

### Requirement: Docker Compose for Local Dev

The repository MUST provide a `docker-compose` configuration that runs the
FastAPI backend locally against a local Postgres instance with seed
fixtures, independent of the production Supabase database.

#### Scenario: Local stack starts from a clean checkout

- GIVEN a fresh clone of the repository with required env vars set for local dev
- WHEN `docker compose up` is run
- THEN the API MUST become reachable and MUST respond to a health check without requiring the production database

### Requirement: Containerized Deploy Contract

The backend MUST be deployable as a container image to a public hosting
target, exposing the same environment-variable-driven configuration used
locally. The deployed instance MUST connect to the production Supabase
Postgres and MUST reject unauthenticated requests identically to local dev.

#### Scenario: Public deploy serves authenticated traffic

- GIVEN the container deployed to the chosen host with production env vars set
- WHEN a client with a valid JWT calls a protected endpoint
- THEN the response MUST match the contract defined in `api-auth` and `albaran-api`

## Open Items

- **Deploy target unconfirmed** (Render recommended vs Fly.io — proposal Open
  Question 3). This spec is written host-agnostic; `sdd-design` MUST record
  the final choice.
- **Live schema unconfirmed against code-inferred model** (proposal Open
  Question 1). The exact column set, nullability, defaults, and indexes MUST
  be verified via `information_schema.columns` before `sdd-design` freezes
  the SQLAlchemy models — this spec intentionally does not enumerate columns
  to avoid encoding an unverified schema as a requirement.
