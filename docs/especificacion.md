Vamos a construir SIGCI desde cero en esta carpeta. Es una aplicación web para computador que permite a una pyme registrar sus saberes clave, respaldarlos con evidencias (texto, fotos y audios) y cuantificar cuánto conocimiento tiene, cuánto está protegido y cuánto le costaría perderlo en pesos colombianos. La entrego mañana 1 de diciembre, así que hay que terminarla hoy.

Ignora la referencia anterior a docs/especificacion.md: la especificación completa está en este mensaje. Guárdala tal cual en docs/especificacion.md y las reglas en CLAUDE.md.

=== DECISIONES YA TOMADAS ===
- Tecnología: Python 3.11, Streamlit (versión reciente, con st.audio_input), SQLite, Plotly, fpdf2, Pillow + pillow-heif, pytest. Nada que dependa de internet, Firebase ni IA.
- De Ghost Auditory se rescata solo:
  - La paleta, en .streamlit/config.toml y en el semáforo: rojo #D32F2F, amarillo #F57C00, verde #388E3C, primario #008080, acento #E5A93C, texto #0A2540.
  - El contador de pendientes en la barra lateral del responsable.
  - Ejemplos debajo de los botones de Aportar.
  - Líneas de firma en el PDF.
  - Mensajes cuando no hay datos.
  - Una tabla simple de "aportes validados por persona" en el Balance, sin ranking ni puntos.
  - Anótalo en el README.

=== REGLAS ===
- Interfaz en español, con lenguaje sencillo para el colaborador (sin términos como "capital estructural").
- Las pantallas no calculan nada: todo cálculo está en core/calculos.py.
- Toda escritura en la base pasa por core/repositorio.py y registra una entrada en la bitácora con core/bitacora.py. La bitácora nunca se modifica ni se borra.
- Los niveles verificados solo cambian al validar una evidencia, y quien valida debe ser distinto de quien la subió.
- Cada indicador se calcula dos veces: declarado y verificado.
- Valores en pesos con formato $12.345.678.
- Todo dato del piloto se muestra con la etiqueta "Datos ilustrativos".
- Ninguna pantalla tiene botón de borrar registros: solo "Corregir", que crea una entrada nueva.
- La carpeta tiene un espacio en el nombre: usa rutas relativas al archivo (pathlib) para que funcione igual.

=== ROLES ===
- Responsable (gerente o jefe): configura la empresa y las personas, crea y edita saberes, valida, ve el balance y genera el PDF.
- Colaborador: registra aportes con texto, fotos y audios, ve sus aportes y consulta el inventario.
- Se entra eligiendo el nombre y escribiendo un PIN de 4 dígitos, guardado con hash.

=== ESTRUCTURA ===
app.py (Entrar + Balance)
pages/1_Aportar.py
pages/2_Inventario.py
pages/3_Validar.py
pages/4_Acciones.py
pages/5_Reporte_y_configuracion.py
core/config.py, db.py, repositorio.py, bitacora.py, calculos.py, evidencias.py, auth.py, reporte_pdf.py
seed/piloto_cafe.py
tests/test_calculos.py
data/ (sigci.db + evidencias/, se crea al iniciar)
requirements.txt, README.md, .streamlit/config.toml

=== ESQUEMA SQL (úsalo tal cual) ===
```sql
CREATE TABLE empresa (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, sector TEXT, num_empleados INTEGER,
  valor_hora REAL NOT NULL DEFAULT 25000, costo_dia_parada REAL NOT NULL DEFAULT 1500000,
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE persona (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, cargo TEXT, area TEXT,
  rol TEXT NOT NULL CHECK (rol IN ('responsable','colaborador')), pin_hash TEXT NOT NULL,
  autoriza_datos INTEGER NOT NULL DEFAULT 0, activo INTEGER NOT NULL DEFAULT 1,
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE saber (id INTEGER PRIMARY KEY, codigo TEXT UNIQUE NOT NULL, nombre TEXT NOT NULL, descripcion TEXT,
  area TEXT, componente TEXT CHECK (componente IN ('humano','estructural','relacional')),
  criticidad INTEGER NOT NULL CHECK (criticidad BETWEEN 1 AND 5),
  horas_aprendizaje REAL NOT NULL DEFAULT 0, dias_parada REAL NOT NULL DEFAULT 0,
  nivel_doc_declarado INTEGER NOT NULL DEFAULT 0 CHECK (nivel_doc_declarado BETWEEN 0 AND 3),
  nivel_doc_verificado INTEGER NOT NULL DEFAULT 0 CHECK (nivel_doc_verificado BETWEEN 0 AND 3),
  estado TEXT NOT NULL DEFAULT 'activo', creado_por INTEGER REFERENCES persona(id),
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE dominio (id INTEGER PRIMARY KEY, saber_id INTEGER NOT NULL REFERENCES saber(id),
  persona_id INTEGER NOT NULL REFERENCES persona(id), nivel INTEGER NOT NULL CHECK (nivel BETWEEN 0 AND 4),
  verificado INTEGER NOT NULL DEFAULT 0, actualizado_en TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (saber_id, persona_id));
CREATE TABLE aporte (id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL REFERENCES persona(id),
  tipo TEXT NOT NULL, descripcion TEXT NOT NULL, saber_id INTEGER REFERENCES saber(id),
  estado TEXT NOT NULL DEFAULT 'en_revision' CHECK (estado IN ('en_revision','validado','rechazado')),
  comentario_revision TEXT, creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE evidencia (id INTEGER PRIMARY KEY, saber_id INTEGER REFERENCES saber(id),
  aporte_id INTEGER REFERENCES aporte(id),
  tipo_archivo TEXT NOT NULL CHECK (tipo_archivo IN ('foto','audio','texto')),
  nombre_original TEXT, ruta TEXT, sha256 TEXT, tamano_bytes INTEGER,
  soporte TEXT NOT NULL DEFAULT 'soportado' CHECK (soporte IN ('soportado','verificado')),
  subido_por INTEGER REFERENCES persona(id), creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE bitacora (id INTEGER PRIMARY KEY, fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  persona_id INTEGER REFERENCES persona(id), accion TEXT NOT NULL, entidad TEXT NOT NULL,
  entidad_id INTEGER, detalle TEXT);
CREATE TRIGGER bitacora_sin_cambios BEFORE UPDATE ON bitacora
BEGIN SELECT RAISE(ABORT, 'La bitacora no se puede modificar'); END;
CREATE TRIGGER bitacora_sin_borrado BEFORE DELETE ON bitacora
BEGIN SELECT RAISE(ABORT, 'La bitacora no se puede borrar'); END;
CREATE TABLE accion_mejora (id INTEGER PRIMARY KEY, saber_id INTEGER REFERENCES saber(id),
  descripcion TEXT NOT NULL, responsable_id INTEGER REFERENCES persona(id), fecha_inicio TEXT, fecha_fin TEXT,
  indicador TEXT, unidad TEXT, valor_antes REAL, valor_despues REAL, valor_unitario_cop REAL,
  estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','en_curso','cerrada')),
  evidencia_id INTEGER REFERENCES evidencia(id));
CREATE TABLE corte_mensual (id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, icc_declarado REAL,
  icc_verificado REAL, dependencias INTEGER, capital_riesgo REAL, ahorro REAL);
```
- detalle de la bitácora = JSON con valores antes y después.
- accion en la bitácora: crear | modificar | adjuntar | validar | rechazar | cerrar_accion.

=== ESCALAS ===
- Dominio por persona (0-4): 0 no lo sabe, 1 lo hace con ayuda, 2 lo hace solo, 3 lo hace y resuelve problemas, 4 puede enseñarlo.
- Documentación del saber (0-3): 0 solo en la cabeza de alguien, 1 notas sueltas, 2 procedimiento escrito, 3 procedimiento probado por otra persona.
- Soporte: declarado (sin archivo) y soportado (con archivo) cuentan solo en el índice declarado. Verificado (validado por un responsable distinto de quien lo subió) cuenta en ambos índices.

=== FÓRMULAS (core/calculos.py, funciones puras) ===
- n = personas con nivel >= 2. Para la versión verificada, solo cuentan los dominios con verificado = 1.
- Respaldo R(n): 0 → 0; 1 → 0,3; 2 → 0,8; 3 o más → 1,0.
- D = nivel_doc / 3 (declarado o verificado, según el índice).
- Solidez S = (R + D) / 2 × 100.
- Riesgo = criticidad × (1 − S/100). Semáforo: ≥ 3 rojo, 1,5 a 3 amarillo, < 1,5 verde.
- Exposición E = horas_aprendizaje × valor_hora + dias_parada × costo_dia_parada.
- Capital en riesgo CR = E × (1 − S_verificada/100).
- ICC (conocimiento respaldado, %) = Σ(criticidad × S) / Σ criticidad, declarado y verificado. Si Σ criticidad = 0, devuelve 0.
- Dependencias críticas = saberes con criticidad >= 4 y n verificado <= 1. Muestra también la versión declarada.
- Capital en riesgo total = Σ CR.
- Ahorro comprobado = Σ (valor_antes − valor_despues) × valor_unitario_cop de las acciones cerradas con evidencia verificada.
- Los valores de R y los umbrales del semáforo van en core/config.py.

=== PANTALLAS ===
0. Entrar: nombre + PIN.
1. Balance (responsable, en app.py):
   - 4 tarjetas: ICC declarado vs. verificado, dependencias críticas, capital en riesgo total, ahorro comprobado.
   - Top 5 de saberes por capital en riesgo.
   - Gráfica Plotly de capital en riesgo por saber.
   - Tabla de aportes validados por persona.
   - Aviso de aportes por validar.
   El colaborador va directo a Aportar.
2. Aportar:
   - Pregunta "¿Qué quieres compartir hoy?" con 4 botones, cada uno con un ejemplo debajo: Algo que sé hacer, Una solución, Una mejora, Algo que enseñé.
   - Descripción, saber relacionado opcional, carga de fotos (jpg, png, heic) y audios (m4a, mp3, wav), y grabación con st.audio_input.
   - El aporte queda "En revisión".
3. Inventario:
   - Tabla de saberes con semáforo y filtros por área y componente.
   - Al abrir un saber, su hoja de vida: datos, personas con nivel y si está verificado, evidencias con vista previa de fotos y reproductor de audio, y línea de tiempo de la bitácora.
   - Solo el responsable crea y edita saberes y asigna personas.
4. Validar (responsable):
   - Lista de aportes y evidencias en revisión, con st.expander.
   - Al validar, elige qué cambia (nivel de dominio de una persona o nivel de documentación del saber) y la evidencia pasa a verificado.
   - Al rechazar, pide comentario.
   - Nadie valida lo que subió.
5. Acciones de mejora (opcional, bloque 8): responsable, fechas, indicador, valor antes y después, valor unitario y evidencia. Al cerrar, calcula el ahorro.
6. Reporte y configuración:
   - Datos de la empresa y personas, con casilla de autorización de datos (Ley 1581 de 2012).
   - Botón de PDF con fpdf2: portada, los 4 indicadores, inventario con solidez y riesgo, bitácora con la huella SHA-256 de cada evidencia y líneas de firma.
   - Al generar el PDF verifica que cada archivo conserve su huella y marca los que no coincidan.

=== EVIDENCIAS ===
Guardar en data/evidencias/<codigo_saber>/ (o data/evidencias/sin_saber/), convertir HEIC a JPG con pillow-heif, calcular SHA-256, máximo 20 MB por archivo, y registrar todo en la bitácora.

=== DATOS PILOTO (seed/piloto_cafe.py) — Café Altura S.A.S., datos ilustrativos ===
Empresa: exportadora de café especial, 9 empleados, valor_hora 25000, costo_dia_parada 1500000.

Personas (PIN 1234 todas, autoriza_datos = 1):
- Laura: gerente, responsable.
- Andrés: comercio exterior.
- Marcela: catadora.
- Jorge: jefe de producción, responsable.
- Camilo: operario de tostión.
- Diana: bodega.
- Paola: contadora.
- Felipe: asistente administrativo.
- Luis: operario de trilla.
Todos los que no se marcan como responsables son colaboradores.

Saberes (código | nombre | componente | criticidad | dominio | doc declarado | horas | días):
- SAB-001 | Tramitar la exportación (DEX y certificado de origen) | estructural | 5 | Andrés 4 | 1 | 160 | 10
- SAB-002 | Catar y calificar lotes con protocolo SCA | humano | 5 | Marcela 4 | 0 | 300 | 5
- SAB-003 | Negociar precio y condiciones con compradores internacionales | relacional | 5 | Laura 4, Andrés 1 | 0 | 400 | 15
- SAB-004 | Calibrar la tostadora para el perfil de exportación | humano | 4 | Camilo 3, Jorge 2 | 1 | 80 | 3
- SAB-005 | Mantener la trazabilidad de lotes por finca | estructural | 4 | Jorge 3, Diana 2 | 2 | 40 | 2
- SAB-006 | Comprar café pergamino a productores | relacional | 4 | Laura 3, Jorge 2 | 1 | 120 | 5
- SAB-007 | Mantener las certificaciones orgánica y de comercio justo | estructural | 4 | Paola 3 | 1 | 100 | 7
- SAB-008 | Coordinar contenedores con la naviera y el agente de carga | relacional | 4 | Andrés 3 | 2 | 60 | 4
- SAB-009 | Liquidar nómina y seguridad social | estructural | 3 | Paola 4 | 2 | 40 | 2
- SAB-010 | Controlar el inventario de bodega | estructural | 3 | Diana 3, Luis 2, Felipe 2 | 2 | 20 | 1
- SAB-011 | Emitir facturación electrónica | estructural | 3 | Paola 3, Felipe 2 | 3 | 16 | 1
- SAB-012 | Hacer el mantenimiento de la trilladora | humano | 3 | Luis 3 | 0 | 60 | 4

Notas del piloto:
- Al empezar, nada está verificado: todos los dominios con verificado = 0 y nivel_doc_verificado = 0.
- El seed también escribe en la bitácora la creación de cada registro.

=== CASOS DE PRUEBA ===
- CP-01: S con n=1 y doc=1 = 31,7 %.
- CP-02: S con n=2 y doc=3 = 90 %.
- CP-03: CR de SAB-001 con S verificada 31,7 % = 12.983.333 (±1).
- CP-04: ICC con criticidad total 0 = 0, sin error.
- CP-05: una foto HEIC se guarda como JPG y se ve.
- CP-06: un audio M4A se reproduce.
- CP-07: UPDATE o DELETE sobre la bitácora da error.
- CP-08: un colaborador no puede validar su propio aporte.
- CP-09: validar un aporte que sube un nivel cambia el ICC verificado y el capital en riesgo, y queda en la bitácora.
- CP-10: si se altera un archivo de evidencia, el PDF lo marca.

=== CÓMO TRABAJAMOS ===
Construye por bloques. Al terminar cada bloque: corre pytest, dime el comando y lo que debo ver en el navegador, y espera mi "ok" antes de seguir. Si el tiempo aprieta, recorta en este orden: bloque 8, grabación con st.audio_input, gráfica del balance. Nunca recortes el núcleo: saberes, aportes con evidencia, validación, bitácora, balance y PDF.

- Bloque 1 – Base: estructura, requirements.txt, .streamlit/config.toml, core/config.py, db.py, bitacora.py, repositorio.py, calculos.py, tests (CP-01 a CP-04, CP-07), seed y un app.py mínimo que muestre que la base cargó.
- Bloque 2 – Entrar e Inventario con hoja de vida.
- Bloque 3 – Aportar y evidencias (CP-05, CP-06).
- Bloque 4 – Validar (CP-08, CP-09).
- Bloque 5 – Balance.
- Bloque 6 – Reporte PDF y configuración (CP-10).
- Bloque 7 – Prueba completa: borra data/, carga el piloto, recorre el flujo (Andrés le enseña el trámite de exportación a Felipe, sube la foto de la lista de asistencia, Laura lo valida y baja el capital en riesgo), ejecuta CP-01 a CP-10, corrige y escribe el README.
- Bloque 8 – Solo si sobra tiempo: acciones de mejora, evolución mensual (corte_mensual), copia de seguridad en .zip y búsqueda.

Empieza por el Bloque 1.
