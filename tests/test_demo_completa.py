"""Demo en vivo de Relevo con distintas plantillas, recorrida con AppTest SIN internet.

Para cada plantilla (sección "demo" del JSON): el mentor tiene su café con las respuestas de la plantilla →
procedimiento → lo aprueba → un responsable lo valida y confirma los pasos del proceso que cubre (sube la
cobertura del proceso) → el aprendiz le pregunta al Asistente (responde citando al mentor) → aprueba el
simulacro → el mentor confirma → baja el capital en riesgo, bono y título de Mentor, todo en la bitácora.

Nota: AppTest no muestra la barra lateral en las páginas de pages/; cada persona entra en una sesión
nueva (equivale a otra persona entrando desde su navegador).
"""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, bitacora, calculos, config, db, procesos, relevo, repositorio
from seed.escenario_demo import cargar_escenario

APP = str(Path(__file__).resolve().parent.parent / "app.py")
PLANTILLAS_DEMO = ["cafe_exportadora", "salud_consultorio"]


@pytest.fixture
def entorno(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    auth.limpiar_fallos()
    conn = db.conectar()
    yield conn
    conn.close()
    st.cache_resource.clear()


def _entrar(conn, nombre: str) -> AppTest:
    persona = next(p for p in repositorio.listar_personas(conn) if p["nombre"] == nombre)
    at = AppTest.from_file(APP, default_timeout=90).run()
    at.selectbox(key="entrar_persona").set_value(persona["id"])
    at.text_input(key="entrar_pin").input("1234")
    next(b for b in at.button if b.label == "Entrar").click().run()
    at.run()  # sincroniza la página tras el cambio de navegación
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["nombre"] == nombre
    return at


def _tarjetas(at: AppTest) -> dict[str, tuple[str, str]]:
    return {m.label: (m.value, m.delta) for m in at.metric}


def _textos(at: AppTest) -> str:
    return " | ".join(str(e.value) for e in (*at.error, *at.warning, *at.success, *at.info, *at.markdown))


@pytest.mark.parametrize("plantilla_id", PLANTILLAS_DEMO)
def test_demo_en_vivo_de_relevo(entorno, plantilla_id):
    conn = entorno
    assert cargar_escenario(conn, plantilla_id)
    demo = procesos.cargar_plantilla(plantilla_id)["demo"]
    mentor, aprendiz = demo["relevo_en_vivo"]["mentor"], demo["relevo_en_vivo"]["aprendiz"]
    ids = {p["nombre"]: p["id"] for p in repositorio.listar_personas(conn)}
    rid = repositorio.listar_relevos(conn, estado="cafe")[0]["id"]
    r = repositorio.obtener_relevo(conn, rid)
    responsable = next(p["nombre"] for p in repositorio.listar_personas(conn)
                       if p["rol"] == "responsable" and p["id"] not in (r["mentor_id"], r["aprendiz_id"]))
    procesos_del_saber = {a["proceso_id"] for a in repositorio.actividades_de_saber(conn, r["saber_id"])}
    cobertura_inicial = {p: calculos.cobertura_proceso(conn, p)["porcentaje_documentado"] for p in procesos_del_saber}
    balance_inicial = calculos.indicadores_empresa(conn)
    bitacora_inicial = conn.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0]

    # 0. El responsable ve el Balance del escenario.
    at = _entrar(conn, responsable)
    assert [t.value for t in at.title] == ["📊 Balance"]
    assert _tarjetas(at)["Capital en riesgo total"][0] == calculos.formato_pesos(balance_inicial["capital_riesgo_total"])

    # 1. Mentor: café con las respuestas de la plantilla → procedimiento → lo aprueba.
    at = _entrar(conn, mentor)
    assert [t.value for t in at.title] == ["🤝 Mis relevos"]
    at.button(key=f"continuar_{rid}_1").click().run()
    at.button(key="empezar_cafe").click().run()
    for respuesta in demo["cafe_respuestas"]:
        at.chat_input(key="cafe_chat").set_value(respuesta).run()
        assert not at.exception
    preguntas_ia = [m["texto"] for m in repositorio.listar_mensajes(conn, repositorio.entrevista_de_relevo(conn, rid)["id"])
                    if m["autor"] == "ia"]
    assert any(demo["laguna"] in (t or "") for t in preguntas_ia)        # la IA trajo la laguna al café
    at.button(key="terminar_cafe").click().run()
    proc = repositorio.ultimo_procedimiento(conn, rid)
    assert proc["estado"] == "borrador" and proc["autor_nombre"] == mentor
    at.button(key=f"aprobar_proc_{proc['id']}").click().run()

    # 2. El responsable valida y confirma los pasos que cubre → sube la cobertura del proceso.
    at = _entrar(conn, responsable)
    at.switch_page("pages/6_Validar.py").run()
    at.button(key=f"validar_proc_{proc['id']}").click().run()
    assert not at.exception
    capital_validado = calculos.indicadores_empresa(conn)["capital_riesgo_total"]
    assert capital_validado < balance_inicial["capital_riesgo_total"]
    assert calculos.indicadores_relevo(conn)["lagunas_abiertas"] == 0
    assert repositorio.listar_coberturas(conn, procedimiento_id=proc["id"], confirmada=False)
    at.button(key=f"confirmar_cob_{proc['id']}").click().run()
    assert not at.exception
    subieron = [p for p in procesos_del_saber
                if calculos.cobertura_proceso(conn, p)["porcentaje_documentado"] > cobertura_inicial[p]]
    assert subieron, "al validar el procedimiento debe subir la cobertura del proceso"

    # 3. Aprendiz: le pregunta al Asistente y la respuesta cita al mentor.
    at = _entrar(conn, aprendiz)
    at.switch_page("pages/3_Asistente.py").run()
    saber = repositorio.obtener_saber(conn, r["saber_id"])
    at.chat_input[0].set_value(f"¿Cuáles son los pasos para {saber['nombre'].lower()}?").run()
    assert not at.exception
    consulta = repositorio.listar_consultas(conn, ids[aprendiz])[0]
    assert consulta["es_laguna"] == 0 and mentor in consulta["fuentes_json"]

    # 4. Aprendiz: aprueba el simulacro.
    at.switch_page("pages/4_Simulacro.py").run()
    at.button(key=f"pedir_sim_{rid}").click().run()
    sim = repositorio.listar_simulacros(conn, rid)[0]
    for i, p in enumerate(sim["preguntas"]):
        at.radio(key=f"sim_{sim['id']}_{i}").set_value(p["correcta"])
    next(b for b in at.button if b.label == "Enviar respuestas").click().run()
    assert "Aprobaste el simulacro" in _textos(at)

    # 5. Mentor: confirma que lo vio hacer la tarea → celebración con riesgo eliminado y bono.
    inicial = relevo.capital_riesgo_inicial(conn, rid)
    at = _entrar(conn, mentor)
    at.switch_page("pages/4_Simulacro.py").run()
    at.button(key=f"confirmar_{rid}").click().run()
    assert not at.exception
    final = relevo.capital_riesgo_saber(conn, r["saber_id"])
    reduccion = inicial - final
    t = _tarjetas(at)
    assert t["Riesgo eliminado"][0] == calculos.formato_pesos(reduccion)
    assert t[f"Bono para {mentor}"][0] == calculos.formato_pesos(reduccion * 0.05)

    # 6. Verificación: baja el capital en riesgo, bono pendiente, título, pasos probados y bitácora.
    balance_final = calculos.indicadores_empresa(conn)
    assert balance_final["capital_riesgo_total"] < capital_validado
    assert balance_final["icc_verificado"] > balance_inicial["icc_verificado"]
    ind = calculos.indicadores_relevo(conn)
    assert ind["relevos_completados"] == 2 and ind["bonos_pendientes_cop"] == pytest.approx(reduccion * 0.05)
    logros = repositorio.logros_persona(conn, ids[mentor])
    assert len(logros["titulos"]) == 1 and logros["personas_formadas"] == [aprendiz]
    niveles = calculos.niveles_actividades(conn)
    confirmadas = {c["actividad_id"] for c in repositorio.listar_coberturas(conn, procedimiento_id=proc["id"], confirmada=True)}
    assert confirmadas and all(niveles[a] == "probado" for a in confirmadas)
    nuevas = bitacora.listar(conn)[: conn.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0] - bitacora_inicial]
    registrado = {(e["accion"], e["entidad"]) for e in nuevas}
    for esperado in [("crear", "entrevista"), ("crear", "procedimiento"), ("validar", "procedimiento"),
                     ("crear", "cobertura"), ("validar", "cobertura"), ("crear", "consulta"), ("crear", "simulacro"),
                     ("validar", "simulacro"), ("validar", "dominio"), ("crear", "reconocimiento")]:
        assert esperado in registrado, esperado
