"""Repositorio de acciones de mejora y cortes mensuales.

Cada escritura se ejecuta dentro de una transacción (`with conn:`) junto con su
registro en la bitácora (`core/bitacora.py`). Nunca se borran registros.
"""
from __future__ import annotations

import sqlite3
from datetime import date
from typing import Any, Mapping

from core import bitacora, calculos, repositorio

ESTADOS_ACCION = ("pendiente", "en_curso", "cerrada")

CAMPOS_ACCION = (
    "saber_id",
    "descripcion",
    "responsable_id",
    "fecha_inicio",
    "fecha_fin",
    "indicador",
    "unidad",
    "valor_antes",
    "valor_despues",
    "valor_unitario_cop",
    "estado",
    "evidencia_id",
)


def listar_acciones(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Lista todas las acciones de mejora con datos de saber, responsable y evidencia."""
    sql = """
        SELECT a.*,
               s.codigo AS saber_codigo,
               s.nombre AS saber_nombre,
               p.nombre AS responsable_nombre,
               e.nombre_original AS evidencia_nombre,
               e.ruta AS evidencia_ruta,
               e.tipo_archivo AS evidencia_tipo,
               e.soporte AS evidencia_soporte,
               (e.soporte = 'verificado') AS evidencia_verificada
        FROM accion_mejora a
        LEFT JOIN saber s ON s.id = a.saber_id
        LEFT JOIN persona p ON p.id = a.responsable_id
        LEFT JOIN evidencia e ON e.id = a.evidencia_id
        ORDER BY a.id DESC
    """
    return [dict(r) for r in conn.execute(sql).fetchall()]


def obtener_accion(conn: sqlite3.Connection, accion_id: int) -> dict[str, Any] | None:
    r = conn.execute("SELECT * FROM accion_mejora WHERE id = ?", (accion_id,)).fetchone()
    return dict(r) if r else None


def crear_accion(conn: sqlite3.Connection, persona_id: int | None, datos: dict[str, Any]) -> int:
    """Crea una acción de mejora y deja constancia en la bitácora."""
    limpio = {k: v for k, v in datos.items() if k in CAMPOS_ACCION}
    descripcion = str(limpio.get("descripcion") or "").strip()
    if not descripcion:
        raise ValueError("La descripción de la acción de mejora es obligatoria.")
    limpio["descripcion"] = descripcion
    estado = limpio.get("estado") or "pendiente"
    if estado not in ESTADOS_ACCION:
        raise ValueError(f"Estado de acción no válido: {estado}")
    limpio["estado"] = estado

    columnas = ", ".join(limpio)
    marcas = ", ".join("?" for _ in limpio)
    with conn:
        cur = conn.execute(
            f"INSERT INTO accion_mejora ({columnas}) VALUES ({marcas})",
            tuple(limpio.values()),
        )
        accion_id = cur.lastrowid
        bitacora.registrar(
            conn,
            persona_id,
            "crear",
            "accion_mejora",
            accion_id,
            bitacora.detalle(None, limpio),
        )
    return int(accion_id)


def registrar_evidencia_accion(
    conn: sqlite3.Connection,
    persona_id: int | None,
    saber_id: int | None,
    meta_archivo: dict[str, Any],
) -> int:
    """Inserta en `evidencia` un archivo ya guardado en disco y lo registra en bitácora."""
    datos = {
        "saber_id": saber_id,
        "aporte_id": None,
        "tipo_archivo": meta_archivo["tipo_archivo"],
        "nombre_original": meta_archivo["nombre_original"],
        "ruta": meta_archivo["ruta"],
        "sha256": meta_archivo["sha256"],
        "tamano_bytes": meta_archivo["tamano_bytes"],
        "soporte": "soportado",
        "subido_por": persona_id,
    }
    columnas = ", ".join(datos)
    marcas = ", ".join("?" for _ in datos)
    with conn:
        cur = conn.execute(
            f"INSERT INTO evidencia ({columnas}) VALUES ({marcas})",
            tuple(datos.values()),
        )
        ev_id = int(cur.lastrowid)
        bitacora.registrar(
            conn,
            persona_id,
            "adjuntar",
            "evidencia",
            ev_id,
            bitacora.detalle(None, datos),
        )
    return ev_id


def actualizar_estado_accion(
    conn: sqlite3.Connection,
    persona_id: int | None,
    accion_id: int,
    estado: str,
    valor_despues: float | None = None,
    evidencia_id: int | None = None,
) -> None:
    """Cambia el estado de una acción; al cerrarla registra valor después, evidencia y ahorro."""
    if estado not in ESTADOS_ACCION:
        raise ValueError(f"Estado de acción no válido: {estado}")

    actual = obtener_accion(conn, accion_id)
    if actual is None:
        raise ValueError(f"No existe la acción de mejora #{accion_id}.")

    cambios: dict[str, Any] = {"estado": estado}
    if valor_despues is not None:
        cambios["valor_despues"] = float(valor_despues)
    if evidencia_id is not None:
        cambios["evidencia_id"] = int(evidencia_id)

    antes = {k: actual.get(k) for k in cambios}
    asignaciones = ", ".join(f"{k} = ?" for k in cambios)
    accion_bitacora = "cerrar_accion" if estado == "cerrada" else "modificar"

    with conn:
        conn.execute(
            f"UPDATE accion_mejora SET {asignaciones} WHERE id = ?",
            (*cambios.values(), accion_id),
        )
        bitacora.registrar(
            conn,
            persona_id,
            accion_bitacora,
            "accion_mejora",
            accion_id,
            bitacora.detalle(antes, cambios),
        )


def ahorro_accion(fila: Mapping[str, Any], solo_comprobado: bool = True) -> float:
    """Calcula el ahorro en COP de una acción usando la fórmula oficial de `core/calculos.py`.

    Por defecto (`solo_comprobado=True`), únicamente cuenta si la acción está en estado
    `'cerrada'` y su evidencia tiene soporte `'verificado'`.
    """
    if solo_comprobado:
        if fila.get("estado") != "cerrada":
            return 0.0
        es_verificada = (
            fila.get("evidencia_soporte") == "verificado"
            or bool(fila.get("evidencia_verificada"))
        )
        if not es_verificada:
            return 0.0
    return calculos.ahorro_accion(
        fila.get("valor_antes"),
        fila.get("valor_despues"),
        fila.get("valor_unitario_cop"),
    )


def ahorro_total(conn: sqlite3.Connection) -> float:
    """Suma del ahorro comprobado (acciones cerradas con evidencia verificada)."""
    return calculos.ahorro_comprobado(repositorio.acciones_para_ahorro(conn), verificado=True)


def guardar_corte_mensual(
    conn: sqlite3.Connection,
    persona_id: int | None,
    fecha: str | None = None,
) -> int:
    """Guarda una fotografía de los indicadores actuales en `corte_mensual`."""
    ind = repositorio.balance(conn)
    datos = {
        "fecha": fecha or date.today().isoformat(),
        "icc_declarado": float(ind["icc_declarado"]),
        "icc_verificado": float(ind["icc_verificado"]),
        "dependencias": int(ind["dependencias_verificadas"]),
        "capital_riesgo": float(ind["capital_riesgo_total"]),
        "ahorro": float(ind["ahorro_comprobado"]),
    }
    columnas = ", ".join(datos)
    marcas = ", ".join("?" for _ in datos)
    with conn:
        cur = conn.execute(
            f"INSERT INTO corte_mensual ({columnas}) VALUES ({marcas})",
            tuple(datos.values()),
        )
        corte_id = int(cur.lastrowid)
        bitacora.registrar(
            conn,
            persona_id,
            "crear",
            "corte_mensual",
            corte_id,
            bitacora.detalle(None, datos),
        )
    return corte_id


def cortes_mensuales(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Devuelve los cortes mensuales ordenados cronológicamente."""
    filas = conn.execute("SELECT * FROM corte_mensual ORDER BY fecha ASC, id ASC").fetchall()
    return [dict(r) for r in filas]
