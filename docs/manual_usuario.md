# Manual de usuario — Relevo

> **Relevo** (*Que el conocimiento no se vaya con la persona*) es una aplicación web para que **cualquier pyme** (manufactura, salud, comercio, tecnología, agroindustria o servicios) mapee sus procesos, transfiera conocimiento de mentores a aprendices con apoyo de IA o en modo local sin internet, y mida en pesos colombianos cuánto riesgo de pérdida de conocimiento ha eliminado.  
> **Nota:** La aplicación incluye 5 plantillas sectoriales de demostración (*Datos ilustrativos*).

---

## 1. Cómo iniciar la aplicación, entrar y aceptar el Pacto

1. Abre una terminal en la carpeta del proyecto y activa el entorno virtual:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   streamlit run app.py
   ```
2. En la pantalla **Entrar**, elige tu nombre en la lista y escribe tu **PIN de 4 dígitos** (en las plantillas de ejemplo *Datos ilustrativos*, el PIN es **`1234`**).
3. La primera vez que entres verás el **Pacto de confianza (Ley 1581 de 2012)**: lo que compartes queda con tu nombre, se usa para formar al equipo y no para reemplazarte, y recibes un bono cuando alguien aprende de ti. Acéptalo para continuar.
4. **Interfaz conversacional:** al entrar llegas al **chat de Relevo**, donde todo ocurre conversando (sin llenar formularios largos):
   - **Colaboradores:** continúan sus relevos como mentor o aprendiz, preguntan dudas (recibiendo respuestas que citan al mentor autor) y presentan su simulacro.
   - **Responsables:** además de conversar en el chat sobre riesgos, dependencias o prioridades del día, cuentan con el **Panel** (cuya primera pestaña es el **Balance** con 3 cifras clave, *Qué atender hoy*, el botón *¿Cómo funciona?* y el análisis detallado plegado).
5. Para cambiar de usuario, pulsa **Salir** en la barra lateral izquierda.

> **Seguridad:** Si te equivocas 5 veces seguidas al escribir el PIN, el acceso se bloquea temporalmente por unos segundos para proteger tu cuenta.

---

## 2. Guía para Colaboradores

Como colaborador puedes usar tres pantallas: **Aportar**, **Inventario** y **Ayuda**.

### 2.1 Registrar un aporte (`Aportar`)
1. Elige el botón que mejor describa lo que quieres compartir:
   - **Algo que sé hacer** (cómo realizas una tarea clave).
   - **Una solución** (cómo resolviste un problema o falla).
   - **Una mejora** (un cambio que ahorra tiempo o evita errores).
   - **Algo que enseñé** (cuando le enseñaste a un compañero a hacer una tarea).
2. Escribe una descripción clara con tus propias palabras.
3. Si corresponde a un saber del inventario, selecciónalo en la lista (es opcional; si no estás seguro, déjalo sin asignar y el responsable lo ubicará al revisar).
4. Adjunta una evidencia opcional:
   - **Fotos:** `jpg`, `jpeg`, `png` o `heic` (las fotos de iPhone en formato `heic` se convierten automáticamente a `jpg`).
   - **Audios:** `m4a`, `mp3` o `wav`, o graba una nota de voz directamente con el micrófono.
   - Tamaño máximo por archivo: **20 MB**.
5. Pulsa **Enviar aporte**. Tu aporte quedará en estado **En revisión** hasta que un responsable lo valide.

### 2.2 Consultar tus aportes y el inventario (`Inventario`)
- Puedes ver la lista de saberes de la empresa, filtrar por área o buscar por nombre o persona.
- Al abrir un saber verás su **Hoja de vida**: quién lo domina, qué evidencias tiene y su historial de cambios.
- Los niveles mostrados como **Comprobado** son aquellos respaldados por evidencias ya validadas.

### 2.3 Consultar la guía (`Ayuda`)
- Explica en lenguaje sencillo las escalas de evaluación, los estados de respaldo (*declarado*, *soportado*, *verificado*) y un glosario cotidiano.

---

## 3. Guía para Responsables

Además de las funciones de colaborador, el responsable cuenta con **Balance**, **Validar**, **Acciones de mejora** y **Reporte y configuración**.

### 3.1 Interpretar el tablero ejecutivo (`Balance`)
- **4 tarjetas principales:**
  - **Conocimiento respaldado:** porcentaje verificado con el declarado como referencia.
  - **Dependencias críticas:** saberes muy importantes (criticidad ≥ 4) que solo domina 1 persona o ninguna.
  - **Capital en riesgo total:** impacto económico en pesos colombianos (COP) aún sin cobertura verificada.
  - **Ahorro comprobado:** dinero ahorrado por acciones de mejora cerradas con evidencia verificada.
- **Top 5 y gráfica por saber:** muestra en rojo (riesgo ≥ 3,0), amarillo (1,5 a 3,0) y verde (< 1,5) dónde concentrar esfuerzos.
- **Capital intelectual por componente:** compara lo declarado vs. lo verificado en Capital humano, Capital estructural y Capital relacional.
- **Aportes validados por persona:** lista alfabética de participación (sin ranking ni puntos).
- **Aviso de pendientes:** en la barra lateral y en el Balance verás cuántos aportes esperan validación.

### 3.2 Gestionar saberes y equipo (`Inventario`)
- Puedes crear nuevos saberes, corregir sus datos (nunca se borran registros) y asignar niveles **declarados** de dominio a cada persona.
- Los niveles **verificados** no se editan a mano: solo cambian al validar evidencias.

### 3.3 Validar aportes y evidencias (`Validar`)
1. Abre la sección **Validar** y despliega un aporte en revisión.
2. Revisa la descripción y la foto o audio adjunto.
3. Si la evidencia es suficiente, elige qué cambia (**nivel de dominio de una persona** o **nivel de documentación del saber**) y pulsa **Validar**. El Balance se actualiza de inmediato.
4. Si falta información, pulsa **Rechazar** y escribe un comentario claro para que la persona sepa qué mejorar.
5. En la sección **Evidencias de acciones de mejora por comprobar**, valida las evidencias de acciones cerradas por otro responsable para que su ahorro pase a **Ahorro comprobado**.

> **Regla de control:** Nadie puede validar un aporte ni una evidencia que haya subido personalmente. Si un responsable sube un aporte, debe validarlo otro responsable.

### 3.4 Registrar acciones de mejora y cortes mensuales (`Acciones de mejora`)
- **Nueva acción:** define descripción, saber relacionado, responsable, fechas, indicador, unidad, valor antes (> 0) y valor unitario en COP (toma por defecto el valor hora de la empresa).
- **Cerrar una acción:** cambia el estado a **Cerrada**, ingresa el **Valor después** y adjunta una evidencia (foto o audio). Si el ahorro resulta negativo (`valor después > valor antes`), la aplicación muestra una advertencia y exige un motivo obligatorio.
- **Evolución mensual:** pulsa **Guardar corte de este mes** para registrar una fotografía de los indicadores actuales. Si ya existe un corte de hoy, puedes pulsar **Actualizar corte de hoy** (crea un registro nuevo sin borrar el anterior).

### 3.5 Reporte PDF, respaldo y configuración (`Reporte y configuración`)
- **Reporte PDF:** genera el documento con portada, índice, 4 indicadores, análisis por componente, gráfica de capital en riesgo, inventario, verificación en vivo de huellas SHA-256 (marcando en rojo `HUELLA NO COINCIDE` si algún archivo fue alterado), bitácora legible en hora de Colombia y líneas de firma.
- **Copia de seguridad (`.zip`):** descarga un comprimido con la base de datos `sigci.db` y toda la carpeta `evidencias/`.
- **Empresa y Personas:** actualiza tarifas (`valor_hora`, `costo_dia_parada`), crea personas nuevas (evitando duplicados y registrando la autorización de datos **Ley 1581 de 2012**) o corrige datos existentes. Siempre debe quedar al menos un responsable activo.
- **Bitácora:** consulta de solo lectura con filtros por entidad, acción y persona, en hora de Colombia.

---

## 4. Preguntas frecuentes (FAQ)

**¿Por qué mi aporte no cambió el porcentaje del Balance inmediatamente?**  
Porque todo aporte entra en estado **En revisión** (*soportado*). Los indicadores verificados solo cambian cuando un responsable distinto de quien subió el aporte lo valida.

**¿Por qué no veo los botones para validar un aporte que yo mismo subí?**  
Por control interno: SIGCI impide la autovalidación. Otro responsable debe revisar y aprobar tu aporte o evidencia.

**¿Puedo borrar un saber, una persona o una entrada de la bitácora?**  
No. SIGCI está diseñado para ser auditable: en lugar de borrar, puedes **corregir** un saber o desactivar una persona. La bitácora está protegida a nivel de base de datos contra cambios y borrados.

**¿Qué significa «HUELLA NO COINCIDE» en el Reporte PDF?**  
Significa que el archivo de evidencia guardado en `data/evidencias/` fue modificado o eliminado después de subirse, por lo que su código SHA-256 ya no coincide con el registrado en la base de datos.

**¿Qué hago si quiero reiniciar el piloto o el escenario demo?**  
Cierra primero la ventana donde corre `streamlit run app.py` (en Windows la base queda bloqueada mientras está abierta) y ejecuta:
```powershell
python -m seed.escenario_demo --desde-cero
```
Si solo quieres el piloto base sin avances validados, borra la carpeta `data/` y vuelve a ejecutar `streamlit run app.py`.

**¿Funciona sin conexión a internet?**  
Sí. Toda la base de datos, las evidencias, las gráficas y la generación del PDF funcionan 100 % en local.
