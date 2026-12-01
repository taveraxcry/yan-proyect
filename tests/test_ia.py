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


def test_siguiente_pregunta_cubre_actividades_pendientes():
    saber = {
        "codigo": "SAB-001",
        "nombre": "Programar centro CNC",
        "actividades_pendientes": [
            {"nombre": "Fijar cero pieza en prensa", "descripcion": "Alinear eje X/Y"},
            {"nombre": "Simular trayectoria en vacío", "descripcion": "Evitar colisiones"},
        ],
    }
    p0 = ia.siguiente_pregunta(saber, [], lagunas=[])
    assert p0["terminar"] is False
    assert "Fijar cero pieza" in p0["texto"]

    mensajes = [
        {"autor": "ia", "texto": p0["texto"]},
        {"autor": "persona", "texto": "Uso palpador en esquina fija."},
    ]
    p1 = ia.siguiente_pregunta(saber, mensajes, lagunas=[])
    assert p1["terminar"] is False
    assert "Simular trayectoria" in p1["texto"]


def test_mapear_procedimiento_sin_internet():
    proc = {
        "id": 1,
        "saber": "Esterilización en autoclave",
        "contenido_md": (
            "# Esterilización\n"
            "1. Sellar paquetes con cinta testigo e indicador químico.\n"
            "2. Correr el ciclo de autoclave a 134 grados y registrar control biológico de esporas."
        ),
    }
    actividades = [
        {"id": 101, "nombre": "Correr ciclo de autoclave y control biológico", "descripcion": "Registrar temperatura y esporas"},
        {"id": 102, "nombre": "Negociar precios con importadores europeos", "descripcion": "Definir tarifas FOB"},
    ]
    res = ia.mapear_procedimiento(proc, actividades)
    assert res["modo"] == "sin_internet"
    mapa = {c["actividad_id"]: c for c in res["coberturas"]}
    assert mapa[101]["cubierta"] is True
    assert mapa[101]["fragmento"]
    assert mapa[102]["cubierta"] is False
    assert mapa[102]["fragmento"] == ""


def test_sugerir_procesos_y_saberes_para_distintos_sectores():
    res_salud = ia.sugerir_procesos({
        "nombre": "Clínica Dental Norte",
        "sector": "Servicios de salud odontológica",
        "descripcion": "Consultorio odontológico con esterilización, radiografía y RIPS.",
    })
    assert res_salud["modo"] == "sin_internet"
    assert 3 <= len(res_salud["procesos"]) <= 5
    nombres_proc = " ".join(p["nombre"].lower() for p in res_salud["procesos"])
    assert "esterilización" in nombres_proc or "clínica" in nombres_proc

    res_sab = ia.sugerir_saberes(res_salud["procesos"][0])
    assert res_sab["modo"] == "sin_internet"
    assert len(res_sab["saberes"]) >= 1
    for s in res_sab["saberes"]:
        assert s["componente"] in ("humano", "estructural", "relacional")
        assert 1 <= s["criticidad"] <= 5
        assert len(s["actividades"]) >= 1


def test_relacionar_saber_sin_internet():
    saberes = [
        {"id": 1, "codigo": "SAB-001", "nombre": "Tramitar la exportación (DEX y certificado de origen)", "area": "Comercio exterior"},
        {"id": 2, "codigo": "SAB-002", "nombre": "Ejecutar esterilización y control biológico en autoclave", "area": "Bioseguridad"},
    ]

    por_cod = ia.relacionar_saber("Quiero revisar SAB-001 por favor", saberes)
    assert por_cod["saber_id"] == 1
    assert por_cod["confianza"] >= 0.9
    assert por_cod["modo"] == "sin_internet"

    por_palabras = ia.relacionar_saber("Tengo duda con la esterilizacion en autoclave y control biologico", saberes)
    assert por_palabras["saber_id"] == 2
    assert por_palabras["confianza"] >= 0.4

    ninguno = ia.relacionar_saber("¿A qué hora sirven el almuerzo hoy?", saberes)
    assert ninguno["saber_id"] is None
    assert ninguno["confianza"] == 0.0


def test_responder_gerencia_5_plantillas_y_respuestas_cortas():
    datos = {
        "balance": {"capital_riesgo_total": 95_000_000, "icc_verificado": 14.5, "dependencias_verificadas": 6},
        "relevo": {"relevos_activos": 2, "relevos_completados": 1, "riesgo_eliminado_cop": 12_000_000, "bonos_pendientes_cop": 600_000, "bonos_pagados_cop": 150_000, "lagunas_abiertas": 1},
        "pendientes": 2,
        "saberes": [
            {"codigo": "SAB-001", "nombre": "Programar CNC", "criticidad": 5, "n_verificado": 1, "dependencia_verificada": True, "capital_riesgo": 20_000_000},
        ],
        "procesos": [
            {"nombre": "Mecanizado", "porcentaje_documentado": 50.0, "porcentaje_probado": 25.0, "paso_mas_debil": {"nombre": "Soldadura TIG"}},
        ],
    }

    for preg in (
        "¿Cuál es nuestro capital en riesgo?",
        "¿Qué dependencias críticas tenemos si falta alguien?",
        "¿Cómo van los relevos y bonos?",
        "¿Cómo está la cobertura de los procesos?",
        "¿Qué debo atender hoy?",
    ):
        res = ia.responder_gerencia(preg, datos)
        assert res["modo"] == "sin_internet"
        assert res["respuesta"].strip()
        assert len(res["respuesta"].splitlines()) <= 8


def test_cafe_saludo_y_pregunta_no_avanzan_guion_ni_terminan():
    saber = {"codigo": "SAB-001", "nombre": "Tramitar la exportación"}
    mensajes = [
        {"autor": "ia", "texto": "Cuéntame cómo empiezas."},
        {"autor": "persona", "texto": "HOLA"},
    ]
    r1 = ia.siguiente_pregunta(saber, mensajes)
    assert r1["terminar"] is False
    assert r1["turno_valido"] is False

    mensajes.append({"autor": "ia", "texto": r1["texto"]})
    mensajes.append({"autor": "persona", "texto": "¿Cómo se saca el certificado de origen?"})
    r2 = ia.siguiente_pregunta(saber, mensajes)
    assert r2["terminar"] is False
    assert r2["turno_valido"] is False

    # Incluso repitiendo saludos 5 veces nunca cierra la entrevista
    for _ in range(5):
        mensajes.append({"autor": "persona", "texto": "ok listo"})
    r3 = ia.siguiente_pregunta(saber, mensajes)
    assert r3["terminar"] is False


def test_responder_consulta_saludo_no_registra_laguna():
    res = ia.responder_consulta("Hola buenas tardes", [])
    assert res["es_laguna"] is False
    assert res.get("es_saludo") is True
    assert res["fuentes"] == []


def test_responder_como_especialista_interno_general_y_saludo():
    esp = {
        "id": 2,
        "nombre": "Andrés Gómez",
        "cargo": "Especialista en Aduanas y Exportaciones",
        "area": "Aduanas",
        "etiqueta_corta": "Aduanas y DEX",
        "guia_referencia": "Valida la subpartida arancelaria de 10 dígitos y radica la SAE en MUISCA.",
    }
    procs = [
        {
            "id": 1,
            "saber_id": 1,
            "saber": "Tramitar el DEX y declaraciones ante la DIAN",
            "autor": "Andrés Gómez",
            "autor_id": 2,
            "contenido_md": "1. Verificar factura y peso neto.\n2. Radicar la SAE en MUISCA con la agencia de aduanas.",
        }
    ]

    r_sal = ia.responder_como_especialista("Hola", esp, procs)
    assert r_sal["es_saludo"] is True
    assert "Andrés Gómez" in r_sal["respuesta"]

    r_int = ia.responder_como_especialista("¿Cómo radico la SAE y el DEX en MUISCA?", esp, procs)
    assert r_int["uso_interno"] is True
    assert "📌 Procedimiento interno documentado por Andrés Gómez." in r_int["respuesta"]

    r_gen = ia.responder_como_especialista("¿Qué es un régimen de zona franca?", esp, [])
    assert r_gen["uso_interno"] is False
    assert "ℹ️ Guía general de referencia" in r_gen["respuesta"]
    assert "Todavía no lo tengo" not in r_gen["respuesta"]
