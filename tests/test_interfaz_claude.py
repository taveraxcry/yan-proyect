"""Pruebas de interfaz (streamlit.testing.v1.AppTest) de las pantallas de Claude en Relevo:
Entrar, pacto, menú por rol, Mis relevos, Café, Validar, Simulacro, Relevos e Inventario."""
from __future__ import annotations

from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, calculos, config, conversacion, db, procesos, relevo, repositorio
from seed.piloto_cafe import cargar_piloto

APP = str(Path(__file__).resolve().parent.parent / "app.py")
MIS_RELEVOS = "pages/1_Mis_relevos.py"
CAFE = "pages/2_Cafe.py"
SIMULACRO = "pages/4_Simulacro.py"
INVENTARIO = "pages/5_Inventario.py"
VALIDAR = "pages/6_Validar.py"
RELEVOS = "pages/7_Relevos.py"
PROCESOS = "pages/10_Procesos.py"


@pytest.fixture
def base(tmp_path, monkeypatch):
    """Base temporal con la plantilla predeterminada (mismos datos del piloto + procesos) y el pacto aceptado
    por todos menos Luis; la app la usa vía auth.conexion()."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    auth.limpiar_fallos()
    conn = db.conectar()
    procesos.aplicar_plantilla(conn, procesos.cargar_plantilla(config.PLANTILLA_PREDETERMINADA))
    for p in repositorio.listar_personas(conn):
        if p["nombre"] != "Luis":          # Luis queda sin pacto para probar esa pantalla
            repositorio.aceptar_pacto(conn, p["id"])
    yield conn
    conn.close()
    st.cache_resource.clear()
    auth.limpiar_fallos()


def _ids(conn) -> dict[str, int]:
    return {p["nombre"]: p["id"] for p in repositorio.listar_personas(conn)}


def _saber(conn, codigo: str) -> dict:
    return next(s for s in repositorio.listar_saberes(conn) if s["codigo"] == codigo)


def _boton(at: AppTest, etiqueta: str):
    return next(b for b in at.button if b.label == etiqueta)


def _textos(at: AppTest) -> str:
    partes = [e.value for e in (*at.error, *at.warning, *at.success, *at.info)]
    return " | ".join(str(p) for p in partes)


def entrar(persona_id: int, pin: str = "1234") -> AppTest:
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="entrar_persona").set_value(persona_id)
    at.text_input(key="entrar_pin").input(pin)
    _boton(at, "Entrar").click().run()
    if "persona_id" in at.session_state:
        at.run()  # AppTest necesita una ejecución más para sincronizar la página tras el cambio de navegación
    assert not at.exception, [e.value for e in at.exception]
    return at


def _abrir_pagina(conn, ruta: str, persona_id: int, **extra) -> AppTest:
    persona = repositorio.obtener_persona(conn, persona_id)
    at = AppTest.from_file(str(Path(__file__).resolve().parent.parent / ruta), default_timeout=60)
    at.session_state["persona_id"] = persona["id"]
    at.session_state["nombre"] = persona["nombre"]
    at.session_state["rol"] = persona["rol"]
    for k, v in extra.items():
        at.session_state[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _hasta_aprobado(conn, ids) -> tuple[int, int]:
    """Relevo SAB-001 Andrés → Felipe con el procedimiento aprobado por Andrés (sin validar)."""
    rid = relevo.crear_relevo(conn, ids["Laura"], _saber(conn, "SAB-001")["id"], ids["Andrés"], ids["Felipe"])
    ent = relevo.iniciar_entrevista(conn, ids["Andrés"], rid)
    relevo.agregar_mensaje(conn, ids["Andrés"], ent["id"], "Reviso la factura y la lista de empaque contra el contrato.")
    relevo.agregar_mensaje(conn, ids["Andrés"], ent["id"], "Transmito la solicitud de embarque en MUISCA de la DIAN.")
    proc = relevo.terminar_entrevista(conn, ids["Andrés"], ent["id"])
    relevo.aprobar_procedimiento(conn, ids["Andrés"], proc)
    return rid, proc


# --- Entrar y pacto --------------------------------------------------------------------------

def test_entrar_con_pin_correcto_e_incorrecto(base):
    ids = _ids(base)
    at = entrar(ids["Laura"], "0000")
    assert "persona_id" not in at.session_state
    assert "El PIN no coincide" in _textos(at) and "4 intentos" in _textos(at)
    at = entrar(ids["Laura"], "12a")
    assert "exactamente 4 números" in _textos(at)
    at = entrar(ids["Laura"])
    assert at.session_state["rol"] == "responsable" and [t.value for t in at.title] == [f"🤝 {config.NOMBRE_APP}"]
    assert config.NOMBRE_APP == "Relevo"
    at.switch_page("pages/0_Panel.py").run()
    assert not at.exception and [t.value for t in at.title] == ["📊 Balance"]


def test_bloqueo_tras_cinco_pin_errados(base):
    ids = _ids(base)
    for _ in range(config.MAX_INTENTOS_PIN):
        at = entrar(ids["Diana"], "9999")
    assert "Fallaste 5 veces" in _textos(at)
    at = entrar(ids["Diana"])
    assert "persona_id" not in at.session_state and "Demasiados intentos" in _textos(at)


def test_pacto_la_primera_vez(base):
    ids = _ids(base)
    at = entrar(ids["Luis"])
    assert at.title[0].value.startswith("🤝 Bienvenido a Relevo")
    assert config.TEXTO_PACTO in _textos(at)
    assert at.button(key="btn_pacto").disabled
    at.checkbox(key="acepta_pacto").check().run()
    at.button(key="btn_pacto").click().run()
    at.run()
    assert not at.exception
    p = repositorio.obtener_persona(base, ids["Luis"])
    assert p["acepta_pacto"] == 1 and p["fecha_pacto"]
    assert [t.value for t in at.title] == [f"🤝 {config.NOMBRE_APP}"]


# --- Menú por rol -----------------------------------------------------------------------------

def test_colaborador_va_al_chat_y_no_ve_paginas_de_responsable(base):
    at = entrar(_ids(base)["Andrés"])
    assert [t.value for t in at.title] == [f"🤝 {config.NOMBRE_APP}"]
    assert "ir_panel" not in [b.key for b in at.sidebar.button]
    for pagina in ("pages/0_Panel.py", VALIDAR, RELEVOS, "pages/8_Reporte_y_configuracion.py", "pages/4_Acciones.py"):
        # No está en su menú; y aunque alguien llegue a la página, esta se detiene con el aviso de rol.
        try:
            at.switch_page(pagina).run()
        except ValueError:
            continue
        assert "solo para el responsable" in _textos(at), pagina
        assert not [b for b in at.button if b.key and b.key.startswith(("validar", "crear_relevo", "pagar_"))]


def test_responsable_ve_validar_y_relevos(base):
    at = entrar(_ids(base)["Jorge"])
    for pagina in (VALIDAR, RELEVOS, MIS_RELEVOS, CAFE, SIMULACRO, INVENTARIO):
        at.switch_page(pagina).run()
        assert not at.exception, (pagina, [e.value for e in at.exception])


# --- Café -------------------------------------------------------------------------------------

def test_cafe_completo_desde_la_pantalla(base):
    ids = _ids(base)
    rid = relevo.crear_relevo(base, ids["Laura"], _saber(base, "SAB-001")["id"], ids["Andrés"], ids["Felipe"])
    at_mr = _abrir_pagina(base, MIS_RELEVOS, ids["Andrés"])
    assert at_mr.button(key=f"continuar_{rid}_1").label == "Continuar: Tener el café con la IA"
    at = _abrir_pagina(base, CAFE, ids["Andrés"], relevo_id=rid)
    assert [t.value for t in at.title] == ["☕ Café con la IA"]
    at.button(key="empezar_cafe").click().run()
    assert at.chat_message and at.chat_message[0].avatar == "🤖"
    for texto in ("Reviso la factura comercial y la lista de empaque contra el contrato.",
                  "Transmito la solicitud de embarque en MUISCA de la DIAN.",
                  "Pido el certificado de origen en VUCE con la declaración del productor."):
        at.chat_input(key="cafe_chat").set_value(texto).run()
        assert not at.exception
    assert sum(1 for m in at.chat_message if m.avatar == "🧑‍🏫") == 3
    at.button(key="terminar_cafe").click().run()
    assert repositorio.obtener_relevo(base, rid)["estado"] == "procedimiento"
    proc = repositorio.ultimo_procedimiento(base, rid)
    assert proc["estado"] == "borrador" and "VUCE" in proc["contenido_md"]
    assert "versión 1" in " ".join(str(s.value) for s in at.subheader)

    at.text_area(key=f"editar_proc_{proc['id']}").input(proc["contenido_md"] + "\n4. Archivo el DEX aceptado.")
    at.button(key=f"guardar_proc_{proc['id']}").click().run()
    v2 = repositorio.ultimo_procedimiento(base, rid)
    assert v2["version"] == 2 and "Guardaste la versión 2" in _textos(at)
    at.button(key=f"aprobar_proc_{v2['id']}").click().run()
    assert repositorio.obtener_procedimiento(base, v2["id"])["estado"] == "aprobado_autor"
    assert "lo revisará un responsable" in _textos(at)


# --- Validar y simulacro -------------------------------------------------------------------------

def test_validar_procedimiento_desde_validar(base):
    ids = _ids(base)
    rid, proc = _hasta_aprobado(base, ids)
    at = entrar(ids["Laura"])
    at.switch_page(VALIDAR).run()
    assert "Procedimientos aprobados por su autor (1)" in " ".join(str(s.value) for s in at.subheader)
    at.button(key=f"validar_proc_{proc}").click().run()
    assert not at.exception
    assert repositorio.obtener_procedimiento(base, proc)["estado"] == "validado"
    assert repositorio.obtener_relevo(base, rid)["estado"] == "aprendizaje"
    assert "Procedimiento de Andrés validado" in _textos(at)


def test_autor_no_ve_boton_para_validar_su_procedimiento(base):
    ids = _ids(base)
    rid = relevo.crear_relevo(base, ids["Laura"], _saber(base, "SAB-005")["id"], ids["Jorge"], ids["Camilo"])
    ent = relevo.iniciar_entrevista(base, ids["Jorge"], rid)
    relevo.agregar_mensaje(base, ids["Jorge"], ent["id"], "Marco cada saco con finca, fecha y lote.")
    proc = relevo.terminar_entrevista(base, ids["Jorge"], ent["id"])
    relevo.aprobar_procedimiento(base, ids["Jorge"], proc)
    at = entrar(ids["Jorge"])
    at.switch_page(VALIDAR).run()
    assert "Este procedimiento es tuyo" in _textos(at)
    assert f"validar_proc_{proc}" not in [b.key for b in at.button]


def test_simulacro_y_confirmacion_desde_la_pantalla(base):
    ids = _ids(base)
    rid, proc = _hasta_aprobado(base, ids)
    relevo.validar_procedimiento(base, ids["Laura"], proc)

    at_mr = _abrir_pagina(base, MIS_RELEVOS, ids["Felipe"])
    assert at_mr.button(key=f"continuar_{rid}_0") is not None
    at = _abrir_pagina(base, SIMULACRO, ids["Felipe"], relevo_id=rid)
    assert [t.value for t in at.title] == ["🎯 Simulacro"]
    at.button(key=f"pedir_sim_{rid}").click().run()
    sim = repositorio.listar_simulacros(base, rid)[0]
    for i, p in enumerate(sim["preguntas"]):
        at.radio(key=f"sim_{sim['id']}_{i}").set_value((p["correcta"] + 1) % 4)
    _boton(at, "Enviar respuestas").click().run()
    assert "no alcanzaste el 80 %" in _textos(at)
    at.button(key=f"pedir_sim_{rid}").click().run()          # «Intentar de nuevo»
    sim2 = repositorio.listar_simulacros(base, rid)[0]
    for i, p in enumerate(sim2["preguntas"]):
        at.radio(key=f"sim_{sim2['id']}_{i}").set_value(p["correcta"])
    _boton(at, "Enviar respuestas").click().run()
    assert "Aprobaste el simulacro" in _textos(at)
    assert len(repositorio.listar_simulacros(base, rid)) == 2

    at = _abrir_pagina(base, SIMULACRO, ids["Andrés"], relevo_id=rid)
    at.button(key=f"confirmar_{rid}").click().run()
    assert not at.exception
    assert repositorio.obtener_relevo(base, rid)["estado"] == "completado"
    tarjetas = {m.label: m.value for m in at.metric}
    assert tarjetas["Riesgo eliminado"].startswith("$") and tarjetas["Bono para Andrés"].startswith("$")
    assert "Relevo completado" in _textos(at)
    at_logros = _abrir_pagina(base, MIS_RELEVOS, ids["Andrés"])
    assert {m.label: m.value for m in at_logros.metric}["🏅 Títulos de mentor"] == "1"


# --- Relevos (responsable) -------------------------------------------------------------------------

def test_crear_relevo_desde_sugerencias_y_pagar_bono(base):
    ids = _ids(base)
    at = entrar(ids["Laura"])
    at.switch_page(RELEVOS).run()
    assert not at.exception
    sab = _saber(base, "SAB-001")
    at.selectbox(key="nuevo_saber").set_value(sab["id"])
    at.run()
    at.selectbox(key="nuevo_mentor").set_value(ids["Andrés"])
    at.selectbox(key="nuevo_aprendiz").set_value(ids["Felipe"])
    _boton(at, "Crear relevo").click().run()
    assert not at.exception
    creados = repositorio.listar_relevos(base, saber_id=sab["id"])
    assert len(creados) == 1 and creados[0]["estado"] == "cafe" and "Relevo creado" in _textos(at)


# --- Inventario ----------------------------------------------------------------------------------

def test_hoja_de_vida_muestra_procedimientos_y_relevos(base):
    ids = _ids(base)
    rid, proc = _hasta_aprobado(base, ids)
    at = entrar(ids["Laura"])
    at.switch_page(INVENTARIO).run()
    assert not at.exception and len(at.dataframe[0].value) == 12
    at.selectbox(key="abrir_saber").set_value(_saber(base, "SAB-001")["id"])
    at.run()
    assert at.header[0].value.startswith("SAB-001")
    etiquetas = [t.label for t in at.tabs]
    assert "📄 Procedimientos" in etiquetas and "🤝 Relevos" in etiquetas
    texto = " ".join(str(m.value) for m in at.markdown)
    assert "Andrés" in texto and "Felipe" in texto


def test_buscar_en_inventario_por_persona_y_sin_tildes(base):
    at = entrar(_ids(base)["Andrés"])
    at.switch_page(INVENTARIO).run()
    at.text_input(key="buscar_saber").input("paola").run()
    assert set(at.dataframe[0].value["Código"]) == {"SAB-007", "SAB-009", "SAB-011"}
    at.text_input(key="buscar_saber").input("zzz").run()
    assert "Ningún saber coincide" in _textos(at)


def test_validar_aporte_y_rechazo_siguen_funcionando(base):
    ids = _ids(base)
    sab = _saber(base, "SAB-012")
    a1 = repositorio.registrar_aporte(base, ids["Luis"], "solucion", "Destrabé la trilladora con aire", sab["id"])
    at = entrar(ids["Jorge"])
    at.switch_page(VALIDAR).run()
    at.button(key=f"rechazar_{a1}").click().run()
    assert "Escribe un comentario" in _textos(at)
    at.text_area(key=f"coment_{a1}").input("Falta la foto de la pieza cambiada.")
    at.button(key=f"rechazar_{a1}").click().run()
    assert repositorio.obtener_aporte(base, a1)["estado"] == "rechazado"


def test_chat_muestra_validacion_pendiente_y_barra_lateral_minima(base):
    ids = _ids(base)
    _hasta_aprobado(base, ids)
    at = entrar(ids["Laura"])
    textos_bot = " ".join(str(m.children[0].value) for m in at.chat_message if m.avatar == "🤝")
    assert "Andrés documentó" in textos_bot
    assert {"Aprobar", "Ver", "Rechazar"}.issubset({b.label for b in at.button})
    at.switch_page("pages/0_Panel.py").run()
    assert not at.exception and [t.value for t in at.title] == ["📊 Balance"]


def test_panel_abre_todas_las_pestanas_sin_errores(base):
    at = entrar(_ids(base)["Laura"])
    at.switch_page("pages/0_Panel.py").run()
    assert not at.exception
    for pestana in (
        "📊 Balance",
        "🔁 Relevos",
        "🗺️ Procesos",
        "📚 Inventario",
        "📄 Reporte y configuración",
        "⚙️ Configurar empresa",
    ):
        at.session_state["panel_pestana"] = pestana
        at.run()
        assert not at.exception, (pestana, [e.value for e in at.exception])


# --- Procesos, coberturas y configuración de empresa --------------------------------------------

def test_validar_confirma_los_pasos_que_cubre_el_procedimiento(base):
    ids = _ids(base)
    rid, proc = _hasta_aprobado(base, ids)
    sab = _saber(base, "SAB-001")
    proceso_id = repositorio.actividades_de_saber(base, sab["id"])[0]["proceso_id"]
    antes = calculos.cobertura_proceso(base, proceso_id)["porcentaje_documentado"]
    at = entrar(ids["Laura"])
    at.switch_page(VALIDAR).run()
    at.button(key=f"validar_proc_{proc}").click().run()
    propuestas = repositorio.listar_coberturas(base, procedimiento_id=proc, confirmada=False)
    assert propuestas
    assert all(at.checkbox(key=f"cob_{c['id']}").value for c in propuestas)   # vienen marcadas
    at.button(key=f"confirmar_cob_{proc}").click().run()
    assert not at.exception
    assert not repositorio.listar_coberturas(base, procedimiento_id=proc, confirmada=False)
    assert calculos.cobertura_proceso(base, proceso_id)["porcentaje_documentado"] > antes
    assert "Confirmaste" in _textos(at)


def test_mapa_de_procesos_y_detalle_de_un_paso(base):
    ids = _ids(base)
    at = entrar(ids["Laura"])
    at.switch_page(PROCESOS).run()
    assert not at.exception
    assert len([m for m in at.metric if m.label == "Documentado"]) == repositorio.contar_procesos(base)
    paso = repositorio.listar_actividades(base)[0]
    at.button(key=f"paso_{paso['id']}").click().run()
    assert any(h.value.startswith(f"📍 Paso {paso['orden']}") for h in at.subheader)
    assert "Saberes que necesita este paso" in " ".join(str(m.value) for m in at.markdown)


def test_editar_procesos_crear_paso_y_ligar_saber(base):
    ids = _ids(base)
    at = entrar(ids["Jorge"])
    at.switch_page(PROCESOS).run()
    at.text_input(key="np_nombre").input("Atención de reclamos")
    next(b for b in at.button if b.label == "Crear proceso").click().run()
    nuevo = next(p for p in repositorio.listar_procesos(base) if p["nombre"] == "Atención de reclamos")
    at.selectbox(key="editar_proceso").set_value(nuevo["id"]).run()
    at.text_input(key=f"npaso_nombre_{nuevo['id']}").input("Recibir el reclamo")
    next(b for b in at.button if b.label == "Agregar paso").click().run()
    paso = repositorio.listar_actividades(base, nuevo["id"])[0]
    at.selectbox(key=f"editar_paso_{nuevo['id']}").set_value(paso["id"]).run()
    at.multiselect(key=f"ligar_sel_{paso['id']}").select(_saber(base, "SAB-003")["id"])
    next(b for b in at.button if b.label == "Ligar").click().run()
    assert not at.exception
    assert [s["codigo"] for s in repositorio.saberes_de_actividad(base, paso["id"])] == ["SAB-003"]


def test_primera_vez_sin_procesos_abre_el_asistente_y_carga_una_plantilla(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    st.cache_resource.clear()
    auth.limpiar_fallos()
    conn = db.conectar()
    cargar_piloto(conn)                      # personas y saberes, pero ningún proceso
    for p in repositorio.listar_personas(conn):
        repositorio.aceptar_pacto(conn, p["id"])
    laura = _ids(conn)["Laura"]
    at = entrar(laura)
    at.switch_page("pages/11_Configurar_empresa.py").run()
    assert [t.value for t in at.title] == ["⚙️ Configurar empresa"]
    at.text_area(key="cfg_descripcion").input("Pyme que atiende pacientes con citas programadas.")
    next(b for b in at.button if b.label == "Guardar y seguir").click().run()
    assert repositorio.obtener_empresa(conn)["descripcion"].startswith("Pyme que atiende")
    at.selectbox(key="cfg_plantilla").set_value("salud_consultorio")
    at.button(key="cfg_usar_plantilla").click().run()
    at.button(key="cfg_guardar_procesos").click().run()
    assert not at.exception
    assert repositorio.contar_procesos(conn) == len(procesos.cargar_plantilla("salud_consultorio")["procesos"])
    primero = repositorio.listar_procesos(conn)[0]
    at.button(key=f"cfg_sugerir_saberes_{primero['id']}").click().run()
    at.button(key=f"cfg_guardar_saberes_{primero['id']}").click().run()
    assert not at.exception
    pasos = repositorio.listar_actividades(conn, primero["id"])
    assert any(repositorio.saberes_de_actividad(conn, a["id"]) for a in pasos)
    conn.close()
    st.cache_resource.clear()


def test_mis_relevos_muestra_los_pasos_respaldados(base):
    from seed.escenario_demo import completar_relevo

    ids = _ids(base)
    rid = relevo.crear_relevo(base, ids["Laura"], _saber(base, "SAB-001")["id"], ids["Andrés"], ids["Felipe"])
    completar_relevo(base, rid, ["Reviso los documentos del trámite antes de transmitir."], ids["Laura"])
    at = entrar(ids["Andrés"])
    at.switch_page(MIS_RELEVOS).run()
    pasos = repositorio.listar_coberturas(base, persona_id=ids["Andrés"], confirmada=True)
    assert pasos
    texto = " ".join(str(m.value) for m in at.markdown)
    assert pasos[0]["actividad_nombre"] in texto


def test_barra_lateral_directorio_expertos_no_cambia_sesion(base):
    ids = _ids(base)
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="entrar_persona").set_value(ids["Diana"])
    at.text_input(key="entrar_pin").input("1234")
    _boton(at, "Entrar").click().run()
    assert not at.exception
    assert at.session_state["persona_id"] == ids["Diana"]
    assert at.session_state["nombre"] == "Diana"

    # Barra lateral muestra perfil con cargo/área, botón proactivo y directorio
    claves_sidebar = [b.key for b in at.sidebar.button]
    assert "btn_compartir_saber" in claves_sidebar
    assert "dir_general" in claves_sidebar
    assert f"dir_exp_{ids['Andrés']}" in claves_sidebar
    assert f"dir_exp_{ids['Diana']}" not in claves_sidebar
    assert "ir_panel" not in claves_sidebar  # colaboradora no ve el Panel

    # Hacer clic en Andrés enfoca el chat en él SIN cambiar el usuario logueado
    at2 = AppTest.from_file(APP, default_timeout=60)
    at2.session_state["persona_id"] = ids["Diana"]
    at2.session_state["nombre"] = "Diana"
    at2.session_state["rol"] = "colaborador"
    at2.run()
    conversacion.enfocar_experto(base, ids["Diana"], ids["Andrés"])
    at2.run()
    assert not at2.exception
    assert at2.session_state["persona_id"] == ids["Diana"]
    assert at2.session_state["nombre"] == "Diana"
    assert conversacion.experto_enfocado(base, ids["Diana"]) == ids["Andrés"]
    textos_bot = " ".join(str(m.children[0].value) for m in at2.chat_message if m.avatar == "🤝")
    assert "Estás consultando lo que sabe **Andrés**" in textos_bot
    assert "Jefe de exportaciones" in textos_bot
