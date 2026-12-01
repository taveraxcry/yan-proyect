# Relevo: resumen de Claude Code

> *Que el conocimiento no se vaya con la persona.* SIGCI se transformó en **Relevo**: los mentores transfieren
> su saber a los aprendices con ayuda de una IA, reciben el mérito y un bono, y la empresa mide en pesos cuánto
> riesgo de pérdida de conocimiento eliminó. Ahora sirve para **cualquier empresa**, con un **mapa de procesos**
> que muestra qué tan respaldado está cada paso. El estado SIGCI quedó en el tag `v1-sigci`.

## a) Qué hice

### Relevo (primera parte)
1. **Migración:**
   - columnas nuevas `acepta_pacto`/`fecha_pacto` y `porcentaje_bono`;
   - tablas `relevo`, `entrevista`, `mensaje`, `procedimiento`, `consulta`, `simulacro` y `reconocimiento`.

   No borra datos y se puede ejecutar más de una vez. Un trigger impide editar el contenido de un
   procedimiento: corregir crea una versión nueva.
2. **`core/relevo.py`:** el ciclo completo:
   - crear y sugerir relevos;
   - café con la IA;
   - procedimiento versionado;
   - validación;
   - simulacro (80 %, con reintentos guardados);
   - confirmación del mentor, bono y título;
   - pago de bonos.
3. **Pantallas:**
   - pacto (Ley 1581);
   - Mis relevos;
   - Café (texto o audio);
   - Simulacro;
   - Validar;
   - Relevos (responsable);
   - Inventario con procedimientos y relevos.

### Mapa de procesos y cualquier empresa (segunda parte)
4. **Migración:** tablas `proceso`, `actividad`, `actividad_saber` y `cobertura` (las coberturas nunca se borran,
   por un trigger), más `empresa.descripcion`.
5. **Cálculos:** en `core/calculos.py`, con pruebas:
   - `nivel_respaldo_actividad`, con 4 niveles: 🔴 sin respaldo → 🟠 alguien lo sabe → 🟢 documentado →
     🏅 probado;
   - `cobertura_proceso` y `cobertura_procesos`: % documentado, % probado, capital en riesgo sin contar dos
     veces un saber, y el paso más débil.
6. **Flujo:**
   - al validar un procedimiento, la IA (`ia.mapear_procedimiento`) propone qué pasos cubre, y el responsable
     los confirma con casillas en Validar o los marca a mano;
   - el café recibe los pasos pendientes del saber.
7. **Pantallas:**
   - **Procesos**: mapa con semáforo por paso, detalle de cada paso, edición y pasos respaldados por persona;
   - **Configurar empresa**: asistente de 5 pasos (empresa → plantilla, IA o a mano → revisar → saberes ligados
     a pasos → personas y niveles), que aparece solo la primera vez que no hay procesos;
   - **Mis relevos**: «Pasos de procesos que respaldaste».
8. **Cualquier empresa:**
   - `core/procesos.py` lee y aplica `plantillas/*.json`;
   - `seed/escenario_demo.py --plantilla <id>` arma el escenario de cualquier plantilla desde su sección `demo`;
   - **ningún dato de café vive ya en el código**: solo queda el piloto de respaldo, que se usa si no hay
     plantillas.
9. **Pruebas:**
   - `tests/test_procesos.py`: 15 pruebas, incluido el escenario de las 5 plantillas;
   - `tests/test_interfaz_claude.py`: 19 pruebas de pantalla;
   - `tests/test_demo_completa.py`: la demo en vivo por pantallas con **2 plantillas** (café y salud),
     verificando que sube la cobertura del proceso.

## b) Decisiones (detalle en `docs/notas_claude.md`)

- **Bono:** se calcula sobre la reducción de **todo el relevo** (el saber al crearlo frente al saber al
  completarlo), es el 5 % y es para el mentor.
- **Aprendiz:** queda en nivel 2 comprobado. La documentación pasa a 2 al validar y a 3 al completar; nunca baja.
- **Nadie valida lo propio:** el autor no valida su procedimiento ni confirma qué pasos cubre; quien recibe un
  bono no lo marca como pagado.
- **Las ligas entre pasos y saberes no se borran** (ninguna pantalla borra registros); si una sobra, se corrige
  el paso. **Las coberturas nunca se borran.**
- **El escenario sale solo de la plantilla:** ya no trae los avances ni la acción fijos del café. Por eso sus
  cifras iniciales cambiaron y el ahorro comprobado es $0.
- **Asistente en la demo:** el aprendiz pregunta por los pasos del saber («¿Cuáles son los pasos para …?»),
  porque la IA sin internet no siempre encuentra la pregunta de la laguna.

## c) Cifras de la demo en vivo (Datos ilustrativos, sin internet)

| Plantilla | Relevo en vivo | Conocimiento respaldado | Capital en riesgo (inicio → completo) | Riesgo eliminado / bono | Cobertura del proceso |
|---|---|---|---|---|---|
| `cafe_exportadora` (predeterminada) | Andrés → Felipe (SAB-001) | 5,5 % → 12,4 % | $120.800.000 → $108.450.000 | $12.350.000 / **$617.500** | «Exportación y cierre administrativo» 0 % → 25 % |
| `salud_consultorio` | Lina → Sofía (SAB-001) | 6,7 % → 15,0 % | $76.823.750 → $69.218.750 | $7.605.000 / **$380.250** | «Bioseguridad y central de esterilización» 0 % → 50 % |
| `manufactura_taller` | Héctor → Mateo | 6,5 % → 14,6 % | $91.078.000 → $78.078.000 | $13.000.000 / $650.000 | «Mecanizado y soldadura» 0 % → 25 % |
| `tecnologia_agencia` | Tomás → Valentina | 6,5 % → 14,6 % | $107.277.500 → $94.407.500 | $12.870.000 / $643.500 | «Desarrollo, calidad y despliegue» 25 % → 50 % |
| `comercio_ferreteria` | Brayan → Yulieth | 6,8 % → 15,4 % | $47.543.000 → $42.356.000 | $5.187.000 / $259.350 | «Venta asesorada y pinturas» 0 % → 25 % |

## d) Problemas conocidos

- **🚨 La app no arranca hasta que Gemini retire sus páginas duplicadas.** Existen `pages/5_Reporte_y_configuracion.py`
  junto a `8_…` y `pages/6_Ayuda.py` junto a `9_…`. Streamlit exige nombres únicos en `pages/` y se detiene antes de
  ejecutar `app.py`. Las pruebas que entran por `app.py` fallan por esto en el repositorio real.

  En una copia sin esas dos páginas antiguas, toda mi parte pasa. Allí solo fallan 3 pruebas de Gemini, que
  todavía usan las páginas viejas. Es su archivo: se lo pedí en `docs/notas_claude.md` y no lo toqué.

  **Arreglo de una línea:** borrar esas dos páginas y cambiar en `tests/test_interfaz_gemini.py` las rutas
  `5_Reporte…` → `8_Reporte…` y `6_Ayuda.py` → `9_Ayuda.py`.
- **Las dependencias críticas no bajan en la demo**, porque las plantillas no traen comprobado al mentor. Se lo
  anoté a Gemini con una propuesta.
- **`AppTest` no muestra la barra lateral en las páginas de `pages/`**. Lo verifiqué contra el servidor real: en
  el navegador sí se ve.

## e) Lista de verificación de 10 minutos en el navegador

**Antes:** cierra la app si está abierta y, en PowerShell, desde la carpeta del proyecto:
```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m seed.escenario_demo --desde-cero                 # Café Altura (predeterminada)
.venv\Scripts\python -m streamlit run app.py          # http://localhost:8501 · PIN de todos: 1234
```
Para probar otro sector: `.venv\Scripts\python -m seed.escenario_demo --desde-cero --plantilla salud_consultorio`
(lista completa: `--lista`).

1. **Balance y procesos como Laura (1,5 min).**
   - Entra como **Laura**. El Balance dice **5,5 %**, **8** y **$120.800.000**, con la etiqueta «Datos
     ilustrativos».
   - Abre **Procesos → 🗺️ Mapa**: 3 procesos con sus pasos en 🔴/🟠/🟢/🏅. En «Exportación y cierre
     administrativo», documentado **0 %**.
   - Pulsa **Abrir** en un paso 🟢: verás quién lo respaldó (Jorge), el fragmento y el procedimiento con su huella.
2. **Relevos (0,5 min).**
   - En **Relevos**: 1 en curso, 1 completado y **1 pregunta sin respuesta**.
   - En **💰 Bonos**, el de Jorge figura como pagado.
3. **Café de Andrés (2 min).**
   - Sal y entra como **Andrés**. En **Mis relevos**, en el de SAB-001, pulsa **Continuar: Tener el café con la
     IA** y luego **☕ Empezar el café**.
   - Responde unas 4 preguntas «Cuéntame…». La IA pregunta por los pasos pendientes y por la duda de Felipe.
   - Pulsa **✅ Terminar café y generar procedimiento** y luego **✅ Apruebo este procedimiento**.
4. **Validación y pasos (1,5 min).**
   - Entra como **Laura**: la barra lateral dice «📥 **1** procedimiento por validar».
   - En **Validar**, pulsa **✅ Validar procedimiento**: capital en riesgo **$114.466.667** (antes $120.800.000).
   - En **Pasos de procesos por confirmar**, deja marcado el paso propuesto y pulsa **✅ Confirmar pasos marcados**.
   - En **Procesos**, «Exportación y cierre administrativo» sube a **25 %**.
5. **Asistente de Felipe (0,5 min).** Entra como **Felipe** y, en **Asistente**, pregunta «¿Cuáles son los pasos
   para tramitar la exportación (dex y certificado de origen)?». La respuesta cita a **Andrés**.
6. **Simulacro y confirmación (1,5 min).**
   - En **Simulacro**, Felipe responde las 5 preguntas: «¡Aprobaste el simulacro!».
   - Entra como **Andrés** y, en **Simulacro**, pulsa **✅ Confirmo que lo vi hacer la tarea**.
   - Hay globos, riesgo eliminado **$12.350.000** y bono **$617.500**.
   - En **Mis relevos**: 🏅 1 título y «📍 Pasos de procesos que respaldaste».
7. **Cierre como Laura (0,5 min).**
   - El Balance muestra **12,4 %** y **$108.450.000**.
   - En **Procesos**, el paso queda **🏅 Probado**.
   - En **Relevos → Bonos**, marca el de Andrés como pagado.
8. **Configurar empresa (1 min).**
   - Abre **Configurar empresa**. En el paso 2 elige «Usar una plantilla de mi sector» y mira la lista de
     sectores.
   - Si vas al paso 3, puedes revisar los procesos antes de guardar. No guardes si solo estás probando: los
     procesos se agregarían a los de la demo.
9. **Pacto (0,5 min).** En **Reporte y configuración → Personas**, crea una persona con PIN 4321 y entra con ella:
   ve el pacto («Lo que compartes queda con tu nombre…»).
10. **Otro sector (0,5 min).** Cierra la app, carga `--plantilla salud_consultorio` y entra como **Valeria**: la
    empresa, los procesos y los nombres cambian por completo, sin tocar el código.

Para repetir la demo: cierra la app y ejecuta `.venv\Scripts\python -m seed.escenario_demo --desde-cero`.
