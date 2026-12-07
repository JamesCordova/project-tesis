"""Figuras al estilo de la tesis de ejemplo: flujo general y dibujo de la etapa 3.
python estilo-ejemplo.py   (necesita Google Chrome)"""
import base64
import subprocess
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
G, AZ, VE, RO, AM = "#444444", "#2F5597", "#3B7D3B", "#B3261E", "#A87800"
o = []


def text(x, y, lines, size=17, anchor="middle", weight=400, fill="#1A1A1A"):
    lines = lines.split("\n")
    lh = size * 1.2
    y0 = y - lh * (len(lines) - 1) / 2 + size * 0.35
    for i, t in enumerate(lines):
        o.append(f'<text x="{x}" y="{y0 + i * lh:.1f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{t}</text>')


def arrow(d, c=G, dash=""):
    m = {G: "g", RO: "r", VE: "v"}[c]
    o.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2.4" stroke-dasharray="{dash}" marker-end="url(#{m})"/>')


def box(x, y, w, h, t, fill="#fff", stroke=AZ, size=17, weight=400, color="#1A1A1A"):
    o.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="{fill}" stroke="{stroke}" stroke-width="2"/>')
    text(x + w / 2, y + h / 2, t, size, weight=weight, fill=color)


def rombo(cx, cy, w, h, t, size=17):
    o.append(f'<path d="M{cx - w / 2},{cy} L{cx},{cy - h / 2} L{cx + w / 2},{cy} L{cx},{cy + h / 2} z" fill="#FFF6E0" stroke="{AM}" stroke-width="2"/>')
    text(cx, cy, t, size)


def cilindro(x, y, w, h, t):
    e = 14
    o.append(f'<path d="M{x},{y + e} V{y + h - e} A{w / 2},{e} 0 0 0 {x + w},{y + h - e} V{y + e}" fill="#FFF6E0" stroke="{AM}" stroke-width="2"/>'
             f'<ellipse cx="{x + w / 2}" cy="{y + e}" rx="{w / 2}" ry="{e}" fill="#FFF6E0" stroke="{AM}" stroke-width="2"/>')
    text(x + w / 2, y + h / 2 + e / 2, t, 16)


def archivo(x, y, t):
    w, h, c = 76, 48, 14
    o.append(f'<path d="M{x},{y} H{x + w - c} L{x + w},{y + c} V{y + h} H{x} z M{x + w - c},{y} V{y + c} H{x + w}" fill="#fff" stroke="{AZ}" stroke-width="2"/>')
    text(x + w / 2, y + h / 2 + 4, t, 16, weight=600)


def img(f, x, y, s, extra=""):
    b = base64.b64encode((D / "recursos" / f"{f}.png").read_bytes()).decode()
    o.append(f'<image x="{x}" y="{y}" width="{s}" height="{s}" href="data:image/png;base64,{b}" {extra}/>')


def guardar(nombre, w, h):
    marks = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{c}"/></marker>'
                    for i, c in (("g", G), ("r", RO), ("v", VE)))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" font-family="Segoe UI, Arial, sans-serif">'
           f'<defs>{marks}</defs><rect width="{w}" height="{h}" fill="#fff"/>' + "\n".join(o) + "</svg>")
    o.clear()
    (D / f"{nombre}.svg").write_text(svg, encoding="utf-8")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        p = Path(t) / "f.html"
        p.write_text('<!doctype html><meta charset="utf-8"><style>body{margin:0}svg{display:block}</style>' + svg, encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=3", f"--user-data-dir={t}/p",
                        f"--window-size={w},{h}", f"--screenshot={D / (nombre + '.png')}", p.as_uri()], check=True, capture_output=True)


def titulo(x, y, t, c=AZ):
    text(x, y, t, 17, weight=700, fill=c)


# ---------------------------------------------------------------- flujo general
Y = 150
titulo(118, 22, "1. Obtención de los datos")
cilindro(10, Y - 48, 112, 96, "Repositorios\nabiertos")
for k, t in enumerate(("DICOM", "NIfTI", "RAW")):
    archivo(160, Y - 88 + k * 64, t)
text(74, Y + 82, "TCIA,\nniivue-images y\nOpen SciVis", 16)
arrow(f"M124,{Y} H156")
box(10, Y + 120, 112, 50, "Volúmenes\nsintéticos", "#FFF6E0", AM, 16)
arrow(f"M124,{Y + 145} H198 V{Y + 92}")
titulo(500, 22, "2. Procesamiento")
rombo(340, Y, 150, 110, "¿Archivo\nválido?")
arrow(f"M238,{Y} H262")
arrow(f"M340,{Y + 56} V{Y + 96}", RO)
text(352, Y + 74, "No", 16, "start", 600, RO)
box(252, Y + 100, 176, 50, "Se rechaza y se\nindica el motivo", "#FDECEA", RO, 16)
arrow(f"M416,{Y} H456", VE)
text(434, Y - 16, "Sí", 16, weight=600, fill=VE)
box(460, Y - 62, 196, 124, "Convertir a UH\nReorientar\nRemuestrear", "#EAF1FB", size=18)
img("coronal_preview", 745, Y - 112, 100)
text(856, Y - 62, "Preview\n(4 mm)", 17, "start")
img("coronal_full", 745, Y + 12, 100)
text(856, Y + 62, "Full\n(1 mm)", 17, "start")
arrow(f"M658,{Y - 20} C700,{Y - 20} 700,{Y - 62} 740,{Y - 62}")
arrow(f"M658,{Y + 20} C700,{Y + 20} 700,{Y + 62} 740,{Y + 62}")
arrow(f"M930,{Y - 62} H972 V{Y + 208}")
arrow(f"M795,{Y + 114} V{Y + 208}")
text(808, Y + 136, "NIfTI", 16, "start")

Z = 450
titulo(865, 335 + 8, "3. Renderizado")
box(742, Z - 90, 246, 180, "", "#1F3864", "#1F3864")
text(865, Z - 62, "Raycasting en la GPU", 19, weight=700, fill="#fff")
for k, t in enumerate(("Terminación temprana", "Salto de espacio vacío", "Paso adaptativo")):
    box(760, Z - 38 + k * 42, 210, 34, t, "#fff", "#fff", 17)
img("render_anterior", 624, Z - 50, 100)
text(674, Z + 64, "Imagen 3D", 17)
arrow(f"M740,{Z} H728")
titulo(529, 343, "4. Exploración")
box(452, Z - 92, 154, 184, "", "#EAF1FB")
for k, t in enumerate(("Rotar", "Ampliar", "Cortar", "Contraste y tejido")):
    box(459, Z - 84 + k * 43, 140, 38, t, size=16)
arrow(f"M622,{Z} H610")
titulo(290, 343, "5. Evaluación técnica", VE)
box(304, Z - 92, 120, 184, "Validación\n\nFPS\n\nSSIM\n\nCarga\n\nNavegadores", "#EAF5EA", VE, 16)
arrow(f"M450,{Z} H428")
rombo(205, Z, 156, 150, "¿FPS ≥ 30 y\nSSIM ≥ 0,85?", 16)
arrow(f"M302,{Z} H287")
arrow(f"M126,{Z} H112", VE)
text(122, Z - 18, "Sí", 16, weight=600, fill=VE)
box(4, Z - 40, 104, 80, "Se acepta la\nhipótesis", "#EAF5EA", VE, 16, 600)
arrow(f"M205,{Z + 76} V{Z + 126} H865 V{Z + 94}", RO)
text(217, Z + 102, "No", 16, "start", 600, RO)
text(535, Z + 111, "Se ajusta el paso de muestreo y se vuelve a medir", 17, fill=RO)
guardar("figura-1-flujo-general", 1000, 586)

# ---------------------------------------------------------------- etapa 3
C = 190
o.append(f'<rect x="4" y="4" width="992" height="412" fill="none" stroke="#999" stroke-width="2"/>')
text(22, 28, "TERCERA ETAPA: RENDERIZADO VOLUMÉTRICO MEDIANTE RAYCASTING", 16, "start", 700)
# camara
o.append(f'<rect x="24" y="{C - 20}" width="46" height="40" rx="5" fill="{AZ}"/><path d="M70,{C - 6} L90,{C - 18} V{C + 18} L70,{C + 6} z" fill="{AZ}"/>')
text(57, C + 42, "Cámara", 17)
# pantalla
for i in range(8):
    o.append(f'<rect x="132" y="{C - 72 + i * 18}" width="18" height="18" fill="{"#F4B942" if i == 4 else "#fff"}" stroke="{G}"/>')
text(141, C + 94, "Píxel de\nla pantalla", 17)
# volumen: corte axial girado (lado anterior hacia la camara)
S, VX = 270, 205
img("corte_axial", VX, C - S / 2, S, f'transform="rotate(-90 {VX + S / 2} {C})"')
o.append(f'<rect x="{VX}" y="{C - S / 2}" width="{S}" height="{S}" fill="none" stroke="{G}" stroke-width="2"/>')
text(VX + S / 2, C + S / 2 + 18, "Volumen (visto desde arriba)", 17)
ry = C + 9
xin, xstop = VX + 52, VX + 142
o.append(f'<path d="M90,{C} L132,{ry} M150,{ry} H{VX}" stroke="#E08A00" stroke-width="3"/>')
o.append(f'<path d="M{VX},{ry} H{xin}" stroke="#4FC3F7" stroke-width="4" stroke-dasharray="7 5"/>')
o.append(f'<path d="M{xin},{ry} H{xstop}" stroke="#E08A00" stroke-width="3"/>')
for k in range(6):
    o.append(f'<circle cx="{xin + 4 + k * 16}" cy="{ry}" r="5" fill="#FFD54F" stroke="#7A4B00"/>')
o.append(f'<path d="M{xstop},{ry - 15} V{ry + 15}" stroke="#FF3B30" stroke-width="5"/>')
# leyenda del rayo
LY = 366
o.append(f'<path d="M24,{LY + 16} h34" stroke="#29A9E0" stroke-width="4" stroke-dasharray="7 5"/>')
text(66, LY + 16, "Espacio vacío: se salta", 17, "start")
o.append(f'<circle cx="300" cy="{LY + 16}" r="6" fill="#FFD54F" stroke="#7A4B00"/>')
text(314, LY + 16, "Muestra (más separadas al rotar)", 17, "start")
o.append(f'<path d="M618,{LY + 4} v24" stroke="#FF3B30" stroke-width="5"/>')
text(630, LY + 16, "Opacidad de 0,95: el rayo se detiene", 17, "start")
# funcion de transferencia
arrow(f"M{VX + S + 6},{C} H520")
o.append('<defs><linearGradient id="ft" x1="0" y1="1" x2="0" y2="0"><stop offset="0" stop-color="#fff"/><stop offset=".35" stop-color="#F6C7B6"/><stop offset=".6" stop-color="#D9583B"/><stop offset="1" stop-color="#F3E3BD"/></linearGradient></defs>')
o.append(f'<rect x="530" y="{C - 80}" width="34" height="160" fill="url(#ft)" stroke="{G}" stroke-width="1.5"/>')
for dy, t in ((-64, "Hueso"), (0, "Tejido"), (64, "Aire")):
    text(572, C + dy, t, 17, "start")
text(575, C + 112, "Función de\ntransferencia", 17)
arrow(f"M630,{C} H664")
box(668, C - 38, 98, 76, "Suma de\nmuestras", "#EAF1FB")
arrow(f"M768,{C} H800")
img("render_anterior", 804, C - 90, 180)
text(894, C + 112, "Imagen 3D", 17)
guardar("figura-etapa-3-raycasting", 1000, 420)
