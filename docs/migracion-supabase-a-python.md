# FactuScan — Informe de migración: de Supabase a un backend Python

> Documento de referencia del proyecto, escrito para poder contar el caso completo
> (problema → propuesta → desarrollo → migración) en un hilo técnico.
> Estado: backend FastAPI completo y verificado en local; despliegue pendiente.

---

## Índice

1. [El problema](#1-el-problema)
2. [La primera solución: Supabase como backend total](#2-la-primera-solución-supabase-como-backend-total)
3. [Qué se quedó en Supabase y por qué](#3-qué-se-quedó-en-supabase-y-por-qué)
4. [Qué se migró a Python y por qué](#4-qué-se-migró-a-python-y-por-qué)
5. [Arquitectura objetivo](#5-arquitectura-objetivo)
6. [Cómo funciona el OCR con Gemini](#6-cómo-funciona-el-ocr-con-gemini)
7. [Cómo se clasifican los albaranes](#7-cómo-se-clasifican-los-albaranes)
8. [El frontend](#8-el-frontend)
9. [Seguridad: del anon key al JWT](#9-seguridad-del-anon-key-al-jwt)
10. [Estrategia de migración: estrangulamiento](#10-estrategia-de-migración-estrangulamiento)
11. [Pruebas y verificación](#11-pruebas-y-verificación)
12. [Despliegue](#12-despliegue)
13. [Antes y después](#13-antes-y-después)
14. [Qué falta](#14-qué-falta)
15. [Decisiones y porqués](#15-decisiones-y-porqués)

---

## 1. El problema

**Cliente:** KHAVAEVA REYES S.L.U. — mensajería hospitalaria, Hospital de Alicante.

**Operación real:** ~500 albaranes al mes, una sola persona encargada.

**El flujo original era manual y en papel:**

1. Llegan albaranes en papel de dos formatos distintos.
2. La operaria lee cada uno y transcribe a mano los datos a una hoja de cálculo.
3. Decide a qué "hoja" contable corresponde cada albarán, según reglas que sólo
   existen en su cabeza.
4. Al cerrar el mes, entrega un Excel con varias pestañas para la conciliación
   contable.

**Los dos formatos de papel:**

| Formato | Emisor | Particularidad |
|---|---|---|
| Formato 1 | KHAVAEVA REYES S.L.U. | Formulario propio, escrito **a mano** con abreviaturas |
| Formato 2 | Generalitat Valenciana | "Solicita Servicio de Mensajería", con logos y campos nominales |

**Dolores concretos:**

- **Tiempo:** transcribir cientos de documentos al mes es trabajo mecánico puro.
- **Errores:** un dígito mal copiado en una fecha o un importe descuadra la
  conciliación del mes.
- **Conocimiento no codificado:** las reglas de clasificación viven en la cabeza
  de una persona. Si esa persona falta, el proceso se detiene.
- **Nula trazabilidad:** no hay forma de saber qué albarán generó qué fila.
- **Recaptura:** los datos ya vienen impresos en el papel; se vuelven a "capturar"
  a mano, con todo lo que eso implica.

**El objetivo del producto:** fotografiar el albarán con el móvil, obtener los
datos estructurados automáticamente, revisarlos, guardarlos, y descargar al final
del mes un Excel con una pestaña por tipo de envío.

---

## 2. La primera solución: Supabase como backend total

La primera versión resolvió el problema de negocio en muy poco tiempo usando
**Supabase como backend completo**: base de datos, API y función de IA en un solo
proveedor. Una PWA hecha con React 19, Vite 7, Tailwind 4 y `vite-plugin-pwa`.

### 2.1 Piezas de la primera versión

| Pieza | Dónde vivía | Qué hacía |
|---|---|---|
| Base de datos | Supabase Postgres | Tabla `albaranes` (16 columnas) |
| API REST | Supabase **PostgREST** | CRUD automático sobre la tabla, sin escribir backend |
| OCR | **Edge Function** `scan-albaran` (Deno) | Llamaba a Gemini 2.5 Flash y devolvía los campos |
| Autenticación | **Ninguna** | El navegador usaba el *anon key* público |
| Clasificación | `src/services/classifier.js` | 8 reglas en el navegador |
| Export Excel | `src/services/excelExport.js` | ExcelJS en el navegador, 8 pestañas |

### 2.2 El flujo tal como funcionaba

```
Móvil (PWA)                          Supabase
-----------                          --------
Foto del albarán
   |
   | base64
   v
scannerService.js  ────────────────>  Edge Function (Deno)
                                          |
                                          | HTTPS
                                          v
                                      Gemini 2.5 Flash
                                          |
                                          v
                                   campos extraídos
   <──────────────────────────────────────┘
   |
   v
ReviewForm.jsx  → classify() en el navegador (preview)
   |
   | insert (anon key)
   v
albaranCrud.js  ───────────────────>  PostgREST → tabla albaranes
                                          |
   <── list / update / delete ────────────┘
   |
   v
excelExport.js → .xlsx multi-pestaña (en el navegador)
```

### 2.3 Por qué fue una buena primera decisión

- **Velocidad:** no hubo que escribir ni desplegar un servidor. PostgREST da una
  API REST completa sobre la tabla sin una línea de código.
- **Costo cero:** el plan gratuito cubría de sobra ~500 escaneos al mes.
- **Sin operación:** no hay servidores que mantener, ni contenedores, ni CI de
  despliegue.
- **Ajuste al problema:** un operario, un hospital, cero necesidad de tiempo real,
  cero necesidad de multi-tenancy. Toda la parafernalia de un backend propio era
  coste sin retorno en esa fase.

Con eso el cliente dejó de transcribir a mano. El producto funcionó y sigue
funcionando en producción.

### 2.4 Los problemas que aparecieron después

Estos problemas no son teóricos: son los que motivaron la migración.

1. **Cero autenticación sobre datos de un hospital.**
   El *anon key* de Supabase viaja en el bundle del navegador — es público por
   diseño. Sin políticas RLS, cualquiera que abra las DevTools puede leer, editar
   o borrar **todos** los albaranes de producción. Para datos de un hospital, eso
   es inaceptable.

2. **Lógica de negocio en el cliente.**
   Las 8 reglas de clasificación vivían en `classifier.js`, dentro del bundle. El
   servidor no las conocía: aceptaba cualquier `hoja` que el cliente le mandara.
   Un cliente modificado puede escribir `hoja = "NACIONAL"` en un albarán que no
   lo es y **corromper la conciliación contable del mes**. Además, la lógica no se
   podía probar con tests automatizados.

3. **Cero pruebas.**
   No había runner de tests en el frontend. Ni una sola prueba.

4. **La "API" era una tabla.**
   El contrato entre frontend y backend era la forma física de la tabla: cada
   columna nueva era un cambio de contrato, y cualquier `select *` acoplaba el
   cliente al esquema.

5. **El endpoint de IA quedó sin control.**
   La Edge Function se invocaba con el anon key y tenía CORS `*`. Consume cuota
   de un servicio pago y no tenía ninguna barrera.

6. **Permisos imposibles.**
   Nada se puede restringir por rol porque no hay identidad. No hay "quién hizo
   qué", ni auditoría.

---

## 3. Qué se quedó en Supabase y por qué

**Decisión: la base de datos se queda en Supabase. Sólo se migra la capa de API.**

Esto no es pereza: es la decisión con mejor relación riesgo/beneficio.

### 3.1 Por qué la base de datos no se mueve

| Razón | Detalle |
|---|---|
| **Cero riesgo sobre datos reales** | Hay datos de producción en uso. Moverlos implica exportar, transformar, importar y validar. Un error ahí es pérdida de información contable. El beneficio de moverla es **cero**. |
| **Ya es Postgres estándar** | No es un formato propietario. Supabase es Postgres gestionado. Si algún día hay que salir, se hace con `pg_dump`, sin reescribir el modelo. |
| **Conectar directo elimina el intermediario** | El backend Python se conecta **como rol de Postgres**, por TCP. PostgREST desaparece de la ecuación, pero la base sigue donde está. |
| **Backups y operación gratis** | Copias de seguridad gestionadas, réplicas y panel: nada de eso se quiere reimplementar. |
| **Migrar la base no arregla nada** | Los problemas reales (auth, lógica en el cliente, tests) están en la capa de API. Mover la base no toca ninguno. |

### 3.2 La tabla `albaranes` intacta

La tabla existente tiene **16 columnas** y **no se modifica**:

```
id                        uuid      PK, gen_random_uuid()
fecha                     date
remitente                 text
departamento_remitente    text      nullable
destinatario              text
departamento_destinatario text      nullable
mercancia                 text      nullable
bultos                    integer   nullable
kilos                     numeric   nullable
expedicion                text      nullable   ← columna real, no documentada
tipo_envio                text      nullable
hospital                  text      default 'H. Alicante'
hoja                      text      nullable
codigo_tipo               text      nullable
confianza_ocr             text      default 'alta'
created_at                timestamptz
```

Particularidades descubiertas al verificar el esquema real contra el inferido
del código (nadie las había documentado):

- **`expedicion` existía en producción y no aparecía en ningún archivo del
  proyecto.** Es el número que identifica el servicio/hospital del albarán — un
  dato más fiable que el texto libre. Se decidió capturarlo por OCR y mostrarlo,
  **sin** usarlo todavía para clasificar.
- **No existe `updated_at`.** Se creía que sí.
- **`kilos` es `numeric` sin precisión ni escala.** Se creía `numeric(10,2)`.
- **`hoja` y `confianza_ocr` son nullable.**

### 3.3 Lo único que se agregó a la base

Una tabla nueva, `users`, para el único operario del sistema:

```sql
id               uuid PK
username         text UNIQUE NOT NULL
hashed_password  text NOT NULL       -- bcrypt
is_active        bool DEFAULT true
created_at       timestamptz DEFAULT now()
```

Sin roles, sin email, sin recuperación de contraseña: es un sistema de un solo
operario y el alcance se respetó.

### 3.4 La regla de oro: nunca DDL destructivo en producción

`alembic/env.py` **aborta** cualquier `upgrade`/`downgrade` dirigido a un host
`*.supabase.co` o `*.pooler.supabase.com`, salvo que se pase
`ALEMBIC_ALLOW_PROD=1` de forma explícita.

La producción se lleva al estado de la migración base con `alembic stamp 0001`:
escribir una fila de metadatos, **sin ejecutar DDL**. Cualquier base vacía
(local, CI) sí corre `alembic upgrade head` y obtiene un esquema fiel.

Esto convierte "no toques producción" de una buena intención en un **invariante
ejecutable**: el guard corre antes de conectar y falla ruidosamente.

---

## 4. Qué se migró a Python y por qué

Se migra **toda la capa de API**. Lo que antes era "el navegador hablando con
PostgREST + una Edge Function", ahora es "el navegador hablando con un backend
propio que sí controla todo".

| Antes | Después | Por qué |
|---|---|---|
| PostgREST con anon key | `POST /auth/login` → JWT | Sin identidad no hay permisos, ni auditoría, ni datos protegidos |
| `anon key` en el bundle | Token en `localStorage`, expira en 12 h | El anon key es público por diseño; un token temporal no |
| Edge Function `scan-albaran` (Deno) | `services/ocr/` en FastAPI | Misma función, pero dentro del backend autenticado y **probada con tests** |
| `classifier.js` decide qué se guarda | El **servidor** decide; el JS queda como preview | El cliente no puede corromper la contabilidad |
| Sin tests | **69 tests** (unitarios + integración) | Regresión detectable en la lógica que mueve dinero |
| Tabla = contrato | **Esquemas Pydantic** = contrato | Se puede cambiar la base sin romper la API pública |

### 4.1 Lo que **no** se migró (y por qué)

- **El export a Excel sigue en el navegador** (`excelExport.js` + ExcelJS).
  Ya funciona, no necesita permisos especiales ni datos que el frontend no tenga,
  y generar un `.xlsx` en el servidor agregaría un endpoint y una transferencia
  grande sin resolver ningún problema. Si en el futuro hay que emitir el Excel
  desde el backend, es un endpoint nuevo, no una migración.
- **El clasificador del navegador se conserva**, pero degradado a *preview*.
  `ReviewForm` reclasifica en cada tecla; hacer una llamada HTTP por tecla sería
  inaceptable. Se mantiene un espejo local **sólo para la vista previa**: si el
  espejo se desvía del servidor, se ve mal en pantalla, pero **nunca se guarda
  mal**.
- **Supabase Auth y Storage**: no se usaban, así que no había nada que reemplazar.

---

## 5. Arquitectura objetivo

### 5.1 Forma general

```
PWA (navegador)  ──HTTPS + JWT──>  FastAPI (Render)  ──TCP/SSL──>  Supabase Postgres
                                          │
                                          └────HTTPS────>  Gemini 2.5 Flash
```

### 5.2 Capas del backend

```
backend/
├── app/
│   ├── main.py            FastAPI, CORS, manejadores de error, /health
│   ├── cli.py             create-user (typer)
│   ├── core/
│   │   ├── config.py      Settings desde entorno, falla rápido si falta algo
│   │   ├── database.py    engine, sesión, get_db, detección de host de producción
│   │   ├── security.py    bcrypt (pwdlib) + JWT (pyjwt, HS256)
│   │   └── errors.py      jerarquía AppError + envelope uniforme
│   ├── models/            SQLAlchemy 2.0 (albaran, user, base)
│   ├── schemas/           Pydantic: contrato de entrada/salida
│   ├── repositories/      única capa que construye SQL
│   ├── services/          reglas de negocio
│   │   ├── auth_service.py
│   │   ├── albaran_service.py
│   │   ├── classification/  ← PURO: sin fastapi, sin sqlalchemy
│   │   └── ocr/             ← client + parser puro
│   └── api/
│       ├── deps.py        oauth2_scheme, get_current_user
│       └── v1/            auth, albaranes, scan, router
├── alembic/               env.py (con guard) + versions 0001, 0002
└── tests/                 unit/ + integration/ + fixtures/
```

**Decisión de diseño:** capas pragmáticas (`api / services / repositories /
models`), **no** arquitectura hexagonal. Hay una sola base de datos, un solo
proveedor de OCR y un solo operario: interfaces abstractas con una única
implementación son ceremonia sin sustitución posible. La testabilidad real se
consigue donde importa: `classification/` y `ocr/parser.py` son **funciones puras
sin imports de framework ni de base de datos**.

### 5.3 Contrato de la API

| Método | Ruta | Auth | Éxito | Errores |
|---|---|---|---|---|
| GET | `/health` | no | 200 | — |
| POST | `/api/v1/auth/login` | no | 200 token | 401, 422 |
| GET | `/api/v1/auth/me` | sí | 200 | 401 |
| GET | `/api/v1/albaranes` | sí | 200 lista | 401, 422 |
| POST | `/api/v1/albaranes` | sí | 201 | 401, 422 |
| GET | `/api/v1/albaranes/{id}` | sí | 200 | 401, 404 |
| PATCH | `/api/v1/albaranes/{id}` | sí | 200 | 401, 404, 422 |
| DELETE | `/api/v1/albaranes/{id}` | sí | 204 | 401, 404 |
| POST | `/api/v1/scan` | sí | 200 | 401, 400, 422, 502, 504 |

Envelope de error, uniforme para todo:

```json
{"error": {"code": "VALIDATION_ERROR", "message": "...", "details": [...]}}
```

### 5.4 Filtros del listado (paridad exacta con el original)

`hospital` y `hoja` son igualdad. `mes` + `anio` se traducen a un rango
**semiabierto** `[inicio-de-mes, inicio-del-mes-siguiente)` sobre `fecha`.

Detalle no obvio que se preservó a propósito: **el filtro de fecha se aplica sólo
si vienen `mes` y `anio` juntos.** Si llega uno solo, se ignora en silencio (no
es error). Así se comportaba `getAlbaranes` en el cliente y se replicó 1:1.

---

## 6. Cómo funciona el OCR con Gemini

Esta es la pieza con más matices. El objetivo era **portar 1:1** el comportamiento
de la Edge Function: mismo modelo, mismo prompt, mismas rarezas, para que el
resultado no cambie al cambiar de lenguaje.

### 6.1 Pipeline completo

```
[1] Móvil: <input capture="environment"> → foto
        │ FileReader.readAsDataURL → "data:image/jpeg;base64,/9j/..."
        ▼
[2] scannerService.js: quita el prefijo "data:...;base64,"
        │ POST /api/v1/scan  {"image": "<base64>"}   + Bearer JWT
        ▼
[3] FastAPI: get_current_user  → 401 si no hay token válido
        │
        ▼
[4] detect_mime_type(base64)            (función pura)
        iVBOR… → image/png
        UklGR… → image/webp
        resto  → image/jpeg
        │
        ▼
[5] GeminiClient.generate()
        POST https://generativelanguage.googleapis.com/v1beta/
             models/gemini-2.5-flash:generateContent?key=…
        body:
          contents.parts = [ {text: PROMPT}, {inline_data: {mime_type, data}} ]
          generationConfig = { temperature: 0.1, maxOutputTokens: 8192 }
        │
        ▼
[6] select_text_part(respuesta)         (función pura)
        recolecta TODOS los parts de texto de TODOS los candidates
        prefiere el ÚLTIMO que NO sea "thought"
        si todos son thought → el último igual
        si no hay ninguno → 422
        │
        ▼
[7] parse_extraction(texto)             (función pura)
        quita ```json y ```
        recorta desde el primer "{" hasta el último "}"
        reemplaza \r \n \t por espacio
        json.loads → si falla → 422
        │
        ▼
[8] derive_confianza(campos)            (función pura)
        cuenta no-nulos de: fecha, remitente, destinatario, mercancia
        ≤2 → "baja"   3 → "media"   4 → "alta"
        │
        ▼
[9] Respuesta 200: { data: {9 campos}, confianza }
        ▼
[10] ReviewForm: el operario revisa y corrige
```

### 6.2 El prompt (extracto real)

Está en `backend/app/services/ocr/prompt.py` y es una copia literal del original,
más un campo nuevo:

```
Eres un sistema de extracción de datos de albaranes hospitalarios españoles.

EXISTEN DOS FORMATOS DE ALBARÁN:

FORMATO 1 — Albarán de KHAVAEVA REYES S.L.U.:
- Logo de Khavaeva Reyes arriba
- Campos: REMITENTE, DEPARTAMENTO del remitente, DESTINATARIO,
  MERCANCÍA, BULTOS, FECHA, TIPO DE ENVIO
- Escritos A MANO con abreviaturas

FORMATO 2 — Albarán de la GENERALITAT VALENCIANA
  ("Solicita Servicio de Mensajería"):
- "H.G.U.A. ALMACEN GENERAL" = remitente es H. Alicante,
  departamento_remitente = "Almacén"
- "Empresa que envía" = remitente, "Empresa que recibe" = destinatario
- Fecha abajo

Extrae estos campos y devuelve SOLO un JSON válido:
{"fecha","remitente","departamento_remitente","destinatario",
 "departamento_destinatario","mercancia","bultos","tipo_envio","expedicion"}

REGLAS:
- departamento_remitente es CRÍTICO: Farmacia, Almacén, Pediatría, …
- H.=Hospital, H.G.U.A.=…, C.S.=Centro de Salud, CTA=Centro de Transfusión
- Fechas: convertir SIEMPRE a YYYY-MM-DD
- expedicion: número/código del servicio/hospital, si aparece; si no, null
- Campos no legibles: null
- SOLO JSON, sin markdown, sin explicaciones.
```

**Por qué el prompt describe los dos formatos explícitamente:** son documentos
reales y distintos. Sin esa descripción, el modelo confunde "Empresa que envía"
con el remitente del formato 1, y el campo `departamento_remitente` (que es el
que decide la clasificación) sale mal.

### 6.3 Detalles que parecen raros y no lo son

| Detalle | Por qué |
|---|---|
| `temperature: 0.1` | Extracción de datos, no creatividad. Se quiere la respuesta más determinista posible. |
| `maxOutputTokens: 8192` | Gemini 2.5 razona antes de responder y esos tokens de razonamiento cuentan. Con menos, la respuesta se corta. |
| Preferir el **último part no-`thought`** | Gemini 2.5 puede devolver varios `parts`, algunos marcados `thought: true` (razonamiento interno). El dato útil es el último que no es razonamiento. |
| Quitar las vallas ```` ```json ```` | Aunque el prompt dice "SOLO JSON", el modelo a veces envuelve la respuesta en markdown. |
| Recortar entre el primer `{` y el último `}` | A veces agrega texto antes o después. |
| Reemplazar `\r\n\t` por espacio | Saltos de línea dentro de strings rompen el JSON. |
| `bultos` → `int(float(x))` | El modelo puede devolver `"2"`, `2` o `2.0`. |
| `expedicion` **no** cuenta para `confianza` | El cálculo de confianza se preservó idéntico al original para no cambiar el comportamiento. |

### 6.4 Mapa de errores

| Situación | HTTP | Código |
|---|---|---|
| Sin token / token inválido | 401 | `UNAUTHORIZED` |
| Falta `image` o no es string | 400 | `BAD_REQUEST` |
| Gemini devuelve no-2xx | 502 | `OCR_UPSTREAM_ERROR` |
| Gemini no responde en 30 s | 504 | `OCR_TIMEOUT` |
| Sin parts de texto | 422 | `OCR_PARSE_ERROR` |
| JSON ilegible tras limpiar | 422 | `OCR_PARSE_ERROR` |

### 6.5 Decisión clave: `/scan` no guarda y no clasifica

`POST /scan` **sólo extrae**. No persiste y no clasifica.

Motivo: el OCR se equivoca. Si el scan guardara directo, un error de lectura
entraría a la contabilidad sin que nadie lo mire. Separarlo mantiene el endpoint
idempotente y deja al operario en el medio: **foto → propuesta → corrección
humana → guardado**. La clasificación ocurre recién en el `POST /albaranes`,
sobre datos ya validados.

---

## 7. Cómo se clasifican los albaranes

### 7.1 El mecanismo

Cada albarán se asigna a **una hoja** (una pestaña del Excel) y a un
**código contable** (`codigo_tipo`). Se usan 9 reglas evaluadas **en orden
estricto**: gana la primera que coincide, las siguientes ni se evalúan.

Las comparaciones son *substring* case-insensitive sobre el campo en minúsculas,
sin normalizar acentos (se conservan las variantes `préstamo`/`prestamo`,
`almacén`/`almacen`, `paquetería`/`paqueteria` como en el original).

Si ninguna coincide: `{ hoja: "sin clasificar", codigo: null }`.

### 7.2 Las 9 reglas

| # | Regla | Condición | hoja | código |
|---|---|---|---|---|
| 1 | Valencia | `destinatario` contiene `"la fe"` o `"general valencia"` (con límite de palabra) | `VALENCIA` | 3.7 |
| 2 | Paquetería | `remitente` tiene `farmacia` **y** `mercancia` tiene `paquetería`/`paqueteria` | `Paquetería` | 3.3 |
| 3 | CTA / San Juan | `remitente` **o** `destinatario` tiene `cta` / `san juan` | `CTA-SAN JUAN ORDINARIOS` | 3.6 |
| 4 | Nacional | `destinatario` está en la lista nacional | `NACIONAL` | 3.3 |
| 5 | Provincial | `mercancia` tiene `muestra`/`préstamo` **y** ambas partes son provinciales | `Provincial` | 3.3 |
| 6 | C.S. Pública | `remitente` tiene `c.s.p`/`salud pública` **y** `mercancia` tiene `vacunas` | `C.S.PUBLICA` | 3.3 |
| 7 | Almacén | `departamento_remitente` **o** `remitente` tiene `almacén`/`almacen` | `Almacén` | 3.2 |
| 8 | Farmacia | `departamento_remitente` **o** `remitente` tiene `farmacia` | `Farmacia` | 3.2 |
| 9 | C.S. (nueva) | `remitente` coincide con lista de centros de salud | `C.S.` | `3.3` (provisional) |

Listas de apoyo:

- **Provinciales:** alicante, elda, elche, alcoy, torrevieja, villajoyosa, denia,
  orihuela, marina baixa, vega baja
- **Nacionales:** puerta del hierro, carlos iii, sant pau, secugen, cima lab,
  pamplona, barcelona, madrid, fib
- **Centros de salud:** `c.s.`, `c. s.`, `centro de salud`, `pas `, `sanvi`, `domus`

### 7.3 Los dos cambios respecto al original

**(a) Bug de la regla 1, corregido.**
La regla original era `destinatario.includes('fe')`. Ese *bigram* aparece en
"Je**fe** de Servicio", "Enfermería", "Fernández", "Ala Fernández"… y como la
regla 1 se evalúa **primero**, cualquier destinatario con esas palabras se
clasificaba como `VALENCIA`, tapando todas las reglas posteriores.

Se reemplazó por una expresión regular con límite de palabra sobre una lista
explícita de alias: `\b(la fe|hospital la fe|general valencia)\b`.

Efecto: `"Hospital Universitari i Politècnic La Fe"` → `VALENCIA`;
`"Dr. Fernández, Jefe de Servicio"` → ya **no** es `VALENCIA`.

> Como la clasificación corre **sólo al escribir** y nunca se rellena hacia
> atrás, esta corrección **no toca ninguna fila histórica**: sólo afecta a
> albaranes nuevos.

**(b) Regla 9 activada.**
`HEALTH_CENTERS` y `isHealthCenter()` existían en el código original pero
**nunca se usaban** (código muerto). Se activaron como novena regla con hoja
propia `C.S.`, **distinta** de `C.S.PUBLICA`.

Restricción no obvia: la regla 9 va **última** porque el keyword `"c.s."` es
prefijo de `"c.s.p"`. Si fuera antes, se comería todos los `C.S.PUBLICA`. Hay un
test específico que verifica justamente eso: un albarán `C.S.P. Salud Pública` +
`Vacunas` debe quedar en `C.S.PUBLICA`, no en `C.S.`.

### 7.4 Por qué el servidor manda

`POST`/`PATCH /albaranes` **ignoran** cualquier `hoja`/`codigo_tipo` que mande el
cliente: siempre recalculan desde los campos guardados. Los esquemas
`AlbaranCreate`/`AlbaranUpdate` ni siquiera aceptan esos campos.

El `classify()` de JavaScript se conserva **sólo** para el preview en vivo de
`ReviewForm` (reclasifica en cada tecla, sin red). Está marcado con un comentario
de cabecera que dice "preview-only" y apunta a
`backend/app/services/classification/rules.py` como fuente de verdad.

Resultado: si el espejo JS se desvía, el operario ve una **vista previa
equivocada** pero **nunca se guarda un dato equivocado**.

### 7.5 El código contable provisional

La regla 9 necesitaba un `codigo_tipo` y **no existía en ninguna parte**: era
código dormido, nunca se le asignó código contable. Se resolvió con `3.3`
(aislado en una constante `CS_CODIGO`), que es el código de todas las hojas de 4
columnas no-Almacén/no-Farmacia, incluida su vecina `C.S.PUBLICA`.

Impacto si está mal, verificado y no supuesto: `codigo_tipo` se guarda y se
muestra como etiqueta; `excelExport` agrupa por `hoja` y nunca lo lee. Corregirlo
es un cambio de constante. Queda pendiente que el cliente confirme el código real.

### 7.6 Las hojas del Excel

`SHEET_COLUMNS` define las columnas de cada pestaña:

- `VALENCIA` y `Almacén` → **5 columnas**
  (Fecha, Remitente, Destinatario, Mercancía, **Tipo de envío**)
- Todas las demás, incluida la nueva `C.S.` → **4 columnas**
  (Fecha, Remitente, Destinatario, Mercancía)

Coincide exactamente con el layout que usa la gestoría del cliente.

---

## 8. El frontend

Se mantiene React 19 + Vite 7 + Tailwind 4 + PWA. Cambia **cómo habla con el
backend**, no cómo se ve.

### 8.1 Qué se agregó

| Archivo | Rol |
|---|---|
| `src/services/apiClient.js` | Wrapper de `fetch`: base URL, header `Bearer`, y en 401 → limpia token + dispara evento de logout |
| `src/services/authService.js` | `login` (form-encoded), `logout`, `isAuthenticated` |
| `src/components/LoginScreen.jsx` | Pantalla de usuario/contraseña |
| `AppContext` | Estado de autenticación + escucha del evento `factuscan:unauthorized` |
| `App.jsx` | Si no hay sesión → `LoginScreen` |

### 8.2 Qué se reescribió

| Archivo | Antes | Después |
|---|---|---|
| `albaranCrud.js` | `supabase.from('albaranes')…` | `apiFetch('/albaranes')`, **mismos** `{data, error}` |
| `scannerService.js` | `supabase.functions.invoke('scan-albaran')` | `POST /scan` |
| `classifier.js` | fuente de verdad | espejo de preview (regla 1 corregida, regla 9, hoja `C.S.`) |
| `ReviewForm.jsx` | sin campo `kilos` → siempre `null` | campos **`kilos`** y **`expedicion`** |
| `AlbaranCard.jsx` | no mostraba `expedicion` | la muestra |

### 8.3 El bug de `kilos`, arreglado

`ReviewForm` enviaba `kilos: formData.kilos ? Number(...) : null`, y `AlbaranCard`
lo mostraba… pero el array `FIELDS` que genera el formulario **no tenía entrada
para `kilos`**. Resultado: `formData.kilos` era siempre `undefined` y **todas las
filas se guardaban con `kilos = null`**.

No hizo falta migración: la columna existía. El arreglo fue una entrada en
`FIELDS` más la clave en el `useState` inicial. Se agregó `expedicion` en el mismo
gesto.

### 8.4 PWA

El service worker sigue precacheando assets. Novedad: la app depende de red para
login y sincronización; sin backend no hay datos. No es un cambio de alcance
(antes también dependía de Supabase).

---

## 9. Seguridad: del anon key al JWT

| | Antes | Después |
|---|---|---|
| Identidad | Ninguna | Usuario + contraseña |
| Credencial en el cliente | **anon key** (pública por diseño) | JWT firmado, 12 h |
| Quién puede escribir | Cualquiera con la URL | Sólo portador de un JWT válido |
| Contraseñas | — | bcrypt (`pwdlib`) |
| Firma del token | — | HS256 (`pyjwt`), secreto desde entorno |
| Refresh token | — | **No**. Expirar = volver a loguearse |
| Registro | — | **No existe**. Usuario sembrado por CLI |
| CORS | `*` | Lista explícita de orígenes |
| Datos protegidos | Tabla completa | Rutas protegidas por dependencia |

Decisiones:

- **Sin refresh token.** Un operario, una sesión. Agregar rotación de refresh
  tokens es complejidad que no resuelve ningún problema real acá.
- **Sin registro ni recuperación.** Se siembra un usuario con
  `python -m app.cli create-user --username X`; la contraseña se pide por prompt
  (nunca como argumento, que quedaría en el historial del shell).
- **401 idéntico** para usuario inexistente y contraseña incorrecta, para no
  revelar cuáles usuarios existen.
- **bcrypt vía `pwdlib`**, no `passlib`: `passlib` está sin mantenimiento y rompe
  con `bcrypt>=4.1`.
- **Token en `localStorage`.** Es una PWA de un operario; la alternativa
  (cookie httpOnly) necesita mismo sitio, que el esquema de despliegue no ofrece.
  Se documenta como compromiso consciente, no como descuido.

---

## 10. Estrategia de migración: estrangulamiento

La migración **nunca dejó la app caída**. Es el patrón *strangler*: el backend
nuevo crece al lado del viejo y se corta el tráfico al final.

```
Fase  1  Verificar esquema real de producción              (humano)
Fase  2  Esqueleto: config, /health, errores, guard        ← aditivo
Fase  3  Modelos + migraciones + repositorios              ← aditivo
Fase  4  Auth JWT + CLI                                    ← aditivo
Fase  5  Clasificación (9 reglas) + tests                  ← aditivo
Fase  6  API de albaranes + tests                          ← aditivo
Fase  7  OCR + /scan + tests                               ← aditivo
Fase  8  Docker, compose, seed, deploy                     ← aditivo
Fase  9  Cutover del frontend                              ← ÚNICO paso de riesgo
Fase 10  Verificación, paridad, borrar Edge Function       ← limpieza
```

Clave: **las fases 1–8 son puramente aditivas**. Supabase y la Edge Function
siguen desplegadas y funcionando durante todo ese tiempo. La app en producción no
se toca.

**El punto de rollback es la Fase 9**: un único commit que repunta el frontend.
Revertirlo devuelve la app a `supabase-js` + Edge Function, que siguen vivas.

Y como Alembic nunca emite `DROP`/`ALTER` sobre producción, el esquema permanece
compatible con el cliente viejo en todo momento: se puede volver atrás sin tocar
la base.

### 10.1 Cómo se trabajó

- **Test-first:** cada regla nueva se escribió primero como test en rojo, después
  el código, después verde.
- **Commits por unidad de trabajo** (no un PR gigante): cada commit es revisable
  solo y lleva tests junto al comportamiento.
- **Verificación real en local antes de dar nada por terminado:** backend en
  `:8000`, frontend en `:5173`, Postgres local, y el ciclo completo
  (login → escanear con Gemini real → corregir → guardar → listar → exportar)
  probado de punta a punta.

---

## 11. Pruebas y verificación

**69 tests**, en dos niveles:

| Nivel | Qué cubre | Cómo |
|---|---|---|
| Unitarios | 9 reglas + orden (regla 9 vs 6) + fallback; casos de regresión de la regla 1 (`Jefe`, `Enfermería`, `Fernández`, `Ala Fernández`); `SHEET_COLUMNS`; parser OCR (mime, selección de part, vallas, JSON roto); `confianza`; hash y JWT (roundtrip, manipulación, expiración); `month_bounds`; config fail-fast | Funciones puras, sin red ni base |
| Integración | Gate de auth en todas las rutas; login 200/401 con cuerpo idéntico; CRUD completo; semántica `mes`/`anio` parcial; round-trip de `kilos`; clasificación autoritativa del servidor; `alembic upgrade head` sobre base vacía reproduce el esquema | `TestClient` + Postgres real con transacción revertida por test |

Prioridad de cobertura, por riesgo de negocio:

1. **Clasificación** — una `hoja` equivocada corrompe la conciliación del mes y
   no se nota hasta el cierre.
2. **Gate de auth** — la razón misma de la migración.
3. **Parsing del OCR** — el modelo devuelve rarezas reales.
4. **CRUD y filtros** — importantes, pero fallan ruidosamente.

Detalles que hacen la suite confiable:

- Los tests de integración usan un **Postgres descartable local**, nunca
  Supabase; `conftest.py` **aborta** si la URL no apunta a `localhost`/`db`.
- El OCR se prueba con `httpx.MockTransport` y fixtures JSON reales de respuestas
  problemáticas (sólo `thought`, con vallas, JSON roto, HTTP 502). **Cero red en
  la suite.**
- Credenciales de test centralizadas y sobreescribibles por entorno, nunca
  literales repetidos en los archivos.

---

## 12. Despliegue

**Destino: Render**, con imagen de contenedor.

Por qué Render sobre Fly.io: Fly eliminó su capa gratuita (oct. 2024); Render
mantiene un *web service* gratuito y despliega un Dockerfile plano, sin conceptos
de VM ni CLI. Coste aceptado: ~50 s de arranque en frío, que se documenta en vez
de esconderse.

### 12.1 Cómo conecta con la base

Punto crítico: **no** se usa el host directo `db.<ref>.supabase.co:5432`, que es
IPv6-only y no es alcanzable desde Render. Se usa el **pooler Supavisor**:

```
postgresql://USER:PASS@aws-0-<region>.pooler.supabase.com:5432/postgres?sslmode=require
```

En **modo sesión (puerto 5432)**, no en modo transacción (6543): el modo
transacción obligaría a `NullPool` y a desactivar *prepared statements*, que es
justo lo que SQLAlchemy espera poder usar.

Variables de entorno: `DATABASE_URL`, `SECRET_KEY`, `GEMINI_API_KEY`,
`CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES=720`.

### 12.2 Local

`docker compose up` levanta Postgres + backend, corre `alembic upgrade head` y
expone `:8000`. El `DATABASE_URL` del compose está **hardcodeado al servicio
`db` local** para que un `.env` despistado no apunte desarrollo contra producción.

---

## 13. Antes y después

| Dimensión | Antes | Después |
|---|---|---|
| Proceso | Papel → transcripción manual | Foto → OCR → revisión → guardado |
| Autenticación | **Ninguna** | JWT, 12 h, un operario |
| Lógica de clasificación | En el navegador (bundle) | En el servidor, con 69 tests |
| Contrato de API | La forma de la tabla | Esquemas Pydantic versionados |
| Migraciones de esquema | Manuales | Alembic, con guard anti-producción |
| Tests | 0 | 69 |
| API de IA | Edge Function abierta (CORS `*) | Endpoint autenticado |
| Regla 1 | Bug de substring (`fe`) | Regex con límite de palabra |
| Regla de centros de salud | Código muerto | Regla 9, hoja `C.S.` |
| `kilos` | Siempre `null` (bug) | Persiste el valor real |
| `expedicion` | No se capturaba | Captura y muestra |
| Datos | Supabase | **Supabase (sin cambios)** |
| Excel | Navegador | Navegador (sin cambios) |

---

## 14. Qué falta

| Pendiente | Tipo | Detalle |
|---|---|---|
| `alembic stamp 0001` en producción | Humano | Metadata pura; verificar conteo de filas antes/después |
| Despliegue en Render | Humano | Env vars + pooler Supavisor + `create-user` |
| Verificación de paridad | Humano | Conteo de filas y muestra contra la salida previa de PostgREST |
| Un escaneo real en producción | Humano | Comparar contra la Edge Function todavía viva |
| Validar alias de la regla 1 con datos reales | Humano | ¿Existe un `destinatario` de La Fe escrito sin el artículo "la"? |
| Borrar la Edge Function | Después de lo anterior | Último paso |
| Código contable real de `C.S.` | Cliente | Hoy `3.3` provisional, aislado en una constante |
| Excel del lado servidor | Opcional | Hoy se genera en el navegador y funciona |
| RLS / `pg_indexes` en producción | Humano | No es bloqueante: el backend entra como rol Postgres, no por PostgREST |

---

## 15. Decisiones y porqués

Resumen de las decisiones que vale la pena poder defender:

1. **La base no se mueve** porque moverla es riesgo puro sin beneficio: ya es
   Postgres, y los problemas están en la capa de API.
2. **Se escribe un backend propio en vez de usar Supabase Auth** porque el
   problema no era "falta login", era "la lógica de negocio y los permisos no
   están bajo control del servidor".
3. **Python/FastAPI** porque es el lenguaje pedido, con tipado, validación
   declarativa (Pydantic) y un ecosistema de tests maduro.
4. **SQLAlchemy sincrónico**, no asíncrono: ~500 registros al mes y un operario.
   FastAPI ejecuta handlers `def` en un threadpool, así que la llamada de varios
   segundos a Gemini no bloquea el event loop. Lo asíncrono no compra nada
   medible acá y sí agrega una categoría de bugs.
5. **Capas pragmáticas, no hexagonales**: una sola implementación por puerto
   significa que la abstracción no sustituye nada. La testabilidad se logra
   haciendo puras las dos piezas que la necesitan.
6. **Sin refresh token, sin registro, sin roles**: un operario. El alcance se
   respeta en vez de "por si acaso".
7. **`/scan` no guarda**: el OCR se equivoca y el error no debe entrar a la
   contabilidad sin revisión humana.
8. **Clasificación en el servidor, espejo en el cliente**: se conserva la
   velocidad del preview sin entregar la verdad al cliente.
9. **Guard de producción en Alembic**: "no toques producción" como invariante
   ejecutable, no como buena intención.
10. **Todo aditivo hasta el cutover**: el único paso de riesgo es un commit
    revertible.
