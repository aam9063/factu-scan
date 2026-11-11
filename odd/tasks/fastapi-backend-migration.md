# Feature: FastAPI Backend Migration (FactuScan)

Migrate FactuScan from a Supabase-total backend (PostgREST + Deno Edge Function `scan-albaran`) to a Python FastAPI service. The Supabase-hosted Postgres database stays untouched; everything else (OCR/AI endpoint, CRUD, classification, Excel data) moves behind a JWT-gated FastAPI API deployed to Render. Continuation of the deprecated openspec change `fastapi-backend-migration`, re-driven under ODD.

## Specs

### S1 — API Auth (JWT)

- Base path is `/api/v1`.
- `POST /api/v1/auth/login` accepts `application/x-www-form-urlencoded` (OAuth2PasswordRequestForm) with `username` + `password`, returns `200 {"access_token": "<jwt>", "token_type": "bearer", "expires_in": 43200}`.
- Invalid credentials return `401` with a generic message; identical body for unknown user vs wrong password.
- JWT is HS256 signed with `SECRET_KEY` from env, claims `{sub, exp, iat}`, expires 12h after issuance. No refresh token; any `/auth/refresh`-style endpoint returns `404`.
- Every non-auth endpoint requires `Authorization: Bearer`; missing/malformed/expired/inactive → `401` before business logic.
- `GET /api/v1/auth/me` → `200 UserResponse` (requires auth).
- Single-user CLI seed (`python -m app.cli create-user`), password prompted (never a CLI arg), refuses overwrite. No HTTP self-registration; any `/auth/register`-style endpoint returns `404`.

### S2 — Albarán API (CRUD)

- JWT-gated CRUD under `/api/v1/albaranes`: `POST` → 201, `PATCH /{id}` → 200, `DELETE /{id}` → 204, `GET` → 200 list.
- Full field set accepted on create/update: `fecha, remitente, departamento_remitente, destinatario, departamento_destinatario, mercancia, bultos, kilos, expedicion, tipo_envio, hospital, hoja, codigo_tipo, confianza_ocr`.
- `expedicion` is a plain nullable text field (hospital/service identification number); not used by classification.
- List filters: `hospital`, `hoja`, `mes` (1-12), `anio` (ASCII). The `mes`/`anio` date filter applies ONLY when both present as half-open range `[start-of-month, start-of-next-month)`; if only one is present it is silently skipped. Default order `fecha DESC`.
- `kilos` round-trips non-null exactly (`kilos: 12.5` in → `12.5` out); omitted → `null`.
- `hoja` / `codigo_tipo` are server-computed via `classify()`; client-supplied values are ignored.
- Error envelope (uniform): `{"error": {"code": "...", "message": "...", "details": [...]}}`.

### S3 — OCR Ingestion (`/scan`)

- JWT-gated `POST /api/v1/scan`, body `{ "image": "<base64, no data-URI prefix>" }`. Missing/non-string `image` → `400`.
- MIME detect 1:1 from Edge Function: prefix `iVBOR` → `image/png`; `UklGR` → `image/webp`; else `image/jpeg`.
- Gemini 2.5 Flash `generateContent`, `temperature: 0.1`, `maxOutputTokens: 8192`. Upstream non-2xx → `502`; timeout (30s) → `504`.
- Spanish prompt returns strict JSON, 9 fields: `fecha, remitente, departamento_remitente, destinatario, departamento_destinatario, mercancia, bultos, tipo_envio, expedicion`. `expedicion` is the 9th (owner-confirmed addition, not in the original Edge Function).
- Parsing: collect all text parts → prefer last non-"thought" part (else last); strip ```json / ``` fences; slice first `{`..last `}`; replace `\r\n\t` with space; `json.loads`. No text parts → `422`; unparseable → `422` (with truncated debug).
- `confianza`: count non-null/non-empty of `fecha, remitente, destinatario, mercancia` → `<=2` baja, `3` media, `4` alta. `expedicion` is NOT counted.
- Response: 9 extracted fields (all nullable) + `confianza`; MUST NOT contain `kilos` (`kilos` is manual-entry only).

### S4 — Classification (9 rules, first-match-wins)

Ordered first-match-wins evaluation; case-insensitive lowercase substring matching (`containsAny`); fallback `{ hoja: 'sin clasificar', codigo: null }`. Write-time only, never backfilled.

| # | Rule | Predicate | hoja | codigo |
|---|------|-----------|------|--------|
| 1 | Valencia (FIXED) | `destinatario` contains `"la fe"` OR `"general valencia"` | VALENCIA | 3.7 |
| 2 | Paquetería | `remitente` contains `"farmacia"` AND `mercancia` contains `"paquetería"`/`"paqueteria"` | Paquetería | 3.3 |
| 3 | CTA/San Juan | `remitente` OR `destinatario` contains `"cta"`/`"san juan"` | CTA-SAN JUAN ORDINARIOS | 3.6 |
| 4 | Nacional | `destinatario` matches `NATIONAL_DESTINATIONS` list | NACIONAL | 3.3 |
| 5 | Provincial | `mercancia` contains `"muestra"`/`"préstamo"`/`"prestamo"` AND both `remitente` and `destinatario` match `PROVINCIAL_HOSPITALS` list | Provincial | 3.3 |
| 6 | C.S.PUBLICA | `remitente` contains `"c.s.p"`/`"c. s. p"`/`"salud pública"`/`"salud publica"` AND `mercancia` contains `"vacunas"` | C.S.PUBLICA | 3.3 |
| 7 | Almacén | `departamento_remitente` OR `remitente` contains `"almacén"`/`"almacen"` | Almacén | 3.2 |
| 8 | Farmacia | `departamento_remitente` OR `remitente` contains `"farmacia"` | Farmacia | 3.2 |
| 9 | C.S. (NEW) | `remitente` matches `HEALTH_CENTERS`: `"c.s."`, `"c. s."`, `"centro de salud"`, `"pas "`, `"sanvi"`, `"domus"` | C.S. | `CS_CODIGO = "3.3"` (provisional) |

- Rule 1 uses a word-boundary regex over an explicit alias list (`\b(la fe|hospital la fe|general valencia)\b`) so `"Jefe"`, `"Enfermería"`, `"Fernández"`, `"Ala Fernández"` do NOT match; `"Hospital Universitari i Politècnic La Fe"` DOES.
- Rule 9 MUST be evaluated last (position 9, after rule 6) because `"c.s."` is a prefix of `"c.s.p"`; a `C.S.P. Salud Pública` + `Vacunas` albarán stays `C.S.PUBLICA`.
- `SHEET_COLUMNS`: `VALENCIA` and `Almacén` have 5 columns (`Fecha, Remitente, Destinatario, Mercancía, Tipo de envío`); every other sheet incl. new `C.S.` has exactly 4 (`Fecha, Remitente, Destinatario, Mercancía`).

### S5 — Runtime (config, Postgres, Alembic, deploy)

- Config via env only (never hardcoded): `DATABASE_URL`, `SECRET_KEY`, `GEMINI_API_KEY`, `ACCESS_TOKEN_EXPIRE_MINUTES` (default 720), `CORS_ORIGINS` (default `http://localhost:5173`). Fail-fast at startup on missing required var.
- Direct connection to existing Supabase Postgres as a Postgres role (not PostgREST/anon key). No data migration; row count unchanged.
- Alembic baseline `0001_baseline_existing_schema.py` holds the REAL `CREATE TABLE albaranes` DDL (no destructive DDL). Production is brought to it via `alembic stamp 0001` (never `upgrade`); empty DBs (local/CI) run `alembic upgrade head`. `0002_create_users.py` is the only new table.
- `alembic/env.py` aborts any `upgrade` when target host matches `*.supabase.co` or `*.pooler.supabase.com` unless `ALEMBIC_ALLOW_PROD=1`.
- `docker-compose.yml` (root) runs backend + local Postgres (`postgres:16-alpine`, throwaway volume), never pointing at Supabase.
- Deploy to Render as a container; `DATABASE_URL` uses Supavisor pooler session mode (port 5432) with `?sslmode=require`.

## Tasks

Phase 1 — Schema Confirmation (DONE)
- 1.1 [done] information_schema dump of live `albaranes` (16 cols) — S2,S5 — inline — (pre-ODD, uncommitted)
- 1.2 [done] Schema diff + `expedicion` discovery/owner decision — S2,S3 — inline — (pre-ODD, uncommitted)

Phase 2 — Backend Skeleton
- 2.1 [done] pyproject.toml + config.py (+ database.py pending) — S5 — inline — W1
- 2.2 [ ] errors.py + main.py (`GET /health`) — S1,S2,S5 — inline — W1
- 2.3 [ ] models/base.py + alembic/env.py prod guard — S5 — inline — W1

Phase 3 — Models, Migrations, Repositories
- 3.1 [ ] models/albaran.py + models/user.py — S2,S5 — inline — W2
- 3.2 [ ] alembic 0001_baseline + 0002_create_users — S5 — inline — W2
- 3.3 [ ] `alembic stamp 0001` on prod [OWNER ACTION] — S5 — human — W2
- 3.4 [ ] albaran_repository.py + user_repository.py — S2 — inline — W2

Phase 4 — Auth
- 4.1 [ ] core/security.py + schemas/auth.py — S1 — inline — W2
- 4.2 [ ] services/auth_service.py + api/deps.py — S1 — inline — W2
- 4.3 [ ] api/v1/auth.py + cli.py create-user — S1 — inline — W2
- 4.4 [ ] test_security.py + test_auth_api.py — S1 — inline — W2

Phase 5 — Classification Port
- 5.1 [ ] classification/keywords.py + sheets.py — S4 — worker — W3
- 5.2 [ ] classification/rules.py (9 rules, CS_CODIGO) — S4 — worker — W3
- 5.3 [ ] test_classification_rules.py + test_sheets.py — S4 — worker — W3

Phase 6 — Albarán API
- 6.1 [ ] schemas/albaran.py + services/albaran_service.py — S2,S4 — inline — W3
- 6.2 [ ] api/v1/albaranes.py + router.py — S2 — inline — W3
- 6.3 [ ] test_albaranes_api.py — S2 — inline — W3

Phase 7 — OCR Port
- 7.1 [ ] ocr/prompt.py + parser.py — S3 — worker — W4
- 7.2 [ ] ocr/gemini_client.py + service.py + schemas/scan.py — S3 — worker — W4
- 7.3 [ ] api/v1/scan.py — S3 — worker — W4
- 7.4 [ ] fixtures/gemini_responses + test_ocr_parser.py + test_ocr_confidence.py — S3 — worker — W4
- 7.5 [ ] test_scan_api.py — S3 — worker — W4

Phase 8 — Docker, Fixtures, Deploy
- 8.1 [ ] Dockerfile + .dockerignore + docker-compose.yml — S5 — inline — W5
- 8.2 [ ] tests/conftest.py + fixtures/seed_albaranes.py — S5 — inline — W5
- 8.3 [ ] alembic-on-empty-DB integration test — S5 — inline — W5
- 8.4 [ ] Deploy to Render [OWNER ACTION] — S5 — human — W5

Phase 9 — Frontend Cutover
- 9.1 [ ] apiClient.js + authService.js + LoginScreen.jsx — S1 — inline — W6
- 9.2 [ ] albaranCrud.js + scannerService.js repoint — S2,S3 — inline — W6
- 9.3 [ ] classifier.js + ReviewForm.jsx + AlbaranCard.jsx + AppContext.jsx — S4,S2 — inline — W6
- 9.4 [ ] delete supabase.js — S1,S2 — inline — W6

Phase 10 — Verification & Cleanup
- 10.1 [ ] read parity + one live Gemini scan — S2,S3 — inline — W7
- 10.2 [ ] rule-1 alias validation vs real data [OWNER DATA] — S4 — human — W7
- 10.3 [ ] delete Edge Function `scan-albaran` — S3 — inline — W7

## Log

L1 — 2026-11-11 — Verbatim: "Este es un proyecto que consiste en una pwa para escanear albaranes y facturas, se guardan y despues se pueden descargar en un excel. El proyecto se inició con supabase como backend total. Ahora está a medias de su migración a python. Lo único malo por asi decirlo es que este proyecto se empezó con sdd y openspec (ya deprecado de gentle-shell gentle-ai) asi que has de continuar pero con odd. Revisa en que punto está el proyecto y establece un roadmap para finalizar la migración. Si que he de decirte que la bbdd se mantiene en supabase, lo que se migra es todo lo demas relacionado con el endpoint de la api de ia para el ocr y demás."

L2 — 2026-11-11 — El código Python vive en `D:/factuscan` (otro clon, sin commitear). Decisión de alcance: "Todo, incluido excel y nos llevamos el back a render". OCR: Google Gemini.

L3 — 2026-11-11 — Autorizado arrancar la Fase 2 en `D:/factuscan` con ODD (feature doc + branch + work-unit commits). Branch `feat/fastapi-backend-migration`.
