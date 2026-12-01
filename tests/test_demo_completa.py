"""Demo en vivo de Relevo SOLO CON EL CHAT, con distintas plantillas y SIN internet (AppTest).

Para cada plantilla (sección "demo" del JSON):
1. El mentor entra: el chat le propone el café → [Dale] → responde con las respuestas de la plantilla →
   [Ya terminé, arma el procedimiento] → [Quedó bien].
2. Un responsable entra: el chat le pide aprobar → [Aprobar] → confirma los pasos de proceso
   ([Sí, lo explica]) → sube la cobertura del proceso.
3. El aprendiz entra: pregunta por los pasos del saber (la respuesta cita al mentor) → [Seguir] →
   [Leer] → [Dale] → responde las 5 preguntas con botones → aprueba.
4. El mentor entra: «¿Viste a … hacer la tarea?» → [Sí] → celebración con el bono.
5. El responsable abre el Panel: el Balance muestra el capital en riesgo más bajo.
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
    assert [t.value for t in at.title] == [f"🤝 {config.NOMBRE_APP}"]     # todos llegan al chat
    return at


def _ultimo_bot(at: AppTest) -> str:
    return str([m for m in at.chat_message if m.avatar == "🤝"][-1].children[0].value)


def _pulsar(at: AppTest, etiqueta: str) -> None:
    boton = next((b for b in at.button if b.label == etiqueta), None)
    assert boton is not None, f"No está el botón «{etiqueta}». Botones: {[b.label for b in at.button]}"
    boton.click().run()
    assert not at.exception, [e.value for e in at.exception]


def _escribir(at: AppTest, texto: str) -> None:
    at.chat_input(key="chat").set_value(texto).run()
    assert not at.exception, [e.value for e in at.exception]


@pytest.mark.parametrize("plantilla_id", PLANTILLAS_DEMO)
def test_demo_en_vivo_solo_con_el_chat(entorno, plantilla_id):
    conn = entorno
    assert cargar_escenario(conn, plantilla_id)
    demo = procesos.cargar_plantilla(plantilla_id)["demo"]
    mentor, aprendiz = demo["relevo_en_vivo"]["mentor"], demo["relevo_en_vivo"]["aprendiz"]
    rid = repositorio.listar_relevos(conn, estado="cafe")[0]["id"]
    r = repositorio.obtener_relevo(conn, rid)
    responsable = next(p["nombre"] for p in repositorio.listar_personas(conn)
                       if p["rol"] == "responsable" and p["id"] not in (r["mentor_id"], r["aprendiz_id"]))
    procesos_del_saber = {a["proceso_id"] for a in repositorio.actividades_de_saber(conn, r["saber_id"])}
    cobertura_inicial = {p: calculos.cobertura_proceso(conn, p)["porcentaje_documentado"] for p in procesos_del_saber}
    capital_inicial = calculos.indicadores_empresa(conn)["capital_riesgo_total"]
    bitacora_inicial = conn.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0]

    # 1. Mentor: el chat le propone el café.
    at = _entrar(conn, mentor)
    assert "¿Me regalas 5 minutos" in _ultimo_bot(at)
    _pulsar(at, "Dale")
    for respuesta in demo["cafe_respuestas"]:
        _escribir(at, respuesta)
    _pulsar(at, "Ya terminé, arma el procedimiento")
    assert "Esto es lo que entendí" in _ultimo_bot(at)
    _pulsar(at, "Quedó bien")
    proc = repositorio.ultimo_procedimiento(conn, rid)
    assert proc["estado"] == "aprobado_autor" and proc["autor_nombre"] == mentor

    # 2. Responsable: el chat le pide aprobar; aprueba y confirma los pasos de proceso.
    at = _entrar(conn, responsable)
    assert f"{mentor} documentó" in _ultimo_bot(at)
    _pulsar(at, "Aprobar")
    assert repositorio.obtener_procedimiento(conn, proc["id"])["estado"] == "validado"
    while any(b.label == "Sí, lo explica" for b in at.button):
        _pulsar(at, "Sí, lo explica")
    assert "Ya no tienes nada pendiente por aprobar" in " ".join(
        str(m.children[0].value) for m in at.chat_message if m.avatar == "🤝")
    assert any(calculos.cobertura_proceso(conn, p)["porcentaje_documentado"] > cobertura_inicial[p]
               for p in procesos_del_saber), "al validar el procedimiento debe subir la cobertura del proceso"
    assert calculos.indicadores_relevo(conn)["lagunas_abiertas"] == 0

    # 3. Aprendiz: pregunta (la respuesta cita al mentor), lee y hace la prueba.
    at = _entrar(conn, aprendiz)
    assert "¿Lo leemos?" in _ultimo_bot(at)
    saber = repositorio.obtener_saber(conn, r["saber_id"])
    _escribir(at, f"¿Cuáles son los pasos para {saber['nombre'].lower()}?")
    textos_bot = " ".join(str(m.children[0].value) for m in at.chat_message if m.avatar == "🤝")
    assert f"Esto lo explicó {mentor}" in textos_bot
    _pulsar(at, "Seguir")
    _pulsar(at, "Leer")
    _pulsar(at, "Dale")
    sim = repositorio.listar_simulacros(conn, rid)[0]
    for p in sim["preguntas"]:
        _pulsar(at, p["opciones"][p["correcta"]])
    assert "¡Aprobaste con 100 %!" in _ultimo_bot(at)

    # 4. Mentor: confirma que vio hacer la tarea → celebración con el bono.
    inicial = relevo.capital_riesgo_inicial(conn, rid)
    at = _entrar(conn, mentor)
    assert f"¿Viste a {aprendiz} hacer la tarea de verdad?" in _ultimo_bot(at)
    _pulsar(at, "Sí")
    reduccion = inicial - relevo.capital_riesgo_saber(conn, r["saber_id"])
    textos_bot = " ".join(str(m.children[0].value) for m in at.chat_message if m.avatar == "🤝")
    assert "¡Ahora eres **Mentor**" in textos_bot
    assert calculos.formato_pesos(reduccion * 0.05) in textos_bot
    assert repositorio.obtener_relevo(conn, rid)["estado"] == "completado"

    # 5. Responsable: el Panel muestra el balance con menos capital en riesgo.
    at = _entrar(conn, responsable)
    at.switch_page("pages/0_Panel.py").run()
    assert not at.exception
    capital_final = calculos.indicadores_empresa(conn)["capital_riesgo_total"]
    assert capital_final < capital_inicial
    assert {m.label: m.value for m in at.metric}["Capital en riesgo total"] == calculos.formato_pesos(capital_final)

    nuevas = bitacora.listar(conn)[: conn.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0] - bitacora_inicial]
    registrado = {(e["accion"], e["entidad"]) for e in nuevas}
    for esperado in [("crear", "entrevista"), ("crear", "procedimiento"), ("validar", "procedimiento"),
                     ("validar", "cobertura"), ("crear", "consulta"), ("crear", "simulacro"),
                     ("validar", "simulacro"), ("validar", "dominio"), ("crear", "reconocimiento")]:
        assert esperado in registrado, esperado
