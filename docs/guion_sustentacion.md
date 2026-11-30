# Guion de sustentación — SIGCI (10 minutos)

> **Expositor:** Federico Tavera Toro  
> **Duración total:** 10 minutos (6 min presentación + 3 min demostración en vivo + 1 min cierre)  
> **Nota:** Todas las cifras del piloto **Café Altura S.A.S.** son **Datos ilustrativos**.

---

## Estructura de diapositivas (10 diapositivas)

| # | Título de la diapositiva | Tiempo | Mensaje clave |
| :---: | --- | :---: | --- |
| 1 | **Portada: SIGCI** | 0:30 | Sistema de Gestión y Cuantificación del Capital Intelectual para Pymes. Autor: Federico Tavera Toro. |
| 2 | **El problema en las pymes** | 0:50 | El conocimiento crítico vive en la cabeza de pocas personas; si alguien falta, la operación se detiene y nadie sabe cuánto cuesta. |
| 3 | **Objetivos de SIGCI** | 0:40 | Inventariar saberes, respaldarlos con evidencias verificables (SHA-256), separar *declarado* vs. *verificado* y cuantificar el riesgo en COP. |
| 4 | **Marco teórico aplicado** | 0:50 | **Intellectus** (humano, estructural, relacional en lenguaje sencillo), **Skandia** (balance financiero/intelectual) y **Sveiby** (estabilidad y riesgo de dependencia). |
| 5 | **Metodología y fórmulas** | 1:00 | Escalas (dominio 0–4, documentación 0–3), Respaldo $R(n)$, Solidez $S$, Riesgo con semáforo, Exposición $E$ y Capital en Riesgo $CR$ en COP. |
| 6 | **Arquitectura y controles** | 0:45 | 100 % local (Python + Streamlit + SQLite), PIN con hash, bitácora inmutable con triggers, sin autovalidación, conversión HEIC→JPG y Ley 1581 de 2012. |
| 7 | **Piloto: Café Altura S.A.S. (*Datos ilustrativos*)** | 0:45 | 9 personas, 12 saberes. Brecha inicial: **44,4 % declarado** vs. **0,0 % verificado** (\$123.400.000). Con 5 avances previos (escenario demo): **8,3 % verificado** y **\$117.425.000** en riesgo. |
| 8 | **Demostración en vivo** | 3:00 | Flujo real en la aplicación: **Andrés → Felipe → Laura** sobre `SAB-001` + generación de Reporte PDF. |
| 9 | **Pruebas y verificación (CP-01 a CP-10)** | 0:45 | Batería automatizada con `pytest`: cálculos exactos, inmutabilidad de bitácora, HEIC→JPG, M4A y detección de archivos alterados (`HUELLA NO COINCIDE`). |
| 10 | **Conclusiones, limitaciones y trabajo futuro** | 0:55 | Herramienta lista para operar sin internet ni licencias; próximo paso: piloto real de 3–6 meses con cortes mensuales. |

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
