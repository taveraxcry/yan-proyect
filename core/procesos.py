"""Plantillas sectoriales y carga de procesos.

Las plantillas viven en plantillas/*.json (carpeta de Gemini). Aquí solo se leen y se aplican a la
base usando core/repositorio.py, así que todo queda en la bitácora. Ningún dato de una empresa o
sector en particular vive en el código: está en las plantillas.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from core import config, repositorio


def listar_plantillas() -> list[dict[str, Any]]:
    """Plantillas disponibles: [{id, nombre_plantilla, sector, descripcion}] (vacía si no hay carpeta)."""
    if not config.PLANTILLAS_DIR.is_dir():
        return []
    resultado = []
    for ruta in sorted(config.PLANTILLAS_DIR.glob("*.json")):
        try:
            datos = json.loads(ruta.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        resultado.append({"id": datos.get("id") or ruta.stem, "nombre_plantilla": datos.get("nombre_plantilla", ruta.stem),
                          "sector": datos.get("sector", ""), "descripcion": datos.get("descripcion", "")})
    return resultado


def cargar_plantilla(plantilla_id: str) -> dict[str, Any] | None:
    """El contenido de una plantilla por su id, o None si no existe."""
    ruta = config.PLANTILLAS_DIR / f"{plantilla_id}.json"
    if not ruta.is_file():
        return None
    return json.loads(ruta.read_text(encoding="utf-8"))


def aplicar_plantilla(conn: sqlite3.Connection, plantilla: dict[str, Any], nota: str = config.NOTA_PILOTO,
                      pin: str = config.PIN_PILOTO) -> dict[str, dict[str, int]]:
    """Crea en una base vacía la empresa, las personas, los saberes (con sus niveles) y los procesos de una
    plantilla. Devuelve {"personas": {nombre: id}, "saberes": {codigo: id}, "procesos": {nombre: id}}."""
    if repositorio.obtener_empresa(conn) is not None:
        raise repositorio.ErrorSIGCI("La base ya tiene una empresa: la plantilla solo se aplica a una base vacía.")
    repositorio.crear_empresa(conn, None, plantilla["empresa"], nota)

    personas: dict[str, int] = {}
    actor = None  # el primer responsable se crea sin actor y registra al resto
    for p in plantilla["personas"]:
        personas[p["nombre"]] = repositorio.crear_persona(conn, actor, {
            "nombre": p["nombre"], "cargo": p.get("cargo"), "area": p.get("area"),
            "rol": p.get("rol", "colaborador"), "pin": pin, "autoriza_datos": True}, nota=nota)
        if actor is None and p.get("rol") == "responsable":
            actor = personas[p["nombre"]]

    saberes: dict[str, int] = {}
    for s in plantilla["saberes"]:
        saberes[s["codigo"]] = repositorio.crear_saber(conn, actor, {
            "codigo": s["codigo"], "nombre": s["nombre"], "descripcion": s.get("descripcion"), "area": s.get("area"),
            "componente": s.get("componente", "humano"), "criticidad": int(s["criticidad"]),
            "horas_aprendizaje": float(s.get("horas_aprendizaje", 0)), "dias_parada": float(s.get("dias_parada", 0)),
            "nivel_doc_declarado": int(s.get("nivel_doc", 0)),
        }, nota)
        for d in s.get("dominio", []):
            if d["persona"] in personas:
                repositorio.asignar_dominio(conn, actor, saberes[s["codigo"]], personas[d["persona"]],
                                            int(d["nivel"]), nota)

    procesos: dict[str, int] = {}
    for pr in plantilla.get("procesos", []):
        procesos[pr["nombre"]] = guardar_proceso(conn, actor, pr, saberes, personas, nota)
    return {"personas": personas, "saberes": saberes, "procesos": procesos}


def guardar_proceso(conn: sqlite3.Connection, actor: int | None, proceso: dict[str, Any],
                    saberes_por_codigo: dict[str, int] | None = None,
                    personas_por_nombre: dict[str, int] | None = None, nota: str | None = None) -> int:
    """Crea un proceso con sus pasos (actividades) y las ligas a saberes (por código). Devuelve su id."""
    saberes_por_codigo = saberes_por_codigo or {}
    personas_por_nombre = personas_por_nombre or {}
    responsable = proceso.get("responsable_id") or personas_por_nombre.get(proceso.get("responsable") or "")
    pid = repositorio.crear_proceso(conn, actor, {
        "nombre": proceso["nombre"], "descripcion": proceso.get("descripcion"), "area": proceso.get("area"),
        "responsable_id": responsable}, nota)
    for i, act in enumerate(proceso.get("actividades", []), start=1):
        aid = repositorio.crear_actividad(conn, actor, pid, {
            "nombre": act["nombre"], "descripcion": act.get("descripcion"), "orden": int(act.get("orden") or i)}, nota)
        for codigo in act.get("saberes", []):
            if codigo in saberes_por_codigo:
                repositorio.ligar_saber(conn, actor, aid, saberes_por_codigo[codigo], nota)
    return pid


def procesos_de_plantilla(plantilla: dict[str, Any]) -> list[dict[str, Any]]:
    """Los procesos de una plantilla en el formato editable de «Configurar empresa» (sin ligas a saberes)."""
    return [{"nombre": p["nombre"], "descripcion": p.get("descripcion", ""), "area": p.get("area", ""),
             "actividades": [{"orden": a.get("orden", i), "nombre": a["nombre"], "descripcion": a.get("descripcion", "")}
                             for i, a in enumerate(p.get("actividades", []), start=1)]}
            for p in plantilla.get("procesos", [])]
