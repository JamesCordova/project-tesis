"""Figura 2, version 2: arquitectura con el estilo de la Figura 1. No toca la version en d2.
python figura-2-arquitectura-v2.py   (usa las funciones de estilo-ejemplo.py; necesita Google Chrome)"""
from pathlib import Path

base = Path(__file__).resolve().parent / "estilo-ejemplo.py"
exec(base.read_text(encoding="utf-8").split("# ----------------------------------------------------------------")[0])

GRIS, SUB = "#444444", 14.5


def parte(cx, cy, nombre, tecnologia, explica):
    """Nombre en negrita, tecnologia en azul y explicacion en gris, centrados en (cx, cy)."""
    filas = [(nombre, 17, 600, "#1A1A1A"), (tecnologia, 15, 400, AZ), (explica, SUB, 400, GRIS)]
    filas = [f for f in filas if f[0]]
    altos = [(t.count("\n") + 1) * s * 1.2 for t, s, _, _ in filas]
    y = cy - (sum(altos) + 4 * (len(filas) - 1)) / 2
    for (t, s, w, c), h in zip(filas, altos):
        text(cx, y + h / 2, t, s, weight=w, fill=c)
        y += h + 4


def doble(x1, y1, x2, y2):
    arrow(f"M{(x1 + x2) / 2},{(y1 + y2) / 2} L{x1},{y1}")
    arrow(f"M{(x1 + x2) / 2},{(y1 + y2) / 2} L{x2},{y2}")


def zona(x, w, t):
    o.append(f'<rect x="{x}" y="40" width="{w}" height="508" rx="8" fill="#EAF1FB" stroke="{AZ}" stroke-width="2"/>')
    titulo(x + w / 2, 20, t)


# usuario
o.append(f'<circle cx="42" cy="122" r="13" fill="{AZ}"/><path d="M18,170 a24,28 0 0 1 48,0 z" fill="{AZ}"/>')
text(42, 188, "Usuario", 16)

zona(100, 306, "Navegador (cliente)")
doble(74, 150, 125, 150)
box(128, 60, 260, 172, "")
parte(258, 146, "Interfaz web", "React", "subir estudios, elegir uno\ny explorarlo")
box(128, 292, 260, 96, "")
parte(258, 340, "Raycasting en la GPU", "Three.js y WebGL 2.0", "genera la imagen 3D")
box(128, 436, 260, 96, "")
parte(258, 484, "Preparación del volumen", "Web Worker", "lee el NIfTI sin congelar la página")
doble(258, 236, 258, 288)
text(270, 262, "controles e imagen", SUB, "start", fill=GRIS)
arrow("M258,434 V392")
text(270, 414, "vóxeles", SUB, "start", fill=GRIS)

zona(586, 408, "Servidor (backend)")
box(604, 60, 148, 472, "")
parte(678, 296, "API", "FastAPI", "recibe los\nestudios y\nentrega los\nvolúmenes")
cilindro(800, 56, 180, 130, "")
parte(890, 128, "Base de datos", "PostgreSQL", "usuarios, estado y\navance del estudio")
box(800, 236, 180, 120, "")
parte(890, 296, "Procesamiento", "Python, proceso aparte", "valida, convierte\ny remuestrea")
cilindro(800, 406, 180, 130, "")
parte(890, 478, "Archivos", "", "estudios originales\ny volúmenes NIfTI")
doble(754, 124, 796, 124)
arrow("M754,296 H796")
doble(754, 474, 796, 474)
arrow("M890,234 V190")
text(902, 212, "avance", SUB, "start", fill=GRIS)
doble(890, 360, 890, 402)

for y, t, s in ((104, "1. Subir estudio", "DICOM, NIfTI o RAW"), (194, "2. Consultar avance", "y advertencias"),
                (484, "3. Descargar volumen", "NIfTI, preview o full")):
    text(496, y - 15, t, 16, weight=600)
    text(496, y + 16, s, SUB, fill=GRIS)
arrow("M390,104 H600")
doble(390, 194, 600, 194)
arrow("M602,484 H392")
guardar("figura-2-arquitectura-v2", 1000, 556)
