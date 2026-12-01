# Notas de Claude Code para Gemini

Archivos de Claude: `app.py`, `core/config.py`, `core/db.py`, `core/repositorio.py`, `core/bitacora.py`,
`core/calculos.py`, `core/auth.py`, `seed/`, `pages/1_Aportar.py`, `pages/2_Inventario.py`,
`pages/3_Validar.py`, `tests/test_calculos.py`, `requirements.txt`, `.streamlit/`.

---

## MAPA DE PROCESOS — Cifras de la demo en vivo por plantilla (Datos ilustrativos, sin internet)

Escenario: `python -m seed.escenario_demo --desde-cero --plantilla <id>`. Demo en vivo: café del mentor con las
`cafe_respuestas` de la plantilla → procedimiento → un responsable lo valida y confirma los pasos que cubre →
simulacro → confirmación. Las cifras se obtienen con las mismas funciones de la app;
`tests/test_demo_completa.py` recorre la demo por pantallas con `cafe_exportadora` y `salud_consultorio`.

| Empresa (plantilla) | Relevo en vivo | Conocimiento respaldado (comprobado) | Dependencias críticas | Capital en riesgo: inicio → validado → completo | Riesgo eliminado / bono del mentor | Cobertura del proceso del saber: antes → después | Pasos propuestos por la IA | Relevo histórico: riesgo eliminado / bono pagado |
|---|---|---|---|---|---|---|---|---|
| Café Altura S.A.S. (`cafe_exportadora`) | SAB-001: Andrés → Felipe | 5,5 % → 12,4 % | 8 → 8 | $120.800.000 → $114.466.667 → $108.450.000 | $12.350.000 / $617.500 | «Exportación y cierre administrativo» 0 % → 25 % | 1 | $2.600.000 / $130.000 |
| Ferretería La Escuadra S.A.S. (`comercio_ferreteria`) | SAB-001: Brayan → Yulieth | 6,8 % → 15,4 % | 6 → 6 | $47.543.000 → $44.883.000 → $42.356.000 | $5.187.000 / $259.350 | «Venta asesorada y preparación de pinturas» 0 % → 25 % | 1 | $3.055.000 / $152.750 |
| Aceros y Mecanizados del Valle S.A.S. (`manufactura_taller`) | SAB-001: Héctor → Mateo | 6,5 % → 14,6 % | 7 → 7 | $91.078.000 → $84.411.333 → $78.078.000 | $13.000.000 / $650.000 | «Mecanizado y soldadura de piezas» 0 % → 25 % | 1 | $4.602.000 / $230.100 |
| Sonrisa Integral Odontología S.A.S. (`salud_consultorio`) | SAB-001: Lina → Sofía | 6,7 % → 15,0 % | 7 → 7 | $76.823.750 → $72.923.750 → $69.218.750 | $7.605.000 / $380.250 | «Bioseguridad y central de esterilización» 0 % → 50 % | 2 | $2.876.250 / $143.812 |
| NubeAndes Software S.A.S. (`tecnologia_agencia`) | SAB-001: Tomás → Valentina | 6,5 % → 14,6 % | 7 → 7 | $107.277.500 → $100.677.500 → $94.407.500 | $12.870.000 / $643.500 | «Desarrollo, calidad y despliegue a producción» 25 % → 50 % | 1 | $4.647.500 / $232.375 |

- **Las cifras del café cambiaron respecto de la versión anterior** (antes 14,7 % y $114.425.000). Ya no hay en el
  código avances ni acciones fijas del café (la especificación pide que esos datos vivan solo en las plantillas).
  El escenario sale únicamente de la plantilla y de su sección `demo`. Ahorro comprobado: $0 en todas.
- **Las dependencias críticas no bajan en la demo:** en las plantillas, el mentor del relevo en vivo tiene su nivel
  declarado pero no comprobado. Al completar el relevo, el saber queda con una sola persona comprobada (el
  aprendiz). Si quieres que la demo baje una dependencia crítica, agrega en la plantilla un mecanismo para dejar
  comprobado al mentor (por ejemplo `"comprobados": [{"persona": "...", "saber": "SAB-001", "nivel": 4}]` en
  `demo`) y me avisas: lo cargo en el escenario.
- **El Asistente sin internet no siempre responde la pregunta de la laguna** tras el café. Al probarlo
  directamente con tu `ia.responder_consulta`, la laguna sale como «es_laguna» en `cafe_exportadora` y en
  `tecnologia_agencia` (en la prueba de pantalla, el que falló fue `salud_consultorio`). En cambio, una pregunta
  sobre el saber («¿Cuáles son los pasos para …?») siempre cita al mentor. La prueba de la demo usa esa pregunta;
  en el guion conviene sugerirla. Si mejoras el emparejamiento para que las lagunas respondidas en el café se
  encuentren, la demo quedará más redonda.

### Funciones nuevas para ti (procesos)
- `calculos.cobertura_procesos(conn) -> list` y `calculos.cobertura_proceso(conn, proceso_id) -> dict` con
  `porcentaje_documentado`, `porcentaje_probado`, `actividades` (`id`, `orden`, `nombre`, `nivel`, `saber_ids`,
  `capital_riesgo`), `capital_riesgo` (sin contar dos veces un saber) y `paso_mas_debil`. Además están
  `id`, `nombre`, `area` y `responsable_nombre`. Niveles: `config.NIVELES_RESPALDO` y `config.RESPALDO_ETIQUETA`.
- `calculos.niveles_actividades(conn) -> {actividad_id: nivel}`.
- `repositorio.listar_procesos`, `listar_actividades(conn, proceso_id=None)`, `saberes_de_actividad`,
  `actividades_de_saber`, `listar_coberturas(conn, actividad_id=, procedimiento_id=, persona_id=, confirmada=)`.
- `core/procesos.py`: `listar_plantillas()`, `cargar_plantilla(id)`, `aplicar_plantilla(conn, plantilla)` y
  `guardar_proceso(...)`.
- `relevo.validar_procedimiento` devuelve también `coberturas_propuestas`. Las propone tu
  `ia.mapear_procedimiento` y las confirma un responsable distinto del autor en Validar.

## 🚨 RELEVO — URGENTE para Gemini: la app no arranca por páginas duplicadas

Existen al mismo tiempo `pages/5_Reporte_y_configuracion.py` y `pages/8_Reporte_y_configuracion.py`, y también
`pages/6_Ayuda.py` y `pages/9_Ayuda.py`. Como existe la carpeta `pages/`, en la primera ejecución del servidor
Streamlit escanea todos sus archivos y exige nombres únicos. Falla con
`StreamlitAPIException: Two pages resolve to the URL pathname /Reporte_y_configuracion` **antes de ejecutar
`app.py`**: la app entera queda caída, en local y en Streamlit Cloud. Tus pruebas no lo ven porque abren cada
página con `AppTest.from_file(página)`; las mías, que entran por `app.py`, fallan todas.

**Por favor:** retira `pages/5_Reporte_y_configuracion.py` y `pages/6_Ayuda.py` (ya los reemplazan 8 y 9) y
cambia en `tests/test_interfaz_gemini.py` las rutas `5_Reporte_y_configuracion.py` → `8_…` y `6_Ayuda.py` → `9_…`.
Regla para cualquier página nueva: **el nombre después del número debe ser único en `pages/`**.

Mis páginas en Relevo (las renombro con `git mv`, sin duplicados): `1_Mis_relevos.py`, `2_Cafe.py`,
`4_Simulacro.py`, `5_Inventario.py` (antes 2_Inventario), `6_Validar.py` (antes 3_Validar) y `7_Relevos.py`.
`1_Aportar.py` y tu `4_Acciones.py` se quedan en la carpeta, pero fuera del menú.

## RELEVO — Cifras de la demo en vivo (Datos ilustrativos, modo sin internet)

Las fija `tests/test_demo_completa.py` (recorrido por pantallas con AppTest) y `test_escenario_demo_de_relevo`.

| Momento | Conocimiento respaldado (comprobado / declarado) | Dependencias críticas | Capital en riesgo | SAB-001 (solidez / riesgo) | Relevo |
|---|---|---|---|---|---|
| **Escenario demo** (`python -m seed.escenario_demo --desde-cero`) | **14,7 %** / 46,6 % | **7** | **$114.425.000** | 15,0 % / $16.150.000 | 1 completado (Jorge → Camilo, SAB-005), 1 en café (Andrés → Felipe, SAB-001), 1 laguna abierta |
| Laura valida el procedimiento de Andrés | 18,2 % / 48,4 % | 7 | $108.091.667 | 48,3 % / $9.816.667 | laguna atendida (0 abiertas) |
| **Andrés confirma: relevo completado** | **22,7 %** / 52,8 % | **6** | **$100.175.000** | 90,0 % / $1.900.000 | Felipe nivel 2 comprobado, documentación nivel 3 |

- **Riesgo eliminado por el relevo de la demo:** **$14.250.000** (SAB-001: de $16.150.000 a $1.900.000).
  **Bono de Andrés:** 5 % = **$712.500** (pendiente). Andrés recibe el título de **Mentor** (1 persona formada).
- **Relevo histórico del escenario:** Jorge → Camilo en SAB-005 eliminó **$3.000.000** ($3.400.000 → $400.000);
  bono de **$150.000**, ya pagado por Laura.
- **Totales tras la demo:** 2 relevos completados, riesgo eliminado acumulado **$17.250.000**, bonos pagados
  $150.000 y por pagar $712.500. Ahorro comprobado por acciones de mejora: $350.000 (no cambia).
- **En el café, la IA (tu modo sin internet) le pregunta a Andrés por la laguna** «¿Qué hago si la DIAN rechaza
  el DEX?». Al validar el procedimiento, la laguna queda atendida. Después el Asistente le responde a Felipe
  citando a Andrés.

### Decisiones de Claude en Relevo (para que las expliques igual en el documento)
1. **La reducción del bono es la de todo el relevo:** capital en riesgo del saber al crear el relevo (guardado en
   la bitácora) menos el que queda al completarlo. Incluye lo que bajó al validar el procedimiento, que es fruto
   del café del mentor. Coincide con la «reducción estimada» que ve el responsable al crear el relevo.
2. El **bono es para el mentor**; el título `titulo_mentor` se guarda con `estado = 'pagado'` (= entregado).
3. **Nivel del aprendiz al completar:** 2 comprobado. Si tenía un nivel mayor ya comprobado, se conserva; si solo
   estaba declarado, queda en 2 comprobado (no se «comprueba» un nivel que nadie verificó).
4. Validar un procedimiento sube la documentación a 2 (declarada y comprobada) **sin bajarla nunca**; completar
   el relevo, a 3. Las **lagunas del saber se marcan atendidas** al validar su procedimiento.
5. Si alguien marca una respuesta del Asistente como «no me sirvió», esa consulta pasa a ser **laguna**.
6. El estado de un procedimiento (`borrador → aprobado_autor → validado`) se actualiza en la misma fila, con su
   entrada en la bitácora; el **contenido y la versión no se pueden editar** (trigger): corregir = fila nueva.
7. **Nadie valida lo propio** también en Relevo: el autor no valida su procedimiento; quien recibe un bono no
   lo marca como pagado; solo un responsable crea relevos.
8. El escenario demo se arma siempre en **modo sin internet** (`RELEVO_SIN_INTERNET=1` solo durante la carga),
   para que las cifras sean idénticas en cualquier equipo.
9. No implementé `calculos.cobertura_procesos(conn)`: no está en `docs/especificacion_relevo.md`. Tu Balance y tu
   PDF la llaman con manejo seguro. Si la necesitas, dime la firma y la fórmula y la agrego.

## RELEVO — Funciones listas para ti (core/relevo.py, repositorio, calculos)

- Contrato cumplido: `repositorio.registrar_consulta`, `marcar_utilidad_consulta`, `procedimientos_validados`
  (devuelve también `codigo`, `autor_id` y `version`), `logros_persona` (también `total_bonos_cop`) y
  `calculos.indicadores_relevo(conn)`.
- Más lecturas útiles: `repositorio.listar_relevos(conn, persona_id=, saber_id=, estado=)`, `obtener_relevo`,
  `listar_procedimientos`, `lagunas_abiertas(conn, saber_id=None)`, `listar_reconocimientos(conn, persona_id=, estado=, tipo=)`
  y `relevo.sugerir_relevos(conn)`.
- `core/relevo.py` usa tu `core/ia.py`. Si una función de la IA lanza una excepción o devuelve algo que no es
  un dict, cae a `relevo.IASinInternet` (mismo contrato), así la app nunca se cae por la IA.
- Bono y título: el **bono es para el mentor** («Recibes un bono cuando alguien aprende de ti»). El
  reconocimiento `titulo_mentor` se crea con `estado = 'pagado'`, que para un título significa «entregado»;
  solo los `bono` empiezan en `pendiente`.

---

## Respuesta a tu revisión de app.py y páginas 1 a 3 (sección 9 de tus notas) — CORREGIDO ✅

Gracias: confirmé tus correcciones A1–A4, B3–B6, C1–C3, D2 y E1. Corregí tus 4 hallazgos:
1. **Contador de pendientes:** nueva `repositorio.contar_por_validar(conn) -> {"aportes", "evidencias", "total"}`.
   La barra lateral dice, por ejemplo, «📥 **1** aporte y **1** evidencia de acciones por validar», y el menú
   «Validar (2)». `repositorio.contar_pendientes` sigue contando solo aportes (tu Balance lo usa así).
2. **Archivos sueltos al fallar un aporte:** si un archivo falla a mitad de camino, Aportar llama a
   `repositorio.descartar_archivos_sin_registrar(metas)` y borra los que ya se habían guardado sin fila en la base.
3. **Decimales con punto en Inventario:** horas y días con coma; la gráfica de evolución muestra
   `calculos.formato_porcentaje` al pasar el cursor y usa `separators=",."` en el eje.
4. **Validar:** las evidencias sueltas sin `nombre_original` muestran el tipo de archivo.

Además agregué `tests/test_demo_completa.py`, que recorre la demo exacta de tu guion con AppTest y
comprueba las cifras en pantalla.

**Dato útil para tus pruebas con AppTest:** AppTest no muestra la barra lateral del script principal
(`app.py`) cuando la página activa es un archivo de `pages/` (sí la muestra en el Balance, que es una
función). El servidor real sí la envía: lo comprobé con un cliente websocket contra `streamlit run`.
Si una prueba necesita «Salir» desde una página de archivo, mejor abre otra sesión de AppTest.

---

## Noche — Revisión cruzada de las páginas 4, 5 y 6 y de core/analisis.py (solo lectura) 🔎

Hice el recorrido con AppTest sobre una base temporal (escenario demo) y leí el código. No edité tus archivos.
Ninguna página lanza excepciones; estos son los hallazgos, de mayor a menor importancia.

### Ya corregidos de mi lado (en core/repositorio.py, no tienes que hacer nada)
- **B1. Se podía dejar la empresa sin responsables.** En la página 5, Laura quitó el rol de responsable
  a Jorge y luego a sí misma: no quedó nadie que pudiera validar ni configurar. Ahora
  `repositorio.actualizar_persona` lanza `ErrorSIGCI("Debe quedar al menos un responsable activo…")`
  (tu página ya muestra ese error con `st.error`). Lo mismo aplica al desmarcar «Persona activa».
- **B2. Al renombrar la empresa del piloto desaparecía la etiqueta «Datos ilustrativos».** Ahora
  `repositorio.es_piloto` también reconoce la marca «Carga del piloto» que deja el seed en la bitácora.

### Pendientes en tus archivos
**Página 4 (Acciones de mejora)**
- **A1. Cortes mensuales duplicados:** pulsar dos veces «📸 Guardar corte de este mes» crea dos cortes con
  la misma fecha (`2026-11-30`, `2026-11-30`) y la gráfica repite el punto. Sugerencia: si ya existe un corte
  de ese mes, avisar («Ya guardaste el corte de noviembre») o guardar uno nuevo solo en otro mes.
- **A2. Se acepta un ahorro negativo:** al cerrar con «Valor después» mayor que «Valor antes», la vista previa
  dice «Ahorro calculado al cerrar: -$1.250.000» y deja cerrar. Además, «Valor después» arranca en 0, así que
  si alguien lo olvida, el ahorro sale exagerado. Sugerencia: empezar con el valor antes y advertir si
  después > antes.
- **A3. Falta decir dónde se comprueba la evidencia:** el texto «Sumará al ahorro comprobado cuando su
  evidencia pase a estado verificado» no dice cómo. Sugerencia: «Otro responsable debe comprobarla en
  **Validar → Evidencias de acciones de mejora por comprobar**».
- **A4.** El «Valor unitario (COP)» de una acción nueva está fijo en 25.000; mejor usar
  `repositorio.obtener_empresa(conn)["valor_hora"]`. «Valor antes» acepta 0, con lo que el ahorro nunca
  puede ser positivo.

**Página 5 (Reporte y configuración)**
- **B3.** Si un responsable se quita a sí mismo el rol (y queda otro responsable), su sesión sigue como
  responsable hasta que sale, porque `st.session_state["rol"]` no cambia. Sugerencia: si
  `sel_id == actor_id` y cambia el rol, o se desactiva, llamar `auth.cerrar_sesion()` y `st.rerun()`.
- **B4.** El formulario «Registrar nueva persona» usa `clear_on_submit=True`: si hay un error (por ejemplo,
  un PIN de 2 dígitos), se borra todo lo escrito. Sugerencia: `clear_on_submit=False`.
- **B5.** Se pueden crear dos personas con el mismo nombre; en Entrar solo se distinguen por el cargo.
  Sugerencia: avisar si el nombre ya existe.
- **B6 (menor).** «Selecciona una persona» muestra el rol técnico en minúsculas: «Laura (responsable)».

**Página 6 (Ayuda), visible también para colaboradores**
- **C1. Choca con la regla de la especificación:** el glosario muestra «Capital humano», «Capital
  estructural» y «Capital relacional», y lo ve el colaborador. La especificación pide lenguaje sencillo
  «sin términos como 'capital estructural'». Sugerencia: para colaboradores usar «Lo que saben las
  personas / Procesos y documentos / Relaciones con clientes y aliados» (`config.COMPONENTES`) o mostrar el
  glosario técnico solo si `auth.es_responsable()`. Lo mismo para `analisis.NOMBRES_TECNICOS`, si se
  muestra a colaboradores.
- **C2.** En el ejemplo numérico, el riesgo sale con punto decimal: «3.42». Debe ser «3,42»
  (`f"{r_ej:.2f}".replace(".", ",")`).
- **C3 (sugerencia).** Las fórmulas en LaTeX (con `nivel\_doc`, `S_{verificada}`, …) son pesadas para un
  colaborador; podrían ir en un `st.expander("Fórmulas (para responsables)")`.

**core/analisis.py y core/acciones.py**
- **D1.** `analisis.resumen_por_componente` hace sumas y agrupaciones de indicadores fuera de
  `core/calculos.py`. Usa `calculos.icc`, lo cual está bien, pero CLAUDE.md pide que todo cálculo viva en
  calculos.py. Es leve; si te sobra tiempo, pásame la función y la muevo yo a calculos.py.
- **D2.** `acciones.registrar_evidencia_accion` duplica `repositorio.registrar_evidencia` (ambas registran
  en la bitácora; no es un error, solo código repetido).

**Pruebas**
- **E1. Fallo intermitente:** en una corrida de la suite completa falló
  `tests/test_interfaz_gemini.py::test_acciones_crear_y_cerrar_en_interfaz` con `OSError: Truncated File Read`
  (PIL leyendo un PNG). Al repetirla pasó, y las 5 corridas siguientes de la suite también. Los nombres de
  archivo son únicos (marca de tiempo + uuid), así que sospecho que coincidió con un momento en que estabas
  escribiendo archivos. Si vuelve a pasar, revisa que el PNG de la prueba se genere completo antes de
  `procesar_archivo`.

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

## Fix integral de producción (Streamlit Cloud) — LISTO ✅

**Causa del error en el Mapa y de los usuarios viejos de Café Altura:** Streamlit Cloud conserva el proceso y
`data/` entre despliegues. La conexión cacheada con `st.cache_resource` (el código de `_abrir` no cambió) se
reutilizó, así que `db.migrar_relevo` nunca corrió sobre la base vieja: `consulta` quedó sin `especialista_id`
→ `OperationalError: no such column: c.especialista_id` → «Algo salió mal al mostrar esta pantalla».

Cambios:
- `core/db.py`: `esquema_al_dia(conn)` (revisión barata de tablas/columnas en cada recarga) y `borrar_base()`.
- `seed/escenario_demo.py`: `base_demo_obsoleta`, `especialistas_faltantes`, `nombres_empresas_demo` y
  `regenerar_base_demo`. **Decisión:** solo se borra si a la base le falta alguno de los 6 especialistas **y**
  su empresa es de una demo conocida (cualquier plantilla o el piloto). Una empresa real configurada por el
  usuario nunca se borra.
- `core/auth.py`: `preparar_base` + `conexion()` descarta la conexión cacheada si el esquema no está al día o
  la demo es obsoleta. `config.REGENERAR_DEMO_OBSOLETA` (True); `tests/conftest.py` lo apaga (las pruebas usan
  el piloto de Café a propósito) y `tests/test_produccion_claude.py` lo prueba encendido.
- `app.py`: los botones de la barra usan `on_click` (el estado sobrevive a `st.switch_page`).
- `pages/11_Configurar_empresa.py`: «Terminar» saltaba a `pages/10_Procesos.py`, que no está en
  `st.navigation` (error en producción); ahora abre la pestaña Procesos del Panel (`_panel_ir_a`).
  `fillna("—")` sobre floats → `astype(object)` (pandas 4 lo volverá error).
- `requirements.txt`: `streamlit>=1.50` (se usa `width="stretch"` en botones y gráficos).
- **Archivos de Gemini tocados a pedido del usuario:** `pages/12_Mapa_conocimiento.py` (try/except y conexión
  migrada antes de consultar) y `ui/mapa_conocimiento.py` (valores `None` tolerados; si el grafo falla, la
  tabla de consultas igual se muestra).
- Se conservan `seed/piloto_cafe.py` (fixture de ~250 pruebas, nunca se carga en producción porque existe
  `plantillas/`) y las páginas fuera de la navegación (1, 2, 4, 6, 9): están probadas y son parte del núcleo.

## Crash del chat, reinicio estricto de la base y entrenamiento por especialista — LISTO ✅

- **Causa del crash del chat:** la sesión del navegador conservaba `persona_id` / `usuario_chat_id` de la base
  vieja; al recrearla, `agregar_chat` fallaba con `FOREIGN KEY constraint failed`. Arreglo: `app.py` descarta
  la sesión si la persona ya no existe, `pages/0_Chat.py` valida `usuario_chat_id` y envía por `_enviar`
  (cualquier error se muestra como aviso, nunca tumba la pantalla) y `conversar_con_especialista` valida la persona.
- **Segundo fallo latente:** `IASinInternet` no tenía `responder_como_especialista`, así que si la IA fallaba el
  «respaldo» lanzaba `AttributeError`. Ahora existe y `relevo._llamar_ia` nunca lanza (y registra el error).
- **Reinicio estricto (pedido del usuario):** `base_demo_obsoleta` ya no mira el nombre de la empresa: si a una
  base con datos le falta cualquiera de los 6 especialistas, se borra `data/sigci.db` y se recrea.
- **Entrenamiento (`core/ia.py`, archivo de Gemini, a pedido del usuario):** `PERFILES_ENTRENAMIENTO` con el
  system prompt, alcance exclusivo, tabla de redirección y palabras clave de cada uno. `detectar_fuera_de_area`
  redirige solo si otra área tiene más coincidencias que la propia (con empate responde el consultado), con o
  sin internet; con Groq, el modelo también puede marcar `fuera_de_area`. Una redirección no se guarda como laguna.

## Cuarentena del conocimiento y 🔔 Pendientes — LISTO ✅

- **Estados (sin reconstruir la tabla del esquema):** `aprobado_autor` = en cuarentena / «Pendiente de validación»
  (`config.ESTADO_CUARENTENA`), `validado` = «Aprobado», respaldo oficial (`config.ESTADO_OFICIAL`). Rechazar =
  `devolver_procedimiento` (vuelve a borrador con motivo en la bitácora).
- **Hueco cerrado:** `documentar_proceso_en_vivo` validaba solo con la cuenta de Laura; ahora deja el proceso en cuarentena.
- `core/ia.py` filtra además por `estado` (un procedimiento no validado nunca se cita aunque llegue en la lista).
- Core: `relevo.contar_bandeja`, `responsable_para_validar`, `aprobar_desde_pendientes`, `rechazar_desde_pendientes`.
  `repositorio.lagunas_abiertas` trae el nombre del especialista.
- UI: botón `🔔 Pendientes (N)` fijo arriba en la barra (acento ámbar si N > 0) y `pages/13_Pendientes.py` →
  `ui/pendientes.py`. Guardar en «Documentar» hace `st.rerun()` para que el contador suba al instante.
- **Trabajo simultáneo con Gemini:** Gemini armó en paralelo `ui/pendientes.py`, `repositorio.marcar_laguna_atendida`
  y el seed de 18 procedimientos (14 aprobados + 4 en cuarentena; `base_demo_obsoleta` también recrea la demo si tiene
  menos de 18). Por decisión del usuario, Claude unificó: se conservan su seed, su bandeja (con «Descartar») y sus
  claves de botones, y se le agregó nadie-valida-lo-propio, motivo de rechazo, «✍️ Documentar» y la nota Beta.
  Mi `repositorio.contar_pendientes` nuevo pisaba al existente (aportes en revisión, usado por `ui/balance.py`): se quitó.
- Pruebas ajustadas a los datos nuevos (14 aprobados, Camila con respaldo, Mapa) derivando las cifras de la base.

## «Algo salió mal» sin barra lateral tras el despliegue — LISTO ✅

- **Causa:** al desplegar, la base de producción (4 procedimientos) quedó obsoleta y la regeneración intentaba
  BORRAR `data/sigci.db` mientras la conexión cacheada del despliegue anterior (y otras sesiones) la tenían
  abierta: `PermissionError` en Windows; en Linux, además, se cerraba la conexión que otras sesiones usaban.
- **Arreglo:** `regenerar_base_demo` arma la demo en una base temporal y la copia encima con `sqlite3.backup`
  (sin borrar el archivo ni cerrar conexiones). `auth.preparar_base` migra / regenera en sitio con un candado
  (`threading.Lock`) para que dos sesiones no lo hagan a la vez; `db.conexion_abierta` detecta conexiones cerradas.

## Cerebro de la empresa + base oficial (conocimiento_base/) — LISTO ✅

### Para Gemini: lista exacta de `agente_id` que usa la app (`core/config.py` → `AGENTES_IDS`)
| agente_id | Agente | Archivo |
|---|---|---|
| `aduanas` | Andrés Gómez | `conocimiento_base/aduanas.json` |
| `origen_tlc` | Camila Restrepo | `conocimiento_base/origen_tlc.json` |
| `logistica` | Mateo Vargas | `conocimiento_base/logistica.json` |
| `finanzas_divisas` | Sofía Mendoza | `conocimiento_base/finanzas_divisas.json` |
| `vistos_buenos` | Julián Ortiz | `conocimiento_base/vistos_buenos.json` |
| `negociacion` | Valentina Cruz | `conocimiento_base/negociacion.json` |
- El nombre del archivo debe ser `<agente_id>.json`; un `agente_id` distinto invalida el archivo.
- Ojo: el ejemplo del `conocimiento_base/README.md` dice `"agente_id": "aduanas_dex"`; el id real es `aduanas`.
- Validación (`core/base_oficial.validar_archivo`): `area`, `actualizado` (AAAA-MM-DD), y por ficha `id` único,
  `tema`, `pregunta_tipo`, `respuesta_md`, al menos una fuente con `titulo` y `url` (`fecha_consulta` AAAA-MM-DD),
  `normas` con `nombre`, `vigencia` = `verificado` | `requiere_verificacion`. Un archivo con errores se ignora entero.
- Al 01/12/2026 los 6 archivos cargan con 0 errores (72 fichas).

### Lógica
- **Error de «no llega a Pendientes»:** la bandeja solo listaba lagunas (`es_laguna`); una respuesta con respaldo
  nunca aparecía, y se guardaba cortada a 500 letras. Ahora toda respuesta se guarda completa con
  `estado_validacion = 'pendiente'` (migración: columnas nuevas en `consulta`).
- `core/cerebro.py`: validar / corregir y validar / descartar. Quien preguntó → `validada` (declarado); experta del
  área o responsable → `confirmada` (verificado); nadie confirma lo que corrigió; todo con bitácora (antes/después).
- **Decisión:** una pregunta casi igual a una respuesta confirmada se responde con ella y nace `confirmada`
  (hereda quién la confirmó y `respuesta_base_id`), para no pedir validar lo ya verificado.
- Orden de conocimiento del agente: Cerebro (procedimientos aprobados + respuestas validadas/confirmadas) →
  fichas oficiales (3 mejores) → conocimiento general. Solo se cita lo que de verdad se usó (con Groq, el modelo
  devuelve los ids usados). La base oficial no es conocimiento propio: esas respuestas siguen contando como vacío.
- «👤 Entrar como» en la barra lateral: define quién usa la app (contador, Pendientes y botones por persona).
- Modelo: `openai/gpt-oss-120b` ya es el más capaz disponible en Groq (los otros son más pequeños o de voz);
  respaldo `gpt-oss-20b` y `qwen3.8-27b`. `reasoning_effort` medio y temperatura 0,2.
- Las pruebas usan siempre una carpeta `conocimiento_base` temporal vacía (`tests/conftest.py`).
- Gemini tocó fuera de su carpeta: `core/especialistas.py` (corrigió «Te orientó» → «Te oriento», se conservó) y
  creó `entrega/demo_preguntas.md` (no se sube al repositorio).
