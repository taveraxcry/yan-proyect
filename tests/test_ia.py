"""Pruebas de core/ia.py en modo sin internet y verificación de contratos."""
from __future__ import annotations

import pytest

from core import ia


@pytest.fixture(autouse=True)
def _forzar_sin_internet(monkeypatch):
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)


def test_estado_sin_internet():
    est = ia.estado()
    assert est["disponible"] is False
    assert est["modo"] == "sin_internet"
    assert isinstance(est["detalle"], str) and est["detalle"]


def test_siguiente_pregunta_progresa_y_termina():
    saber = {"codigo": "SAB-001", "nombre": "Tramitar la exportación (DEX y certificado de origen)"}
    mensajes: list[dict] = []

    p0 = ia.siguiente_pregunta(saber, mensajes, lagunas=["¿Dónde se pide el certificado de origen?"])
    assert p0["modo"] == "sin_internet"
    assert p0["terminar"] is False
    assert "SAB-001" in p0["texto"]

    for i in range(4):
        mensajes.append({"autor": "ia", "texto": f"Pregunta {i}"})
        mensajes.append({"autor": "persona", "texto": f"Respuesta detallada número {i}"})

    p_final = ia.siguiente_pregunta(saber, mensajes, lagunas=[])
    assert p_final["modo"] == "sin_internet"
    assert p_final["terminar"] is True


def test_generar_procedimiento_conserva_autoria_y_pasos():
    saber = {"codigo": "SAB-001", "nombre": "Tramitar la exportación", "area": "Comercio exterior"}
    mensajes = [
        {"autor": "persona", "texto": "Antes de exportar reviso la factura comercial y la lista de empaque."},
        {"autor": "persona", "texto": "Subo el DEX en la plataforma de la DIAN; solicito el certificado de origen."},
        {"autor": "persona", "texto": "El error más común es equivocarse en la subpartida arancelaria."},
        {"autor": "persona", "texto": "Al final confirmo que el DEX salga aceptado y guardo el PDF."},
    ]

    res = ia.generar_procedimiento(saber, "Andrés", mensajes)
    assert res["modo"] == "sin_internet"
    md = res["contenido_md"]
    assert "Andrés" in md
    assert "SAB-001" in md
    assert "subpartida arancelaria" in md


def test_responder_consulta_cita_fuente_y_detecta_laguna():
    procs = [
        {
            "id": 10,
            "saber_id": 1,
            "saber": "SAB-001 — Tramitar la exportación (DEX y certificado de origen)",
            "autor": "Andrés",
            "contenido_md": (
                "# SAB-001\n**Autor (mentor):** Andrés\n"
                "1. Revisar la factura comercial y subir el DEX en la DIAN.\n"
                "2. Verificar la subpartida arancelaria antes de radicar el certificado de origen."
            ),
        }
    ]

    ok = ia.responder_consulta("¿Cómo tramito el DEX y la subpartida arancelaria?", procs)
    assert ok["modo"] == "sin_internet"
    assert ok["es_laguna"] is False
    assert "Andrés" in ok["respuesta"]
    assert len(ok["fuentes"]) == 1
    assert ok["fuentes"][0]["procedimiento_id"] == 10
    assert ok["fuentes"][0]["autor"] == "Andrés"

    laguna = ia.responder_consulta("¿Cómo se configura la VPN de servidores en Alemania?", procs)
    assert laguna["modo"] == "sin_internet"
    assert laguna["es_laguna"] is True
    assert laguna["fuentes"] == []


def test_generar_simulacro_siempre_devuelve_5_preguntas_validas():
    proc = {
        "id": 10,
        "saber": "Tramitar la exportación (DEX y certificado de origen)",
        "autor": "Andrés",
        "contenido_md": (
            "# SAB-001\n"
            "1. Revisar factura comercial y lista de empaque antes de iniciar.\n"
            "2. Radicar el DEX en la plataforma de la DIAN con la subpartida correcta.\n"
            "3. Evitar errores en el peso neto y el país de destino.\n"
            "4. Guardar el certificado de origen aprobado en la carpeta del lote."
        ),
    }

    sim = ia.generar_simulacro(proc)
    assert sim["modo"] == "sin_internet"
    assert len(sim["preguntas"]) == 5
    for q in sim["preguntas"]:
        assert isinstance(q["pregunta"], str) and q["pregunta"]
        assert isinstance(q["opciones"], list) and len(q["opciones"]) == 4
        assert isinstance(q["correcta"], int) and 0 <= q["correcta"] <= 3
