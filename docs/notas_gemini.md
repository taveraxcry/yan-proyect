# Notas de Gemini (trabajo en paralelo con Claude Code)

Este documento registra cada módulo entregado, sus firmas exactas, notas de integración y dependencias.

---

## 1. `core/evidencias.py` — LISTO ✅

**Pruebas:** `tests/test_evidencias.py` (CP-05, CP-06, grabación `.wav`, validación de formato/tamaño, verificación de huella).

**Firmas exactas:**
- `procesar_archivo(archivo_subido: Any, codigo_saber: str | None = None) -> dict[str, Any]`
  - Admite `jpg, jpeg, png, heic` (`tipo_archivo = "foto"`) y `m4a, mp3, wav` (`tipo_archivo = "audio"`).
  - Convierte `.heic` a `.jpg` con `pillow-heif` + `Pillow`.
  - Guarda en `config.EVIDENCIAS_DIR / (codigo_saber or config.CARPETA_SIN_SABER) / <nombre_unico>`.
  - Retorna:
    ```python
    {
        "tipo_archivo": "foto" | "audio",
        "nombre_original": str,
        "ruta": str,          # relativa a config.DATA_DIR (posix, ej. "evidencias/SAB-001/...")
        "sha256": str,        # SHA-256 del archivo final guardado en disco
        "tamano_bytes": int,  # tamaño del archivo final guardado en disco
    }
    ```
  - Lanza `ValueError` en español si el formato no se admite, el archivo está vacío o supera `config.MAX_BYTES_ARCHIVO` (20 MB).
- `procesar_audio_grabado(datos: bytes | Any, codigo_saber: str | None = None) -> dict[str, Any]`
  - Para `st.audio_input` (acepta `bytes` o `UploadedFile`). Guarda `.wav` con el mismo diccionario de retorno (`nombre_original = "grabacion.wav"`).
- `verificar_huella(ruta_relativa: str | None, sha256: str | None) -> bool`
- `mostrar_evidencia(ruta_relativa: str | None, tipo_archivo: str) -> None`
- `resolver_ruta(ruta_relativa: str | Path) -> Path`

**Notas de integración:**
- Lee `config.DATA_DIR`, `config.EVIDENCIAS_DIR`, `config.CARPETA_SIN_SABER`, `config.EXT_FOTO`, `config.EXT_AUDIO`, `config.MAX_BYTES_ARCHIVO` dinámicamente (compatible con `tests/conftest.py`).
- No requiere dependencias nuevas fuera de `requirements.txt` (`Pillow`, `pillow-heif`, `streamlit`).

---

## 2. `ui/balance.py` — LISTO ✅

**Firmas exactas:**
- `mostrar_balance(conn: sqlite3.Connection) -> None`
  - Pensada para llamarse desde `app.py` cuando entra un usuario con rol `responsable`.
  - Muestra:
    - Etiqueta `config.ETIQUETA_PILOTO` ("Datos ilustrativos") cuando `repositorio.es_piloto(conn)` es verdadero.
    - Aviso con la cantidad de aportes en revisión (`repositorio.contar_pendientes(conn)`).
    - 4 tarjetas `st.metric`: conocimiento respaldado (verificado vs. declarado), dependencias críticas (verificadas vs. declaradas), capital en riesgo total en COP (verificado vs. declarado) y ahorro comprobado en COP.
    - Tabla Top 5 de saberes por capital en riesgo con semáforo (`#D32F2F`, `#F57C00`, `#388E3C`).
    - Gráfica Plotly de barras horizontales de capital en riesgo por saber coloreada por semáforo.
    - Tabla "Aportes validados por persona" ordenada alfabéticamente (sin ranking ni puntos).
  - No realiza cálculos propios; consume `repositorio.balance(conn)`, `repositorio.evaluaciones(conn)` y `core/calculos.py`.
  - No requiere dependencias nuevas fuera de `requirements.txt` (`streamlit`, `plotly`, `pandas`).

---

## 3. `core/reporte_pdf.py`, `core/respaldo.py` y `pages/5_Reporte_y_configuracion.py` — LISTO ✅

**Pruebas:** `tests/test_reporte.py` (generación de PDF con piloto y registro en bitácora, CP-10 archivo alterado marcado como `HUELLA NO COINCIDE`, y respaldo `.zip` con `sigci.db` + `evidencias/`).

**Firmas exactas:**
- `core/reporte_pdf.py`:
  - `generar_pdf(conn: sqlite3.Connection, persona_id: int | None) -> bytes`
  - Usa `fpdf2` con fuente TrueType Unicode (Arial/Calibri en Windows, DejaVu/Liberation en Linux, fallback Helvetica).
  - Incluye portada, 4 indicadores, inventario con solidez declarada/verificada, riesgo y capital en riesgo, verificación de evidencias con SHA-256 (marcando en rojo `#D32F2F` `"HUELLA NO COINCIDE"` si falla `evidencias.verificar_huella`), bitácora completa, líneas de firma y pie `"Datos ilustrativos"` en cada página.
  - Registra `accion='crear', entidad='reporte'` en la bitácora.
- `core/respaldo.py`:
  - `exportar_zip() -> bytes`
  - Empaqueta `sigci.db` (vía `sqlite3.backup` consistente) y todo `evidencias/` en un `.zip` en memoria.
- `pages/5_Reporte_y_configuracion.py`:
  - Solo rol `responsable`. Usa `repositorio.actualizar_empresa`, `repositorio.crear_persona`, `repositorio.actualizar_persona`, `reporte_pdf.generar_pdf`, `respaldo.exportar_zip` y `bitacora.listar`.
  - No requiere dependencias nuevas fuera de `requirements.txt`.

---

## 4. `core/acciones.py` y `pages/4_Acciones.py` — LISTO ✅

**Pruebas:** `tests/test_acciones.py` (cálculo de ahorro, creación/cambio de estado/cierre de acciones con bitácora, y cortes mensuales).

**Firmas exactas (`core/acciones.py`):**
- `crear_accion(conn: sqlite3.Connection, persona_id: int | None, datos: dict[str, Any]) -> int`
- `actualizar_estado_accion(conn: sqlite3.Connection, persona_id: int | None, accion_id: int, estado: str, valor_despues: float | None = None, evidencia_id: int | None = None) -> None`
- `ahorro_accion(fila: Mapping[str, Any]) -> float` (delega a `core/calculos.ahorro_accion`)
- `guardar_corte_mensual(conn: sqlite3.Connection, persona_id: int | None, fecha: str | None = None) -> int`
- `cortes_mensuales(conn: sqlite3.Connection) -> list[dict[str, Any]]`
- Helpers adicionales: `listar_acciones(conn)`, `obtener_accion(conn, accion_id)`, `registrar_evidencia_accion(conn, persona_id, saber_id, meta_archivo)`.

**Notas:**
- Todas las escrituras usan `with conn:` + `bitacora.registrar(...)` en la misma transacción; nunca se borran registros.
- `pages/4_Acciones.py` es exclusiva para el rol `responsable`.
- No requiere dependencias nuevas fuera de `requirements.txt`.

---

## 5. `README.md` — LISTO ✅

- Documenta instalación, ejecución, pruebas (`pytest`), datos del piloto (**Café Altura S.A.S.**, datos ilustrativos, PIN `1234`), estructura del proyecto y elementos rescatados de **Ghost Auditory**.

---

## 6. Actualización de integración, flujo CP-09 y documentación — LISTO ✅

- **Streamlit 1.67 (`width="stretch"`):** reemplazado `use_container_width` por `width="stretch"` en `core/evidencias.py`, `ui/balance.py`, `pages/4_Acciones.py` y `pages/5_Reporte_y_configuracion.py`.
- **Personas (`pages/5_Reporte_y_configuracion.py`):** verificado uso de `datos["pin"]` en `repositorio.crear_persona` y `repositorio.actualizar_persona`.
- **Ahorro comprobado (`core/acciones.py`, `pages/4_Acciones.py`, `tests/test_acciones.py`):**
  - `acciones.ahorro_accion(fila, solo_comprobado=True)` exige `estado == 'cerrada'` y evidencia con `soporte == 'verificado'` (o `evidencia_verificada` verdadero).
  - Añadido `acciones.ahorro_total(conn) -> float` delegando a `calculos.ahorro_comprobado(repositorio.acciones_para_ahorro(conn), verificado=True)`.
- **Prueba punta a punta (`tests/test_flujo.py`):** activa (sin `skip`, ya que `repositorio.registrar_aporte` y `repositorio.validar_aporte` ya existen). Valida CP-08 y CP-09 en el flujo completo Andrés → Felipe → Laura sobre `SAB-001`.
- **Documentación académica:** creados `docs/documento_academico.md` (con las cifras reales del piloto ilustrativo Café Altura S.A.S.) y `docs/guion_sustentacion.md` (10 minutos, 10 diapositivas + demo en vivo).
- **Pendiente Tarea 7 (capturas en navegador):** `docs/notas_claude.md` aún no existe y el navegador local del usuario es Brave (el subagente de navegador requiere Chrome con depuración remota). Cuando Claude Code publique `docs/notas_claude.md` y/o se habilite el navegador para capturas, se ejecuta el recorrido visual en `docs/capturas/`.

---

## 7. Bloque 7 — Documentación final, marcadores y actualización de `evidencias.py` — LISTO ✅

- `core/evidencias.py`: `mostrar_evidencia(ruta, "texto")` ahora también renderiza el contenido del `.txt` (atendiendo la sugerencia de `docs/notas_claude.md`).
- `docs/documento_academico.md`:
  - Agregados marcadores de portada: `[UNIVERSIDAD]`, `[PROGRAMA]`, `[DOCENTE]`, `[FECHA]`.
  - Agregados marcadores de capturas: `[CAPTURA: Balance]`, `[CAPTURA: Aportar]`, `[CAPTURA: Hoja de vida]`, `[CAPTURA: Validar]`, `[CAPTURA: Reporte PDF]`.
  - Actualizada la sección 7 con las cifras exactas de `seed/escenario_demo.py` (`8,3 %` verificado / `$117.425.000`) y el resultado tras la demo en vivo Andrés → Felipe → Laura (`11,0 %` verificado / `7` dependencias críticas / `$112.675.000`, `-$4.750.000`).
  - Revisada coherencia de nombres de pantallas contra `app.py`, fórmulas, ortografía y etiqueta *Datos ilustrativos*.
- `docs/guion_sustentacion.md` y `README.md`: actualizados con el comando `python -m seed.escenario_demo --desde-cero`, usuarios/PIN del piloto y guion corto de la demo en vivo con las cifras finales.
- Tarea de capturas automáticas cancelada por el usuario (las tomará manualmente).

---

## 8. Trabajo nocturno (Tareas 1 a 8) — LISTO ✅

- `core/analisis.py` + `tests/test_analisis.py`: análisis puro por componente (`humano`, `estructural`, `relacional`), integrado en `ui/balance.py` y `core/reporte_pdf.py`.
- `core/reporte_pdf.py`: índice en portada, tabla por componente, gráfica de barras nativa en `fpdf2`, bitácora con `calculos.formato_fecha` (hora Colombia) y `bitacora.describir`.
- `pages/6_Ayuda.py`: guía completa del modelo visible para todos los roles. **Nota para Claude Code:** puedes agregar `pagina_si_existe("6_Ayuda.py", "Ayuda", "❓")` al menú de `app.py` para responsable y colaborador.
- `pages/4_Acciones.py` y `pages/5_Reporte_y_configuracion.py`: pulidas con `auth.conexion()`, `auth.requerir_sesion()`, `auth.avisar()`, `auth.mostrar_error_inesperado()`, validación de fechas y bitácora legible en hora Colombia.
- `tests/test_interfaz_gemini.py`: 5 pruebas `AppTest` pasando sobre carpeta temporal.
- `docs/documento_academico.md`, `docs/documento_academico.docx` (`python-docx` solo en `.venv`), `docs/guion_sustentacion.md`, `README.md` y `docs/resumen_noche_gemini.md` actualizados con las cifras finales (`$350.000` de ahorro comprobado en el escenario demo).

---

## 9. Correcciones de revisión cruzada, presentación, manual y revisión de app.py / páginas 1–3 — LISTO ✅

### Correcciones aplicadas a tus hallazgos de `docs/notas_claude.md`
- **A1 (Cortes duplicados):** `core/acciones.py` añade `corte_en_fecha` y rechaza duplicados en la misma fecha salvo `permitir_actualizacion=True` (crea registro nuevo sin borrar y `cortes_mensuales` devuelve el más reciente por fecha). `pages/4_Acciones.py` avisa si ya existe corte hoy y ofrece *"Actualizar corte de hoy"*.
- **A2 (Ahorro negativo):** `actualizar_estado_accion` exige `motivo_ahorro_negativo` obligatorio cuando `valor_despues > valor_antes` y lo registra en la bitácora. En `pages/4_Acciones.py`, `Valor después` inicia en `valor_antes` y muestra advertencia explícita + campo obligatorio de motivo si el ahorro es negativo.
- **A3 y A4:** En `pages/4_Acciones.py` se indica explícitamente *«Validar → Evidencias de acciones de mejora por comprobar»*, `Valor unitario` toma por defecto `empresa["valor_hora"]` y `Valor antes` exige `> 0`.
- **B3–B6 (`pages/5_Reporte_y_configuracion.py`):** si un responsable se quita el rol o se desactiva a sí mismo cierra su sesión automáticamente; `form_nueva_persona` usa `clear_on_submit=False`; se valida nombre duplicado; el selector muestra `Responsable` / `Colaborador` capitalizado.
- **C1–C3 (`pages/6_Ayuda.py`):** para colaboradores se elimina toda jerga académica (`capital humano/estructural/relacional`, `ICC`); el modelo teórico y las fórmulas van en una sección exclusiva para responsables; todos los números usan coma decimal (`3,42`, `31,7 %`) y punto de miles (`$12.983.333`).
- **D2:** `acciones.registrar_evidencia_accion` ahora delega directamente en `repositorio.registrar_evidencia`.
- **E1 (Prueba intermitente):** la causa del único fallo `OSError: Truncated File Read` en `test_acciones_crear_y_cerrar_en_interfaz` fue que la versión inicial de esa prueba inyectaba bytes PNG falsos (`b"\x89PNG\r\n\x1a\ncontenido"`) mientras se editaba el archivo; se corrigió generando un PNG real en memoria con `PIL.Image` y protegiendo `evidencias.mostrar_evidencia` contra imágenes corruptas.

### Revisión cruzada (solo lectura) de `app.py` y páginas 1 a 3
El código de `app.py`, `pages/1_Aportar.py`, `pages/2_Inventario.py` y `pages/3_Validar.py` está muy limpio, consistente y sin errores funcionales. Hallazgos menores observados:
1. **`app.py` (líneas 96 y 102–117):** el contador de pendientes en la barra lateral y en el título del menú (`Validar (N)`) cuenta solo aportes `en_revision`, pero no suma `repositorio.evidencias_sueltas_por_validar(conn)`. Si hay una evidencia de acción de mejora por comprobar y 0 aportes pendientes, la barra lateral dice *"Nada pendiente por validar"*.
2. **`pages/1_Aportar.py` (líneas 106–109):** si se adjuntan varios archivos y el segundo falla al convertirse (p. ej. un HEIC dañado), el primer archivo ya escrito por `procesar_archivo` quedaría en disco sin fila en la BD.
3. **`pages/2_Inventario.py` (líneas 242, 313 y 316):** en el `hovertemplate` de la gráfica de evolución (`%{y:.1f} %`) y en `{saber['dias_parada']:g}` podrían aparecer decimales con punto en lugar de coma si hay decimales.
4. **`pages/3_Validar.py` (línea 153):** en evidencias sueltas, conviene usar `e['nombre_original'] or e['tipo_archivo']` por si alguna evidencia no tiene `nombre_original`.

### Resultado de 10 corridas consecutivas de `pytest -q`
- **Pruebas de Gemini:** 10/10 corridas sin fallos (0 intermitencias).
- **Suite completa (89 pruebas):** corridas 4 a 10 pasaron **89/89 en verde** consecutivamente (corridas 1 y 3 coincidieron momentáneamente con ediciones en curso de `app.py`/`core/repositorio.py` en paralelo).

---

## 10. Relevo — `core/ia.py` — LISTO ✅

**Pruebas:** `tests/test_ia.py` (5/5 pruebas pasando en modo `sin_internet`).

**Firmas exactas cumplidas:**
- `ia.estado() -> dict {"disponible": bool, "modo": "ia" | "sin_internet", "detalle": str}`
- `ia.siguiente_pregunta(saber: dict, mensajes: list[dict], lagunas: list[str] | None = None) -> dict {"texto": str, "modo": str, "terminar": bool}`
- `ia.generar_procedimiento(saber: dict, mentor: str, mensajes: list[dict]) -> dict {"contenido_md": str, "modo": str}`
- `ia.responder_consulta(pregunta: str, procedimientos: list[dict]) -> dict {"respuesta": str, "fuentes": [{"procedimiento_id", "saber", "autor"}], "es_laguna": bool, "modo": str}`
- `ia.generar_simulacro(procedimiento: dict) -> dict {"preguntas": [{"pregunta", "opciones": [4], "correcta": int}], "modo": str}`

**Notas para integración:**
- Usa Groq (`https://api.groq.com/openai/v1/chat/completions`) con `requests` (ya instalado en `.venv`, sin nuevas dependencias) si `GROQ_API_KEY` existe en `os.environ` o `st.secrets`; si no hay clave, si `RELEVO_SIN_INTERNET=1`, o si falla la red, cae automáticamente al modo `"sin_internet"` con exactamente el mismo contrato.

---

## 11. Relevo — Certificado, Asistente, Balance, Reporte (pág. 8) y Ayuda (pág. 9) — LISTOS ✅

- `core/certificado.py` + `tests/test_certificado.py`:
  - `generar_certificado_mentor(empresa, mentor, saber, aprendiz, reduccion_riesgo_cop, bono_cop, fecha=None) -> bytes`
  - `generar_certificado_relevo(conn, relevo_id) -> bytes`
- `pages/3_Asistente.py`: chat de consultas sobre `repositorio.procedimientos_validados(conn)` usando `ia.responder_consulta`, registra consultas (`registrar_consulta`), detecta lagunas y permite calificar utilidad (`marcar_utilidad_consulta`).
- `ui/balance.py`: muestra sección **"Estado de los relevos y reconocimientos"** automáticamente cuando `calculos.indicadores_relevo(conn)` está disponible.
- `core/reporte_pdf.py`: usa `config.NOMBRE_APP` y `config.LEMA` dinámicamente.
- `pages/8_Reporte_y_configuracion.py`: agrega `porcentaje_bono` en Empresa, estado de pacto en Personas y descarga de Certificado de Mentoría PDF por relevo completado.
- `pages/9_Ayuda.py`: guía de Relevo (Pacto Ley 1581, ciclo Café → Procedimiento → Asistente → Simulacro → Reconocimiento) en lenguaje sencillo para colaboradores, y sección exclusiva para responsables con Intellectus, Sveiby, SECI (Nonaka y Takeuchi) y fórmulas con coma decimal.
- `tests/test_interfaz_gemini.py`: ampliado con pruebas `AppTest` para `3_Asistente.py`, `8_Reporte_y_configuracion.py` y `9_Ayuda.py`.

---

## 12. Relevo — Mapa de procesos y 5 plantillas sectoriales — LISTO ✅

- `core/ia.py` + `tests/test_ia.py`: agregadas `mapear_procedimiento`, `sugerir_procesos`, `sugerir_saberes` y soporte de `actividades_pendientes` en `siguiente_pregunta`, con prompts 100 % genéricos y modo `"sin_internet"` respaldado en `plantillas/`.
- `plantillas/` + `tests/test_plantillas.py`: 5 plantillas sectoriales JSON validadas (`cafe_exportadora.json`, `manufactura_taller.json`, `salud_consultorio.json`, `comercio_ferreteria.json`, `tecnologia_agencia.json`).
- `ui/balance.py` y `core/reporte_pdf.py`: sección **Cobertura de procesos** / **Procesos y cobertura de conocimiento** consumiendo `calculos.cobertura_procesos(conn)` con manejo seguro si aún no existe.
- Textos genéricos en `pages/3_Asistente.py`, `pages/6_Ayuda.py`, `pages/9_Ayuda.py`, `README.md`, `docs/manual_usuario.md`.
- Documentación (`documento_academico.md/.docx`, `guion_sustentacion.md`, `presentacion_sigci.pptx` y `resumen_relevo_gemini.md`) actualizada con `[EMPRESA DEMO]`, plantillas sectoriales y mapa de procesos como Capital Estructural.

---

## 13. Relevo conversacional (UN CHAT) y corrección de páginas duplicadas — LISTO ✅

- **Páginas duplicadas retiradas (urgente):** eliminadas `pages/5_Reporte_y_configuracion.py`, `pages/6_Ayuda.py` y `pages/3_Asistente.py`. Quedan únicamente `pages/4_Acciones.py` (fuera del menú), `pages/8_Reporte_y_configuracion.py` y `pages/9_Ayuda.py` (nombres únicos en `pages/`).
- **`ui/asistente.py`:** lógica reutilizable del Asistente (`consultar_conocimiento`, `marcar_utilidad`) disponible para `core/conversacion.py`.
- **`ui/ayuda.py`:** `mostrar_ayuda()` reutilizable desde el botón/popover **«❓ ¿Cómo funciona?»** del Panel (y desde `pages/9_Ayuda.py`).
- **`core/ia.py` + `tests/test_ia.py`:**
  - Respuestas cortas (máximo 6–8 líneas), cálidas y sin términos técnicos (`_acortar_respuesta`).
  - `ia.relacionar_saber(texto, saberes) -> {"saber_id", "confianza", "modo"}`.
  - `ia.responder_gerencia(pregunta, datos) -> {"respuesta", "modo"}` (5 plantillas offline para riesgo, dependencias, relevos/bonos, cobertura de procesos y prioridades del día).
- **`ui/balance.py`:** rediseñado como primera pestaña del Panel: arriba 3 cifras (*Capital en riesgo*, *Relevos activos*, *Cobertura de procesos*), botón *«❓ ¿Cómo funciona?»*, bloque *«Qué atender hoy»*, y todo el detalle (indicadores completos, procesos, Top 5, componentes, participación) plegado en expanders.
- **Documentación:** `documento_academico.md/.docx`, `guion_sustentacion.md`, `presentacion_sigci.pptx`, `README.md` y `manual_usuario.md` actualizados explicando la interfaz conversacional y cómo el ciclo SECI ocurre dentro del chat.

---

## 14. Cierre e integración final (toma de relevo de Claude Code) — LISTO ✅

- **Auditoría y verificación de `core/conversacion.py`, `app.py`, `pages/0_Chat.py`, `pages/0_Panel.py`:**
  - Confirmado que `core/conversacion.py` ya consume `ia.responder_gerencia` y `ia.relacionar_saber` de `core/ia.py`.
  - Confirmado que `pages/0_Panel.py` abre `📊 Balance` (`ui/balance.py`) como primera pestaña y que el botón **«❓ ¿Cómo funciona?»** (`ui/ayuda.py`) vive dentro del Panel.
- **Corrección crítica en `pages/8_Reporte_y_configuracion.py`:** retirada la llamada duplicada `st.set_page_config(...)` que habría lanzado `StreamlitSetPageConfigMustBeFirstCommandError` al ejecutarla dentro de la pestaña **«📄 Reporte y configuración»** de `pages/0_Panel.py`.
- **Actualización de pruebas al flujo conversacional:**
  - `tests/test_interfaz_claude.py`: adaptadas las aserciones de pantalla inicial (`🤝 Relevo` en lugar de `📊 Balance` / `🤝 Mis relevos`), menú mínimo, y añadida la prueba `test_panel_abre_todas_las_pestanas_sin_errores` que recorre las 6 pestañas del Panel (`Balance`, `Relevos`, `Procesos`, `Inventario`, `Reporte y configuración`, `Configurar empresa`).
  - `tests/test_rendimiento_claude.py`: adaptada la navegación al Panel (`pages/0_Panel.py`) y al diseño compacto de 3 métricas principales en `ui/balance.py`.
- **Suite completa:** 100 % en verde sin tocar `data/`.

---

## 15. IA conversacional real, directorio de expertos y cero hoja en blanco — LISTO ✅

- **Conexión real a Groq (`core/ia.py`, `core/db.py`, `core/repositorio.py`, `pages/8_Reporte_y_configuracion.py`, `.streamlit/secrets.toml.example`, `.gitignore`):**
  - Orden de lectura de `GROQ_API_KEY`: `st.secrets` → variable de entorno `GROQ_API_KEY` → columna opcional `empresa.groq_api_key` (migración idempotente en `core/db.py`, enmascarada en la bitácora y editable en el Panel → *Reporte y configuración → Empresa*).
  - Modelo principal `llama-3.3-70b-versatile` con respaldo automático a `llama-3.1-8b-instant`.
  - Cero mensajes técnicos ("sin internet" / "guion local") en el chat de colaboradores; indicador discreto solo en el Panel del responsable.
- **Conversación natural en Café y Aporte libre (`core/ia.py`, `core/conversacion.py`, `core/relevo.py`):**
  - `siguiente_pregunta` / `conversar_cafe` envía historial multi-turno a Groq y valida intención en modo local (`es_saludo_o_vacio`, `es_pregunta_usuario`, `es_respuesta_tecnica`): saludos cortos ("HOLA") y preguntas del mentor no queman turnos ni cierran la entrevista.
  - `responder_consulta` acepta `historial_chat` y `experto_enfocado`, responde saludos sin registrar laguna, prioriza procedimientos del experto enfocado y cita autoría con cargo.
  - Cuando no existe procedimiento, busca al experto con mayor dominio (`nivel >= 2`) y registra laguna + relevo automáticamente.
- **Interfaz rediseñada (`app.py`, `pages/0_Chat.py`, `plantillas/cafe_exportadora.json`, `seed/piloto_cafe.py`):**
  - Barra lateral en orden: perfil del usuario (nombre, cargo · área, indicador de autoría), botón `💡 Compartir algo que sé` (flujo `aporte_libre` que genera procedimiento a nombre del empleado y lo pasa a aprobación), directorio `¿A quién quieres consultar?` (`💬 Chat general` + compañeros con cargo y tema principal; enfoca el chat sin cambiar de sesión), y acciones de sistema (`📊 Panel` solo para responsables, `🚪 Salir`).
  - Modo libre sin hoja en blanco: 3 botones compactos de preguntas sugeridas sobre saberes reales de la empresa.
  - Botones de respuesta rápida compactos alineados a la izquierda (`width="content"` en `st.container(horizontal=True)`).
- **Pruebas:** actualizadas y ampliadas (`tests/test_ia.py`, `tests/test_conversacion.py`, `tests/test_interfaz_claude.py`) con cobertura para saludos/preguntas en café, directorio de expertos sin cambio de sesión, sugerencias en modo libre y aporte proactivo con autoría.

---

## 16. Chat de Especialistas en Negocios Internacionales + Ingeniería de Color B2B + Producción — LISTO ✅

- **Escenario demo de Negocios Internacionales ([plantillas/negocios_internacionales.json](file:///c:/Users/estad/OneDrive/Escritorio/tavera%20work/proyecto%20yanki/plantillas/negocios_internacionales.json), `seed/escenario_demo.py`, `core/especialistas.py`):**
  - Empresa predeterminada **Exportadora Andina S.A.S.** con los 6 especialistas (*Andrés Gómez — Aduanas y DEX*, *Camila Restrepo — Origen y TLC*, *Mateo Vargas — Logística e Incoterms*, *Sofía Mendoza — Divisas y Pagos*, *Julián Ortiz — VUCE / INVIMA / ICA*, *Valentina Cruz — Negociación Comercial*) y *Laura* como Gerente General.
  - 4 procedimientos internos validados al arrancar (`SAB-001`, `SAB-003`, `SAB-004`, `SAB-006`) y 2 saberes críticos pendientes de documentar (`SAB-002`, `SAB-005`) para mostrar Capital en Riesgo real y demostración en vivo.
- **Interfaz directa estilo WhatsApp Corporativo (`app.py`, `pages/0_Chat.py`):**
  - Entrada directa al Chat sin pantalla bloqueante de PIN; barra lateral con los 6 especialistas, `✨ Documentar un proceso` (texto o audio con actualización en tiempo real del Panel) y `📊 Panel de Gerencia`.
  - Cabecera ejecutiva con estado *● En línea · Asistente entrenado*, historial persistido por contacto en SQLite y 3 chips compactos de preguntas frecuentes por especialidad.
- **IA real por especialista (`core/ia.py`, `core/conversacion.py`):**
  - `ia.responder_como_especialista` (Groq `openai/gpt-oss-120b` con fallback a `openai/gpt-oss-20b` y `qwen/qwen3.8-27b`) responde siempre útil en español colombiano neutro, citando `📌 Procedimiento interno documentado por <Nombre>.` o `ℹ️ Guía general de referencia...` según corresponda.
- **Ingeniería de color B2B (60-30-10, WCAG AA/AAA):**
  - Retirado 100 % el tema beige/crema y teal de Ghost Auditory en `.streamlit/config.toml`, `core/config.py`, `core/reporte_pdf.py` y `core/certificado.py`; aplicada paleta Blanco `#FFFFFF` + Slate `#F8FAFC`/`#0F172A` + Azul Marino `#1E3A8A` + Zafiro `#2563EB` + semánticos desaturados (`#059669`, `#D97706`, `#DC2626`).
