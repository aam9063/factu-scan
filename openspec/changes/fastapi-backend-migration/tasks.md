# Tasks: FastAPI Backend Migration

> Deviation note: like `design.md`, this artifact exceeds the generic 530-word
> task budget. `openspec/config.yaml` `rules.tasks` only requires phase
> grouping and hierarchical numbering, and this is a whole new backend
> service (layered architecture, auth, OCR port, 9-rule classifier port,
> Docker, Alembic, tests) plus a frontend cutover across 9 files — compressing
> further would drop concrete file paths, which `sdd-tasks` rules require.

## Review Workload Forecast

| Field | Value |
|-------|-------|
| Estimated changed lines | ~3000-4500 (30+ new backend files, migrations, Docker, tests, plus 9 frontend files modified/created/deleted) |
| 400-line budget risk | High |
| Chained PRs recommended | Yes (would normally be recommended at this scope) |
| Suggested split | Not applied — owner chose single PR. Informational split: PR1 backend skeleton+auth+alembic -> PR2 classification+albarán API -> PR3 OCR/scan -> PR4 Docker/deploy -> PR5 frontend cutover |
| Delivery strategy | single-pr |
| Chain strategy | size-exception |

Decision needed before apply: Yes
Chained PRs recommended: Yes
Chain strategy: size-exception
400-line budget risk: High

The owner explicitly selected `single-pr` delivery despite this forecast.
Per the Review Workload Guard, `single-pr` requires an explicit `size:exception`
acknowledgment before `sdd-apply` starts implementation — this is not
optional even though the split decision itself is already made.

### Suggested Work Units (informational only — not used; single PR chosen)

| Unit | Goal | Notes |
|------|------|-------|
| 1 | Backend skeleton, alembic baseline, auth | Phases 1-4 below |
| 2 | Classification + albarán API | Phases 5-6 below |
| 3 | OCR port | Phase 7 below |
| 4 | Docker + deploy | Phase 8 below |
| 5 | Frontend cutover + verification | Phases 9-10 below |

## Phase 1: Schema Confirmation — DONE

- [x] 1.1 **[OWNER ACTION]** `information_schema.columns` run against the live `albaranes` table (16 columns) — results pasted into this change.
- [x] 1.2 Diffed vs the inferred schema: no `updated_at` (dropped from model), `kilos` is unconstrained `numeric` (no precision/scale — dropped `Numeric(10,2)`), `hospital` DB default is `'H. Alicante'` (unused in practice, not changed), `codigo_tipo` confirmed `text`. **New discovery: `expedicion text` column exists in production but appears in no current source file.** Owner clarified: identifies the hospital/service the albarán belongs to; more reliable than free-text matching. Owner decided: capture via OCR (added to the extraction prompt as a 9th field) and expose end-to-end (model/schema/form/card) — explicitly NOT wired into `classify()` in this change. `pg_indexes`/RLS were not included in the dump — still open, see 8.4.

## Phase 2: Backend Skeleton

- [ ] 2.1 Create `backend/pyproject.toml`, `.env.example`, `app/core/config.py` (pydantic-settings, fail-fast on missing env), `app/core/database.py` (engine/SessionLocal/get_db).
- [ ] 2.2 Create `app/core/errors.py` (AppError hierarchy, uniform error envelope) and `app/main.py` (FastAPI app, CORS, handlers, `GET /health`).
- [ ] 2.3 Create `app/models/base.py` (DeclarativeBase) and `alembic/env.py` with the prod-host guard (`ALEMBIC_ALLOW_PROD`).

## Phase 3: Models, Migrations, Repositories

- [ ] 3.1 Create `app/models/albaran.py` mapping the existing table per confirmed schema (1.2), including `expedicion: Mapped[str | None]`, and `app/models/user.py`.
- [ ] 3.2 Write `alembic/versions/0001_baseline_existing_schema.py` (real DDL matching live schema) and `0002_create_users.py`.
- [ ] 3.3 Run `alembic stamp 0001` on production (metadata-only); verify `albaranes` row count unchanged before/after.
- [ ] 3.4 Create `app/repositories/albaran_repository.py` (CRUD + hospital/hoja/mes+año filter) and `app/repositories/user_repository.py`.

## Phase 4: Auth

- [ ] 4.1 Create `app/core/security.py` (pwdlib hash/verify, pyjwt HS256 encode/decode, 12h TTL) and `app/schemas/auth.py`.
- [ ] 4.2 Create `app/services/auth_service.py` and `app/api/deps.py` (`oauth2_scheme`, `get_current_user` — 401 on missing/expired/invalid/inactive).
- [ ] 4.3 Create `app/api/v1/auth.py` (`POST /auth/login`, `GET /auth/me`) and the `create-user` command in `app/cli.py` (password prompt, refuses overwrite).
- [ ] 4.4 Tests: `tests/unit/test_security.py`; `tests/integration/test_auth_api.py` (login 200/401, protected-route 401 without token, no `/auth/refresh` or `/auth/register`).

## Phase 5: Classification Port (highest business risk — land before any endpoint depends on it)

- [ ] 5.1 Create `app/services/classification/keywords.py` (provincial/national/health-center lists, rule-1 word-boundary alias regex) and `sheets.py` (`SHEET_COLUMNS` + new `C.S.` 4-column entry).
- [ ] 5.2 Create `app/services/classification/rules.py` — 9 ordered `Rule` dataclasses, first-match-wins `classify()`, `CS_CODIGO = "3.3"` named constant (owner-confirmed final placeholder per D7 — no further resolution needed).
- [ ] 5.3 Tests: `tests/unit/test_classification_rules.py` covering every spec scenario (rule 1 fix incl. false-positive regression cases, rule 9 vs rule 6 ordering, `sin clasificar` fallback) and `test_sheets.py`.

## Phase 6: Albarán API

- [ ] 6.1 Create `app/schemas/albaran.py` (Create/Update/Response, incl. `expedicion: str | None` — `hoja`/`codigo_tipo` server-only) and `app/services/albaran_service.py` (recompute via `classify()`, ignore client-supplied values; `expedicion` passes through unmodified, not read by `classify()`).
- [ ] 6.2 Create `app/api/v1/albaranes.py` (GET/POST/PATCH/DELETE) and `app/api/v1/router.py`, wired into `main.py`.
- [ ] 6.3 Tests: `tests/integration/test_albaranes_api.py` — CRUD round trip, `mes`/`año` partial-filter semantics, `kilos` round-trip, server-authoritative classification, 401 gate.

## Phase 7: OCR Port

- [ ] 7.1 Create `app/services/ocr/prompt.py` (verbatim prompt **plus new `expedicion` field**, owner-confirmed addition) and `parser.py` (mime detect, part select, fence strip, `confianza` derivation — unchanged, does not count `expedicion`).
- [ ] 7.2 Create `app/services/ocr/gemini_client.py` (injected `httpx.Client`) and `service.py`; create `app/schemas/scan.py`.
- [ ] 7.3 Create `app/api/v1/scan.py` (`POST /scan`; 400/502/504/422 per spec).
- [ ] 7.4 Add `tests/fixtures/gemini_responses/*.json` (thought-only, fenced, malformed, 502 cases) and `tests/unit/test_ocr_parser.py`, `test_ocr_confidence.py` (MockTransport, no network).
- [ ] 7.5 Tests: `tests/integration/test_scan_api.py` (401 gate, 400 missing image).

## Phase 8: Docker, Fixtures, Deploy

- [ ] 8.1 Create `backend/Dockerfile`, `.dockerignore`; root `docker-compose.yml` (local Postgres, hardcoded local `DATABASE_URL`, `alembic upgrade head` + seed on startup).
- [ ] 8.2 Create `tests/conftest.py` (rolled-back transaction fixture; asserts `TEST_DATABASE_URL` is localhost/db) and `tests/fixtures/seed_albaranes.py`.
- [ ] 8.3 Integration test: `alembic upgrade head` on an empty DB reproduces the baseline schema.
- [ ] 8.4 Deploy to Render; set `DATABASE_URL` (Supavisor pooler, session mode, `sslmode=require`), `SECRET_KEY`, `GEMINI_API_KEY`, `CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES=720`; verify `/health` and one authenticated request against the public URL.

## Phase 9: Frontend Cutover (single commit — the only revertible risk)

- [ ] 9.1 Create `src/services/apiClient.js` (fetch wrapper, Bearer header, 401->logout), `src/services/authService.js`, `src/components/LoginScreen.jsx`.
- [ ] 9.2 Modify `src/services/albaranCrud.js` (Supabase calls -> apiClient, same return shape) and `src/services/scannerService.js` (-> `POST /api/v1/scan`).
- [ ] 9.3 Modify `src/services/classifier.js` (rule-1 fix, rule 9, `C.S.` sheet, preview-only header comment), `src/components/ReviewForm.jsx` (add `kilos` field AND `expedicion` field to `FIELDS`), `src/components/AlbaranCard.jsx` (display `expedicion`), `src/context/AppContext.jsx` (auth state, token bootstrap).
- [ ] 9.4 Delete `src/services/supabase.js`.

## Phase 10: Verification & Cleanup

- [ ] 10.1 Verify read parity (row count + sampled diff) vs prior `supabase-js` output; verify one live Gemini scan via the new `/scan` while the Edge Function still holds the same key.
- [ ] 10.2 Confirm rule-1 alias strings against real production `destinatario` data; widen `keywords.py`'s alias list and add a parametrized test case if needed (OQ7).
- [ ] 10.3 Soak, then delete `supabase/functions/scan-albaran/`.

## Notes

- `codigo_tipo = "3.3"` (Rule 9 / `C.S.` sheet) is owner-confirmed final — not
  read by any external system; `excelExport.js` groups by `hoja` only. No
  task resolves it further beyond implementing the `CS_CODIGO` constant (5.2).
- Phase 1 is complete. `expedicion` (owner-confirmed live column, absent from
  every prior artifact) is now threaded through 3.1 (model), 6.1 (schemas),
  7.1 (OCR prompt), and 9.3 (ReviewForm + AlbaranCard) — it is captured and
  displayed but deliberately excluded from `classify()` in this change.
- RLS status / `pg_indexes` on `albaranes` were not in the owner's schema
  dump — still worth a quick check before/at 8.4 (deploy), not a hard blocker
  since the backend connects via a direct Postgres role, not PostgREST.
