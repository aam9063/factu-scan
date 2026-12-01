# Design: FastAPI Backend Migration

> Scope decided in `proposal.md`. Current state in `exploration.md`. This document
> decides HOW only. Requirement wording belongs to `specs/`.
>
> Deviation note: the generic SDD 800-word design budget is intentionally exceeded.
> This change introduces an entire new runtime against a live production database;
> `openspec/config.yaml` `rules.design` requires sequence diagrams and rationale.

## Technical Approach

One new `backend/` package inside this repository (monorepo — the frontend and
backend ship in the same PR and share one issue tracker; a second repo would buy
nothing and cost cross-repo coordination). FastAPI + SQLAlchemy 2.0 (sync) +
Alembic, connected **directly** to the existing Supabase Postgres. Nothing moves.

The backend is **additive** until cutover: `supabase-js` and the `scan-albaran`
Edge Function stay deployed and functional the entire time. Cutover is a frontend
commit; rollback is reverting it.

---

## Architecture Decisions

### D1 — Pragmatic layering, not hexagonal

**Choice**: `api / services / repositories / models` + `core`, with concrete
classes and FastAPI's `Depends` as the only injection mechanism.

**Rejected**: ports-and-adapters with abstract repository interfaces, a domain
package free of SQLAlchemy, and a DI container (`dependency-injector`, `punq`).

**Rationale**: hexagonal pays off when you have multiple adapters per port, or a
realistic swap (DB, message bus, second delivery mechanism). Here there is exactly
one database, one HTTP delivery mechanism, one OCR provider, and one operator.
Abstract interfaces with a single implementation are indirection with no
substitution — they make the code harder to read and add zero testability that
`Depends` overrides don't already provide. The two pieces that genuinely benefit
from isolation (classification and OCR parsing) are **pure functions with no
framework or DB import**, which delivers the actual testability goal at a fraction
of the ceremony. This is a deliberate, stated call, not an omission.

### D2 — Sync SQLAlchemy, sync endpoints

**Choice**: `sqlalchemy.orm.Session` with `psycopg` (v3); route handlers declared
`def`, not `async def`; OCR uses `httpx.Client` (sync).

**Rejected**: `AsyncSession` + `asyncpg` + `async def` throughout.

**Rationale**: ~500 albaranes/month, one operator, peak concurrency of one. FastAPI
runs `def` handlers in a threadpool, so the multi-second Gemini call never blocks
the event loop. Async buys nothing measurable here and costs a category of bugs
(greenlet/sync-bridge errors, event-loop-bound sessions in tests, pooler prepared
statement conflicts). Uniform sync is the smaller, more correct system.

### D3 — Server-authoritative classification, client mirror retained

**Choice**: `POST/PATCH /albaranes` **ignore** any client-supplied `hoja` /
`codigo_tipo` and always recompute from the persisted field values. The JS
`classify()` stays as a documented preview mirror.

**Rejected**: trusting the client value; or calling the API per keystroke.

**Rationale**: `ReviewForm` re-classifies on every keystroke — a network round trip
per character is unacceptable. Keeping the mirror is fine precisely *because* the
server no longer trusts it: a drifted mirror produces a wrong preview, never wrong
stored data. `classifier.js` gains a header comment marking it preview-only and
pointing to `backend/app/services/classification/rules.py` as the source of truth.

### D4 — Executable-but-stamped Alembic baseline

**Choice**: `0001_baseline_existing_schema.py` contains the **real** `CREATE TABLE
albaranes` DDL matching the live schema. Production is brought to it with
`alembic stamp 0001` (never `upgrade`). Empty databases (local Docker Compose,
CI) run `alembic upgrade head` and get a faithful schema.

**Rejected**: a literal no-op baseline (`pass`) — then local dev and CI have no way
to create the table and would need a divergent `schema.sql`, guaranteeing drift.
Also rejected: `alembic revision --autogenerate` against production, which emits
destructive DDL for anything the inferred model got wrong.

**Guard**: `alembic/env.py` aborts any `upgrade` when the target host matches
`*.supabase.co` or `*.pooler.supabase.com` unless `ALEMBIC_ALLOW_PROD=1` is set.
This makes `rules.apply` ("never run destructive DDL against production") an
enforced invariant, not a hope.

### D5 — `kilos` needs no migration

`kilos` already exists on `albaranes` (`ReviewForm.jsx:87` writes it and
`AlbaranCard.jsx:46,49` reads it against the live table today — a column that did
not exist would make every insert fail with PostgREST `PGRST204`). The bug is
purely frontend: `FIELDS` in `ReviewForm.jsx` has no `kilos` entry, so
`formData.kilos` is always `undefined` and the payload persists `null`. **The fix
is one array entry plus one `useState` initializer key. No migration.** Only the
new `users` table gets a real migration (`0002`).

### D6 — Password hashing via `pwdlib`, JWT via `pyjwt`

**Rejected**: `passlib[bcrypt]` — the canonical FastAPI-tutorial choice, but
passlib 1.7.4 is effectively unmaintained and breaks against `bcrypt>=4.1`
(`AttributeError: module 'bcrypt' has no attribute '__about__'`). `python-jose` is
likewise stale. `pwdlib[bcrypt]` + `pyjwt` are the maintained equivalents with the
same API surface.

### D7 — Rule 9 `codigo` provisionally `3.3`, isolated behind one constant

Resolves the open item raised by `sdd-spec` (state.yaml OQ6): no source defines a
`codigo_tipo` for the new `C.S.` sheet.

**Choice**: `CS_CODIGO = "3.3"`, declared as a single named constant in
`services/classification/rules.py` with a comment marking it provisional and
naming the owner decision it awaits. Same constant mirrored in `classifier.js`.

**Rejected**: `codigo = None`. `hoja='C.S.'` with a null code would render in
`ReviewForm`'s badge exactly like an unclassified albarán (`ReviewForm.jsx:149`
only shows the code when truthy), making a *successful* classification look like a
failure to the operator.

**Rationale**: `3.3` is the code every other 4-column, non-Almacén/non-Farmacia
sheet uses (Paquetería, NACIONAL, Provincial, and — most relevantly — C.S.PUBLICA,
the nearest semantic neighbour). Blast radius if wrong is genuinely small and was
verified, not assumed: `codigo_tipo` is written by `classify()`, persisted, and
displayed as a badge — nothing else. `excelExport.js` groups by `hoja` and never
reads it (confirmed by grep across `src/`). A correction is one constant plus an
optional `UPDATE albaranes SET codigo_tipo = ... WHERE hoja = 'C.S.'`, and
classification is write-time-only so no historical row is affected either way.
The owner still confirms the real accounting code — see the checklist.

---

## Backend File Tree

```
backend/
├── app/
│   ├── main.py                     # FastAPI app, CORS, exception handlers, /health
│   ├── cli.py                      # typer: create-user, inspect-schema
│   ├── core/
│   │   ├── config.py               # pydantic-settings Settings (env-only)
│   │   ├── database.py             # engine, SessionLocal, get_db()
│   │   ├── security.py             # hash/verify password, encode/decode JWT
│   │   └── errors.py               # AppError hierarchy + handlers
│   ├── models/
│   │   ├── base.py                 # DeclarativeBase
│   │   ├── albaran.py              # maps EXISTING table — never altered
│   │   └── user.py                 # NEW table
│   ├── schemas/
│   │   ├── auth.py  albaran.py  scan.py  common.py
│   ├── repositories/
│   │   ├── albaran_repository.py   # only place that builds queries
│   │   └── user_repository.py
│   ├── services/
│   │   ├── albaran_service.py      # orchestrates classify + persist
│   │   ├── auth_service.py
│   │   ├── classification/         # PURE — no fastapi, no sqlalchemy imports
│   │   │   ├── keywords.py  rules.py  sheets.py  __init__.py
│   │   └── ocr/
│   │       ├── prompt.py           # EXTRACTION_PROMPT, verbatim port
│   │       ├── gemini_client.py    # ONLY I/O boundary
│   │       ├── parser.py           # PURE: part selection, fence strip, confianza
│   │       └── service.py          # client + parser composition
│   └── api/
│       ├── deps.py                 # get_db, get_current_user, oauth2_scheme
│       └── v1/
│           ├── router.py  auth.py  albaranes.py  scan.py
├── alembic/
│   ├── env.py
│   └── versions/
│       ├── 0001_baseline_existing_schema.py   # stamped on prod, run on empty DBs
│       └── 0002_create_users.py
├── tests/
│   ├── conftest.py
│   ├── unit/          test_classification_rules.py, test_sheets.py,
│   │                  test_ocr_parser.py, test_ocr_confidence.py, test_security.py
│   ├── integration/   test_auth_api.py, test_albaranes_api.py, test_scan_api.py
│   └── fixtures/      gemini_responses/*.json, seed_albaranes.py
├── alembic.ini  pyproject.toml  Dockerfile  .dockerignore  .env.example
docker-compose.yml                  # repo root
```

---

## Data Model

`Albaran` maps the **existing** table. **Schema CONFIRMED** against production via
`information_schema.columns` (owner-supplied, see OQ1 resolution below) — the
model below is the real schema, not an inference.

```python
class Albaran(Base):
    __tablename__ = "albaranes"
    id: Mapped[uuid.UUID] = mapped_column(PGUUID, primary_key=True, server_default=text("gen_random_uuid()"))
    fecha: Mapped[date]
    remitente: Mapped[str]
    departamento_remitente: Mapped[str | None]
    destinatario: Mapped[str]
    departamento_destinatario: Mapped[str | None]
    mercancia: Mapped[str | None]
    bultos: Mapped[int | None]
    kilos: Mapped[Decimal | None] = mapped_column(Numeric)
    expedicion: Mapped[str | None]           # NEW — see "expedicion field" below
    tipo_envio: Mapped[str | None]
    hospital: Mapped[str] = mapped_column(server_default=text("'H. Alicante'::text"))
    hoja: Mapped[str | None]
    codigo_tipo: Mapped[str | None]
    confianza_ocr: Mapped[str | None] = mapped_column(server_default=text("'alta'::text"))
    created_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), server_default=func.now())
```

No `updated_at` column exists on the live table (the design's earlier assumption
was wrong — corrected here). Nothing reads/writes it, so it is simply omitted;
adding one later is a purely additive migration if ever wanted, out of scope now.

`hoja` and `confianza_ocr` are nullable in production (not `NOT NULL` as an
earlier draft of this model assumed) — matches `classify()` returning
`'sin clasificar'`/no-confidence-yet states correctly with no constraint fight.

`hospital`'s DB default is `'H. Alicante'`, while the frontend has always sent an
explicit `'Alicante'` on every insert — the default has therefore never actually
been read in practice. Not touched; `AlbaranCreate.hospital` keeps defaulting to
`"Alicante"` to match actual historical data, not the unused DB default.

### `expedicion` field (discovered during schema confirmation, not in any prior artifact)

Owner clarification: `expedicion` is the number/code that identifies which
hospital **service/department** an albarán belongs to — a more reliable signal
than free-text `remitente`/`destinatario` matching. It appears printed on the
paper albarán, so **OCR extracts it** (owner decision):

- Added to `EXTRACTION_PROMPT` as a 9th field, added to `ScanExtraction`/
  `AlbaranCreate`/`AlbaranUpdate`/`AlbaranResponse`, added to `ReviewForm.jsx`
  `FIELDS` (editable, alongside the `kilos` fix) and displayed on `AlbaranCard.jsx`.
- **Explicitly NOT wired into `classify()`** in this change — the owner asked for
  it to be captured and shown, not to drive sheet assignment. Worth revisiting as
  a follow-up once real data shows whether it classifies more reliably than the
  current text-matching rules, but that is a new proposal, not this one.
- Nullable, no format validation beyond `str | None` — the real-world value format
  wasn't specified and OCR reliability on it is unknown; do not over-constrain a
  field with zero production examples to validate against yet.

`User` (new, migration `0002`): `id uuid PK`, `username text UNIQUE NOT NULL`,
`hashed_password text NOT NULL`, `is_active bool NOT NULL DEFAULT true`,
`created_at timestamptz NOT NULL DEFAULT now()`. No roles, no email, no reset
token — single-operator system, per proposal scope.

---

## Auth Design

```
POST /api/v1/auth/login   (application/x-www-form-urlencoded, OAuth2PasswordRequestForm)
      username, password
  -> 200 {"access_token": "<jwt>", "token_type": "bearer", "expires_in": 43200}
  -> 401 invalid credentials (identical body for unknown user and wrong password)
```

JWT: HS256, `SECRET_KEY` from env, claims `{sub: <user_id>, exp, iat}`, 12h TTL,
no refresh token (proposal scope). Token stored client-side in `localStorage` —
acceptable for a single-operator PWA where the alternative (httpOnly cookie)
requires same-site hosting the deploy story does not provide; documented as a
known tradeoff.

```python
# api/deps.py
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")

def get_current_user(token: str = Depends(oauth2_scheme),
                     db: Session = Depends(get_db)) -> User:
    # decode -> ExpiredSignatureError/InvalidTokenError -> 401
    # load user -> missing or inactive -> 401
```

Every albarán and scan route depends on `get_current_user`; only `/health` and
`/auth/login` are open. Seeding: `python -m app.cli create-user --username X`
prompts for the password (never a CLI argument — it would land in shell history)
and refuses to overwrite an existing username. No self-registration endpoint exists.

---

## Endpoint Contracts

Base path `/api/v1`. All responses JSON. Error envelope is uniform, installed via
handlers for `HTTPException` and `RequestValidationError`:

```json
{"error": {"code": "VALIDATION_ERROR", "message": "...", "details": [ ... ]}}
```

| Method | Path | Auth | Success | Errors |
|---|---|---|---|---|
| GET | `/health` | no | 200 `{"status":"ok"}` | — |
| POST | `/auth/login` | no | 200 `TokenResponse` | 401, 422 |
| GET | `/auth/me` | yes | 200 `UserResponse` | 401 |
| GET | `/albaranes` | yes | 200 `AlbaranResponse[]` | 401, 422 |
| POST | `/albaranes` | yes | 201 `AlbaranResponse` | 401, 422 |
| PATCH | `/albaranes/{id}` | yes | 200 `AlbaranResponse` | 401, 404, 422 |
| DELETE | `/albaranes/{id}` | yes | 204 no body | 401, 404 |
| POST | `/scan` | yes | 200 `ScanResponse` | 401, 422, 502, 504 |

`GET /albaranes` query params: `hospital`, `hoja`, `mes` (1-12), `anio`. Preserves
today's semantics exactly — the date range applies **only when both `mes` and
`anio` are present**, as `fecha >= start AND fecha < start + 1 month`; default
order `fecha DESC`. Query params are ASCII (`anio`, not `año`); the frontend maps.

```python
class AlbaranCreate(BaseModel):          # hoja/codigo_tipo NOT accepted
    fecha: date
    remitente: str = Field(min_length=1)
    destinatario: str = Field(min_length=1)
    departamento_remitente: str | None = None
    departamento_destinatario: str | None = None
    mercancia: str | None = None
    bultos: int | None = Field(default=None, ge=0)
    kilos: Decimal | None = Field(default=None, ge=0)
    expedicion: str | None = None            # NEW — hospital/service identifier
    tipo_envio: str | None = None
    hospital: str = "Alicante"
    confianza_ocr: Literal["alta", "media", "baja"] = "alta"

class AlbaranUpdate(BaseModel):          # all optional; still re-classified
    ...

class AlbaranResponse(BaseModel):        # includes server-computed hoja, codigo_tipo
    model_config = ConfigDict(from_attributes=True)

class ScanRequest(BaseModel):
    image: str                            # base64, no data-URI prefix

class ScanResponse(BaseModel):
    data: ScanExtraction                  # 9 OCR fields, all nullable — no kilos
    confianza: Literal["alta", "media", "baja"]
```

**Scan/classify separation**: `/scan` extracts only; it does **not** persist and
does **not** classify. Classification happens on write. This keeps the scan
endpoint idempotent and lets the operator correct OCR output before it is
classified — matching today's behaviour exactly.

---

## OCR + Classification Porting

Port boundaries mirror the existing modules so a reviewer can diff them 1:1.

`services/ocr/` — the Edge Function split by responsibility:

| Python | Ported from `index.ts` | Purity |
|---|---|---|
| `prompt.py` | `EXTRACTION_PROMPT` (verbatim Spanish, **plus a 9th field `expedicion`** — owner-confirmed addition, not in the original Edge Function) | constant |
| `parser.py::detect_mime_type` | `iVBOR`→png, `UklGR`→webp, else jpeg | pure |
| `gemini_client.py::generate` | `fetch(GEMINI_URL, ...)`, temp 0.1, maxOutputTokens 8192 | only I/O |
| `parser.py::select_text_part` | collect parts → **last non-`thought`**, else last | pure |
| `parser.py::parse_extraction` | strip ```` ``` ````fences, slice first `{`..last `}`, replace `\r\n\t` with space, `json.loads` | pure |
| `parser.py::derive_confianza` | count non-null of fecha/remitente/destinatario/mercancia → `<=2 baja`, `3 media`, `4 alta` | pure |

`GeminiClient` takes an injected `httpx.Client` so unit tests use a
`MockTransport` fed by `tests/fixtures/gemini_responses/*.json` — including the
awkward real-world cases (thought-only parts, fenced JSON, malformed JSON, HTTP
502). No network in the test suite. Gemini HTTP failure → 502; timeout (30s) → 504;
unparseable response → 422 with a truncated debug field, as today.

`services/classification/` — declarative, mirroring the JS `RULES` array:

```python
@dataclass(frozen=True)
class Rule:
    name: str
    test: Callable[[AlbaranFields], bool]
    hoja: str
    codigo: str | None

RULES: list[Rule] = [...]   # ordered; first match wins

def classify(a: AlbaranFields) -> Classification:
    for rule in RULES:
        if rule.test(a):
            return Classification(rule.hoja, rule.codigo)
    return Classification("sin clasificar", None)
```

Rules 2-8 port unchanged (lowercase substring `contains_any`, no accent folding —
the JS already carries both `préstamo` and `prestamo` variants; keeping the
literal port makes the diff reviewable).

**Rule 1 fix** (proposal-mandated): replace `destinatario.includes('fe')` with
word-boundary regex matching over an explicit alias list, e.g.
`re.search(r"\b(la fe|hospital la fe|general valencia)\b", dest)`. `\b` is what
kills the false positives — `"Jefe"`, `"Enfermería"`, `"Fernández"` and even
`"Ala Fernández"` (which *does* contain the substring `la fe`) all stop matching.
The exact alias list is spec-owned and MUST be validated against real
`destinatario` values before implementation.

**Rule 9 (health centers)**: `isHealthCenter` activated as the 9th rule at
**position 9 (last)**, per `specs/albaran-classification`. It MUST run after rule
6 — `'c.s.'` is a prefix of `'c.s.p'`, so placing it earlier would swallow every
`C.S.PUBLICA` match; evaluating it last satisfies that constraint with the widest
margin. Its predicate is spec-owned; its `codigo` is decided in D7 below.
`sheets.py` adds
`SHEET_COLUMNS["C.S."] = ["Fecha","Remitente","Destinatario","Mercancía"]`; the
frontend `SHEET_COLUMNS` gains the identical entry (the export stays client-side).

---

## Data Flow

Scan (unchanged shape, new host):

```
Scanner ──base64──> POST /api/v1/scan ──> get_current_user ──> OcrService
                                                                 │
                                              GeminiClient ──HTTPS──> Gemini 2.5 Flash
                                                                 │
                                              parser: select part → strip → json → confianza
   ReviewForm <──{data, confianza}────────────────────────────────┘
```

Save (classification becomes server-side — the structural change):

```
ReviewForm ──classify() preview only (never sent)
     │
     └─POST /api/v1/albaranes {fields}   [Authorization: Bearer <jwt>]
            │
            ▼
        deps.get_current_user ──401 if absent/expired/invalid
            │
        AlbaranService.create(payload)
            │  hoja, codigo = classify(payload)      <-- authoritative
            ▼
        AlbaranRepository.insert(...) ──> Supabase Postgres (existing table)
            │
            └─> 201 AlbaranResponse (server hoja + codigo_tipo)
```

---

## File Changes

| File | Action | Description |
|---|---|---|
| `backend/**` | Create | Entire FastAPI service per the tree above |
| `docker-compose.yml` | Create | Local Postgres + backend |
| `src/services/apiClient.js` | Create | `fetch` wrapper: base URL, Bearer header, 401 → logout |
| `src/services/authService.js` | Create | login, token storage, logout |
| `src/components/LoginScreen.jsx` | Create | Username/password gate |
| `src/services/albaranCrud.js` | Modify | Supabase calls → `apiClient`; same return shape |
| `src/services/scannerService.js` | Modify | `functions.invoke` → `POST /api/v1/scan` |
| `src/services/classifier.js` | Modify | Add rule 9 + rule 1 fix + `C.S.` sheet; header comment marking it preview-only |
| `src/components/ReviewForm.jsx` | Modify | Add `kilos` to `FIELDS` and to the `useState` initializer |
| `src/context/AppContext.jsx` | Modify | Auth state, token bootstrap |
| `src/services/supabase.js` | Delete | Replaced by `apiClient` |
| `supabase/functions/scan-albaran/` | Delete | **Last step only**, after end-to-end verification |

---

## Testing Strategy

| Layer | Target | Approach | DB |
|---|---|---|---|
| Unit | All 9 rules + ordering + `sin clasificar` fallback + `SHEET_COLUMNS` | Table-driven `pytest.mark.parametrize` | no |
| Unit | Rule 1 regression: `Jefe`, `Enfermería`, `Fernández`, `Ala Fernández` must NOT be `VALENCIA`; `La Fe` must | parametrize | no |
| Unit | Rule 9 vs rule 6 ordering: a `C.S.P` + vacunas albarán stays `C.S.PUBLICA` | parametrize | no |
| Unit | OCR part selection, fence stripping, malformed JSON, `confianza` thresholds | fixture JSON + `httpx.MockTransport` | no |
| Unit | Password hash/verify, JWT encode/decode/expiry/tamper | freeze time | no |
| Integration | Every endpoint's auth gate (401 without token) | `TestClient` | yes |
| Integration | CRUD round trip, filter semantics (`mes` alone = no date filter) | seeded fixtures | yes |
| Integration | Server-authoritative classification: client sends `hoja: "NACIONAL"`, server stores computed value | `TestClient` | yes |
| Integration | Alembic `upgrade head` on an empty DB reproduces the baseline schema | fresh DB | yes |

Integration tests use the **Docker Compose Postgres**, not testcontainers — the
compose file already exists for local dev, so testcontainers would be a second
mechanism for the same job (and needs a Docker daemon in CI anyway). `conftest.py`
provides a session fixture wrapped in a transaction rolled back per test.
Production credentials are never accepted by the test suite: `conftest.py` asserts
`TEST_DATABASE_URL` points at `localhost`/`db` and aborts otherwise.

**Coverage priority order**: classification rules (highest business risk — wrong
`hoja` corrupts a monthly accounting export and is invisible until reconciliation)
→ auth gate → OCR parsing → CRUD/filters.

---

## Docker and Deploy

`backend/Dockerfile`: multi-stage, `python:3.12-slim`, `uv` for install,
non-root user, `CMD uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}`.

`docker-compose.yml` (root) runs `db` (`postgres:16-alpine`, **throwaway local
volume**) and `backend` (`DATABASE_URL` → the local `db`, hot reload). Startup runs
`alembic upgrade head`, then a fixture seed. **The compose stack never points at
Supabase**; the compose `DATABASE_URL` is hardcoded to the local `db` service so a
stray `.env` cannot silently aim local development at production.

**Deploy target: Render** (Open Question 3 resolved).

| | Render | Fly.io |
|---|---|---|
| Free tier | Yes, free web service | Removed (Oct 2024); requires a paid plan |
| Deploy model | Push-to-deploy from a Dockerfile, web dashboard | `flyctl` + `fly.toml`, VM/Machine concepts |
| Outbound IPv4 | Yes | Yes |
| Cold start | ~50s after 15 min idle (free tier) | Faster wake, but not free |

Render wins on the two criteria that matter for a portfolio deploy: a genuinely
free public URL and zero VM/CLI concepts. The cold start is the real cost —
mitigate with an uptime pinger, or $7/month if the demo needs to be instant.
Document the cold start in the README rather than hiding it.

**Connection string**: `DATABASE_URL` is a Render environment variable, never in
the image (`.dockerignore` excludes `.env`; `pydantic-settings` reads env only, no
defaults for secrets). It MUST use the **Supabase Supavisor pooler** host
(`aws-0-<region>.pooler.supabase.com`), not the direct `db.<ref>.supabase.co:5432`
endpoint, which is IPv6-only and unreachable from Render. Use **session mode
(port 5432)** so SQLAlchemy's pooling and prepared statements behave normally;
transaction mode (6543) would require `NullPool` and disabled prepared statements.
Add `?sslmode=require`. Env vars: `DATABASE_URL`, `SECRET_KEY`, `GEMINI_API_KEY`,
`CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES=720`.

CORS is restricted to the deployed frontend origin plus `http://localhost:5173` —
never `*`, unlike the Edge Function it replaces (which had to be open because it
was called with the anon key from anywhere).

---

## Rollout Sequencing

Each step leaves the production app fully working.

1. ~~Confirm the live schema~~ — **done**, `Albaran` model frozen against the
   confirmed 16-column schema (incl. `expedicion`).
2. Backend skeleton: `core/`, `main.py`, `/health`, Docker Compose, pyproject, CI.
3. Alembic `0001` baseline; `alembic stamp 0001` on production (a metadata-only
   write — creates `alembic_version`; verify `albaranes` row count before/after).
4. Models + repositories + `0002_create_users`; seed the operator via CLI.
5. Auth (`/auth/login`, `/auth/me`, `get_current_user`) + unit tests.
6. Classification port + the full 9-rule test suite. **Highest-value commit** —
   land it before any endpoint depends on it.
7. Albarán endpoints + integration tests. Verify read parity against production
   (row count and a sampled diff versus `supabase-js` output).
8. OCR port + `/scan`. Verify against real albarán photos, side by side with the
   still-live Edge Function.
9. Deploy to Render. Verify all of the above against the public URL.
10. **Cutover** (single frontend commit, the only revertible risk): `apiClient`,
    `LoginScreen`, repoint `albaranCrud`/`scannerService`, delete `supabase.js`,
    add the `kilos` field, update `classifier.js` (rule 1 fix, rule 9, `C.S.`).
11. Soak. Only then delete `supabase/functions/scan-albaran/`.

Steps 1-9 are additive: the running app is untouched. Rollback from step 10 is
`git revert` of that one commit — Supabase and the Edge Function are still live.
Alembic never issues `DROP`/`ALTER` against production, so the schema stays
backward-compatible with `supabase-js` throughout.

---

## Open Questions — Resolutions

**OQ1 — RESOLVED. Live schema confirmed by the owner** via
`information_schema.columns` against production. 16 columns; the code-inferred
model was accurate except: no `updated_at` (removed from the model), an
undocumented `expedicion text` column (now modeled and wired end-to-end — see
"expedicion field" above), `kilos` is unconstrained `numeric` (no precision/scale
in the DB — the model no longer imposes `Numeric(10,2)`), and `hospital`'s real
default is `'H. Alicante'` (noted, not used in practice). `codigo_tipo` is `text`,
confirming D7's `"3.3"` string constant is correctly typed. RLS/`pg_indexes`
were not included in the owner's dump — still worth checking at deploy time
(see checklist), but no longer a hard blocker: `0001_baseline_existing_schema.py`
can now be written from the confirmed column list directly.

**OQ2 — Gemini key reuse. Recommendation: reuse the existing key, no new key.**
Gemini API keys are not caller-bound; quota is per project. The workload is
unchanged (~500 scans/month ≈ 17/day) and the caller count stays at one because
the Edge Function is only *reachable*, not *invoked*, once the frontend cuts over.
Free-tier `gemini-2.5-flash` RPD limits are comfortably above this. Verification
needed: paste the key into Render's env vars and confirm one live scan succeeds at
step 8 while the Edge Function still holds the same key — both callers using one
key concurrently is fine. Contingency: if the key turns out to be restricted by
HTTP referrer or IP, mint a second unrestricted key in the same project (quota is
shared, so nothing else changes).

**OQ6 (raised by `sdd-spec`) — `codigo` for rule 9 / `C.S.`. Resolved provisionally
in D7**: `3.3`, isolated behind one named constant, owner confirmation pending but
non-blocking (low, verified blast radius).

**OQ7 (raised by `sdd-spec`) — rule 1's `"la fe"` phrase unverified against real
data.** Design mitigation: the predicate is a word-boundary regex over an explicit
alias list in `keywords.py`, so widening it after seeing real `destinatario`
values is a list edit plus a parametrized test case, not a logic change. Remains
on the pre-implementation checklist.

**OQ3 — Deploy target. Resolved: Render.** Rationale in the table above; the
decisive factor is that Fly.io no longer offers a free allowance while Render
does, and Render deploys a plain Dockerfile with no VM/CLI concepts. Accepted
cost: ~50s cold start on the free tier, documented in the README.

### Human verification checklist before `sdd-apply`

- [x] **Live `albaranes` schema** dumped and diffed against `models/albaran.py` (OQ1 — resolved; `expedicion` discovered and incorporated).
- [x] **`kilos` column confirmed present** (unconstrained `numeric`).
- [ ] **RLS status** on `albaranes`, and the Postgres role the backend will connect as (not included in the owner's dump — check `SELECT relrowsecurity FROM pg_class WHERE relname='albaranes'` before deploy).
- [ ] **Supavisor pooler connection string** (session mode, port 5432) obtained and tested.
- [ ] **Exact `VALENCIA` alias strings** validated against real production `destinatario` values (rule 1 fix).
- [ ] **`GEMINI_API_KEY`** confirmed unrestricted and in quota.
- [ ] **Real accounting `codigo_tipo` for the `C.S.` sheet** confirmed with the
      hospital (D7 ships `3.3` provisionally — not a blocker).
