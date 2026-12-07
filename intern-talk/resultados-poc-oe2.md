# Resultados de la prueba de concepto OE2 (vtk.js, Cornerstone3D, NiiVue y shader propio)

> Medido el 2026-12-05 (11:25 a 12:31) en la laptop de medición, con `tools/medicion_poc_oe2.sh`.
> Datos crudos: `backend-repo/tools/out/poc_oe2/` (un JSON por página y alternativa, con
> `runner`, GPU, versiones, marcas de carga y tiempos por fotograma). Tablas:
> `out/poc_oe2/analisis/tabla_poc.csv` (resumen) y `poc_repeticiones.csv` (por repetición).
> Registro: `out/poc_oe2.log`. Código: `volume-renderer-ts/poc/` y `tools/src/axial_tools/run_poc.py`,
> `poc_stats.py`. Insumo para la fila "rendimiento" de la Tabla 8 (comparación de alternativas, 3.1.2).

## 1. Qué se midió

- **Alternativas:** vtk.js 38.1.1, Cornerstone3D 5.27.4, NiiVue 0.69.0, y el shader propio en C0
  (sin aceleraciones) y C4 (todas), medido en la misma sesión con el visor.
- **Volúmenes:**
  - Tórax LIDC (`tcia_lidc_0001`) en preview (90×90×83) y full (360×360×332), con 5 repeticiones.
  - Abdomen con stent en full (430×430×557), con 1 repetición (probe de memoria, ver §4).
- **Perfiles:**
  - A, GPU integrada: Intel(R) Graphics (0xA7AB).
  - B, GPU dedicada: NVIDIA GeForce RTX 3050 6GB Laptop.
  - La GPU se forzó por bandera y se verificó en cada JSON (`meta.gpu.renderer`). No hubo renderer por software.
- **Navegador:** Chrome 158.0.8127.108, vía Playwright. La medición oficial del 4.1.2 usó la versión 158.0.8127.89, porque Chrome se actualizó entre medio.
- **Procedimiento:** idéntico al del 4.1.2.
  - Lienzo 1920×1080, pixelRatio 1, sin vsync.
  - 2 s de calentamiento.
  - Trayectoria determinista de 20 s de giro 360° más 10 s de acercar y alejar.
  - Sincronización con la GPU en cada fotograma.
  - Cada repetición se ejecuta en una página nueva, con el orden de las alternativas rotado.
- **Carga en frío:** contexto nuevo con caché vacía y `fetch` con `no-store`. Cubre desde la solicitud hasta el primer fotograma.
  - El shader propio usa `mode=load&warm=0`.
- **Estadística:** igual que `stats.py`.
  - Mediana y percentil 1 de FPS sobre todos los fotogramas.
  - IC 95 % por bootstrap sobre las medianas de cada repetición.
  - Es solo descriptiva: con un único bloque por condición no se aplica Friedman.
- **Resultado de la corrida:** las 136 páginas terminaron bien, sin ningún fallo de carga ni pérdida de contexto WebGL.

## 2. Resultados

FPS mediana (P1) [IC 95 %] · carga en frío, mediana en ms [IC 95 %]. n = 5 salvo el abdomen (n = 1).

### Perfil A (Intel integrada)

| Volumen / nivel | Shader propio C0 | Shader propio C4 | vtk.js | Cornerstone3D | NiiVue |
|---|---|---|---|---|---|
| Tórax preview: FPS | 42,7 (24,2) [42,0; 42,7] | 40,2 (20,8) [40,0; 40,3] | 7,0 (4,4) [6,9; 7,0] | 12,0 (10,9) [11,9; 12,0] | 45,9 (24,3) [45,7; 45,9] |
| Tórax preview: carga | 213 [189; 232] | (igual que C0) | 428 [328; 1020] | 373 [356; 986] | 250 [218; 285] |
| Tórax full: FPS | 9,3 (5,6) [9,2; 9,3] | 50,5 (30,0) [50,3; 50,5] | 6,7 (4,5) [6,7; 6,8] | 3,7 (3,5) [3,7; 3,7] | 13,7 (7,8) [13,6; 13,7] |
| Tórax full: carga | 2617 [2505; 2731] | (igual que C0) | 1860 [1846; 2280] | 2643 [2563; 7438] | 4799 [3847; 5730] |
| Abdomen full: FPS (n=1) | 8,9 (4,9) | 54,9 (35,0) | 5,5 (3,1) | 2,4 (2,1) | 8,4 (5,0) |
| Abdomen full: carga (n=1) | 4755 | (igual que C0) | 4928 | 15 876 | 24 247 |

### Perfil B (NVIDIA RTX 3050)

| Volumen / nivel | Shader propio C0 | Shader propio C4 | vtk.js | Cornerstone3D | NiiVue |
|---|---|---|---|---|---|
| Tórax preview: FPS | 138,9 (84,0) [137,0; 140,8] | 196,1 (112,4) [192,3; 204,1] | 26,8 (17,2) [26,6; 26,9] | 29,9 (23,2) [29,2; 30,2] | 147,1 (84,7) [144,9; 151,5] |
| Tórax preview: carga | 211 [189; 237] | (igual que C0) | 235 [194; 646] | 213 [176; 789] | 153 [123; 242] |
| Tórax full: FPS | 42,6 (25,5) [42,4; 42,6] | 200,0 (122,0) [200,0; 200,0] | 23,9 (16,7) [23,8; 23,9] | 12,5 (11,0) [11,9; 12,6] | 66,2 (33,6) [65,8; 66,7] |
| Tórax full: carga | 2760 [2672; 2785] | (igual que C0) | 1744 [1666; 2049] | 2041 [1837; 2291] | 2156 [1976; 2361] |
| Abdomen full: FPS (n=1) | 38,8 (20,5) | 222,2 (137,0) | 21,0 (11,7) | 7,7 (6,6) | 40,2 (25,2) |
| Abdomen full: carga (n=1) | 5210 | (igual que C0) | 3488 | 3836 | 4554 |

### Memoria

- **Descarga:** igual para todas las alternativas, porque es el mismo `.nii.gz` del backend: 0,74 MB en preview, 43,2 MB en el tórax full y 69,1 MB en el abdomen full.
- **Heap de JavaScript tras la carga** (mediana, perfil A):

  | Volumen | vtk.js | Cornerstone3D | NiiVue |
  |---|---|---|---|
  | Tórax preview | 8 MB | 18 MB | 16 MB |
  | Tórax full | 211 MB | 222 MB | 374 MB |
  | Abdomen full | 466 MB | 414 MB | 858 MB |

- **Caché de Cornerstone3D:** su volumen decodificado ocupa 1,3 MB en preview, 86 MB en el tórax full y 206 MB en el abdomen full. Es una medida distinta de los MB descargados (ver §4).

## 3. Lectura (para la Tabla 8)

1. **Tórax full, el caso realista:**
   - En los dos perfiles, el shader propio con C4 es el más rápido: 50,5 FPS en A y 200 en B.
   - Sin aceleraciones (C0) rinde 9,3 y 42,6 FPS: más que vtk.js (6,7 y 23,9) y que Cornerstone3D (3,7 y 12,5), pero menos que NiiVue (13,7 y 66,2).
   - **NiiVue sin aceleraciones supera al raycaster propio sin aceleraciones.** Lo que deja al shader propio por delante son las optimizaciones C1–C4.
2. **Preview:** NiiVue y el shader propio quedan parejos: 45,9 frente a 42,7 FPS en A, y 147 frente a 139 en B.
   - En A, C4 rinde algo menos que C0 (40,2 frente a 42,7), igual que en la medición oficial. Con un volumen tan pequeño, la sobrecarga de C4 no se compensa.
3. **vtk.js y Cornerstone3D** quedan por debajo de los 30 FPS en casi todos los casos. La excepción es Cornerstone3D en preview, perfil B, con 29,9 FPS.
   - En la Intel, ninguno de los dos llega a 15 FPS ni siquiera en preview.
   - Cornerstone3D arrastra además el costo de copiar su contexto WebGL fuera de pantalla a un lienzo 2D en cada fotograma; así es su arquitectura (ContextPool).
4. **Carga en frío:** en preview, todas las alternativas tardan entre 150 y 430 ms.
   - En el tórax full, vtk.js es la más rápida (1,7 a 1,9 s). El shader propio tarda unos 2,6–2,8 s, porque convierte el volumen a textura. NiiVue tarda 2,2 s en B y 4,8 s en A.
   - El abdomen full en la Intel muestra los casos extremos (ver §4).
5. **Conclusión que soportan los datos:** el shader propio no es la opción más rápida en todos los casos. Con C4 sí es la más rápida en volúmenes completos en las dos GPU. En tórax full es entre 7,5 y 8,4 veces más rápida que vtk.js, entre 13,6 y 16 veces más rápida que Cornerstone3D y entre 3,0 y 3,7 veces más rápida que NiiVue. NiiVue es la alternativa existente más competitiva.

## 4. Condiciones y salvedades (para declararlas en la tesis)

- **No es una comparación de imagen:**
  - Cada biblioteca usa su paso de muestreo y su sombreado por defecto, que quedan registrados en `settings` de cada JSON.
  - Funciones de transferencia:
    - vtk.js y Cornerstone3D usan el preset `CT-Bone`, con la misma tabla en las dos.
    - NiiVue usa el colormap gris con `cal_min`/`cal_max` en los umbrales de la rampa de opacidad de `CT-Bone` (−16,4 y 641,4 HU).
    - El shader propio usa el preset `hueso` de `views.json`, igual que en el 4.1.2.
- **Encuadre:**
  - La cámara de vtk.js y Cornerstone3D reproduce la del visor: vista anterior a 1,3 veces la extensión máxima, con FOV 45°.
  - NiiVue no expone distancia ni FOV. Se usó `volScaleMultiplier` 1,25 para que el tórax ocupe aproximadamente los mismos píxeles en pantalla (~925 px de alto), y la trayectoria se tradujo a azimut y escala.
  - NiiVue empezó la trayectoria en la vista posterior (azimut 0), no en la anterior como las demás. El giro es de 360°, así que recorre los mismos ángulos, pero los 10 s de acercar y alejar los hizo desde atrás. Se espera un efecto pequeño en sus FPS; no se midió.
  - Las capturas del primer fotograma de cada biblioteca (repetición 0) están en `out/poc_oe2/chrome__<perfil>/<vol>__<nivel>/capture/` y muestran que todas dibujan el volumen.
- **El harness reproduce la medición oficial** (`out/medicion_confirmatoria`, mediana de FPS). La diferencia se mantiene en ±2 %, salvo C4 en tórax preview, perfil B (−5,8 %):

  | Configuración | Perfil A, preview | Perfil A, full | Perfil B, preview | Perfil B, full |
  |---|---|---|---|---|
  | C0 | 42,7 frente a 43,1 | 9,3 frente a 9,3 | 138,9 frente a 140,8 | 42,6 frente a 42,6 |
  | C4 | 40,2 frente a 40,5 | 50,5 frente a 50,6 | 196,1 frente a 208,3 | 200,0 frente a 204,1 |

  Esto respalda que las cifras de las bibliotecas son comparables con las del 4.1.2.
- **Abdomen full (n = 1):**
  - Solo hay una repetición, así que es un sondeo de que el caso funciona, no una estimación. Las 10 ejecuciones, en los dos perfiles, fueron correctas.
  - En la Intel, las cargas de Cornerstone3D (15,9 s) y de NiiVue (24,2 s) son muy superiores a las del perfil B (3,8 y 4,6 s). Es probable que se deba a la memoria compartida de la GPU integrada: NiiVue llega a 858 MB de heap JS. Con n = 1 no se puede afirmar más.
  - Si la tesis necesita cifras del abdomen, hay que repetirlo con `--only-volume abdomen` y 5 repeticiones en el plan. Son unos 10 minutos por perfil, y `--skip-existing` conserva lo ya medido.
- **MB descargados de Cornerstone3D:**
  - Cornerstone3D descarga por su cuenta, así que el arnés no ve los bytes transferidos. Se registra su caché decodificada (`mb_cache_cornerstone`), que no es comparable con los MB descargados.
  - Lo que transfiere es el mismo `.nii.gz`: se pide por la misma ruta del proxy.
- **Versiones:**
  - Se fijaron vtk.js 38.1.1 y Cornerstone3D 5.27.4. Las más recientes (38.2.2 y 5.28.0) son del 2026-12-04 y la política `minimumReleaseAge` de pnpm las rechazó.
  - Ver `poc/README.md` (incluye el polyfill `events`, que Cornerstone3D necesita con Vite).
- **Entorno:**
  - La laptop estaba enchufada y sin uso durante la corrida.
  - Durante la medición seguían corriendo unos 14 contenedores Docker ajenos al sistema (además del backend). La C0 coincide con la oficial, así que no se observó efecto, pero conviene declararlo.
- **Navegadores:** la PoC se midió solo en Chrome. Firefox y Edge no forman parte del objetivo de esta comparación.

## 5. Reproducir

```bash
# servidores: backend :8000, visor :5199 (build con VITE_AXIAL_API_URL=http://localhost:8000), PoC :5299
cd backend-repo/tools
bash medicion_poc_oe2.sh                               # A y B; usa --skip-existing
uv run python -m axial_tools.poc_stats out/poc_oe2     # tablas en out/poc_oe2/analisis
```

Las carpetas `out/poc_oe2_humo*` son pruebas de humo previas, del mismo día, y no son la medición. Además, las cifras de NiiVue en esas carpetas se tomaron antes de fijar el encuadre y el contraste.
