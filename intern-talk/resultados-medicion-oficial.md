# Resultados de la medición oficial (2026-11-28)

> Corrida completa con el protocolo revisado (`revision-protocolo-medicion.md`):
> 12:23–21:10, 1 200+ páginas de medición, **sin errores**, GPU verificada en cada
> resultado. Datos: `backend-repo/tools/out/medicion_oficial/` (JSON + capturas);
> tablas: `.../analisis/*.csv` (`uv run axial-stats out/medicion_oficial`).

## Condiciones

- Laptop: Intel integrada (perfil A) y NVIDIA GeForce RTX 3050 6 GB Laptop (perfil B),
  enchufada, plan "Turbo". Lienzo fijo 1920×1080, `pixelRatio` 1, sin vsync, cada
  fotograma sincronizado con la GPU.
- Navegadores: Chrome 158.0.8127.89 (todas las configuraciones), Edge 158 y Firefox 159
  (build de Playwright) con C0 y C4.
- Volúmenes vía backend (int16 en HU): cabeza (CT_Philips como serie DICOM), tórax
  (LIDC-IDRI-0001), abdomen (stent, 1,03×10⁸ vóxeles en full). Preview 4 mm y full 1 mm.
- 5 repeticiones intercaladas (una página cada una), 10 visitas de carga por condición
  (red local y Fast 4G en Chrome), 3 vistas fijas para SSIM.

## FPS (Chrome; mediana, perfil A = Intel / perfil B = RTX 3050)

| Volumen | Nivel | C0 | C1 | C2 | C3 | **C4** | C3 Δs 1 | C3 Δs 2 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Cabeza | preview | 82 / 172 | 104 / 204 | 78 / 170 | 106 / 204 | **185 / 270** | 141 / 250 | 189 / 278 |
| Cabeza | full | 21,6 / 83 | 34 / 121 | 36 / 128 | 79 / 204 | **130 / 313** | 86 / 270 | 109 / 313 |
| Tórax | preview | 43 / 141 | 44 / 145 | 38 / 182 | 40 / 196 | **94 / 345** | 86 / 278 | 124 / 345 |
| Tórax | full | **9,3** / 43 | 10,8 / 53 | 23,5 / 104 | 35 / 143 | **65 / 256** | 44 / 200 | 61 / 256 |
| Abdomen | preview | 44 / 143 | 43 / 147 | 65 / 238 | 66 / 244 | **127 / 385** | 103 / 313 | 135 / 385 |
| Abdomen | full | **9,0** / 39 | 9,5 / 43 | 33 / 137 | 41 / 161 | **68 / 250** | 39 / 208 | 50 / 256 |

- **Criterio de FPS de la hipótesis (full, GPU integrada): se cumple con holgura**
  en los tres volúmenes y los tres navegadores (C4: 56–130 FPS), y **C0 no lo cumple**
  (9–22 FPS): la aceleración es la que decide.
- Friedman entre C0–C4 (bloque = volumen × nivel × navegador × perfil, mediana de 5
  repeticiones): significativo (12 bloques; también por perfil, 6 bloques cada uno).
  Entre navegadores también significativo (24 bloques): Firefox es ~15–20 % más lento.
- Observación: en volúmenes pequeños (preview) el salto de espacio vacío solo puede
  costar más de lo que ahorra (tórax preview: C2 38 vs C0 43 FPS en Intel).

## SSIM frente a la referencia (región del volumen, mínimo de las 3 vistas)

| Volumen | Nivel | C0 | C4 en reposo | **C4 durante la interacción (Δs 2)** | C3 Δs 1 |
| --- | --- | --- | --- | --- | --- |
| Cabeza | preview | 0,980 | 0,946 | **0,741 ✗** | 0,862 |
| Cabeza | full | 0,995 | 0,956 | **0,821 ✗** | 0,914 |
| Tórax | preview | 0,973 | 0,966 | **0,731 ✗** | 0,901 |
| Tórax | full | 0,991 | 0,969 | 0,865 ✓ | 0,937 |
| Abdomen | preview | 0,991 | 0,975 | **0,800 ✗** | 0,938 |
| Abdomen | full | 0,976 | 0,963 | 0,866 ✓ | 0,926 |

(El SSIM no depende de la GPU ni del navegador: mismas imágenes en A/B y en los tres.)

## Carga en frío (Chrome, perfil A; mediana de 9 visitas)

| Volumen | Nivel | MB | Red local | Fast 4G |
| --- | --- | --- | --- | --- |
| Cabeza | preview / full | 0,13 / 7,3 | 0,13 s / 0,67 s | 0,58 s / 8,2 s |
| Tórax | preview / full | 0,74 / 43,2 | 0,23 s / 2,70 s | 1,25 s / 45,6 s |
| Abdomen | preview / full | 1,22 / 69,1 | 0,23 s / 5,20 s | 1,76 s / 73,5 s |

Todos los criterios de carga se cumplen (red local ≤ 10 s / 30 s; preview por Fast 4G
≤ 10 s). El full por Fast 4G (8–74 s) justifica cargar primero el preview.

## Resultado de la hipótesis (tal como quedó definida)

| Criterio | Resultado |
| --- | --- |
| Mediana FPS de C4 ≥ 30 en full con la GPU integrada | **Se cumple** (56–130 FPS; C0: 9–22) |
| SSIM de C4 en reposo ≥ 0,85 en todas las vistas | **Se cumple** (≥ 0,946) |
| SSIM de C4 durante la interacción ≥ 0,85 en todas las vistas | **No se cumple** con Δs de interacción = 2: cabeza full 0,821 y todos los preview 0,73–0,80 |

**H1 no se acepta con el paso adaptativo de Δs = 2 vóxeles.** Es el hallazgo que la
revisión del protocolo buscaba hacer visible: con el criterio anterior (SSIM solo en
reposo) la hipótesis se habría aceptado sin medir la imagen que se ve al rotar.

## Lectura y decisión pendiente (James / asesora)

El barrido de Δs que ya pide la tesis (C3 con 0,5 / 1 / 2) caracteriza el compromiso.
C4 durante la interacción se renderiza igual que C3 con su Δs de interacción (mismo
shader: terminación + salto + paso), así que **C3 Δs 1 es exactamente lo que vería el
usuario con un paso de interacción de 1 vóxel**:

- SSIM 0,862–0,938 → **≥ 0,85 en las 6 condiciones**;
- FPS en full con la GPU integrada 39–86 → **≥ 30 en los 3 volúmenes** (margen menor:
  abdomen 39, tórax 44).

Opciones:

1. **Recomendada:** reportar el resultado tal cual (H1 no se acepta con Δs = 2) y, como
   resultado del análisis de compromiso, fijar **Δs de interacción = 1 vóxel**; correr
   una **medición confirmatoria** de C4 con ese valor (C4 FPS + capturas en reposo y en
   interacción, Chrome A/B, ~1,5–2 h). Elegir el parámetro mirando los datos es un ajuste
   *a posteriori*: por eso hace falta la corrida confirmatoria y decirlo en el texto.
2. Paso de interacción **por nivel de detalle** (p. ej. 1 vóxel en full, 0,5 en preview,
   donde ya sobran FPS: C3 Δs 0,5 en preview da 40–106 FPS en Intel).
3. Dejar el resultado como está (H1 rechazada) y discutirlo como limitación.

En cualquier caso, el texto debe mencionar que la imagen durante la interacción es
transitoria (al soltar, C4 vuelve a Δs 0,5 con SSIM ≥ 0,946).

## Diagnóstico adicional: ¿por qué cae el SSIM durante la interacción?

Dos causas, medidas por separado (Chrome, Intel, mismas vistas):

1. **Ruido del jitter.** El desplazamiento aleatorio por píxel del inicio del rayo (que
   evita el bandeado) es una fracción del paso: con Δs 2 es 4 veces más grande que con
   Δs 0,5 y distinto del de la referencia. Apagarlo sube el SSIM durante la interacción:
   cabeza preview 0,741 → 0,835; cabeza full 0,821 → 0,874; tórax preview 0,730 → 0,811.
2. **Paso grueso en preview.** Δs = 2 vóxeles de 4 mm son pasos de 8 mm: se saltan
   estructuras finas (cortical ósea). Por eso, aun sin jitter, el preview sigue < 0,85.

## Decisión (James, 2026-11-28): opciones B + C

- **B — paso de interacción por nivel de detalle**, como una regla única independiente
  del nivel: al interactuar, Δs = 1 vóxel **con un tope de 2 mm**. En preview (vóxel de
  4 mm) queda en 0,5 —no se degrada; el preview ya tiene FPS de sobra— y en full (1 mm)
  en 1 vóxel. Nunca menor que el paso en reposo.
- **C — sin jitter mientras se interactúa.** El jitter pasó a ser un uniform
  (`jitterScale`) para apagarlo al rotar sin recompilar el shader; en reposo sigue
  activo (mismo protocolo que la referencia y el resto de las configuraciones).

Implementación: `volume-renderer-ts/src/renderer/configs.ts` (C4 nuevo:
`interactiveStepVoxels: 1`, `interactiveMaxStepMm: 2`, `interactiveJitter: false`; el C4
medido en la corrida oficial queda como `C4v1`), `App.ts` (`#currentStep`,
`#currentJitterScale`), `VolumeRenderer.ts` (uniform `jitterScale`). Las capturas
"durante la interacción" registran el Δs realmente usado (`C4i@0.5` en preview,
`C4i@1` en full).

**Solo cambia C4 al interactuar**: C0–C3, la referencia y C4 en reposo son idénticos, así
que todo lo demás de la corrida oficial sigue valiendo.

### Corrida confirmatoria

Mismas condiciones que la oficial (Chrome 158, perfiles A y B, 1920×1080, 5 repeticiones
intercaladas, capturas en las 3 vistas), con **C0 repetido en la misma sesión** como
contraste. Script: `backend-repo/tools/medicion_confirmatoria.sh`; datos:
`tools/out/medicion_confirmatoria/`.

Para el texto de la tesis el orden honesto es: (1) resultado con Δs de interacción = 2
(H1 no se acepta), (2) diagnóstico y barrido de Δs, (3) elección del nuevo paso de
interacción, (4) corrida confirmatoria. Elegir el parámetro después de ver los datos es
un ajuste *a posteriori*; la corrida confirmatoria es la que lo valida.

### Resultado de la corrida confirmatoria (2026-11-28, 21:21–22:33, sin errores)

Chrome 158, C0 y C4 revisado, 5 repeticiones intercaladas; perfil A = Intel, B = RTX 3050.

| Volumen | Nivel | C0 A | **C4 A** (IC 95 %) | p1 C4 A | C0 B | C4 B | SSIM C4 reposo | **SSIM C4 interacción** (Δs usado) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Cabeza | preview | 82,0 | 106,4 (106,4–107,5) | 52,9 | 169,5 | 208,3 | 0,946 | **0,965** (0,5) |
| Cabeza | full | **21,6** | **106,4** (105,3–106,4) | 64,9 | 80,6 | 256,4 | 0,956 | **0,926** (1) |
| Tórax | preview | 43,1 | 40,5 (40,3–40,7) | 21,0 | 140,8 | 208,3 | 0,966 | **0,969** (0,5) |
| Tórax | full | **9,3** | **50,8** (50,5–50,8) | 30,2 | 42,6 | 204,1 | 0,969 | **0,947** (1) |
| Abdomen | preview | 44,6 | 66,2 (65,8–66,7) | 42,2 | 142,9 | 250,0 | 0,975 | **0,980** (0,5) |
| Abdomen | full | **9,0** | **56,2** (55,9–56,5) | 35,3 | 38,9 | 227,3 | 0,963 | **0,917** (1) |

**Criterios de la hipótesis: todos se cumplen.**

- FPS de C4 en full con la GPU integrada: **50,8–106,4** (≥ 30); C0 en la misma condición:
  **9,0–21,6** (< 30): la aceleración sigue siendo la que decide.
- SSIM de C4 en reposo ≥ 0,946 y **durante la interacción 0,917–0,980** (≥ 0,85) en todas
  las vistas, niveles y perfiles.

Costo del cambio: menos FPS al interactuar que con Δs 2 (full/A: cabeza 130 → 106, tórax
65 → 51, abdomen 68 → 56), a cambio de que la imagen al rotar pase de 0,82–0,87 a
0,92–0,95 de SSIM. En preview el paso de interacción quedó en 0,5 (sin degradar), por eso
sus FPS al rotar bajan respecto de la corrida oficial (tórax preview A: 40,5 FPS, igual que
C0; sigue ≥ 30 pero en ese volumen chico la aceleración no aporta).

Notas para el análisis: en la corrida confirmatoria solo hay C0 y C4, así que el Friedman
entre C0–C4 no aplica (queda el de la corrida oficial, que es el que compara las 5
configuraciones). C0 se repitió para tener el contraste en la misma sesión: coincide con
la corrida oficial (diferencia máxima 2,4 %, cabeza full en perfil B; en perfil A ≤ 1 %),
lo que además indica que las mediciones son estables entre sesiones.

**Conclusión:** con el paso de interacción revisado (1 vóxel con tope de 2 mm, sin jitter
al rotar), H1 se acepta. En la tesis presentar en este orden: corrida oficial (H1 no se
acepta con Δs 2) → diagnóstico (jitter + paso en mm) → decisión B + C → corrida
confirmatoria (H1 se acepta).
