# Revisión del protocolo de medición (2026-11-28)

> Revisión hecha **antes** de la medición oficial, con datos reales de corridas de
> validación (CT de TCIA y klacansky vía backend, Edge/Chrome, Intel integrada y
> RTX 3050, lienzo 1920×1080). Objetivo: que la medición no produzca un resultado
> trivial ni estadísticamente débil. James aprobó todos los cambios. Lo que hay que
> cambiar en el **texto** de la tesis está al final (y resumido en
> `pendientes-documento-tesis.md`).

## 1. La hipótesis, tal como estaba, se cumplía sin las técnicas de aceleración

H1 pedía C4 ≥ 30 FPS en *preview con la GPU integrada (perfil A)* y en *full con la
dedicada (perfil B)*. Con datos reales, **C0 —sin ninguna aceleración— ya pasaba en
esas condiciones**:

| Condición | C0 (sin aceleración) | C4 |
| --- | --- | --- |
| Tórax preview, perfil A | **42,9 FPS** ✓ | 92,6 |
| Tórax full, perfil B | **43,3 FPS** ✓ | 256 |
| Cabeza full, perfil B | **88,5 FPS** ✓ | 370 |
| **Tórax full, perfil A** | **9,3 FPS ✗** | **65,4 ✓** |
| **Cabeza full, perfil A** | **21,5 FPS ✗** | **133 ✓** |
| **Abdomen (stent) full, perfil A** | **9,0 FPS ✗** | **64,1 ✓** |

Aceptar H1 en las condiciones originales no demostraba nada sobre la contribución
central (las técnicas de aceleración).

**Decisión:** la hipótesis se evalúa en **full con la GPU integrada (perfil A)**, donde
C0 no alcanza los 30 FPS y C4 sí. C0 se reporta en la misma condición como
**contraste**. Las condiciones originales (preview/A, full/B) se reportan como
secundarias.

## 2. No se medía la calidad de imagen durante la interacción

H1 dice "≥ 30 FPS *durante la interacción* y SSIM ≥ 0,85", pero:
- los FPS de C4 se miden **mientras se mueve**, con Δs = 2;
- el SSIM de C4 se capturaba **en reposo**, con Δs = 0,5.

La imagen que el usuario ve mientras rota nunca se comparaba con la referencia. Y no
es un detalle: en el abdomen full, **SSIM de C4 en reposo = 0,963, durante la
interacción = 0,866** (apenas sobre 0,85).

**Decisión:** se captura también **C4 durante la interacción** (`C4i`, Δs = 2, la imagen
que se ve al rotar) y la hipótesis exige SSIM ≥ 0,85 **en reposo y durante la
interacción**, en todas las vistas.

## 3. La estadística inferencial estaba sobreestimada (pseudo-replicación) y el orden sesgaba

- La trayectoria de cámara es determinista: las 5 repeticiones de una condición son
  casi copias. Tratarlas como observaciones independientes en Friedman/Wilcoxon da
  p-valores "significativos" sin sentido.
- Se medían todas las repeticiones de C0, después todas las de C1, etc.: en horas de
  medición la laptop se calienta y las configuraciones medidas al final (las
  aceleradas) quedaban en desventaja.

**Decisión:**
- Cada repetición es **una carga de página nueva** y las configuraciones se
  **intercalan** (el orden rota en cada repetición).
- En las pruebas, **un valor por bloque** = mediana de las repeticiones, con bloque =
  condición experimental (volumen × nivel × navegador × perfil). Con Chrome: 3
  volúmenes × 2 niveles × 2 perfiles = 12 bloques.

## 4. Menores

- **SSIM y fondo negro.** El fondo idéntico infla un poco el SSIM de imagen completa
  (comprobado: C4 0,974 → 0,956 en la región). **Decisión:** el SSIM principal se
  calcula sobre la **región del volumen** (caja de los píxeles que no son fondo); el
  de imagen completa se informa aparte.
- **Criterio de carga trivial.** En "red local" (aquí, el mismo equipo) la carga en
  frío es 0,2 s (preview) y 2,9 s (full) contra 10 s / 30 s. Lo informativo es la red
  limitada: tórax full por Fast 4G ≈ 46 s, preview ≈ 1,7 s. **Decisión:** se agrega el
  criterio **preview por Fast 4G ≤ 10 s**; el full por Fast 4G se informa sin criterio
  (justifica el diseño con preview).
- **Clase "grande" de volumen.** La Tabla 12 espera ~6×10⁷ vóxeles y el mayor era
  4,3×10⁷. **Decisión:** el abdomen pasa a ser el **stent** (abdomen y pelvis, RAW con
  parámetros conocidos; full 430×430×557 = **1,03×10⁸ vóxeles**). Clases resultantes:
  preview ~10⁵–10⁶, cabeza/tórax full ~10⁷, abdomen full ~10⁸.

## Qué se implementó (código)

| Cambio | Dónde |
| --- | --- |
| Captura `C4i` (durante la interacción) | `volume-renderer-ts/src/bench/runner.ts` |
| Repeticiones = cargas de página, orden de configuraciones rotado | `backend-repo/tools/src/axial_tools/run_bench.py` |
| SSIM en la región del volumen (+ imagen completa) | `tools/src/axial_tools/ssim.py` |
| Bloques = condición experimental (mediana de repeticiones) | `tools/src/axial_tools/stats.py` |
| Hipótesis: full/perfil A, C0 de contraste, SSIM en reposo e interacción | `tools/src/axial_tools/stats.py` |
| Criterio de carga preview por Fast 4G | `tools/src/axial_tools/stats.py` |
| Abdomen = stent | `tools/out/plan_oficial_*.json` |

Tests: `tools/tests/test_analysis.py` cubre los bloques, la hipótesis nueva, el SSIM en
región y el criterio de Fast 4G.

## Qué cambiar en el texto de la tesis (después de medir)

1. **H1/H0:** "…alcanzando una mediana ≥ 30 FPS durante la interacción **en el nivel de
   detalle completo con la GPU integrada** y un SSIM ≥ 0,85 **tanto en reposo como
   durante la interacción**…". Mencionar que la configuración base (C0) no alcanza el
   umbral en esa condición.
2. **Tabla 13:** condición del criterio de FPS (full, perfil A); SSIM en reposo y en
   interacción; criterio de carga por Fast 4G para preview.
3. **Tabla 12:** abdomen = stent (klacansky / volvis.org); clases de tamaño obtenidas.
4. **Análisis:** bloques del Friedman = condición experimental (mediana de 5
   repeticiones), repeticiones en cargas de página independientes y orden de
   configuraciones rotado.
5. **SSIM:** calculado sobre la región del volumen.
6. Ratificar los umbrales con la asesora (la nota de la Tabla 13 ya lo prevé).
