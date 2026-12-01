"""Conexión a SQLite y creación del esquema (tal cual la especificación)."""
from __future__ import annotations

import re
import shutil
import sqlite3
from pathlib import Path

from core import config

ESQUEMA = """
CREATE TABLE empresa (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, sector TEXT, num_empleados INTEGER,
  valor_hora REAL NOT NULL DEFAULT 25000, costo_dia_parada REAL NOT NULL DEFAULT 1500000,
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE persona (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, cargo TEXT, area TEXT,
  rol TEXT NOT NULL CHECK (rol IN ('responsable','colaborador')), pin_hash TEXT NOT NULL,
  autoriza_datos INTEGER NOT NULL DEFAULT 0, activo INTEGER NOT NULL DEFAULT 1,
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE saber (id INTEGER PRIMARY KEY, codigo TEXT UNIQUE NOT NULL, nombre TEXT NOT NULL, descripcion TEXT,
  area TEXT, componente TEXT CHECK (componente IN ('humano','estructural','relacional')),
  criticidad INTEGER NOT NULL CHECK (criticidad BETWEEN 1 AND 5),
  horas_aprendizaje REAL NOT NULL DEFAULT 0, dias_parada REAL NOT NULL DEFAULT 0,
  nivel_doc_declarado INTEGER NOT NULL DEFAULT 0 CHECK (nivel_doc_declarado BETWEEN 0 AND 3),
  nivel_doc_verificado INTEGER NOT NULL DEFAULT 0 CHECK (nivel_doc_verificado BETWEEN 0 AND 3),
  estado TEXT NOT NULL DEFAULT 'activo', creado_por INTEGER REFERENCES persona(id),
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE dominio (id INTEGER PRIMARY KEY, saber_id INTEGER NOT NULL REFERENCES saber(id),
  persona_id INTEGER NOT NULL REFERENCES persona(id), nivel INTEGER NOT NULL CHECK (nivel BETWEEN 0 AND 4),
  verificado INTEGER NOT NULL DEFAULT 0, actualizado_en TEXT DEFAULT CURRENT_TIMESTAMP,
  UNIQUE (saber_id, persona_id));
CREATE TABLE aporte (id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL REFERENCES persona(id),
  tipo TEXT NOT NULL, descripcion TEXT NOT NULL, saber_id INTEGER REFERENCES saber(id),
  estado TEXT NOT NULL DEFAULT 'en_revision' CHECK (estado IN ('en_revision','validado','rechazado')),
  comentario_revision TEXT, creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE evidencia (id INTEGER PRIMARY KEY, saber_id INTEGER REFERENCES saber(id),
  aporte_id INTEGER REFERENCES aporte(id),
  tipo_archivo TEXT NOT NULL CHECK (tipo_archivo IN ('foto','audio','texto')),
  nombre_original TEXT, ruta TEXT, sha256 TEXT, tamano_bytes INTEGER,
  soporte TEXT NOT NULL DEFAULT 'soportado' CHECK (soporte IN ('soportado','verificado')),
  subido_por INTEGER REFERENCES persona(id), creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE bitacora (id INTEGER PRIMARY KEY, fecha_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
  persona_id INTEGER REFERENCES persona(id), accion TEXT NOT NULL, entidad TEXT NOT NULL,
  entidad_id INTEGER, detalle TEXT);
CREATE TRIGGER bitacora_sin_cambios BEFORE UPDATE ON bitacora
BEGIN SELECT RAISE(ABORT, 'La bitacora no se puede modificar'); END;
CREATE TRIGGER bitacora_sin_borrado BEFORE DELETE ON bitacora
BEGIN SELECT RAISE(ABORT, 'La bitacora no se puede borrar'); END;
CREATE TABLE accion_mejora (id INTEGER PRIMARY KEY, saber_id INTEGER REFERENCES saber(id),
  descripcion TEXT NOT NULL, responsable_id INTEGER REFERENCES persona(id), fecha_inicio TEXT, fecha_fin TEXT,
  indicador TEXT, unidad TEXT, valor_antes REAL, valor_despues REAL, valor_unitario_cop REAL,
  estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','en_curso','cerrada')),
  evidencia_id INTEGER REFERENCES evidencia(id));
CREATE TABLE corte_mensual (id INTEGER PRIMARY KEY, fecha TEXT NOT NULL, icc_declarado REAL,
  icc_verificado REAL, dependencias INTEGER, capital_riesgo REAL, ahorro REAL);
"""


def __getattr__(nombre: str) -> Path:
    """db.RUTA_DATA, db.RUTA_EVIDENCIAS y db.RUTA_DB se leen siempre de config (así
    respetan el monkeypatch de las pruebas)."""
    alias = {"RUTA_DATA": "DATA_DIR", "RUTA_EVIDENCIAS": "EVIDENCIAS_DIR", "RUTA_DB": "DB_PATH"}
    if nombre in alias:
        return Path(getattr(config, alias[nombre]))
    raise AttributeError(nombre)


def conectar(ruta: Path | None = None) -> sqlite3.Connection:
    """Abre la base (creando data/ y las tablas si no existen) y devuelve la conexión."""
    ruta = Path(ruta) if ruta else config.DB_PATH
    ruta.parent.mkdir(parents=True, exist_ok=True)
    config.EVIDENCIAS_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(ruta, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    crear_esquema(conn)
    migrar_relevo(conn)
    return conn


def crear_esquema(conn: sqlite3.Connection) -> None:
    """Ejecuta el esquema solo si la base está vacía (el SQL se usa tal cual, sin IF NOT EXISTS)."""
    existe = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='empresa'"
    ).fetchone()
    if not existe:
        conn.executescript(ESQUEMA)
        conn.commit()


# ---------------------------------------------------------------------------
# Migración Relevo: agrega columnas y tablas sin borrar datos (idempotente)
# ---------------------------------------------------------------------------
COLUMNAS_RELEVO = [
    ("persona", "acepta_pacto", "INTEGER DEFAULT 0"),
    ("persona", "fecha_pacto", "TEXT"),
    ("empresa", "porcentaje_bono", "REAL NOT NULL DEFAULT 0.05"),
    ("empresa", "descripcion", "TEXT"),
    ("empresa", "groq_api_key", "TEXT"),
    ("consulta", "especialista_id", "INTEGER REFERENCES persona(id)"),
    # Cerebro: cada respuesta del agente queda pendiente de validación hasta que alguien la valide o confirme
    ("consulta", "estado_validacion", "TEXT NOT NULL DEFAULT 'pendiente'"),
    ("consulta", "respuesta_validada", "TEXT"),
    ("consulta", "validado_por", "INTEGER REFERENCES persona(id)"),
    ("consulta", "validado_en", "TEXT"),
    ("consulta", "confirmado_por", "INTEGER REFERENCES persona(id)"),
    ("consulta", "confirmado_en", "TEXT"),
    ("consulta", "corregido_por", "INTEGER REFERENCES persona(id)"),
    ("consulta", "descartado_por", "INTEGER REFERENCES persona(id)"),
    ("consulta", "origen", "TEXT"),
    ("consulta", "fichas_json", "TEXT"),
    ("consulta", "respuesta_base_id", "INTEGER REFERENCES consulta(id)"),
]

TABLAS_RELEVO = """
CREATE TABLE IF NOT EXISTS relevo (id INTEGER PRIMARY KEY,
  saber_id INTEGER NOT NULL REFERENCES saber(id),
  mentor_id INTEGER NOT NULL REFERENCES persona(id),
  aprendiz_id INTEGER NOT NULL REFERENCES persona(id),
  estado TEXT NOT NULL DEFAULT 'cafe'
    CHECK (estado IN ('cafe','procedimiento','aprendizaje','simulacro','completado')),
  creado_por INTEGER REFERENCES persona(id), creado_en TEXT DEFAULT CURRENT_TIMESTAMP, completado_en TEXT);
CREATE TABLE IF NOT EXISTS entrevista (id INTEGER PRIMARY KEY,
  relevo_id INTEGER REFERENCES relevo(id), saber_id INTEGER REFERENCES saber(id),
  mentor_id INTEGER REFERENCES persona(id),
  estado TEXT NOT NULL DEFAULT 'en_curso' CHECK (estado IN ('en_curso','terminada')),
  modo TEXT NOT NULL DEFAULT 'guion' CHECK (modo IN ('ia','guion')),
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS mensaje (id INTEGER PRIMARY KEY,
  entrevista_id INTEGER NOT NULL REFERENCES entrevista(id),
  autor TEXT NOT NULL CHECK (autor IN ('ia','persona')), texto TEXT,
  evidencia_id INTEGER REFERENCES evidencia(id), creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS procedimiento (id INTEGER PRIMARY KEY,
  saber_id INTEGER NOT NULL REFERENCES saber(id), relevo_id INTEGER REFERENCES relevo(id),
  autor_id INTEGER REFERENCES persona(id), version INTEGER NOT NULL DEFAULT 1,
  contenido_md TEXT NOT NULL,
  estado TEXT NOT NULL DEFAULT 'borrador' CHECK (estado IN ('borrador','aprobado_autor','validado')),
  evidencia_id INTEGER REFERENCES evidencia(id), creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS consulta (id INTEGER PRIMARY KEY,
  persona_id INTEGER REFERENCES persona(id), pregunta TEXT NOT NULL, respuesta TEXT, fuentes_json TEXT,
  util INTEGER CHECK (util IS NULL OR util IN (0, 1)), es_laguna INTEGER NOT NULL DEFAULT 0,
  saber_id INTEGER REFERENCES saber(id), atendida INTEGER NOT NULL DEFAULT 0,
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS simulacro (id INTEGER PRIMARY KEY,
  relevo_id INTEGER NOT NULL REFERENCES relevo(id), procedimiento_id INTEGER REFERENCES procedimiento(id),
  preguntas_json TEXT, respuestas_json TEXT, puntaje REAL, aprobado_prueba INTEGER,
  confirmado_mentor INTEGER NOT NULL DEFAULT 0, creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS reconocimiento (id INTEGER PRIMARY KEY,
  persona_id INTEGER NOT NULL REFERENCES persona(id), relevo_id INTEGER REFERENCES relevo(id),
  tipo TEXT NOT NULL CHECK (tipo IN ('bono','titulo_mentor')), monto_cop REAL, reduccion_riesgo_cop REAL,
  estado TEXT NOT NULL DEFAULT 'pendiente' CHECK (estado IN ('pendiente','pagado')),
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS proceso (id INTEGER PRIMARY KEY, nombre TEXT NOT NULL, descripcion TEXT, area TEXT,
  responsable_id INTEGER REFERENCES persona(id), creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS actividad (id INTEGER PRIMARY KEY,
  proceso_id INTEGER NOT NULL REFERENCES proceso(id), orden INTEGER NOT NULL DEFAULT 1,
  nombre TEXT NOT NULL, descripcion TEXT, creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS actividad_saber (id INTEGER PRIMARY KEY,
  actividad_id INTEGER NOT NULL REFERENCES actividad(id), saber_id INTEGER NOT NULL REFERENCES saber(id),
  UNIQUE (actividad_id, saber_id));
CREATE TABLE IF NOT EXISTS cobertura (id INTEGER PRIMARY KEY,
  actividad_id INTEGER NOT NULL REFERENCES actividad(id), procedimiento_id INTEGER REFERENCES procedimiento(id),
  persona_id INTEGER REFERENCES persona(id), fragmento TEXT,
  modo TEXT NOT NULL DEFAULT 'manual' CHECK (modo IN ('ia','sin_internet','manual')),
  confirmada INTEGER NOT NULL DEFAULT 0, creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS conversacion (persona_id INTEGER PRIMARY KEY REFERENCES persona(id),
  modo TEXT NOT NULL DEFAULT 'libre', datos_json TEXT, actualizado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TABLE IF NOT EXISTS chat (id INTEGER PRIMARY KEY, persona_id INTEGER NOT NULL REFERENCES persona(id),
  autor TEXT NOT NULL CHECK (autor IN ('bot','persona')), texto TEXT, botones_json TEXT, extra_json TEXT,
  creado_en TEXT DEFAULT CURRENT_TIMESTAMP);
CREATE TRIGGER IF NOT EXISTS cobertura_sin_borrado BEFORE DELETE ON cobertura
BEGIN SELECT RAISE(ABORT, 'La cobertura no se puede borrar'); END;
CREATE TRIGGER IF NOT EXISTS procedimiento_contenido_inmutable BEFORE UPDATE OF contenido_md, version ON procedimiento
BEGIN SELECT RAISE(ABORT, 'Un procedimiento no se edita: se crea una version nueva'); END;
"""


def migrar_relevo(conn: sqlite3.Connection) -> None:
    """Agrega a una base existente las tablas y columnas de Relevo, sin tocar los datos."""
    conn.executescript(TABLAS_RELEVO)
    for tabla, columna, tipo in COLUMNAS_RELEVO:
        existentes = {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})").fetchall()}
        if columna not in existentes:
            conn.execute(f"ALTER TABLE {tabla} ADD COLUMN {columna} {tipo}")
    conn.commit()


TABLAS_REQUERIDAS = frozenset(
    {"empresa", "persona", "saber", "dominio", "bitacora"}
    | set(re.findall(r"CREATE TABLE IF NOT EXISTS (\w+)", TABLAS_RELEVO))
)


def esquema_al_dia(conn: sqlite3.Connection) -> bool:
    """True si la conexión está abierta y la base ya tiene todas las tablas y columnas de Relevo.

    Es una revisión barata para cada recarga: detecta una conexión cacheada que se abrió con un código
    anterior (sin la migración más reciente) o que ya se cerró.
    """
    try:
        tablas = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not TABLAS_REQUERIDAS <= tablas:
            return False
        for tabla, columna, _ in COLUMNAS_RELEVO:
            if columna not in {r[1] for r in conn.execute(f"PRAGMA table_info({tabla})")}:
                return False
    except sqlite3.Error:
        return False
    return True


def conexion_abierta(conn: sqlite3.Connection) -> bool:
    """True si la conexión todavía se puede usar (no la cerró nadie)."""
    try:
        conn.execute("SELECT 1")
    except sqlite3.ProgrammingError:
        return False
    return True


def borrar_base() -> None:
    """Borra la base (con sus archivos auxiliares de SQLite) y las evidencias de data/.

    Solo la usan seed/escenario_demo.py (--desde-cero) y la regeneración de una demo obsoleta.
    """
    ruta = config.DB_PATH
    for archivo in (ruta, ruta.with_name(ruta.name + "-journal"), ruta.with_name(ruta.name + "-wal"),
                    ruta.with_name(ruta.name + "-shm")):
        if archivo.exists():
            archivo.unlink()
    if config.EVIDENCIAS_DIR.exists():
        shutil.rmtree(config.EVIDENCIAS_DIR)
