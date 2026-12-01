"""Mapa de procesos: niveles de respaldo, cobertura por proceso, coberturas y plantillas."""
from __future__ import annotations

import sqlite3

import pytest

from core import calculos, config, db, procesos, relevo, repositorio
from core.repositorio import ErrorSIGCI


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    conexion = db.conectar()
    yield conexion
    conexion.close()


@pytest.fixture
def conn_plantilla(conn):
    procesos.aplicar_plantilla(conn, procesos.cargar_plantilla(config.PLANTILLA_PREDETERMINADA))
    return conn


def _id(conn, nombre):
    return next(p["id"] for p in repositorio.listar_personas(conn) if p["nombre"] == nombre)


# --- Cálculos puros --------------------------------------------------------------------------

def test_nivel_respaldo_actividad():
    validada = {"confirmada": 1, "procedimiento_estado": "validado"}
    assert calculos.nivel_respaldo_actividad([], [], False) == "sin_respaldo"
    assert calculos.nivel_respaldo_actividad([1, 1], [], True) == "sin_respaldo"
    assert calculos.nivel_respaldo_actividad([1, 2], [], False) == "declarado"
    assert calculos.nivel_respaldo_actividad([3], [{"confirmada": 0, "procedimiento_estado": "validado"}], False) == "declarado"
    assert calculos.nivel_respaldo_actividad([3], [{"confirmada": 1, "procedimiento_estado": "borrador"}], False) == "declarado"
    assert calculos.nivel_respaldo_actividad([3], [validada], False) == "documentado"
    assert calculos.nivel_respaldo_actividad([3], [validada], True) == "probado"
    assert calculos.nivel_respaldo_actividad([], [validada], False) == "documentado"


def test_resumen_coberturas_capital_sin_duplicar_y_paso_mas_debil():
    datos = {
        "procesos": [{"id": 1, "nombre": "P", "area": "A", "responsable_nombre": "R"}],
        "actividades": [{"id": 10, "proceso_id": 1, "orden": 1, "nombre": "Uno"},
                        {"id": 11, "proceso_id": 1, "orden": 2, "nombre": "Dos"},
                        {"id": 12, "proceso_id": 1, "orden": 3, "nombre": "Tres"},
                        {"id": 13, "proceso_id": 1, "orden": 4, "nombre": "Cuatro"}],
        "ligas": [{"actividad_id": 10, "saber_id": 100}, {"actividad_id": 11, "saber_id": 100},
                  {"actividad_id": 11, "saber_id": 200}, {"actividad_id": 12, "saber_id": 300}],
        "dominios": [{"saber_id": 100, "nivel": 3}, {"saber_id": 200, "nivel": 1}, {"saber_id": 300, "nivel": 4}],
        "coberturas": [{"actividad_id": 10, "confirmada": 1, "procedimiento_estado": "validado"},
                       {"actividad_id": 12, "confirmada": 1, "procedimiento_estado": "validado"}],
        "saberes_con_relevo_completo": {300},
        "capital_por_saber": {100: 1000.0, 200: 500.0, 300: 250.0},
    }
    p = calculos.resumen_coberturas(datos)[0]
    assert [a["nivel"] for a in p["actividades"]] == ["documentado", "declarado", "probado", "sin_respaldo"]
    assert p["porcentaje_documentado"] == 50 and p["porcentaje_probado"] == 25
    assert p["capital_riesgo"] == 1750          # el saber 100 se cuenta una sola vez
    assert p["actividades"][1]["capital_riesgo"] == 1500
    assert p["paso_mas_debil"]["nombre"] == "Cuatro"   # sin respaldo


def test_proceso_sin_pasos():
    datos = {"procesos": [{"id": 1, "nombre": "Vacío"}], "actividades": [], "ligas": [], "dominios": [],
             "coberturas": [], "saberes_con_relevo_completo": set(), "capital_por_saber": {}}
    p = calculos.resumen_coberturas(datos)[0]
    assert (p["porcentaje_documentado"], p["capital_riesgo"], p["paso_mas_debil"]) == (0.0, 0, None)


# --- Plantillas y repositorio --------------------------------------------------------------------

def test_plantillas_disponibles_y_aplicar(conn_plantilla):
    ids = {p["id"] for p in procesos.listar_plantillas()}
    assert {"cafe_exportadora", "salud_consultorio"} <= ids
    assert repositorio.contar_procesos(conn_plantilla) == 3
    assert repositorio.es_piloto(conn_plantilla)
    acts = repositorio.listar_actividades(conn_plantilla)
    assert acts and all(a["orden"] >= 1 for a in acts)
    assert repositorio.listar_ligas(conn_plantilla)
    with pytest.raises(ErrorSIGCI, match="base vacía"):
        procesos.aplicar_plantilla(conn_plantilla, procesos.cargar_plantilla("salud_consultorio"))


def test_crear_y_corregir_procesos_y_pasos(conn_plantilla):
    laura = _id(conn_plantilla, "Laura")
    pid = repositorio.crear_proceso(conn_plantilla, laura, {"nombre": "Atención de reclamos", "area": "Comercial"})
    a1 = repositorio.crear_actividad(conn_plantilla, laura, pid, {"nombre": "Recibir el reclamo"})
    a2 = repositorio.crear_actividad(conn_plantilla, laura, pid, {"nombre": "Responder al cliente"})
    assert [a["orden"] for a in repositorio.listar_actividades(conn_plantilla, pid)] == [1, 2]
    repositorio.actualizar_actividad(conn_plantilla, laura, a2, {"descripcion": "En menos de 48 horas"})
    repositorio.actualizar_proceso(conn_plantilla, laura, pid, {"descripcion": "Del reclamo a la solución"})
    sab = repositorio.listar_saberes(conn_plantilla)[0]["id"]
    l1 = repositorio.ligar_saber(conn_plantilla, laura, a1, sab)
    assert repositorio.ligar_saber(conn_plantilla, laura, a1, sab) == l1          # no duplica
    with pytest.raises(ErrorSIGCI):
        repositorio.crear_actividad(conn_plantilla, laura, pid, {"nombre": "x"})
    repositorio.registrar_cobertura(conn_plantilla, laura, a1, None, laura, "Nota", "manual")
    with pytest.raises(sqlite3.DatabaseError, match="no se puede borrar"):
        conn_plantilla.execute("DELETE FROM cobertura")                         # nunca se borra (trigger)


# --- Coberturas al validar y café con pasos pendientes ------------------------------------------------

def _hasta_validado(conn):
    laura, andres, felipe = _id(conn, "Laura"), _id(conn, "Andrés"), _id(conn, "Felipe")
    sab = next(s for s in repositorio.listar_saberes(conn) if s["codigo"] == "SAB-001")
    rid = relevo.crear_relevo(conn, laura, sab["id"], andres, felipe)
    ent = relevo.iniciar_entrevista(conn, andres, rid)
    for a in repositorio.actividades_de_saber(conn, sab["id"]):
        relevo.agregar_mensaje(conn, andres, ent["id"], f"{a['nombre']}: {a['descripcion']}")
    proc = relevo.terminar_entrevista(conn, andres, ent["id"])
    relevo.aprobar_procedimiento(conn, andres, proc)
    return rid, proc, sab


def test_cafe_recibe_los_pasos_pendientes(conn_plantilla):
    sab = next(s for s in repositorio.listar_saberes(conn_plantilla) if s["codigo"] == "SAB-001")
    pendientes = relevo._saber_para_ia(conn_plantilla, sab["id"])["actividades_pendientes"]
    assert pendientes == [a["nombre"] for a in repositorio.actividades_de_saber(conn_plantilla, sab["id"])]


def test_validar_propone_coberturas_y_confirmarlas_sube_el_proceso(conn_plantilla):
    laura, andres, jorge = _id(conn_plantilla, "Laura"), _id(conn_plantilla, "Andrés"), _id(conn_plantilla, "Jorge")
    rid, proc, sab = _hasta_validado(conn_plantilla)
    actividades = repositorio.actividades_de_saber(conn_plantilla, sab["id"])
    proceso_id = actividades[0]["proceso_id"]
    antes = calculos.cobertura_proceso(conn_plantilla, proceso_id)["porcentaje_documentado"]

    res = relevo.validar_procedimiento(conn_plantilla, laura, proc)
    propuestas = res["coberturas_propuestas"]
    assert propuestas, "ia.mapear_procedimiento (sin internet) debe proponer al menos un paso"
    pend = repositorio.listar_coberturas(conn_plantilla, procedimiento_id=proc, confirmada=False)
    assert {c["id"] for c in pend} == set(propuestas) and all(c["persona_id"] == andres for c in pend)
    assert calculos.cobertura_proceso(conn_plantilla, proceso_id)["porcentaje_documentado"] == antes  # sin confirmar

    with pytest.raises(ErrorSIGCI, match="responsable|Nadie valida"):
        repositorio.confirmar_cobertura(conn_plantilla, andres, propuestas[0])   # el autor no confirma lo suyo
    for cid in propuestas:
        repositorio.confirmar_cobertura(conn_plantilla, jorge, cid)
    despues = calculos.cobertura_proceso(conn_plantilla, proceso_id)
    assert despues["porcentaje_documentado"] > antes
    niveles = calculos.niveles_actividades(conn_plantilla)
    cubiertos = {c["actividad_id"] for c in repositorio.listar_coberturas(conn_plantilla, procedimiento_id=proc)}
    assert all(niveles[a] == "documentado" for a in cubiertos)
    # Una vez documentados, esos pasos ya no son «pendientes» para el café.
    pendientes = relevo._saber_para_ia(conn_plantilla, sab["id"])["actividades_pendientes"]
    assert not set(pendientes) & {a["nombre"] for a in actividades if a["id"] in cubiertos}
    # El pago de mérito por los pasos queda a nombre de Andrés
    assert {c["persona_nombre"] for c in repositorio.listar_coberturas(conn_plantilla, persona_id=andres)} == {"Andrés"}


def test_completar_relevo_vuelve_probados_los_pasos(conn_plantilla):
    from seed.escenario_demo import completar_relevo

    laura, andres, felipe = _id(conn_plantilla, "Laura"), _id(conn_plantilla, "Andrés"), _id(conn_plantilla, "Felipe")
    sab = next(s for s in repositorio.listar_saberes(conn_plantilla) if s["codigo"] == "SAB-001")
    rid = relevo.crear_relevo(conn_plantilla, laura, sab["id"], andres, felipe)
    completar_relevo(conn_plantilla, rid, ["Reviso los documentos del trámite antes de transmitir."], laura, laura)
    niveles = calculos.niveles_actividades(conn_plantilla)
    ligadas = [a["id"] for a in repositorio.actividades_de_saber(conn_plantilla, sab["id"])]
    assert ligadas and all(niveles[a] == "probado" for a in ligadas)


def test_cubrir_a_mano_si_la_ia_no_propone(conn_plantilla, monkeypatch):
    laura, andres = _id(conn_plantilla, "Laura"), _id(conn_plantilla, "Andrés")
    monkeypatch.setattr(relevo, "ia", lambda: relevo.IASinInternet)   # sin mapear_procedimiento
    rid, proc, sab = _hasta_validado(conn_plantilla)
    assert relevo.validar_procedimiento(conn_plantilla, laura, proc)["coberturas_propuestas"] == []
    act = repositorio.actividades_de_saber(conn_plantilla, sab["id"])[0]
    with pytest.raises(ErrorSIGCI, match="responsable|Nadie valida"):
        relevo.cubrir_a_mano(conn_plantilla, andres, proc, act["id"])
    cid = relevo.cubrir_a_mano(conn_plantilla, laura, proc, act["id"], "Paso cubierto por el procedimiento")
    c = repositorio.listar_coberturas(conn_plantilla, actividad_id=act["id"])[0]
    assert c["id"] == cid and c["modo"] == "manual" and c["confirmada"] == 1
    assert calculos.niveles_actividades(conn_plantilla)[act["id"]] == "documentado"


# --- Escenario de cada plantilla ------------------------------------------------------------------------

@pytest.mark.parametrize("plantilla_id", [p["id"] for p in procesos.listar_plantillas()])
def test_escenario_de_cada_plantilla(conn, plantilla_id):
    from seed.escenario_demo import cargar_escenario

    assert cargar_escenario(conn, plantilla_id) is True
    assert cargar_escenario(conn, plantilla_id) is False
    plantilla = procesos.cargar_plantilla(plantilla_id)
    assert repositorio.obtener_empresa(conn)["nombre"] == plantilla["empresa"]["nombre"]
    assert all(p["acepta_pacto"] for p in repositorio.listar_personas(conn))
    r = calculos.indicadores_relevo(conn)
    assert (r["relevos_completados"], r["relevos_activos"], r["lagunas_abiertas"]) == (1, 1, 1)
    assert r["bonos_pagados_cop"] > 0 and r["riesgo_eliminado_cop"] > 0
    vivo = repositorio.listar_relevos(conn, estado="cafe")[0]
    assert (vivo["saber_codigo"], vivo["mentor_nombre"], vivo["aprendiz_nombre"]) == tuple(
        plantilla["demo"]["relevo_en_vivo"][k] for k in ("saber", "mentor", "aprendiz"))
    assert any(p["porcentaje_documentado"] > 0 for p in calculos.cobertura_procesos(conn))
    assert repositorio.listar_coberturas(conn, confirmada=True)


def test_sin_plantillas_usa_el_piloto(conn, monkeypatch, tmp_path):
    from seed.escenario_demo import cargar_escenario

    monkeypatch.setattr(config, "PLANTILLAS_DIR", tmp_path / "no_existe")
    assert cargar_escenario(conn) is True
    assert len(repositorio.listar_saberes(conn)) == 12 and repositorio.contar_procesos(conn) == 0
    with pytest.raises(ValueError, match="No existe la plantilla"):
        cargar_escenario(db.conectar(tmp_path / "otra.db"), "inventada")
