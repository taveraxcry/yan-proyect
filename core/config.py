"""Configuración central de Relevo (antes SIGCI): rutas, parámetros de cálculo, escalas y paleta.

Aquí no vive ningún dato de una empresa o sector en particular: esos datos están en plantillas/.

Todas las rutas se construyen con pathlib a partir de este archivo, para que la app
funcione aunque la carpeta del proyecto tenga espacios en el nombre.
"""
from __future__ import annotations

import os
from pathlib import Path

# --- Rutas -------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent.parent
# SIGCI_DATA_DIR permite a las pruebas usar una carpeta temporal.
DATA_DIR = Path(os.environ.get("SIGCI_DATA_DIR", BASE_DIR / "data"))
DB_PATH = DATA_DIR / "sigci.db"
EVIDENCIAS_DIR = DATA_DIR / "evidencias"
CARPETA_SIN_SABER = "sin_saber"

# --- Parámetros de las fórmulas ----------------------------------------------
# Respaldo R(n) según el número de personas con nivel >= NIVEL_MINIMO_DOMINIO.
RESPALDO = {0: 0.0, 1: 0.3, 2: 0.8}
RESPALDO_MAXIMO = 1.0          # 3 o más personas
NIVEL_MINIMO_DOMINIO = 2       # "lo hace solo"
NIVEL_DOC_MAXIMO = 3

# Semáforo de riesgo: >= ROJO rojo; >= AMARILLO amarillo; menor, verde.
UMBRAL_ROJO = 3.0
UMBRAL_AMARILLO = 1.5

# Dependencia crítica: criticidad >= CRITICIDAD_DEPENDENCIA y n <= MAX_PERSONAS_DEPENDENCIA.
CRITICIDAD_DEPENDENCIA = 4
MAX_PERSONAS_DEPENDENCIA = 1

# --- Evidencias ----------------------------------------------------------------
MAX_BYTES_ARCHIVO = 20 * 1024 * 1024
EXT_FOTO = ("jpg", "jpeg", "png", "heic")
EXT_AUDIO = ("m4a", "mp3", "wav")

# --- Paleta ejecutiva B2B (60-30-10, WCAG AA/AAA) ----------------------------
COLOR_ROJO = "#DC2626"       # Carmesí profesional (riesgo crítico)
COLOR_AMARILLO = "#D97706"   # Ámbar sobrio (alertas / pendientes)
COLOR_VERDE = "#059669"      # Verde esmeralda (respaldado / en línea)
COLOR_PRIMARIO = "#1E3A8A"   # Azul marino institucional (autoridad / acción)
COLOR_ACENTO = "#2563EB"     # Azul zafiro (foco / interacciones)
COLOR_TEXTO = "#0F172A"      # Pizarra oscuro (texto principal)
COLOR_SUBTEXTO = "#475569"   # Pizarra medio (subtítulos)
COLOR_FONDO = "#FFFFFF"      # Blanco limpio (60 % dominante)
COLOR_PANEL = "#F8FAFC"      # Pizarra muy claro (30 % barra lateral)
COLOR_BORDE = "#E2E8F0"      # Borde sutil

# --- Escalas y textos ----------------------------------------------------------
ESCALA_DOMINIO = {
    0: "No lo sabe",
    1: "Lo hace con ayuda",
    2: "Lo hace solo",
    3: "Lo hace y resuelve problemas",
    4: "Puede enseñarlo",
}
ESCALA_DOCUMENTACION = {
    0: "Solo en la cabeza de alguien",
    1: "Notas sueltas",
    2: "Procedimiento escrito",
    3: "Procedimiento probado por otra persona",
}
COMPONENTES = {
    "humano": "Lo que saben las personas",
    "estructural": "Procesos y documentos",
    "relacional": "Relaciones con clientes y aliados",
}
TIPOS_APORTE = {
    "se_hacer": ("Algo que sé hacer", "Ej.: cómo dejo listo el equipo antes de empezar el turno."),
    "solucion": ("Una solución", "Ej.: qué hice cuando una máquina o un sistema falló."),
    "mejora": ("Una mejora", "Ej.: cambié el orden de los formularios y ahorro media hora."),
    "ensene": ("Algo que enseñé", "Ej.: le mostré a un compañero cómo llenar un formato clave."),
}
ESTADOS_APORTE = {
    "en_revision": "En revisión",
    "validado": "Validado",
    "rechazado": "Rechazado",
}
ACCIONES_BITACORA = ("crear", "modificar", "adjuntar", "validar", "rechazar", "cerrar_accion")

# --- Piloto ------------------------------------------------------------------
ETIQUETA_PILOTO = "Datos ilustrativos"
PIN_PILOTO = "1234"
NOTA_PILOTO = "Carga del piloto (datos ilustrativos)"  # marca en la bitácora
PLANTILLA_PREDETERMINADA = "negocios_internacionales"
PLANTILLAS_DIR = BASE_DIR / "plantillas"
# Si la base es una demo de otra plantilla (p. ej. la vieja de Café Altura) y le faltan los especialistas
# de la demo vigente, auth.conexion() la borra y la recrea. Las pruebas lo apagan (tests/conftest.py).
REGENERAR_DEMO_OBSOLETA = True

# --- Gobernanza: cuarentena del conocimiento ------------------------------------
# Se reutilizan los estados del esquema (CHECK de la tabla procedimiento) sin reconstruir la tabla:
#   'aprobado_autor' = en cuarentena (pendiente de validación): invisible para el chat;
#   'validado'       = aprobado: respaldo oficial de los especialistas.
ESTADO_CUARENTENA = "aprobado_autor"
ESTADO_OFICIAL = "validado"
ETIQUETA_ESTADO_PROCEDIMIENTO = {
    "borrador": "Borrador (devuelto)",
    ESTADO_CUARENTENA: "Pendiente de validación",
    ESTADO_OFICIAL: "Aprobado",
}
# --- Cerebro de la empresa y base oficial (conocimiento_base/) ------------------
# agente_id de cada agente especialista. Gemini nombra así los archivos conocimiento_base/<agente_id>.json.
AGENTES_IDS = {
    "aduanas": "Andrés Gómez",
    "origen_tlc": "Camila Restrepo",
    "logistica": "Mateo Vargas",
    "finanzas_divisas": "Sofía Mendoza",
    "vistos_buenos": "Julián Ortiz",
    "negociacion": "Valentina Cruz",
}
CONOCIMIENTO_BASE_DIR = BASE_DIR / "conocimiento_base"
VIGENCIAS_FICHA = ("verificado", "requiere_verificacion")
MAX_FICHAS_RELEVANTES = 3
# Estados de una respuesta del agente (columna consulta.estado_validacion)
ESTADOS_RESPUESTA = {
    "pendiente": "Pendiente de validación",
    "validada": "Validado por el usuario (declarado)",
    "confirmada": "Confirmado (verificado)",
    "descartada": "Descartado",
}
# Pregunta "casi igual" a una respuesta confirmada: se responde directamente con ella
SIMILITUD_CONTENCION_MIN = 0.8   # parte de la pregunta nueva que aparece en la confirmada
SIMILITUD_JACCARD_MIN = 0.5      # parecido total entre las dos preguntas

NOTA_FASE_BETA = ("Fase Beta: bandeja centralizada para validación rápida. En producción, cada alerta se notifica "
                  "directamente al especialista senior del área correspondiente.")

SEMAFORO_ETIQUETA = {"rojo": "🔴 Alto", "amarillo": "🟠 Medio", "verde": "🟢 Bajo"}
COMPONENTES_CORTO = {"humano": "Personas", "estructural": "Procesos", "relacional": "Relaciones"}
ZONA_HORARIA_HORAS = -5  # Colombia (sin horario de verano). SQLite guarda UTC.

# --- Acceso ----------------------------------------------------------------------
MAX_INTENTOS_PIN = 5     # intentos fallidos seguidos antes de bloquear
BLOQUEO_SEGUNDOS = 60    # duración del bloqueo

# --- Ayudas en lenguaje sencillo (help=) -----------------------------------------
AYUDA_DOMINIO = (
    "¿Qué tan bien lo sabe hacer esta persona?\n\n"
    "- **0 · No lo sabe**\n- **1 · Lo hace con ayuda** de alguien\n- **2 · Lo hace solo**, sin ayuda\n"
    "- **3 · Lo hace y resuelve problemas** cuando algo sale mal\n- **4 · Puede enseñarlo** a otra persona\n\n"
    "Desde el nivel 2 la persona cuenta como respaldo del saber."
)
AYUDA_DOCUMENTACION = (
    "¿Qué tan escrito está este saber?\n\n"
    "- **0 · Solo en la cabeza de alguien**: no hay nada escrito\n- **1 · Notas sueltas**\n"
    "- **2 · Procedimiento escrito**, paso a paso\n"
    "- **3 · Procedimiento probado por otra persona**: alguien distinto lo siguió y le funcionó"
)
AYUDA_CRITICIDAD = "1 = si falta, casi no afecta · 5 = si falta, la empresa se frena o pierde clientes."
AYUDA_COMPROBADO = ("**Declarado** es lo que la empresa dice. **Comprobado** es lo que un responsable validó "
                    "con una evidencia (foto, audio o texto) que subió otra persona.")
LARGO_MINIMO_DESCRIPCION = 10
LARGO_MAXIMO_DESCRIPCION = 2000
MAX_ARCHIVOS_APORTE = 10

# --- Relevo --------------------------------------------------------------------------
NOMBRE_APP = "Relevo"
LEMA = "Que el conocimiento no se vaya con la persona"
TEXTO_PACTO = ("Lo que compartes queda con tu nombre, se usa para formar a tu equipo y no para "
               "reemplazarte. Recibes un bono cuando alguien aprende de ti.")
NIVEL_MINIMO_MENTOR = 3          # para ser mentor de un saber
NIVEL_APRENDIZ_COMPLETADO = 2    # nivel verificado del aprendiz al completar el relevo
NIVEL_DOC_PROCEDIMIENTO = 2      # al validar el procedimiento (declarado y verificado)
NIVEL_DOC_RELEVO_COMPLETO = 3    # al completar el relevo (probado por otra persona)
UMBRAL_SIMULACRO = 0.8           # se aprueba con 80 % o más
PREGUNTAS_SIMULACRO = 5
PORCENTAJE_BONO_PREDETERMINADO = 0.05
ESTADOS_RELEVO = {
    "cafe": "1 · Café con el mentor",
    "procedimiento": "2 · Revisar el procedimiento",
    "aprendizaje": "3 · Aprender",
    "simulacro": "4 · Simulacro",
    "completado": "✅ Completado",
}
ORDEN_RELEVO = ("cafe", "procedimiento", "aprendizaje", "simulacro", "completado")
ESTADOS_PROCEDIMIENTO = {
    "borrador": "Borrador",
    "aprobado_autor": "Aprobado por su autor",
    "validado": "Validado",
}
PREGUNTAS_CAFE_GUION = (
    "Cuéntame, ¿cómo empiezas esta tarea? ¿Qué es lo primero que revisas?",
    "¿Cuáles son los pasos principales, en orden?",
    "¿Qué errores son comunes y cómo los evitas?",
    "¿Qué truco o detalle sabes tú que no está escrito en ningún lado?",
    "¿Cómo sabes que la tarea quedó bien hecha?",
)

# --- Mapa de procesos: niveles de respaldo de un paso (de menor a mayor) --------------
NIVELES_RESPALDO = ("sin_respaldo", "declarado", "documentado", "probado")
RESPALDO_ETIQUETA = {
    "sin_respaldo": "🔴 Sin respaldo",
    "declarado": "🟠 Alguien lo sabe",
    "documentado": "🟢 Documentado",
    "probado": "🏅 Probado",
}
RESPALDO_AYUDA = (
    "🔴 Sin respaldo: nadie con nivel 2 o más en los saberes del paso. "
    "🟠 Alguien lo sabe: hay quien lo hace, pero no está escrito. "
    "🟢 Documentado: un procedimiento validado cubre el paso (confirmado por un responsable). "
    "🏅 Probado: además, alguien lo aprendió en un relevo y aprobó el simulacro."
)
