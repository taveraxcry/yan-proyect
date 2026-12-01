# Relevo: Sistema de Gestión de Capital Intelectual, Mapa de Procesos y Transferencia de Conocimiento para Pymes

> *Que el conocimiento no se vaya con la persona*

**Universidad:** [UNIVERSIDAD]  
**Programa:** [PROGRAMA]  
**Docente:** [DOCENTE]  
**Autor:** Federico Tavera Toro  
**Fecha:** [FECHA]  

> **Nota metodológica:** Los datos del escenario de demostración (**[EMPRESA DEMO]**) corresponden a una de las cinco plantillas sectoriales ilustrativas incluidas en el sistema (*Datos ilustrativos*) construidas con fines académicos y de demostración.

---

## 1. Introducción

En las pequeñas y medianas empresas (pymes) de cualquier sector —manufactura, salud, comercio, tecnología, agroindustria o servicios—, una proporción determinante de la capacidad productiva y comercial no reposa en manuales ni en sistemas corporativos, sino en el conocimiento tácito concentrado en unas pocas personas clave: desde programar un centro de mecanizado CNC, ejecutar un ciclo de esterilización clínica o formular pinturas, hasta desplegar software en producción o tramitar una exportación. Cuando una de estas personas se ausenta o se retira, la organización enfrenta curvas de aprendizaje prolongadas, reprocesos y días de parada operativa que rara vez se cuantifican con rigor.

**Relevo** (evolución de la base SIGCI) es una aplicación web diseñada para **cualquier pyme**, desarrollada en Python 3.11+, Streamlit y SQLite, que integra: (a) un **mapa de procesos con cobertura de conocimiento** y configuración asistida por IA o mediante plantillas sectoriales; (b) un **ciclo de relevo** donde mentores transfieren su saber a aprendices mediante una entrevista conversacional (*Café*), generación de procedimientos con autoría, consulta en un **Asistente** con detección de lagunas, simulacro práctico y confirmación en campo; (c) reconocimiento explícito al mentor mediante **Título de Mentor** (certificado PDF) y **bono** proporcional al riesgo eliminado; y (d) cuantificación rigurosa del capital intelectual en indicadores declarados y verificados, análisis por componente y pesos colombianos (COP), operando tanto con IA (Groq) como en modo 100 % local sin internet.

---

## 2. Planteamiento del problema

Las pymes enfrentan tres vacíos recurrentes al intentar gestionar y medir su conocimiento organizacional:

1. **Invisibilidad del riesgo por concentración del saber:** la dirección suele identificar de forma intuitiva quién "sabe hacer las cosas", pero carece de un inventario estructurado que mida cuántas personas dominan de manera autónoma cada saber crítico y qué nivel de documentación real existe.
2. **Brecha entre lo declarado y lo comprobado:** los diagnósticos basados únicamente en autoevaluaciones o encuestas sobreestiman la solidez real del capital intelectual, porque no exigen evidencias verificadas por un tercero independiente ni dejan trazabilidad auditable.
3. **Barreras de adopción de los modelos clásicos en pymes:** muchas metodologías de medición de intangibles fueron concebidas para grandes corporaciones con estados financieros complejos o consultorías extensas, lo que dificulta su uso cotidiano en organizaciones de tamaño pequeño o mediano que requieren herramientas locales, transparentes, sin costos de licencia y en lenguaje sencillo para el equipo operativo.

---

## 3. Objetivos

### 3.1 Objetivo general
Diseñar e implementar un sistema web local (**SIGCI**) que permita a una pyme registrar sus saberes clave, respaldarlos con evidencias auditables y cuantificar su capital intelectual en indicadores de respaldo, dependencias críticas, análisis por componente, capital en riesgo y ahorro comprobado en pesos colombianos.

### 3.2 Objetivos específicos
- Estructurar una metodología de cuantificación transparente que evalúe cada indicador en dos versiones —**declarado** y **verificado**— y desagregue el diagnóstico en los tres componentes clásicos del capital intelectual (**humano**, **estructural** y **relacional**).
- Implementar un flujo de captura de evidencias (texto, fotografías con conversión automática HEIC→JPG y audios) con verificación de integridad mediante huella SHA-256 y una bitácora inmutable protegida a nivel de base de datos.
- Incorporar controles de gobernanza y cumplimiento: separación de roles (*responsable* y *colaborador*), prohibición de autovalidación, ausencia de borrado destructivo y registro de autorización de datos personales conforme a la Ley 1581 de 2012.
- Validar el sistema mediante un caso piloto ilustrativo (**Café Altura S.A.S.**), un escenario de demostración con avances y acciones de mejora, y una suite automatizada de pruebas funcionales y de interfaz (CP-01 a CP-10).

---

## 4. Marco teórico

El estudio del capital intelectual ha evolucionado desde los primeros esfuerzos por clasificar y visibilizar activos intangibles hasta enfoques contemporáneos centrados en su aplicación práctica para la toma de decisiones y la creación de valor en organizaciones de distinto tamaño (Dumay, Guthrie y Rooney, 2020; Cosa, Pedro y Urban, 2024). SIGCI se fundamenta en cuatro pilares teóricos complementarios:

### 4.1 Fundamentos y modelos clásicos de clasificación
En la primera generación de modelos, **Brooking (1996)** propuso comprender el capital intelectual a partir de activos de mercado, activos centrados en el individuo, activos de propiedad intelectual y activos de infraestructura, resaltando la necesidad de auditar estos recursos de forma sistemática. Casi de manera simultánea, **Edvinsson y Malone (1997)** desarrollaron el **Navegador Skandia**, demostrando que el valor real de una organización surge de la interacción entre su capital financiero y su capital intelectual, e introduciendo tableros ejecutivos orientados a procesos, renovación y desempeño económico.

Por su parte, **Sveiby (1997)** formuló el **Monitor de Activos Intangibles**, estructurado en competencias individuales, estructura interna y estructura externa, y propuso observar cada bloque bajo tres criterios: crecimiento/renovación, eficiencia y **estabilidad/riesgo**. En el ámbito hispanoamericano, el **Modelo Intellectus** (Bueno, Salmador y Merino, 2008; Grupo Intellectus, 2011) consolidó la taxonomía tripartita de **Capital Humano**, **Capital Estructural** y **Capital Relacional**, ofreciendo una arquitectura modular de componentes, elementos, variables e indicadores ampliamente adoptada en entornos académicos y empresariales. Asimismo, **Camisón, Palacios y Devece (2000)** destacaron la importancia de adaptar los modelos de medición de intangibles a la realidad estratégica y operativa de las empresas, evitando estructuras rígidas desconectadas de los procesos críticos del negocio.

SIGCI integra directamente estos referentes: adopta la estructura tripartita del **Modelo Intellectus** (Bueno, Salmador y Merino, 2008; Grupo Intellectus, 2011), traduce sus categorías en la interfaz a lenguaje cotidiano para los colaboradores (*"Lo que saben las personas"*, *"Procesos y documentos"*, *"Relaciones con clientes y aliados"*), toma del **Navegador Skandia** (Edvinsson y Malone, 1997) la presentación en un Balance ejecutivo que vincula conocimiento con impacto monetario, y operacionaliza la dimensión de estabilidad y riesgo de **Sveiby (1997)** mediante el cálculo de respaldo humano $R(n)$ y dependencias críticas.

### 4.2 Enfoques de valoración financiera frente a valoración basada en riesgo operativo
Una corriente relevante de la literatura ha buscado cuantificar el capital intelectual a partir de información contable agregada. El coeficiente **VAIC** (*Value Added Intellectual Coefficient*), propuesto por **Pulic (1998)**, mide la eficiencia en la creación de valor del capital empleado, el capital humano y el capital estructural usando cifras de los estados financieros. Aunque útil para comparaciones macro o entre grandes firmas, en una pyme con contabilidad simplificada el valor de un saber crítico no suele reflejarse de forma desagregada en el balance contable.

Frente a esa limitación, SIGCI adopta una aproximación complementaria orientada al **riesgo operativo y al costo de reemplazo**: cuantifica la exposición económica $E$ de cada saber a partir de las horas de aprendizaje requeridas y los días de parada operativa que ocasionaría su pérdida, y la pondera por la brecha de solidez verificada ($1 - S_{\text{verificada}}/100$). De este modo, el capital en riesgo en pesos colombianos y el ahorro comprobado de las acciones de mejora ofrecen métricas directas, auditables y accionables para la gerencia de una pyme.

### 4.3 Gestión del capital intelectual en pymes y evidencia contemporánea
Investigaciones recientes confirman que, en las pymes, la gestión efectiva del capital intelectual incide de manera directa en el desempeño organizacional, la capacidad de adaptación y la sostenibilidad competitiva (Ferreira, Fernandes y Veiga, 2021; Na-Nan et al., 2021; Giampaoli et al., 2024). En particular, **Ferreira, Fernandes y Veiga (2021)** y **Cosa, Pedro y Urban (2024)** señalan que la literatura contemporánea demanda herramientas operativas que superen el diagnóstico meramente descriptivo y permitan gestionar el conocimiento en el día a día. En la misma línea, **Dumay, Guthrie y Rooney (2020)** enfatizan la transición hacia una práctica crítica y performativa del capital intelectual, en la que medir solo tiene sentido si impulsa acciones concretas, transparencia y rendición de cuentas.

Asimismo, trabajos recientes sobre capital humano y gestión del conocimiento en pymes (Na-Nan et al., 2021; Giampaoli et al., 2024) muestran que la formalización excesiva desalienta la participación del personal operativo. SIGCI responde a este hallazgo combinando baja fricción de captura (cuatro botones guiados con ejemplos cotidianos, fotos de celular y audios) con alto rigor de verificación (huella SHA-256, validación cruzada por un responsable distinto del autor y bitácora inmutable).

### 4.4 Mapa de procesos y conversión del conocimiento en Capital Estructural
En el **Modelo Intellectus** (Bueno, Salmador y Merino, 2008; Grupo Intellectus, 2011), el **Capital Estructural** comprende el conocimiento que permanece en la organización cuando las personas regresan a casa: procesos, procedimientos, sistemas y rutinas verificadas. **Relevo** operacionaliza esta incorporación mediante un **mapa de procesos con cobertura de conocimiento**: cada empresa —de cualquier sector— define sus procesos, los pasos (actividades) de cada uno y los saberes que requiere cada paso, con apoyo de plantillas sectoriales o sugerencias asistidas por IA (`sugerir_procesos`, `sugerir_saberes`).

Cuando un mentor completa un *Café* y un responsable valida el procedimiento resultante, la IA mapea qué pasos del proceso quedan respaldados (`mapear_procedimiento`), elevando cada actividad en cuatro niveles verificables:
1. **`sin_respaldo`:** nadie en el equipo domina el saber a nivel 2 o superior.
2. **`declarado`:** existe al menos una persona que declara dominarlo, pero sin procedimiento validado.
3. **`documentado`:** existe un procedimiento validado con autoría y huella SHA-256 que cubre ese paso.
4. **`probado`:** además del procedimiento validado, un aprendiz aprobó el simulacro práctico ($\ge 80\,\%$) y el mentor confirmó la ejecución en campo.

De este modo, la transferencia mentor → aprendiz recorre el ciclo completo de conversión de conocimiento (**modelo SECI**: socialización en el acompañamiento práctico, exteriorización en el *Café*, combinación en el mapa de procesos y el *Asistente*, e interiorización en el *Simulacro*), convirtiendo el saber tácito individual en **Capital Estructural** medible y auditable.

### 4.5 Interfaz conversacional: reducción de la barrera de adopción
Uno de los hallazgos recurrentes sobre gestión del conocimiento en pymes (Ferreira, Fernandes y Veiga, 2021; Na-Nan et al., 2021; Giampaoli et al., 2024) es que los formularios extensos y los sistemas burocráticos fracasan en la práctica cotidiana. Por ello, la interfaz principal de **Relevo** es **un chat unificado**: las personas no llenan formularios, sino que conversan en lenguaje natural con respuestas breves y cálidas (máximo 6 a 8 líneas). Dentro de esa misma conversación ocurre todo el ciclo SECI: el mentor cuenta cómo hace su tarea (*exteriorización*), el aprendiz pregunta y recibe respuestas citando al mentor (*combinación*), presenta su simulacro práctico (*interiorización*) y el mentor confirma la práctica en campo (*socialización*), mientras el gerente consulta en el chat riesgos, dependencias o prioridades (`responder_gerencia`) y accede al **Panel** ejecutivo (con 3 cifras clave, *Qué atender hoy* y el detalle plegable).

---

## 5. Metodología de cuantificación

Todos los cálculos de SIGCI residen como funciones puras en `core/calculos.py` y `core/analisis.py`, con sus parámetros centralizados en `core/config.py`. Ninguna pantalla realiza cálculos propios.

### 5.1 Escalas de evaluación
- **Criticidad del saber ($c$):** escala entera de 1 (baja) a 5 (crítica para la continuidad del negocio).
- **Dominio por persona (0 a 4):**
  - `0`: No lo sabe.
  - `1`: Lo hace con ayuda.
  - `2`: Lo hace solo *(umbral mínimo de dominio autónomo)*.
  - `3`: Lo hace y resuelve problemas.
  - `4`: Puede enseñarlo.
- **Nivel de documentación del saber ($d$, 0 a 3):**
  - `0`: Solo en la cabeza de alguien.
  - `1`: Notas sueltas.
  - `2`: Procedimiento escrito.
  - `3`: Procedimiento probado por otra persona.
- **Niveles de soporte:** los registros *declarados* (sin archivo) y *soportados* (con archivo aún sin validar) alimentan únicamente el índice **declarado**. Un nivel pasa a **verificado** exclusivamente cuando un responsable distinto de quien subió la evidencia la valida.

### 5.2 Fórmulas del modelo
Sea $n$ el número de personas con nivel de dominio $\ge 2$ (en la versión verificada solo cuentan los dominios con `verificado = 1`):

1. **Respaldo humano $R(n)$:**
   - $R(0) = 0{,}0$
   - $R(1) = 0{,}3$
   - $R(2) = 0{,}8$
   - $R(n \ge 3) = 1{,}0$
2. **Documentación normalizada $D$:**
   $$D = \frac{\text{nivel\_doc}}{3}$$
3. **Solidez del saber $S$ (en %):**
   $$S = \frac{R(n) + D}{2} \times 100$$
4. **Riesgo del saber y semáforo:**
   $$\text{Riesgo} = c \times \left(1 - \frac{S}{100}\right)$$
   - **Rojo:** $\text{Riesgo} \ge 3{,}0$
   - **Amarillo:** $1{,}5 \le \text{Riesgo} < 3{,}0$
   - **Verde:** $\text{Riesgo} < 1{,}5$
5. **Exposición económica $E$ (COP):**
   $$E = (\text{horas\_aprendizaje} \times \text{valor\_hora}) + (\text{dias\_parada} \times \text{costo\_dia\_parada})$$
6. **Capital en riesgo $CR$ (COP):**
   $$CR = E \times \left(1 - \frac{S_{\text{verificada}}}{100}\right)$$
7. **Índice de Conocimiento Respaldado ($\text{ICC}$, %):**
   $$\text{ICC} = \frac{\sum (c_i \times S_i)}{\sum c_i} \quad (\text{si } \sum c_i = 0 \Rightarrow 0)$$
   Calculado globalmente y por cada componente (`humano`, `estructural`, `relacional`), en versión declarada y verificada.
8. **Dependencias críticas:** número de saberes con $c \ge 4$ y $n \le 1$ (en versión declarada y verificada).
9. **Capital en riesgo total (COP):** $\sum CR_i$.
10. **Ahorro comprobado (COP):**
    $$\text{Ahorro} = \sum (\text{valor\_antes} - \text{valor\_despues}) \times \text{valor\_unitario\_cop}$$
    calculado exclusivamente sobre acciones en estado `cerrada` cuya evidencia tenga soporte `verificado`.

---

## 6. Diseño del sistema

### 6.1 Arquitectura
SIGCI opera 100 % en local con arquitectura modular por capas:
- **Configuración y persistencia (`core/config.py`, `core/db.py`):** rutas construidas con `pathlib` relativas al proyecto (tolerante a espacios en el nombre de la carpeta y configurable vía `SIGCI_DATA_DIR`), conexión SQLite con `PRAGMA foreign_keys = ON`.
- **Seguridad (`core/auth.py`):** autenticación por selección de persona y PIN de 4 dígitos almacenado con hash `PBKDF2-SHA256` con sal aleatoria, bloqueo temporal ante intentos fallidos y manejo seguro de excepciones sin exposición de *tracebacks*.
- **Lógica de negocio y trazabilidad (`core/repositorio.py`, `core/acciones.py`, `core/bitacora.py`):** toda escritura ocurre en una transacción atómica (`with conn:`) junto con su registro en la tabla `bitacora`. Dos triggers SQLite (`bitacora_sin_cambios` y `bitacora_sin_borrado`) impiden cualquier `UPDATE` o `DELETE` sobre la bitácora.
- **Cálculos y análisis (`core/calculos.py`, `core/analisis.py`):** funciones puras para indicadores por saber, indicadores globales y desagregación por componente del capital intelectual.
- **Gestión de evidencias (`core/evidencias.py`):** guarda fotos (`jpg`, `jpeg`, `png`, `heic`→`jpg` vía `pillow-heif`) y audios (`m4a`, `mp3`, `wav`, grabación directa) hasta 20 MB en `data/evidencias/<codigo_saber>/` y calcula/verifica SHA-256.
- **Reportes y respaldo (`core/reporte_pdf.py`, `core/respaldo.py`):** generación de PDF auditable con `fpdf2` (índice, 4 indicadores, tabla por componente, gráfica nativa de barras por saber, inventario, verificación SHA-256 marcando en rojo `HUELLA NO COINCIDE` si algún archivo fue alterado, bitácora legible en hora de Colombia y líneas de firma) y respaldo completo `.zip` (`sigci.db` + `evidencias/`).

### 6.2 Modelo de datos
La base SQLite se compone de 9 tablas relacionales: `empresa`, `persona`, `saber`, `dominio`, `aporte`, `evidencia`, `bitacora` (con triggers de inmutabilidad), `accion_mejora` y `corte_mensual`. Ninguna pantalla ofrece borrado destructivo; corregir genera una actualización auditada en bitácora.

### 6.3 Pantallas del sistema
1. **Entrar y Balance (`app.py`, `ui/balance.py`):** acceso por selección de persona y PIN de 4 dígitos; el colaborador entra directo a **Aportar** y el responsable visualiza el **Balance** ejecutivo (4 tarjetas de indicadores, Top 5 por capital en riesgo, gráfica Plotly por saber, sección de **Capital intelectual por componente** con gráfica de barras agrupadas, tabla alfabética de aportes validados por persona sin ranking y contador de pendientes en la barra lateral).

   `[CAPTURA: Balance]`

2. **Aportar (`pages/1_Aportar.py`):** pregunta *"¿Qué quieres compartir hoy?"* con 4 botones guiados con ejemplos (*Algo que sé hacer*, *Una solución*, *Una mejora*, *Algo que enseñé*), adjunto de fotos/audios y grabación directa con `st.audio_input`.

   `[CAPTURA: Aportar]`

3. **Inventario (`pages/2_Inventario.py`):** tabla filtrable por área y componente, y **Hoja de vida** de cada saber (datos, personas con nivel y estado de verificación, evidencias con vista previa/audio y línea de tiempo de la bitácora).

   `[CAPTURA: Hoja de vida]`

4. **Validar (`pages/3_Validar.py`):** revisión exclusiva de responsables (con bloqueo de autovalidación) para aprobar cambios verificados de dominio o documentación, comprobar evidencias de acciones de mejora o rechazar con comentario.

   `[CAPTURA: Validar]`

5. **Acciones de mejora (`pages/4_Acciones.py`):** registro, seguimiento, cierre con valor después y evidencia (con advertencia explícita y motivo obligatorio si el ahorro resulta negativo), cálculo de ahorro comprobado y evolución mensual (`corte_mensual`, evitando cortes duplicados en la misma fecha).
6. **Reporte y configuración (`pages/5_Reporte_y_configuracion.py`):** parametrización de empresa y personas (casilla de autorización Ley 1581 de 2012 y prevención de duplicados), generación de **Reporte PDF** con verificación SHA-256 y líneas de firma, copia de seguridad `.zip` y visor de bitácora legible en hora de Colombia.

   `[CAPTURA: Reporte PDF]`

7. **Ayuda (`pages/6_Ayuda.py`):** guía accesible para todos los roles que explica en lenguaje sencillo qué es SIGCI, las escalas, los niveles de soporte y un glosario cotidiano; reserva los términos académicos del modelo y las fórmulas con ejemplo numérico para el rol de responsable.

---

## 7. Escenarios sectoriales y resultados de demostración — [EMPRESA DEMO] (*Datos ilustrativos*)

Para validar la aplicabilidad multisectorial de **Relevo**, el sistema incorpora cinco plantillas sectoriales ilustrativas (`plantillas/`), cada una con 8 a 10 personas, 10 a 12 saberes críticos, 3 procesos de 4 actividades, un relevo histórico completado, una laguna abierta y un relevo crítico listo para demostración en vivo (*Datos ilustrativos*):

| Plantilla (`plantillas/`) | Sector | Empresa ilustrativa | Saberes / Procesos | Ejemplo de saber crítico en relevo |
| --- | --- | --- | :---: | --- |
| `cafe_exportadora.json` | Agroindustria y exportación | Café Altura S.A.S. | 12 / 3 | Trámite de exportación (DEX y certificado de origen) |
| `manufactura_taller.json` | Manufactura metalmecánica | Aceros y Mecanizados del Valle S.A.S. | 10 / 3 | Programación de centro de mecanizado CNC |
| `salud_consultorio.json` | Salud odontológica | Sonrisa Integral Odontología S.A.S. | 10 / 3 | Ciclo de esterilización y control biológico en autoclave |
| `comercio_ferreteria.json` | Comercio ferretero | Ferretería La Escuadra S.A.S. | 10 / 3 | Formulación y preparación de pinturas en máquina tintométrica |
| `tecnologia_agencia.json` | Tecnología y software | NubeAndes Software S.A.S. | 10 / 3 | Despliegue en producción y rollback seguro |

En la sustentación se presenta el caso **[EMPRESA DEMO]** (*Datos ilustrativos*). A continuación se documentan los resultados completos del escenario de referencia validado en pruebas automatizadas (que aplica bajo exactamente las mismas fórmulas a cualquiera de las cinco plantillas):

### 7.1 Diagnóstico inicial del escenario de referencia (*Datos ilustrativos*)

| Indicador (*Datos ilustrativos*) | Declarado | Verificado |
| --- | ---: | ---: |
| Conocimiento respaldado (ICC) | 44,4 % | 0,0 % |
| Dependencias críticas | 5 | 8 |
| Capital en riesgo total (COP) | \$83.515.000 | \$123.400.000 |
| Ahorro comprobado (COP) | \$0 | \$0 |

| Código | Saber | Comp. | Crit. | S. Decl. | S. Verif. | Exposición (E) | CR Verificado |
| --- | --- | --- | :---: | ---: | ---: | ---: | ---: |
| SAB-003 | Negociar precio y condiciones con compradores internacionales | Relacional | 5 | 15,0 % | 0,0 % | \$32.500.000 | \$32.500.000 |
| SAB-001 | Tramitar la exportación (DEX y certificado de origen) | Estructural | 5 | 31,7 % | 0,0 % | \$19.000.000 | \$19.000.000 |
| SAB-002 | Catar y calificar lotes con protocolo SCA | Humano | 5 | 15,0 % | 0,0 % | \$15.000.000 | \$15.000.000 |
| SAB-007 | Mantener las certificaciones orgánica y de comercio justo | Estructural | 4 | 31,7 % | 0,0 % | \$13.000.000 | \$13.000.000 |
| SAB-006 | Comprar café pergamino a productores | Relacional | 4 | 56,7 % | 0,0 % | \$10.500.000 | \$10.500.000 |
| SAB-008 | Coordinar contenedores con la naviera y el agente de carga | Relacional | 4 | 48,3 % | 0,0 % | \$7.500.000 | \$7.500.000 |
| SAB-012 | Hacer el mantenimiento de la trilladora | Humano | 3 | 15,0 % | 0,0 % | \$7.500.000 | \$7.500.000 |
| SAB-004 | Calibrar la tostadora para el perfil de exportación | Humano | 4 | 56,7 % | 0,0 % | \$6.500.000 | \$6.500.000 |
| SAB-005 | Mantener la trazabilidad de lotes por finca | Estructural | 4 | 73,3 % | 0,0 % | \$4.000.000 | \$4.000.000 |
| SAB-009 | Liquidar nómina y seguridad social | Estructural | 3 | 48,3 % | 0,0 % | \$4.000.000 | \$4.000.000 |
| SAB-010 | Controlar el inventario de bodega | Estructural | 3 | 83,3 % | 0,0 % | \$2.000.000 | \$2.000.000 |
| SAB-011 | Emitir facturación electrónica | Estructural | 3 | 90,0 % | 0,0 % | \$1.900.000 | \$1.900.000 |

### 7.2 Escenario demo previo (5 aportes validados + 1 acción de mejora — *Datos ilustrativos*)
El módulo `seed/escenario_demo.py` registra y valida mediante `core/repositorio.py` cinco aportes con evidencias de texto y una acción de mejora cerrada con evidencia comprobada:
1. **Jorge** (`SAB-004`, calibración de tostadora) → validado por **Laura** (dominio nivel 2).
2. **Diana** (`SAB-005`, trazabilidad de lotes) → validado por **Jorge** (dominio nivel 2).
3. **Paola** (`SAB-011`, facturación electrónica) → validado por **Laura** (documentación nivel 3).
4. **Paola** (`SAB-009`, liquidación de nómina) → validado por **Jorge** (dominio nivel 4).
5. **Andrés** (`SAB-001`, trámite de exportación DEX y certificado de origen) → validado por **Jorge** (dominio nivel 4).
6. **Acción de mejora en `SAB-005`:** Jorge implementa la planilla única de registro de lotes reduciendo la búsqueda de datos de **20 a 6 horas/mes** a \$25.000/hora (**\$350.000 de ahorro comprobado** tras validación de la evidencia por Laura).

Con este escenario demo (*Datos ilustrativos*), el ICC verificado pasa de `0,0 %` a **8,3 %**, el capital en riesgo baja de **\$123.400.000** a **\$117.425.000** (**-\$5.975.000**) y el ahorro comprobado asciende a **\$350.000**.

### 7.3 Efecto de la demostración en vivo (*Andrés → Felipe → Laura* — *Datos ilustrativos*)
Partiendo del escenario demo, **Andrés** enseña el trámite de exportación (`SAB-001`) a **Felipe**, registra el aporte *"Algo que enseñé"* con la foto de la lista de asistencia, y **Laura** lo valida subiendo a Felipe a **nivel 2 verificado** (*Lo hace solo*):
- `SAB-001` pasa de **1 a 2 personas verificadas** (Andrés y Felipe) y **deja de ser una dependencia crítica**.
- Su solidez verificada sube de **15,0 %** a **40,0 %** (+25,0 puntos; la declarada sube de **31,7 %** a **56,7 %**).
- Su capital en riesgo cae de **\$16.150.000** a **\$11.400.000** (**-\$4.750.000**).

| Indicador (*Datos ilustrativos*) | Piloto base | Escenario demo | Después de demo en vivo |
| --- | ---: | ---: | ---: |
| Conocimiento respaldado (ICC) verificado | 0,0 % | 8,3 % | **11,0 %** |
| Conocimiento respaldado (ICC) declarado | 44,4 % | 44,4 % | **47,0 %** |
| Dependencias críticas verificadas | 8 | 8 | **7** |
| Dependencias críticas declaradas | 5 | 5 | **4** |
| Capital en riesgo total verificado (COP) | \$123.400.000 | \$117.425.000 | **\$112.675.000** |
| Capital en riesgo total declarado (COP) | \$83.515.000 | \$83.515.000 | **\$78.765.000** |
| Ahorro comprobado (COP) | \$0 | \$350.000 | **\$350.000** |

### 7.4 Análisis por componente del capital intelectual (*Datos ilustrativos*)
Al desagregar el inventario con `core/analisis.py` según los tres componentes del Modelo Intellectus, se observan perfiles de riesgo claramente diferenciados:

| Componente (*Datos ilustrativos*) | Saberes | ICC Decl. | ICC Verif. (demo → post-demo) | Dep. críticas verif. (demo → post-demo) | Capital en riesgo (demo → post-demo) |
| --- | :---: | ---: | :---: | :---: | :---: |
| **Capital humano** | 3 | 28,9 % | 5,0 % → 5,0 % | 2 → 2 | \$28.025.000 → \$28.025.000 |
| **Capital estructural** | 6 | 56,5 % → 62,2 % | 15,0 % → **20,7 %** | 3 → **2** | \$38.900.000 → **\$34.150.000** |
| **Capital relacional** | 3 | 38,1 % | 0,0 % → 0,0 % | 3 → 3 | \$50.500.000 → \$50.500.000 |
| **Total empresa** | **12** | **44,4 % → 47,0 %** | **8,3 % → 11,0 %** | **8 → 7** | **\$117.425.000 → \$112.675.000** |

El análisis por componente revela que, incluso después de fortalecer el **Capital estructural** con la transferencia de `SAB-001` (que sube su ICC verificado a **20,7 %** y reduce su riesgo a **\$34.150.000**), el **Capital relacional** concentra el mayor capital en riesgo de la empresa (**\$50.500.000**, el 44,8 % del total post-demo) con **0,0 %** de respaldo verificado y **3 dependencias críticas** (negociación internacional, compra a productores y coordinación con navieras).

---

## 8. Pruebas realizadas (CP-01 a CP-10 y pruebas de interfaz)

Todas las pruebas se ejecutan con `pytest` sobre carpetas temporales aisladas (`tests/conftest.py` y `SIGCI_DATA_DIR`), sin alterar la base de datos de producción:

| Caso | Descripción | Módulo de prueba | Resultado |
| --- | --- | --- | :---: |
| CP-01 | Solidez $S$ con $n=1$ y $d=1$ equivale a $31{,}7\,\%$ | `tests/test_calculos.py` | Aprobado |
| CP-02 | Solidez $S$ con $n=2$ y $d=3$ equivale a $90{,}0\,\%$ | `tests/test_calculos.py` | Aprobado |
| CP-03 | Capital en riesgo de `SAB-001` con $S_{\text{ver}} = 31{,}7\,\%$ = \$12.983.333 (±1) | `tests/test_calculos.py` | Aprobado |
| CP-04 | ICC con criticidad total 0 devuelve 0 sin error | `tests/test_calculos.py` | Aprobado |
| CP-05 | Foto HEIC se convierte y guarda como JPG válido con huella SHA-256 | `tests/test_evidencias.py` | Aprobado |
| CP-06 | Audio M4A se guarda en la carpeta del saber con huella SHA-256 | `tests/test_evidencias.py` | Aprobado |
| CP-07 | `UPDATE` o `DELETE` sobre `bitacora` falla por trigger SQLite | `tests/test_calculos.py` | Aprobado |
| CP-08 | Un usuario no puede validar su propio aporte | `tests/test_flujo.py`, `tests/test_calculos.py` | Aprobado |
| CP-09 | Validar aporte Andrés→Felipe→Laura sube ICC, baja CR y queda en bitácora | `tests/test_flujo.py`, `tests/test_calculos.py` | Aprobado |
| CP-10 | Alterar un archivo de evidencia en disco falla `verificar_huella` y el PDF marca `HUELLA NO COINCIDE` | `tests/test_reporte.py` | Aprobado |

Adicionalmente se ejecutan pruebas unitarias del análisis por componente (`tests/test_analisis.py`), acciones de mejora y cortes mensuales (`tests/test_acciones.py`), exportación de respaldo `.zip` (`tests/test_reporte.py`) y pruebas automatizadas de interfaz con `streamlit.testing.v1.AppTest` (`tests/test_interfaz_gemini.py`) que verifican control de acceso por rol, generación de PDF, creación/cierre de acciones y renderizado del Balance y de la pantalla de Ayuda.

---

## 9. Discusión

Los resultados del piloto ilustrativo (**Café Altura S.A.S.**) permiten discutir tres aportes prácticos del modelo propuesto frente a la literatura de capital intelectual:

1. **La brecha entre conocimiento declarado y verificado como motor de gestión:** al contrastar un ICC declarado inicial de **44,4 %** con un ICC verificado de **0,0 %**, SIGCI hace explícita la "ilusión de respaldo" que suele ocultar las encuestas tradicionales. En línea con **Dumay, Guthrie y Rooney (2020)**, la medición adquiere valor gerencial cuando obliga a respaldar afirmaciones con evidencias verificables y promueve conversaciones concretas sobre transferencia de conocimiento.
2. **Priorización basada en componentes y riesgo monetario:** mientras el enfoque financiero del VAIC (**Pulic, 1998**) ofrece una mirada agregada del desempeño contable, el análisis por componente de SIGCI muestra *dónde* actuar primero: en el escenario ilustrativo, el **Capital relacional** concentra **\$50.500.000** en riesgo sin respaldo verificado, superando al estructural y al humano. Esta visibilidad facilita decisiones focalizadas de capacitación y documentación en pymes con recursos limitados (Ferreira, Fernandes y Veiga, 2021; Giampaoli et al., 2024).
3. **Equilibrio entre rigor de auditoría y adopción cotidiana:** la combinación de capturas sencillas en lenguaje llano (fotos, audios, notas breves) con controles técnicos transparentes (SHA-256, triggers SQLite, separación de roles y Ley 1581 de 2012) demuestra que una pyme no necesita infraestructura en la nube ni licencias costosas para contar con trazabilidad auditable.

---

## 10. Conclusiones, limitaciones y trabajo futuro

### 10.1 Conclusiones
- Se diseñó e implementó **SIGCI**, una aplicación web local en Python, Streamlit y SQLite que permite inventariar saberes críticos, respaldarlos con evidencias multimedia auditables y cuantificar el capital intelectual de una pyme en indicadores declarados y verificados, análisis por componente y pesos colombianos.
- El caso piloto ilustrativo (**Café Altura S.A.S.**) demostró la sensibilidad y utilidad práctica del modelo: cinco avances validados y una acción de mejora redujeron el capital en riesgo en **\$5.975.000** y acreditaron **\$350.000** en ahorro comprobado; posteriormente, una sola transferencia validada en `SAB-001` (*Andrés → Felipe → Laura*) elevó el ICC verificado de **8,3 % a 11,0 %**, redujo las dependencias críticas verificadas de **8 a 7** y mitigó **\$4.750.000** adicionales de riesgo.
- La batería completa de pruebas automatizadas (CP-01 a CP-10, análisis por componente, acciones, respaldo `.zip` e interfaz `AppTest`) confirma la integridad de los cálculos, la inmutabilidad de la bitácora y la detección efectiva de alteraciones en archivos de evidencia.

### 10.2 Limitaciones
- **Operación local mononodo:** diseñada para ejecutarse en un computador local o red interna de oficina con SQLite; no contempla alta concurrencia distribuida.
- **Datos ilustrativos:** las cifras de Café Altura S.A.S. son demostrativas y no provienen de una medición empírica en campo.
- **Calibración interna de costos:** la exposición económica depende del valor hora y del costo del día de parada definidos por la gerencia.

### 10.3 Trabajo futuro
- Ejecutar un piloto real de 3 a 6 meses en una pyme colombiana para evaluar la evolución longitudinal de los cortes mensuales y la adopción por parte del personal operativo.
- Incorporar exportación de inventario y análisis por componente a Excel/CSV y recordatorios de revisión periódica de procedimientos.
- Evaluar despliegues en red local con copias de seguridad programadas automáticamente.

---

## 11. Referencias

- Brooking, A. (1996). *Intellectual capital: Core asset for the third millennium enterprise*. International Thomson Business Press.
- Bueno, E., Salmador, M. P., y Merino, C. (2008). Génesis, concepto y desarrollo del capital intelectual en la economía del conocimiento: una reflexión sobre el Modelo Intellectus y sus aplicaciones. *Estudios de Economía Aplicada*, 26(2), 43–63.
- Camisón, C., Palacios, D., y Devece, C. (2000). Un nuevo modelo para la medición del capital intelectual en la empresa: el modelo Nova. *X Congreso Nacional de ACEDE*, Oviedo.
- Cosa, M., Pedro, E., y Urban, B. (2024). How to measure the intellectual capital of SMEs: A systematic literature review and future research agenda. *Journal of Intellectual Capital*.
- Dumay, J., Guthrie, J., y Rooney, J. (2020). Being critical about intellectual capital accounting in 2020: An overview. *Critical Perspectives on Accounting*, 70, 102185.
- Edvinsson, L., y Malone, M. S. (1997). *Intellectual capital: Realizing your company's true value by finding its hidden brainpower*. HarperBusiness.
- Ferreira, J. J., Fernandes, C. I., y Veiga, P. M. (2021). The effects of knowledge spillovers, digital capabilities, and innovation on firm performance: A moderated mediation model. *Technological Forecasting and Social Change*.
- Giampaoli, D., Ciambotti, M., Bontis, N., y Pellegrini, M. M. (2024). Intellectual capital and knowledge management in SMEs: Empirical insights and managerial implications. *Journal of Knowledge Management*.
- Grupo Intellectus. (2011). *Modelo Intellectus: Medición y gestión del capital intelectual* (Documento Intellectus n.º 9/10). Centro de Investigación sobre la Sociedad del Conocimiento (CIC – IADE), Universidad Autónoma de Madrid.
- Na-Nan, K., Kanthong, S., Joungtrakul, J., y Smith, I. D. (2021). Mediating effects of job satisfaction and organizational commitment between problems with performance appraisal and organizational citizenship behavior / intellectual capital development in SMEs. *Sustainability*.
- Pulic, A. (1998). Measuring the performance of intellectual potential in knowledge economy. *2nd McMaster World Congress on Measuring and Managing Intellectual Capital*.
- Sveiby, K. E. (1997). *The new organizational wealth: Managing & measuring knowledge-based assets*. Berrett-Koehler Publishers.
