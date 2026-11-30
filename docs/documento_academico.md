# SIGCI: Sistema de Gestión y Cuantificación del Capital Intelectual para Pymes

**Universidad:** [UNIVERSIDAD]  
**Programa:** [PROGRAMA]  
**Docente:** [DOCENTE]  
**Autor:** Federico Tavera Toro  
**Fecha:** [FECHA]  

> **Nota metodológica:** Todos los datos del caso piloto (**Café Altura S.A.S.**) incluidos en este documento son **Datos ilustrativos** construidos con fines académicos y de demostración.

---

## 1. Introducción

En las pequeñas y medianas empresas (pymes), gran parte del valor operativo y comercial no reposa en manuales ni en sistemas formales, sino en el conocimiento tácito acumulado por unas pocas personas clave: cómo calibrar una máquina, cómo tramitar una exportación o cómo negociar con un cliente internacional. Cuando una de estas personas se ausenta o se retira de la organización, la empresa enfrenta curvas de aprendizaje costosas, errores operativos y días de parada que rara vez se miden de manera sistemática.

**SIGCI (Sistema de Gestión de Capital Intelectual)** es una aplicación web local desarrollada en Python 3.11+, Streamlit y SQLite que permite a una pyme inventariar sus saberes críticos, respaldarlos con evidencias verificables (texto, fotografías y audios con huella criptográfica SHA-256), separar explícitamente lo *declarado* de lo *verificado* mediante una bitácora inmutable, y traducir el riesgo de pérdida de conocimiento a indicadores ejecutivos y a pesos colombianos (COP).

---

## 2. Planteamiento del problema

Las pymes enfrentan tres vacíos recurrentes en la gestión de su conocimiento organizacional:

1. **Invisibilidad del riesgo de conocimiento:** la gerencia suele conocer intuitivamente quién "sabe hacer las cosas", pero no dispone de un inventario estructurado que mida cuántas personas dominan cada saber crítico ni qué tan documentado está.
2. **Brecha entre lo declarado y lo comprobado:** los diagnósticos basados únicamente en autoevaluaciones o encuestas sobreestiman la madurez real del conocimiento, porque carecen de evidencias verificadas por un tercero y de trazabilidad auditable.
3. **Ausencia de valoración económica accesible:** los modelos tradicionales de capital intelectual suelen exigir consultorías extensas o software complejo en la nube, lo que los hace inviables para empresas de 5 a 50 personas que necesitan herramientas sencillas, locales, sin costos recurrentes y en un lenguaje comprensible para el equipo operativo.

---

## 3. Objetivos

### 3.1 Objetivo general
Diseñar e implementar un sistema web local (**SIGCI**) que permita a una pyme registrar sus saberes clave, respaldarlos con evidencias auditables y cuantificar su capital intelectual en indicadores de respaldo, dependencias críticas y capital en riesgo en pesos colombianos.

### 3.2 Objetivos específicos
- Estructurar un modelo de cuantificación transparente que diferencie cada indicador en dos versiones: **declarado** y **verificado**.
- Implementar un flujo de captura de evidencias (texto, fotos con conversión automática HEIC→JPG y audios) con verificación de integridad mediante huella SHA-256 y una bitácora inmutable que impida modificaciones o borrados.
- Garantizar controles de gobernanza básicos: separación de roles (*responsable* y *colaborador*), prohibición de autovalidación y autorización de tratamiento de datos personales conforme a la Ley 1581 de 2012.
- Validar el funcionamiento integral del sistema mediante un caso piloto ilustrativo (**Café Altura S.A.S.**) y una batería de pruebas automatizadas (CP-01 a CP-10).

---

## 4. Marco teórico

El diseño de SIGCI sintetiza aportes de tres referentes clásicos de la medición del capital intelectual, adaptados a la realidad operativa de una pyme:

### 4.1 Modelo Intellectus (CIC – IADE)
El **Modelo Intellectus** (Bueno et al., 2003/2011) organiza el capital intelectual en componentes claros —**Capital Humano**, **Capital Estructural** y **Capital Relacional**— y propone una estructura modular basada en elementos, variables e indicadores. SIGCI adopta esta tripartición directamente en el inventario de saberes (`humano`, `estructural`, `relacional`), pero traduce las etiquetas en la interfaz operativa a lenguaje llano para el colaborador (*"Lo que saben las personas"*, *"Procesos y documentos"*, *"Relaciones con clientes y aliados"*).

### 4.2 Navegador Skandia (Edvinsson y Malone, 1997)
El **Navegador Skandia** destacó que el valor de una organización se explica tanto por su capital financiero como por su capital intelectual, y propuso tableros de control que vinculan el conocimiento con el enfoque de procesos, renovación y resultados económicos. De este enfoque, SIGCI toma la presentación en un **Balance ejecutivo** con indicadores sintéticos y la traducción del riesgo de conocimiento a una magnitud monetaria (capital en riesgo y ahorro comprobado en COP) que facilita la toma de decisiones gerenciales.

### 4.3 Monitor de Activos Intangibles (Sveiby, 1997)
Karl-Erik **Sveiby** propuso medir los activos intangibles a partir de competencias individuales, estructura interna y estructura externa, enfatizando tres dimensiones de gestión: crecimiento/renovación, eficiencia y **estabilidad/riesgo**. SIGCI operacionaliza directamente la dimensión de estabilidad mediante el cálculo de **respaldo humano** $R(n)$, **dependencias críticas** (saberes de alta criticidad concentrados en una sola persona o menos) y **riesgo ponderado por criticidad**.

### 4.4 Gestión del conocimiento en pymes
La literatura sobre gestión del conocimiento en pymes (Nonaka y Takeuchi, 1995; Desouza y Awazu, 2006) subraya que la conversión de conocimiento tácito a explícito (socialización y exteriorización) fracasa cuando exige trámites burocráticos extensos. Por ello, SIGCI reduce la fricción de captura mediante botones guiados con ejemplos cotidianos (*"Algo que sé hacer"*, *"Una solución"*, *"Una mejora"*, *"Algo que enseñé"*) y soporte nativo para fotos de celular (HEIC/JPG/PNG) y notas de voz (M4A/MP3/WAV).

---

## 5. Metodología de cuantificación

Todos los cálculos están centralizados como funciones puras en `core/calculos.py`, con parámetros configurables en `core/config.py`. Ninguna pantalla calcula fórmulas por su cuenta.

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
- **Niveles de soporte:** los registros *declarados* (sin archivo) y *soportados* (con archivo aún sin validar) solo alimentan el índice **declarado**. Un nivel pasa a **verificado** únicamente cuando un responsable distinto de quien subió la evidencia la valida.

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
   Calculado tanto en versión declarada como verificada.
8. **Dependencias críticas:** número de saberes con $c \ge 4$ y $n \le 1$ (en versión declarada y verificada).
9. **Capital en riesgo total (COP):** $\sum CR_i$.
10. **Ahorro comprobado (COP):**
    $$\text{Ahorro} = \sum (\text{valor\_antes} - \text{valor\_despues}) \times \text{valor\_unitario\_cop}$$
    calculado exclusivamente sobre acciones en estado `cerrada` cuya evidencia tenga soporte `verificado`.

---

## 6. Diseño del sistema

### 6.1 Arquitectura
SIGCI opera 100 % en local con arquitectura modular por capas:
- **Configuración y persistencia (`core/config.py`, `core/db.py`):** rutas construidas con `pathlib` relativas al proyecto (tolerante a espacios en el nombre de la carpeta), conexión SQLite con `PRAGMA foreign_keys = ON`.
- **Seguridad (`core/auth.py`):** autenticación mediante selección de usuario y PIN de 4 dígitos almacenado con hash `PBKDF2-SHA256` con sal aleatoria.
- **Lógica de negocio y trazabilidad (`core/repositorio.py`, `core/acciones.py`, `core/bitacora.py`):** toda escritura ocurre en una transacción atómica (`with conn:`) que inserta simultáneamente su rastro JSON (*antes* y *después*) en la tabla `bitacora`. Dos triggers SQLite (`bitacora_sin_cambios` y `bitacora_sin_borrado`) impiden cualquier `UPDATE` o `DELETE` sobre la bitácora.
- **Cálculos puros (`core/calculos.py`):** fórmulas sin acceso a base de datos ni a interfaz.
- **Gestión de evidencias (`core/evidencias.py`):** guarda fotos (`jpg`, `jpeg`, `png`, `heic`→`jpg` vía `pillow-heif`) y audios (`m4a`, `mp3`, `wav`, grabación directa) hasta 20 MB en `data/evidencias/<codigo_saber>/` y calcula/verifica SHA-256.
- **Reportes y respaldo (`core/reporte_pdf.py`, `core/respaldo.py`):** generación de PDF auditable con `fpdf2` (verificando en vivo la huella de cada evidencia y marcando en rojo `HUELLA NO COINCIDE` si algún archivo fue alterado) y exportación de respaldo completo `.zip` (`sigci.db` + `evidencias/`).

### 6.2 Modelo de datos
La base SQLite se compone de 9 tablas relacionales: `empresa`, `persona`, `saber`, `dominio`, `aporte`, `evidencia`, `bitacora` (con triggers de inmutabilidad), `accion_mejora` y `corte_mensual`. Ninguna pantalla ofrece borrado destructivo; corregir genera una actualización registrada en bitácora.

### 6.3 Pantallas del sistema
1. **Entrar y Balance (`app.py`, `ui/balance.py`):** acceso por selección de persona y PIN de 4 dígitos; el colaborador entra directo a **Aportar** y el responsable visualiza el **Balance** ejecutivo (4 tarjetas de indicadores, Top 5 por capital en riesgo, gráfica Plotly por semáforo, tabla alfabética de aportes validados por persona sin ranking y contador de pendientes en la barra lateral).

   `[CAPTURA: Balance]`

2. **Aportar (`pages/1_Aportar.py`):** pregunta *"¿Qué quieres compartir hoy?"* con 4 botones guiados con ejemplos (*Algo que sé hacer*, *Una solución*, *Una mejora*, *Algo que enseñé*), adjunto de fotos/audios y grabación directa con `st.audio_input`.

   `[CAPTURA: Aportar]`

3. **Inventario (`pages/2_Inventario.py`):** tabla filtrable por área y componente, y **Hoja de vida** de cada saber (datos, personas con nivel y estado de verificación, evidencias con vista previa/audio y línea de tiempo de la bitácora).

   `[CAPTURA: Hoja de vida]`

4. **Validar (`pages/3_Validar.py`):** revisión exclusiva de responsables (con bloqueo de autovalidación) para aprobar cambios verificados de dominio o documentación, comprobar evidencias de acciones de mejora o rechazar con comentario.

   `[CAPTURA: Validar]`

5. **Acciones de mejora (`pages/4_Acciones.py`):** registro, seguimiento, cierre con valor después y evidencia, cálculo de ahorro comprobado y evolución mensual (`corte_mensual`).
6. **Reporte y configuración (`pages/5_Reporte_y_configuracion.py`):** parametrización de empresa y personas (casilla de autorización Ley 1581 de 2012), generación de **Reporte PDF** con verificación SHA-256 y líneas de firma, copia de seguridad `.zip` y visor de bitácora de solo lectura.

   `[CAPTURA: Reporte PDF]`

---

## 7. Resultados del piloto — Café Altura S.A.S. (*Datos ilustrativos*)

El piloto ilustrativo modela una pyme exportadora de café especial de **9 empleados** (2 responsables: Laura y Jorge; 7 colaboradores), con **valor hora de \$25.000** y **costo por día de parada de \$1.500.000**, y **12 saberes críticos** distribuidos en los tres componentes. Al inicio del piloto nada está verificado (`verificado = 0`, `nivel_doc_verificado = 0`).

### 7.1 Diagnóstico inicial (*Datos ilustrativos*)

| Indicador | Declarado | Verificado |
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

Este contraste evidencia el principal hallazgo del modelo: aunque la empresa cree tener **44,4 %** de su conocimiento respaldado, sin evidencias validadas su respaldo verificable es **0,0 %** y su capital en riesgo asciende a **\$123.400.000**, concentrado en el Top 5 (que reúne \$90.000.000, el 72,9 % de la exposición total).

### 7.2 Escenario demo previo (5 aportes validados — *Datos ilustrativos*)
Para mostrar la evolución del sistema desde el estado base (`0,0 %` verificado) antes de la demostración en vivo, el módulo `seed/escenario_demo.py` registra y valida cinco aportes con evidencias de texto a través de `core/repositorio.py` (dejando trazabilidad completa en la bitácora):
1. **Jorge** (`SAB-004`, calibración de tostadora) → validado por **Laura** (dominio nivel 2).
2. **Diana** (`SAB-005`, trazabilidad de lotes) → validado por **Jorge** (dominio nivel 2).
3. **Paola** (`SAB-011`, facturación electrónica) → validado por **Laura** (documentación nivel 3).
4. **Paola** (`SAB-009`, liquidación de nómina) → validado por **Jorge** (dominio nivel 4).
5. **Andrés** (`SAB-001`, trámite de exportación DEX y certificado de origen) → validado por **Jorge** (dominio nivel 4).

Con estos cinco aportes validados (*Datos ilustrativos*), el Balance de **Café Altura S.A.S.** pasa de `0,0 %` a **8,3 %** de conocimiento respaldado verificado, y el capital en riesgo total verificado baja de **\$123.400.000** a **\$117.425.000** (**-\$5.975.000**). En este punto, `SAB-001` cuenta con 1 persona verificada (Andrés), solidez verificada de **15,0 %**, capital en riesgo de **\$16.150.000** y continúa siendo una **dependencia crítica**.

### 7.3 Efecto de la demostración en vivo (*Andrés → Felipe → Laura* — *Datos ilustrativos*)
Partiendo del escenario demo anterior, cuando **Andrés** enseña el trámite de exportación (`SAB-001`) a **Felipe**, registra el aporte *"Algo que enseñé"* con la foto de la lista de asistencia, y **Laura** (gerente) lo valida subiendo a Felipe a **nivel 2 verificado** (*Lo hace solo*):
- `SAB-001` pasa de **1 a 2 personas verificadas** (Andrés y Felipe), por lo que **deja de ser una dependencia crítica** tanto en el índice verificado como en el declarado.
- La solidez verificada de `SAB-001` sube de **15,0 %** a **40,0 %** (+25,0 puntos porcentuales; la declarada sube de **31,7 %** a **56,7 %**).
- El capital en riesgo de `SAB-001` cae de **\$16.150.000** a **\$11.400.000** (**-\$4.750.000** mitigados con una sola transferencia validada).

| Indicador (*Datos ilustrativos*) | Piloto base (sin validar) | Escenario demo (5 aportes) | Después de demo en vivo |
| --- | ---: | ---: | ---: |
| Conocimiento respaldado (ICC) verificado | 0,0 % | 8,3 % | **11,0 %** |
| Conocimiento respaldado (ICC) declarado | 44,4 % | 44,4 % | **47,0 %** |
| Dependencias críticas verificadas | 8 | 8 | **7** |
| Dependencias críticas declaradas | 5 | 5 | **4** |
| Capital en riesgo total verificado (COP) | \$123.400.000 | \$117.425.000 | **\$112.675.000** |
| Capital en riesgo total declarado (COP) | \$83.515.000 | \$83.515.000 | **\$78.765.000** |
| Ahorro comprobado (COP) | \$0 | \$0 | \$0 |

---

## 8. Pruebas realizadas (CP-01 a CP-10)

Todas las pruebas se ejecutan con `pytest` sobre carpetas temporales aisladas (`tests/conftest.py`), sin alterar la base de datos de producción:

| Caso | Descripción | Módulo de prueba | Resultado |
| --- | --- | --- | :---: |
| CP-01 | Solidez $S$ con $n=1$ y $d=1$ equivale a $31{,}7\,\%$ | `tests/test_calculos.py` | Aprobado |
| CP-02 | Solidez $S$ con $n=2$ y $d=3$ equivale a $90{,}0\,\%$ | `tests/test_calculos.py` | Aprobado |
| CP-03 | Capital en riesgo de `SAB-001` con $S_{\text{ver}} = 31{,}7\,\%$ = \$12.983.333 (±1) | `tests/test_calculos.py` | Aprobado |
| CP-04 | ICC con criticidad total 0 devuelve 0 sin error | `tests/test_calculos.py` | Aprobado |
| CP-05 | Foto HEIC se convierte y guarda como JPG válido con huella SHA-256 | `tests/test_evidencias.py` | Aprobado |
| CP-06 | Audio M4A se guarda en la carpeta del saber con huella SHA-256 | `tests/test_evidencias.py` | Aprobado |
| CP-07 | `UPDATE` o `DELETE` sobre `bitacora` falla por trigger SQLite | `tests/test_calculos.py` | Aprobado |
| CP-08 | Un usuario no puede validar su propio aporte | `tests/test_flujo.py` | Aprobado |
| CP-09 | Validar aporte Andrés→Felipe→Laura sube ICC, baja CR y queda en bitácora | `tests/test_flujo.py` | Aprobado |
| CP-10 | Alterar un archivo de evidencia en disco falla `verificar_huella` y el PDF marca `HUELLA NO COINCIDE` | `tests/test_reporte.py` | Aprobado |

Adicionalmente se verificaron las reglas de acciones de mejora (ahorro comprobado solo con estado `cerrada` y evidencia `verificado`), cortes mensuales y exportación de respaldo `.zip` (`tests/test_acciones.py` y `tests/test_reporte.py`).

---

## 9. Limitaciones y trabajo futuro

### Limitaciones
- **Operación local mononodo:** diseñada para ejecutarse en un computador local o red interna de oficina con SQLite; no contempla concurrencia masiva distribuida.
- **Datos del piloto ilustrativos:** las cifras de Café Altura S.A.S. son demostrativas y no corresponden a una medición empírica en campo de una empresa real.
- **Estimación económica basada en supuestos internos:** el valor hora y el costo del día de parada dependen de la calibración que realice la gerencia.

### Trabajo futuro
- Despliegue piloto con una pyme real durante 3 a 6 meses para evaluar la evolución mensual real del ICC y el retorno sobre las acciones de mejora.
- Incorporación de exportación a Excel/CSV del inventario y de alertas automáticas de vencimiento de documentación periódica.
- Soporte multiusuario sobre red local con copias de seguridad programadas automáticamente.
