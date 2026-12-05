# Traspaso a la laptop: implementación pendiente (2026-12-05)

> **Para el agente que trabaja en la laptop** (la de la RTX 3050, donde están los
> datos de la medición). Este documento dice qué falta **implementar** y cómo
> hacerlo. La **redacción de la tesis NO es parte de este trabajo**: se hace en
> otra máquina. Lee primero las secciones 0 y 1; el resto es por tarea.
>
> Fuentes de verdad que debes leer antes de tocar nada (todas en `intern-talk/`):
> `plan-implementacion.md` (especificación original), `estado-implementacion.md`,
> `resultados-medicion-oficial.md`, `revision-protocolo-medicion.md`,
> `pendientes-documento-tesis.md`. Si este documento y el código discrepan, gana
> el código; avisa de la discrepancia.

## 0. Reglas de trabajo

- **No editar** el plan de tesis (`Cordova Sellerico James Plan Tesis ... .md`).
- **No commitear ni hacer push** sin que James lo pida. Deja los cambios listos y
  di qué commits propones.
- **No tocar** `backend-repo/tools/out/` salvo para **agregar** carpetas nuevas
  (por ejemplo `out/poc_oe2/`). Ahí están los únicos datos de la medición oficial
  y no están en git. Nada de `rm`, `--force`, ni re-correr `medicion_oficial.sh`
  sin `--skip-existing` (sobrescribiría datos).
- **No inventar números.** Si una medición falla o un test no pasa, se reporta tal
  cual, con la causa. Un fallo bien documentado sirve a la tesis.
- Pregunta a James antes de: agregar dependencias al monolito, cambiar el
  comportamiento ya medido de C0–C4 o de la referencia, o cambiar el protocolo de
  medición.
- Windows + Git Bash/PowerShell. Para git en este equipo puede hacer falta
  `git -c safe.directory=*` (aviso de "dubious ownership").

## 1. Estado verificado (qué ya existe; no lo rehagas)

- Todo el código está en el remoto y sin cambios locales pendientes. Rama de
  trabajo: `feat/validacion-datos-reales` (raíz, `backend-repo`, `volume-renderer-ts`).
- Shader con técnicas de aceleración C0–C4 + REF, cargador, arnés de medición
  (`volume-renderer-ts/src/bench/`: `runner.ts`, `frameStats.ts`, `timeline.ts`,
  `trajectory.ts`, `types.ts`), runner Playwright y análisis
  (`backend-repo/tools/src/axial_tools/`: `run_bench.py`, `ssim.py`, `stats.py`,
  `validate.py`, `phantoms.py`, `reference.py`, `datasets.py`, `upload.py`).
- Medición oficial y confirmatoria completas (28-nov): `out/medicion_oficial`
  (1176 JSON, 612 PNG, 9 CSV) y `out/medicion_confirmatoria`. **H1 se acepta** con
  el paso de interacción revisado. Detalle en `resultados-medicion-oficial.md`.
- Frontend con UI de React (`volume-renderer-ts/src/ui/`): cuenta, biblioteca,
  subida DICOM/RAW/NIfTI, apariencia. Backend monolito (`backend-repo`) con
  validaciones de subida y advertencias (verificar en `backend-repo/README.md`,
  tabla de validaciones, qué cubre ya).
- Tests de `backend-repo/tools`: 31 pasan (`uv run pytest`).
- `volume-renderer-ts` tiene 4 archivos sin versionar (`Dockerfile`,
  `docker-compose.yml`, `nginx.conf`, `.dockerignore`). Pregunta a James si se
  versionan; no los borres.

## 2. Alcance: tareas, en orden recomendado

### T0. Pre-vuelo (obligatoria, antes de lo demás)

1. **Respaldo**: comprimir `backend-repo/tools/out` (≈ 600 MB; incluye `validacion`,
   `humo_stent`, `phantoms`, `results_e2e`) y pedir a James que lo guarde fuera de
   esta máquina. Confirmar el respaldo antes de seguir.
2. `git pull` en la raíz y en los submódulos de trabajo; `git submodule status`.
3. Verificar entorno: `uv sync --extra dev` en `backend-repo/tools`,
   `uv run pytest` (esperado: 31 pasan), `pnpm install` + `pnpm build` en
   `volume-renderer-ts`, backend en Docker arriba (`/health`), y
   `out/studies.json` con los tres estudios (cabeza, tórax, abdomen=stent).
4. Anotar versiones: Chrome 158.0.8127.89, Edge 158, Firefox build de Playwright
   159.0, GPUs (Intel integrada = perfil A; RTX 3050 6 GB = perfil B).

### T1. Prueba de concepto de OE2 (la tarea principal)

**Para qué:** la sección 3.1.2 de la tesis compara cuatro alternativas
(shader propio sobre Three.js, **vtk.js**, **Cornerstone3D**, **NiiVue**) y dice
que el criterio "rendimiento (FPS y tiempo de carga)" "se mide en la prueba de
concepto" (Tabla 8). Hoy esa fila no tiene datos.

**Especificación (tomada del plan de tesis, 3.1.2, y de `plan-implementacion.md` H):**

- Carpeta `volume-renderer-ts/poc/` con **tres páginas mínimas**: vtk.js,
  Cornerstone3D (`@cornerstonejs/nifti-volume-loader`) y NiiVue. Las tres cargan
  **el mismo `.nii.gz`** (preview 4 mm y full 1 mm) que sirve el backend.
- **Versiones exactas** en `package.json` (sin `^` ni `~`) y registrar la fecha de
  consulta; la tesis exige fecharlas.
- **Mismo procedimiento que el 4.1.2:** lienzo fijo 1920×1080, `pixelRatio` 1,
  fondo sólido, vsync desactivado, GPU forzada por perfil y verificada en cada
  resultado con `UNMASKED_RENDERER_WEBGL`, calentamiento de 2 s, trayectoria de
  cámara determinista (360° en 20 s y acercar/alejar en 10 s), `dt` de cada
  fotograma, sincronización con la GPU en cada fotograma (lectura de 1 píxel;
  sin eso Chromium encola y los FPS salen falsos o hay TDR), carga en frío
  (`cache: 'no-store'` + página nueva).
- **Condición mínima exigida por la tesis:** perfil A (Intel) + Chrome,
  5 repeticiones por condición, preview y full. **Recomendado, si el tiempo lo
  permite:** perfil B también.
- Reutiliza el arnés: extrae `frameStats`, `trajectory` y `timeline` a un módulo
  sin dependencias de `App.ts`/Three.js, para que las tres páginas lo importen. No
  cambies su comportamiento (los datos oficiales dependen de él). Cada biblioteca
  necesita un pequeño adaptador "ángulo/zoom en función del tiempo → cámara de esa
  biblioteca" y otro "esperar a la GPU" (leer 1 píxel del contexto).
- **Volúmenes:** mínimo **tórax LIDC (preview y full)**. Si una biblioteca no
  puede con el full del abdomen/stent (1,03×10⁸ vóxeles), **mide y registra el
  fallo con su causa** (memoria, límite de textura, etc.): es un dato válido para
  la comparación, no un error a esconder.
- **FT/preset:** no hace falta una función de transferencia idéntica; anota qué
  preset usó cada biblioteca. Dilo en el resultado: el sombreado de cada una
  difiere y esto es una comparación de rendimiento, no de imagen.
- **Línea de comparación propia:** mide también el shader propio en la misma
  sesión, con **C0 y C4** y el mismo lienzo, para que la comparación sea justa
  (no reutilices números de otra sesión sin decirlo; si los reutilizas, indica de
  qué corrida salen y que C0 coincidió con ≤ 2,4 % entre sesiones).
- Salida: JSON por corrida en `backend-repo/tools/out/poc_oe2/` y un
  `intern-talk/resultados-poc-oe2.md` con una tabla (biblioteca × nivel × perfil:
  mediana de FPS, percentil 1, carga en frío, MB, éxito/fallo y causa) y las
  versiones/fechas. Estadística: mediana e IC 95 % por bootstrap; no hace falta
  Friedman con 4 alternativas y un solo bloque, no lo fuerces.
- Extiende `run_bench.py` (o un runner hermano) con un plan JSON para la PoC, en
  vez de duplicar la lógica de Playwright. Lee antes cómo está hecho.

**Terminado cuando:** las 3 páginas cargan el volumen y se rotan; hay JSON de 5
repeticiones por condición mínima, con la GPU verificada; existe
`resultados-poc-oe2.md`; y el arnés compartido no alteró nada de C0–C4 (el
`pnpm build` y los tests siguen pasando, y una repetición corta de C0/C4 da lo
mismo que antes).

### T2. CP-F como tests del monolito

**Para qué:** `tools/README.md` marca "Pendiente (E)": convertir los CP-F en tests
que corran la canalización **real** del backend sobre los fantasmas.

- Crear `backend-repo/tests/validation/test_cp_f01.py … test_cp_f10.py` (uno por
  caso de la Tabla 11 del plan de tesis) o agrupados con parametrización; **antes
  de decidir, pregunta a James** qué prefiere.
- Los fantasmas vienen de `axial_tools.phantoms` y las lecturas independientes de
  `axial_tools.reference` (nibabel/pydicom/numpy; **nunca SimpleITK** como
  referencia). `tools` es un proyecto `uv` aparte: no agregues sus dependencias al
  monolito sin preguntar; alternativa: generar los fantasmas en un `conftest` o
  leer los de `tools/out/phantoms` si existen, y saltar el test con un motivo claro
  si no están.
- Casos y expectativa (Tabla 11): F01 NIfTI válido = nibabel; F02 NIfTI dañado →
  rechazo con causa; F03 `scl_slope/scl_inter` → HU = referencia; F04 serie DICOM
  = SimpleITK en dims/espaciado/orientación; F05 corte faltante o espaciado no
  uniforme → **remuestreo + advertencia registrada y consultable** (decisión ya
  tomada, no rechazo); cortes duplicados y mezcla de series sí se rechazan; F06 serie
  coronal real (CPTAC-AML) → grilla canónica; F07 RAW correcto = referencia; F08 RAW
  con tamaño que no cuadra → rechazo; F09 byte order incorrecto → **advertencia de
  rango sospechoso, no rechazo**; F10 marcadores asimétricos en las posiciones
  esperadas (RAS) tras la conversión.
- Convención de orientación: +X izquierda del paciente, +Y superior, +Z anterior.
  Formato de salida: int16 en HU para CT, float32 normalizado para RAW sin
  unidades; el campo `value_kind` lo dice.
- Si un test revela un bug real del backend: **repórtalo primero**; corrige solo si
  la causa es clara y acotada, y deja un test que lo cubra (así se encontraron los
  dos bugs ya corregidos: orden de cortes y orientación).

**Terminado cuando:** `pytest tests/validation` corre y cada CP-F pasa o está
marcado con un fallo documentado; resultados anotados en `estado-implementacion.md`.

### T3. Apoyo a los casos manuales (CP-M01..M05 y CP-R04)

Los hace **James a mano en el Firefox estable** (no Playwright). Tu parte:

- Deja listo un `intern-talk/checklist-casos-manuales.md` con una tabla (caso,
  pasos exactos, resultado esperado, resultado obtenido, navegador, fecha, captura)
  y las instrucciones para levantar el frontend y el backend.
- CP-R04 compara con NiiVue o 3D Slicer el mismo volumen, **igual vista, plano de
  recorte y rango de contraste**; prepara la vista fija (parámetros) para que
  ambas capturas sean reproducibles y define dónde guardar las capturas
  (`out/cp_manual/`).
- Verifica antes que cada función a probar exista y funcione en la UI de React
  (cargar, rotar/zoom, recorte X/Y/Z, contraste y FT, preview/full). Lo que falte
  o falle, repórtalo antes de que James pruebe.

### T4. Mantenimiento menor

- Actualizar los documentos desfasados: `estado-implementacion.md` ("Pendiente
  explícito: ninguno" en `api-repo`/`worker-repo` y arquitectura monolito vs. 3
  repos) y el README de `volume-renderer-ts` ("no verificado: Firefox y Chrome").
  Deja claro cuál es la arquitectura final (monolito `backend-repo`).
- Revisar si `main` local de `volume-renderer-ts` debe avanzar (hoy apunta a
  `f8fa12f`, ancestro de la rama de trabajo; no hay nada perdido). Solo informar.

## 3. Fuera de alcance (no lo hagas)

- **Usabilidad (OE5):** modo participante/facilitador, USEQ, ficha, exportación,
  sesión piloto. James decidió posponerlo; SUS y USEQ irán en Google Forms.
- Redacción de la tesis y edición del plan de tesis.
- HTTPS/Caddy, VM de Oracle, CI/CD de despliegue, backups, WebGPU, segmentación.
- Cambiar umbrales, configuraciones C0–C4 o la referencia.
- Repetir la medición oficial o la confirmatoria.

## 4. Cómo reportar de vuelta

Al terminar cada tarea, deja en `intern-talk/` un resumen corto (qué se hizo, qué
se verificó **realmente** y cómo, qué falló o quedó dudoso, archivos tocados,
commits propuestos). Estos archivos alimentan la redacción del 3.1.2 (PoC) y del
4.1.1 (CP-F, CP-R) en la otra máquina, así que incluye tablas listas para citar y
las versiones, fechas y condiciones exactas de cada medición.

## 5. Preguntas abiertas para James (resuélvelas al empezar)

1. ¿Qué volumen(es) usa la PoC además del tórax LIDC? ¿Perfil B también?
2. ¿Tests de CP-F en un archivo por caso o parametrizados? ¿Dependencia de
   `axial_tools` desde el monolito, o fantasmas generados dentro de los tests?
3. ¿Se versionan los 4 archivos Docker de `volume-renderer-ts`?
4. ¿NIfTI 4D: se mantiene "primer volumen con advertencia" o se rechaza?
