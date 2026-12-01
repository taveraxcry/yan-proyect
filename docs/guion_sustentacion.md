# Guion de sustentación — Relevo (10 minutos)

> *Que el conocimiento no se vaya con la persona*  
> **Expositor:** Federico Tavera Toro  
> **Empresa de demostración:** [EMPRESA DEMO] (*Datos ilustrativos* — seleccionable entre las 5 plantillas sectoriales en `plantillas/`)  
> **Duración total:** 10 minutos (6 min presentación + 3 min demostración en vivo + 1 min cierre)

---

## Estructura de diapositivas (10 diapositivas)

| # | Título de la diapositiva | Tiempo | Mensaje clave |
| :---: | --- | :---: | --- |
| 1 | **Portada: Relevo** | 0:30 | Gestión de Capital Intelectual, Mapa de Procesos y Transferencia de Conocimiento para cualquier pyme. |
| 2 | **El problema en las pymes** | 0:50 | El conocimiento crítico vive en pocas personas (en manufactura, salud, comercio, tecnología o agroindustria); si alguien falta, la operación se detiene. |
| 3 | **Propuesta de Relevo** | 0:45 | Pacto de confianza (Ley 1581), ciclo mentor→aprendiz asistido por IA o sin internet, mapa de procesos con cobertura y bono por riesgo eliminado. |
| 4 | **Marco teórico aplicado** | 0:45 | **Intellectus** (mapa de procesos como Capital Estructural), **Skandia** (balance económico), **Sveiby** (estabilidad/riesgo) y **SECI** (Nonaka y Takeuchi). |
| 5 | **Metodología y cobertura de procesos** | 0:55 | Solidez $S$, Riesgo, Capital en Riesgo $CR$ en COP, bono del mentor y 4 niveles de cobertura por paso (`sin_respaldo`, `declarado`, `documentado`, `probado`). |
| 6 | **Arquitectura y 5 plantillas sectoriales** | 0:45 | Python + Streamlit + SQLite + Groq/sin internet; bitácora inmutable, SHA-256 y 5 plantillas listas (exportadora, taller CNC, odontología, ferretería, software). |
| 7 | **Escenario [EMPRESA DEMO] (*Datos ilustrativos*)** | 0:45 | Balance inicial: brecha declarado vs. verificado, análisis por componente y mapa de procesos mostrando el paso más débil. |
| 8 | **Demostración en vivo (una conversación)** | 3:00 | Todo ocurre en el chat: Café del mentor → validación → pregunta del aprendiz citando al mentor → simulacro → confirmación → gerente pregunta al chat y revisa el Panel. |
| 9 | **Pruebas y verificación** | 0:45 | Suite automatizada en `pytest` (CP-01 a CP-10, 5 plantillas sectoriales, IA offline, certificado PDF, AppTest de interfaz). |
| 10 | **Conclusiones y trabajo futuro** | 0:50 | Herramienta aplicable a cualquier pyme, transparente y auditable; próximo paso: piloto real de 3–6 meses. |

---

## Guion paso a paso

### Minutos 0:00 – 2:50 · Problema, objetivos y sustento teórico (Diapositivas 1–4)
- **Apertura (0:30):** *"Buenos días. Presento SIGCI, un sistema web local diseñado para que una pyme gestione y cuantifique su capital intelectual en indicadores claros y en pesos colombianos."*
- **Problema (0:50):** *"En una pyme de 10 o 15 personas, procesos vitales como exportar, catar un lote o calibrar una máquina suelen depender de una sola persona. Además, cuando se hacen diagnósticos con encuestas, lo que la empresa dice saber rara vez está respaldado con evidencias."*
- **Solución y marco teórico (1:30):** *"SIGCI adapta los modelos de Intellectus, Skandia y Sveiby a la realidad pyme: clasifica saberes en lenguaje cotidiano, exige evidencias reales con huella SHA-256 y calcula siempre dos versiones de cada indicador: lo declarado y lo verificado."*

### Minutos 2:50 – 5:20 · Fórmulas, arquitectura y diagnóstico del piloto (Diapositivas 5–7)
- **Fórmulas (1:00):** *"Cada saber mide cuántas personas lo hacen solas ($n \ge 2$) para obtener el respaldo $R(n)$ y su documentación $D$. Con eso obtenemos la Solidez $S$. Al cruzar la solidez verificada con el costo de aprendizaje y los días de parada, obtenemos el Capital en Riesgo en pesos."*
- **Controles (0:45):** *"Todo corre en local en Python, Streamlit y SQLite. Toda escritura deja rastro en una bitácora que SQLite impide modificar o borrar. Ningún usuario puede validar su propio aporte."*
- **Piloto ilustrativo (0:45):** *"Usamos el caso ilustrativo Café Altura S.A.S.: 9 empleados y 12 saberes. Al inicio, aunque declaran 44,4 % de respaldo, su ICC verificado es 0,0 % y el capital en riesgo llega a \$123.400.000. Para la demostración partimos del escenario demo con 5 aportes ya validados y 1 acción de mejora cerrada en `SAB-005`: **8,3 % verificado**, **8 dependencias críticas**, **\$117.425.000** en riesgo y **\$350.000** de ahorro comprobado, donde `SAB-001` (trámite de exportación) aún depende solo de Andrés (\$16.150.000 en riesgo)."*

---

### Minutos 5:20 – 8:20 · Demostración en vivo: Andrés → Felipe → Laura (Diapositiva 8)

> **Preparación antes de iniciar:** con Streamlit cerrado, ejecutar `python -m seed.escenario_demo --desde-cero`, luego abrir `streamlit run app.py` y tener una foto de prueba lista en el escritorio (por ejemplo `lista_asistencia.jpg`).

1. **Ver estado inicial del escenario demo como Laura (0:30):**
   - Entrar como **Laura** (PIN `1234`).
   - Mostrar el **Balance**: ICC **8,3 % verificado** (44,4 % declarado), **8 dependencias críticas verificadas** (5 declaradas), Capital en riesgo **\$117.425.000**, etiqueta *Datos ilustrativos* y `SAB-001` en el Top 5 con **\$16.150.000**.
   - Cerrar sesión.

2. **Registrar transferencia como Andrés (0:50):**
   - Entrar como **Andrés** (PIN `1234`). Entra directo a **Aportar**.
   - Elegir **"Algo que enseñé"**, seleccionar el saber **`SAB-001` (Tramitar la exportación)**, escribir *"Le enseñé a Felipe el trámite completo del DEX y certificado de origen"* y adjuntar la foto de la lista de asistencia.
   - Enviar y mostrar que el aporte queda **"En revisión"** (aún no cambia los indicadores verificados).
   - Cerrar sesión.

3. **Validar como Laura y ver el impacto en pesos (1:00):**
   - Entrar como **Laura** (PIN `1234`). Señalar el aviso de **1 aporte por validar** en la barra lateral y en el Balance.
   - Ir a **Validar**, abrir el aporte de Andrés, mostrar la vista previa de la foto y validar eligiendo cambio de **dominio → Felipe → nivel 2 (Lo hace solo)**.
   - Volver al **Balance**: mostrar que:
     - El **ICC verificado** subió de **8,3 % a 11,0 %** (y el declarado de **44,4 % a 47,0 %**).
     - Las **dependencias críticas verificadas** bajaron de **8 a 7** (y las declaradas de **5 a 4**), porque `SAB-001` ahora tiene 2 personas verificadas (Andrés y Felipe).
     - La solidez verificada de `SAB-001` saltó de **15,0 % a 40,0 %**, reduciendo el **capital en riesgo total** de **\$117.425.000 a \$112.675.000** (**-\$4.750.000** con una sola transferencia validada).

4. **Auditoría y Reporte PDF (0:40):**
   - Abrir **Inventario → SAB-001** para mostrar la **Hoja de vida** con la foto, el nivel verificado de Andrés y Felipe, y la línea de tiempo.
   - Ir a **Reporte y configuración**, pulsar **Generar PDF** y mostrar que el reporte incluye los indicadores, el inventario, las huellas SHA-256 verificadas y las líneas de firma.

---

### Minutos 8:20 – 10:00 · Pruebas y cierre (Diapositivas 9–10)
- **Pruebas (0:45):** *"El sistema cuenta con una suite automatizada en `pytest` que valida los 10 casos de prueba (CP-01 a CP-10), incluyendo conversión HEIC a JPG, inmutabilidad de la bitácora y la prueba CP-10 donde, si alguien altera una evidencia en disco, el PDF la marca en rojo como `HUELLA NO COINCIDE`."*
- **Cierre (0:55):** *"SIGCI demuestra que es posible llevar la cuantificación del capital intelectual a cualquier pyme sin licencias ni dependencias externas, convirtiendo el conocimiento cotidiano en decisiones medibles. Quedo atento a sus preguntas."*
