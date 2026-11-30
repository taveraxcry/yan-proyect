"""Demo exacta de la sustentación, recorrida con AppTest sobre una base temporal.

Escenario demo → Laura ve el Balance → Andrés aporta («Algo que enseñé», SAB-001) →
Laura valida a Felipe en nivel 2 → Balance con las cifras finales → Inventario SAB-001 → Reporte PDF.

Nota: AppTest no puede simular la carga de archivos, así que Andrés aporta solo con texto
(la foto no cambia ninguna cifra; la conversión HEIC → JPG está cubierta por CP-05).
"""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, config, db, evidencias, repositorio
from seed.escenario_demo import cargar_escenario

APP = str(Path(__file__).resolve().parent.parent / "app.py")


@pytest.fixture
def demo(tmp_path, monkeypatch):
    """Base temporal con el escenario demo (piloto + 5 avances + acción cerrada)."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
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
    # Al entrar, la navegación cambia de «Entrar» a otra página; AppTest necesita una
    # ejecución más para sincronizar la página actual (el navegador lo hace solo).
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["nombre"] == nombre
    return at


def _salir(at: AppTest) -> None:
    """Pulsa «Salir» en la barra lateral.

    Solo se usa desde el Balance: AppTest no muestra la barra lateral del script principal
    cuando la página activa es un archivo de pages/ (el servidor real sí la envía; se
    comprobó con un cliente websocket). En esos casos la prueba abre una sesión nueva,
    que equivale a otra persona entrando desde su navegador.
    """
    at.button(key="salir").click().run()
    assert "persona_id" not in at.session_state
    assert [t.value for t in at.title] == ["☕ SIGCI"]


def _tarjetas(at: AppTest) -> dict[str, tuple[str, str]]:
    return {m.label: (m.value, m.delta) for m in at.metric}


def _textos(at: AppTest) -> str:
    return " | ".join(str(e.value) for e in (*at.error, *at.warning, *at.success, *at.info))


def test_demo_de_la_sustentacion(demo):
    # 1. Estado inicial: Laura ve el Balance del escenario demo.
    at = _entrar(demo, "Laura")
    assert [t.value for t in at.title] == ["📊 Balance"]
    assert any(config.ETIQUETA_PILOTO in str(c.value) for c in at.caption)
    assert _tarjetas(at) == {
        "Conocimiento respaldado": ("8,3 %", "Declarado: 44,4 %"),
        "Dependencias críticas": ("8", "Declaradas: 5"),
        "Capital en riesgo total": ("$117.425.000", "Declarado: $83.515.000"),
        "Ahorro comprobado": ("$350.000", ""),
    }
    top5 = at.dataframe[0].value
    assert top5.loc[top5["Código"] == "SAB-001", "Capital en riesgo"].item() == "$16.150.000"
    assert "Nada pendiente por validar" in " ".join(str(s.value) for s in at.sidebar.success)
    _salir(at)

    # 2. Andrés registra que le enseñó el trámite a Felipe.
    at = _entrar(demo, "Andrés")
    assert [t.value for t in at.title] == ["✍️ ¿Qué quieres compartir hoy?"]
    at.button(key="btn_ensene").click().run()
    at.text_area(key="desc_0").input("Le enseñé a Felipe el trámite completo del DEX y certificado de origen")
    at.selectbox(key="saber_0").set_value(next(s["id"] for s in repositorio.listar_saberes(demo)
                                                if s["codigo"] == "SAB-001"))
    next(b for b in at.button if b.label == "Enviar aporte").click().run()
    assert not at.exception
    assert "quedó **En revisión**" in _textos(at)
    assert any(e.label.startswith("⏳ Algo que enseñé · SAB-001") for e in at.expander)

    # 3. Laura ve el aviso, valida a Felipe en nivel 2 y ve el efecto.
    at = _entrar(demo, "Laura")
    assert "**1** aporte por validar" in " ".join(str(w.value) for w in at.sidebar.warning)
    assert "1 aporte en revisión" in _textos(at)
    assert _tarjetas(at)["Capital en riesgo total"][0] == "$117.425.000"   # aún no cambia
    at.switch_page("pages/3_Validar.py").run()
    aporte = repositorio.listar_aportes(demo, estado="en_revision")[0]["id"]
    felipe = next(p["id"] for p in repositorio.listar_personas(demo) if p["nombre"] == "Felipe")
    at.selectbox(key=f"persona_{aporte}").set_value(felipe)
    at.run()
    at.selectbox(key=f"nivel_{aporte}").set_value(2)
    at.button(key=f"validar_{aporte}").click().run()
    assert not at.exception
    assert _tarjetas(at) == {
        "Conocimiento respaldado (comprobado)": ("11,0 %", "antes 8,3 %"),
        "Dependencias críticas (comprobadas)": ("7", "antes 8"),
        "Capital en riesgo": ("$112.675.000", "antes $117.425.000"),
    }
    assert "Bandeja limpia" in _textos(at)

    # 4. Balance final (Laura vuelve a entrar: el Balance es su página inicial).
    at = _entrar(demo, "Laura")
    assert _tarjetas(at) == {
        "Conocimiento respaldado": ("11,0 %", "Declarado: 47,0 %"),
        "Dependencias críticas": ("7", "Declaradas: 4"),
        "Capital en riesgo total": ("$112.675.000", "Declarado: $78.765.000"),
        "Ahorro comprobado": ("$350.000", ""),
    }
    top5 = at.dataframe[0].value
    assert top5.loc[top5["Código"] == "SAB-001", "Capital en riesgo"].item() == "$11.400.000"

    # 5. Inventario → hoja de vida de SAB-001.
    at.switch_page("pages/2_Inventario.py").run()
    at.selectbox(key="abrir_saber").set_value(next(s["id"] for s in repositorio.listar_saberes(demo)
                                                   if s["codigo"] == "SAB-001"))
    at.run()
    assert not at.exception
    assert at.header[0].value.startswith("SAB-001")
    hoja = _tarjetas(at)
    assert hoja["Solidez comprobada"] == ("40,0 %", "Declarada: 56,7 %")
    assert hoja["Capital en riesgo"] == ("$11.400.000", "Declarado: $8.233.333")
    quien = at.dataframe[1].value.to_dict("records")
    assert [(q["Persona"], q["Estado"]) for q in quien] == [("Andrés", "✅ Comprobado"), ("Felipe", "✅ Comprobado")]
    linea = " ".join(str(m.value) for m in at.markdown)
    assert "Laura validó el nivel de Felipe: sin nivel → 2 · Lo hace solo" in linea

    # 6. Reporte PDF: se genera, se puede descargar y todas las huellas coinciden.
    at.switch_page("pages/5_Reporte_y_configuracion.py").run()
    next(b for b in at.button if b.label == "Generar PDF").click().run()
    assert not at.exception
    assert "Reporte PDF generado" in _textos(at)
    assert at.session_state["ultimo_pdf_sigci"][:5] == b"%PDF-"
    evs = repositorio.listar_evidencias(demo)
    assert len(evs) == 7 and all(evidencias.verificar_huella(e["ruta"], e["sha256"]) for e in evs)
