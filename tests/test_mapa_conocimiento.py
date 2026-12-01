"""Pruebas del Mapa de Conocimiento visual (grafo Plotly + base de consultas en vivo)."""
from __future__ import annotations

from pathlib import Path

import plotly.graph_objects as go
import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import config, conversacion, db, especialistas, repositorio
from seed.escenario_demo import cargar_escenario
from ui.mapa_conocimiento import construir_grafo_conocimiento


@pytest.fixture
def conn_mapa(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    conn = db.conectar()
    assert cargar_escenario(conn) is True
    yield conn
    conn.close()
    st.cache_resource.clear()


def test_consultas_iniciales_y_nueva_pregunta_aparecen_en_grafo(conn_mapa):
    consultas_ini = repositorio.listar_consultas_detalladas(conn_mapa)
    assert len(consultas_ini) == 8
    esps_con_consulta = {c["especialista_nombre"] for c in consultas_ini}
    assert len(esps_con_consulta) == 6  # repartidas entre los 6 especialistas

    fig_antes, res_antes = construir_grafo_conocimiento(conn_mapa)
    assert isinstance(fig_antes, go.Figure)
    assert fig_antes.layout.plot_bgcolor == "#FFFFFF"
    assert fig_antes.layout.xaxis.visible is False
    assert fig_antes.layout.yaxis.visible is False
    assert res_antes["especialistas"] == 6
    documentados = len({p["saber_id"] for p in repositorio.procedimientos_validados(conn_mapa)})
    assert documentados == 14                                   # los 4 en cuarentena no cuentan
    assert res_antes["saberes_documentados"] == documentados
    assert res_antes["saberes_riesgo"] == len(repositorio.listar_saberes(conn_mapa)) - documentados
    assert res_antes["consultas_total"] == 8

    # Hacer una pregunta nueva en el chat -> aparece automáticamente en la tabla y el grafo
    esps = especialistas.listar_especialistas(conn_mapa)
    mateo = next(e for e in esps if e["nombre"] == "Mateo Vargas")
    pregunta_nueva = "¿Qué póliza de seguro cubre una carga marítima CIF?"
    conversacion.conversar_con_especialista(conn_mapa, mateo["id"], mateo["id"], pregunta_nueva)

    consultas_desp = repositorio.listar_consultas_detalladas(conn_mapa)
    assert len(consultas_desp) == 9
    assert consultas_desp[0]["pregunta"] == pregunta_nueva
    assert consultas_desp[0]["especialista_nombre"] == "Mateo Vargas"

    _, res_desp = construir_grafo_conocimiento(conn_mapa)
    assert res_desp["consultas_total"] == 9


def test_pagina_mapa_de_conocimiento_renderiza_sin_errores(conn_mapa):
    ruta = str(Path(__file__).resolve().parent.parent / "pages" / "12_Mapa_conocimiento.py")
    at = AppTest.from_file(ruta, default_timeout=60).run()
    assert not at.exception, [e.value for e in at.exception]
    assert [t.value for t in at.title] == ["🕸️ Mapa de Conocimiento"]
    assert len(at.metric) == 4
    assert len(at.dataframe) == 1
    assert len(at.dataframe[0].value) == 8

    # Filtrar por texto
    at.text_input(key="mapa_buscar_consulta").input("Formulario 2").run()
    assert not at.exception
    assert len(at.dataframe[0].value) == 1
