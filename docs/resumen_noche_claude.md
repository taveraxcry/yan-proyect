# Resumen de la noche: Claude Code

**Estado final (cierre con Gemini, 30/11/2026):** la suite completa (Claude + Gemini) pasa
**89 pruebas, 0 fallos, en 5 corridas seguidas** (sin pruebas intermitentes). `data/` quedó con el
**escenario demo**, listo para la demo en vivo. Historial en git (rama `main`):

```
3cf44ab Commit inicial de SIGCI (bloques 1 a 7)
0745f95 Escenario demo: acción de mejora cerrada con ahorro comprobado
505105b Interfaz: pruebas AppTest, robustez, pulido e inventario con búsqueda (tareas 3 a 6)
de7204f Rendimiento: prueba con 200 saberes (tarea 7)
3e38c86 Calidad del código en core/ (tarea 8)
d931091 Revisión cruzada de las páginas de Gemini y dos correcciones (tarea 9)
a9289e2 Cierre de la noche: data/ en escenario demo y resumen (tarea 10)
81d32ba Prueba de la demo completa de la sustentación con AppTest
0b86a8b Corrige los hallazgos de Gemini en app.py y páginas 1 a 3
(+ commit final de cierre con presentación, manual y documento de Gemini)
```

### Cierre conjunto con Gemini (después de la noche)
- **`tests/test_demo_completa.py`:** recorre con AppTest la demo exacta del guion y comprueba las cifras
  en pantalla, desde el escenario demo hasta el PDF.
- **Corregí los 4 hallazgos de Gemini en mis pantallas:**
  - la barra lateral cuenta también las evidencias de acciones por comprobar;
  - Aportar no deja archivos sueltos si un adjunto falla;
  - Inventario usa coma decimal en horas, días y la gráfica;
  - Validar tiene un respaldo cuando una evidencia no tiene nombre.
- **Gemini corrigió todos mis hallazgos sobre sus páginas** (A1–A4, B3–B6, C1–C3, D2, E1):
  - la Ayuda usa lenguaje sencillo para colaboradores y tiene una sección técnica solo para responsables;
  - no se repiten cortes mensuales en la misma fecha;
  - un ahorro negativo exige un motivo;
  - si un responsable se quita el rol a sí mismo, su sesión se cierra.
- **Gemini entregó además:**
  - `docs/presentacion_sigci.pptx` (10 diapositivas con notas del orador);
  - `docs/manual_usuario.md`;
  - `docs/documento_academico.docx`;
  - el análisis por componente en el Balance y el PDF;
  - el PDF ampliado con índice, gráfica y 7 secciones.
- **Dato técnico:** AppTest no muestra la barra lateral de `app.py` en las páginas de `pages/`. Comprobé con
  un cliente websocket contra `streamlit run` que el servidor real sí la envía, así que en el navegador se
  ve y «Salir» funciona en todas las páginas.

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

- **Hallazgos sobre los archivos de Gemini:** corrigió A1–A4, B3–B6, C1–C3 y D2. Solo queda **D1**, que
  es leve: `core/analisis.py` suma indicadores por componente fuera de `core/calculos.py`, aunque usa
  `calculos.icc`. No afecta ninguna cifra ni la demo.
- **Prueba intermitente:** resuelta. El fallo «Truncated File Read» venía de una versión temprana de una
  prueba de Gemini que usaba bytes PNG incompletos. Desde entonces: 5 corridas seguidas mías y 7 de
  Gemini, todas en verde.
- **AppTest y la barra lateral:** AppTest no muestra la barra lateral en las páginas de `pages/`, así que
  las pruebas cambian de persona abriendo otra sesión. En el navegador real la barra y «Salir» sí
  aparecen; lo comprobé contra el servidor.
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
.venv\Scripts\python -m pytest -q                      # debe decir: 89 passed
.venv\Scripts\python -m seed.escenario_demo --desde-cero   # solo si ya usaste la app
.venv\Scripts\python -m streamlit run app.py           # abre http://localhost:8501
```

1. **Entrar y bloqueo (1 min).**
   - Elige **Diana** y escribe **0000**: dice «El PIN no coincide. Te quedan 4 intentos».
   - Repite hasta 5 veces: aparece 🔒 «espera 60 segundos».
   - Elige **Laura** con **1234**: entra (el bloqueo es solo de Diana).
2. **Balance de Laura (1 min).**
   - Las 4 tarjetas dicen **8,3 %** (declarado 44,4 %), **8** (declaradas 5), **$117.425.000** y **$350.000**.
   - Hay una etiqueta «Datos ilustrativos» y, en la barra lateral, «📥 Nada pendiente por validar».
   - En el Top 5, SAB-001 tiene **$16.150.000**.
   - En **«Capital intelectual por componente»** hay barras declarado frente a verificado. Lo comprobado es
     **5,0 %** en humano, **15,0 %** en estructural y **0,0 %** en relacional.
3. **Inventario (1 min).**
   - Escribe **paola** en 🔎 Buscar: salen SAB-007, SAB-009 y SAB-011.
   - Borra la búsqueda y pulsa **⬇️ Descargar CSV**: se abre bien en Excel.
   - Haz clic en **SAB-001**: Andrés aparece ✅ Comprobado y **📈 Evolución** muestra 15,0 %.
4. **Aportar como Andrés (1,5 min).**
   - Pulsa **Salir** y entra como **Andrés**.
   - Pulsa **Algo que enseñé**. Escribe «hola» y pulsa **Enviar aporte**: avisa «mínimo 10 letras».
   - Escribe «Le enseñé a Felipe el trámite completo del DEX y certificado de origen», elige **SAB-001**,
     sube una foto (sirve un HEIC del iPhone) y envía.
   - Aparece «¡Gracias! Tu aporte quedó En revisión con 1 archivo».
   - En el menú solo hay **Aportar, Inventario y Ayuda**.
5. **Ayuda como colaborador (0,5 min).**
   - Abre **Ayuda**: las escalas tienen títulos sencillos («¿Qué tanto sabe hacer una persona? (0 a 4)»).
   - **No** aparecen «Capital estructural» ni «ICC», ni la sección 5 de modelo teórico.
6. **Validar como Laura (1,5 min).**
   - Sal y entra como **Laura**: la barra lateral dice «📥 **1** aporte por validar» y el menú «Validar (1)».
   - En **Validar** abre el aporte, mira la foto, elige **Felipe** y **2 · Lo hace solo** (el ⓘ explica la
     escala) y pulsa **Validar**.
   - Debe decir **11,0 %** (antes 8,3 %), **7** (antes 8) y **$112.675.000** (antes $117.425.000).
   - En **Balance**, SAB-001 baja a **$11.400.000** en el Top 5.
   - En **Inventario → SAB-001**, Felipe aparece ✅, la **📈 Evolución** sube a 40,0 % y la línea de
     tiempo dice «Laura validó el nivel de Felipe: sin nivel → 2 · Lo hace solo».
7. **Acciones de mejora (1 min).**
   - En **Acciones de mejora**, la acción «Estandarizar el registro de lotes…» aparece ✅ Cerrada con
     ahorro comprobado **$350.000**.
   - En **📈 Evolución mensual**, pulsa **📸 Guardar corte de este mes**. Desde ese momento la pestaña ya no
     deja guardar otro corte ese día: avisa «Ya existe un corte guardado para hoy» y ofrece
     **🔄 Actualizar corte de hoy**.
8. **Ayuda como responsable (0,5 min).** En **Ayuda** aparece la sección **«5. Indicadores del Balance y
   modelo teórico (para responsables)»**, con las fórmulas y los números con coma decimal (por ejemplo,
   31,7 %).
9. **PDF y copia (1 min).**
   - En **Reporte y configuración → Generar PDF**, descárgalo y revisa la portada: índice y sin alertas de
     huella.
   - Revisa las 7 secciones: indicadores, capital por componente, gráfica de capital en riesgo, inventario,
     huellas SHA-256 «OK», bitácora en hora de Colombia con frases legibles, y firma.
   - Pulsa **Preparar copia de seguridad (.zip)** y descárgala.
10. **Regla de responsables (0,5 min).**
    - En **Personas**, corrige a **Jorge** con rol Colaborador y guarda.
    - Intenta lo mismo con **Laura**: debe decir «Debe quedar al menos un responsable activo».
    - Vuelve a poner a Jorge como Responsable.

Al terminar, para dejar la demo como estaba: cierra la app (Ctrl+C) y ejecuta
`.venv\Scripts\python -m seed.escenario_demo --desde-cero`.
