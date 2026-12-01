"""Demo en vivo de Relevo, recorrida con AppTest sobre una base temporal y SIN internet.

Escenario demo → Laura ve el Balance → Andrés: café (4 respuestas) → procedimiento → lo aprueba →
Laura lo valida → Felipe le pregunta al Asistente (responde citando a Andrés) → Felipe aprueba el
simulacro → Andrés confirma que lo vio hacer la tarea → baja el capital en riesgo, bono y título.

Nota: AppTest no muestra la barra lateral en las páginas de pages/; cada persona entra en una sesión
nueva (equivale a otra persona entrando desde su navegador).
"""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, bitacora, calculos, config, db, repositorio
from seed.escenario_demo import cargar_escenario

APP = str(Path(__file__).resolve().parent.parent / "app.py")
RESPUESTAS_ANDRES = [
    "Primero reviso la factura comercial y la lista de empaque contra el contrato de venta.",
    "Transmito la solicitud de autorización de embarque en MUISCA de la DIAN con la subpartida 0901.",
    "Si la DIAN rechaza el DEX, corrijo el valor FOB y vuelvo a transmitir antes del cierre del buque.",
    "Pido el certificado de origen en VUCE con la declaración juramentada del productor.",
]


@pytest.fixture
def demo(tmp_path, monkeypatch):
    """Base temporal con el escenario demo y la IA en modo sin internet."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    auth.limpiar_fallos()
    conn = db.conectar()
    cargar_escenario(conn)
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


def test_demo_en_vivo_de_relevo(demo):
    ids = {p["nombre"]: p["id"] for p in repositorio.listar_personas(demo)}
    rid = repositorio.listar_relevos(demo, estado="cafe")[0]["id"]
    bitacora_inicial = demo.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0]

    # 0. Estado inicial: Laura ve el Balance del escenario.
    at = _entrar(demo, "Laura")
    assert [t.value for t in at.title] == ["📊 Balance"]
    t = _tarjetas(at)
    assert t["Conocimiento respaldado"][0] == "14,7 %"
    assert t["Dependencias críticas"][0] == "7"
    assert t["Capital en riesgo total"][0] == "$114.425.000"
    assert t["Ahorro comprobado"][0] == "$350.000"
    assert calculos.indicadores_relevo(demo)["lagunas_abiertas"] == 1

    # 1. Andrés: café de 4 respuestas → procedimiento → lo aprueba.
    at = _entrar(demo, "Andrés")
    assert [t.value for t in at.title] == ["🤝 Mis relevos"]
    at.button(key=f"continuar_{rid}_1").click().run()
    assert [t.value for t in at.title] == ["☕ Café con la IA"]
    at.button(key="empezar_cafe").click().run()
    for respuesta in RESPUESTAS_ANDRES:
        at.chat_input(key="cafe_chat").set_value(respuesta).run()
        assert not at.exception
    preguntas = [m for m in repositorio.listar_mensajes(demo, repositorio.entrevista_de_relevo(demo, rid)["id"])
                 if m["autor"] == "ia"]
    assert any("DIAN rechaza el DEX" in (m["texto"] or "") for m in preguntas)   # la IA trajo la laguna al café
    at.button(key="terminar_cafe").click().run()
    proc = repositorio.ultimo_procedimiento(demo, rid)
    assert proc["estado"] == "borrador" and proc["autor_nombre"] == "Andrés"
    at.button(key=f"aprobar_proc_{proc['id']}").click().run()
    assert repositorio.obtener_procedimiento(demo, proc["id"])["estado"] == "aprobado_autor"

    # 2. Laura valida el procedimiento.
    at = _entrar(demo, "Laura")
    at.switch_page("pages/6_Validar.py").run()
    at.button(key=f"validar_proc_{proc['id']}").click().run()
    assert not at.exception
    t = _tarjetas(at)
    assert t["Capital en riesgo"] == ("$108.091.667", "antes $114.425.000")
    assert calculos.indicadores_relevo(demo)["lagunas_abiertas"] == 0           # la laguna quedó atendida

    # 3. Felipe le pregunta al Asistente y la respuesta cita a Andrés.
    at = _entrar(demo, "Felipe")
    at.switch_page("pages/3_Asistente.py").run()
    at.chat_input[0].set_value("¿Qué hago si la DIAN rechaza el DEX?").run()
    assert not at.exception
    consulta = repositorio.listar_consultas(demo, ids["Felipe"])[0]
    assert consulta["es_laguna"] == 0 and "Andrés" in consulta["fuentes_json"]
    assert "Andrés" in _textos(at)

    # 4. Felipe aprueba el simulacro.
    at.switch_page("pages/4_Simulacro.py").run()
    at.button(key=f"pedir_sim_{rid}").click().run()
    sim = repositorio.listar_simulacros(demo, rid)[0]
    for i, p in enumerate(sim["preguntas"]):
        at.radio(key=f"sim_{sim['id']}_{i}").set_value(p["correcta"])
    next(b for b in at.button if b.label == "Enviar respuestas").click().run()
    assert "Aprobaste el simulacro" in _textos(at)

    # 5. Andrés confirma que lo vio hacer la tarea → celebración.
    at = _entrar(demo, "Andrés")
    at.switch_page("pages/4_Simulacro.py").run()
    at.button(key=f"confirmar_{rid}").click().run()
    assert not at.exception
    t = _tarjetas(at)
    assert t["Riesgo eliminado"][0] == "$14.250.000"
    assert t["Bono para Andrés"][0] == "$712.500"
    assert t["Capital en riesgo de la empresa"] == ("$100.175.000", "antes $108.091.667")
    at.switch_page("pages/1_Mis_relevos.py").run()
    t = _tarjetas(at)
    assert t["🏅 Títulos de mentor"][0] == "1" and t["👥 Personas que formé"][0] == "1"
    assert t["💰 Bonos"][0] == "$712.500"

    # 6. Verificación final: balance, bono pendiente, título, inventario y bitácora.
    at = _entrar(demo, "Laura")
    t = _tarjetas(at)
    assert t["Conocimiento respaldado"][0] == "22,7 %"
    assert t["Dependencias críticas"][0] == "6"
    assert t["Capital en riesgo total"][0] == "$100.175.000"
    ind = calculos.indicadores_relevo(demo)
    assert ind["relevos_completados"] == 2 and ind["relevos_activos"] == 0
    assert ind["bonos_pendientes_cop"] == pytest.approx(712_500)
    assert ind["riesgo_eliminado_cop"] == pytest.approx(17_250_000)
    logros = repositorio.logros_persona(demo, ids["Andrés"])
    assert len(logros["titulos"]) == 1 and logros["personas_formadas"] == ["Felipe"]

    at.switch_page("pages/5_Inventario.py").run()
    at.selectbox(key="abrir_saber").set_value(next(s["id"] for s in repositorio.listar_saberes(demo)
                                                   if s["codigo"] == "SAB-001"))
    at.run()
    hoja = _tarjetas(at)
    assert hoja["Solidez comprobada"][0] == "90,0 %" and hoja["Capital en riesgo"][0] == "$1.900.000"

    nuevas = bitacora.listar(demo)[: demo.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0] - bitacora_inicial]
    registrado = {(e["accion"], e["entidad"]) for e in nuevas}
    for esperado in [("crear", "entrevista"), ("crear", "mensaje"), ("crear", "procedimiento"),
                     ("modificar", "procedimiento"), ("validar", "procedimiento"), ("crear", "consulta"),
                     ("crear", "simulacro"), ("validar", "simulacro"), ("validar", "dominio"),
                     ("crear", "reconocimiento"), ("modificar", "relevo")]:
        assert esperado in registrado, esperado
