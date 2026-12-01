"""Pruebas de interfaz de las páginas de Gemini con streamlit.testing.v1.AppTest.

Todas las pruebas usan una carpeta temporal (nunca la carpeta data/ real).
"""
from __future__ import annotations

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import acciones, config, db, evidencias, repositorio
from seed.piloto_cafe import cargar_piloto


@pytest.fixture
def entorno_ui(tmp_path, monkeypatch):
    """Prepara una base piloto temporal y limpia el cache de conexiones de Streamlit."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    st.cache_resource.clear()

    conn = db.conectar()
    cargar_piloto(conn)
    personas = {p["nombre"]: p for p in repositorio.listar_personas(conn)}
    saberes = {s["codigo"]: s for s in repositorio.listar_saberes(conn)}
    yield {"conn": conn, "personas": personas, "saberes": saberes, "tmp": tmp_path}
    conn.close()
    st.cache_resource.clear()


def _configurar_sesion(at: AppTest, persona: dict) -> None:
    at.session_state["persona_id"] = persona["id"]
    at.session_state["nombre"] = persona["nombre"]
    at.session_state["rol"] = persona["rol"]


def _ruta_pagina(nombre: str) -> str:
    return str(config.BASE_DIR / "pages" / nombre)


def test_ayuda_visible_para_colaborador_y_responsable(entorno_ui):
    # Colaborador: ve Ayuda sin jerga académica
    at_col = AppTest.from_file(_ruta_pagina("6_Ayuda.py"), default_timeout=15)
    _configurar_sesion(at_col, entorno_ui["personas"]["Andrés"])
    at_col.run()
    assert not at_col.exception
    assert any("Ayuda" in t.value for t in at_col.title)
    texto_col = " ".join(
        [m.value for m in at_col.markdown]
        + [h.value for h in at_col.header]
        + [s.value for s in at_col.subheader]
        + [str(df.value.to_dict()) for df in at_col.dataframe]
    ).lower()
    assert "capital estructural" not in texto_col
    assert "capital humano" not in texto_col
    assert "icc" not in texto_col

    # Responsable: ve también la sección del modelo teórico y números con coma decimal
    at_resp = AppTest.from_file(_ruta_pagina("6_Ayuda.py"), default_timeout=15)
    _configurar_sesion(at_resp, entorno_ui["personas"]["Laura"])
    at_resp.run()
    assert not at_resp.exception
    texto_resp = " ".join(
        [m.value for m in at_resp.markdown]
        + [h.value for h in at_resp.header]
        + [str(df.value.to_dict()) for df in at_resp.dataframe]
    )
    assert "Capital estructural" in texto_resp
    assert "3,42" in texto_resp
    assert "3.42" not in texto_resp


def test_balance_renderiza_metricas_y_componentes(entorno_ui):
    def _vista_balance():
        from core import auth
        from ui.balance import mostrar_balance

        mostrar_balance(auth.conexion())

    at = AppTest.from_function(_vista_balance, default_timeout=15)
    _configurar_sesion(at, entorno_ui["personas"]["Laura"])
    at.run()

    assert not at.exception
    assert len(at.metric) >= 4
    etiquetas = [m.label for m in at.metric]
    assert "Conocimiento respaldado" in etiquetas
    assert "Dependencias críticas" in etiquetas
    assert "Capital en riesgo total" in etiquetas
    assert "Ahorro comprobado" in etiquetas
    assert "Relevos completados" in etiquetas
    assert "Riesgo eliminado" in etiquetas


def test_colaborador_no_puede_entrar_a_acciones_ni_reporte(entorno_ui):
    andres = entorno_ui["personas"]["Andrés"]

    for archivo in ("4_Acciones.py", "5_Reporte_y_configuracion.py"):
        at = AppTest.from_file(_ruta_pagina(archivo), default_timeout=15)
        _configurar_sesion(at, andres)
        at.run()
        assert not at.exception
        assert len(at.error) >= 1
        assert "responsable" in at.error[0].value.lower()


def test_reporte_genera_pdf_y_zip_en_interfaz(entorno_ui):
    laura = entorno_ui["personas"]["Laura"]
    at = AppTest.from_file(_ruta_pagina("5_Reporte_y_configuracion.py"), default_timeout=20)
    _configurar_sesion(at, laura)
    at.run()
    assert not at.exception

    # Pulsa "Generar PDF"
    btn_pdf = next(b for b in at.button if b.label == "Generar PDF")
    btn_pdf.click().run()
    assert not at.exception
    assert "ultimo_pdf_sigci" in at.session_state
    assert at.session_state["ultimo_pdf_sigci"].startswith(b"%PDF-")

    # Pulsa "Preparar copia de seguridad (.zip)"
    btn_zip = next(b for b in at.button if "copia de seguridad" in b.label.lower())
    btn_zip.click().run()
    assert not at.exception
    assert "ultimo_zip_sigci" in at.session_state
    assert len(at.session_state["ultimo_zip_sigci"]) > 0


def test_acciones_crear_y_cerrar_en_interfaz(entorno_ui):
    laura = entorno_ui["personas"]["Laura"]
    conn = entorno_ui["conn"]
    sab004 = entorno_ui["saberes"]["SAB-004"]

    # 1. Crear acción desde el formulario de la página 4
    at = AppTest.from_file(_ruta_pagina("4_Acciones.py"), default_timeout=15)
    _configurar_sesion(at, laura)
    at.run()
    assert not at.exception

    at.text_area[0].set_value("Estandarizar ficha de calibración de tostadora")
    at.text_input[0].set_value("Lotes reprocesados al mes")
    at.text_input[1].set_value("lotes")
    at.number_input[0].set_value(6.0)
    at.number_input[1].set_value(180_000.0)

    btn_crear = next(b for b in at.button if "Crear acción" in b.label)
    btn_crear.click().run()
    assert not at.exception

    lista = acciones.listar_acciones(conn)
    assert len(lista) == 1
    ac_id = lista[0]["id"]
    assert lista[0]["estado"] == "pendiente"

    # Adjunta una evidencia de soporte real a la acción (AppTest no tiene setter para file_uploader)
    import io
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (24, 24), color=(0, 128, 128)).save(buf, format="PNG")

    class _F:
        name = "ficha.png"

        def getvalue(self):
            return buf.getvalue()

    meta = evidencias.procesar_archivo(_F(), sab004["codigo"])
    ev_id = acciones.registrar_evidencia_accion(conn, laura["id"], sab004["id"], meta)
    with conn:
        conn.execute("UPDATE accion_mejora SET evidencia_id = ? WHERE id = ?", (ev_id, ac_id))

    # 2. Cambia estado a 'cerrada' y cierra la acción desde la interfaz
    at2 = AppTest.from_file(_ruta_pagina("4_Acciones.py"), default_timeout=15)
    _configurar_sesion(at2, laura)
    at2.run()
    assert not at2.exception

    sel_estado = at2.selectbox(key=f"estado_ac_{ac_id}")
    sel_estado.select("cerrada").run()
    assert not at2.exception

    num_despues = at2.number_input(key=f"despues_ac_{ac_id}")
    num_despues.set_value(2.0).run()

    btn_cerrar = at2.button(key=f"cerrar_ac_{ac_id}")
    btn_cerrar.click().run()
    assert not at2.exception

    ac_final = acciones.obtener_accion(conn, ac_id)
    assert ac_final["estado"] == "cerrada"
    assert ac_final["valor_despues"] == pytest.approx(2.0)


def test_asistente_y_paginas_relevo_sin_errores(entorno_ui, monkeypatch):
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    andres = entorno_ui["personas"]["Andrés"]
    laura = entorno_ui["personas"]["Laura"]

    # Asistente abre para colaborador sin errores
    at_asist = AppTest.from_file(_ruta_pagina("3_Asistente.py"), default_timeout=15)
    _configurar_sesion(at_asist, andres)
    at_asist.run()
    assert not at_asist.exception

    # Página 8 (Reporte y configuración Relevo): bloqueada para colaborador, abre para responsable
    at_rep_col = AppTest.from_file(_ruta_pagina("8_Reporte_y_configuracion.py"), default_timeout=15)
    _configurar_sesion(at_rep_col, andres)
    at_rep_col.run()
    assert not at_rep_col.exception
    assert len(at_rep_col.error) >= 1

    at_rep = AppTest.from_file(_ruta_pagina("8_Reporte_y_configuracion.py"), default_timeout=20)
    _configurar_sesion(at_rep, laura)
    at_rep.run()
    assert not at_rep.exception

    # Página 9 (Ayuda Relevo): sin jerga académica para colaborador, con SECI para responsable
    at_ay_col = AppTest.from_file(_ruta_pagina("9_Ayuda.py"), default_timeout=15)
    _configurar_sesion(at_ay_col, andres)
    at_ay_col.run()
    assert not at_ay_col.exception
    txt_col = " ".join(
        [m.value for m in at_ay_col.markdown]
        + [h.value for h in at_ay_col.header]
        + [str(df.value.to_dict()) for df in at_ay_col.dataframe]
    ).lower()
    assert "capital estructural" not in txt_col
    assert "seci" not in txt_col

    at_ay_resp = AppTest.from_file(_ruta_pagina("9_Ayuda.py"), default_timeout=15)
    _configurar_sesion(at_ay_resp, laura)
    at_ay_resp.run()
    assert not at_ay_resp.exception
    txt_resp = " ".join(
        [m.value for m in at_ay_resp.markdown]
        + [h.value for h in at_ay_resp.header]
        + [str(df.value.to_dict()) for df in at_ay_resp.dataframe]
    )
    assert "SECI" in txt_resp
    assert "3,42" in txt_resp
