# Delta for albaran-api

## ADDED Requirements

### Requirement: Authenticated CRUD Contract

All endpoints in this capability MUST require a valid JWT per the `api-auth` capability. The system MUST support: create (insert one albarán), list (with optional filters), update (by id), and delete (by id). Create and update MUST accept the full field set: `fecha, remitente, departamento_remitente, destinatario, departamento_destinatario, mercancia, bultos, kilos, expedicion, tipo_envio, hospital, hoja, codigo_tipo, confianza_ocr`. `expedicion` (hospital/service identification number, confirmed present on the live table) is a plain nullable text field with no server-side validation beyond type — it is not used by classification.

#### Scenario: Create an albarán

- GIVEN a valid JWT and a complete albarán payload
- WHEN the client POSTs to the create endpoint
- THEN the response MUST be 201 with the created record including its generated `id`

#### Scenario: Update an existing albarán

- GIVEN a valid JWT and an existing albarán `id`
- WHEN the client sends an update with changed fields
- THEN the response MUST be 200 with the updated record reflecting those changes

#### Scenario: Delete an existing albarán

- GIVEN a valid JWT and an existing albarán `id`
- WHEN the client sends a delete request
- THEN the response MUST be 200/204 and the record MUST no longer appear in subsequent list results

#### Scenario: Unauthenticated request rejected

- WHEN any CRUD endpoint is called without a valid JWT
- THEN the response MUST be 401 and no data MUST be read, created, updated, or deleted

### Requirement: List Filter Semantics — hospital, hoja, mes+año

The list endpoint MUST accept optional filters `hospital`, `hoja`, `mes`, and `año`. The `mes`/`año` date-range filter MUST apply ONLY when both `mes` AND `año` are present in the request; if only one of the two is present, the date filter MUST be silently skipped (not an error) while other filters still apply. This mirrors the current `getAlbaranes`/`getAlbaranesByMonth` behavior exactly.

When both `mes` and `año` are present, the system MUST filter `fecha` using a half-open range `[start-of-month, start-of-next-month)`.

#### Scenario: hospital and hoja filters only

- GIVEN albaranes across multiple hospitals and sheets
- WHEN the client lists with `hospital` and `hoja` but no `mes`/`año`
- THEN only records matching both `hospital` and `hoja` MUST be returned, unfiltered by date

#### Scenario: mes and año both present

- GIVEN albaranes with `fecha` values across several months
- WHEN the client lists with `mes=3` and `año=2026`
- THEN only records with `fecha` in `[2026-03-01, 2026-04-01)` MUST be returned

#### Scenario: mes present without año — date filter skipped

- GIVEN albaranes across multiple months
- WHEN the client lists with `mes=3` only (no `año`)
- THEN the date range filter MUST NOT be applied, and results MUST be filtered only by any other provided filters

#### Scenario: año present without mes — date filter skipped

- WHEN the client lists with `año=2026` only (no `mes`)
- THEN the date range filter MUST NOT be applied

### Requirement: kilos Field Round-Trip

The system MUST persist a non-null `kilos` value when provided on create, and MUST return that same value unchanged on subsequent reads. This fixes the current bug where `kilos` is always persisted as `null` because the frontend never sends it.

#### Scenario: Non-null kilos round-trips

- GIVEN a create payload with `kilos: 12.5`
- WHEN the client creates the albarán and then reads it back (list or get-by-id)
- THEN the returned record MUST have `kilos: 12.5` (not `null`)

#### Scenario: kilos omitted defaults to null

- GIVEN a create payload without `kilos`
- WHEN the client creates the albarán
- THEN the stored `kilos` MUST be `null` (no default fabricated)

## Open Items

- A single `id` retrieved via `getAlbaranesByMonth` maps to the same list endpoint with `mes`+`año`+`hospital` filters — no separate endpoint is required unless `sdd-design` finds a performance reason to split it.
