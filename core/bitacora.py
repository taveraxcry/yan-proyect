"""Bitácora inmutable: solo se insertan entradas, nunca se modifican ni se borran.

`registrar` no hace commit: se llama dentro de la misma transacción que la escritura
que documenta (desde core/repositorio.py), para que ambas queden o ninguna.
"""
from __future__ import annotations

import json
import sqlite3
from typing import Any

from core import config


def registrar(
    conn: sqlite3.Connection,
    persona_id: int | None,
    accion: str,
    entidad: str,
    entidad_id: int | None,
    detalle: dict[str, Any] | None = None,
) -> int:
    """Inserta una entrada. `detalle` se guarda como JSON; por convención {"antes", "despues", "nota"}."""
    if accion not in config.ACCIONES_BITACORA:
        raise ValueError(f"Acción de bitácora no válida: {accion}")
    texto = json.dumps(detalle, ensure_ascii=False, default=str) if detalle is not None else None
    cur = conn.execute(
        "INSERT INTO bitacora (persona_id, accion, entidad, entidad_id, detalle) VALUES (?, ?, ?, ?, ?)",
        (persona_id, accion, entidad, entidad_id, texto),
    )
    return cur.lastrowid


def detalle(antes: dict[str, Any] | None = None, despues: dict[str, Any] | None = None,
            nota: str | None = None) -> dict[str, Any]:
    """Arma el detalle estándar con valores antes y después."""
    d: dict[str, Any] = {"antes": antes, "despues": despues}
    if nota:
        d["nota"] = nota
    return d


def listar(
    conn: sqlite3.Connection,
    entidad: str | None = None,
    entidad_id: int | None = None,
    limite: int | None = None,
) -> list[dict[str, Any]]:
    """Entradas de la bitácora (más reciente primero), filtrables por entidad e id."""
    sql = (
        "SELECT b.*, p.nombre AS persona_nombre FROM bitacora b "
        "LEFT JOIN persona p ON p.id = b.persona_id WHERE 1=1"
    )
    params: list[Any] = []
    if entidad:
        sql += " AND b.entidad = ?"
        params.append(entidad)
    if entidad_id is not None:
        sql += " AND b.entidad_id = ?"
        params.append(entidad_id)
    sql += " ORDER BY b.id DESC"
    if limite:
        sql += " LIMIT ?"
        params.append(limite)
    filas = []
    for r in conn.execute(sql, params).fetchall():
        d = dict(r)
        d["detalle"] = json.loads(d["detalle"]) if d["detalle"] else {}
        filas.append(d)
    return filas


def historial_saber(conn: sqlite3.Connection, saber_id: int) -> list[dict[str, Any]]:
    """Línea de tiempo de un saber: el saber, sus dominios, aportes y evidencias (más reciente primero)."""
    sql = """
        SELECT b.*, p.nombre AS persona_nombre FROM bitacora b
        LEFT JOIN persona p ON p.id = b.persona_id
        WHERE (b.entidad = 'saber' AND b.entidad_id = :s)
           OR (b.entidad = 'dominio' AND b.entidad_id IN (SELECT id FROM dominio WHERE saber_id = :s))
           OR (b.entidad = 'aporte' AND b.entidad_id IN (SELECT id FROM aporte WHERE saber_id = :s))
           OR (b.entidad = 'evidencia' AND b.entidad_id IN (SELECT id FROM evidencia WHERE saber_id = :s))
           OR (b.entidad = 'accion_mejora' AND b.entidad_id IN (SELECT id FROM accion_mejora WHERE saber_id = :s))
           OR (b.entidad = 'relevo' AND b.entidad_id IN (SELECT id FROM relevo WHERE saber_id = :s))
           OR (b.entidad = 'procedimiento' AND b.entidad_id IN (SELECT id FROM procedimiento WHERE saber_id = :s))
           OR (b.entidad = 'reconocimiento' AND b.entidad_id IN (SELECT rc.id FROM reconocimiento rc
               JOIN relevo r ON r.id = rc.relevo_id WHERE r.saber_id = :s))
        ORDER BY b.id DESC
    """
    filas = []
    for r in conn.execute(sql, {"s": saber_id}).fetchall():
        d = dict(r)
        d["detalle"] = json.loads(d["detalle"]) if d["detalle"] else {}
        filas.append(d)
    return filas


_VERBOS = {
    "crear": "registró", "modificar": "corrigió", "adjuntar": "adjuntó",
    "validar": "validó", "rechazar": "rechazó", "cerrar_accion": "cerró",
}
_ENTIDADES = {
    "empresa": "los datos de la empresa", "persona": "una persona", "saber": "el saber",
    "dominio": "el nivel de una persona", "aporte": "un aporte", "evidencia": "una evidencia",
    "accion_mejora": "una acción de mejora",
    "relevo": "un relevo", "entrevista": "un café con la IA", "mensaje": "un mensaje del café",
    "procedimiento": "un procedimiento", "consulta": "una pregunta al asistente", "simulacro": "un simulacro",
    "reconocimiento": "un reconocimiento",
}


def describir(entrada: dict[str, Any]) -> str:
    """Texto sencillo de una entrada: 'Laura corrigió el saber: criticidad 5 → 4'."""
    quien = entrada.get("persona_nombre") or "Sistema"
    texto = f"{quien} {_VERBOS.get(entrada['accion'], entrada['accion'])} {_ENTIDADES.get(entrada['entidad'], entrada['entidad'])}"
    det = entrada.get("detalle") or {}
    antes, despues = det.get("antes") or {}, det.get("despues") or {}
    if entrada["entidad"] == "dominio" and despues.get("persona"):
        texto = texto.replace("una persona", despues["persona"])
        nivel = despues.get("nivel")
        if nivel is not None:
            nivel_txt = f"{nivel} · {config.ESCALA_DOMINIO.get(nivel, '')}"
            previo = antes.get("nivel")
            texto += (f": {'sin nivel' if previo is None else previo} → {nivel_txt}" if "nivel" in antes
                      else f": {nivel_txt}")
        if det.get("nota"):
            texto += f" ({det['nota']})"
        return texto
    if entrada["entidad"] in ("aporte", "evidencia") and entrada["accion"] in ("validar", "rechazar"):
        if entrada["accion"] == "rechazar" and despues.get("comentario"):
            texto += f": «{despues['comentario']}»"
        return texto
    if entrada["accion"] in ("modificar", "validar") and despues:
        cambios = [f"{k} {antes.get(k, '—')} → {v}" for k, v in despues.items()
                   if k not in ("persona_id", "persona") and antes.get(k) != v]
        if cambios:
            texto += ": " + ", ".join(cambios)
    if det.get("nota"):
        texto += f" ({det['nota']})"
    return texto


def eventos_solidez(conn: sqlite3.Connection, saber_id: int) -> list[dict[str, Any]]:
    """Entradas del saber y de sus dominios en orden cronológico (para calculos.evolucion_solidez)."""
    return [h for h in reversed(historial_saber(conn, saber_id)) if h["entidad"] in ("saber", "dominio")]
