# Resumen de la noche: Claude Code

Las 10 tareas están completas. La suite completa (mía y de Gemini) pasa: **84 pruebas, 0 fallos**.
`data/` quedó con el **escenario demo**, listo para la demo en vivo.
Historial en git (rama `main`): un commit por tarea.

```
3cf44ab Commit inicial de SIGCI (bloques 1 a 7)
0745f95 Escenario demo: acción de mejora cerrada con ahorro comprobado
505105b Interfaz: pruebas AppTest, robustez, pulido e inventario con búsqueda (tareas 3 a 6)
de7204f Rendimiento: prueba con 200 saberes (tarea 7)
3e38c86 Calidad del código en core/ (tarea 8)
d931091 Revisión cruzada de las páginas de Gemini y dos correcciones (tarea 9)
(+ commit final de cierre con este resumen)
```

---

## a) Qué hice

1. **Control de versiones.** `git init`, `.gitignore` (`.venv/`, `data/`, `__pycache__/`, `*.pyc`,
   `.pytest_cache/`) y un commit por tarea. Configuré `core.autocrlf=false` para no alterar los finales de
   línea de los archivos de Gemini. Los commits incluyen sus archivos tal como estaban.
2. **Escenario demo con ahorro.** Agregué la acción «Estandarizar el registro de lotes por finca con una
   planilla única» (SAB-005, responsable Jorge). Las horas al mes buscando datos de lotes bajan de 20 a 6,
   a $25.000 la hora: **$350.000 de ahorro comprobado**. Está cerrada y su evidencia la comprobó Laura.
   Actualicé la prueba de cifras y las notas para Gemini.
3. **Pruebas de interfaz** (`tests/test_interfaz_claude.py`, 10 pruebas con AppTest):
   - entrar con PIN correcto, incorrecto y mal escrito;
   - bloqueo tras 5 errores;
   - el colaborador no ve Validar ni Acciones, y el responsable sí;
   - enviar un aporte, incluido el rechazo de una descripción corta;
   - validar desde Validar;
   - rechazar con comentario obligatorio;
   - el responsable no ve botones en su propio aporte;
   - abrir la hoja de vida desde Inventario;
   - buscar en Inventario por persona y sin tildes.
4. **Robustez** (`app.py`, páginas 1 a 3):
   - **Bloqueo de 1 minuto tras 5 PIN errados**, por persona, con aviso de intentos restantes.
   - **Validación de campos** con mensajes en español:
     - PIN de 4 números;
     - descripción de 10 a 2000 letras;
     - hasta 10 archivos y máximo 20 MB por archivo, con formato permitido; se revisan **antes** de
       guardar, así no quedan archivos sueltos;
     - nombre del saber con al menos 3 letras, y «Otra área» con nombre;
     - comentario de rechazo con al menos 5 letras.
   - **Ningún traceback:** `app.py` envuelve todas las páginas (también las de Gemini) y muestra un mensaje
     amigable; el detalle queda en la consola. Además, `.streamlit/config.toml` tiene
     `showErrorDetails = "none"`.
   - **Estados vacíos** en todas las listas: mis aportes, bandeja, evidencias sueltas, inventario,
     búsqueda sin resultados, personas, evidencias, evolución y línea de tiempo.
5. **Pulido:**
   - ayudas (`help=`) que explican en lenguaje sencillo las escalas de dominio (0–4), documentación (0–3),
     criticidad, «declarado frente a comprobado» y el semáforo;
   - confirmaciones claras después de cada acción (mensaje y aviso emergente que sobreviven al recargar);
   - la paleta del tema en todas las gráficas;
   - revisión de ortografía.
6. **Inventario:**
   - **búsqueda** por palabra, área o persona, sin tildes ni mayúsculas (RF-20), con
     `repositorio.buscar_saberes`;
   - botón **⬇️ Descargar CSV** (separador `;` y coma decimal, para Excel en español), con los saberes
     visibles;
   - pestaña **📈 Evolución** en la hoja de vida: la solidez comprobada y la declarada en el tiempo,
     reconstruidas desde la bitácora con la función pura `calculos.evolucion_solidez`, que tiene pruebas.
7. **Rendimiento** (`tests/test_rendimiento_claude.py`): con **200 saberes**, los cálculos tardan unos 5 ms
   y las pantallas Balance e Inventario unos 0,1 s (el límite era 2 s). No hizo falta optimizar.
8. **Calidad:**
   - docstrings en español y type hints en todas las funciones de `core/` que son mías;
   - eliminé el alias duplicado `modificar_saber`;
   - pyflakes no reporta nada;
   - todas mis escrituras pasan por `repositorio.py` y la bitácora.
9. **Revisión cruzada** de las páginas 4, 5 y 6 y de `core/analisis.py`, con AppTest y lectura del código.
   Los hallazgos están en `docs/notas_claude.md`. Dos los corregí en mis archivos:
   - siempre debe quedar **al menos un responsable activo**; antes se podía dejar la empresa sin nadie que
     validara;
   - la etiqueta **«Datos ilustrativos» no desaparece** si se renombra la empresa del piloto.
10. **Cierre:** `python -m seed.escenario_demo --desde-cero`, suite completa, prueba de humo de todas las
    páginas sobre la base real y este resumen.

## b) Decisiones que tomé (sin preguntarte)

- **Valor unitario de la acción del escenario:** $25.000, igual al valor hora de la empresa, porque el
  indicador está en horas.
- **Varios commits juntos:** las tareas 3 a 6 quedaron en un solo commit, porque las pruebas de interfaz
  necesitaban las claves de widgets que agregué al pulir las pantallas.
- **Bloqueo de PIN:** queda en la memoria del servidor y es por persona (no por navegador). Así no se
  salta abriendo otra pestaña. Se reinicia si se reinicia la app.
- **Evolución de la solidez:** si varios cambios ocurren en el mismo segundo (por ejemplo, la carga del
  escenario), la gráfica muestra solo el estado final de ese segundo, para no repetir fechas.
- **«Ayuda»** (página de Gemini) aparece en el menú de ambos roles.
- **`showErrorDetails = "none"`** también oculta trazas en las páginas de Gemini. El detalle queda en la
  consola donde corre Streamlit.
- **CSV:** separador `;`, coma decimal y codificación UTF-8 con BOM, para que Excel en español lo abra bien.
- **Descripción mínima de 10 letras en Aportar:** la validé en la pantalla, no en el repositorio, para no
  romper las pruebas de Gemini, que usan textos cortos.
- **Dependencia de Gemini:** `python-docx` solo la usa él para generar `docs/documento_academico.docx`, así
  que no la agregué a `requirements.txt` (la app no la necesita).

## c) Cifras finales del Balance (Datos ilustrativos)

| Momento | Conocimiento respaldado (comprobado / declarado) | Dependencias críticas (comprobadas / declaradas) | Capital en riesgo (comprobado / declarado) | Ahorro comprobado |
|---|---|---|---|---|
| **Antes de la demo** (escenario cargado) | **8,3 %** / 44,4 % | **8** / 5 | **$117.425.000** / $83.515.000 | **$350.000** |
| **Después de la demo** (Laura valida a Felipe en SAB-001, nivel 2) | **11,0 %** / 47,0 % | **7** / 4 | **$112.675.000** / $78.765.000 | **$350.000** |

- **Efecto de la demo:** +2,7 puntos de conocimiento respaldado, una dependencia crítica menos y
  **−$4.750.000** de capital en riesgo.
- **SAB-001:** la solidez comprobada pasa de 15,0 % a 40,0 %, y su capital en riesgo de $16.150.000 a
  $11.400.000.
- La prueba `test_escenario_demo_y_demo_en_vivo` fija estas cifras.

## d) Problemas conocidos

- **Pendientes en archivos de Gemini** (detalle en `docs/notas_claude.md`, sección «Revisión cruzada»):
  - A1: cortes mensuales duplicados en la misma fecha;
  - A2: se acepta un ahorro negativo y «Valor después» arranca en 0;
  - A3: no dice dónde se comprueba la evidencia de una acción;
  - A4: valor unitario fijo en 25.000;
  - B3: el rol de la sesión no se actualiza si alguien se quita el rol a sí mismo;
  - B4: el formulario de nueva persona se borra si hay un error;
  - B5: se permiten nombres duplicados;
  - **C1: la Ayuda muestra «Capital estructural» a los colaboradores**, contra la regla de la especificación;
  - C2: decimal con punto («3.42»);
  - D1: `analisis.py` hace sumas fuera de `calculos.py`.

  Ninguno rompe la demo.
- **Prueba intermitente de Gemini:** `test_interfaz_gemini.py::test_acciones_crear_y_cerrar_en_interfaz`
  falló una vez con «Truncated File Read» y pasó en todas las corridas siguientes. Lo más probable es que
  coincidiera con una edición suya en paralelo.
- **Versión de Python:** el entorno `.venv` usa Python 3.14.8 (el único instalado) con Streamlit 1.67. El
  código es compatible con 3.11.
- **Carga de archivos sin cobertura de AppTest:** AppTest no puede simular la carga de archivos. Las fotos
  HEIC y los audios están cubiertos con pruebas directas de `evidencias.py` y `repositorio.py`
  (CP-05 y CP-06), no por la pantalla.
- **Audio M4A:** se reproduce en Chrome y Edge. Otros navegadores dependen de sus códecs.
- **`data/` sin control de versiones:** está en `.gitignore`. Para volver al estado de la demo, cierra la
  app y ejecuta `.venv\Scripts\python -m seed.escenario_demo --desde-cero`.

## e) Lista de verificación de 10 minutos en el navegador

Antes de empezar, en PowerShell, desde la carpeta del proyecto:
```powershell
.venv\Scripts\python -m pytest -q                      # debe decir: 84 passed
.venv\Scripts\python -m streamlit run app.py           # abre http://localhost:8501
```

1. **Entrar y bloqueo (1 min).**
   - Elige **Diana** y escribe **0000**: dice «El PIN no coincide. Te quedan 4 intentos».
   - Repite hasta 5 veces: aparece 🔒 «espera 60 segundos».
   - Elige **Laura** con **1234**: entra (el bloqueo es solo de Diana).
2. **Balance de Laura (1 min).**
   - Las 4 tarjetas dicen **8,3 %**, **8**, **$117.425.000** y **$350.000**.
   - Debajo están el Top 5, la gráfica de barras y la tabla de aportes validados por persona.
   - Hay una etiqueta «Datos ilustrativos» y, en la barra lateral, «📥 Nada pendiente por validar».
3. **Inventario (1,5 min).**
   - Escribe **paola** en 🔎 Buscar: salen SAB-007, SAB-009 y SAB-011.
   - Borra la búsqueda y pulsa **⬇️ Descargar CSV**: se abre bien en Excel.
   - Haz clic en la fila **SAB-001**: en «👥 Quién lo sabe», Andrés aparece ✅ Comprobado.
   - En **📈 Evolución** hay una gráfica con la línea comprobada en 15,0 %.
4. **Aportar como Andrés (1,5 min).**
   - Pulsa **Salir** y entra como **Andrés**.
   - Pulsa **Algo que enseñé**. Escribe «hola» y pulsa **Enviar aporte**: avisa «mínimo 10 letras».
   - Escribe «Le enseñé a Felipe a tramitar el DEX y el certificado de origen», elige **SAB-001**, sube una
     foto (sirve un HEIC del iPhone) y envía.
   - Aparece «¡Gracias! Tu aporte quedó En revisión con 1 archivo», y abajo, en Mis aportes, el aporte con ⏳.
   - En el menú solo hay Aportar, Inventario y Ayuda.
5. **Validar como Laura (1,5 min).**
   - Sal y entra como **Laura**: la barra lateral dice «📥 1 aporte por validar».
   - En **Validar (1)** abre el aporte y mira la foto.
   - Cambia la persona a **Felipe** y el nivel a **2 · Lo hace solo**; pasa el cursor por el ⓘ para ver la
     escala explicada.
   - Pulsa **Validar**. Debe decir **11,0 %** (antes 8,3 %), **7** (antes 8) y **$112.675.000**
     (antes $117.425.000).
6. **Efecto en el Inventario (0,5 min).**
   - En SAB-001, Felipe aparece ✅ Comprobado y la foto ✅ Comprobada.
   - **📈 Evolución** sube a **40,0 %**.
   - La **🕒 Línea de tiempo** dice «Laura validó el nivel de Felipe: sin nivel → 2 · Lo hace solo».
7. **Rechazo y regla de autoría (1 min).**
   - Como Laura, en **Aportar** envía «Negocio el precio con el comprador de Japón» con SAB-003.
   - En **Validar** verás «Este aporte es tuyo: debe validarlo otro responsable».
   - Sal y entra como **Jorge**. En Validar, pulsa **Rechazar** sin comentario: avisa que falta el
     comentario. Escribe uno y rechaza: dice «Aporte devuelto a Laura».
8. **Acciones (0,5 min).** En **Acciones de mejora** aparece la acción «Estandarizar el registro de lotes…»
   como ✅ Cerrada, con ahorro comprobado **$350.000**.
9. **PDF y copia (1 min).**
   - En **Reporte y configuración**, pulsa **Generar PDF** y descárgalo.
   - Revisa la portada sin alertas, los 4 indicadores, el inventario, las huellas SHA-256 «OK» y las firmas.
   - Pulsa **Preparar copia de seguridad (.zip)** y descárgala.
10. **Regla de responsables (0,5 min).**
    - En **Personas**, corrige a **Jorge** con rol Colaborador y guarda.
    - Luego intenta lo mismo con **Laura**: debe decir «Debe quedar al menos un responsable activo».
    - Vuelve a poner a Jorge como Responsable.

Al terminar, para dejar la demo como estaba: cierra la app (Ctrl+C) y ejecuta
`.venv\Scripts\python -m seed.escenario_demo --desde-cero`.
