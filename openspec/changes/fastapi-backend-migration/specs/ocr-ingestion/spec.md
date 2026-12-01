# Delta for ocr-ingestion

## ADDED Requirements

### Requirement: Authenticated Image Upload

The scan endpoint MUST require a valid JWT per `api-auth`. It MUST accept a base64-encoded image string in the request body under an `image` field.

#### Scenario: Missing image field

- GIVEN a valid JWT
- WHEN the client POSTs a body without an `image` field, or `image` is not a string
- THEN the response MUST be 400

### Requirement: MIME-Type Detection

The system MUST detect the image MIME type from the base64 payload prefix, ported 1:1 from the current Edge Function: prefix `iVBOR` -> `image/png`; prefix `UklGR` -> `image/webp`; otherwise -> `image/jpeg` (default).

#### Scenario: PNG prefix detected

- GIVEN a base64 image starting with `iVBOR`
- WHEN the scan endpoint processes it
- THEN it MUST send `image/png` as the MIME type to Gemini

#### Scenario: Unrecognized prefix defaults to JPEG

- GIVEN a base64 image not starting with `iVBOR` or `UklGR`
- WHEN the scan endpoint processes it
- THEN it MUST send `image/jpeg` as the MIME type to Gemini

### Requirement: Gemini Extraction Call

The system MUST call Gemini 2.5 Flash `generateContent` with the ported Spanish extraction prompt, requesting strict JSON with fields: `fecha, remitente, departamento_remitente, destinatario, departamento_destinatario, mercancia, bultos, tipo_envio, expedicion`. The `expedicion` field (the hospital/service identification number, discovered during live-schema confirmation and not present in the original Edge Function prompt) MUST be added as a 9th extraction target, nullable when not legible on the source document — it is NOT used by `albaran-classification`, only captured and persisted.

#### Scenario: expedicion extracted when legible

- GIVEN a paper albarán photo where the expedición number is legible
- WHEN Gemini extracts the fields
- THEN the response MUST include a non-null `expedicion` string

#### Scenario: expedicion not legible

- GIVEN a paper albarán photo where the expedición number is missing or illegible
- WHEN Gemini extracts the fields
- THEN `expedicion` MUST be `null`, and this MUST NOT reduce `confianza` (the confianza calculation is unchanged — see "confianza Derivation" — it does not count `expedicion`)

#### Scenario: Upstream Gemini error

- GIVEN a valid image and MIME type
- WHEN the Gemini API responds with a non-2xx status
- THEN the response to the client MUST be 502

### Requirement: Response Parsing — Fence Stripping and JSON Extraction

The system MUST collect all text parts from the Gemini response, preferring the last non-"thought" part (falling back to the last part overall if all are marked "thought"). It MUST strip markdown code fences (```json and ```), extract the substring between the first `{` and the last `}`, and parse it as JSON.

#### Scenario: No usable text content

- GIVEN a Gemini response with no text parts
- WHEN the system attempts to select a text part
- THEN the response to the client MUST be 422

#### Scenario: Fenced JSON is stripped and parsed

- GIVEN a Gemini text response wrapped in ` ```json ... ``` ` fences
- WHEN the system parses it
- THEN the fences MUST be removed and the remaining JSON object MUST parse successfully

#### Scenario: Unparseable JSON

- GIVEN a text part that is not valid JSON even after fence-stripping
- WHEN the system attempts `JSON.parse`
- THEN the response to the client MUST be 422

### Requirement: confianza Derivation

The system MUST count how many of the four fields `fecha, remitente, destinatario, mercancia` are non-null and non-empty in the extracted data, then derive `confianza` as: count <= 2 -> `baja`; count == 3 -> `media`; count == 4 -> `alta`.

#### Scenario: All four fields present

- GIVEN extracted data with non-empty `fecha`, `remitente`, `destinatario`, `mercancia`
- WHEN `confianza` is derived
- THEN it MUST be `alta`

#### Scenario: Exactly three fields present

- GIVEN extracted data with three of the four fields non-empty and one null/empty
- WHEN `confianza` is derived
- THEN it MUST be `media`

#### Scenario: Two or fewer fields present

- GIVEN extracted data with two or fewer of the four fields non-empty
- WHEN `confianza` is derived
- THEN it MUST be `baja`

### Requirement: kilos Is Not an OCR Field

The extraction response MUST NOT include a `kilos` field; `kilos` remains manual-entry only in the frontend and is set exclusively via `albaran-api` create/update.

#### Scenario: Successful extraction response shape

- GIVEN a successful scan
- WHEN the response is returned to the client
- THEN it MUST contain the nine extracted fields (including `expedicion`) plus `confianza`, and MUST NOT contain `kilos`

## Open Items

`expedicion` is a new field discovered during live-schema confirmation (not present in the original Edge Function); its extraction behavior is unvalidated against real scanned documents until the first production test in rollout step 8.
