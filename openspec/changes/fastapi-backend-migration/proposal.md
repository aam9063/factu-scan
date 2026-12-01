# Proposal: FastAPI Backend Migration

> Current-state detail lives in `exploration.md`. This document decides scope only.

## Intent

FactuScan runs on Supabase PostgREST plus a Deno Edge Function with **zero
authentication** — the anon key alone reaches production hospital delivery data.
Classification logic exists only in the browser: unenforceable and untested.
Replace the API layer with a layered FastAPI service that owns auth, OCR and
classification, deployable as portfolio-grade engineering evidence.

## Scope

### In Scope

- FastAPI + SQLAlchemy 2.0 + Alembic, layered `api / services / repositories / models`.
- **Direct connection to the existing Supabase Postgres.** No data migration.
- JWT auth; one user seeded via CLI. Replaces the anon-key model.
- OCR moved server-side (Gemini 2.5 Flash); Edge Function retired.
- `classify()` ported 1:1 to Python, server-authoritative, **plus the dormant
  `HEALTH_CENTERS` / `isHealthCenter` code activated as a real 9th rule, mapped
  to its own new sheet `C.S.` (distinct from `C.S.PUBLICA`), with a new
  `SHEET_COLUMNS` entry**.
- Fix rule 1's substring bug: `destinatario.includes('fe')` false-matches "Jefe",
  "Enfermería", "Fernández", etc., and shadows every later rule since it runs
  first. Replace with a precise match (e.g. exact "La Fe" hospital name/alias).
  Classification runs at write-time only (never backfilled), so this only
  affects newly scanned albaranes going forward — zero impact on historical data.
- Fix: `kilos` missing from `ReviewForm` `FIELDS`, so it always persists `null`.
- Frontend services repointed from `supabase-js` to the REST API.
- pytest suite, Docker Compose dev (local Postgres + fixtures), public deploy URL.

### Out of Scope

- Excel export — stays client-side, fed by the new API.
- Multi-user, roles, self-registration, password reset.
- Moving production data off Supabase.
- TypeScript migration; any UI/UX change.

## Capabilities

### New Capabilities

- `api-auth`: JWT login, token lifetime, protected-route contract, user seeding.
- `albaran-api`: CRUD plus the hospital/hoja/month filter contract.
- `ocr-ingestion`: image upload, extraction, `confianza` derivation, failure modes.
- `albaran-classification`: ordered first-match-wins rules incl. the new 9th.
- `backend-runtime`: configuration, containerization, migrations, deployment.

### Modified Capabilities

None — no main specs exist yet.

## Approach

Strangler-style. The DB is already Postgres, so only the access path changes:
reflect the live schema into SQLAlchemy, baseline Alembic against it, then cut the
frontend over endpoint-by-endpoint. Classification becomes server-authoritative;
the browser keeps a documented mirror solely for per-keystroke preview in
`ReviewForm`. Deploy recommendation: **Render** — free tier, plain Docker deploys,
no VM/CLI concepts; confirm at design time.

## Affected Areas

| Area | Impact | Description |
|------|--------|-------------|
| `backend/` | New | FastAPI app, models, Alembic, tests, Dockerfile |
| `src/services/albaranCrud.js` | Modified | Supabase calls -> API client |
| `src/services/scannerService.js` | Modified | Edge Function -> `POST /scan` |
| `src/services/supabase.js` | Removed | Replaced by API client + token store |
| `src/services/classifier.js` | Modified | Becomes documented preview mirror |
| `src/components/ReviewForm.jsx` | Modified | Add `kilos` field; auth-aware save |
| `supabase/functions/scan-albaran/` | Removed | Superseded |

## Risks

| Risk | Likelihood | Mitigation |
|------|------------|------------|
| Inferred schema mismatches the live table | High | Verify `information_schema.columns` before models are frozen |
| Alembic autogenerate emits destructive DDL on production | Med | Stamp a no-op baseline; hand-review every revision |
| 9th rule reclassifies existing albaranes | Med | Order after rule 6; classify on write only, never backfill |
| Gemini key/quota moved to a new caller | Med | Reuse key, verify quota, keep Edge Function live until cutover |
| RLS policies block direct access | Low | Connect as a Postgres role, not via PostgREST |

## Rollback Plan

Data never moves, so rollback is frontend-only: revert the cutover commit to
restore `supabase-js` and the Edge Function, both left deployed and untouched
until the new backend is verified. The FastAPI service is additive — shutting it
down affects nothing. Alembic MUST never drop or alter existing columns, keeping
the schema backward-compatible with the Supabase client.

## Dependencies

- Supabase Postgres connection string and credentials.
- Existing `GEMINI_API_KEY` with remaining quota.
- Hosting account for the chosen target.

## Open Questions

1. **Live schema unconfirmed.** The model in `exploration.md` is inferred from code.
   Confirm columns, nullability, defaults, indexes and RLS **before** `sdd-design`
   freezes the SQLAlchemy models.
2. **Gemini key reuse.** Does the key permit a second caller, with quota for ~500
   scans/month, or is a new key needed?
3. **Deploy target.** Render recommended; confirm vs Fly.io at design time.
4. **RESOLVED — 9th rule semantics.** Owner confirmed: `HEALTH_CENTERS` becomes a
   real 9th rule mapped to its own new sheet `C.S.` (distinct from
   `C.S.PUBLICA`, which keeps its narrow vaccines-only scope), with a new
   `SHEET_COLUMNS['C.S.']` entry (4 cols: Fecha/Remitente/Destinatario/Mercancía).
   `sdd-spec` must define this rule's exact test predicate and its position in
   rule order (after rule 6, per the Risks table mitigation).
5. **RESOLVED — Rule 1 substring bug.** Owner confirmed: fix it. Replace the
   `'fe'` substring check with a precise match on the actual hospital identity
   (e.g. "La Fe" / "Hospital Universitari i Politècnic La Fe"). Confirm the exact
   matching string against real albarán data at spec/design time. Zero impact on
   historical rows since classification is write-time-only, never backfilled.

## Success Criteria

- [ ] All frontend reads/writes go through FastAPI; `supabase-js` removed.
- [ ] Albarán endpoints reject unauthenticated requests.
- [ ] Production data intact through the new API — row count unchanged.
- [ ] pytest covers all 9 rules, including ordering against rule 6, and the
      `C.S.` sheet appears correctly in `SHEET_COLUMNS`.
- [ ] Rule 1 no longer false-matches "Jefe"/"Enfermería"/"Fernández"-type
      destinatarios; only the intended hospital identity triggers `VALENCIA`.
- [ ] A newly saved albarán persists a non-null `kilos` when entered.
- [ ] Scanning works end-to-end with the Edge Function decommissioned.
- [ ] Runs via `docker compose up` locally and at a public demo URL.
