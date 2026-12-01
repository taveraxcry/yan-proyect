"""Pruebas de producción (Streamlit Cloud): una data/sigci.db vieja de Café Altura que quedó en el servidor,
una conexión cacheada sin la migración más reciente y el renderizado completo de app.py, el Panel y el Mapa."""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, config, db, especialistas, repositorio
from core.especialistas import PERFILES_ESPECIALISTAS
from seed.escenario_demo import base_demo_obsoleta, cargar_escenario
from seed.piloto_cafe import cargar_piloto

RAIZ = Path(__file__).resolve().parent.parent
APP = str(RAIZ / "app.py")
PANEL = str(RAIZ / "pages" / "0_Panel.py")
MAPA = str(RAIZ / "pages" / "12_Mapa_conocimiento.py")
NOMBRES_CAFE = {"Camilo", "Luis", "Marcela"}


@pytest.fixture
def carpeta(tmp_path, monkeypatch):
    """data/ temporal, sin internet y con la caché de la conexión limpia."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    yield tmp_path
    st.cache_resource.clear()


def _base_cafe_vieja() -> None:
    """Deja en data/ la base vieja de Café Altura, con la tabla consulta sin la columna especialista_id
    (como la creó una versión anterior de la app)."""
    conn = db.conectar()
    cargar_piloto(conn)
    conn.execute("ALTER TABLE consulta DROP COLUMN especialista_id")
    conn.commit()
    conn.close()


def _sin_errores(at: AppTest) -> None:
    assert not at.exception, [e.value for e in at.exception]
    assert not any("Algo salió mal" in str(e.value) for e in at.error), [e.value for e in at.error]


def test_base_vieja_de_cafe_altura_se_recrea_con_los_6_especialistas(carpeta, monkeypatch):
    monkeypatch.setattr(config, "REGENERAR_DEMO_OBSOLETA", True)
    _base_cafe_vieja()
    at = AppTest.from_file(APP, default_timeout=90).run()
    _sin_errores(at)
    etiquetas = " ".join(b.label for b in at.sidebar.button)
    for nombre in PERFILES_ESPECIALISTAS:
        assert nombre in etiquetas
    assert not any(f"**{n}**" in etiquetas for n in NOMBRES_CAFE)

    conn = db.conectar()
    assert repositorio.obtener_empresa(conn)["nombre"] == "Exportadora Andina S.A.S."
    assert len(repositorio.listar_consultas_detalladas(conn)) == 8
    assert db.esquema_al_dia(conn)
    conn.close()


def test_mapa_abre_sobre_base_vieja_aunque_no_se_regenere(carpeta):
    """Con la regeneración apagada, la página igual migra la base antes de consultar (causa del error en
    producción: «no such column: c.especialista_id»)."""
    _base_cafe_vieja()
    at = AppTest.from_file(MAPA, default_timeout=90).run()
    _sin_errores(at)
    assert [t.value for t in at.title] == ["🕸️ Mapa de Conocimiento"]


def test_conexion_cacheada_sin_migrar_se_descarta(carpeta):
    conn = auth.conexion()
    conn.execute("ALTER TABLE consulta DROP COLUMN especialista_id")
    conn.commit()
    assert not db.esquema_al_dia(conn)
    nueva = auth.conexion()
    assert db.esquema_al_dia(nueva)
    assert repositorio.listar_consultas_detalladas(nueva)


def test_empresa_real_configurada_nunca_se_borra(carpeta):
    conn = db.conectar()
    cargar_piloto(conn)
    assert base_demo_obsoleta(conn)                       # demo vieja: sí se regenera
    conn.execute("UPDATE empresa SET nombre = 'Mi Pyme Real S.A.S.'")   # como si el usuario la renombrara
    conn.commit()
    assert not base_demo_obsoleta(conn)                   # empresa propia: nunca se toca
    conn.close()


def test_demo_vigente_no_se_regenera(carpeta):
    conn = db.conectar()
    cargar_escenario(conn)
    assert not base_demo_obsoleta(conn)
    conn.close()


def test_app_panel_y_mapa_renderizan_con_la_demo_vigente(carpeta, monkeypatch):
    monkeypatch.setattr(config, "REGENERAR_DEMO_OBSOLETA", True)
    at = AppTest.from_file(APP, default_timeout=90).run()     # base vacía: carga Exportadora Andina
    _sin_errores(at)
    assert any("relevo-header" in str(m.value) for m in at.markdown)

    at = AppTest.from_file(MAPA, default_timeout=90).run()
    _sin_errores(at)
    assert len(at.metric) == 4 and len(at.dataframe) == 1

    conn = auth.conexion()
    responsable = especialistas.obtener_responsable_panel(conn)
    for pestana in ("📊 Balance", "🕸️ Mapa de Conocimiento", "🔁 Relevos", "🗺️ Procesos", "📚 Inventario",
                    "📄 Reporte y configuración", "⚙️ Configurar empresa"):
        at = AppTest.from_file(PANEL, default_timeout=90)
        at.session_state["persona_id"] = responsable["id"]
        at.session_state["nombre"] = responsable["nombre"]
        at.session_state["rol"] = "responsable"
        at.session_state["panel_pestana"] = pestana
        at.run()
        _sin_errores(at)
        assert at.title, pestana


def test_clic_en_un_contacto_cambia_el_especialista_activo(carpeta):
    at = AppTest.from_file(APP, default_timeout=90).run()
    conn = auth.conexion()
    sofia = next(e for e in especialistas.listar_especialistas(conn) if e["nombre"] == "Sofía Mendoza")
    at.sidebar.button(key=f"contacto_{sofia['id']}").click().run()
    _sin_errores(at)
    assert at.session_state["contacto_activo_id"] == sofia["id"]
    assert any("Sofía Mendoza" in str(m.value) for m in at.markdown if "relevo-header" in str(m.value))

    at = AppTest.from_file(APP, default_timeout=90).run()   # AppTest no redibuja la barra tras switch_page
    at.sidebar.button(key="btn_documentar_proceso").click().run()
    _sin_errores(at)
    assert at.session_state["modo_documentar"] is True
    assert at.text_area(key="doc_texto") is not None


def test_terminar_configuracion_abre_la_pestana_procesos_del_panel(carpeta):
    """Antes saltaba a pages/10_Procesos.py, que no está en la navegación: en producción lanzaba error."""
    conn = auth.conexion()
    responsable = especialistas.obtener_responsable_panel(conn)
    at = AppTest.from_file(PANEL, default_timeout=90)
    at.session_state["persona_id"] = responsable["id"]
    at.session_state["nombre"] = responsable["nombre"]
    at.session_state["rol"] = "responsable"
    at.session_state["panel_pestana"] = "⚙️ Configurar empresa"
    at.session_state["cfg_paso"] = 4
    at.run()
    _sin_errores(at)
    at.button(key="cfg_terminar").click().run()
    _sin_errores(at)
    assert [t.value for t in at.title] == ["🗺️ Procesos"]


def test_grafo_tolera_consultas_sin_especialista_ni_saber(carpeta):
    from ui.mapa_conocimiento import construir_grafo_conocimiento

    conn = auth.conexion()
    persona = repositorio.listar_personas(conn)[0]
    repositorio.registrar_consulta(conn, persona["id"], "Pregunta suelta", None, None, False, None)
    _, resumen = construir_grafo_conocimiento(conn)
    assert resumen["consultas_total"] == 9
