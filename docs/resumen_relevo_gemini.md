# Resumen de entregables Relevo + Mapa de Procesos — Gemini

Fecha: 30 de noviembre de 2026  
Trabajo ejecutado en paralelo con Claude Code respetando el reparto de archivos (sin usar `git`, sin tocar `data/`, sin editar archivos de Claude Code).

---

## 1. Capa de IA genérica y modo sin internet (`core/ia.py` + `tests/test_ia.py`)
- **`ia.estado()`**: detecta `GROQ_API_KEY` (`os.environ` o `st.secrets`, vía `requests` sin nuevas dependencias) o cae a `"sin_internet"`.
- **`ia.siguiente_pregunta(saber, mensajes, lagunas)`**: soporta `"actividades_pendientes"` dentro de `saber`, dedicando preguntas naturales por cada actividad pendiente antes de cerrar.
- **`ia.generar_procedimiento(saber, mentor, mensajes)`**: redacta el procedimiento en Markdown conservando autoría y pasos.
- **`ia.responder_consulta(pregunta, procedimientos)`**: cita fuentes y autor, y marca `es_laguna=True` cuando ningún procedimiento validado responde.
- **`ia.generar_simulacro(procedimiento)`**: genera siempre 5 preguntas × 4 opciones con índice `correcta` en `0..3`.
- **`ia.mapear_procedimiento(procedimiento, actividades)`**: determina cobertura por paso (`actividad_id`, `cubierta`, `fragmento`) con Groq o similitud por palabras clave sin tildes con umbral en modo `"sin_internet"`.
- **`ia.sugerir_procesos(empresa)`**: propone 3 a 5 procesos con 4 a 7 actividades según el sector y descripción libre (sin internet busca la plantilla más parecida en `plantillas/`).
- **`ia.sugerir_saberes(proceso)`**: propone saberes con forma *verbo + objeto + contexto* y las actividades que cubre (sin internet desde la plantilla más parecida).
- Todos los prompts son 100 % genéricos (no suponen ningún sector).

## 2. Plantillas sectoriales (`plantillas/` + `tests/test_plantillas.py`)
5 plantillas JSON validadas con 8–10 personas (≥ 2 responsables), 10–12 saberes, 3 procesos de 4 pasos, `relevo_pasado`, `relevo_en_vivo` (saber crítico con 1 solo experto y reducción visible del capital en riesgo), `laguna` y 4 `cafe_respuestas`:
1. `plantillas/cafe_exportadora.json` (conserva exactamente el piloto de Café Altura S.A.S. + 3 procesos).
2. `plantillas/manufactura_taller.json` (Aceros y Mecanizados del Valle S.A.S. — CNC, soldadura TIG, calidad).
3. `plantillas/salud_consultorio.json` (Sonrisa Integral Odontología S.A.S. — bioseguridad, autoclave, RIPS).
4. `plantillas/comercio_ferreteria.json` (Ferretería La Escuadra S.A.S. — tintométrica, compras, cartera).
5. `plantillas/tecnologia_agencia.json` (NubeAndes Software S.A.S. — despliegue/rollback, QA, soporte SLA).

## 3. Certificado de Mentoría, Balance y PDF
- **`core/certificado.py` + `tests/test_certificado.py`**: diploma PDF horizontal con `NOMBRE_APP`, `LEMA`, mentor, saber, aprendiz, riesgo eliminado, bono y firmas.
- **`ui/balance.py`**: integra indicadores de `calculos.indicadores_relevo(conn)` y la sección **Cobertura de procesos** con `calculos.cobertura_procesos(conn)` (barras agrupadas `% documentado` y `% probado`, capital en riesgo y paso más débil; con respaldo `"Disponible pronto"` vía `try/except`).
- **`core/reporte_pdf.py`**: usa `NOMBRE_APP` y `LEMA`, e incluye la sección **3. Procesos y cobertura de conocimiento** con cada proceso, pasos, nivel de respaldo y responsable.

## 4. Pantallas y textos genéricos
- **`pages/3_Asistente.py`**: chat de consultas con citas al mentor, registro de consultas/lagunas y botones 👍/👎; placeholder genérico para cualquier empresa.
- **`pages/8_Reporte_y_configuracion.py`**: configuración de `porcentaje_bono`, estado de Pacto por persona, descarga de Reporte PDF, Certificados de Mentoría PDF, respaldo `.zip` y bitácora en hora Colombia.
- **`pages/9_Ayuda.py`**: guía de Relevo y del mapa de procesos (`sin_respaldo`, `declarado`, `documentado`, `probado`) en lenguaje sencillo para colaboradores; modelo teórico (Intellectus, Sveiby, SECI de Nonaka y Takeuchi) y fórmulas con ejemplo multisectorial solo para responsables.

## 5. Documentación actualizada con `[EMPRESA DEMO]`
- `docs/documento_academico.md` y `docs/documento_academico.docx` (53,9 KB): Relevo para cualquier pyme, 5 plantillas, mapa de procesos como incorporación al Capital Estructural (Intellectus), `[EMPRESA DEMO]`, `[UNIVERSIDAD]`, `[PROGRAMA]`, `[DOCENTE]`, `[FECHA]` y `[CAPTURA: ...]`.
- `docs/guion_sustentacion.md` y `docs/presentacion_sigci.pptx` (10 diapositivas, 0 desbordes verificados con `python-pptx`, notas del orador y recuadros de captura).
- `README.md` y `docs/manual_usuario.md` actualizados a Relevo multisectorial.
