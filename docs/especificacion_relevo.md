Vamos a transformar SIGCI en "Relevo", un sistema donde los empleados expertos (mentores) transfieren su conocimiento a los nuevos (aprendices) con ayuda de una IA, reciben el mérito y un bono, y la empresa mide en pesos cuánto riesgo de pérdida de conocimiento eliminó. Base teórica: capital intelectual (Intellectus, Sveiby) + modelo SECI de Nonaka y Takeuchi. Se entrega mañana: hay que terminar esta noche.

PASO 0 (antes de todo):
- Haz commit y crea el tag v1-sigci para poder volver atrás.
- Guarda esta especificación completa en docs/especificacion_relevo.md (Gemini la va a leer de ahí).
- Actualiza CLAUDE.md con las reglas nuevas.

=== SE MANTIENE ===
Tablas, fórmulas, bitácora inmutable, validación (nadie valida lo propio), Inventario, Balance, PDF, escenario demo, paleta y todas las reglas de CLAUDE.md. La página Aportar se retira del menú: el Café la reemplaza. Acciones de mejora sale del menú (el código queda).

=== NOMBRE ===
NOMBRE_APP = "Relevo" y LEMA = "Que el conocimiento no se vaya con la persona", ambos en core/config.py. Todo texto visible usa esas constantes, para poder cambiar el nombre en una línea.

=== ROLES ===
responsable, colaborador. Mentor y aprendiz no son roles fijos: son papeles dentro de cada relevo (una persona puede ser mentor en un saber y aprendiz en otro).

=== PACTO (Ley 1581 de 2012) ===
La primera vez que una persona entra, ve el pacto: "Lo que compartes queda con tu nombre, se usa para formar a tu equipo y no para reemplazarte. Recibes un bono cuando alguien aprende de ti." Debe aceptarlo para continuar. Se guarda acepta_pacto y la fecha, con entrada en la bitácora.

=== NUEVAS TABLAS (agrégalas a core/db.py con una migración que no borre los datos existentes) ===
- persona: + acepta_pacto INTEGER DEFAULT 0, fecha_pacto TEXT
- empresa: + porcentaje_bono REAL NOT NULL DEFAULT 0.05
- relevo: id, saber_id, mentor_id, aprendiz_id, estado CHECK IN ('cafe','procedimiento','aprendizaje','simulacro','completado'), creado_por, creado_en, completado_en
- entrevista: id, relevo_id, saber_id, mentor_id, estado CHECK IN ('en_curso','terminada'), modo CHECK IN ('ia','guion'), creado_en
- mensaje: id, entrevista_id, autor CHECK IN ('ia','persona'), texto, evidencia_id (audio, opcional), creado_en
- procedimiento: id, saber_id, relevo_id, autor_id, version INTEGER, contenido_md TEXT, estado CHECK IN ('borrador','aprobado_autor','validado'), evidencia_id, creado_en. Una versión nueva crea una fila nueva; nunca se edita la anterior.
- consulta: id, persona_id, pregunta, respuesta, fuentes_json, util INTEGER (null / 0 / 1), es_laguna INTEGER DEFAULT 0, saber_id, atendida INTEGER DEFAULT 0, creado_en
- simulacro: id, relevo_id, procedimiento_id, preguntas_json, respuestas_json, puntaje REAL, aprobado_prueba INTEGER, confirmado_mentor INTEGER DEFAULT 0, creado_en
- reconocimiento: id, persona_id, relevo_id, tipo CHECK IN ('bono','titulo_mentor'), monto_cop REAL, reduccion_riesgo_cop REAL, estado CHECK IN ('pendiente','pagado'), creado_en
Cada escritura pasa por el repositorio y la bitácora, como siempre.

=== CICLO DEL RELEVO (core/relevo.py, lógica pura más repositorio) ===
1. crear_relevo(conn, actor, saber_id, mentor_id, aprendiz_id). Valida que el mentor tenga nivel >= 3 en el saber y que mentor y aprendiz sean distintos. Estado: 'cafe'.
   - sugerir_relevos(conn) -> lista de saberes críticos ordenada por capital en riesgo, con el mentor posible y la reducción de riesgo estimada si se completa.
2. Café: iniciar_entrevista, agregar_mensaje y terminar_entrevista.
   - Las preguntas vienen de core/ia.py (de Gemini): ia.siguiente_pregunta(...).
   - Al terminar, ia.generar_procedimiento(...) crea el procedimiento en 'borrador' con autor = mentor. Estado: 'procedimiento'.
3. El mentor revisa, edita (versión nueva) y aprueba ('aprobado_autor'). Se crea una evidencia de texto con el procedimiento y su SHA-256, que aparece en Validar.
   - Cuando el responsable la valida: procedimiento 'validado', nivel_doc del saber a 2 (declarado y verificado). Estado: 'aprendizaje'.
4. El aprendiz estudia el procedimiento y usa el Asistente (de Gemini). Cuando se siente listo, pide su simulacro. Estado: 'simulacro'.
5. Simulacro:
   - ia.generar_simulacro(procedimiento) -> 5 preguntas de opción múltiple. Se aprueba con >= 80 %.
   - Después el mentor confirma "Lo vi hacer la tarea". Con prueba aprobada + confirmación:
     - el aprendiz queda en nivel 2 verificado en el saber;
     - nivel_doc del saber pasa a 3 verificado;
     - se calcula la reducción del capital en riesgo (antes vs. después);
     - se crea el reconocimiento 'bono' = porcentaje_bono × reducción, en estado 'pendiente';
     - se crea 'titulo_mentor' para el mentor.
     Estado: 'completado'.
   - Si la prueba falla, el aprendiz puede repetirla. Cada intento queda guardado.
6. El responsable marca los bonos como pagados (queda en la bitácora).
Agrega a core/calculos.py: reduccion_riesgo(antes, despues), bono(reduccion, porcentaje) e indicadores_relevo(conn) -> dict con relevos_activos, relevos_completados, saberes_capturados (con procedimiento validado), lagunas_abiertas, bonos_pendientes_cop, bonos_pagados_cop, riesgo_eliminado_cop. Todo con pruebas.

=== PANTALLAS (tuyas) ===
- app.py: entrar → pacto (si falta) → inicio según rol. El responsable va al Balance (ui.balance de Gemini). El colaborador va a "Mis relevos".
- pages/1_Mis_relevos.py: para cada persona, sus relevos como mentor y como aprendiz, con el paso actual y un botón "Continuar" que lleva al paso que sigue. Arriba, sus logros: títulos de mentor, bonos y saberes que aprendió.
- pages/2_Cafe.py: chat (st.chat_message / st.chat_input) donde la IA pregunta y el mentor responde con texto o adjunta un audio (evidencias.procesar_archivo / st.audio_input). Botón "Terminar café y generar procedimiento". Luego muestra el procedimiento en borrador para revisar, editar y aprobar. Tono cálido: "Cuéntame…".
- pages/4_Simulacro.py: el aprendiz responde las 5 preguntas y ve su resultado. El mentor ve "Confirmar que lo vio hacer la tarea". Al completar, muestra la celebración y el bono.
- pages/5_Inventario.py: la actual. En la hoja de vida agrega los procedimientos con su autor y los relevos del saber.
- pages/6_Validar.py: la actual + procedimientos aprobados por su autor, pendientes de validar.
- pages/7_Relevos.py (responsable): crear relevos a partir de las sugerencias, ver todos con su estado, ver las lagunas abiertas (de la tabla consulta) y marcar bonos como pagados.
Gemini hace: pages/3_Asistente.py, ui/balance.py, pages/8_Reporte_y_configuracion.py (renómbrala si hace falta) y pages/9_Ayuda.py.

=== REPARTO DE ARCHIVOS ===
Tuyos: app.py, core/config.py, db.py, repositorio.py, bitacora.py, calculos.py, auth.py, relevo.py, seed/, pages 1, 2, 4, 5, 6, 7, tests/test_calculos.py, tests/test_relevo.py, tests/test_interfaz_claude.py, tests/test_demo_completa.py, requirements.txt, .streamlit/, CLAUDE.md, docs/especificacion_relevo.md, docs/notas_claude.md.
De Gemini (no los edites): core/ia.py, core/evidencias.py, core/reporte_pdf.py, core/certificado.py, core/analisis.py, core/acciones.py, core/respaldo.py, ui/, pages 3, 8, 9, sus tests, README.md, docs/ (salvo los tuyos).

=== CONTRATO CON core/ia.py (Gemini) ===
Cada función funciona con Groq si hay GROQ_API_KEY en st.secrets o en el entorno, y si no, con su modo sin internet. Siempre devuelve el resultado y el modo usado.
- ia.siguiente_pregunta(saber: dict, mensajes: list[dict], lagunas: list[str]) -> dict {"texto", "modo", "terminar": bool}
- ia.generar_procedimiento(saber: dict, mentor: str, mensajes: list[dict]) -> dict {"contenido_md", "modo"}
- ia.responder_consulta(pregunta: str, procedimientos: list[dict]) -> dict {"respuesta", "fuentes": [{"procedimiento_id","saber","autor"}], "es_laguna": bool, "modo"}
- ia.generar_simulacro(procedimiento: dict) -> dict {"preguntas": [{"pregunta","opciones":[4],"correcta": int}], "modo"}
- ia.estado() -> dict {"disponible": bool, "modo": "ia" | "sin_internet", "detalle"}
Si ia.py aún no existe, programa contra estas firmas con un try/except ImportError y sigue.
Funciones tuyas que Gemini usará (respeta los nombres):
- repositorio.registrar_consulta(conn, persona_id, pregunta, respuesta, fuentes, es_laguna, saber_id) -> int
- repositorio.marcar_utilidad_consulta(conn, persona_id, consulta_id, util: bool)
- repositorio.procedimientos_validados(conn) -> list[dict] {id, saber_id, saber, autor, contenido_md}
- repositorio.logros_persona(conn, persona_id) -> dict {titulos, bonos, saberes_aprendidos, procedimientos_autor, personas_formadas}
- calculos.indicadores_relevo(conn)

=== ESCENARIO DEMO ===
Actualiza seed/escenario_demo.py para que, además de lo que ya tiene:
- Todos acepten el pacto.
- Haya un relevo completado en el pasado (Jorge enseñó a Camilo algo de SAB-005 o SAB-004, con su café, procedimiento validado, simulacro y bono pagado), para que el Balance y "Mis relevos" muestren historia.
- Haya un relevo listo para la demo: SAB-001, mentor Andrés, aprendiz Felipe, en estado 'cafe'.
- Haya 1 laguna abierta.
Felipe ya no debe estar comprobado en SAB-001 en el escenario: la demo lo comprueba en vivo.

=== DEMO EN VIVO (también en tests/test_demo_completa.py, en modo sin internet) ===
1. Andrés: café de 3 o 4 respuestas → procedimiento → lo aprueba.
2. Laura: valida el procedimiento.
3. Felipe: le pregunta al asistente y recibe una respuesta citando a Andrés.
4. Felipe: aprueba el simulacro.
5. Andrés: confirma que lo vio hacer la tarea.
6. Verifica: baja el capital en riesgo, se crea el bono, Andrés recibe el título de Mentor y la bitácora registra todo.
Anota las cifras finales en docs/notas_claude.md.

=== CÓMO TRABAJAS ===
Autónomo, sin pedirme confirmación. Decide lo más simple y anótalo en docs/notas_claude.md. Corre la suite después de cada parte y haz commit. Revisa docs/notas_gemini.md al empezar cada parte. Orden:
1. Paso 0 y migración de la base.
2. relevo.py + cálculos + repositorio + pruebas.
3. Pacto + app.py + Mis relevos.
4. Café.
5. Validar + Simulacro.
6. Relevos (responsable) + Inventario.
7. Escenario demo + demo completa.
8. Cierre: suite completa 3 veces, python -m seed.escenario_demo --desde-cero, commit y docs/resumen_relevo_claude.md con una lista de verificación de 10 minutos para el navegador.

=== MAPA DE PROCESOS Y RELEVO PARA CUALQUIER EMPRESA (segunda parte) ===
Nueva funcionalidad: mapa de procesos con cobertura de conocimiento, y que Relevo sirva para CUALQUIER empresa (no solo exportadoras). Gemini está haciendo en paralelo: ia.mapear_procedimiento, ia.sugerir_procesos, ia.sugerir_saberes, las 5 plantillas JSON en plantillas/ (carpeta suya), la sección de procesos del Balance y del PDF, y la documentación.

1. Tablas (migración sin borrar datos):
   - proceso: id, nombre, descripcion, area, responsable_id, creado_en
   - actividad: id, proceso_id, orden INTEGER, nombre, descripcion, creado_en
   - actividad_saber: id, actividad_id, saber_id, UNIQUE(actividad_id, saber_id)
   - cobertura: id, actividad_id, procedimiento_id, persona_id (autor), fragmento TEXT, modo ('ia' | 'sin_internet' | 'manual'), confirmada INTEGER DEFAULT 0, creado_en. Es el registro de qué pasos respaldó cada persona; nunca se borra.
   Todo por el repositorio y la bitácora.
2. Cálculos (core/calculos.py, con pruebas):
   - nivel_respaldo_actividad:
     - 'sin_respaldo': ningún saber ligado con alguien de nivel >= 2;
     - 'declarado': hay quien lo sabe, sin cobertura confirmada de un procedimiento validado;
     - 'documentado': con cobertura confirmada de un procedimiento validado;
     - 'probado': además, algún relevo de un saber ligado terminó con simulacro aprobado.
   - cobertura_proceso(conn, proceso_id) -> {porcentaje_documentado, porcentaje_probado, actividades: [...], capital_riesgo (saberes ligados sin duplicar), paso_mas_debil}
   - cobertura_procesos(conn) -> list
3. Flujo:
   - Cuando el responsable valida un procedimiento en Validar, llama a ia.mapear_procedimiento con las actividades ligadas al saber, guarda las coberturas propuestas y el responsable las confirma con casillas. Si la función aún no existe, permite marcar la cobertura a mano.
   - Al iniciar un café, pasa en el dict saber la lista "actividades_pendientes" (actividades ligadas que aún no están documentadas).
4. Configuración de empresa para cualquier sector: una página "Configurar empresa" (responsable), que también aparece como asistente la primera vez si la base no tiene procesos. Pasos:
   a) Datos de la empresa (nombre, sector, descripción libre, empleados, valor hora, costo por día de parada).
   b) Elegir cómo crear los procesos: "Usar una plantilla de mi sector" (lista de plantillas/*.json), "Que la IA me sugiera procesos" (ia.sugerir_procesos) o "Crearlos yo".
   c) Revisar y editar procesos y pasos antes de guardar.
   d) Para cada proceso, sugerir saberes (ia.sugerir_saberes) o crearlos a mano, y ligarlos a los pasos.
   e) Registrar personas y su nivel en cada saber.
   Todo editable después.
5. Página pages/10_Procesos.py (responsable):
   - Crear y editar procesos, pasos y ligas con saberes.
   - Mapa visual: cada proceso como una fila de pasos con el semáforo de respaldo, el % de cobertura y el capital en riesgo.
   - Al abrir un paso: saberes ligados, quién lo respaldó y cuándo, el fragmento del procedimiento y las evidencias.
   En Mis relevos y en la hoja de vida de la persona: "Pasos de procesos que respaldaste".
6. Escenario demo genérico:
   - seed/escenario_demo.py debe cargar cualquier plantilla de plantillas/ con --plantilla <id> (por defecto cafe_exportadora).
   - Arma el escenario a partir de la sección "demo" del JSON: relevo pasado completo con bono pagado, relevo en vivo en estado 'cafe', la laguna y las coberturas del relevo pasado.
   - Sigue funcionando con --desde-cero.
   - Si plantillas/ todavía no existe, conserva el piloto actual como respaldo.
   - Quita del código cualquier dato o texto amarrado a café o exportación; solo puede vivir en las plantillas.
   - Actualiza tests/test_demo_completa.py para que corra la demo en vivo con al menos 2 plantillas distintas, en modo sin internet, y verifique que al validar el procedimiento sube la cobertura del proceso correspondiente.
7. Cierre: suite completa 3 veces, python -m seed.escenario_demo --desde-cero, commit, y actualiza docs/resumen_relevo_claude.md y su lista de verificación. Anota en docs/notas_claude.md las cifras de la demo de cada plantilla para Gemini.
