# Relevo — Gestión de Capital Intelectual y Transferencia de Conocimiento para Pymes

> *Que el conocimiento no se vaya con la persona*

Aplicación web construida en **Python 3.11+**, **Streamlit** y **SQLite** para que **cualquier pyme** (manufactura, salud, comercio, tecnología, agroindustria o servicios) mapee sus procesos, registre sus saberes clave, transfiera conocimiento de mentores a aprendices con apoyo de IA (Groq o modo 100 % sin internet), otorgue reconocimiento y bonos al mentor, y cuantifique en pesos colombianos (COP) el riesgo de pérdida de conocimiento eliminado.

---

## Interfaz conversacional + Panel ejecutivo

Relevo está diseñado como **un chat** para eliminar la barrera de los formularios:
- **En el chat:** el mentor conversa en el *Café* para documentar su saber, el aprendiz pregunta dudas (citando al mentor autor o registrando una laguna) y realiza su simulacro, y el gerente pregunta por riesgos, dependencias, relevos o prioridades del día (`ia.responder_gerencia`).
- **En el Panel (responsables):** la primera pestaña es el **Balance** resumido (3 cifras arriba: *Capital en riesgo*, *Relevos activos*, *Cobertura de procesos* + *Qué atender hoy* + botón *¿Cómo funciona?* + todo el detalle plegable).

## Plantillas sectoriales incluidas (`plantillas/`)

El sistema no está amarrado a ningún sector: incluye 5 plantillas listas para demostración o adaptación (y configuración asistida por IA para cualquier otra empresa):
- `plantillas/cafe_exportadora.json` — Exportadora de café especial (*Datos ilustrativos*).
- `plantillas/manufactura_taller.json` — Taller metalmecánico (*Datos ilustrativos*).
- `plantillas/salud_consultorio.json` — Consultorio odontológico (*Datos ilustrativos*).
- `plantillas/comercio_ferreteria.json` — Ferretería y suministros (*Datos ilustrativos*).
- `plantillas/tecnologia_agencia.json` — Agencia de desarrollo de software (*Datos ilustrativos*).

---

## Requisitos

- Python 3.11 o superior (código compatible con Python 3.11; probado en este equipo con Python 3.14.8 y Streamlit 1.67).
- Dependencias listadas en `requirements.txt`:
  - `streamlit`, `plotly`, `fpdf2`, `Pillow`, `pillow-heif`, `pandas`, `pytest`.

---

## Instalación

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

---

## Ejecución

Desde la raíz del proyecto:

```powershell
streamlit run app.py
```

Al iniciar por primera vez con la carpeta `data/` vacía, la aplicación crea automáticamente `data/sigci.db`, `data/evidencias/` y carga el piloto ilustrativo **Café Altura S.A.S.** (*Datos ilustrativos*). También puedes cargar únicamente el piloto desde terminal con `python -m seed.piloto_cafe`. La carpeta `data/` está en `.gitignore` y se regenera automáticamente cuando se elimina.

### Acceso al piloto (Datos ilustrativos)

- **Empresa de ejemplo:** Café Altura S.A.S. (*Datos ilustrativos*)
- **PIN para todos los usuarios del piloto:** `1234`
- **Responsables:**
  - **Laura** (Gerente)
  - **Jorge** (Jefe de producción)
- **Colaboradores:**
  - **Andrés** (Comercio exterior), **Marcela** (Catadora), **Camilo** (Operario de tostión), **Diana** (Bodega), **Paola** (Contadora), **Felipe** (Asistente administrativo), **Luis** (Operario de trilla).

### Cómo cargar el escenario demo (Datos ilustrativos)

Para iniciar la sustentación con 5 aportes ya validados en la bitácora (y que el Balance no arranque en `0,0 %`), ejecuta antes de abrir Streamlit:

```powershell
# Carga el piloto (si falta) + 5 avances validados
python -m seed.escenario_demo

# O borra data/ y recarga todo desde cero (cierra Streamlit antes en Windows)
python -m seed.escenario_demo --desde-cero
```

Cifras iniciales del escenario demo (*Datos ilustrativos*, 5 aportes validados + 1 acción de mejora en `SAB-005`):
- **Conocimiento respaldado (ICC):** `8,3 %` verificado · `44,4 %` declarado
- **Dependencias críticas:** `8` verificadas · `5` declaradas
- **Capital en riesgo total:** `$117.425.000`
- **Ahorro comprobado:** `$350.000`

### Guion corto de la demostración en vivo (3 minutos)

1. **Laura (PIN `1234`) → Balance:** mostrar el punto de partida del escenario demo (`8,3 %` verificado, `8` dependencias críticas, `$117.425.000` en riesgo; `SAB-001` en `$16.150.000`). Cerrar sesión.
2. **Andrés (PIN `1234`) → Aportar:** elegir *"Algo que enseñé"*, seleccionar `SAB-001` (*Tramitar la exportación*), describir la capacitación a Felipe y adjuntar una foto (por ejemplo la lista de asistencia). Queda en estado **En revisión**. Cerrar sesión.
3. **Laura (PIN `1234`) → Validar:** abrir el aporte de Andrés, revisar la foto y validarlo asignando a **Felipe** el **nivel 2 (Lo hace solo)** en `SAB-001`.
4. **Verificar impacto en Balance, Inventario y PDF:**
   - El **ICC verificado** sube de `8,3 %` a **`11,0 %`** (declarado `44,4 %` → `47,0 %`).
   - Las **dependencias críticas verificadas** bajan de `8` a **`7`** (`SAB-001` pasa a 2 personas verificadas).
   - El **capital en riesgo total** baja de `$117.425.000` a **`$112.675.000`** (**`-$4.750.000`**).
   - En **Inventario → SAB-001** se observa la **Hoja de vida** con la foto y la línea de tiempo, y en **Reporte y configuración** se descarga el **Reporte PDF** con huellas SHA-256 y líneas de firma.

---

## Pantallas principales

1. **Inicio / Balance (`app.py` + `ui/balance.py`)**
   - Inicio de sesión por nombre y PIN de 4 dígitos (guardado con hash PBKDF2-SHA256).
   - Para **responsables**: Balance con 4 indicadores (conocimiento respaldado ICC, dependencias críticas, capital en riesgo total y ahorro comprobado), Top 5 de saberes por capital en riesgo, gráfica Plotly por semáforo, tabla de aportes validados por persona (sin ranking) y aviso de aportes en revisión.
   - Para **colaboradores**: acceso directo a registrar aportes.
2. **Aportar (`pages/1_Aportar.py`)**
   - Registro guiado de saberes, soluciones, mejoras y enseñanzas con texto, fotos (`jpg`, `jpeg`, `png`, `heic` convertidas automáticamente a `jpg`) y audios (`m4a`, `mp3`, `wav` o grabación directa).
3. **Inventario (`pages/2_Inventario.py`)**
   - Listado de saberes con semáforo de riesgo, filtros por área y componente, y hoja de vida de cada saber con dominios, evidencias y línea de tiempo de la bitácora.
4. **Validar (`pages/3_Validar.py`)**
   - Revisión de aportes y evidencias por un responsable distinto de quien los subió.
5. **Acciones de mejora (`pages/4_Acciones.py`)** *(solo responsable)*
   - Registro y seguimiento de acciones de mejora, cierre con valor después y evidencia, cálculo de ahorro en COP y evolución mensual (`corte_mensual`).
6. **Reporte y configuración (`pages/5_Reporte_y_configuracion.py`)** *(solo responsable)*
   - Configuración de la empresa y del equipo (con autorización de tratamiento de datos **Ley 1581 de 2012**).
   - Generación de **Reporte PDF** con verificación de integridad SHA-256 de cada evidencia (marca en rojo `HUELLA NO COINCIDE` si un archivo fue alterado) y líneas de firma.
   - Exportación de **copia de seguridad completa (`.zip`)** con `sigci.db` y `evidencias/`.
   - Consulta de la **bitácora inmutable** en modo solo lectura con filtros.

---

## Pruebas automatizadas

Todas las pruebas usan una carpeta temporal de datos (nunca modifican `data/sigci.db`):

```powershell
pytest -v
```

Cubren los casos **CP-01 a CP-10** (fórmulas de solidez, riesgo, capital en riesgo, ICC, inmutabilidad de la bitácora, conversión HEIC→JPG, audio M4A, detección de alteración de archivos en PDF, ahorro de acciones y copia `.zip`).

---

## Elementos rescatados de Ghost Auditory

De acuerdo con la especificación del proyecto, de **Ghost Auditory** se rescataron únicamente los siguientes criterios visuales y de experiencia de usuario:

- Paleta de colores corporativa y de semáforo: rojo `#D32F2F`, amarillo `#F57C00`, verde `#388E3C`, primario `#008080`, acento `#E5A93C` y texto `#0A2540`.
- Contador de aportes pendientes de revisión para el responsable.
- Ejemplos guía debajo de las opciones en la pantalla **Aportar**.
- Líneas de firma del responsable y fecha en el reporte PDF.
- Mensajes claros cuando aún no existen registros o datos.
- Tabla simple de **Aportes validados por persona** en el Balance, sin ranking ni sistema de puntos.
