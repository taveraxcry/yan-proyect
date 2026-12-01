# Relevo: resumen de Claude Code

> *Que el conocimiento no se vaya con la persona.* SIGCI se transformó en **Relevo**: los mentores transfieren
> su saber a los aprendices con ayuda de una IA, reciben el mérito y un bono, y la empresa mide en pesos cuánto
> riesgo de pérdida de conocimiento eliminó. El estado SIGCI quedó en el tag `v1-sigci`.

## a) Qué hice

1. **Paso 0:** tag `v1-sigci` (también en GitHub), `docs/especificacion_relevo.md` (la lee Gemini) y `CLAUDE.md`
   con las reglas de Relevo.
2. **Migración de la base** (`core/db.py`): agrega `acepta_pacto` y `fecha_pacto`, `porcentaje_bono` y las
   tablas `relevo`, `entrevista`, `mensaje`, `procedimiento`, `consulta`, `simulacro` y `reconocimiento`, sin
   borrar datos y de forma idempotente. Probada sobre una copia de la base real: 70 entradas de bitácora intactas.
   Un trigger impide editar el contenido de un procedimiento: corregir crea una versión nueva.
3. **`core/relevo.py`:** el ciclo completo:
   - crear y sugerir relevos;
   - café con la IA;
   - procedimiento versionado (borrador → aprobado por su autor → validado);
   - simulacro (80 %, con reintentos guardados);
   - confirmación del mentor, bono y título;
   - pago de bonos.

   Usa `core/ia.py` de Gemini y, si falla, un respaldo local con el mismo contrato: la app nunca se cae por la IA.
4. **Cálculos y repositorio:**
   - en `calculos.py`: `reduccion_riesgo`, `bono`, `estimar_reduccion_relevo`, `puntaje_simulacro` e
     `indicadores_relevo`;
   - en `repositorio.py`: el pacto, `registrar_consulta`, `marcar_utilidad_consulta`, `procedimientos_validados`,
     `logros_persona` y las lecturas de relevos.
5. **Pantallas:**
   - `app.py`: entrar → pacto → inicio según el rol;
   - **Mis relevos**: logros, y relevos como mentor y como aprendiz con «Continuar»;
   - **Café**: chat con texto o audio → procedimiento → corregir y aprobar;
   - **Simulacro**: estudiar, 5 preguntas, confirmación del mentor y celebración;
   - **Inventario**: pestañas de procedimientos y relevos;
   - **Validar**: procedimientos aprobados por su autor;
   - **Relevos** (responsable): sugerencias, crear relevos, seguimiento, lagunas y bonos.
6. **Escenario demo:**
   - todos aceptan el pacto;
   - relevo histórico Jorge → Camilo (SAB-005) con el bono pagado;
   - relevo de la demo Andrés → Felipe (SAB-001) en café;
   - 1 laguna abierta.
7. **Pruebas:**
   - `tests/test_relevo.py`: 15 pruebas del ciclo y de la migración;
   - `tests/test_interfaz_claude.py`: 14 pruebas de pantalla;
   - `tests/test_demo_completa.py`: la demo en vivo por pantallas, sin internet.

## b) Decisiones (detalle en `docs/notas_claude.md`)

- **Bono:** se calcula sobre la reducción de **todo el relevo** (capital en riesgo del saber al crearlo menos el
  que queda al completarlo) y es para el **mentor**. Coincide con la estimación que ve el responsable.
- **Aprendiz:** queda en nivel 2 comprobado. Validar el procedimiento sube la documentación a 2; completar el
  relevo, a 3. Nunca se baja un nivel.
- **Lagunas:** quedan atendidas al validar el procedimiento de ese saber. Una respuesta del Asistente marcada
  como «no me sirvió» se vuelve laguna.
- **Nadie valida lo propio:** el autor no valida su procedimiento y quien recibe un bono no lo marca como pagado.
- **Escenario demo:** se arma siempre sin internet, para que las cifras sean idénticas en cualquier equipo.
- **Menú:** Aportar y Acciones de mejora salen del menú (su código sigue).

## c) Cifras de la demo en vivo (Datos ilustrativos)

| | Conocimiento respaldado | Dependencias críticas | Capital en riesgo | SAB-001 |
|---|---|---|---|---|
| Inicio (escenario) | **14,7 %** | **7** | **$114.425.000** | 15,0 % · $16.150.000 |
| Laura valida el procedimiento | 18,2 % | 7 | $108.091.667 | 48,3 % · $9.816.667 |
| Andrés confirma (relevo completo) | **22,7 %** | **6** | **$100.175.000** | 90,0 % · $1.900.000 |

- **Riesgo eliminado por el relevo:** $14.250.000. **Bono de Andrés:** **$712.500** (5 %). Andrés recibe el
  **título de Mentor**.
- **Riesgo eliminado acumulado:** $17.250.000, sumando el relevo histórico de Jorge, que eliminó $3.000.000 y
  tuvo un bono de $150.000 ya pagado.

## d) Problemas conocidos

- (Se completa en el cierre).

## e) Lista de verificación de 10 minutos en el navegador

**Antes:** cierra la app si está abierta y, en PowerShell, desde la carpeta del proyecto:
```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m seed.escenario_demo --desde-cero
.venv\Scripts\python -m streamlit run app.py          # http://localhost:8501 · PIN de todos: 1234
```

1. **Balance de Laura (1 min).**
   - La pantalla de entrada dice **🤝 Relevo** y el lema. Entra como **Laura**.
   - Las 4 tarjetas dicen **14,7 %**, **7**, **$114.425.000** y **$350.000**.
   - En la barra lateral: «🧠 IA en modo sin internet», o «IA conectada» si configuraste `GROQ_API_KEY`.
2. **Relevos (1 min).**
   - En **Relevos**: 1 en curso, 1 completado, 1 saber capturado, **1 pregunta sin respuesta** y riesgo eliminado
     **$3.000.000**.
   - En **❓ Lagunas** aparece «¿Qué hago si la DIAN rechaza el DEX?».
   - En **💰 Bonos**, el de Jorge figura como pagado: $150.000.
   - En **➕ Crear relevo** se ven las sugerencias ordenadas por dinero en riesgo.
3. **Café de Andrés (2 min).**
   - Pulsa **Salir** y entra como **Andrés**: llega a **Mis relevos**.
   - En el relevo SAB-001 pulsa **Continuar: Tener el café con la IA** y luego **☕ Empezar el café**.
   - Responde 4 preguntas en el chat «Cuéntame…». Una de ellas trae la duda de Felipe sobre el DEX rechazado.
     Puedes probar **🎙️ Responder con un audio**.
   - Pulsa **✅ Terminar café y generar procedimiento**. Lee el borrador; en **✏️ Corregir** puedes guardar una
     versión 2. Pulsa **✅ Apruebo este procedimiento**.
4. **Validación de Laura (1 min).**
   - Entra como **Laura**: la barra lateral dice «📥 **1** procedimiento por validar».
   - En **Validar → Procedimientos aprobados por su autor**, mira la huella SHA-256 y pulsa **✅ Validar
     procedimiento**.
   - Capital en riesgo: **$108.091.667** (antes $114.425.000).
5. **Asistente de Felipe (1 min).**
   - Entra como **Felipe** y, en **Asistente**, pregunta «¿Qué hago si la DIAN rechaza el DEX?».
   - La respuesta cita el procedimiento de **Andrés**.
6. **Simulacro de Felipe (1 min).**
   - En **Simulacro**, abre «📖 Estudiar el procedimiento» y pulsa **🎯 Estoy listo**.
   - Si fallas una pregunta a propósito, aparece «Todavía no» y puedes repetir con **🔁 Intentar de nuevo**;
     cada intento queda guardado.
   - Responde bien las 5: «¡Aprobaste el simulacro!».
7. **Confirmación de Andrés (1 min).**
   - Entra como **Andrés** y, en **Simulacro**, pulsa **✅ Confirmo que lo vi hacer la tarea**.
   - Hay globos, y se ven el riesgo eliminado **$14.250.000**, el **bono $712.500** y el capital en riesgo
     **$100.175.000**.
   - En **Mis relevos**: 🏅 **1** título de mentor, 💰 **$712.500** (por pagar) y 👥 **1** persona formada.
8. **Cierre como Laura (1 min).**
   - El **Balance** muestra **22,7 %**, **6** y **$100.175.000**.
   - En **Relevos → 💰 Bonos**, pulsa **Marcar como pagado** en el bono de Andrés.
   - En **Inventario → SAB-001**: solidez **90,0 %**, pestañas **📄 Procedimientos** (autor Andrés) y
     **🤝 Relevos** (Andrés → Felipe ✅), y la línea de tiempo con todo el ciclo.
9. **Pacto (0,5 min).**
   - En **Reporte y configuración → Personas**, crea una persona nueva con PIN 4321.
   - Entra con ella: ve **el pacto** («Lo que compartes queda con tu nombre…»).
   - El botón se activa al marcar «Leí el pacto y lo acepto».
10. **Reporte (0,5 min).** En **Reporte y configuración**, genera el **PDF** y el **certificado de mentoría** de
    Andrés (páginas de Gemini). Revisa también la **Ayuda**.

Para repetir la demo: cierra la app y ejecuta `.venv\Scripts\python -m seed.escenario_demo --desde-cero`.
