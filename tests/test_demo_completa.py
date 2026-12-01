"""Demo en vivo de Relevo: Chat de Especialistas en Negocios Internacionales (Exportadora Andina S.A.S.)
+ Documentación en vivo + Panel de Gerencia, 100 % sin internet (AppTest)."""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, calculos, config, conversacion, db, especialistas, repositorio

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    auth.limpiar_fallos()
    yield tmp_path
    st.cache_resource.clear()


def test_demo_en_vivo_chat_especialistas_y_panel(entorno):
    # 1. Entrada directa sin pantalla de PIN: auto-carga Exportadora Andina S.A.S. y abre el Chat.
    at = AppTest.from_file(APP, default_timeout=90).run()
    assert not at.exception, [e.value for e in at.exception]
    conn = auth.conexion()
    assert repositorio.obtener_empresa(conn)["nombre"] == "Exportadora Andina S.A.S."

    esps = especialistas.listar_especialistas(conn)
    assert len(esps) == 6
    por_nombre = {e["nombre"]: e for e in esps}
    andres = por_nombre["Andrés Gómez"]
    camila = por_nombre["Camila Restrepo"]

    # Barra lateral: 6 especialistas + Documentar un proceso + Panel de Gerencia
    claves_sidebar = [b.key for b in at.sidebar.button]
    for e in esps:
        assert f"contacto_{e['id']}" in claves_sidebar
    assert "btn_documentar_proceso" in claves_sidebar
    assert "ir_panel" in claves_sidebar

    # 2. Cero hoja en blanco: Andrés saluda y ofrece 3 chips compactos
    assert at.session_state["contacto_activo_id"] == andres["id"]
    assert any(b.key == f"chip_{andres['id']}_0" for b in at.button)

    # 3. Preguntar a Andrés (tiene procedimiento interno validado)
    at.chat_input(key="chat").set_value("¿Cómo tramito el DEX ante la DIAN?").run()
    assert not at.exception
    textos_bot = " ".join(str(m.children[0].value) for m in at.chat_message if m.avatar == andres["avatar"])
    assert "📌 Procedimiento interno documentado por Andrés Gómez." in textos_bot

    # 4. Cambiar a Camila Restrepo (aún sin procedimiento interno -> guía general de referencia)
    at.session_state["contacto_activo_id"] = camila["id"]
    at.run()
    assert not at.exception
    at.chat_input(key="chat").set_value("¿Cómo saco un certificado de origen ante la DIAN?").run()
    assert not at.exception
    textos_camila = " ".join(str(m.children[0].value) for m in at.chat_message if m.avatar == camila["avatar"])
    assert "ℹ️ Guía general de referencia" in textos_camila

    # 5. Documentar proceso para Camila reduce Capital en Riesgo en el Panel de Gerencia
    riesgo_antes = calculos.indicadores_empresa(conn)["capital_riesgo_total"]
    res_doc = conversacion.documentar_proceso_en_vivo(
        conn,
        autor_id=camila["id"],
        texto="Radico la declaración juramentada en la DIAN y emito el certificado de origen preferencial del TLC.",
    )
    assert res_doc["despues"]["capital_riesgo_total"] < riesgo_antes

    # 6. Panel de Gerencia abre con Laura como responsable sin errores
    laura = especialistas.obtener_responsable_panel(conn)
    at_panel = AppTest.from_file(APP, default_timeout=90)
    at_panel.session_state["persona_id"] = laura["id"]
    at_panel.session_state["nombre"] = laura["nombre"]
    at_panel.session_state["rol"] = "responsable"
    at_panel.run()
    at_panel.switch_page("pages/0_Panel.py").run()
    assert not at_panel.exception
    assert [t.value for t in at_panel.title] == ["📊 Balance"]
