"""Pruebas de validación de las 5 plantillas sectoriales en plantillas/."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import calculos, config

PLANTILLAS_DIR = config.BASE_DIR / "plantillas"
ARCHIVOS_ESPERADOS = (
    "cafe_exportadora.json",
    "manufactura_taller.json",
    "salud_consultorio.json",
    "comercio_ferreteria.json",
    "tecnologia_agencia.json",
)


def _cargar(nombre: str) -> dict:
    ruta = PLANTILLAS_DIR / nombre
    assert ruta.is_file(), f"Falta la plantilla {nombre}"
    return json.loads(ruta.read_text(encoding="utf-8"))


@pytest.mark.parametrize("archivo", ARCHIVOS_ESPERADOS)
def test_formato_y_referencias_de_plantilla(archivo: str):
    data = _cargar(archivo)

    # Claves de primer nivel
    for clave in ("id", "nombre_plantilla", "sector", "descripcion", "empresa", "personas", "saberes", "procesos", "demo"):
        assert clave in data, f"{archivo}: falta clave '{clave}'"

    # Empresa
    emp = data["empresa"]
    for c in ("nombre", "sector", "num_empleados", "valor_hora", "costo_dia_parada"):
        assert c in emp
    assert emp["valor_hora"] > 0
    assert emp["costo_dia_parada"] > 0

    # Personas (8 a 10, al menos 2 responsables)
    personas = data["personas"]
    assert 8 <= len(personas) <= 10
    nombres_personas = [p["nombre"] for p in personas]
    assert len(nombres_personas) == len(set(nombres_personas)), "Nombres de personas duplicados"
    assert sum(1 for p in personas if p["rol"] == "responsable") >= 2
    for p in personas:
        assert p["rol"] in ("responsable", "colaborador")

    # Saberes (10 a 12, códigos únicos, dominios válidos)
    saberes = data["saberes"]
    assert 10 <= len(saberes) <= 12
    codigos = [s["codigo"] for s in saberes]
    assert len(codigos) == len(set(codigos)), "Códigos de saberes duplicados"
    mapa_saberes = {s["codigo"]: s for s in saberes}
    for s in saberes:
        assert s["codigo"].startswith("SAB-")
        assert s["componente"] in ("humano", "estructural", "relacional")
        assert 1 <= s["criticidad"] <= 5
        assert 0 <= s["nivel_doc"] <= 3
        assert s["horas_aprendizaje"] >= 0
        assert s["dias_parada"] >= 0
        for dom in s["dominio"]:
            assert dom["persona"] in nombres_personas, f"{archivo}: persona '{dom['persona']}' no existe"
            assert 0 <= dom["nivel"] <= 4

    # Procesos (3 procesos de 4 a 6 pasos, referencias válidas)
    procesos = data["procesos"]
    assert len(procesos) == 3
    for proc in procesos:
        assert proc["responsable"] in nombres_personas
        acts = proc["actividades"]
        assert 4 <= len(acts) <= 6
        assert [a["orden"] for a in acts] == list(range(1, len(acts) + 1))
        for act in acts:
            assert act["nombre"].strip()
            assert act["descripcion"].strip()
            assert len(act["saberes"]) >= 1
            for cod in act["saberes"]:
                assert cod in mapa_saberes, f"{archivo}: saber '{cod}' en actividad no existe"

    # Demo (relevo pasado, relevo en vivo con reducción visible de capital en riesgo, laguna, 4 respuestas)
    demo = data["demo"]
    assert isinstance(demo["laguna"], str) and len(demo["laguna"].strip()) >= 10
    assert isinstance(demo["cafe_respuestas"], list) and len(demo["cafe_respuestas"]) == 4

    for clave_rel in ("relevo_pasado", "relevo_en_vivo"):
        rel = demo[clave_rel]
        assert rel["saber"] in mapa_saberes
        assert rel["mentor"] in nombres_personas
        assert rel["aprendiz"] in nombres_personas
        assert rel["mentor"] != rel["aprendiz"]
        s_rel = mapa_saberes[rel["saber"]]
        niveles = {d["persona"]: d["nivel"] for d in s_rel["dominio"]}
        assert niveles.get(rel["mentor"], 0) >= 3, f"{archivo}: mentor sin nivel >=3 en {clave_rel}"

    # El relevo en vivo debe ser sobre un saber crítico con 1 solo experto y reducir claramente el capital en riesgo
    vivo = demo["relevo_en_vivo"]
    s_vivo = mapa_saberes[vivo["saber"]]
    assert s_vivo["criticidad"] >= 4
    expertos = [d for d in s_vivo["dominio"] if d["nivel"] >= 2]
    assert len(expertos) == 1, f"{archivo}: relevo en vivo debe tener exactamente 1 experto inicial"
    assert expertos[0]["persona"] == vivo["mentor"]

    exp = calculos.exposicion(
        s_vivo["horas_aprendizaje"], s_vivo["dias_parada"], emp["valor_hora"], emp["costo_dia_parada"]
    )
    cr_antes = calculos.capital_en_riesgo(exp, calculos.solidez(1, 0))
    cr_despues = calculos.capital_en_riesgo(exp, calculos.solidez(2, 3))
    assert (cr_antes - cr_despues) >= 2_000_000


def test_cafe_exportadora_conserva_piloto_original():
    from seed import piloto_cafe

    data = _cargar("cafe_exportadora.json")
    assert data["empresa"]["nombre"] == piloto_cafe.EMPRESA["nombre"]
    assert len(data["personas"]) == len(piloto_cafe.PERSONAS)
    assert [(p["nombre"], p["rol"]) for p in data["personas"]] == [
        (p[0], p[3]) for p in piloto_cafe.PERSONAS
    ]
    assert len(data["saberes"]) == len(piloto_cafe.SABERES)
    assert [s["codigo"] for s in data["saberes"]] == [s[0] for s in piloto_cafe.SABERES]
