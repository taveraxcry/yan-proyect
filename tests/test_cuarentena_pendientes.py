"""Gobernanza del conocimiento: cuarentena de procesos nuevos y bandeja 🔔 Pendientes (contador en vivo)."""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import bitacora, config, conversacion, db, especialistas, ia, relevo, repositorio
from seed.escenario_demo import cargar_escenario

RAIZ = Path(__file__).resolve().parent.parent
APP = str(RAIZ / "app.py")
PENDIENTES = str(RAIZ / "pages" / "13_Pendientes.py")
TEXTO_CAMILA = ("Primero radico la declaración juramentada de origen en la DIAN, verifico el criterio de origen del "
                "TLC y luego emito el certificado de origen preferencial antes del embarque.")
PREGUNTA_CAMILA = "¿Cómo saco un certificado de origen ante la DIAN?"


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    c = db.conectar()
    cargar_escenario(c)
    yield c
    c.close()
    st.cache_resource.clear()


def _esp(conn, nombre: str) -> dict:
    return next(e for e in especialistas.listar_especialistas(conn) if e["nombre"] == nombre)


@pytest.fixture
def nuevo(conn):
    """Especialista de prueba (fuera de los 6) con un saber propio y SIN procedimientos aprobados: así la prueba
    no depende de cuántos procedimientos traiga la demo."""
    laura = especialistas.obtener_responsable_panel(conn)
    pid = repositorio.crear_persona(conn, laura["id"], {
        "nombre": "Camila Prueba", "cargo": "Analista de origen", "area": "Origen y TLC", "rol": "colaborador",
        "pin": "1234", "autoriza_datos": True})
    sid = repositorio.crear_saber(conn, laura["id"], {
        "codigo": "SAB-901", "nombre": "Emitir certificado de origen preferencial", "area": "Origen y TLC",
        "componente": "estructural", "criticidad": 5, "horas_aprendizaje": 80, "dias_parada": 6})
    repositorio.asignar_dominio(conn, laura["id"], sid, pid, 4)
    return {"id": pid, "nombre": "Camila Prueba", "saber_id": sid}


def _laura(conn) -> dict:
    return especialistas.obtener_responsable_panel(conn)


def test_proceso_documentado_entra_en_cuarentena_y_la_ia_no_lo_cita(conn, nuevo):
    camila = nuevo
    antes = relevo.contar_bandeja(conn)
    res = conversacion.documentar_proceso_en_vivo(conn, autor_id=camila["id"], texto=TEXTO_CAMILA,
                                                  saber_id=camila["saber_id"])

    proc = repositorio.obtener_procedimiento(conn, res["proc_id"])
    assert proc["estado"] == config.ESTADO_CUARENTENA            # pendiente de validación, nunca aprobado directo
    assert res["estado"] == "pendiente_validacion" and res["validado"] is False
    assert res["proc_id"] not in {p["id"] for p in repositorio.procedimientos_validados(conn)}
    assert relevo.contar_bandeja(conn)["cuarentena"] == antes["cuarentena"] + 1

    # El chat de Camila no lo usa: responde con la guía general y suma la pregunta como vacío
    r = conversacion.conversar_con_especialista(conn, camila["id"], camila["id"], PREGUNTA_CAMILA)
    assert "📌 Procedimiento interno" not in r["texto"]
    assert "Guía general de referencia" in r["texto"]
    assert relevo.contar_bandeja(conn)["vacios"] == antes["vacios"] + 1


def test_la_ia_ignora_procedimientos_en_cuarentena_aunque_se_los_pasen():
    esp = {"id": 7, "nombre": "Camila Restrepo", "guia_referencia": "Guía de referencia de origen."}
    en_cuarentena = [{"id": 1, "saber": "Certificado de origen", "autor": "Camila Restrepo", "autor_id": 7,
                      "estado": config.ESTADO_CUARENTENA,
                      "contenido_md": "Radico la declaración juramentada de origen y emito el certificado de origen."}]
    r = ia.responder_como_especialista(PREGUNTA_CAMILA, esp, en_cuarentena)
    assert r["uso_interno"] is False and "📌" not in r["respuesta"]
    aprobado = [{**en_cuarentena[0], "estado": config.ESTADO_OFICIAL}]
    assert ia.responder_como_especialista(PREGUNTA_CAMILA, esp, aprobado)["uso_interno"] is True


def test_al_aprobar_pasa_a_respaldo_oficial_y_baja_el_contador(conn, nuevo):
    camila = nuevo
    res = conversacion.documentar_proceso_en_vivo(conn, autor_id=camila["id"], texto=TEXTO_CAMILA,
                                                  saber_id=camila["saber_id"])
    conversacion.conversar_con_especialista(conn, camila["id"], camila["id"], PREGUNTA_CAMILA)   # vacío abierto
    antes = relevo.contar_bandeja(conn)

    cambio = relevo.aprobar_desde_pendientes(conn, _laura(conn)["id"], res["proc_id"])
    assert repositorio.obtener_procedimiento(conn, res["proc_id"])["estado"] == config.ESTADO_OFICIAL
    assert res["proc_id"] in {p["id"] for p in repositorio.procedimientos_validados(conn)}
    assert cambio["despues"]["capital_riesgo_total"] < cambio["antes"]["capital_riesgo_total"]
    despues = relevo.contar_bandeja(conn)
    assert despues["cuarentena"] == antes["cuarentena"] - 1
    assert despues["vacios"] < antes["vacios"]                    # las dudas de ese proceso quedan atendidas
    assert despues["total"] < antes["total"]

    # Ya es respaldo oficial en el chat de Camila
    r = conversacion.conversar_con_especialista(conn, camila["id"], camila["id"], PREGUNTA_CAMILA)
    assert "📌 Procedimiento interno documentado por Camila Prueba." in r["texto"]


def test_al_rechazar_nunca_llega_al_chat_y_queda_en_la_bitacora(conn):
    camila = _esp(conn, "Camila Restrepo")
    res = conversacion.documentar_proceso_en_vivo(conn, autor_id=camila["id"], texto=TEXTO_CAMILA)
    antes = relevo.contar_bandeja(conn)["cuarentena"]
    relevo.rechazar_desde_pendientes(conn, _laura(conn)["id"], res["proc_id"], "Falta el criterio de origen exacto.")
    assert repositorio.obtener_procedimiento(conn, res["proc_id"])["estado"] == "borrador"
    assert res["proc_id"] not in {p["id"] for p in repositorio.procedimientos_validados(conn)}
    assert relevo.contar_bandeja(conn)["cuarentena"] == antes - 1
    assert any(e["accion"] == "rechazar" for e in bitacora.listar(conn, "procedimiento", res["proc_id"]))


def test_nadie_aprueba_lo_propio(conn):
    laura = _laura(conn)
    saber = repositorio.listar_saberes(conn)[0]
    proc_id = relevo.crear_procedimiento_libre(conn, laura["id"], saber["id"], TEXTO_CAMILA)
    relevo.aprobar_procedimiento(conn, laura["id"], proc_id)
    assert relevo.responsable_para_validar(conn, laura["id"]) is None   # la única responsable es la autora
    with pytest.raises(repositorio.ErrorSIGCI):
        relevo.aprobar_desde_pendientes(conn, laura["id"], proc_id)


def _como_laura(at: AppTest, conn) -> AppTest:
    """La bandeja es por persona: los procesos en cuarentena los ve y los aprueba un responsable."""
    laura = _laura(conn)
    for clave, valor in (("persona_id", laura["id"]), ("nombre", laura["nombre"]), ("rol", "responsable"),
                         ("usuario_chat_id", laura["id"])):
        at.session_state[clave] = valor
    return at


def _boton_pendientes(at: AppTest) -> str:
    return at.sidebar.button(key="btn_pendientes").label


def test_contador_y_bandeja_en_vivo_sin_errores(conn):
    camila = _esp(conn, "Camila Restrepo")
    res = conversacion.documentar_proceso_en_vivo(conn, autor_id=camila["id"], texto=TEXTO_CAMILA)
    total = relevo.contar_bandeja(conn, _laura(conn)["id"])["total"]

    at = _como_laura(AppTest.from_file(APP, default_timeout=90), conn).run()
    assert not at.exception
    assert _boton_pendientes(at) == f"🔔 Pendientes ({total})"

    # La bandeja: los dos bloques, la nota Beta y ✅ Aprobar sin errores
    at = _como_laura(AppTest.from_file(PENDIENTES, default_timeout=90), conn).run()
    assert not at.exception
    sub = " ".join(s.value for s in at.subheader)
    assert "cuarentena" in sub and "sin respaldo" in sub
    assert any("Fase Beta" in c.value for c in at.caption)
    at.button(key=f"pend_aprobar_{res['proc_id']}").click().run()
    assert not at.exception and not at.error
    assert any("quedó aprobado" in s.value for s in at.success)
    assert repositorio.obtener_procedimiento(conn, res["proc_id"])["estado"] == config.ESTADO_OFICIAL

    nuevo_total = relevo.contar_bandeja(conn, _laura(conn)["id"])["total"]
    assert nuevo_total < total
    at = _como_laura(AppTest.from_file(APP, default_timeout=90), conn).run()
    assert _boton_pendientes(at) == f"🔔 Pendientes ({nuevo_total})"


def test_rechazar_y_documentar_desde_la_bandeja(conn):
    camila = _esp(conn, "Camila Restrepo")
    res = conversacion.documentar_proceso_en_vivo(conn, autor_id=camila["id"], texto=TEXTO_CAMILA)
    at = _como_laura(AppTest.from_file(PENDIENTES, default_timeout=90), conn).run()
    at.text_input(key=f"pend_motivo_{res['proc_id']}").input("Le falta el criterio de origen.")
    at.button(key=f"pend_rechazar_{res['proc_id']}").click().run()
    assert not at.exception and not at.error
    assert repositorio.obtener_procedimiento(conn, res["proc_id"])["estado"] == "borrador"

    vacio = repositorio.lagunas_abiertas(conn)[-1]
    at = _como_laura(AppTest.from_file(PENDIENTES, default_timeout=90), conn).run()
    at.button(key=f"pend_documentar_{vacio['id']}").click().run()
    assert not at.exception
    assert at.session_state["modo_documentar"] is True
    assert at.session_state["doc_saber_id"] == (vacio["saber_id"] or 0)

    # El modo Documentar abre con lo preelegido y sin errores
    at = AppTest.from_file(APP, default_timeout=90)
    at.session_state["modo_documentar"] = True
    at.session_state["doc_saber_id"] = vacio["saber_id"] or 0
    at.session_state["doc_autor_id"] = camila["id"]
    at.run()
    assert not at.exception
    assert at.selectbox(key="doc_autor_id").value == camila["id"]
