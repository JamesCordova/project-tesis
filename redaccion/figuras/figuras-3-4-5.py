"""Figuras 3 (recorrido del rayo, version 2), 4 (tecnicas de aceleracion) y 5 (presets de tejido).
python figuras-3-4-5.py   (usa las funciones de estilo-ejemplo.py; necesita Google Chrome)"""
from pathlib import Path

base = Path(__file__).resolve().parent / "estilo-ejemplo.py"
exec(base.read_text(encoding="utf-8").split("# ----------------------------------------------------------------")[0])

GRIS, NAR, CEL, ROJ = "#444444", "#E08A00", "#29A9E0", "#FF3B30"


def linea(x1, y1, x2, y2, c, w=3.0, dash=""):
    o.append(f'<path d="M{x1},{y1} L{x2},{y2}" stroke="{c}" stroke-width="{w}" stroke-dasharray="{dash}" fill="none"/>')


def punto(x, y, r=5.0):
    o.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#FFD54F" stroke="#7A4B00"/>')


def camara(x, y, k=1.0):
    o.append(f'<g transform="translate({x} {y}) scale({k})"><rect x="0" y="-20" width="46" height="40" rx="5" fill="{AZ}"/>'
             f'<path d="M46,-6 L66,-18 V18 L46,6 z" fill="{AZ}"/></g>')


# ------------------------------------------------ figura 3
C = 150
camara(24, C)
text(57, C + 42, "Cámara", 17)
for i in range(8):
    o.append(f'<rect x="132" y="{C - 72 + i * 18}" width="18" height="18" fill="{"#F4B942" if i == 4 else "#fff"}" stroke="{G}"/>')
text(141, C + 94, "Píxel de\nla pantalla", 17)
S, VX = 270, 205
img("corte_axial", VX, C - S / 2, S, f'transform="rotate(-90 {VX + S / 2} {C})"')
o.append(f'<rect x="{VX}" y="{C - S / 2}" width="{S}" height="{S}" fill="none" stroke="{G}" stroke-width="2"/>')
text(VX + S / 2, C + S / 2 + 18, "Volumen (visto desde arriba)", 17)
ry, xin, xstop = C + 9, VX + 68, VX + 142
linea(90, C, 132, ry, NAR)
linea(150, ry, VX, ry, NAR)
linea(VX, ry, xin, ry, "#4FC3F7", 4, "7 5")
linea(xin, ry, xstop, ry, NAR)
for k in range(5):
    punto(xin + 4 + k * 16, ry)
linea(xstop, ry - 15, xstop, ry + 15, ROJ, 5)
L = 332
linea(24, L, 58, L, CEL, 4, "7 5")
text(66, L, "Zona transparente: se salta", 17, "start")
punto(328, L, 6)
text(342, L, "Muestra que se toma", 17, "start")
linea(560, L - 12, 560, L + 12, ROJ, 5)
text(572, L, "Opacidad de 0,95: el rayo se detiene", 17, "start")
# funcion de transferencia del preset hueso; los cuadros grises indican transparencia
arrow(f"M{VX + S + 5},{C} H508")
o.append('<defs><pattern id="cu" width="12" height="12" patternUnits="userSpaceOnUse"><rect width="12" height="12" fill="#fff"/>'
         '<path d="M0,0h6v6h-6z M6,6h6v6h-6z" fill="#D5D5D5"/></pattern>'
         '<linearGradient id="hu" x1="0" y1="1" x2="0" y2="0"><stop offset=".5" stop-color="#E6D1AD" stop-opacity="0"/>'
         '<stop offset=".66" stop-color="#E6D1AD"/><stop offset="1" stop-color="#F5EBD1"/></linearGradient></defs>')
for f in ("url(#cu)", "url(#hu)"):
    o.append(f'<rect x="514" y="{C - 80}" width="34" height="160" fill="{f}" stroke="{G}" stroke-width="1.5"/>')
text(556, C - 52, "Hueso:\nvisible", 16, "start")
text(556, C + 42, "Aire y tejido\nblando:\ntransparentes", 16, "start")
text(566, C + 112, "Función de\ntransferencia", 17)
arrow(f"M652,{C} H680")
box(684, C - 38, 92, 76, "Suma de\nmuestras", "#EAF1FB")
arrow(f"M778,{C} H802")
img("render_anterior", 808, C - 90, 180)
text(898, C + 112, "Imagen 3D", 17)
guardar("figura-3-raycasting-v2", 1000, 356)

# ------------------------------------------------ figura 4
CELDA, COLS, FILAS = 24, 10, 5
ANCHO, ALTO = CELDA * COLS, CELDA * FILAS
OCUPADOS = {0: (4, 5, 6), 1: (3, 4, 5, 6, 7), 2: (3, 4, 5, 6, 7), 3: (3, 4, 5, 6, 7), 4: (4, 5, 6)}


def panel(x0, y0, rotulo, pie, rejilla="", ocupados=False):
    """Camara, caja del volumen y un objeto opaco. Devuelve el borde izquierdo de la caja y la altura del rayo."""
    text(x0 + 160, y0, rotulo, 16, weight=600)
    bx, by = x0 + 66, y0 + 18
    o.append(f'<rect x="{bx}" y="{by}" width="{ANCHO}" height="{ALTO}" fill="#F4F7FC"/>')
    if ocupados:
        for f, cs in OCUPADOS.items():
            for c in cs:
                o.append(f'<rect x="{bx + c * CELDA}" y="{by + f * CELDA}" width="{CELDA}" height="{CELDA}" fill="#C9DAF2"/>')
    o.append(f'<ellipse cx="{bx + 5.5 * CELDA}" cy="{by + ALTO / 2}" rx="{2.35 * CELDA}" ry="{2.3 * CELDA}" fill="#E9D8B4" stroke="#B99B5F" stroke-width="1.5"/>')
    if rejilla:
        for i in range(1, COLS):
            linea(bx + i * CELDA, by, bx + i * CELDA, by + ALTO, rejilla, 1)
        for i in range(1, FILAS):
            linea(bx, by + i * CELDA, bx + ANCHO, by + i * CELDA, rejilla, 1)
    o.append(f'<rect x="{bx}" y="{by}" width="{ANCHO}" height="{ALTO}" fill="none" stroke="{G}" stroke-width="1.6"/>')
    r = by + ALTO / 2
    camara(x0 + 4, r, 0.72)
    linea(x0 + 52, r, bx, r, NAR)
    text(x0 + 160, by + ALTO + 20, pie, 15, fill=GRIS)
    return bx, r


def muestras(bx, r, desde, hasta, paso):
    x = desde + paso / 2
    while x < hasta:
        punto(bx + x, r, 4.3)
        x += paso


A, B = 62, 262
X1, X2, X3 = 4, 340, 676
for x, t in ((X1, "Terminación temprana"), (X2, "Salto de espacio vacío"), (X3, "Paso adaptativo")):
    titulo(x + 160, 20, t)
for x in (332, 668):
    linea(x, 8, x, 426, "#C8C8C8", 1.4)

bx, r = panel(X1, A, "Sin la técnica", "El rayo recorre todo el volumen")
linea(bx, r, bx + ANCHO, r, NAR)
muestras(bx, r, 0, ANCHO, 12)
bx, r = panel(X1, B, "Con la técnica", "Se detiene cuando lo que sigue no se vería")
linea(bx, r, bx + 120, r, NAR)
muestras(bx, r, 0, 120, 12)
linea(bx + 121, r - 15, bx + 121, r + 15, ROJ, 5)

bx, r = panel(X2, A, "Sin la técnica", "Toma muestras también donde no hay nada", "#B8C4D8")
linea(bx, r, bx + ANCHO, r, NAR)
muestras(bx, r, 0, ANCHO, 12)
bx, r = panel(X2, B, "Con la técnica", "Cruza de un salto los bloques vacíos", "#B8C4D8", True)
linea(bx, r, bx + 72, r, CEL, 4, "7 5")
linea(bx + 72, r, bx + 192, r, NAR)
linea(bx + 192, r, bx + ANCHO, r, CEL, 4, "7 5")
muestras(bx, r, 72, 192, 12)

bx, r = panel(X3, A, "En reposo", "Una muestra cada medio vóxel: más calidad", "#D9D9D9")
linea(bx, r, bx + ANCHO, r, NAR)
muestras(bx, r, 0, ANCHO, 12)
bx, r = panel(X3, B, "Al mover el modelo", "Una muestra por vóxel: más fluidez", "#D9D9D9")
linea(bx, r, bx + ANCHO, r, NAR)
muestras(bx, r, 0, ANCHO, 24)

L = 456
punto(60, L, 6)
text(74, L, "Muestra", 16, "start")
linea(180, L, 214, L, CEL, 4, "7 5")
text(222, L, "Tramo que se salta", 16, "start")
linea(410, L - 11, 410, L + 11, ROJ, 5)
text(422, L, "El rayo se detiene", 16, "start")
o.append(f'<rect x="596" y="{L - 9}" width="18" height="18" fill="#C9DAF2" stroke="#8FA9CF"/>')
text(622, L, "Bloque con contenido", 16, "start")
o.append(f'<ellipse cx="826" cy="{L}" rx="12" ry="9" fill="#E9D8B4" stroke="#B99B5F"/>')
text(846, L, "Tejido visible", 16, "start")
guardar("figura-4-tecnicas-aceleracion", 1000, 478)

# ------------------------------------------------ figura 5
for k, (f, t, s) in enumerate((("hueso", "Hueso", "más de 150 UH"),
                               ("tejido_blando", "Tejido blando", "de −200 a 150 UH;\nel hueso queda de referencia"),
                               ("pulmon", "Pulmón", "de −930 a −450 UH"),
                               ("piel", "Piel", "más de −500 UH, opaco"))):
    x = 4 + k * 250
    img(f"tejido_{f}", x, 4, 242)
    text(x + 121, 264, t, 18, weight=600)
    n = s.count("\n")
    text(x + 121, 288 + n * 9, s, 15.5, fill=GRIS)
guardar("figura-5-funcion-transferencia", 1000, 322)
