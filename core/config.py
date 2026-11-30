"""Configuración central de SIGCI: rutas, parámetros de cálculo, escalas y paleta.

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

# --- Paleta (rescatada de Ghost Auditory) ------------------------------------
COLOR_ROJO = "#D32F2F"
COLOR_AMARILLO = "#F57C00"
COLOR_VERDE = "#388E3C"
COLOR_PRIMARIO = "#008080"
COLOR_ACENTO = "#E5A93C"
COLOR_TEXTO = "#0A2540"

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
    "se_hacer": ("Algo que sé hacer", "Ej.: cómo dejo lista la tostadora antes del primer lote."),
    "solucion": ("Una solución", "Ej.: qué hice cuando la trilladora se atascó."),
    "mejora": ("Una mejora", "Ej.: cambié el orden de los formularios y ahorro media hora."),
    "ensene": ("Algo que enseñé", "Ej.: le mostré a un compañero cómo llenar el DEX."),
}
ESTADOS_APORTE = {
    "en_revision": "En revisión",
    "validado": "Validado",
    "rechazado": "Rechazado",
}
ACCIONES_BITACORA = ("crear", "modificar", "adjuntar", "validar", "rechazar", "cerrar_accion")

# --- Piloto ------------------------------------------------------------------
EMPRESA_PILOTO = "Café Altura S.A.S."
ETIQUETA_PILOTO = "Datos ilustrativos"
PIN_PILOTO = "1234"

SEMAFORO_ETIQUETA = {"rojo": "🔴 Alto", "amarillo": "🟠 Medio", "verde": "🟢 Bajo"}
COMPONENTES_CORTO = {"humano": "Personas", "estructural": "Procesos", "relacional": "Relaciones"}
ZONA_HORARIA_HORAS = -5  # Colombia (sin horario de verano). SQLite guarda UTC.
