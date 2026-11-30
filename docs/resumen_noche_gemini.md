# Resumen de trabajo autónomo — Gemini

Fecha: 30 de noviembre de 2026  
Trabajo ejecutado en paralelo con Claude Code sin modificar ninguno de sus archivos ni usar `git` ni tocar `data/`.

---

## Resumen por tarea

### Tarea 1 — PDF (hora Colombia, bitácora legible y limpieza)
- En `core/reporte_pdf.py`, todas las marcas de tiempo de la bitácora ahora usan `calculos.formato_fecha(ent["fecha_hora"])` (hora de Colombia, `dd/mm/YYYY HH:MM`), igual que la portada.
- El detalle de cada entrada de la bitácora usa `bitacora.describir(ent)` en lugar del JSON crudo.
- En `pages/5_Reporte_y_configuracion.py`, la pestaña **Bitácora** también usa `calculos.formato_fecha` y `bitacora.describir`.
- Verificado que `data/` ya no contenía el `.txt` huérfano (eliminado por Claude Code al regenerar el escenario); todos los scripts de verificación de Gemini se ejecutaron usando `SIGCI_DATA_DIR` apuntando a carpetas temporales.

### Tarea 2 — Análisis por componente del capital intelectual
- Creado `core/analisis.py` (funciones puras `resumen_por_componente(evaluaciones)` y atajo `analisis_componentes(conn)`) que calculan para `humano`, `estructural` y `relacional`: número de saberes, ICC declarado, ICC verificado, dependencias críticas declaradas y verificadas, capital en riesgo y exposición total.
- Creado `tests/test_analisis.py` (3 pruebas unitarias y de coherencia contra el balance del piloto).
- Integrado en `ui/balance.py` con la sección **Capital intelectual por componente** (gráfica Plotly de barras agrupadas de ICC declarado vs. verificado + tabla resumen por componente).

### Tarea 3 — PDF mejorado
- `core/reporte_pdf.py` ahora incluye:
  - **Índice ("Contenido del reporte")** en la portada con las 7 secciones numeradas.
  - **Sección 2: Capital intelectual por componente** con la tabla de `core/analisis.py`.
  - **Sección 3: Gráfica de capital en riesgo por saber**, dibujada nativamente con `fpdf2` (rectángulos coloreados según semáforo de riesgo verificado, sin dependencias externas).
- Actualizado `tests/test_reporte.py` verificando el índice, la sección de componentes, la gráfica y las descripciones legibles de la bitácora en el texto decodificado del PDF.

### Tarea 4 — Página `pages/6_Ayuda.py`
- Creada `pages/6_Ayuda.py`, visible para todos los roles (colaboradores y responsables), con:
  1. Qué es SIGCI.
  2. Escalas de dominio (0–4) y documentación (0–3) leídas de `core/config.py`.
  3. Niveles de soporte (declarado, soportado, verificado) y regla de no autovalidación.
  4. Fórmulas y ejemplo numérico paso a paso con `SAB-001` (*Datos ilustrativos*).
  5. Qué significa cada indicador del Balance.
  6. Glosario corto.

### Tarea 5 — Pruebas de interfaz con `streamlit.testing.v1.AppTest`
- Creado `tests/test_interfaz_gemini.py` con 5 pruebas sobre carpeta temporal:
  - `pages/6_Ayuda.py` visible para colaborador y responsable.
  - `ui/balance.py` renderiza las 4 tarjetas `st.metric` y componentes sin errores.
  - Colaborador bloqueado en `pages/4_Acciones.py` y `pages/5_Reporte_y_configuracion.py`.
  - `pages/5_Reporte_y_configuracion.py` genera PDF (`%PDF-`) y copia `.zip` desde los botones.
  - `pages/4_Acciones.py` crea una acción mediante el formulario y la cierra cambiando estado y guardando `valor_despues`.

### Tarea 6 — Pulido de páginas
- `pages/4_Acciones.py` y `pages/5_Reporte_y_configuracion.py` ahora usan `auth.conexion()`, `auth.requerir_sesion("responsable")`, `auth.avisar()` / `auth.mostrar_aviso()` y `auth.mostrar_error_inesperado(exc)` para evitar cualquier traceback visible al usuario.
- Agregada validación de fechas (`fecha_fin >= fecha_inicio`) y descripción obligatoria en `pages/4_Acciones.py`.
- En `core/evidencias.py`, `mostrar_evidencia` protege `st.image` contra archivos corruptos y muestra el contenido de evidencias `tipo_archivo == "texto"`.

### Tarea 7 — Documento académico profundizado (`docs/documento_academico.md`)
- Profundizado el marco teórico citando en formato APA las 12 referencias indicadas (Brooking 1996; Bueno, Salmador y Merino 2008; Camisón, Palacios y Devece 2000; Cosa, Pedro y Urban 2024; Dumay, Guthrie y Rooney 2020; Edvinsson y Malone 1997; Ferreira, Fernandes y Veiga 2021; Giampaoli et al. 2024; Grupo Intellectus 2011; Na-Nan et al. 2021; Pulic 1998; Sveiby 1997), sin inventar referencias ni datos.
- Agregadas las secciones de **Análisis por componente (7.4)**, **Discusión (9)**, **Conclusiones (10.1)** y **Referencias (11)**.
- Actualizadas las cifras finales incluyendo la acción de mejora cerrada y comprobada del escenario demo (`SAB-005`, ahorro comprobado **\$350.000**), además de actualizar `README.md` y `docs/guion_sustentacion.md`.
- Conservados todos los marcadores: `[UNIVERSIDAD]`, `[PROGRAMA]`, `[DOCENTE]`, `[FECHA]` y `[CAPTURA: Balance]`, `[CAPTURA: Aportar]`, `[CAPTURA: Hoja de vida]`, `[CAPTURA: Validar]`, `[CAPTURA: Reporte PDF]`.

### Tarea 8 — Versión Word (`docs/documento_academico.docx`)
- Instalado `python-docx` exclusivamente en `.venv` (sin editar `requirements.txt`).
- Generado `docs/documento_academico.docx` (51,9 KB) con portada, estilos con paleta SIGCI (`#008080`, `#0A2540`), tablas formateadas, fórmulas legibles, pie de página *Datos ilustrativos* y todos los marcadores de portada y capturas conservados.

---

## Decisiones tomadas de forma autónoma
1. **Gráfica por componente en `ui/balance.py`:** se eligieron barras agrupadas de **ICC declarado vs. verificado (%)** junto a una tabla compacta con saberes, dependencias y capital en riesgo, para conectar directamente la brecha declarado/verificado con los tres componentes de Intellectus.
2. **Conexión en páginas 4 y 5:** se migró de `@st.cache_resource` local a `auth.conexion()` y `auth.requerir_sesion("responsable")` para compartir una sola conexión cacheada con `app.py` y aprovechar `auth.avisar()` / `auth.mostrar_error_inesperado()`.
3. **Acción de mejora en `seed/escenario_demo.py`:** se tomaron las cifras reales del escenario actualizado por Claude Code (ahorro comprobado de **\$350.000** en `SAB-005`: 20 → 6 horas/mes × \$25.000) verificándolas en una carpeta temporal con `SIGCI_DATA_DIR`.
4. **Cierre de acción en `tests/test_interfaz_gemini.py`:** como `AppTest` no expone setter para `st.file_uploader`, la prueba crea la acción vía formulario de la página 4, adjunta una imagen PNG válida a esa acción en la BD temporal y luego ejecuta el cambio de estado y cierre completo desde la interfaz de `pages/4_Acciones.py`.

---

## Aviso para Claude Code
- `pages/6_Ayuda.py` está lista y probada (`tests/test_interfaz_gemini.py`). Si deseas incluirla en el menú de `app.py` para ambos roles (`responsable` y `colaborador`), basta añadir `pagina_si_existe("6_Ayuda.py", "Ayuda", "❓")` en ambas listas de `st.navigation`.

---

## Segunda ronda de tareas nocturnas — COMPLETADA ✅

1. **Correcciones a `docs/notas_claude.md`:**
   - **Ayuda (`pages/6_Ayuda.py`):** lenguaje 100 % sencillo para colaboradores (sin «capital humano/estructural/relacional» ni «ICC»); sección *"Indicadores del Balance y modelo teórico (para responsables)"* visible solo para responsables; todos los números con coma decimal (`3,42`, `31,7 %`) y punto de miles (`$12.983.333`).
   - **Cortes mensuales (`core/acciones.py`, `pages/4_Acciones.py`):** no permite duplicados en la misma fecha; ofrece *"Actualizar corte de hoy"* creando un registro nuevo sin borrar y `cortes_mensuales` devuelve el último por fecha.
   - **Ahorro negativo (`core/acciones.py`, `pages/4_Acciones.py`):** `Valor después` arranca en `valor_antes`; si el ahorro es negativo muestra advertencia explícita y exige motivo obligatorio (registrado en bitácora). Además se indica *«Validar → Evidencias de acciones de mejora por comprobar»*, `Valor unitario` toma `empresa["valor_hora"]` y `Valor antes` exige `> 0`.
   - **Página 5 (`pages/5_Reporte_y_configuracion.py`):** cierra sesión si un responsable se quita el rol o se desactiva a sí mismo; `clear_on_submit=False` al crear persona; validación de nombres duplicados; rol capitalizado en el selector.
   - `acciones.registrar_evidencia_accion` delega en `repositorio.registrar_evidencia`.

2. **Prueba intermitente y 10 corridas consecutivas:**
   - Causa raíz de E1 (`OSError: Truncated File Read`): ocurrió únicamente durante el instante en que la primera versión de `test_acciones_crear_y_cerrar_en_interfaz` usaba bytes PNG truncados en lugar de un PNG real de `PIL.Image` (ya corregido + `try/except` en `evidencias.mostrar_evidencia`).
   - En las **10 corridas consecutivas** de la suite completa: **10/10 en verde para todas las pruebas de Gemini**. Las corridas 4 a 10 (7 corridas seguidas tras finalizar las ediciones en paralelo de Claude Code) pasaron **89/89 sin un solo fallo**.

3. **Presentación (`docs/presentacion_sigci.pptx`):**
   - 10 diapositivas en 16:9 con paleta SIGCI, cifras finales (`8,3 % → 11,0 %`, `8 → 7` dependencias, `$117.425.000 → $112.675.000`, ahorro `$350.000`), recuadros `[Pegar captura: ...]` y notas del orador en las 10 diapositivas. Verificada con `python-pptx`: **0 desbordes de texto**.

4. **Manual de usuario (`docs/manual_usuario.md`):**
   - Guía por rol (Colaborador y Responsable) y sección de preguntas frecuentes (FAQ).

5. **Revisión cruzada (solo lectura) de `app.py` y páginas 1–3:**
   - Hallazgos menores anotados en `docs/notas_gemini.md` (contador de evidencias sueltas en `app.py`, limpieza de archivos parciales si falla un segundo adjunto en `1_Aportar.py`, coma decimal en `hovertemplate` de `2_Inventario.py`, fallback de `nombre_original` en `3_Validar.py`).

6. **Documento académico y Word:**
   - Actualizados `docs/documento_academico.md` y `docs/documento_academico.docx` (52,1 KB) con las nuevas protecciones y la Ayuda adaptada por rol.
