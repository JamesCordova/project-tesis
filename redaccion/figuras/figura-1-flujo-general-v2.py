"""Figura 1, version 2: el mismo flujo con los terminos explicados. No toca la version 1.
python figura-1-flujo-general-v2.py   (usa las funciones de estilo-ejemplo.py; necesita Google Chrome)"""
from pathlib import Path

base = Path(__file__).resolve().parent / "estilo-ejemplo.py"
exec(base.read_text(encoding="utf-8").split("# ----------------------------------------------------------------")[0])

GRIS = "#444444"
SUB = 14.5


def termino(cx, cy, t, sub, size=17):
    """Termino en negrita con su explicacion debajo, centrados en (cx, cy)."""
    n = sub.count("\n") + 1
    alto = size * 1.2 + n * SUB * 1.2
    text(cx, cy - alto / 2 + size * 0.6, t, size, weight=600)
    text(cx, cy + alto / 2 - n * SUB * 0.6, sub, SUB, fill=GRIS)


Y = 160
titulo(118, 22, "1. Obtención de los datos")
cilindro(10, Y - 48, 112, 96, "Repositorios\nabiertos")
text(66, Y + 80, "TCIA,\nniivue-images y\nOpen SciVis", 15)
o.append(f'<rect x="150" y="{Y - 98}" width="96" height="196" rx="6" fill="none" stroke="#8A8A8A" stroke-width="1.6" stroke-dasharray="5 4"/>')
for k, t in enumerate(("DICOM", "NIfTI", "RAW")):
    archivo(160, Y - 88 + k * 64, t)
arrow(f"M124,{Y} H146")
box(10, Y + 128, 112, 50, "Volúmenes\nsintéticos", "#FFF6E0", AM, 16)
arrow(f"M124,{Y + 153} H198 V{Y + 102}")

titulo(590, 22, "2. Procesamiento")
rombo(350, Y, 172, 136, "¿Archivo\ncompleto\ny legible?", 16)
arrow(f"M248,{Y} H260")
arrow(f"M350,{Y + 69} V{Y + 106}", RO)
text(362, Y + 86, "No", 16, "start", 600, RO)
box(250, Y + 110, 200, 90, "", "#FDECEA", RO)
text(350, Y + 133, "Se rechaza y se\nindica el motivo", 16, weight=600)
text(350, Y + 175, "p. ej., archivo dañado\no cortes duplicados", SUB, fill=GRIS)
arrow(f"M438,{Y} H468", VE)
text(452, Y - 16, "Sí", 16, weight=600, fill=VE)
box(472, Y - 90, 240, 180, "", "#EAF1FB")
for k, (t, s) in enumerate((("Convertir a unidades Hounsfield", "escala de densidad de los tejidos"),
                            ("Reorientar", "misma orientación para todos"),
                            ("Remuestrear", "vóxeles iguales en los tres ejes"))):
    termino(592, Y - 58 + k * 58, t, s, 15)
img("coronal_preview", 752, Y - 118, 100)
img("coronal_full", 752, Y + 10, 100)
for cy, t, s in ((Y - 68, "Preview", "vista rápida,\nvóxeles de 4 mm"), (Y + 60, "Full", "vista detallada,\nvóxeles de 1 mm")):
    text(862, cy - 20, t, 17, "start", 600)
    text(862, cy + 12, s, SUB, "start", fill=GRIS)
arrow(f"M714,{Y - 20} C735,{Y - 20} 725,{Y - 68} 748,{Y - 68}")
arrow(f"M714,{Y + 20} C735,{Y + 20} 725,{Y + 60} 748,{Y + 60}")

T = 415  # borde superior de la segunda fila
H = 276
Z = T + H / 2
arrow(f"M930,{Y - 88} H985 V{T - 4}")
arrow(f"M802,{Y + 112} V{T - 4}")
text(814, Y + 170, "NIfTI", 16, "start")

titulo(895, T - 20, "3. Renderizado")
box(700, T, 296, H, "", "#1F3864", "#1F3864")
text(848, T + 24, "Raycasting en la GPU", 19, weight=700, fill="#fff")
for k, (t, s) in enumerate((("Terminación temprana", "el rayo se detiene cuando lo que\nsigue ya no se vería"),
                            ("Salto de espacio vacío", "el rayo omite las zonas transparentes"),
                            ("Paso adaptativo", "menos muestras al mover el modelo,\nmás al detenerlo"))):
    box(712, T + 46 + k * 75, 272, 68, "", "#fff", "#fff")
    termino(848, T + 80 + k * 75, t, s)
img("render_anterior", 576, Z - 50, 100)
text(626, Z + 64, "Imagen 3D", 17)
arrow(f"M698,{Z} H680")

titulo(477, T - 20, "4. Exploración")
box(400, T, 154, H, "", "#EAF1FB")
for k, t in enumerate(("Rotar", "Ampliar", "Cortar", "Ajustar\ncontraste", "Resaltar\ntejido")):
    box(408, T + 9 + k * 52.5, 138, 47, t, size=16)
arrow(f"M574,{Z} H558")

titulo(295, T - 20, "5. Evaluación técnica", VE)
box(236, T, 146, H, "", "#EAF5EA", VE)
y = T + 10
for t in ("Datos y\nrenderizado\ncorrectos", "Fluidez (FPS)", "Similitud de\nimagen (SSIM)", "Tiempo de carga", "Compatibilidad\nentre navegadores"):
    h = (t.count("\n") + 1) * 19.2
    text(309, y + h / 2, t, 16)
    y += h + 21
arrow(f"M398,{Z} H386")

R = Z + 22
rombo(124, R, 168, 144, "¿FPS ≥ 30 y\nSSIM ≥ 0,85?", 16)
arrow(f"M234,{R} H212")
arrow(f"M124,{R - 73} V{T + 56}", VE)
text(136, T + 70, "Sí", 16, "start", 600, VE)
box(60, T, 128, 52, "Se acepta la\nhipótesis", "#EAF5EA", VE, 16, 600)
arrow(f"M124,{R + 73} V{T + H + 46} H848 V{T + H + 4}", RO)
text(136, T + H + 4, "No", 16, "start", 600, RO)
text(500, T + H + 30, "Se ajusta el paso de muestreo y se vuelve a medir", 17, fill=RO)
guardar("figura-1-flujo-general-v2", 1000, T + H + 56)
