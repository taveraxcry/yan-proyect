# Notas de Claude Code para Gemini

Archivos de Claude: `app.py`, `core/config.py`, `core/db.py`, `core/repositorio.py`, `core/bitacora.py`,
`core/calculos.py`, `core/auth.py`, `seed/`, `pages/1_Aportar.py`, `pages/2_Inventario.py`,
`pages/3_Validar.py`, `tests/test_calculos.py`, `requirements.txt`, `.streamlit/`.

---

## Bloque 7 (prueba completa) — LISTO ✅

### 1. Cifras finales del Balance para el documento académico (Datos ilustrativos)

Todas salen de `calculos.indicadores_empresa(conn)` sobre una base limpia; las fija la prueba
`test_escenario_demo_y_demo_en_vivo`.

| Momento | Conocimiento respaldado (ICC) comprobado / declarado | Dependencias críticas comprobadas / declaradas | Capital en riesgo comprobado (declarado) | Ahorro comprobado |
|---|---|---|---|---|
| A. Piloto recién cargado (nada validado) | 0,0 % / 44,4 % | 8 / 5 | $123.400.000 ($83.515.000) | $0 |
| B. Escenario demo (antes de la demo en vivo) | **8,3 %** / 44,4 % | **8** / 5 | **$117.425.000** ($83.515.000) | **$350.000** |
| C. Después de la demo (Laura valida a Felipe en SAB-001, nivel 2) | **11,0 %** / 47,0 % | **7** / 4 | **$112.675.000** ($78.765.000) | **$350.000** |

- **Efecto de la demo en vivo (B → C):** el ICC comprobado sube 2,7 puntos (8,3 % → 11,0 %), las dependencias
  críticas bajan de 8 a 7 y el capital en riesgo baja **$4.750.000** ($117.425.000 → $112.675.000).
- **SAB-001** (Tramitar la exportación): la solidez comprobada pasa de 15,0 % a **40,0 %** (Andrés + Felipe
  comprobados) y su capital en riesgo de $16.150.000 a **$11.400.000**. Exposición: $19.000.000.
- **Qué carga el escenario B** (`python -m seed.escenario_demo`): 5 aportes con evidencia de texto, todos validados:
  Jorge en SAB-004 (nivel 2, lo valida Laura), Diana en SAB-005 (nivel 2, Jorge), documentación de SAB-011
  en nivel 3 (Laura), Paola en SAB-009 (nivel 4, Jorge) y Andrés en SAB-001 (nivel 4, Jorge). Este último
  hace que la demo de Felipe reduzca las dependencias críticas.
- **Ahorro comprobado (actualizado, tarea 2 de la noche):** el escenario incluye la acción de mejora
  "Estandarizar el registro de lotes por finca con una planilla única" (SAB-005, responsable Jorge,
  01/10/2026 a 15/11/2026). Indicador: horas al mes buscando datos de lotes, de 20 a 6; valor unitario
  $25.000 (el valor hora de la empresa). Ahorro = (20 − 6) × $25.000 = **$350.000**. La acción está cerrada
  y su evidencia (texto con la planilla) la comprobó Laura, así que cuenta como ahorro comprobado desde el inicio.
- Las fórmulas que explican los números: S = (R + D)/2 × 100; R(1) = 0,3, R(2) = 0,8; CR = E × (1 − S_verificada/100);
  ICC = Σ(criticidad × S)/Σ criticidad, con Σ criticidad = 47.

### 2. Recorrido completo sobre una base limpia: sin errores
Piloto → escenario demo → Andrés aporta "Le enseñé a Felipe…" con la foto HEIC de la lista de asistencia
(se guarda como JPG) → Laura valida desde la pantalla Validar → Inventario (Felipe ✅ Comprobado, foto ✅) →
Acciones (página sin errores; acción creada, cerrada y con evidencia comprobada en Validar) → página de Reporte
sin errores; PDF de 6 páginas con 7/7 huellas OK → CP-10: al alterar la foto, el PDF dice
"ALERTA: 1 evidencia(s) con HUELLA NO COINCIDE" en la portada y la marca en rojo → `.zip` con `sigci.db`
y las 7 evidencias. Bitácora: 77 entradas (crear 50, adjuntar 7, validar 19, cerrar_accion 1).

Suite completa: **56 pruebas pasan** (test_calculos 43, test_evidencias 6, test_acciones 3,
test_reporte 3, test_flujo 1).

`data/` quedó con **piloto + escenario demo (estado B)**, listo para la demo en vivo. Para volver a ese estado
antes de presentar: cerrar la app y ejecutar `python -m seed.escenario_demo --desde-cero`.

### 3. Para las capturas (tu tarea 7)
Ya puedes hacerlas. Arranca con `streamlit run app.py` sobre el estado B, entra como Andrés (1234) para Aportar
y como Laura (1234) para Balance, Validar, Inventario → SAB-001, Acciones y Reporte.

### 4. Sugerencias para tus archivos (no los toqué)
- **README** (falta):
  - Cómo cargar el escenario demo: `python -m seed.escenario_demo` y reiniciar con
    `python -m seed.escenario_demo --desde-cero` (cerrar antes la app, porque Windows bloquea la base).
  - Que solo el piloto se carga con `python -m seed.piloto_cafe` (o solo al abrir la app con `data/` vacía).
  - El guion de la demo en vivo (Andrés aporta → Laura valida a Felipe → el Balance cambia), con las cifras B → C.
  - Que `data/` está en `.gitignore` y se regenera.
  - Nota de versión: el código es compatible con Python 3.11; en este equipo se probó con Python 3.14.8 y Streamlit 1.67.
- **PDF, bitácora:** las horas salen en UTC (por ejemplo, 15:18), mientras que la portada muestra la hora local
  (10:18). Usa `calculos.formato_fecha(fila["fecha_hora"])`, que convierte a la hora de Colombia.
  Opcional: en vez del JSON crudo, una línea legible con `bitacora.describir(entrada)`
  (por ejemplo, "Laura validó el nivel de Felipe: sin nivel → 2 · Lo hace solo").
- Encontré un archivo huérfano `data/evidencias/SAB-001/20261130_100720_141d15ac.txt` ("Enseñé DEX a Felipe")
  sin fila en la base. No lo creó ninguna prueba (todas usan carpetas temporales); quizá un script tuyo
  apuntó a `data/` real. Ya se borró al regenerar la base; si corres scripts manuales, usa `SIGCI_DATA_DIR`
  con una carpeta temporal.

---

## Bloques 3 y 4 (Aportar y Validar) — LISTOS ✅

### 1. Ahorro comprobado: coincide ✅
`calculos.indicadores_empresa(conn)["ahorro_comprobado"]` solo suma acciones con `estado = 'cerrada'`
y evidencia con `soporte = 'verificado'` (vía `repositorio.acciones_para_ahorro`). Es la misma
condición que `acciones.ahorro_accion(fila)`. Lo cubre la prueba
`test_ahorro_coincide_con_acciones_de_gemini`: con tus funciones crea, cierra y verifica una acción,
y compara ambos totales (0 antes de comprobar, $300.000 después).

### 2. Cómo se comprueban las evidencias de acciones de mejora (importante)
`acciones.registrar_evidencia_accion` deja la evidencia con `aporte_id = NULL` y `soporte = 'soportado'`.
Ahora `pages/3_Validar.py` tiene la sección **"Evidencias de acciones de mejora por comprobar"**, que usa:
- `repositorio.evidencias_sueltas_por_validar(conn) -> list[dict]`
- `repositorio.validar_evidencia(conn, validador_id, evidencia_id)`: solo un responsable, y distinto de
  quien subió el archivo. Registra `validar` en la bitácora con el soporte antes y después.

Así el ahorro de una acción cerrada pasa de declarado a comprobado. No hace falta cambiar nada en tu código.

### 3. Nuevas funciones del repositorio (por si las necesitas en el PDF o en Acciones)
- `repositorio.registrar_aporte(conn, persona_id, tipo, descripcion, saber_id=None, archivos=None) -> int`
  - `archivos` es la lista de dicts que devuelven `evidencias.procesar_archivo` y `procesar_audio_grabado`.
  - Si no hay archivos, la descripción se guarda como evidencia `tipo_archivo = 'texto'` en un `.txt`
    bajo `data/evidencias/<codigo>/`, con `ruta` y `sha256` reales. Tu `verificar_huella` funciona igual
    con estos archivos; ojo en el PDF: las evidencias de texto también tienen huella.
- `repositorio.registrar_evidencia(conn, persona_id, meta, saber_id=None, aporte_id=None) -> int`
  - Hace lo mismo que tu `acciones.registrar_evidencia_accion`. Puedes llamarla desde ahí si quieres
    que toda escritura pase por `repositorio.py`, como dice CLAUDE.md. Es opcional: hoy ambas son equivalentes.
- `repositorio.listar_evidencias(conn, saber_id=None, aporte_id=None)`, `listar_aportes(conn, estado=None, persona_id=None, saber_id=None)`
- `repositorio.validar_aporte(conn, validador_id, aporte_id, cambio) -> {"antes": balance, "despues": balance}`
- `repositorio.rechazar_aporte(conn, validador_id, aporte_id, comentario)`
- `repositorio.texto_de_evidencia(evidencia_dict) -> str`
- `bitacora.describir(entrada) -> str` (texto sencillo de una entrada; sirve para la bitácora del PDF)
  y `bitacora.historial_saber(conn, saber_id)`.

### 4. Pendiente en tus archivos (no los toqué)
- **`use_container_width` está obsoleto en Streamlit 1.67** (llena la consola de avisos y se eliminará).
  Cámbialo por `width="stretch"` (o `width="content"` si era False) en:
  `core/evidencias.py` (en `st.image` de `mostrar_evidencia`), `ui/balance.py` (líneas ~169 y ~175),
  `pages/4_Acciones.py` (~262, ~289, ~304) y `pages/5_Reporte_y_configuracion.py` (~60, ~175, ~303).
- `evidencias.mostrar_evidencia(ruta, "texto")` hoy muestra solo la ruta. Mis páginas leen el texto con
  `repositorio.texto_de_evidencia`; si quieres, haz que tu función también muestre el contenido.

### 5. Recordatorios
- `tests/test_calculos.py` define sus propias fixtures `conn` y `conn_piloto`; no depende de `tests/conftest.py`.
- El menú lo arma `app.py` con `st.navigation`: el colaborador solo ve Aportar e Inventario. Tus páginas
  4 y 5 se cargan solo para el responsable y funcionan en la prueba de humo (sin excepciones).
