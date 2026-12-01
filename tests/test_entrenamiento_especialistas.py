"""Entrenamiento estricto por especialista: prompt propio, alcance exclusivo y redirección al compañero exacto."""
from __future__ import annotations

import json

import pytest
import streamlit as st

from core import config, conversacion, db, especialistas, ia, repositorio
from core.especialistas import PERFILES_ESPECIALISTAS
from seed.escenario_demo import cargar_escenario

SEIS = ("Andrés Gómez", "Camila Restrepo", "Mateo Vargas", "Sofía Mendoza", "Julián Ortiz", "Valentina Cruz")

# Pregunta fuera de área -> compañero exacto al que debe redirigir cada especialista
CRUZADAS = [
    ("Andrés Gómez", "¿Cómo abro una carta de crédito confirmada?", "Sofía Mendoza"),
    ("Andrés Gómez", "¿Cuánto cuesta el flete marítimo de un contenedor de 40?", "Mateo Vargas"),
    ("Andrés Gómez", "¿Cómo saco el certificado de origen para el TLC con Corea del Sur?", "Camila Restrepo"),
    ("Camila Restrepo", "¿Qué exige el INVIMA para el registro sanitario?", "Julián Ortiz"),
    ("Mateo Vargas", "¿Cómo legalizo el reintegro de divisas con el Formulario 2?", "Sofía Mendoza"),
    ("Sofía Mendoza", "¿Cómo clasifico la subpartida arancelaria para el DEX?", "Andrés Gómez"),
    ("Julián Ortiz", "¿Qué cláusulas pongo en el contrato de compraventa con el cliente?", "Valentina Cruz"),
    ("Valentina Cruz", "¿Qué certificado fitosanitario exige el ICA?", "Julián Ortiz"),
]


@pytest.fixture
def conn_demo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    conn = db.conectar()
    cargar_escenario(conn)
    yield conn
    conn.close()
    st.cache_resource.clear()


def test_los_6_especialistas_tienen_prompt_de_entrenamiento():
    assert set(ia.PERFILES_ENTRENAMIENTO) == set(SEIS)
    for nombre, perfil in ia.PERFILES_ENTRENAMIENTO.items():
        prompt = perfil["system_prompt"]
        assert nombre in prompt and perfil["alcance"] in prompt
        assert "SOLO respondes" in prompt and "Verifica con:" in prompt and "pyme" in prompt
        assert "No inventes entidades, normas" in prompt and "datos dudosos" in prompt
        destinos = set(perfil["redirige"].values())
        assert destinos == set(SEIS) - {nombre}          # redirige a los otros 5, por nombre
        for destino in destinos:
            assert destino in prompt


def test_las_preguntas_frecuentes_de_cada_uno_son_de_su_area():
    for nombre, perfil in PERFILES_ESPECIALISTAS.items():
        for chip in perfil["chips"]:
            assert ia.detectar_fuera_de_area(chip, nombre) is None, (nombre, chip)


@pytest.mark.parametrize(("especialista", "pregunta", "destino"), CRUZADAS)
def test_pregunta_de_otra_area_redirige_al_companero_exacto(especialista, pregunta, destino):
    assert ia.detectar_fuera_de_area(pregunta, especialista) == destino
    resp = ia.responder_como_especialista(pregunta, {"nombre": especialista}, [])
    assert resp["fuera_de_area"] is True and resp["redirigir_a"] == destino
    assert f"**{destino}**" in resp["respuesta"] and "no es de mi especialidad" in resp["respuesta"]


def test_preguntas_generales_no_se_redirigen():
    assert ia.detectar_fuera_de_area("¿Cuál es el paso a paso para esto?", "Mateo Vargas") is None
    assert ia.detectar_fuera_de_area("Hola, buenos días", "Sofía Mendoza") is None


def test_flujo_del_chat_con_los_6_no_lanza_excepciones(conn_demo):
    esps = {e["nombre"]: e for e in especialistas.listar_especialistas(conn_demo)}
    usuario = esps["Andrés Gómez"]["id"]
    for nombre in SEIS:
        for pregunta in ["Hola", PERFILES_ESPECIALISTAS[nombre]["chips"][0], "¿Cuál es el paso a paso?"]:
            r = conversacion.conversar_con_especialista(conn_demo, usuario, esps[nombre]["id"], pregunta)
            assert r["texto"].strip()
            assert not r["extra"]["fuera_de_area"]


def test_redireccion_en_el_chat_no_queda_como_laguna(conn_demo):
    esps = {e["nombre"]: e for e in especialistas.listar_especialistas(conn_demo)}
    antes = len(repositorio.listar_consultas_detalladas(conn_demo))
    r = conversacion.conversar_con_especialista(
        conn_demo, esps["Mateo Vargas"]["id"], esps["Andrés Gómez"]["id"], "¿Cómo abro una carta de crédito?")
    assert r["extra"]["fuera_de_area"] is True and r["extra"]["redirigir_a"] == "Sofía Mendoza"
    assert len(repositorio.listar_consultas_detalladas(conn_demo)) == antes


def test_si_la_ia_falla_el_chat_responde_con_respaldo(conn_demo, monkeypatch):
    def _explota(*_a, **_k):
        raise RuntimeError("Groq caído")

    monkeypatch.setattr(ia, "responder_como_especialista", _explota)
    esps = especialistas.listar_especialistas(conn_demo)
    r = conversacion.conversar_con_especialista(conn_demo, esps[0]["id"], esps[0]["id"], "¿Cómo tramito el DEX?")
    assert "Guía general de referencia" in r["texto"]


def test_con_groq_se_usa_el_prompt_de_entrenamiento(monkeypatch):
    enviados: list[list[dict]] = []

    def _groq_falso(mensajes, esperar_json=False):
        enviados.append(mensajes)
        return json.dumps({"respuesta": "Radica la SAE en MUISCA con tu agencia de aduanas.", "uso_interno": False,
                           "fuera_de_area": False, "redirigir_a": ""})

    monkeypatch.setattr(ia, "_obtener_api_key", lambda: "clave-de-prueba")
    monkeypatch.setattr(ia, "_llamar_groq", _groq_falso)
    r = ia.responder_como_especialista("¿Cómo radico la SAE?", {"nombre": "Andrés Gómez", "id": 1}, [])
    assert "SAE" in r["respuesta"] and r["modo"] == "ia"
    assert enviados[0][0]["content"].startswith(ia.PERFILES_ENTRENAMIENTO["Andrés Gómez"]["system_prompt"])

    # Si el modelo detecta que es de otra área, se responde con la redirección al compañero exacto
    monkeypatch.setattr(ia, "_llamar_groq", lambda m, esperar_json=False: json.dumps(
        {"respuesta": "x", "fuera_de_area": True, "redirigir_a": "Valentina Cruz"}))
    r = ia.responder_como_especialista("¿Cómo fidelizo a mis compradores?", {"nombre": "Andrés Gómez", "id": 1}, [])
    assert r["fuera_de_area"] is True and "**Valentina Cruz**" in r["respuesta"]
