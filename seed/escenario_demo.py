"""Escenario demo (datos ilustrativos): avances ya validados antes de la demo en vivo.

Parte del piloto Café Altura S.A.S. y registra y valida, con evidencias de texto, 5 aportes
usando core/repositorio.py, así que todo queda en la bitácora. Así el Balance no arranca en 0 %
y la demo en vivo (Andrés le enseña a Felipe el trámite de SAB-001) muestra un cambio visible.

Uso:
    python -m seed.escenario_demo              # carga piloto (si falta) + escenario
    python -m seed.escenario_demo --desde-cero # BORRA data/ y carga todo de nuevo
                                               # (cierra la app antes: Windows bloquea la base)
"""
from __future__ import annotations

import shutil
import sqlite3
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config, repositorio  # noqa: E402
from seed.piloto_cafe import cargar_piloto  # noqa: E402

# (quien aporta, tipo, saber, descripción, quien valida, cambio)
AVANCES = [
    ("Jorge", "se_hacer", "SAB-004",
     "Calibré la tostadora con el perfil de exportación delante de Laura: temperatura de carga, "
     "curva y tiempo de desarrollo, y el lote salió dentro de la ficha del comprador.",
     "Laura", {"tipo": "dominio", "persona": "Jorge", "nivel": 2}),
    ("Diana", "se_hacer", "SAB-005",
     "Armé la trazabilidad de los lotes de la semana: cada saco quedó con finca, fecha de recibo "
     "y número de lote en la planilla de bodega.",
     "Jorge", {"tipo": "dominio", "persona": "Diana", "nivel": 2}),
    ("Paola", "mejora", "SAB-011",
     "Felipe facturó solo, siguiendo el procedimiento escrito de facturación electrónica, "
     "y las 5 facturas del mes salieron aceptadas por la DIAN sin correcciones.",
     "Laura", {"tipo": "documentacion", "nivel": 3}),
    ("Paola", "se_hacer", "SAB-009",
     "Liquidé la nómina de noviembre y la planilla de seguridad social; Laura revisó los soportes "
     "y los pagos cuadraron.",
     "Jorge", {"tipo": "dominio", "persona": "Paola", "nivel": 4}),
    ("Andrés", "se_hacer", "SAB-001",
     "Tramité el DEX y el certificado de origen del contenedor de octubre; Jorge revisó la "
     "declaración aceptada y el certificado expedido.",
     "Jorge", {"tipo": "dominio", "persona": "Andrés", "nivel": 4}),
]


def cargar_escenario(conn: sqlite3.Connection) -> bool:
    """Carga el escenario si la base aún no tiene aportes. Devuelve True si cargó."""
    cargar_piloto(conn)
    if not repositorio.es_piloto(conn):
        raise RuntimeError("El escenario demo solo se carga sobre el piloto Café Altura S.A.S.")
    if conn.execute("SELECT COUNT(*) FROM aporte").fetchone()[0]:
        return False

    ids = {p["nombre"]: p["id"] for p in repositorio.listar_personas(conn)}
    saberes = {s["codigo"]: s["id"] for s in repositorio.listar_saberes(conn)}
    for autor, tipo, codigo, descripcion, validador, cambio in AVANCES:
        aporte = repositorio.registrar_aporte(conn, ids[autor], tipo, descripcion, saberes[codigo])
        datos = {"tipo": cambio["tipo"], "nivel": cambio["nivel"]}
        if cambio["tipo"] == "dominio":
            datos["persona_id"] = ids[cambio["persona"]]
        repositorio.validar_aporte(conn, ids[validador], aporte, datos)
    return True


def _borrar_datos() -> None:
    if config.DB_PATH.exists():
        config.DB_PATH.unlink()
    if config.EVIDENCIAS_DIR.exists():
        shutil.rmtree(config.EVIDENCIAS_DIR)


if __name__ == "__main__":
    from core import calculos, db

    if "--desde-cero" in sys.argv:
        try:
            _borrar_datos()
        except PermissionError:
            sys.exit("No se pudo borrar data/: cierra la app de Streamlit y vuelve a intentarlo.")
        print(f"Se borró {config.DATA_DIR}")

    conexion = db.conectar()
    if cargar_escenario(conexion):
        print("Escenario demo cargado (datos ilustrativos).")
    else:
        print("La base ya tenía aportes; no se cargó el escenario. Usa --desde-cero para empezar de nuevo.")
    b = calculos.indicadores_empresa(conexion)
    print(f"  Conocimiento respaldado: {calculos.formato_porcentaje(b['icc_verificado'])} comprobado "
          f"· {calculos.formato_porcentaje(b['icc_declarado'])} declarado")
    print(f"  Dependencias críticas: {b['dependencias_verificadas']} comprobadas "
          f"· {b['dependencias_declaradas']} declaradas")
    print(f"  Capital en riesgo: {calculos.formato_pesos(b['capital_riesgo_total'])}")
    print(f"  Ahorro comprobado: {calculos.formato_pesos(b['ahorro_comprobado'])}")
