"""Análisis agregado por componente del capital intelectual (humano, estructural, relacional).

Funciones puras que consumen los resultados de `core/calculos.py` sin duplicar fórmulas.
"""
from __future__ import annotations

from typing import Any, Iterable, Mapping

from core import calculos, config

ORDEN_COMPONENTES: tuple[str, ...] = ("humano", "estructural", "relacional")

NOMBRES_TECNICOS: dict[str, str] = {
    "humano": "Capital humano",
    "estructural": "Capital estructural",
    "relacional": "Capital relacional",
}


def resumen_por_componente(evaluaciones: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Agrupa las evaluaciones de saberes por componente y calcula indicadores de cada uno.

    Devuelve siempre una lista de 3 diccionarios en orden: humano, estructural, relacional.
    """
    lista = list(evaluaciones)
    resultado: list[dict[str, Any]] = []

    for comp in ORDEN_COMPONENTES:
        grupo = [e for e in lista if e.get("componente") == comp]
        s_dec_pares = [
            (float(e["criticidad"]), float(e.get("solidez_declarada", e.get("s_declarada", 0.0))))
            for e in grupo
        ]
        s_ver_pares = [
            (float(e["criticidad"]), float(e.get("solidez_verificada", e.get("s_verificada", 0.0))))
            for e in grupo
        ]
        resultado.append(
            {
                "componente": comp,
                "etiqueta": config.COMPONENTES.get(comp, comp.title()),
                "nombre_tecnico": NOMBRES_TECNICOS.get(comp, comp.title()),
                "num_saberes": len(grupo),
                "icc_declarado": calculos.icc(s_dec_pares),
                "icc_verificado": calculos.icc(s_ver_pares),
                "dependencias_declaradas": sum(1 for e in grupo if e.get("dependencia_declarada")),
                "dependencias_verificadas": sum(1 for e in grupo if e.get("dependencia_verificada")),
                "capital_riesgo": sum(float(e.get("capital_riesgo", 0.0)) for e in grupo),
                "capital_riesgo_declarado": sum(float(e.get("capital_riesgo_declarado", 0.0)) for e in grupo),
                "exposicion_total": sum(float(e.get("exposicion", 0.0)) for e in grupo),
            }
        )

    return resultado


def analisis_componentes(conn) -> list[dict[str, Any]]:
    """Atajo con conexión: obtiene `calculos.tabla_saberes(conn)` y calcula el resumen por componente."""
    return resumen_por_componente(calculos.tabla_saberes(conn))
