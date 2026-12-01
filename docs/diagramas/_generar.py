"""Genera los diagramas .excalidraw del proyecto FactuScan.

Uso:  python docs/diagramas/_generar.py

Produce archivos en formato Excalidraw v2 (abribles en excalidraw.com,
en la extensión de VS Code o en Obsidian). Las flechas quedan ancladas a las
cajas (startBinding/endBinding), así que al mover una caja las flechas la siguen.

Se mantiene como script reproducible: editar las definiciones y volver a correr.
"""

import json
import random
import uuid
from pathlib import Path

OUT = Path(__file__).resolve().parent
NOW = 1762250000000

# Paleta pastel + borde saturado (buen contraste en pantalla de móvil).
PALETTE = {
    "blue": ("#a5d8ff", "#1971c2"),
    "green": ("#b2f2bb", "#2f9e44"),
    "orange": ("#ffd8a8", "#e8590c"),
    "red": ("#ffc9c9", "#c92a2a"),
    "purple": ("#d0bfff", "#7048e8"),
    "yellow": ("#fff3bf", "#e67700"),
    "teal": ("#c3fae8", "#0c8599"),
    "pink": ("#fcc2d7", "#a61e4d"),
    "gray": ("#e9ecef", "#495057"),
    "white": ("#ffffff", "#495057"),
}

INK = "#1e1e1e"
ARROW_INK = "#495057"


def eid() -> str:
    return uuid.uuid4().hex[:20]


def seed() -> int:
    return random.randint(1, 2**31 - 1)


class Doc:
    def __init__(self):
        self.elements = []
        self._boxes = {}

    # ---------- primitivas ----------
    def _base(self, kind, x, y, w, h, stroke, fill, dashed=False, radius=True):
        return {
            "id": eid(),
            "type": kind,
            "x": round(x, 2),
            "y": round(y, 2),
            "width": round(w, 2),
            "height": round(h, 2),
            "angle": 0,
            "strokeColor": stroke,
            "backgroundColor": fill,
            "fillStyle": "solid",
            "strokeWidth": 2,
            "strokeStyle": "dashed" if dashed else "solid",
            "roughness": 1,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": {"type": 3} if radius else None,
            "seed": seed(),
            "version": 1,
            "versionNonce": seed(),
            "isDeleted": False,
            "boundElements": [],
            "updated": NOW,
            "link": None,
            "locked": False,
        }

    def _text(self, x, y, w, h, text, size, color, align="center", valign="middle",
              font=2, container=None):
        lines = text.count("\n") + 1
        return {
            "id": eid(),
            "type": "text",
            "x": round(x, 2),
            "y": round(y, 2),
            "width": round(w, 2),
            "height": round(max(h, lines * size * 1.25), 2),
            "angle": 0,
            "strokeColor": color,
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 2,
            "strokeStyle": "solid",
            "roughness": 1,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": None,
            "seed": seed(),
            "version": 1,
            "versionNonce": seed(),
            "isDeleted": False,
            "boundElements": [],
            "updated": NOW,
            "link": None,
            "locked": False,
            "text": text,
            "fontSize": size,
            "fontFamily": font,
            "textAlign": align,
            "verticalAlign": valign,
            "containerId": container,
            "originalText": text,
            "lineHeight": 1.25,
            "autoResize": True,
        }

    # ---------- API de alto nivel ----------
    def title(self, x, y, text, size=28, color="#1e1e1e"):
        el = self._text(x, y, len(text) * size * 0.62, size * 1.4, text, size, color,
                        align="left", valign="top")
        self.elements.append(el)
        return el["id"]

    def note(self, x, y, w, text, size=15, color="#495057"):
        el = self._text(x, y, w, size * 6, text, size, color, align="left", valign="top")
        self.elements.append(el)
        return el["id"]

    def box(self, x, y, w, h, label, color="blue", font=16, dashed=False,
            text_color=INK, radius=True):
        fill, stroke = PALETTE[color]
        rect = self._base("rectangle", x, y, w, h, stroke, fill, dashed, radius)
        tid = eid()
        rect["boundElements"] = [{"type": "text", "id": tid}]
        txt = self._text(x + 8, y + 6, w - 16, h - 12, label, font, text_color,
                         container=rect["id"])
        txt["id"] = tid
        self.elements.append(rect)
        self.elements.append(txt)
        self._boxes[rect["id"]] = (x, y, w, h)
        return rect["id"]

    def frame(self, x, y, w, h, label, color="gray"):
        fill, stroke = PALETTE[color]
        rect = self._base("rectangle", x, y, w, h, stroke, "transparent", dashed=True)
        rect["strokeStyle"] = "dashed"
        tid = eid()
        rect["boundElements"] = [{"type": "text", "id": tid}]
        txt = self._text(x + 14, y + 10, w - 28, 30, label, 15, stroke,
                         align="left", valign="top", container=rect["id"])
        txt["id"] = tid
        self.elements.append(rect)
        self.elements.append(txt)
        self._boxes[rect["id"]] = (x, y, w, h)
        return rect["id"]

    def _anchor(self, box_id, toward_x, toward_y, gap=6.0):
        x, y, w, h = self._boxes[box_id]
        cx, cy = x + w / 2, y + h / 2
        dx, dy = toward_x - cx, toward_y - cy
        if dx == 0 and dy == 0:
            return cx, cy
        hw, hh = w / 2, h / 2
        tx = hw / abs(dx) if dx else float("inf")
        ty = hh / abs(dy) if dy else float("inf")
        t = min(tx, ty)
        px, py = cx + dx * t, cy + dy * t
        length = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / length, dy / length
        return px + ux * gap, py + uy * gap

    def arrow(self, src, dst, label=None, color=ARROW_INK, dashed=False, curve=0):
        sx, sy = self._boxes[src][:2]
        dx_, dy_ = self._boxes[dst][:2]
        scx = sx + self._boxes[src][2] / 2
        scy = sy + self._boxes[src][3] / 2
        dcx = dx_ + self._boxes[dst][2] / 2
        dcy = dy_ + self._boxes[dst][3] / 2

        x1, y1 = self._anchor(src, dcx, dcy)
        x2, y2 = self._anchor(dst, scx, scy)

        aid = eid()
        element = {
            "id": aid,
            "type": "arrow",
            "x": round(x1, 2),
            "y": round(y1, 2),
            "width": round(x2 - x1, 2),
            "height": round(y2 - y1, 2),
            "angle": 0,
            "strokeColor": color,
            "backgroundColor": "transparent",
            "fillStyle": "solid",
            "strokeWidth": 2,
            "strokeStyle": "dashed" if dashed else "solid",
            "roughness": 1,
            "opacity": 100,
            "groupIds": [],
            "frameId": None,
            "roundness": {"type": 2},
            "seed": seed(),
            "version": 1,
            "versionNonce": seed(),
            "isDeleted": False,
            "boundElements": [],
            "updated": NOW,
            "link": None,
            "locked": False,
            "points": [[0, 0], [round(x2 - x1, 2), round(y2 - y1, 2)]],
            "lastCommittedPoint": None,
            "startBinding": {"elementId": src, "focus": 0, "gap": 6},
            "endBinding": {"elementId": dst, "focus": 0, "gap": 6},
            "startArrowhead": None,
            "endArrowhead": "arrow",
            "elbowed": False,
        }
        self.elements.append(element)

        for box_id in (src, dst):
            for el in self.elements:
                if el["id"] == box_id:
                    el["boundElements"].append({"type": "arrow", "id": aid})

        if label:
            mx, my = (x1 + x2) / 2, (y1 + y2) / 2
            width = max(60, len(label) * 7.5)
            txt = self._text(mx - width / 2, my - 26, width, 20, label, 13, color)
            self.elements.append(txt)
        return aid

    def save(self, filename, app_state=None):
        data = {
            "type": "excalidraw",
            "version": 2,
            "source": "https://excalidraw.com",
            "elements": self.elements,
            "appState": {
                "gridSize": None,
                "viewBackgroundColor": "#ffffff",
                **(app_state or {}),
            },
            "files": {},
        }
        path = OUT / filename
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"  {filename}: {len(self.elements)} elementos")


# =====================================================================
# 01 — El problema
# =====================================================================
def diagrama_01():
    d = Doc()
    d.title(60, 40, "1 · El problema: 500 albaranes al mes, todos a mano")

    papel1 = d.box(80, 180, 300, 90,
                   "Formato 1 — Khavaeva Reyes\n(escrito a mano, abreviaturas)", "orange")
    papel2 = d.box(80, 300, 300, 90,
                   "Formato 2 — Generalitat Valenciana\n\"Solicita Servicio de Mensajería\"", "orange")

    operaria = d.box(470, 220, 200, 120, "Operaria\nlee y transcribe", "purple")
    manual = d.box(740, 220, 230, 120, "Copia a mano\nen Excel", "red")
    excel = d.box(1040, 220, 230, 120, "Hoja de cálculo\n8 pestañas", "yellow")
    gestoria = d.box(1330, 220, 210, 120, "Conciliación\nmensual", "blue")

    d.arrow(papel1, operaria)
    d.arrow(papel2, operaria)
    d.arrow(operaria, manual, "1 a 1")
    d.arrow(manual, excel)
    d.arrow(excel, gestoria)

    d.title(80, 470, "Lo que duele", size=20, color="#c92a2a")
    d.box(80, 520, 270, 80, "⏱  Horas de trabajo\nmecánico cada mes", "red", font=14)
    d.box(380, 520, 270, 80, "✏️  Errores de copia\nque descuadran el mes", "red", font=14)
    d.box(680, 520, 300, 80, "🧠  Las reglas viven en\nla cabeza de una persona", "red", font=14)
    d.box(1010, 520, 270, 80, "🔍  Sin trazabilidad:\nquién capturó qué", "red", font=14)

    d.note(80, 640, 900,
           "El dato ya viene impreso en el papel. Volver a capturarlo a mano es trabajo duplicado\n"
           "que no agrega información: sólo agrega tiempo y errores.")
    d.save("01-el-problema.excalidraw")


# =====================================================================
# 02 — La propuesta
# =====================================================================
def diagrama_02():
    d = Doc()
    d.title(60, 40, "2 · La propuesta: una PWA que lee el albarán")

    foto = d.box(70, 240, 210, 110, "📷  Foto\ndel albarán", "blue")
    ocr = d.box(340, 240, 240, 110, "🤖  OCR con IA\nGemini 2.5 Flash", "purple")
    revision = d.box(640, 240, 240, 110, "👤  Revisión\nhumana", "orange")
    clasif = d.box(940, 240, 230, 110, "🗂  Clasificación\nautomática", "green")
    guardado = d.box(1230, 240, 210, 110, "💾  Guardado\nestructurado", "teal")
    export = d.box(1480, 240, 220, 110, "📊  Excel mensual\n8 pestañas", "yellow")

    d.arrow(foto, ocr)
    d.arrow(ocr, revision)
    d.arrow(revision, clasif)
    d.arrow(clasif, guardado)
    d.arrow(guardado, export)

    d.box(560, 440, 640, 90,
          "El humano queda EN EL MEDIO: la IA propone, la persona valida.\n"
          "Un error de OCR nunca entra a la contabilidad sin revisión.", "white", font=15, dashed=True)

    d.title(70, 600, "Qué cambia para el cliente", size=20)
    d.box(70, 650, 330, 100, "De transcribir 500 albaranes\na revisar 500 propuestas", "green", font=14)
    d.box(430, 650, 330, 100, "De reglas en la cabeza\na reglas en el sistema", "green", font=14)
    d.box(790, 650, 330, 100, "De hojas sueltas\na un Excel por mes y tipo", "green", font=14)
    d.box(1150, 650, 330, 100, "De cero control\na saber quién guardó qué", "green", font=14)
    d.save("02-la-propuesta.excalidraw")


# =====================================================================
# 03 — Arquitectura v1: Supabase total
# =====================================================================
def diagrama_03():
    d = Doc()
    d.title(60, 40, "3 · Primera versión: Supabase como backend total")
    d.title(60, 80, "Rápido de construir, pero sin control del servidor", size=16, color="#495057")

    d.frame(60, 140, 520, 460, "PWA (navegador)", "gray")
    scanner = d.box(90, 200, 220, 80, "Scanner\n(foto)", "blue", font=14)
    review = d.box(340, 200, 210, 80, "ReviewForm\n+ classify()", "orange", font=14)
    crud = d.box(90, 320, 220, 80, "albaranCrud\n(anon key)", "red", font=14)
    excel = d.box(340, 320, 210, 80, "ExcelJS\n(xlsx)", "yellow", font=14)
    d.box(90, 430, 460, 60, "Sin autenticación: la app no tiene login", "red", font=14, dashed=True)

    d.frame(700, 140, 520, 460, "Supabase", "teal")
    postgrest = d.box(730, 200, 460, 70, "PostgREST  →  tabla \"albaranes\"", "teal", font=14)
    edge = d.box(730, 310, 460, 70, "Edge Function \"scan-albaran\"\n(Deno)", "purple", font=14)
    gemini = d.box(730, 420, 460, 60, "Gemini 2.5 Flash", "pink", font=14)

    d.arrow(crud, postgrest, "insert / select  (anon key)")
    d.arrow(scanner, edge, "base64")
    d.arrow(edge, gemini, "HTTPS")

    d.title(60, 650, "El problema estructural", size=20, color="#c92a2a")
    d.box(60, 700, 560, 110,
          "El anon key es PÚBLICO por diseño: viaja en el bundle.\n"
          "Sin RLS, cualquiera con la URL lee, edita y borra\n"
          "los albaranes de producción de un hospital.", "red", font=14)
    d.box(660, 700, 560, 110,
          "La clasificación vive en el navegador (classify()):\n"
          "el servidor acepta cualquier \"hoja\" que el cliente mande.\n"
          "Un cliente modificado corrompe la conciliación del mes.", "red", font=14)
    d.save("03-arquitectura-supabase.excalidraw")


# =====================================================================
# 04 — Arquitectura v2: Python
# =====================================================================
def diagrama_04():
    d = Doc()
    d.title(60, 40, "4 · Arquitectura final: backend Python en el medio")

    d.frame(40, 130, 380, 560, "PWA · React + Vite", "blue")
    login = d.box(70, 190, 320, 60, "LoginScreen → JWT", "blue", font=14)
    scanner = d.box(70, 270, 320, 60, "Scanner (foto → base64)", "blue", font=14)
    review = d.box(70, 350, 320, 60, "ReviewForm\n(espejo de clasificación: sólo preview)", "orange", font=13)
    lista = d.box(70, 440, 320, 60, "Lista + ExcelJS (xlsx en cliente)", "yellow", font=14)
    client = d.box(70, 530, 320, 60, "apiClient: fetch + Bearer", "gray", font=14)

    d.frame(490, 130, 480, 560, "FastAPI · Render", "green")
    api = d.box(520, 190, 420, 60, "api/v1   auth · albaranes · scan", "green", font=14)
    services = d.box(520, 270, 420, 60, "services\nauth · albaran · classification · ocr", "green", font=13)
    repos = d.box(520, 350, 420, 60, "repositories\n(única capa que construye SQL)", "green", font=13)
    models = d.box(520, 430, 420, 60, "models · SQLAlchemy 2.0", "green", font=14)
    core = d.box(520, 510, 420, 60, "core: config · security (JWT) · errors", "green", font=13)
    ocr_box = d.box(520, 590, 420, 60, "OCR: prompt · parser puro · Gemini client", "purple", font=13)

    d.frame(1040, 130, 340, 260, "Supabase Postgres", "teal")
    tabla = d.box(1070, 200, 280, 60, "tabla albaranes\n(16 columnas, sin cambios)", "teal", font=13)
    users = d.box(1070, 280, 280, 60, "tabla users (nueva)", "teal", font=13)

    gemini = d.box(1040, 470, 340, 90, "Gemini 2.5 Flash\ngemini-2.5-flash:generateContent", "pink", font=13)
    d.box(1040, 590, 340, 60, "Alembic: 0001 baseline · 0002 users\n(stamp en prod, nunca DDL)", "gray", font=12)

    d.arrow(client, api, "HTTPS + JWT")
    d.arrow(scanner, api, "POST /scan")
    d.arrow(services, ocr_box)
    d.arrow(ocr_box, gemini, "HTTPS")
    d.arrow(repos, tabla, "SQL · SSL")
    d.arrow(api, services)

    d.box(490, 720, 890, 80,
          "La base de datos NO se mueve: ya es Postgres.\n"
          "Sólo cambia el camino de acceso: PostgREST → backend propio con permisos.",
          "white", font=15, dashed=True)
    d.save("04-arquitectura-python.excalidraw")


# =====================================================================
# 05 — Pipeline OCR
# =====================================================================
def diagrama_05():

# =====================================================================
# 05 — Pipeline OCR
    d = Doc()
    d.title(60, 40, "5 · El pipeline de OCR, paso a paso")

    steps = [
        (70, 150, "1 · Foto", "input capture=environment\nFileReader → data URL", "blue"),
        (330, 150, "2 · Limpieza", "quita \"data:image/…;base64,\"\nPOST /api/v1/scan", "blue"),
        (590, 150, "3 · Auth", "get_current_user\nsin JWT → 401", "red"),
        (850, 150, "4 · MIME", "iVBOR → png\nUklGR → webp\nresto → jpeg", "gray"),
    ]
    coords = []
    for x, y, t, sub, c in steps:
        coords.append(d.box(x, y, 230, 110, f"{t}\n{sub}", c, font=13))

    d.arrow(coords[0], coords[1])
    d.arrow(coords[1], coords[2])
    d.arrow(coords[2], coords[3])

    gemini = d.box(1130, 150, 260, 110,
                   "5 · Gemini 2.5 Flash\ntemp 0.1 · max 8192\ntexto + inline_data", "purple", font=13)
    d.arrow(coords[3], gemini)

    parts = d.box(1130, 330, 260, 110,
                  "6 · Elegir parte\núltimo NO \"thought\"\n(si no hay, el último)", "purple", font=13)
    parse = d.box(850, 330, 230, 110,
                  "7 · Limpiar JSON\nvallas ```json\nprimer { … último }", "orange", font=13)
    conf = d.box(590, 330, 230, 110,
                 "8 · confianza\ncontar 4 campos\n≤2 baja · 3 media · 4 alta", "green", font=13)
    human = d.box(330, 330, 230, 110,
                  "9 · Revisión\nel operario corrige\ny guarda", "teal", font=13)

    d.arrow(gemini, parts)
    d.arrow(parts, parse)
    d.arrow(parse, conf)
    d.arrow(conf, human)

    d.title(70, 500, "Errores posibles", size=18, color="#c92a2a")
    d.box(70, 545, 330, 80, "401 · sin token o token\ninválido / expirado", "red", font=13)
    d.box(430, 545, 330, 80, "400 · falta \"image\"\no no es texto", "red", font=13)
    d.box(790, 545, 330, 80, "502 · Gemini falla\n504 · timeout 30 s", "red", font=13)
    d.box(1150, 545, 300, 80, "422 · sin texto\no JSON ilegible", "red", font=13)

    d.box(70, 670, 1380, 80,
          "/scan NO guarda y NO clasifica: sólo extrae.  El guardado y la clasificación ocurren después,\n"
          "sobre datos que una persona ya validó. Así un error de lectura nunca entra solo a la contabilidad.",
          "yellow", font=15)
    d.save("05-pipeline-ocr.excalidraw")


# =====================================================================
# 06 — Clasificación
# =====================================================================
def diagrama_06():
    d = Doc()
    d.title(60, 40, "6 · Clasificación: 9 reglas, gana la primera que coincide")

    d.note(60, 85, 700,
           "Se evalúan en orden estricto. Apenas una coincide, las siguientes ni se miran.\n"
           "Comparación: substring sobre el campo en minúsculas, sin normalizar acentos.")

    rules = [
        ("1", "destinatario ≈ \"la fe\" / \"general valencia\"", "VALENCIA", "3.7", "blue"),
        ("2", "remitente=Farmacia Y mercancía=Paquetería", "Paquetería", "3.3", "orange"),
        ("3", "remitente o destinatario = CTA / San Juan", "CTA-SAN JUAN", "3.6", "teal"),
        ("4", "destinatario en lista nacional", "NACIONAL", "3.3", "purple"),
        ("5", "mercancía muestra/préstamo Y ambos provinciales", "Provincial", "3.3", "green"),
        ("6", "remitente C.S.P / salud pública Y mercancía vacunas", "C.S.PUBLICA", "3.3", "green"),
        ("7", "departamento o remitente = Almacén", "Almacén", "3.2", "yellow"),
        ("8", "departamento o remitente = Farmacia", "Farmacia", "3.2", "pink"),
        ("9", "remitente = centro de salud (c.s., PAS, Sanvi, Domus)", "C.S.", "3.3 *", "gray"),
    ]

    y = 200
    prev = None
    last_right = None
    for num, cond, hoja, codigo, color in rules:
        left = d.box(90, y, 90, 70, num, color, font=22)
        mid = d.box(210, y, 620, 70, cond, "white", font=13)
        right = d.box(880, y, 300, 70, f"{hoja}   ·   {codigo}", color, font=14)
        d.arrow(left, mid)
        d.arrow(mid, right, None)
        if prev:
            d.arrow(prev, left, dashed=True)
        prev = left
        last_right = right
        y += 95

    fallback = d.box(210, y + 10, 970, 70,
                     "Si NINGUNA coincide:   sin clasificar   ·   codigo = null", "red", font=15)
    d.arrow(prev, fallback, dashed=True)

    d.title(90, y + 120, "Detalles que importan", size=18)
    d.box(90, y + 170, 460, 120,
          "Regla 1 estaba rota: buscaba \"fe\" en cualquier parte.\n"
          "Clasificaba \"Jefe\", \"Enfermería\", \"Fernández\" como VALENCIA\n"
          "y tapaba todas las demás. Ahora: límite de palabra.", "red", font=13)
    d.box(590, y + 170, 460, 120,
          "Regla 9 va ÚLTIMA a propósito: \"c.s.\" es prefijo de \"c.s.p\".\n"
          "Si fuera antes, se comería todos los C.S.PUBLICA.\n"
          "Hay un test que lo verifica.", "orange", font=13)
    d.box(1090, y + 170, 450, 120,
          "* 3.3 es provisional: esa regla estaba dormida y\n"
          "nunca tuvo código contable. Aislado en una constante\n"
          "para cambiarlo en un solo lugar.", "gray", font=13)

    d.note(90, y + 330, 900,
           "El servidor SIEMPRE recalcula: si el cliente manda hoja=NACIONAL, se ignora.\n"
           "El classify() de JavaScript queda sólo para el preview en vivo del formulario.")
    d.save("06-clasificacion.excalidraw")


# =====================================================================
# 07 — Migración
# =====================================================================
def diagrama_07():
    d = Doc()
    d.title(60, 40, "7 · La migración: todo aditivo hasta el último paso")

    d.note(60, 85, 900,
           "Patrón estrangulamiento: el backend nuevo crece al lado del viejo.\n"
           "Supabase y la Edge Function siguen vivos y funcionando durante todo el proceso.")

    fases = [
        ("1", "Esquema real\nverificado", "purple"),
        ("2", "Esqueleto\nconfig / health", "green"),
        ("3", "Modelos +\nmigraciones", "green"),
        ("4", "Auth JWT\n+ CLI", "green"),
        ("5", "Clasificación\n9 reglas", "green"),
        ("6", "API\nalbaranes", "green"),
        ("7", "OCR\n/scan", "green"),
        ("8", "Docker\n+ seed", "green"),
        ("9", "CUTOVER\nfrontend", "red"),
        ("10", "Verificación\n+ limpieza", "yellow"),
    ]

    x = 70
    prev = None
    ids = []
    for num, label, color in fases:
        bid = d.box(x, 250, 140, 110, f"Fase {num}\n{label}", color, font=13)
        ids.append(bid)
        if prev:
            d.arrow(prev, bid)
        prev = bid
        x += 165

    rollback = d.box(1365, 390, 200, 60, "← punto de\nrollback", "white", font=13, dashed=True)
    d.arrow(rollback, ids[8], "git revert", dashed=True)

    d.box(70, 490, 1630, 70,
          "Fases 1–8: ADITIVAS. La app en producción no se toca. Se puede parar en cualquier momento sin consecuencias.",
          "green", font=15)
    d.box(70, 580, 1630, 70,
          "Fase 9: el ÚNICO paso de riesgo. Un commit que repunta el frontend. Revertirlo devuelve todo a Supabase.",
          "red", font=15)
    d.box(70, 670, 1630, 70,
          "Fase 10: borrar la Edge Function. Recién cuando la paridad está verificada contra producción.",
          "yellow", font=15)

    d.title(70, 790, "Cómo se construyó", size=18)
    d.box(70, 840, 340, 90, "Test-first:\nrojo → verde", "blue", font=14)
    d.box(440, 840, 340, 90, "Commits por unidad\nde trabajo", "blue", font=14)
    d.box(810, 840, 340, 90, "69 tests:\nunitarios + integración", "blue", font=14)
    d.box(1180, 840, 400, 90, "Verificación real en local\nantes de dar nada por hecho", "blue", font=14)
    d.save("07-migracion.excalidraw")


# =====================================================================
# 08 — Modelo de datos
# =====================================================================
def diagrama_08():
    d = Doc()
    d.title(60, 40, "8 · Qué se quedó en la base de datos")

    d.frame(60, 130, 700, 620, "Supabase Postgres  ·  SIN CAMBIOS en los datos", "teal")

    d.box(90, 200, 640, 60, "albaranes   (16 columnas · datos de producción)", "teal", font=15)
    cols = [
        ("id", "uuid PK"),
        ("fecha", "date"),
        ("remitente", "text"),
        ("departamento_remitente", "text null"),
        ("destinatario", "text"),
        ("departamento_destinatario", "text null"),
        ("mercancia", "text null"),
        ("bultos", "integer null"),
        ("kilos", "numeric null  ← nunca se guardaba"),
        ("expedicion", "text null  ← existía y nadie lo usaba"),
        ("tipo_envio", "text null"),
        ("hospital", "text 'H. Alicante'"),
        ("hoja", "text null  ← calculada en servidor"),
        ("codigo_tipo", "text null  ← código contable"),
        ("confianza_ocr", "text 'alta'"),
        ("created_at", "timestamptz"),
    ]
    y = 275
    for i, (name, typ) in enumerate(cols):
        color = "yellow" if name in ("kilos", "expedicion") else ("green" if name in ("hoja", "codigo_tipo") else "white")
        d.box(90, y, 300, 26, name, color, font=12)
        d.box(400, y, 330, 26, typ, "white", font=12)
        y += 28

    d.box(810, 200, 480, 60, "users   (NUEVA · migración 0002)", "purple", font=15)
    for i, (name, typ) in enumerate([
        ("id", "uuid PK"),
        ("username", "text UNIQUE"),
        ("hashed_password", "text  (bcrypt)"),
        ("is_active", "bool default true"),
        ("created_at", "timestamptz"),
    ]):
        d.box(810, 275 + i * 28, 230, 26, name, "white", font=12)
        d.box(1050, 275 + i * 28, 240, 26, typ, "white", font=12)

    d.box(810, 440, 480, 70, "alembic_version\n(sólo metadatos de migración)", "gray", font=14)
    d.box(810, 530, 480, 70, "La producción se marca con\n\"alembic stamp 0001\": sin ejecutar DDL", "yellow", font=13)

    d.title(810, 640, "Por qué no se movió nada", size=17)
    d.note(810, 675, 480,
           "· Ya es Postgres estándar: no hay formato propietario del que escapar.\n"
           "· Mover datos de producción es riesgo puro, sin beneficio de producto.\n"
           "· El backend nuevo entra como rol de Postgres, directo, sin PostgREST.\n"
           "· Backups y operación gestionados siguen donde estaban.")
    d.save("08-modelo-de-datos.excalidraw")


if __name__ == "__main__":
    print("Generando diagramas…")
    diagrama_01()
    diagrama_02()
    diagrama_03()
    diagrama_04()
    diagrama_05()
    diagrama_06()
    diagrama_07()
    diagrama_08()
    print("Listo.")
