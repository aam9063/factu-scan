# Exploration: Current-State Architecture

> Condensed map of FactuScan as it exists today, captured so `sdd-spec`,
> `sdd-design` and `sdd-tasks` do not need to re-explore the codebase.
> Verified against source on 2026-09-10 (branch `master`).

## Product Context

FactuScan digitizes paper delivery notes ("albaranes") for hospital supply
deliveries at Hospital de Alicante, Spain. Flow: staff photograph a paper
albarán -> OCR extracts structured fields -> a rule-based classifier assigns the
albarán to one of 8 accounting "sheets" (`hoja`) -> a monthly multi-sheet Excel
export is produced for reconciliation. Production system, ~500 albaranes/month,
one operator today.

## Stack

React 19.2.4, Vite 7.3.2, Tailwind 4.2, `vite-plugin-pwa` 1.2, ExcelJS 4.4,
`@supabase/supabase-js` 2.49. Plain JavaScript, no TypeScript. No test runner is
configured (no vitest/jest, no `*.test.*` files). Scripts: `dev`, `build`,
`lint`, `preview`.

## Current Backend Surface (everything being replaced)

| File | Role |
|------|------|
| `src/services/supabase.js` | Supabase client init from `VITE_SUPABASE_URL` / `VITE_SUPABASE_ANON_KEY` |
| `src/services/albaranCrud.js` | All persistence via `supabase.from('albaranes')` |
| `src/services/scannerService.js` | `supabase.functions.invoke('scan-albaran', { body: { image } })` |
| `supabase/functions/scan-albaran/index.ts` | Deno Edge Function wrapping Gemini 2.5 Flash |

No Supabase Auth and no Supabase Storage are used anywhere. The app has **zero
authentication** — the anon key alone grants access to the data.

### `albaranCrud.js` operations

- `saveAlbaran(data)` — insert, returns `{ data, error }`.
- `getAlbaranes(filters)` — filters `{ hospital?, hoja?, mes?, año? }`. `mes` and
  `año` only apply when **both** are present, and are translated into a
  `[start, end)` range filter on `fecha`; otherwise the date filter is skipped.
- `updateAlbaran(id, data)`, `deleteAlbaran(id)`.
- `getAlbaranesByMonth(hospital, year, month)` — used by the export panel.

### `scan-albaran` Edge Function

1. Detects mime type from the base64 prefix: `iVBOR` -> png, `UklGR` -> webp,
   otherwise jpeg.
2. Calls `gemini-2.5-flash:generateContent` (REST, `GEMINI_API_KEY` secret) with
   a Spanish prompt describing the two known paper layouts: the Khavaeva Reyes
   S.L.U. handwritten form and the Generalitat Valenciana "Solicita Servicio de
   Mensajería" form.
3. Requests strict JSON: `fecha, remitente, departamento_remitente,
   destinatario, departamento_destinatario, mercancia, bultos, tipo_envio`.
4. Collects all response text parts, prefers the **last non-"thought" part**,
   strips markdown fences, parses JSON.
5. Derives `confianza` (`baja` / `media` / `alta`) from how many of four key
   fields (`fecha`, `remitente`, `destinatario`, `mercancia`) came back non-null.

Note: `kilos` is **not** an OCR output field — it is manual-entry only.

## Classification Engine (`src/services/classifier.js`)

Pure function `classify(albaran)` -> `{ hoja, codigo }`. Ordered, first-match-wins
list of 8 rules doing lowercased substring checks. Falls through to
`{ hoja: 'sin clasificar', codigo: null }`.

| # | Rule | Condition (lowercased `includes`) | hoja | codigo |
|---|------|-----------------------------------|------|--------|
| 1 | Valencia | `destinatario` contains `fe` OR `general valencia` | `VALENCIA` | 3.7 |
| 2 | Paquetería | `remitente` has `farmacia` AND `mercancia` has `paquetería`/`paqueteria` | `Paquetería` | 3.3 |
| 3 | CTA/San Juan | `remitente` OR `destinatario` has `cta`/`san juan` | `CTA-SAN JUAN ORDINARIOS` | 3.6 |
| 4 | Nacional | `destinatario` matches `NATIONAL_DESTINATIONS` | `NACIONAL` | 3.3 |
| 5 | Provincial | `mercancia` has `muestra`/`préstamo` AND both parties match `PROVINCIAL_HOSPITALS` | `Provincial` | 3.3 |
| 6 | Salud pública | `remitente` has `c.s.p`/`salud pública` AND `mercancia` has `vacunas` | `C.S.PUBLICA` | 3.3 |
| 7 | Almacén | `departamento_remitente` OR `remitente` has `almacén`/`almacen` | `Almacén` | 3.2 |
| 8 | Farmacia | `departamento_remitente` OR `remitente` has `farmacia` | `Farmacia` | 3.2 |

Keyword lists: `PROVINCIAL_HOSPITALS` (alicante, elda, elche, alcoy, torrevieja,
villajoyosa, denia, orihuela, marina baixa, vega baja), `NATIONAL_DESTINATIONS`
(puerta del hierro, carlos iii, sant pau, secugen, cima lab, pamplona,
barcelona, madrid, fib).

The module also exports `SHEET_COLUMNS`, the per-sheet Excel column layout.
`VALENCIA` and `Almacén` have 5 columns (they include "Tipo de envío"); the
other six have 4.

### Dead code: health centers

`HEALTH_CENTERS = ['c.s.', 'c. s.', 'centro de salud', 'pas ', 'sanvi', 'domus']`
(line 13) and `isHealthCenter(text)` (lines 31-33) are defined but **never
referenced by any rule**. Confirmed by grep: the only two occurrences in
`src/` are the definitions themselves. This change activates them as a real 9th
rule — see the proposal's open questions for the unresolved details.

## Frontend Flow

`src/context/AppContext.jsx` holds `albaranes` and view state. Components:
`Scanner` (capture/upload) -> `ReviewForm` (editable fields, re-runs `classify()`
on **every keystroke** for live preview) -> save -> `AlbaranList` /
`AlbaranCard` (list + filters) -> `ExportPanel` (`excelExport.js`, ExcelJS,
client-side .xlsx generation grouped by `hoja`).

`hospital` is hardcoded client-side to `'Alicante'` in `ReviewForm.jsx`.

### Confirmed bug: `kilos` is never captured

`ReviewForm.jsx:87` includes `kilos: formData.kilos ? Number(formData.kilos) : null`
in the save payload, and `AlbaranCard.jsx:46,49` renders it — but the `FIELDS`
array that drives the form has no `kilos` entry, so `formData.kilos` is always
`undefined` and every row is persisted with `kilos = null`.

## Inferred `albaranes` Schema (NOT yet verified against the live database)

Derived from code usage only. **Must be confirmed before `sdd-design` finalizes
the SQLAlchemy model.**

| Column | Inferred type |
|--------|---------------|
| `id` | uuid, PK |
| `fecha` | date |
| `remitente` | text |
| `departamento_remitente` | text, nullable |
| `destinatario` | text |
| `departamento_destinatario` | text, nullable |
| `mercancia` | text, nullable |
| `bultos` | int, nullable |
| `kilos` | numeric, nullable (always null in practice — see bug above) |
| `tipo_envio` | text, nullable |
| `hospital` | text |
| `hoja` | text |
| `codigo_tipo` | text, nullable |
| `confianza_ocr` | text |
| `created_at` / `updated_at` | timestamptz (likely) |

Unknown from code: nullability constraints, defaults, indexes, and whether RLS
policies exist on the table.

## Non-Obvious Findings

1. **Rule 1 is a substring trap.** `destinatario.includes('fe')` matches the
   bigram anywhere — "Jefe de Servicio", "Enfermería", "Fernández" all classify
   as `VALENCIA`, and because rule 1 runs first it shadows every later rule.
   Historical production rows were classified under this behavior.
2. **The health-center rule has an ordering constraint.** The keyword `'c.s.'` is
   a prefix of `'c.s.p'`, so a 9th rule placed before rule 6 would swallow
   `C.S.PUBLICA` matches. It must run after rule 6.
3. **The app is a PWA** (`vite-plugin-pwa`). Swapping the API origin affects
   service-worker caching, CORS and where the auth token is stored.
4. **`classify()` runs on every keystroke** in `ReviewForm`, which is why a
   client-side mirror is retained rather than calling the API per character.
