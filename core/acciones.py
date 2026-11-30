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
    """Inserta en `evidencia` un archivo ya guardado en disco delegando en `core/repositorio.py`."""
    return repositorio.registrar_evidencia(
        conn, persona_id, meta_archivo, saber_id=saber_id, aporte_id=None
    )


def actualizar_estado_accion(
    conn: sqlite3.Connection,
    persona_id: int | None,
    accion_id: int,
    estado: str,
    valor_despues: float | None = None,
    evidencia_id: int | None = None,
    motivo_ahorro_negativo: str | None = None,
) -> None:
    """Cambia el estado de una acción; al cerrarla registra valor después, evidencia y ahorro.

    Si al cerrar el ahorro resulta negativo (`valor_despues > valor_antes`), exige
    `motivo_ahorro_negativo` no vacío y lo deja registrado en la bitácora.
    """
    if estado not in ESTADOS_ACCION:
        raise ValueError(f"Estado de acción no válido: {estado}")

    actual = obtener_accion(conn, accion_id)
    if actual is None:
        raise ValueError(f"No existe la acción de mejora #{accion_id}.")

    nota_cierre: str | None = None
    if estado == "cerrada" and valor_despues is not None and actual.get("valor_antes") is not None:
        if float(valor_despues) > float(actual["valor_antes"]):
            motivo = (motivo_ahorro_negativo or "").strip()
            if not motivo:
                raise ValueError(
                    "El valor después es mayor que el valor antes (ahorro negativo). "
                    "Indica un motivo obligatorio para confirmar el cierre."
                )
            nota_cierre = f"Cierre con ahorro negativo: {motivo}"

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
            bitacora.detalle(antes, cambios, nota=nota_cierre),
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


def corte_en_fecha(conn: sqlite3.Connection, fecha: str | None = None) -> dict[str, Any] | None:
    """Devuelve el último corte registrado para una fecha dada (YYYY-MM-DD), o None."""
    objetivo = fecha or date.today().isoformat()
    r = conn.execute(
        "SELECT * FROM corte_mensual WHERE fecha = ? ORDER BY id DESC LIMIT 1",
        (objetivo,),
    ).fetchone()
    return dict(r) if r else None


def guardar_corte_mensual(
    conn: sqlite3.Connection,
    persona_id: int | None,
    fecha: str | None = None,
    permitir_actualizacion: bool = False,
) -> int:
    """Guarda una fotografía de los indicadores actuales en `corte_mensual`.

    Si ya existe un corte con esa misma fecha y `permitir_actualizacion` es False,
    lanza `ValueError`. Si es True, crea una nueva entrada (sin borrar la anterior)
    y `cortes_mensuales` muestra la versión vigente por fecha.
    """
    fecha_final = fecha or date.today().isoformat()
    existente = corte_en_fecha(conn, fecha_final)
    if existente is not None and not permitir_actualizacion:
        raise ValueError(
            f"Ya existe un corte mensual registrado para {fecha_final}. "
            "Usa la opción de actualizar el corte si deseas guardar una nueva fotografía de hoy."
        )

    ind = repositorio.balance(conn)
    datos = {
        "fecha": fecha_final,
        "icc_declarado": float(ind["icc_declarado"]),
        "icc_verificado": float(ind["icc_verificado"]),
        "dependencias": int(ind["dependencias_verificadas"]),
        "capital_riesgo": float(ind["capital_riesgo_total"]),
        "ahorro": float(ind["ahorro_comprobado"]),
    }
    nota = "Actualización de corte del mismo día" if existente is not None else None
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
            bitacora.detalle(existente, datos, nota=nota),
        )
    return corte_id


def cortes_mensuales(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Devuelve el corte vigente (más reciente) por cada fecha, ordenado cronológicamente."""
    filas = conn.execute(
        """
        SELECT c.*
        FROM corte_mensual c
        INNER JOIN (
            SELECT fecha, MAX(id) AS max_id
            FROM corte_mensual
            GROUP BY fecha
        ) u ON u.max_id = c.id
        ORDER BY c.fecha ASC, c.id ASC
        """
    ).fetchall()
    return [dict(r) for r in filas]
