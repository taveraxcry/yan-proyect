"""Pruebas del análisis por componente del capital intelectual."""
from __future__ import annotations

import pytest

from core import analisis, calculos


def test_resumen_por_componente_vacio():
    res = analisis.resumen_por_componente([])
    assert [r["componente"] for r in res] == ["humano", "estructural", "relacional"]
    for fila in res:
        assert fila["num_saberes"] == 0
        assert fila["icc_declarado"] == 0.0
        assert fila["icc_verificado"] == 0.0
        assert fila["dependencias_declaradas"] == 0
        assert fila["dependencias_verificadas"] == 0
        assert fila["capital_riesgo"] == 0.0


def test_resumen_por_componente_valores_exactos():
    muestra = [
        {
            "componente": "humano",
            "criticidad": 5,
            "solidez_declarada": 40.0,
            "solidez_verificada": 20.0,
            "dependencia_declarada": True,
            "dependencia_verificada": True,
            "capital_riesgo": 10_000_000.0,
            "capital_riesgo_declarado": 7_500_000.0,
            "exposicion": 12_500_000.0,
        },
        {
            "componente": "humano",
            "criticidad": 3,
            "solidez_declarada": 80.0,
            "solidez_verificada": 60.0,
            "dependencia_declarada": False,
            "dependencia_verificada": False,
            "capital_riesgo": 2_000_000.0,
            "capital_riesgo_declarado": 1_000_000.0,
            "exposicion": 5_000_000.0,
        },
        {
            "componente": "relacional",
            "criticidad": 4,
            "solidez_declarada": 50.0,
            "solidez_verificada": 0.0,
            "dependencia_declarada": False,
            "dependencia_verificada": True,
            "capital_riesgo": 8_000_000.0,
            "capital_riesgo_declarado": 4_000_000.0,
            "exposicion": 8_000_000.0,
        },
    ]

    res = {r["componente"]: r for r in analisis.resumen_por_componente(muestra)}

    # Humano: ICC dec = (5*40 + 3*80)/8 = 440/8 = 55.0; ICC ver = (5*20 + 3*60)/8 = 280/8 = 35.0
    assert res["humano"]["num_saberes"] == 2
    assert res["humano"]["icc_declarado"] == pytest.approx(55.0)
    assert res["humano"]["icc_verificado"] == pytest.approx(35.0)
    assert res["humano"]["dependencias_verificadas"] == 1
    assert res["humano"]["capital_riesgo"] == pytest.approx(12_000_000.0)

    # Estructural: sin saberes
    assert res["estructural"]["num_saberes"] == 0
    assert res["estructural"]["capital_riesgo"] == 0.0

    # Relacional: 1 saber
    assert res["relacional"]["num_saberes"] == 1
    assert res["relacional"]["icc_declarado"] == pytest.approx(50.0)
    assert res["relacional"]["icc_verificado"] == pytest.approx(0.0)
    assert res["relacional"]["dependencias_verificadas"] == 1
    assert res["relacional"]["capital_riesgo"] == pytest.approx(8_000_000.0)


def test_analisis_componentes_coincide_con_balance_piloto(conn_piloto):
    comp = analisis.analisis_componentes(conn_piloto)
    bal = calculos.indicadores_empresa(conn_piloto)

    assert len(comp) == 3
    assert sum(c["num_saberes"] for c in comp) == 12
    assert sum(c["dependencias_declaradas"] for c in comp) == bal["dependencias_declaradas"]
    assert sum(c["dependencias_verificadas"] for c in comp) == bal["dependencias_verificadas"]
    assert sum(c["capital_riesgo"] for c in comp) == pytest.approx(bal["capital_riesgo_total"])
    assert sum(c["capital_riesgo_declarado"] for c in comp) == pytest.approx(bal["capital_riesgo_total_declarado"])
