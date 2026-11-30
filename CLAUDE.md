# SIGCI — Reglas del proyecto

La especificación completa está en `docs/especificacion.md` (esquema SQL, escalas, fórmulas, pantallas, piloto y casos de prueba). Léela antes de cambiar cualquier cosa.

## Tecnología
- Python 3.11 (código compatible con 3.11; el entorno local `.venv` usa 3.14), Streamlit reciente (con `st.audio_input`), SQLite, Plotly, fpdf2, Pillow + pillow-heif, pytest.
- Nada que dependa de internet, Firebase ni IA.

## Reglas
- Interfaz en español, con lenguaje sencillo para el colaborador (sin términos como "capital estructural").
- Las pantallas no calculan nada: todo cálculo está en `core/calculos.py` (funciones puras) y sigue exactamente las fórmulas de la especificación. Los valores de R y los umbrales del semáforo van en `core/config.py`.
- Toda escritura en la base pasa por `core/repositorio.py` y registra una entrada en la bitácora con `core/bitacora.py` (detalle = JSON con antes y después; acción: crear | modificar | adjuntar | validar | rechazar | cerrar_accion). La bitácora nunca se modifica ni se borra (triggers en el esquema).
- Esquema SQL tal cual está en la especificación.
- Los niveles verificados solo cambian al validar una evidencia, y quien valida debe ser distinto de quien la subió.
- Cada indicador se calcula dos veces: declarado y verificado.
- Valores en pesos con formato `$12.345.678`.
- Todo dato del piloto se muestra con la etiqueta "Datos ilustrativos".
- Ninguna pantalla tiene botón de borrar registros: solo "Corregir", que crea una entrada nueva.
- La carpeta tiene un espacio en el nombre: rutas siempre con `pathlib`, relativas al archivo (`core/config.py` define `BASE_DIR`).
- Paleta (rescatada de Ghost Auditory): rojo #D32F2F, amarillo #F57C00, verde #388E3C, primario #008080, acento #E5A93C, texto #0A2540.
- Lo que se reutilice de Ghost Auditory (`../ghost-auditory`, no modificarlo) se anota en el README.

## Forma de trabajo
- Bloques 1 a 8. Al terminar cada bloque: correr `pytest`, indicar el comando y lo que debe verse en el navegador, y esperar el "ok" del usuario.
- Recorte si el tiempo aprieta: bloque 8, luego grabación con `st.audio_input`, luego gráfica del balance. Nunca el núcleo (saberes, aportes con evidencia, validación, bitácora, balance y PDF).
- Entrega: 1 de diciembre de 2026.
