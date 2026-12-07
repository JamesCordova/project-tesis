# Checklist de casos manuales: CP-M01..CP-M05 y CP-R04

> Preparado el 2026-12-05 en la laptop de medición. Los ejecuta James **a mano en el
> Firefox estable** (no Playwright). Para la compatibilidad entre navegadores (Tabla 13 del
> plan: CP-M01..M05 en Chrome, Firefox y Edge) se repite la misma tabla por navegador.
> Capturas en `backend-repo/tools/out/cp_manual/` (carpeta nueva; no tocar las demás de `out/`).

## 1. Levantar el sistema

1. **Backend** (Docker Desktop abierto):
   ```bash
   cd backend-repo && docker compose up -d
   curl http://localhost:8000/health        # {"status":"ok"}
   ```
   Los estudios ya están cargados (`tools/out/studies.json`); usuario de medición en
   `tools/out/backend_user.json`.
2. **Frontend**: build de producción servido en `:5199` (mismo que la medición; el origen
   `http://localhost:5199` está permitido en CORS):
   ```bash
   cd volume-renderer-ts
   VITE_AXIAL_API_URL=http://localhost:8000 pnpm build
   npx vite preview --port 5199 --strictPort
   ```
   **Ojo:** `volume-renderer-ts/.env.local` apunta a `http://localhost:8090` (la `api-repo`
   antigua). Con `pnpm dev` sin la variable de arriba la UI **no** llega al backend actual.
   O se exporta `VITE_AXIAL_API_URL=http://localhost:8000`, o se corrige `.env.local`
   (decisión de James; no se tocó).
3. Abrir `http://localhost:5199/` en Firefox, iniciar sesión (panel "Cuenta", arriba a la
   izquierda) y anotar la versión (`about:support`) y la GPU (`about:support` > Gráficos >
   WebGL 2 Driver Renderer).

## 2. Dónde está cada control (verificado en el código el 2026-12-05)

| Función | Control | Ubicación |
|---|---|---|
| Cargar estudio | Clic en la tarjeta del estudio | Panel "Biblioteca de estudios" (React, izquierda) |
| Preview / full | Botones `preview` / `full` | Cabecera de la Biblioteca (se elige **antes** de hacer clic en el estudio) |
| Rotar / ampliar | Arrastrar con el botón izquierdo / rueda | Lienzo (OrbitControls) |
| Recorte X, Y, Z | `Min X` … `Max Z` (de -1 a 1, coordenadas del mundo) | Panel lil-gui (abajo a la derecha, cerrado al inicio) > **Clipping planes** |
| Contraste | `Palette Min` / `Palette Max` (0 a 1 = -1024 a 3071 HU) | lil-gui > **Palette** |
| Función de transferencia | `Preset de FT` (hueso, piel, tejido blando, …) | lil-gui > **Aceleracion y FT (tesis)** |

Ejes del mundo del visor: +X = izquierda del paciente, +Y = superior, +Z = anterior.

## 3. Casos CP-M (Tabla 11)

Volumen sugerido: **Tórax LIDC** (`tcia_lidc_0001`, 360×360×332 en full). Para CP-M05 se
usan los dos niveles.

| Caso | Pasos exactos | Resultado esperado | Resultado obtenido | Navegador y versión | Fecha | Captura |
|---|---|---|---|---|---|---|
| CP-M01 | 1) Biblioteca: elegir `preview`. 2) Clic en "tcia_lidc_0001". 3) Esperar a que la tarjeta deje de decir "…". | El volumen aparece sin errores (consola del navegador sin errores rojos: F12 > Consola). | | | | `cp_m01_<nav>.png` |
| CP-M02 | 1) Con el volumen cargado, arrastrar para girar ~360° en horizontal y ~90° en vertical. 2) Rueda: acercar al máximo razonable y alejar. | Respuesta continua, sin congelamientos ni errores; durante el giro se ve la imagen de interacción (C4) y al soltar vuelve a la de reposo. | | | | `cp_m02_<nav>.png` |
| CP-M03 | lil-gui > Clipping planes: 1) `Max Z` = 0 (corta la mitad anterior). 2) Restaurar `Max Z` = 1; `Min X` = 0 (corta la mitad derecha del paciente). 3) Restaurar; `Max Y` = 0 (corta la mitad superior). | En cada paso el volumen se corta en el plano y la mitad indicados (anterior / derecha del paciente / superior). | | | | `cp_m03_z.png`, `_x.png`, `_y.png` |
| CP-M04 | 1) Preset de FT = `hueso`, luego `piel`, luego `tejido_blando`. 2) Con `hueso`: `Palette Min` = 0,30 y `Palette Max` = 0,45; luego volver a 0 / 1. | La imagen cambia según el preset y el rango fijado (con el rango estrecho se ve solo el hueso, con más contraste). | | | | `cp_m04_<preset>.png` |
| CP-M05 | 1) Biblioteca: `full`. 2) Clic en "tcia_lidc_0001". 3) Volver a `preview` y cargar otra vez. | Se carga el nivel pedido: la tarjeta seleccionada muestra `full` / `preview` y el full se ve claramente más nítido. (Opcional: F12 > Red, la petición `…/volumen?detail_level=full`.) | | | | `cp_m05_full.png`, `_preview.png` |

### 3.1 Ejecución automatizada (2026-12-06)

```bash
cd backend-repo/tools     # backend :8000 y visor :5199 levantados
uv run python -m axial_tools.cp_m --out out/cp_manual/cp_m_<fecha>
```

El script maneja los controles reales de la interfaz. Los 5 casos pasan en Chrome 158, Edge 158 y
Firefox 159 (el de Playwright, no el estable), con la GPU integrada. Capturas, `resultados.json` y
`resumen_<navegador>.png` en `out/cp_manual/cp_m_2026-12-06_corregido/`. **James dio el visto bueno a
las capturas CP-M (las de `cp_m_2026-12-06/`, previas a la corrección) y a CP-R04 el 2026-12-06.**

- CP-M02 se hace en full: en preview (4 mm) el tope de 2 mm deja el mismo paso al interactuar.
- **Defecto encontrado y corregido el 2026-12-06:** si se abre un estudio antes de que termine la demo inicial
  (humo), el `.then` de `loadSample` en `App.ts` apagaba la función de transferencia del estudio y los
  presets no hacían nada. Se ve en `cp_m_ensayo3` y `cp_m_ensayo4`. El modo bench no carga la demo,
  así que las mediciones no se ven afectadas. Los 5 casos pasan
  sin esperar a la demo y también con ella en pantalla (`--esperar-demo`, `…_corregido_con_demo/`).
- Consentimiento y SUS quedan ocultos en el panel; se muestran con `VITE_AXIAL_ENCUESTA=1`.
- Selector "Resaltar tejido" (hueso, tejido blando, pulmón, piel) agregado abajo al centro; CP-M04 lo usa.
  Los 5 casos pasan en los tres navegadores (`out/cp_manual/cp_m_2026-12-06_selector/`, las más recientes).
- Las rayas detrás del cuerpo en full son la camilla del tomógrafo (unos 400 UH), no un error.

## 4. CP-R04: comparación cualitativa con NiiVue

Objetivo (Tabla 11): mismo volumen, **igual vista, plano de recorte y rango de contraste**;
se espera coincidencia visual de estructuras, orientación y plano de recorte. No es una
comparación de sombreado: NiiVue usa otro modelo de iluminación (por eso el SSIM del 4.1.2 usa
como referencia el propio renderizador y no un visor externo).

### 4.1 Capturas reproducibles (2026-12-06, Chrome 158, perfil B)

```bash
cd backend-repo/tools     # backend :8000, visor :5199 y PoC :5299 levantados (poc/README.md)
uv run python -m axial_tools.cp_r04 --out out/cp_manual/cp_r04_<fecha>
```

Hace las capturas sobre el mismo `.nii.gz` que sirve el backend:
- **Visor propio:** `?bench=1&mode=capture&configs=REF&views=bench/views_cp_r04.json`.
- **NiiVue:** la página de la PoC con `&probe=1&shot=1&az=180&clip=0,180,0`.

Las imágenes válidas están en `out/cp_manual/cp_r04_2026-12-06/capture/`.

> **Corrección (2026-12-06):** no usar las capturas de NiiVue del 2026-12-05 (`cp_manual/cp_r04/`
> y `cp_r04_exploracion/`). Con azimut 0 NiiVue mira desde atrás, y el plano `0,0,0` quita la
> mitad posterior, así que no mostraban la misma vista ni el mismo corte que el visor.

| Visor | Volumen / nivel | Vista | Recorte | Contraste | Captura |
|---|---|---|---|---|---|
| Axial (este trabajo) | Tórax LIDC full (360×360×332) | Anterior, cámara a 2,6 en +Z, FOV 45 | Mitad anterior quitada (`clip.max z = 0,5`) | Ventana [-16,4; 641,4] HU (`window` 0,246–0,407), preset `hueso` | `cp_r04__REF@0.25.png` (y `cp_r04_sin_recorte__…`) |
| NiiVue 0.69.0 | El mismo `.nii.gz` | Anterior (azimut 180, elevación 0) | Mitad anterior quitada (`setClipPlane([0, 180, 0])`) | `cal_min`/`cal_max` −16,4 / 641,4 HU, colormap gris | `niivue_clip_0_180_0.png` |

**Resultado: coinciden estructuras, orientación y plano de recorte** (confirmado por
James el 2026-12-06). En las dos capturas:
- Se ven la columna, las costillas posteriores, las escápulas y los dos riñones.
- La aorta descendente y el bazo quedan a la derecha de la imagen (izquierda del paciente).
- El plano corta a la misma altura el cayado aórtico y la aurícula izquierda.

Lo que **no** coincide, y es esperable:
- **Apariencia:** NiiVue con colormap gris muestra también tejidos blandos (el hígado, por
  ejemplo); el preset `hueso` del visor tiene otra rampa de opacidad y otro color.
- **Encuadre:** NiiVue usa un lienzo de 1920×1080 y el visor una captura de 1024×1024; la
  proyección también difiere.
