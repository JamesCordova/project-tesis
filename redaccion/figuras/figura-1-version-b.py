"""Genera figura-1-version-b.svg y .png (python figura-1-version-b.py; necesita Google Chrome)."""
import base64
import subprocess
import tempfile
from pathlib import Path

D = Path(__file__).resolve().parent
CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
W, ROW, GAP, TOP = 1000, 168, 50, 12
AZUL, VERDE, GRIS = ("#2F5597", "#EAF1FB"), ("#3B7D3B", "#EAF5EA"), "#444444"
X0, X1 = 12, 925  # bordes de las etapas (a la derecha queda la flecha de regreso)

# titulo, pasos (lineas), con flechas entre pasos, imagenes (archivo, pie), salida hacia la siguiente etapa
ETAPAS = [
    ("1", ["Obtención", "de los datos"], [["Colecciones", "abiertas"], ["Selección", "de estudios"], ["Volúmenes", "sintéticos"]],
     [(0, 1)], None, [("corte_axial", "Corte de tomografía")], "Estudios DICOM, NIfTI y RAW", AZUL),
    ("2", ["Procesamiento"], [["Validar"], ["Convertir", "a UH"], ["Reorientar"], ["Remuestrear"]],
     [(0, 1), (1, 2), (2, 3)], None, [("coronal_preview", "Preview"), ("coronal_full", "Full")], "Volumen NIfTI (preview o full)", AZUL),
    ("3", ["Renderizado", "volumétrico"], [["Trazar", "el rayo"], ["Muestrear"], ["Función de", "transferencia"], ["Componer"]],
     [(0, 1), (1, 2), (2, 3)], "Aceleración: terminación temprana, salto de espacio vacío y paso adaptativo",
     [("render_anterior", "Imagen 3D")], "Imagen 3D interactiva", AZUL),
    ("4", ["Interacción", "y exploración"], [["Rotar"], ["Ampliar"], ["Cortar"], ["Ajustar", "contraste"]],
     [], None, [("render_recorte", "Modelo con corte axial")], "Sistema completo", AZUL),
    ("5", ["Evaluación", "técnica"], [["Validación", "de datos"], ["FPS y tiempo", "de carga"], ["Similitud", "(SSIM)"], ["Navegadores"]],
     [], None, [], None, VERDE),
]

o = []


def text(x, y, lines, size, anchor="middle", weight=400, fill="#1A1A1A"):
    lh = size * 1.22
    y0 = y - lh * (len(lines) - 1) / 2 + size * 0.35
    for i, l in enumerate(lines):
        o.append(f'<text x="{x}" y="{y0 + i * lh:.1f}" font-size="{size}" font-weight="{weight}" text-anchor="{anchor}" fill="{fill}">{l}</text>')


def arrow(d):
    o.append(f'<path d="{d}" fill="none" stroke="{GRIS}" stroke-width="2.2" marker-end="url(#f)"/>')


def top(i):
    return TOP + i * (ROW + GAP)


for i, (num, tit, pasos, flechas, nota, imgs, salida, (borde, fondo)) in enumerate(ETAPAS):
    y = top(i)
    cy = y + ROW / 2
    o.append(f'<rect x="{X0}" y="{y}" width="{X1 - X0}" height="{ROW}" rx="8" fill="{fondo}" stroke="{borde}" stroke-width="2"/>')
    o.append(f'<path d="M{X0 + 8},{y} H{X0 + 172} V{y + ROW} H{X0 + 8} a8,8 0 0 1 -8,-8 V{y + 8} a8,8 0 0 1 8,-8 z" fill="{borde}"/>')
    text(X0 + 86, y + 42, [num], 34, weight=700, fill="#fff")
    text(X0 + 86, y + 105, tit, 20, weight=600, fill="#fff")
    # pasos
    px0, px1 = X0 + 190, 640
    n, sep = len(pasos), 20
    w = (px1 - px0 - sep * (n - 1)) / n
    py = cy - (22 if nota else 0)
    xs = [px0 + k * (w + sep) for k in range(n)]
    for x, p in zip(xs, pasos):
        o.append(f'<rect x="{x:.1f}" y="{py - 34}" width="{w:.1f}" height="68" rx="5" fill="#fff" stroke="{borde}" stroke-width="1.4"/>')
        text(round(x + w / 2, 1), py, p, 15)
    for a, b in flechas:
        arrow(f"M{xs[a] + w:.1f},{py} H{xs[b] - 2:.1f}")
    if nota:
        o.append(f'<rect x="{px0}" y="{y + ROW - 56}" width="{px1 - px0}" height="44" rx="5" fill="#FFF6E0" stroke="#A87800" stroke-width="1.4"/>')
        a, b = nota.split(": ")
        text((px0 + px1) / 2, y + ROW - 34, [a + ": terminación temprana,", "salto de espacio vacío y paso adaptativo"], 15)
    # imagenes o resultado
    s = 126
    zx0, zx1 = 655, X1 - 6
    tot = len(imgs) * s + (len(imgs) - 1) * 6
    ix = (zx0 + zx1 - tot) / 2
    for f, pie in imgs:
        b64 = base64.b64encode((D / "recursos" / f"{f}.png").read_bytes()).decode()
        o.append(f'<image x="{ix}" y="{y + 10}" width="{s}" height="{s}" href="data:image/png;base64,{b64}"/>')
        text(ix + s / 2, y + ROW - 17, [pie], 15)
        ix += s + 6
    if not imgs:
        o.append(f'<rect x="{zx0 + 20}" y="{cy - 40}" width="{zx1 - zx0 - 40}" height="80" rx="5" fill="#fff" stroke="{borde}" stroke-width="2.4"/>')
        text((zx0 + zx1) / 2, cy, ["Contraste de", "la hipótesis"], 18, weight=600)
        arrow(f"M{px1 + 2},{cy} H{zx0 + 17}")
    if salida:
        arrow(f"M{(X0 + X1) / 2},{y + ROW + 1} V{y + ROW + GAP - 3}")
        text((X0 + X1) / 2 + 14, y + ROW + GAP / 2 - 2, [salida], 16, anchor="start")

# regreso de la evaluacion al renderizado
y5, y3 = top(4) + ROW / 2, top(2) + ROW / 2
arrow(f"M{X1 + 1},{y5} H{X1 + 32} V{y3} H{X1 + 4}")
m = (y5 + y3) / 2
o.append(f'<g transform="translate({X1 + 52},{m}) rotate(-90)">')
text(0, 0, ["Ajuste del paso de muestreo"], 16)
o.append("</g>")

H = top(4) + ROW + 12
svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" font-family="Segoe UI, Arial, sans-serif">'
       f'<defs><marker id="f" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="{GRIS}"/></marker></defs>'
       f'<rect width="{W}" height="{H}" fill="#fff"/>' + "\n".join(o) + "</svg>")
(D / "figura-1-version-b.svg").write_text(svg, encoding="utf-8")
with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
    h = Path(t) / "f.html"
    h.write_text('<!doctype html><meta charset="utf-8"><style>body{margin:0}svg{display:block}</style>' + svg, encoding="utf-8")
    subprocess.run([CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--force-device-scale-factor=3",
                    f"--user-data-dir={t}/p", f"--window-size={W},{H}", f"--screenshot={D / 'figura-1-version-b.png'}", h.as_uri()],
                   check=True, capture_output=True)
