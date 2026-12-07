"""Genera figura-1-version-c.svg y .png (python figura-1-version-c.py; necesita Google Chrome)."""
import base64
import subprocess
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
AZUL, VERDE, GRIS = ("#2F5597", "#EAF1FB"), ("#3B7D3B", "#EAF5EA"), "#444444"
W, X0, X1, BANDA, GAP, TOP, LINEA = 1000, 8, 942, 142, 46, 8, 29

# numero, titulo, [(paso, explicacion)], [(imagen, pie)], lo que pasa a la siguiente etapa, color
ETAPAS = [
    ("1", ["Obtención", "de los datos"], [
        ("TCIA", "archivo público de imágenes médicas (tórax)"),
        ("niivue-images", "tomografías de ejemplo (cabeza)"),
        ("Open SciVis Datasets", "volúmenes científicos (abdomen)"),
        ("Volúmenes sintéticos", "figuras de medidas conocidas"),
    ], [("corte_axial", "Corte de tomografía")], "Estudios DICOM, NIfTI y RAW", AZUL),
    ("2", ["Procesa-", "miento"], [
        ("Validar", "archivo íntegro, de una sola serie y sin duplicados"),
        ("Convertir", "intensidades a unidades Hounsfield (UH)"),
        ("Reorientar", "todos los estudios en la misma posición"),
        ("Remuestrear", "vóxeles de 4 mm (preview) y 1 mm (full)"),
    ], [("coronal_preview", "Preview"), ("coronal_full", "Full")], "Volumen NIfTI en preview y full", AZUL),
    ("3", ["Renderizado", "volumétrico"], [
        ("Trazar", "un rayo por cada píxel de la pantalla"),
        ("Muestrear", "leer la intensidad a lo largo del rayo"),
        ("Clasificar", "dar color y opacidad a cada intensidad"),
        ("Componer", "sumar las muestras hasta formar el píxel"),
        ("Acelerar", "omitir muestras que no aportan a la imagen"),
    ], [("render_anterior", "Imagen 3D")], "Imagen 3D en el navegador", AZUL),
    ("4", ["Interacción y", "exploración"], [
        ("Rotar y ampliar", "ver el modelo desde cualquier ángulo"),
        ("Cortar", "quitar una parte en X, Y o Z para ver el interior"),
        ("Ajustar el contraste", "resaltar un rango de intensidades"),
        ("Elegir el tejido", "hueso, tejido blando, pulmón o piel"),
    ], [("render_recorte", "Modelo cortado")], "Sistema completo", AZUL),
    ("5", ["Evaluación", "técnica"], [
        ("Exactitud", "tamaño, orientación e intensidades correctos"),
        ("Rendimiento", "al menos 30 FPS, y tiempo de carga"),
        ("Fidelidad", "SSIM de al menos 0,85 frente a la referencia"),
        ("Compatibilidad", "Chrome, Firefox y Edge"),
    ], [], None, VERDE),
]

o = []


def text(x, y, lines, size, anchor="middle", weight=400, fill="#1A1A1A"):
    lh = size * 1.22
    y0 = y - lh * (len(lines) - 1) / 2 + size * 0.35
    for i, t in enumerate(lines):
        o.append(f'<text x="{x}" y="{y0 + i * lh:.1f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{t}</text>')


def arrow(d):
    o.append(f'<path d="{d}" fill="none" stroke="{GRIS}" stroke-width="2.2" marker-end="url(#f)"/>')


y, centros = TOP, []
for num, tit, pasos, imgs, salida, (borde, fondo) in ETAPAS:
    h = max(len(pasos) * LINEA + 34, 164 if imgs else 0)
    cy = y + h / 2
    centros.append(cy)
    o.append(f'<rect x="{X0}" y="{y}" width="{X1 - X0}" height="{h}" rx="8" fill="{fondo}" stroke="{borde}" stroke-width="2"/>')
    o.append(f'<path d="M{X0 + 8},{y} H{X0 + BANDA} V{y + h} H{X0 + 8} a8,8 0 0 1 -8,-8 V{y + 8} a8,8 0 0 1 8,-8 z" fill="{borde}"/>')
    text(X0 + BANDA / 2, cy - 36, [num], 34, weight=700, fill="#fff")
    text(X0 + BANDA / 2, cy + 22, tit, 20, weight=600, fill="#fff")
    for k, (paso, que) in enumerate(pasos):
        ly = cy + (k - (len(pasos) - 1) / 2) * LINEA + 7
        o.append(f'<text x="{X0 + BANDA + 16}" y="{ly:.1f}" font-size="19.5" fill="#1A1A1A"><tspan font-weight="700" fill="{borde}">{paso}:</tspan> {que}</text>')
    zx0, zx1 = 722, X1 - 6
    s = 126 if len(imgs) == 1 else 103
    ix = (zx0 + zx1 - (len(imgs) * s + (len(imgs) - 1) * 6)) / 2
    for f, pie in imgs:
        b64 = base64.b64encode((D / "recursos" / f"{f}.png").read_bytes()).decode()
        iy = cy - (s + 26) / 2
        o.append(f'<image x="{ix}" y="{iy}" width="{s}" height="{s}" href="data:image/png;base64,{b64}"/>')
        text(ix + s / 2, iy + s + 15, [pie], 17)
        ix += s + 6
    if not imgs:
        o.append(f'<rect x="{zx0 + 24}" y="{cy - 38}" width="{zx1 - zx0 - 34}" height="76" rx="5" fill="#fff" stroke="{borde}" stroke-width="2.4"/>')
        text((zx0 + 24 + zx1 - 10) / 2, cy, ["Contraste de", "la hipótesis"], 20, weight=600)
    if salida:
        mx = (X0 + X1) / 2 - 120
        arrow(f"M{mx},{y + h + 1} V{y + h + GAP - 3}")
        text(mx + 14, y + h + GAP / 2 - 2, [salida], 18, anchor="start")
    y += h + GAP
H = int(y - GAP + 8)

y5, y3 = centros[4], centros[2]
arrow(f"M{X1 + 1},{y5} H{X1 + 22} V{y3} H{X1 + 4}")
o.append(f'<g transform="translate({X1 + 41},{(y5 + y3) / 2}) rotate(-90)">')
text(0, 0, ["Ajuste del paso de muestreo"], 18)
o.append("</g>")

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Segoe UI, Arial, sans-serif">'
       f'<defs><marker id="f" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{GRIS}"/></marker></defs>'
       f'<rect width="{W}" height="{H}" fill="#fff"/>' + "\n".join(o) + "</svg>")
(D / "figura-1-version-c.svg").write_text(svg, encoding="utf-8")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    p = Path(t) / "f.html"
    p.write_text('<!doctype html><meta charset="utf-8"><style>body{margin:0}svg{display:block}</style>' + svg, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=3",
                    f"--user-data-dir={t}/p", f"--window-size={W},{H}", f"--screenshot={D / 'figura-1-version-c.png'}", p.as_uri()],
                   check=True, capture_output=True)
