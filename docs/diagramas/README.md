# Diagramas del proyecto — FactuScan

Diagramas en formato **Excalidraw** (`.excalidraw`), pensados para contar el caso
en un hilo: problema → propuesta → desarrollo → migración.

## Cómo abrirlos

Cualquiera de estas tres, sin instalar nada raro:

| Opción | Cómo |
|---|---|
| **excalidraw.com** | Arrastrás el archivo `.excalidraw` sobre el lienzo. Es lo más rápido. |
| **VS Code** | Extensión *Excalidraw* (`pomdtr.excalidraw-editor`) → abrir el archivo. |
| **Obsidian** | Plugin *Excalidraw* → abrir el archivo desde el explorador. |

Una vez abiertos podés editar todo: textos, colores, tipografía, posición. Las
flechas están **ancladas a las cajas**, así que si movés una caja la flecha la
sigue.

Para exportar a PNG (lo que necesitás para X): en excalidraw.com, menú →
*Export image* → PNG. Para el hilo conviene `2x` o `3x` de escala.

## Orden sugerido para el hilo

| # | Archivo | Qué cuenta | Momento del hilo |
|---|---|---|---|
| 1 | `01-el-problema.excalidraw` | 500 albaranes/mes transcritos a mano: tiempo, errores, conocimiento no codificado | Tweet 1: el problema |
| 2 | `02-la-propuesta.excalidraw` | PWA: foto → OCR → revisión humana → clasificación → Excel | Tweet 2: la propuesta al cliente |
| 3 | `03-arquitectura-supabase.excalidraw` | Primera versión: Supabase total. Rápida, pero sin auth y con la lógica en el navegador | Tweet 3: la v1 y por qué funcionó |
| 4 | `04-arquitectura-python.excalidraw` | Arquitectura final: PWA → FastAPI → Supabase Postgres + Gemini | Tweet 4: la migración |
| 5 | `05-pipeline-ocr.excalidraw` | El OCR paso a paso, con los errores posibles | Tweet 5: cómo funciona la IA |
| 6 | `06-clasificacion.excalidraw` | Las 9 reglas, first-match-wins, y los dos bugs corregidos | Tweet 6: la lógica de negocio |
| 7 | `07-migracion.excalidraw` | Estrangulamiento: todo aditivo hasta un único paso de riesgo | Tweet 7: cómo se migró sin romper nada |
| 8 | `08-modelo-de-datos.excalidraw` | Qué se quedó en la base y por qué | Tweet 8: la decisión de no mover los datos |

## Leyenda de colores

Los colores no son decorativos: agrupan por **rol** en cada diagrama.

| Color | Significado |
|---|---|
| 🔵 Azul | Usuario / frontend / entrada |
| 🟣 Violeta | IA / OCR / modelos |
| 🟢 Verde | Backend propio / lógica correcta / lo que funciona |
| 🟠 Naranja | Revisión humana / advertencia de diseño |
| 🔴 Rojo | Problema, riesgo, error |
| 🟡 Amarillo | Datos, Excel, decisión pendiente |
| 🟩 Verde azulado | Base de datos / persistencia |
| ⬜ Gris | Infraestructura, metadatos, neutral |

## Regenerar

Los diagramas se generan con un script para que sean consistentes y
reproducibles:

```bash
python docs/diagramas/_generar.py
```

Se puede editar cualquier diagrama a mano en Excalidraw (es lo normal), pero si
volvés a correr el script se sobreescriben. Para cambios grandes conviene editar
el script; para retoques visuales, el archivo directamente.

## Contenido relacionado

- `docs/migracion-supabase-a-python.md` — el informe completo: contexto,
  decisiones, arquitectura, OCR, clasificación, seguridad, despliegue y qué falta.
