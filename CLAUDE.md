# Relevo (antes SIGCI) — Reglas del proyecto

Especificaciones:
- `docs/especificacion.md`: base SIGCI (esquema SQL, escalas, fórmulas, pantallas, piloto y casos de prueba). Sigue vigente.
- `docs/especificacion_relevo.md`: transformación a **Relevo** (mentores que transfieren su conocimiento a aprendices con ayuda de IA, bono y reducción del riesgo en pesos). Léela antes de cambiar cualquier cosa.
- El estado SIGCI quedó en el tag `v1-sigci`.

## Tecnología
- Python 3.11 (código compatible con 3.11; el entorno local `.venv` usa 3.14), Streamlit reciente (con `st.audio_input`, `st.chat_message`, `st.chat_input`), SQLite, Plotly, fpdf2, Pillow + pillow-heif, pytest.
- La IA (core/ia.py, de Gemini) usa Groq si hay `GROQ_API_KEY` en `st.secrets` o en el entorno; si no, funciona en modo sin internet. La app y todas las pruebas deben funcionar **sin internet**.

## Nombre
- `NOMBRE_APP = "Relevo"` y `LEMA = "Que el conocimiento no se vaya con la persona"` están en `core/config.py`. Todo texto visible usa esas constantes.

## Reglas (se mantienen las de SIGCI)
- Interfaz en español, con lenguaje sencillo para el colaborador (sin términos como "capital estructural"). Tono cálido en el Café ("Cuéntame…").
- Las pantallas no calculan nada: todo cálculo está en `core/calculos.py` (funciones puras) y sigue exactamente las fórmulas de la especificación. Los valores de R y los umbrales del semáforo van en `core/config.py`. Incluye `reduccion_riesgo`, `bono` e `indicadores_relevo`.
- Toda escritura en la base pasa por `core/repositorio.py` (o `core/relevo.py`, que usa el repositorio) y registra una entrada en la bitácora con `core/bitacora.py` (detalle = JSON con antes y después). La bitácora nunca se modifica ni se borra (triggers en el esquema).
- Esquema SQL de la especificación tal cual, más las tablas y columnas de Relevo agregadas con una **migración que no borra datos** (`core/db.py`).
- Los niveles verificados solo cambian al validar una evidencia (o al completar un relevo: prueba aprobada + confirmación del mentor), y quien valida debe ser distinto de quien la subió. Nadie valida lo propio.
- Mentor y aprendiz no son roles: son papeles dentro de cada relevo. Roles fijos: responsable y colaborador.
- Pacto (Ley 1581 de 2012): nadie usa la app sin aceptarlo; se guarda `acepta_pacto`, la fecha y la entrada en la bitácora.
- Procedimientos versionados: una versión nueva crea una fila nueva; nunca se edita la anterior.
- Cada indicador se calcula dos veces: declarado y verificado.
- Valores en pesos con formato `$12.345.678`.
- Todo dato del piloto se muestra con la etiqueta "Datos ilustrativos".
- Ninguna pantalla tiene botón de borrar registros: solo "Corregir", que crea una entrada nueva.
- La carpeta tiene un espacio en el nombre: rutas siempre con `pathlib`, relativas al archivo (`core/config.py` define `BASE_DIR`).
- Paleta (rescatada de Ghost Auditory): rojo #D32F2F, amarillo #F57C00, verde #388E3C, primario #008080, acento #E5A93C, texto #0A2540.

## Reparto de archivos (trabajo en paralelo con Gemini)
- **Claude:** app.py, core/config.py, db.py, repositorio.py, bitacora.py, calculos.py, auth.py, relevo.py, seed/, pages 1 (Mis relevos), 2 (Café), 4 (Simulacro), 5 (Inventario), 6 (Validar), 7 (Relevos), tests/test_calculos.py, test_relevo.py, test_interfaz_claude.py, test_demo_completa.py, test_rendimiento_claude.py, requirements.txt, .streamlit/, CLAUDE.md, docs/especificacion_relevo.md, docs/notas_claude.md, docs/resumen_*_claude.md.
- **Gemini (no editar):** core/ia.py, evidencias.py, reporte_pdf.py, certificado.py, analisis.py, acciones.py, respaldo.py, ui/, pages 3 (Asistente), 8 (Reporte y configuración), 9 (Ayuda), sus tests, README.md y el resto de docs/.
- Avisos a Gemini en `docs/notas_claude.md`; leer `docs/notas_gemini.md` al empezar cada parte.

## Forma de trabajo
- Por partes; después de cada una: correr la suite completa y hacer commit (solo Claude usa git; los commits incluyen los archivos de Gemini tal como estén).
- Decisiones autónomas: la opción más simple, anotada en `docs/notas_claude.md`.
- Nunca recortar el núcleo: saberes, relevo completo (café → procedimiento → validación → simulacro → confirmación → bono), bitácora, balance y PDF.
