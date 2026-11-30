"""Pruebas de interfaz (streamlit.testing.v1.AppTest) de las pantallas de Claude:
Entrar, menú por rol, Aportar, Validar e Inventario."""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, config, db, repositorio
from seed.piloto_cafe import cargar_piloto

APP = str(Path(__file__).resolve().parent.parent / "app.py")
VALIDAR = "pages/3_Validar.py"
INVENTARIO = "pages/2_Inventario.py"
ACCIONES = "pages/4_Acciones.py"


@pytest.fixture
def base(tmp_path, monkeypatch):
    """Base temporal con el piloto; la app (misma memoria) la usa vía auth.conexion()."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    st.cache_resource.clear()
    auth.limpiar_fallos()
    conn = db.conectar()
    cargar_piloto(conn)
    yield conn
    conn.close()
    st.cache_resource.clear()
    auth.limpiar_fallos()


def _ids(conn) -> dict[str, int]:
    return {p["nombre"]: p["id"] for p in repositorio.listar_personas(conn)}


def _saber(conn, codigo: str) -> dict:
    return next(s for s in repositorio.listar_saberes(conn) if s["codigo"] == codigo)


def _boton(at: AppTest, etiqueta: str):
    return next(b for b in at.button if b.label == etiqueta)


def _textos(at: AppTest) -> str:
    partes = [e.value for e in (*at.error, *at.warning, *at.success, *at.info)]
    return " | ".join(str(p) for p in partes)


def entrar(persona_id: int, pin: str = "1234") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="entrar_persona").set_value(persona_id)
    at.text_input(key="entrar_pin").input(pin)
    _boton(at, "Entrar").click().run()
    assert not at.exception, [e.value for e in at.exception]
    return at


# --- Entrar -----------------------------------------------------------------------

def test_entrar_con_pin_correcto_e_incorrecto(base):
    ids = _ids(base)
    at = entrar(ids["Laura"], "0000")
    assert "persona_id" not in at.session_state
    assert "El PIN no coincide" in _textos(at) and "4 intentos" in _textos(at)

    at = entrar(ids["Laura"], "12a")
    assert "exactamente 4 números" in _textos(at)

    at = entrar(ids["Laura"])
    assert at.session_state["persona_id"] == ids["Laura"] and at.session_state["rol"] == "responsable"
    assert [t.value for t in at.title] == ["📊 Balance"]


def test_bloqueo_tras_cinco_pin_errados(base):
    ids = _ids(base)
    for _ in range(config.MAX_INTENTOS_PIN):
        at = entrar(ids["Diana"], "9999")
    assert "Fallaste 5 veces" in _textos(at)
    at = entrar(ids["Diana"])  # PIN correcto, pero bloqueada
    assert "persona_id" not in at.session_state and "Demasiados intentos" in _textos(at)
    at = entrar(ids["Paola"])  # el bloqueo es por persona
    assert at.session_state["persona_id"] == ids["Paola"]


# --- Menú por rol ---------------------------------------------------------------------

def test_colaborador_no_ve_validar_ni_acciones(base):
    at = entrar(_ids(base)["Andrés"])
    assert [t.value for t in at.title] == ["✍️ ¿Qué quieres compartir hoy?"]
    for pagina in (VALIDAR, ACCIONES):
        with pytest.raises(ValueError):
            at.switch_page(pagina)
    at.switch_page(INVENTARIO).run()
    assert not at.exception
    etiquetas = [b.label for b in at.button]
    assert "Guardar saber" not in etiquetas and "Guardar nivel" not in etiquetas


def test_responsable_ve_validar_y_acciones(base):
    at = entrar(_ids(base)["Jorge"])
    at.switch_page(VALIDAR).run()
    assert not at.exception and "Bandeja limpia" in _textos(at)
    at.switch_page(ACCIONES).run()
    assert not at.exception


# --- Aportar --------------------------------------------------------------------------

def test_enviar_aporte_desde_aportar(base):
    ids = _ids(base)
    sab = _saber(base, "SAB-001")
    at = entrar(ids["Andrés"])
    at.button(key="btn_ensene").click().run()

    at.text_area(key="desc_0").input("corto")
    _boton(at, "Enviar aporte").click().run()
    assert "más de detalle" in _textos(at)
    assert repositorio.contar_pendientes(base) == 0

    at.text_area(key="desc_0").input("Le enseñé a Felipe a tramitar el DEX y el certificado de origen.")
    at.selectbox(key="saber_0").set_value(sab["id"])
    _boton(at, "Enviar aporte").click().run()
    assert not at.exception
    assert "quedó **En revisión**" in _textos(at)
    aportes = repositorio.listar_aportes(base, persona_id=ids["Andrés"])
    assert len(aportes) == 1 and aportes[0]["estado"] == "en_revision" and aportes[0]["saber_id"] == sab["id"]
    assert any("En revisión" in e.label for e in at.expander)


# --- Validar y rechazar ------------------------------------------------------------------

def test_validar_desde_validar(base):
    ids = _ids(base)
    sab = _saber(base, "SAB-001")
    aporte = repositorio.registrar_aporte(base, ids["Andrés"], "ensene", "Le enseñé a Felipe el DEX", sab["id"])
    at = entrar(ids["Laura"])
    at.switch_page(VALIDAR).run()
    at.selectbox(key=f"persona_{aporte}").set_value(ids["Felipe"])
    at.run()
    at.selectbox(key=f"nivel_{aporte}").set_value(2)
    at.button(key=f"validar_{aporte}").click().run()
    assert not at.exception
    assert repositorio.obtener_aporte(base, aporte)["estado"] == "validado"
    dom = repositorio.obtener_dominio(base, sab["id"], ids["Felipe"])
    assert dom["nivel"] == 2 and dom["verificado"] == 1
    assert "Felipe quedó con nivel 2 comprobado en SAB-001" in _textos(at)
    assert "Bandeja limpia" in _textos(at)


def test_rechazar_exige_comentario(base):
    ids = _ids(base)
    aporte = repositorio.registrar_aporte(base, ids["Luis"], "solucion", "Destrabé la trilladora con aire",
                                          _saber(base, "SAB-012")["id"])
    at = entrar(ids["Jorge"])
    at.switch_page(VALIDAR).run()
    at.button(key=f"rechazar_{aporte}").click().run()
    assert "Escribe un comentario" in _textos(at)
    assert repositorio.obtener_aporte(base, aporte)["estado"] == "en_revision"

    at.text_area(key=f"coment_{aporte}").input("Falta la foto de la pieza cambiada.")
    at.button(key=f"rechazar_{aporte}").click().run()
    assert not at.exception
    a = repositorio.obtener_aporte(base, aporte)
    assert a["estado"] == "rechazado" and a["comentario_revision"] == "Falta la foto de la pieza cambiada."
    assert "Aporte devuelto a Luis" in _textos(at)


def test_responsable_no_ve_botones_en_su_propio_aporte(base):
    ids = _ids(base)
    aporte = repositorio.registrar_aporte(base, ids["Laura"], "se_hacer", "Negocio el precio con compradores",
                                          _saber(base, "SAB-003")["id"])
    at = entrar(ids["Laura"])
    at.switch_page(VALIDAR).run()
    assert "Este aporte es tuyo" in _textos(at)
    assert f"validar_{aporte}" not in [b.key for b in at.button]


# --- Inventario --------------------------------------------------------------------------

def test_abrir_hoja_de_vida_desde_inventario(base):
    sab = _saber(base, "SAB-003")
    at = entrar(_ids(base)["Laura"])
    at.switch_page(INVENTARIO).run()
    assert not at.exception and len(at.dataframe[0].value) == 12
    at.selectbox(key="abrir_saber").set_value(sab["id"])
    at.run()
    assert not at.exception
    assert at.header[0].value.startswith("SAB-003")
    assert [t.label for t in at.tabs] == ["👥 Quién lo sabe", "📎 Evidencias", "📈 Evolución", "🕒 Línea de tiempo"]
    personas = list(at.dataframe[1].value["Persona"])
    assert personas == ["Laura", "Andrés"]


def test_buscar_en_inventario_por_persona_y_sin_tildes(base):
    at = entrar(_ids(base)["Andrés"])
    at.switch_page(INVENTARIO).run()
    at.text_input(key="buscar_saber").input("paola").run()
    assert set(at.dataframe[0].value["Código"]) == {"SAB-007", "SAB-009", "SAB-011"}
    at.text_input(key="buscar_saber").input("exportacion").run()
    assert set(at.dataframe[0].value["Código"]) == {"SAB-001", "SAB-004"}
    at.text_input(key="buscar_saber").input("zzz").run()
    assert "Ningún saber coincide" in _textos(at)


def test_barra_lateral_cuenta_aportes_y_evidencias_por_validar(base):
    from core import acciones

    ids = _ids(base)
    sab = _saber(base, "SAB-012")
    repositorio.registrar_aporte(base, ids["Luis"], "solucion", "Cambié la correa de la trilladora", sab["id"])
    meta = repositorio.guardar_texto("SAB-012", "Ficha de mantenimiento preventivo")
    acciones.registrar_evidencia_accion(base, ids["Jorge"], sab["id"], meta)
    at = entrar(ids["Laura"])   # Balance: página de función, AppTest sí muestra la barra lateral
    aviso = " ".join(str(w.value) for w in at.sidebar.warning)
    assert "**1** aporte y **1** evidencia de acciones por validar" in aviso
