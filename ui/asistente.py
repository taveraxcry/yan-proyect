"""Lógica reutilizable del Asistente de conocimiento para el chat principal de Relevo."""
from __future__ import annotations

import sqlite3
from typing import Any

from core import ia, repositorio


def consultar_conocimiento(
    conn: sqlite3.Connection,
    persona_id: int,
    pregunta: str,
) -> dict[str, Any]:
    """Consulta los procedimientos validados, registra la consulta y devuelve respuesta + fuentes."""
    pregunta_limpia = (pregunta or "").strip()
    procedimientos: list[dict[str, Any]] = []
    if hasattr(repositorio, "procedimientos_validados"):
        try:
            procedimientos = repositorio.procedimientos_validados(conn)
        except Exception:
            procedimientos = []

    res = ia.responder_consulta(pregunta_limpia, procedimientos)
    fuentes = res.get("fuentes") or []
    saber_id = None
    if fuentes:
        match = next((p for p in procedimientos if p["id"] == fuentes[0]["procedimiento_id"]), None)
        if match:
            saber_id = match.get("saber_id")

    consulta_id = None
    if hasattr(repositorio, "registrar_consulta"):
        try:
            consulta_id = repositorio.registrar_consulta(
                conn,
                persona_id,
                pregunta_limpia,
                res["respuesta"],
                fuentes,
                bool(res["es_laguna"]),
                saber_id,
            )
        except Exception:
            consulta_id = None

    return {
        "consulta_id": consulta_id,
        "respuesta": res["respuesta"],
        "fuentes": fuentes,
        "es_laguna": bool(res["es_laguna"]),
        "modo": res.get("modo", "sin_internet"),
        "saber_id": saber_id,
    }


def marcar_utilidad(
    conn: sqlite3.Connection,
    persona_id: int,
    consulta_id: int,
    util: bool,
) -> None:
    """Registra si una respuesta del asistente fue útil (si no, pasa a laguna)."""
    if hasattr(repositorio, "marcar_utilidad_consulta"):
        repositorio.marcar_utilidad_consulta(conn, persona_id, consulta_id, util)
