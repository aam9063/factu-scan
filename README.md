# FactuScan

PWA para digitalizar albaranes de mensajería hospitalaria. Se fotografía el
albarán en papel, un modelo de visión extrae los campos, el operario los revisa,
el sistema los clasifica y al cierre del mes se descarga un Excel con una pestaña
por tipo de envío.

El backend es una API en Python (FastAPI) que se conecta directamente a una base
de datos Postgres alojada en Supabase. La base de datos es la única pieza que
sigue en Supabase: no hay datos duplicados ni migración de registros.

---

## Estado del proyecto

| Pieza | Estado |
|---|---|
| Backend FastAPI | Completo (auth, CRUD, OCR, clasificación) |
| Frontend migrado al backend | Completo |
| Pruebas | 69 (unitarias e integración) |
| Verificación local de punta a punta | Realizada |
| Despliegue en producción | Pendiente |
| Retirada de la Edge Function antigua | Pendiente |

---

## Stack

| Capa | Tecnología |
|---|---|
| Frontend | React 19, Vite 7, Tailwind 4, `vite-plugin-pwa`, ExcelJS |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0 (sincrónico), Alembic |
| Base de datos | Postgres (Supabase), acceso directo por TCP |
| OCR | Google Gemini 2.5 Flash (`generateContent`) |
| Auth | JWT HS256 (`pyjwt`) y contraseñas con bcrypt (`pwdlib`) |
| Pruebas | pytest, `httpx.MockTransport`, Postgres real para integración |
| Despliegue | Render (contenedor Docker) |

---

## Arquitectura

```mermaid
flowchart LR
    subgraph PWA["PWA · React + Vite"]
        direction TB
        A["LoginScreen<br/>JWT en localStorage"]
        B["Scanner<br/>foto a base64"]
        C["ReviewForm<br/>vista previa de clasificación"]
        D["Lista y AlbaranCard"]
        E["ExcelJS<br/>xlsx en el navegador"]
        F["apiClient<br/>fetch + Bearer"]
    end

    subgraph API["FastAPI · Render"]
        direction TB
        G["api/v1<br/>auth · albaranes · scan"]
        H["services<br/>auth · albaran · classification · ocr"]
        I["repositories<br/>única capa que construye SQL"]
        J["models<br/>SQLAlchemy 2.0"]
        K["core<br/>config · security · errors · database"]
        G --> H
        H --> I
        I --> J
    end

    subgraph DB["Supabase · Postgres"]
        direction TB
        L[("albaranes<br/>16 columnas, sin cambios")]
        M[("users<br/>nueva")]
    end

    N["Gemini 2.5 Flash"]

    A -.-> F
    B -.-> F
    C -.-> F
    D -.-> F
    F -- "HTTPS + JWT" --> G
    G -- "SQL sobre SSL" --> L
    H -- "HTTPS" --> N
    I --> M
```

El navegador nunca habla con la base de datos. Tampoco con Gemini. Toda la
comunicación pasa por la API, que es la que valida el token, decide la
clasificación y guarda.

### Capas del backend

| Capa | Responsabilidad | No hace |
|---|---|---|
| `api/v1` | Rutas HTTP, validación de entrada con Pydantic, códigos de estado | No contiene reglas de negocio |
| `services` | Reglas de negocio: autenticar, clasificar, orquestar el OCR | No construye SQL |
| `repositories` | Consultas y persistencia. Único lugar con `select`/`where` | No decide nada |
| `models` | Mapeo de las tablas con SQLAlchemy | No valida entrada |
| `core` | Configuración, seguridad, errores, sesión de base de datos | No conoce el dominio |

Dos piezas son deliberadamente puras, sin importar FastAPI ni SQLAlchemy:

- `services/classification/` (reglas de clasificación)
- `services/ocr/parser.py` (selección de la parte de texto, limpieza del JSON, confianza)

Eso permite probarlas sin red, sin base de datos y sin levantar la aplicación.

### Ciclo de vida de una petición

```mermaid
sequenceDiagram
    participant C as Cliente
    participant R as Ruta api/v1
    participant D as deps.get_current_user
    participant S as Service
    participant P as Repository
    participant DB as Postgres

    C->>R: petición con Authorization Bearer
    R->>D: valida el JWT
    alt token ausente, expirado o inválido
        D-->>C: 401 con envelope de error
    else token válido
        D->>S: usuario resuelto
        S->>S: aplica reglas de negocio
        S->>P: operación de datos
        P->>DB: SQL
        DB-->>P: filas
        P-->>S: objetos
        S-->>R: resultado
        R-->>C: 200 con el esquema de salida
    end
```

Todas las rutas salvo `/health` y `/auth/login` dependen de
`get_current_user`: si el token falla, la petición se corta antes de ejecutar
ninguna lógica.

---

## Flujo del OCR con IA

El endpoint `POST /api/v1/scan` recibe una imagen en base64 y devuelve los campos
extraídos. No guarda nada y no clasifica: solo extrae.

```mermaid
sequenceDiagram
    participant O as Operario
    participant PWA as PWA
    participant API as FastAPI
    participant G as Gemini 2.5 Flash

    O->>PWA: foto del albarán
    PWA->>PWA: FileReader a data URL y quita el prefijo base64
    PWA->>API: POST /api/v1/scan con image y Bearer
    API->>API: get_current_user, 401 si falla
    API->>API: detect_mime_type por los primeros bytes
    API->>G: generateContent con el prompt y la imagen en línea
    alt Gemini responde error HTTP
        G-->>API: error
        API-->>PWA: 502 OCR_UPSTREAM_ERROR
    else Gemini no responde en 30 s
        API-->>PWA: 504 OCR_TIMEOUT
    else respuesta correcta
        G-->>API: candidates con parts de texto
        API->>API: elige la última parte que no sea de razonamiento
        API->>API: quita vallas, recorta entre la primera y la última llave
        API->>API: parsea el JSON y calcula la confianza
        API-->>PWA: 200 con data y confianza
    end
    PWA-->>O: formulario editable con lo extraído
```

### Los diez pasos

1. **Captura.** El móvil abre la cámara con `capture="environment"`. `FileReader`
   convierte el archivo en data URL.
2. **Limpieza.** El servicio del frontend quita el prefijo
   `data:image/jpeg;base64,`.
3. **Autenticación.** La petición lleva el JWT en la cabecera. Sin token válido,
   401.
4. **Detección del tipo de imagen.** Se deduce por los primeros caracteres del
   base64: `iVBOR` es PNG, `UklGR` es WebP, cualquier otra cosa se envía como JPEG.
5. **Llamada al modelo.** `gemini-2.5-flash:generateContent` con el prompt en
   español, la imagen en línea, temperatura `0.1` y `maxOutputTokens` en `8192`.
6. **Selección de la respuesta.** Gemini puede devolver varias partes, algunas
   marcadas como razonamiento interno. Se toma la última parte que no sea de
   razonamiento y, si todas lo son, la última a secas.
7. **Limpieza del JSON.** Se quitan las vallas de markdown, se recorta desde la
   primera llave hasta la última y se sustituyen saltos de línea y tabuladores por
   espacios.
8. **Parseo.** Se deserializa el JSON. Si no es válido, 422.
9. **Confianza.** Se cuentan los campos no vacíos entre `fecha`, `remitente`,
   `destinatario` y `mercancia`: dos o menos es `baja`, tres es `media`, cuatro es
   `alta`. El campo `expedicion` no cuenta.
10. **Revisión humana.** El formulario se abre con lo extraído. La persona
    corrige lo que haga falta antes de guardar.

### El prompt

Vive en `backend/app/services/ocr/prompt.py`. Describe los dos formatos de
albarán que existen en la operación real y exige una respuesta JSON sin texto
adicional:

```
FORMATO 1. Albarán de KHAVAEVA REYES S.L.U.
  Formulario propio, escrito a mano con abreviaturas.
  Campos: remitente, departamento, destinatario, mercancía, bultos, fecha, tipo de envío.

FORMATO 2. Albarán de la GENERALITAT VALENCIANA ("Solicita Servicio de Mensajería")
  "H.G.U.A. ALMACEN GENERAL" implica remitente H. Alicante y departamento Almacén.
  "Empresa que envía" es el remitente y "Empresa que recibe" el destinatario.

Devuelve solo un JSON con:
  fecha, remitente, departamento_remitente, destinatario,
  departamento_destinatario, mercancia, bultos, tipo_envio, expedicion
```

Describir los dos formatos no es decoración: sin esa descripción el modelo
confunde "Empresa que envía" con el remitente del otro formato, y
`departamento_remitente` es precisamente el campo que decide la clasificación.

### Detalles que parecen arbitrarios y no lo son

| Detalle | Motivo |
|---|---|
| `temperature: 0.1` | Es extracción de datos, no redacción. Interesa la respuesta más estable posible. |
| `maxOutputTokens: 8192` | El modelo razona antes de responder y esos tokens cuentan. Con menos, la respuesta se corta. |
| Preferir la última parte no marcada como razonamiento | El modelo devuelve su razonamiento como partes adicionales; el dato útil es la última parte normal. |
| Quitar vallas de markdown | Aunque el prompt pide solo JSON, a veces envuelve la respuesta. |
| Recortar entre la primera y la última llave | A veces añade texto antes o después. |
| Sustituir saltos de línea por espacios | Un salto dentro de una cadena rompe el JSON. |
| `bultos` convertido con `int(float(x))` | El modelo puede devolver `2`, `"2"` o `2.0`. |
| `expedicion` no cuenta para la confianza | El cálculo se conservó idéntico al original para no cambiar el comportamiento. |

### Errores del endpoint

| Situación | Estado | Código |
|---|---|---|
| Sin token, token inválido o expirado | 401 | `UNAUTHORIZED` |
| Falta `image` o no es una cadena | 400 | `BAD_REQUEST` |
| Gemini devuelve un estado que no es 2xx | 502 | `OCR_UPSTREAM_ERROR` |
| Gemini no responde en 30 segundos | 504 | `OCR_TIMEOUT` |
| La respuesta no trae texto | 422 | `OCR_PARSE_ERROR` |
| El texto no se puede parsear como JSON | 422 | `OCR_PARSE_ERROR` |

### Por qué el escaneo no guarda

El OCR se equivoca. Si el endpoint guardara directamente, un error de lectura
entraría en la contabilidad sin que nadie lo mirara. Al separar extracción de
guardado, el operario siempre está en medio: la máquina propone y la persona
valida. Además el endpoint queda idempotente.

---

## Clasificación

Cada albarán se asigna a una hoja (una pestaña del Excel) y a un código contable
(`codigo_tipo`). Se evalúan nueve reglas en orden estricto y gana la primera que
coincide. Las comparaciones son búsquedas de subcadena sin distinguir mayúsculas
ni minúsculas, tal como estaban en el código original.

```mermaid
flowchart TD
    R1{"1. destinatario contiene 'la fe' o 'general valencia'"} -->|sí| H1["VALENCIA · 3.7"]
    R1 -->|no| R2{"2. remitente Farmacia y mercancía Paquetería"}
    R2 -->|sí| H2["Paquetería · 3.3"]
    R2 -->|no| R3{"3. remitente o destinatario CTA o San Juan"}
    R3 -->|sí| H3["CTA-SAN JUAN ORDINARIOS · 3.6"]
    R3 -->|no| R4{"4. destinatario en la lista nacional"}
    R4 -->|sí| H4["NACIONAL · 3.3"]
    R4 -->|no| R5{"5. mercancía muestra o préstamo y ambos provinciales"}
    R5 -->|sí| H5["Provincial · 3.3"]
    R5 -->|no| R6{"6. remitente C.S.P o salud pública y mercancía vacunas"}
    R6 -->|sí| H6["C.S.PUBLICA · 3.3"]
    R6 -->|no| R7{"7. departamento o remitente Almacén"}
    R7 -->|sí| H7["Almacén · 3.2"]
    R7 -->|no| R8{"8. departamento o remitente Farmacia"}
    R8 -->|sí| H8["Farmacia · 3.2"]
    R8 -->|no| R9{"9. remitente es centro de salud"}
    R9 -->|sí| H9["C.S. · 3.3 provisional"]
    R9 -->|no| H0["sin clasificar · sin código"]
```

Listas que usan las reglas:

| Lista | Valores |
|---|---|
| Hospitales provinciales | alicante, elda, elche, alcoy, torrevieja, villajoyosa, denia, orihuela, marina baixa, vega baja |
| Destinos nacionales | puerta del hierro, carlos iii, sant pau, secugen, cima lab, pamplona, barcelona, madrid, fib |
| Centros de salud | `c.s.`, `c. s.`, `centro de salud`, `pas `, `sanvi`, `domus` |

### Dos decisiones que conviene conocer

**La regla 1 estaba rota.** Buscaba `fe` en cualquier parte del destinatario. Ese
fragmento aparece en "Jefe", "Enfermería", "Fernández" o "Ala Fernández", y como
la regla se evalúa primero, cualquier destinatario con esas palabras se
clasificaba como Valencia y tapaba el resto de reglas. Ahora se usa una expresión
regular con límite de palabra sobre una lista explícita de alias: `la fe`,
`hospital la fe`, `general valencia`.

**La regla 9 va última a propósito.** La palabra clave `c.s.` es prefijo de
`c.s.p`. Si la regla de centros de salud se evaluara antes que la de salud
pública, se comería todos los albaranes de vacunas. Hay una prueba dedicada a
verificar ese orden.

### Quién manda

`POST` y `PATCH /albaranes` ignoran cualquier `hoja` o `codigo_tipo` que envíe el
cliente: siempre recalculan a partir de los campos guardados. Los esquemas de
entrada ni siquiera aceptan esos dos campos.

El frontend conserva una copia de las reglas en `src/services/classifier.js`, pero
solo para la vista previa que se actualiza al escribir. Si esa copia se desvía
del servidor, la vista previa muestra algo equivocado, pero el dato guardado sigue
siendo el que calculó el servidor.

La clasificación ocurre solo al escribir y nunca se recalcula sobre filas
antiguas, así que los cambios de reglas no alteran el histórico.

---

## API

Base: `/api/v1`.

| Método | Ruta | Auth | Éxito | Errores |
|---|---|---|---|---|
| GET | `/health` | no | 200 | ninguno |
| POST | `/api/v1/auth/login` | no | 200 con token | 401, 422 |
| GET | `/api/v1/auth/me` | sí | 200 | 401 |
| GET | `/api/v1/albaranes` | sí | 200 con lista | 401, 422 |
| POST | `/api/v1/albaranes` | sí | 201 | 401, 422 |
| GET | `/api/v1/albaranes/{id}` | sí | 200 | 401, 404 |
| PATCH | `/api/v1/albaranes/{id}` | sí | 200 | 401, 404, 422 |
| DELETE | `/api/v1/albaranes/{id}` | sí | 204 sin cuerpo | 401, 404 |
| POST | `/api/v1/scan` | sí | 200 | 401, 400, 422, 502, 504 |

### Formato de error

Todos los errores usan el mismo sobre:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Request validation failed",
    "details": []
  }
}
```

### Filtros del listado

`GET /api/v1/albaranes` acepta `hospital`, `hoja`, `mes` y `anio`.

`hospital` y `hoja` son igualdad. `mes` y `anio` se traducen a un rango
semiabierto sobre `fecha`: desde el primer día del mes hasta el primer día del mes
siguiente, sin incluir este último.

El filtro de fecha se aplica solo cuando llegan `mes` y `anio` juntos. Si llega
uno solo, se ignora en silencio y el resto de filtros siguen actuando. Es el mismo
comportamiento que tenía el cliente original y se conservó a propósito.

El parámetro es `anio`, sin eñe, para evitar problemas de codificación en la URL.
El frontend hace la conversión.

---

## Modelo de datos

```mermaid
erDiagram
    ALBARANES {
        uuid id PK
        date fecha
        text remitente
        text departamento_remitente
        text destinatario
        text departamento_destinatario
        text mercancia
        int bultos
        numeric kilos
        text expedicion
        text tipo_envio
        text hospital
        text hoja
        text codigo_tipo
        text confianza_ocr
        timestamptz created_at
    }

    USERS {
        uuid id PK
        text username UK
        text hashed_password
        bool is_active
        timestamptz created_at
    }
```

`albaranes` es la tabla que ya existía y no se ha modificado. `users` es la única
tabla nueva.

Campos que conviene explicar:

| Campo | Detalle |
|---|---|
| `expedicion` | Identifica el servicio o hospital del albarán. Existía en la base pero no aparecía en ningún archivo del proyecto. Ahora se extrae por OCR y se muestra, pero no se usa para clasificar. |
| `hoja` y `codigo_tipo` | Los calcula el servidor. El cliente no los envía. |
| `kilos` | La columna existía, pero el formulario no tenía el campo, así que siempre se guardaba nulo. Corregido. |
| `confianza_ocr` | Se guarda el valor que devolvió el escaneo: `alta`, `media` o `baja`. |

### Migraciones

`alembic/versions/0001_baseline_existing_schema.py` contiene el DDL real de
`albaranes`, para que una base vacía (local o CI) se cree igual que producción.
`0002_create_users.py` crea la tabla nueva.

En producción no se ejecuta el DDL: se marca la revisión con `alembic stamp 0001`,
que solo escribe metadatos.

`alembic/env.py` aborta cualquier `upgrade` o `downgrade` dirigido a un host de
Supabase salvo que se pase `ALEMBIC_ALLOW_PROD=1`. La comprobación ocurre antes de
abrir la conexión, así que el fallo es inmediato y evidente.

---

## Seguridad

| Aspecto | Implementación |
|---|---|
| Identidad | Usuario y contraseña, un único operario |
| Contraseñas | bcrypt mediante `pwdlib` |
| Sesión | JWT HS256 firmado con `SECRET_KEY`, duración 12 horas |
| Renovación | No existe. Al expirar hay que volver a entrar |
| Registro | No existe. El usuario se crea por CLI |
| Rutas protegidas | Todas salvo `/health` y `/auth/login` |
| Respuesta de login fallido | Idéntica para usuario inexistente y contraseña incorrecta |
| CORS | Lista explícita de orígenes, nunca `*` |
| Secretos | Solo variables de entorno, sin valores por defecto |

El token se guarda en `localStorage`. Es un compromiso consciente: la alternativa
(cookie httpOnly) exige que frontend y API compartan dominio, y el esquema de
despliegue no lo garantiza. Para una aplicación de un solo operario, se asume y se
documenta.

---

## Frontend

| Archivo | Función |
|---|---|
| `src/services/apiClient.js` | Envoltorio de `fetch`: URL base, cabecera `Bearer`, y al recibir 401 limpia el token y avisa |
| `src/services/authService.js` | Login contra la API y gestión del token |
| `src/components/LoginScreen.jsx` | Pantalla de acceso |
| `src/services/albaranCrud.js` | CRUD contra la API, con la misma forma de retorno que antes |
| `src/services/scannerService.js` | Envío de la imagen a `/scan` |
| `src/services/classifier.js` | Copia de las reglas, solo para la vista previa |
| `src/services/excelExport.js` | Generación del Excel en el navegador con ExcelJS |

Las hojas del Excel siguen la estructura que usa el cliente:

- `VALENCIA` y `Almacén` tienen cinco columnas: fecha, remitente, destinatario,
  mercancía y tipo de envío.
- El resto, incluida `C.S.`, tienen cuatro: fecha, remitente, destinatario y
  mercancía.

---

## Puesta en marcha en local

### Requisitos

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Node.js 20 o superior
- Docker (para la base de datos local y las pruebas de integración)

### Variables de entorno del backend

Se leen del entorno o de un archivo `.env` dentro de `backend/`.

| Variable | Obligatoria | Por defecto | Descripción |
|---|---|---|---|
| `DATABASE_URL` | sí | | Cadena de conexión a Postgres |
| `SECRET_KEY` | sí | | Clave de firma del JWT, 32 caracteres o más |
| `GEMINI_API_KEY` | sí | | Clave de la API de Gemini |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | no | `720` | Duración del token en minutos |
| `CORS_ORIGINS` | no | `http://localhost:5173` | Orígenes permitidos, separados por comas |
| `TEST_DATABASE_URL` | no | `postgresql://postgres:postgres@localhost:5433/factuscan_test` | Base para las pruebas de integración |

La aplicación falla al arrancar si falta alguna de las obligatorias, nombrando la
variable que falta.

### Backend

```bash
cd backend
uv sync
uv run alembic upgrade head
uv run python -m app.cli create-user --username operador
uv run uvicorn app.main:app --reload
```

La contraseña se pide por consola, nunca como argumento, para que no quede en el
historial del shell. El comando se niega a sobrescribir un usuario existente.

Alternativa al último comando: `uv run factuscan-backend`, que arranca el mismo
servidor leyendo el puerto de `PORT`.

### Base de datos local

```bash
docker run -d --name factuscan-db -p 5433:5432 \
  -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=factuscan \
  postgres:16-alpine
```

Y en `backend/.env`:

```
DATABASE_URL=postgresql://postgres:postgres@localhost:5433/factuscan
```

### Todo junto con Docker Compose

```bash
docker compose up
```

Levanta Postgres y el backend, aplica las migraciones al arrancar y deja la API en
`http://localhost:8000`. La cadena de conexión del compose está fijada al servicio
local a propósito, para que ningún archivo de entorno despistado apunte el
desarrollo contra producción.

### Frontend

```bash
npm install
npm run dev
```

Queda en `http://localhost:5173`. La URL de la API se toma de `VITE_API_URL` y por
defecto es `http://localhost:8000/api/v1`.

---

## Pruebas

```bash
cd backend
uv run pytest
```

69 pruebas en dos niveles:

| Nivel | Alcance | Necesita base de datos |
|---|---|---|
| Unitarias | Las nueve reglas y su orden, los casos de regresión de la primera regla, el layout de hojas, el parser del OCR (tipo de imagen, selección de parte, vallas, JSON roto), el cálculo de confianza, hash y JWT, y la configuración que falla rápido | No |
| Integración | El control de acceso de cada ruta, el login, el CRUD completo, la semántica de los filtros, el round trip de `kilos`, la clasificación del lado del servidor y la migración sobre una base vacía | Sí |

Las pruebas de integración usan una base Postgres local que se crea y se destruye
por ejecución. La configuración de pruebas aborta si la URL no apunta a
`localhost` o al servicio `db`, de modo que nunca pueden alcanzar producción.

El OCR se prueba con un transporte simulado y respuestas guardadas en
`tests/fixtures/gemini_responses/`, incluyendo los casos incómodos: respuesta con
solo razonamiento, JSON envuelto en vallas, JSON inválido y error del servicio. No
hay llamadas de red en la suite.

Ejecutar solo las unitarias, sin base de datos:

```bash
uv run pytest tests/unit
```

---

## Despliegue

El destino es Render, con la imagen definida en `backend/Dockerfile`.

Variables de entorno en el servicio:

```
DATABASE_URL
SECRET_KEY
GEMINI_API_KEY
CORS_ORIGINS
ACCESS_TOKEN_EXPIRE_MINUTES=720
```

`DATABASE_URL` debe apuntar al pooler de Supavisor, no al host directo:

```
postgresql://USUARIO:CLAVE@aws-0-REGION.pooler.supabase.com:5432/postgres?sslmode=require
```

El puerto `5432` corresponde al modo sesión, que es el que conviene con el pool de
conexiones de SQLAlchemy y las sentencias preparadas. El modo transacción (`6543`)
obligaría a desactivar ambas cosas. El host directo `db.<ref>.supabase.co` solo
resuelve por IPv6 y no es alcanzable desde Render.

Después del primer despliegue hay que crear el usuario operador:

```bash
python -m app.cli create-user --username operador
```

En el plan gratuito el servicio se suspende tras un rato inactivo y el primer
acceso tarda alrededor de cincuenta segundos. Es el coste de la capa gratuita y se
documenta en lugar de disimularlo.

En el frontend, `VITE_API_URL` debe apuntar a la URL pública de la API más
`/api/v1`.

---

## Decisiones de diseño

**La base de datos no se migra.** Ya es Postgres estándar, contiene datos de
producción y tiene copias de seguridad gestionadas. Moverla añadía riesgo sin
ningún beneficio de producto. Lo que cambia es la vía de acceso: antes PostgREST
con clave anónima, ahora una API propia con permisos.

**SQLAlchemy sincrónico.** Son unos quinientos registros al mes y un operario.
FastAPI ejecuta los manejadores síncronos en un pool de hilos, así que la llamada
de varios segundos a Gemini no bloquea el bucle de eventos. Lo asíncrono no
aportaba nada medible aquí y añadía una categoría de errores.

**Capas pragmáticas, no arquitectura hexagonal.** Hay una sola base de datos, un
solo proveedor de OCR y un único operario. Unas interfaces con una única
implementación no sustituyen nada. La facilidad de prueba se consigue donde
importa, dejando puras las dos piezas que la necesitan.

**Sin renovación de token ni registro.** Un solo operario. Añadir rotación de
tokens es complejidad que no resuelve ningún problema real en este contexto.

**Clasificación en el servidor, copia en el cliente.** El formulario reclasifica
al escribir y no puede hacer una petición por tecla. Se conserva la copia local
para la vista previa, pero la verdad la fija el servidor.

**Todo aditivo hasta el corte final.** El backend creció al lado del sistema
anterior, que siguió funcionando durante toda la migración. El único paso de
riesgo fue el commit que repuntó el frontend, y revertirlo deshace la migración sin
tocar los datos.

**El Excel se genera en el navegador.** No necesita permisos especiales ni datos
que el frontend no tenga. Llevarlo al servidor añadiría un endpoint y una
transferencia grande sin resolver ningún problema. Si algún día hace falta, se
añade como endpoint nuevo.

---

## Documentación adicional

| Documento | Contenido |
|---|---|
| [`docs/migracion-supabase-a-python.md`](docs/migracion-supabase-a-python.md) | Informe completo: contexto, decisiones, arquitectura, OCR, clasificación, seguridad y despliegue |
| [`docs/diagramas/`](docs/diagramas/) | Ocho diagramas en formato Excalidraw, con leyenda de colores |
| [`odd/tasks/fastapi-backend-migration.md`](odd/tasks/fastapi-backend-migration.md) | Especificaciones y seguimiento de tareas de la migración |

---

## Pendientes

| Tarea | Tipo |
|---|---|
| Marcar la migración base en producción con `alembic stamp 0001` | Operación |
| Desplegar en Render y crear el usuario operador | Operación |
| Verificar la paridad de lectura contra producción | Verificación |
| Probar un escaneo real contra la API desplegada | Verificación |
| Confirmar los alias de la primera regla con destinatarios reales | Verificación |
| Confirmar el código contable real de la hoja `C.S.` (hoy `3.3` provisional) | Cliente |
| Retirar la Edge Function antigua `scan-albaran` | Limpieza |
| Revisar el estado de RLS en la tabla `albaranes` | Verificación |
