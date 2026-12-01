"""Cerebro de la empresa: validación de respuestas del chat, niveles, base oficial (conocimiento_base/) e indicadores."""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import base_oficial, bitacora, calculos, cerebro, config, conversacion, db, especialistas, ia, relevo, repositorio
from seed.escenario_demo import cargar_escenario

RAIZ = Path(__file__).resolve().parent.parent
APP = str(RAIZ / "app.py")
CEREBRO = str(RAIZ / "pages" / "14_Cerebro.py")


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


def _ids(conn) -> dict[str, int]:
    return {p["nombre"]: p["id"] for p in repositorio.listar_personas(conn)}


def _ficha(id_: str, tema: str, palabras: list[str], vigencia: str = "verificado") -> dict:
    return {
        "id": id_, "tema": tema, "pregunta_tipo": f"¿Cómo hago {tema.lower()}?",
        "respuesta_md": f"Respuesta oficial sobre {tema.lower()}.", "pasos": ["Primer paso", "Segundo paso"],
        "entidades": ["Superintendencia de Ejemplo"], "normas": [{"nombre": "Decreto de ejemplo", "numero": "1", "anio": "2020"}],
        "fuentes": [{"titulo": f"Guía oficial de {tema}", "url": f"https://ejemplo.gov.co/{id_}", "fecha_consulta": "2026-11-30"}],
        "palabras_clave": palabras, "vigencia": vigencia, "nota": "Ficha de ejemplo para pruebas.",
    }


def _escribir(nombre: str, datos) -> Path:
    ruta = Path(config.CONOCIMIENTO_BASE_DIR) / nombre
    ruta.write_text(json.dumps(datos, ensure_ascii=False) if not isinstance(datos, str) else datos, encoding="utf-8")
    return ruta


ARCHIVO_LOGISTICA = {
    "agente_id": "logistica", "area": "Logística internacional", "actualizado": "2026-11-30",
    "fichas": [
        _ficha("LOG-001", "Reserva de contenedor reefer", ["reefer", "contenedor refrigerado", "temperatura"]),
        _ficha("LOG-002", "Póliza de transporte de mercancías", ["poliza", "seguro", "transporte"], "requiere_verificacion"),
        _ficha("LOG-003", "Cubicaje de carga suelta", ["cubicaje", "volumen"]),
        _ficha("LOG-004", "Embalaje de madera NIMF 15", ["embalaje", "madera", "nimf"]),
        _ficha("LOG-005", "Demurrage y almacenaje portuario", ["demurrage", "almacenaje", "bodegaje"],
               "requiere_verificacion"),
    ],
}


# ---------------------------------------------------------------------------
# A. Flujo del chat: toda respuesta queda pendiente y llega a Pendientes (era el error)
# ---------------------------------------------------------------------------

def test_cada_respuesta_queda_pendiente_y_llega_a_pendientes(conn):
    """Antes solo llegaban las preguntas SIN respaldo (lagunas) y la respuesta se guardaba cortada a 500 letras."""
    ids = _ids(conn)
    mateo, andres = ids["Mateo Vargas"], ids["Andrés Gómez"]
    antes_mateo = relevo.contar_bandeja(conn, mateo)["respuestas"]
    r = conversacion.conversar_con_especialista(conn, mateo, andres, "¿Cómo tramito el DEX ante la DIAN?")
    cid = r["extra"]["consulta_id"]
    c = cerebro.obtener(conn, cid)
    assert c["estado_validacion"] == "pendiente"
    assert c["origen"] == "cerebro" and c["es_laguna"] == 0          # tenía respaldo interno… y aun así llega
    assert c["respuesta"] == r["texto"]                              # completa, no cortada
    for quien in (mateo, andres, ids["Laura"]):                      # preguntó · experto del área · responsable
        assert cid in {x["id"] for x in cerebro.por_validar(conn, quien)}
    assert cid not in {x["id"] for x in cerebro.por_validar(conn, ids["Julián Ortiz"])}   # otra área
    assert relevo.contar_bandeja(conn, mateo)["respuestas"] == antes_mateo + 1


def test_niveles_validado_por_el_usuario_y_confirmado_con_bitacora(conn):
    ids = _ids(conn)
    mateo, andres = ids["Mateo Vargas"], ids["Andrés Gómez"]
    cid = conversacion.conversar_con_especialista(conn, mateo, andres, "¿Cómo tramito el DEX ante la DIAN?")["extra"]["consulta_id"]
    assert cerebro.pie_estado(cerebro.obtener(conn, cid)) == "Respuesta del agente · pendiente de validación"

    assert cerebro.validar(conn, mateo, cid) == "validada"           # quien preguntó → declarado
    c = cerebro.obtener(conn, cid)
    assert cerebro.pie_estado(c) == "✓ Validado por Mateo Vargas"
    assert cid not in {x["id"] for x in cerebro.por_validar(conn, mateo)}            # ya no le toca a Mateo
    assert cid in {x["id"] for x in cerebro.por_validar(conn, andres)}               # sí al experto…
    assert cid in {x["id"] for x in cerebro.por_validar(conn, ids["Laura"])}         # …y a los responsables
    with pytest.raises(repositorio.ErrorSIGCI):
        cerebro.validar(conn, mateo, cid)                            # un usuario no confirma

    assert cerebro.validar(conn, andres, cid) == "confirmada"        # experto → verificado
    assert cerebro.pie_estado(cerebro.obtener(conn, cid)) == "✓✓ Confirmado por Andrés Gómez"
    acciones = [e["accion"] for e in bitacora.listar(conn, "consulta", cid)]
    assert acciones.count("validar") == 2
    detalle = next(e for e in bitacora.listar(conn, "consulta", cid) if e["accion"] == "validar")["detalle"]
    assert "antes" in detalle and "despues" in detalle and detalle["antes"]["respuesta"]


def test_nadie_confirma_lo_que_el_mismo_corrigio(conn):
    ids = _ids(conn)
    cid = conversacion.conversar_con_especialista(
        conn, ids["Valentina Cruz"], ids["Mateo Vargas"], "¿Qué debo revisar antes de aprobar el Bill of Lading?"
    )["extra"]["consulta_id"]
    texto = "Revisa el borrador del B/L contra la factura, el peso bruto, el puerto de destino y el consignatario."
    assert cerebro.corregir_y_validar(conn, ids["Mateo Vargas"], cid, texto) == "validada"
    c = cerebro.obtener(conn, cid)
    assert c["texto_vigente"] == texto and "(corregida)" in cerebro.pie_estado(c)
    assert not cerebro.acciones(conn, ids["Mateo Vargas"], c)["validar"]
    with pytest.raises(repositorio.ErrorSIGCI, match="corrigió"):
        cerebro.validar(conn, ids["Mateo Vargas"], cid)
    assert cerebro.validar(conn, ids["Laura"], cid) == "confirmada"  # lo confirma otra persona
    entrada = next(e for e in bitacora.listar(conn, "consulta", cid) if e["accion"] == "modificar")
    assert entrada["detalle"]["despues"]["respuesta"] == texto and entrada["detalle"]["antes"]["respuesta"] != texto


def test_descartada_no_entra_al_cerebro_pero_queda_en_bitacora(conn):
    ids = _ids(conn)
    cid = conversacion.conversar_con_especialista(
        conn, ids["Mateo Vargas"], ids["Andrés Gómez"], "¿Cómo tramito el DEX ante la DIAN?")["extra"]["consulta_id"]
    cerebro.descartar(conn, ids["Andrés Gómez"], cid)
    assert cid not in {c["id"] for c in cerebro.respuestas_del_cerebro(conn)}
    assert any(e["accion"] == "rechazar" for e in bitacora.listar(conn, "consulta", cid))
    with pytest.raises(repositorio.ErrorSIGCI):
        cerebro.descartar(conn, ids["Julián Ortiz"], cid)               # tampoco se descarta lo ajeno


def test_respuesta_casi_igual_a_una_confirmada_se_responde_directo_y_citada(conn):
    ids = _ids(conn)
    r = conversacion.conversar_con_especialista(
        conn, ids["Sofía Mendoza"], ids["Mateo Vargas"], "¿Cuál es la diferencia entre vender FOB y CIF en Incoterms 2020?")
    assert r["extra"]["origen"] == "cerebro_directo"
    assert "Según lo validado por Mateo Vargas el" in r["texto"]
    assert "En FOB la responsabilidad" in r["texto"]
    assert cerebro.obtener(conn, r["extra"]["consulta_id"])["estado_validacion"] == "confirmada"


def test_pie_de_procedimiento_solo_cuando_es_cierto(conn):
    ids = _ids(conn)
    r = conversacion.conversar_con_especialista(
        conn, ids["Mateo Vargas"], ids["Andrés Gómez"], "¿Qué régimen aplica a una zona franca permanente especial?")
    assert "Procedimiento interno documentado" not in r["texto"]
    r = conversacion.conversar_con_especialista(conn, ids["Mateo Vargas"], ids["Andrés Gómez"],
                                                "¿Cómo tramito el DEX ante la DIAN?")
    assert "📌 Procedimiento interno documentado por Andrés Gómez." in r["texto"]
    assert "Según lo validado por Laura el" in r["texto"]


# ---------------------------------------------------------------------------
# C. Base oficial (carpeta temporal con archivos de ejemplo; nunca la real)
# ---------------------------------------------------------------------------

def test_base_oficial_carga_busca_y_advierte(conn):
    _escribir("logistica.json", ARCHIVO_LOGISTICA)
    assert base_oficial.contar_por_agente()["logistica"] == 5
    mejores = base_oficial.buscar("logistica", "¿Cómo reservo un contenedor REFRIGERADO (reefer) y qué póliza de seguro?")
    assert len(mejores) <= 3 and mejores[0]["id"] in ("LOG-001", "LOG-002")
    poliza = next(f for f in base_oficial.buscar("logistica", "poliza de seguro de transporte") if f["id"] == "LOG-002")
    assert poliza["advertencia"] == "verificar con la entidad"
    assert base_oficial.buscar("aduanas", "contenedor reefer") == []


def test_base_oficial_ignora_archivos_mal_formados_y_recarga_al_cambiar(conn):
    _escribir("aduanas.json", "{ esto no es json")
    _escribir("vistos_buenos.json", {"agente_id": "otro_agente", "area": "x", "actualizado": "2026-11-30", "fichas": []})
    sin_fuentes = {**ARCHIVO_LOGISTICA, "fichas": [{**ARCHIVO_LOGISTICA["fichas"][0], "fuentes": []}]}
    _escribir("logistica.json", sin_fuentes)
    errores = {e["archivo"]: e["error"] for e in base_oficial.errores()}
    assert set(errores) == {"aduanas.json", "vistos_buenos.json", "logistica.json"}
    assert "otro_agente" in errores["vistos_buenos.json"] and "fuente" in errores["logistica.json"]
    assert base_oficial.cargar() == {}

    ruta = _escribir("logistica.json", ARCHIVO_LOGISTICA)        # se corrige el archivo: se recarga por fecha
    os.utime(ruta, (time.time() + 5, time.time() + 5))
    assert base_oficial.contar_por_agente()["logistica"] == 5
    assert "logistica.json" not in {e["archivo"] for e in base_oficial.errores()}


def test_el_agente_responde_con_fichas_oficiales_y_cita_fuentes(conn):
    _escribir("logistica.json", ARCHIVO_LOGISTICA)
    ids = _ids(conn)
    # Tema que el Cerebro de Mateo no cubre → la ficha oficial (si lo cubriera, el Cerebro va primero)
    r = conversacion.conversar_con_especialista(
        conn, ids["Valentina Cruz"], ids["Mateo Vargas"], "¿Cuánto se cobra de demurrage y almacenaje?")
    assert r["extra"]["origen"] == "base_oficial"
    assert "Fuentes: [Guía oficial de Demurrage y almacenaje portuario](https://ejemplo.gov.co/LOG-005)" in r["texto"]
    assert "verificar con la entidad" in r["texto"]
    assert "1. Primer paso\n2. Segundo paso" in r["texto"]
    c = cerebro.obtener(conn, r["extra"]["consulta_id"])
    assert c["fichas"][0]["id"] == "LOG-005" and c["estado_validacion"] == "pendiente"
    assert c["es_laguna"] == 1                      # la base oficial no es conocimiento propio: sigue siendo vacío


def test_aviso_de_archivo_mal_formado_solo_para_responsables(conn):
    _escribir("aduanas.json", "{ roto")
    ids = _ids(conn)
    for persona, rol, ve in ((ids["Laura"], "responsable", True), (ids["Mateo Vargas"], "colaborador", False)):
        at = AppTest.from_file(CEREBRO, default_timeout=90)
        for k, v in (("persona_id", persona), ("nombre", "x"), ("rol", rol)):
            at.session_state[k] = v
        at.run()
        assert not at.exception
        assert any("aduanas.json" in w.value for w in at.warning) is ve


# ---------------------------------------------------------------------------
# D. Formato y prompt
# ---------------------------------------------------------------------------

def test_listas_numeradas_ya_no_salen_pegadas():
    texto = "Para radicar la SAE: 1. Ingresa a MUISCA. 2. Elige la SAE. 3. Transmite (Decreto 1165 de 2019.)"
    salida = ia.formatear_markdown(texto)
    assert "\n\n1. Ingresa a MUISCA.\n2. Elige la SAE.\n3. Transmite" in salida
    assert "1165 de 2019." in salida
    assert ia.formatear_markdown("Resumen\nRequisitos: • Factura • Lista de empaque").endswith("- Factura\n- Lista de empaque")


def test_prompt_y_fuentes_que_recibe_groq(conn, monkeypatch):
    _escribir("aduanas.json", {"agente_id": "aduanas", "area": "Aduanas", "actualizado": "2026-11-30",
                               "fichas": [_ficha("ADU-001", "Declaración de exportación DEX", ["dex", "declaracion"])]})
    enviados = []

    def _groq(mensajes, esperar_json=False):
        enviados.append(mensajes)
        return json.dumps({"respuesta": "Resumen. 1. Paso uno. 2. Paso dos.\nVerifica con: DIAN",
                           "usados": ["F:ADU-001"], "fuera_de_area": False, "redirigir_a": ""})

    monkeypatch.setattr(ia, "_obtener_api_key", lambda: "clave")
    monkeypatch.setattr(ia, "_llamar_groq", _groq)
    ids = _ids(conn)
    r = conversacion.conversar_con_especialista(conn, ids["Mateo Vargas"], ids["Andrés Gómez"], "¿Cómo diligencio la DEX?")
    sistema = enviados[0][0]["content"]
    assert "[F:ADU-001]" in sistema and "Verifica con:" in sistema and "datos dudosos" in sistema
    assert r["extra"]["origen"] == "base_oficial"
    assert "Procedimiento interno documentado" not in r["texto"]              # no lo usó: no se cita
    assert "1. Paso uno.\n2. Paso dos." in r["texto"] and "Fuentes: [Guía oficial" in r["texto"]


# ---------------------------------------------------------------------------
# E. Escenario demo, indicadores e interfaz
# ---------------------------------------------------------------------------

def test_escenario_demo_del_cerebro(conn):
    estados = dict(conn.execute("SELECT estado_validacion, COUNT(*) FROM consulta GROUP BY 1").fetchall())
    assert estados == {"confirmada": 4, "pendiente": 2, "validada": 1, "descartada": 1}
    validada = cerebro.respuestas_del_cerebro(conn, estados=("validada",))[0]
    assert validada["validado_por_nombre"] == validada["persona_nombre"]       # la validó quien preguntó
    ind = calculos.indicadores_cerebro(conn, {"logistica": 4})
    assert ind["preguntas"] == 8 and ind["pendientes"] == 2
    assert (ind["validadas"], ind["confirmadas"]) == (1, 4)
    assert ind["cerebro_declarado"] == 5 and ind["cerebro_verificado"] == 4
    assert next(a for a in ind["por_agente"] if a["agente_id"] == "logistica")["fichas_oficiales"] == 4
    assert len(ind["areas_con_menos"]) == 3 and ind["aportes_por_persona"]


def test_botones_de_validacion_en_el_chat(conn):
    ids = _ids(conn)
    at = AppTest.from_file(APP, default_timeout=120)
    for k, v in (("persona_id", ids["Valentina Cruz"]), ("nombre", "Valentina Cruz"), ("rol", "colaborador"),
                 ("usuario_chat_id", ids["Valentina Cruz"]), ("contacto_activo_id", ids["Andrés Gómez"])):
        at.session_state[k] = v
    at.run()
    at.chat_input[0].set_value("¿Cómo tramito el DEX ante la DIAN?").run()
    assert not at.exception
    assert "Respuesta del agente · pendiente de validación" in [c.value for c in at.caption]
    etiquetas = {b.label for b in at.button if b.key and b.key.startswith("chat_")}
    assert {"Validar", "Guardar corrección y validar", "Descartar"} <= etiquetas
    next(b for b in at.button if b.key and b.key.startswith("chat_validar_")).click().run()
    assert not at.exception
    assert "✓ Validado por Valentina Cruz" in [c.value for c in at.caption]
    # La validación de Valentina (usuaria) le llega a Andrés (experto) para confirmar
    assert any(x["persona_id"] == ids["Valentina Cruz"] and x["estado_validacion"] == "validada"
               for x in cerebro.por_validar(conn, ids["Andrés Gómez"]))


def test_pagina_cerebro_y_panel_renderizan(conn):
    _escribir("logistica.json", ARCHIVO_LOGISTICA)
    laura = _ids(conn)["Laura"]
    at = AppTest.from_file(CEREBRO, default_timeout=120)
    for k, v in (("persona_id", laura), ("nombre", "Laura"), ("rol", "responsable")):
        at.session_state[k] = v
    at.run()
    assert not at.exception and [t.value for t in at.title] == ["🧠 Cerebro de la empresa"]
    assert len(at.tabs) == 6
    at.text_input(key=f"cerebro_buscar_{_ids(conn)['Mateo Vargas']}").input("FOB").run()
    assert not at.exception
    panel = AppTest.from_file(str(RAIZ / "pages" / "0_Panel.py"), default_timeout=120)
    for k, v in (("persona_id", laura), ("nombre", "Laura"), ("rol", "responsable"), ("panel_pestana", "🧠 Cerebro")):
        panel.session_state[k] = v
    panel.run()
    assert not panel.exception and [t.value for t in panel.title] == ["🧠 Indicadores del Cerebro"]
    assert len(panel.metric) == 4
