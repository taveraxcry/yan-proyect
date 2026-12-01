"""Datos piloto: Café Altura S.A.S. (datos ilustrativos).

Se cargan con las funciones de core/repositorio.py, así que cada registro queda en la
bitácora. Uso manual:  python -m seed.piloto_cafe
"""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import config, repositorio  # noqa: E402

NOTA = config.NOTA_PILOTO
NOMBRE_EMPRESA = "Café Altura S.A.S."

EMPRESA = {
    "nombre": NOMBRE_EMPRESA,
    "sector": "Exportadora de café especial",
    "num_empleados": 9,
    "valor_hora": 25000,
    "costo_dia_parada": 1500000,
}

# nombre, cargo, área, rol
PERSONAS = [
    ("Laura", "Gerente", "Gerencia", "responsable"),
    ("Andrés", "Jefe de exportaciones", "Comercio exterior", "colaborador"),
    ("Marcela", "Catadora", "Calidad", "colaborador"),
    ("Jorge", "Jefe de producción", "Producción", "responsable"),
    ("Camilo", "Operario de tostión", "Producción", "colaborador"),
    ("Diana", "Coordinadora de bodega", "Bodega", "colaborador"),
    ("Paola", "Contadora", "Contabilidad", "colaborador"),
    ("Felipe", "Asistente administrativo", "Administración", "colaborador"),
    ("Luis", "Operario de trilla", "Producción", "colaborador"),
]

# código, nombre, área, componente, criticidad, dominios, doc declarado, horas, días
SABERES = [
    ("SAB-001", "Tramitar la exportación (DEX y certificado de origen)", "Comercio exterior", "estructural", 5,
     {"Andrés": 4}, 1, 160, 10),
    ("SAB-002", "Catar y calificar lotes con protocolo SCA", "Calidad", "humano", 5,
     {"Marcela": 4}, 0, 300, 5),
    ("SAB-003", "Negociar precio y condiciones con compradores internacionales", "Comercial", "relacional", 5,
     {"Laura": 4, "Andrés": 1}, 0, 400, 15),
    ("SAB-004", "Calibrar la tostadora para el perfil de exportación", "Producción", "humano", 4,
     {"Camilo": 3, "Jorge": 2}, 1, 80, 3),
    ("SAB-005", "Mantener la trazabilidad de lotes por finca", "Producción", "estructural", 4,
     {"Jorge": 3, "Diana": 2}, 2, 40, 2),
    ("SAB-006", "Comprar café pergamino a productores", "Compras", "relacional", 4,
     {"Laura": 3, "Jorge": 2}, 1, 120, 5),
    ("SAB-007", "Mantener las certificaciones orgánica y de comercio justo", "Calidad", "estructural", 4,
     {"Paola": 3}, 1, 100, 7),
    ("SAB-008", "Coordinar contenedores con la naviera y el agente de carga", "Comercio exterior", "relacional", 4,
     {"Andrés": 3}, 2, 60, 4),
    ("SAB-009", "Liquidar nómina y seguridad social", "Contabilidad", "estructural", 3,
     {"Paola": 4}, 2, 40, 2),
    ("SAB-010", "Controlar el inventario de bodega", "Bodega", "estructural", 3,
     {"Diana": 3, "Luis": 2, "Felipe": 2}, 2, 20, 1),
    ("SAB-011", "Emitir facturación electrónica", "Contabilidad", "estructural", 3,
     {"Paola": 3, "Felipe": 2}, 3, 16, 1),
    ("SAB-012", "Hacer el mantenimiento de la trilladora", "Producción", "humano", 3,
     {"Luis": 3}, 0, 60, 4),
]


def cargar_piloto(conn: sqlite3.Connection) -> bool:
    """Carga el piloto si la base está vacía. Devuelve True si cargó."""
    if repositorio.obtener_empresa(conn) is not None:
        return False

    repositorio.crear_empresa(conn, None, EMPRESA, NOTA)

    ids: dict[str, int] = {}
    actor = None  # Laura se crea primero y registra al resto.
    for nombre, cargo, area, rol in PERSONAS:
        ids[nombre] = repositorio.crear_persona(conn, actor, {
            "nombre": nombre, "cargo": cargo, "area": area, "rol": rol,
            "pin": config.PIN_PILOTO, "autoriza_datos": True,
        }, nota=NOTA)
        actor = actor or ids[nombre]
    laura = ids["Laura"]

    for codigo, nombre, area, comp, crit, dominios, doc, horas, dias in SABERES:
        saber_id = repositorio.crear_saber(conn, laura, {
            "codigo": codigo, "nombre": nombre, "area": area, "componente": comp, "criticidad": crit,
            "horas_aprendizaje": horas, "dias_parada": dias, "nivel_doc_declarado": doc,
        }, NOTA)
        for persona, nivel in dominios.items():
            repositorio.asignar_dominio(conn, laura, saber_id, ids[persona], nivel, NOTA)
    return True


if __name__ == "__main__":
    from core import db

    conexion = db.conectar()
    if cargar_piloto(conexion):
        print(f"Piloto cargado en {config.DB_PATH}")
    else:
        print("La base ya tiene una empresa; no se cargó nada.")
