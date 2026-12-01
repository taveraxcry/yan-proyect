"""Pruebas del orquestador del chat (core/conversacion.py), sin internet, con el escenario de la plantilla
predeterminada: café de Andrés, aprobación de Laura, simulacro de Felipe, confirmación y celebración,
preguntas libres y lagunas, preguntas del gerente y prioridad de temas."""
from __future__ import annotations

import pytest

from core import calculos, config, conversacion, db, relevo, repositorio


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    conexion = db.conectar()
    from seed.escenario_demo import cargar_escenario

    cargar_escenario(conexion, "cafe_exportadora")
    yield conexion
    conexion.close()


def _id(conn, nombre):
    return next(p["id"] for p in repositorio.listar_personas(conn) if p["nombre"] == nombre)


def _botones(mensajes):
    return [b["accion"].split(":")[0] for b in (mensajes[-1]["botones"] if mensajes else [])]


def _pulsar(conn, persona, accion, mensajes=None):
    """Pulsa un botón por su acción (o prefijo) entre los del último mensaje del bot."""
    ultimos = mensajes if mensajes is not None else conversacion.historial(conn, persona)
    boton = next(b for b in ultimos[-1]["botones"] if b["accion"] == accion or b["accion"].startswith(accion + ":"))
    return conversacion.responder(conn, persona, accion=boton["accion"], etiqueta=boton["texto"])


def _texto(mensajes):
    return " ".join(m["texto"] for m in mensajes)


RESPUESTAS = [
    "Primero reviso la factura comercial y la lista de empaque contra el contrato de venta.",
    "Transmito la solicitud de autorización de embarque en MUISCA de la DIAN.",
    "Pido el certificado de origen en VUCE con la declaración del productor.",
]


def _cafe_de_andres(conn, aprobar=True):
    andres = _id(conn, "Andrés")
    m = conversacion.abrir(conn, andres)
    assert "¿Me regalas 5 minutos" in _texto(m) and _botones(m) == ["cafe_si", "cafe_no"]
    m = _pulsar(conn, andres, "cafe_si", m)
    for r in RESPUESTAS:
        m = conversacion.responder(conn, andres, texto=r)
        assert _botones(m) == ["cafe_terminar"]
    m = _pulsar(conn, andres, "cafe_terminar", m)
    assert "Esto es lo que entendí" in _texto(m) and _botones(m) == ["cafe_bien", "cafe_corregir"]
    if aprobar:
        m = _pulsar(conn, andres, "cafe_bien", m)
        assert "Quedó con tu nombre" in _texto(m)
    return m


# --- Café ---------------------------------------------------------------------------------------

def test_cafe_propuesto_al_mentor_y_procedimiento_aprobado(conn):
    _cafe_de_andres(conn)
    rid = repositorio.listar_relevos(conn, persona_id=_id(conn, "Andrés"), estado="procedimiento")[0]["id"]
    assert repositorio.ultimo_procedimiento(conn, rid)["estado"] == "aprobado_autor"
    assert len([m for m in repositorio.listar_mensajes(conn, repositorio.entrevista_de_relevo(conn, rid)["id"])
                if m["autor"] == "persona"]) == 3


def test_corregir_genera_version_nueva(conn):
    andres = _id(conn, "Andrés")
    m = _cafe_de_andres(conn, aprobar=False)
    m = _pulsar(conn, andres, "cafe_corregir", m)
    assert "Escríbeme qué cambio" in _texto(m)
    m = conversacion.responder(conn, andres, texto="Falta decir que guardo copia del DEX aceptado.")
    rid = repositorio.listar_relevos(conn, persona_id=andres, estado="procedimiento")[0]["id"]
    assert repositorio.ultimo_procedimiento(conn, rid)["version"] == 2
    assert "Así quedó" in _texto(m) and _botones(m) == ["cafe_bien", "cafe_corregir"]


def test_ahora_no_pospone_hasta_la_proxima_entrada(conn):
    andres = _id(conn, "Andrés")
    m = conversacion.abrir(conn, andres)
    _pulsar(conn, andres, "cafe_no", m)
    assert conversacion.abrir(conn, andres) == [] or "¿Me regalas" not in _texto(conversacion.abrir(conn, andres))
    conversacion.al_entrar(conn, andres)
    assert "¿Me regalas 5 minutos" in _texto(conversacion.abrir(conn, andres))


# --- Aprobación ---------------------------------------------------------------------------------

def test_aprobacion_del_responsable_con_coberturas(conn):
    _cafe_de_andres(conn)
    laura = _id(conn, "Laura")
    m = conversacion.abrir(conn, laura)
    assert "Andrés documentó" in _texto(m) and _botones(m) == ["aprobar", "ver", "rechazar"]
    m = _pulsar(conn, laura, "ver", m)
    assert "Esto escribió Andrés" in _texto(m)
    m = _pulsar(conn, laura, "aprobar", m)
    assert "✅ Aprobado" in _texto(m) and "El riesgo de la empresa bajó" in _texto(m)
    assert "cubre el paso" in m[-1]["texto"] and _botones(m) == ["cob_si", "cob_no"]
    while _botones(m) == ["cob_si", "cob_no"]:
        m = _pulsar(conn, laura, "cob_si", m)
    assert "Ya no tienes nada pendiente por aprobar" in _texto(m)
    assert not repositorio.listar_coberturas(conn, confirmada=False)
    assert repositorio.listar_relevos(conn, persona_id=_id(conn, "Felipe"), estado="aprendizaje")


def test_rechazar_pide_comentario_y_el_mentor_lo_ve(conn):
    _cafe_de_andres(conn)
    laura, andres = _id(conn, "Laura"), _id(conn, "Andrés")
    m = conversacion.abrir(conn, laura)
    m = _pulsar(conn, laura, "rechazar", m)
    assert "¿Qué le digo a Andrés" in _texto(m)
    m = conversacion.responder(conn, laura, texto="Agrega qué hacer si la DIAN rechaza el DEX.")
    assert "le pedí a Andrés que lo ajuste" in _texto(m)
    conversacion.al_entrar(conn, andres)
    m = conversacion.abrir(conn, andres)
    assert "Agrega qué hacer si la DIAN rechaza el DEX" in _texto(m) and _botones(m) == ["cafe_bien", "cafe_corregir"]


def test_nadie_aprueba_lo_propio(conn):
    laura, jorge, luis = _id(conn, "Laura"), _id(conn, "Jorge"), _id(conn, "Luis")
    saber = next(s for s in repositorio.listar_saberes(conn) if s["codigo"] == "SAB-005")
    rid = relevo.crear_relevo(conn, laura, saber["id"], jorge, luis)
    ent = relevo.iniciar_entrevista(conn, jorge, rid)
    relevo.agregar_mensaje(conn, jorge, ent["id"], "Marco cada saco con finca, fecha y lote.")
    proc = relevo.terminar_entrevista(conn, jorge, ent["id"])
    relevo.aprobar_procedimiento(conn, jorge, proc)
    assert "documentó" not in _texto(conversacion.abrir(conn, jorge))     # Jorge no aprueba lo suyo
    assert "Jorge documentó" in _texto(conversacion.abrir(conn, laura))


# --- Simulacro, confirmación y celebración ------------------------------------------------------------

def _hasta_aprobado_por_laura(conn):
    _cafe_de_andres(conn)
    laura = _id(conn, "Laura")
    m = conversacion.abrir(conn, laura)
    m = _pulsar(conn, laura, "aprobar", m)
    while _botones(m) == ["cob_si", "cob_no"]:
        m = _pulsar(conn, laura, "cob_si", m)


def test_simulacro_del_aprendiz_y_confirmacion_del_mentor(conn):
    _hasta_aprobado_por_laura(conn)
    felipe, andres = _id(conn, "Felipe"), _id(conn, "Andrés")
    m = conversacion.abrir(conn, felipe)
    assert "¿Lo leemos?" in _texto(m) and _botones(m) == ["leer", "mas_tarde"]
    m = _pulsar(conn, felipe, "leer", m)
    assert "Esto explicó Andrés" in _texto(m) and "prueba" in _botones(m)
    m = _pulsar(conn, felipe, "prueba", m)
    rid = repositorio.listar_relevos(conn, persona_id=felipe, estado="simulacro")[0]["id"]

    # Primer intento: todo mal → no aprueba y ofrece repetir.
    sim = repositorio.listar_simulacros(conn, rid)[0]
    for p in sim["preguntas"]:
        assert _botones(m) == ["op", "op", "op", "op"]
        m = conversacion.responder(conn, felipe, accion=f"op:{(p['correcta'] + 1) % 4}", etiqueta="x")
    assert "Sacaste 0 %" in _texto(m) and "prueba" in _botones(m)

    # Segundo intento: todo bien.
    m = _pulsar(conn, felipe, "prueba", m)
    sim = repositorio.listar_simulacros(conn, rid)[0]
    for p in sim["preguntas"]:
        m = conversacion.responder(conn, felipe, accion=f"op:{p['correcta']}", etiqueta="x")
    assert "¡Aprobaste con 100 %!" in _texto(m) and "Andrés" in _texto(m)

    m = conversacion.abrir(conn, andres)
    assert "¿Viste a Felipe hacer la tarea de verdad?" in _texto(m) and _botones(m) == ["confirmar_si", "confirmar_no"]
    m = _pulsar(conn, andres, "confirmar_si", m)
    celebracion = next(x for x in m if "Mentor" in x["texto"])
    assert "Tu bono" in celebracion["texto"] and celebracion["extra"]["certificado_relevo"] == rid
    assert repositorio.obtener_relevo(conn, rid)["estado"] == "completado"
    assert "Ya sabes" in _texto(conversacion.abrir(conn, felipe))           # celebración del aprendiz
    assert "Ya sabes" not in _texto(conversacion.abrir(conn, felipe))       # una sola vez


# --- Modo libre -----------------------------------------------------------------------------------------

def test_pregunta_libre_cita_al_autor_y_utilidad(conn):
    _hasta_aprobado_por_laura(conn)
    diana = _id(conn, "Diana")
    m = conversacion.responder(conn, diana, texto="¿Cuáles son los pasos para tramitar la exportación (dex y certificado de origen)?")
    assert "Esto lo explicó Andrés" in _texto(m) and _botones(m) == ["util_si", "util_no"]
    m = _pulsar(conn, diana, "util_no", m)
    assert "Gracias por decirme" in _texto(m)
    assert repositorio.listar_consultas(conn, diana)[0]["es_laguna"] == 1


def test_laguna_le_pregunta_al_experto_y_crea_el_relevo(conn):
    diana = _id(conn, "Diana")
    m = conversacion.responder(conn, diana, texto="¿Cómo califico una taza con el protocolo SCA?")
    assert "Todavía no tengo eso documentado, pero **Marcela (Catadora)**" in _texto(m)
    nuevo = repositorio.listar_relevos(conn, persona_id=diana, estado="cafe")
    assert nuevo and nuevo[0]["mentor_nombre"] == "Marcela" and nuevo[0]["saber_codigo"] == "SAB-002"
    assert "¿Me regalas 5 minutos" in _texto(conversacion.abrir(conn, _id(conn, "Marcela")))


def test_preguntas_del_responsable_sobre_la_empresa(conn):
    laura = _id(conn, "Laura")
    m = conversacion.responder(conn, laura, texto="¿Qué tengo en riesgo?")
    total = calculos.formato_pesos(calculos.indicadores_empresa(conn)["capital_riesgo_total"])
    assert total in _texto(m) and _botones(m) == ["panel"]
    m = conversacion.responder(conn, laura, texto="¿Quién es indispensable?")
    assert "Si se va" in _texto(m) and _botones(m) == ["panel"]
    # Un colaborador que pregunta lo mismo no recibe datos de la empresa.
    m = conversacion.responder(conn, _id(conn, "Diana"), texto="¿Qué tengo en riesgo?")
    assert "panel" not in _botones(m)


# --- Prioridad -------------------------------------------------------------------------------------------

def test_prioridad_aprobacion_antes_que_cafe_y_luego_ofrece_el_siguiente(conn):
    laura, jorge, luis = _id(conn, "Laura"), _id(conn, "Jorge"), _id(conn, "Luis")
    _cafe_de_andres(conn)                                       # pendiente de aprobar
    saber = next(s for s in repositorio.listar_saberes(conn) if s["codigo"] == "SAB-005")
    relevo.crear_relevo(conn, laura, saber["id"], jorge, luis)   # café pendiente para Jorge
    m = conversacion.abrir(conn, jorge)
    assert "Andrés documentó" in _texto(m)                       # aprobación primero
    m = _pulsar(conn, jorge, "aprobar", m)
    while _botones(m) == ["cob_si", "cob_no"]:
        m = _pulsar(conn, jorge, "cob_si", m)
    assert _botones(m) == ["siguiente", "libre"] and m[-1]["botones"][0]["texto"] == "☕ Tomarnos el café"
    m = _pulsar(conn, jorge, "siguiente", m)
    assert "¿Me regalas 5 minutos" in _texto(m)


def test_saludo_libre_sin_pendientes(conn):
    m = conversacion.abrir(conn, _id(conn, "Diana"))
    assert "Pregúntame cómo se hace" in _texto(m)
    assert len(m[-1]["botones"]) == 3
    assert all(b["accion"].startswith("sugerencia:") for b in m[-1]["botones"])
    assert conversacion.abrir(conn, _id(conn, "Diana")) == []    # no repite el saludo


# --- Conversación natural, directorio de expertos y aporte proactivo -------------------------------------

def test_saludo_y_pregunta_en_cafe_no_queman_turno_ni_cierran(conn):
    andres = _id(conn, "Andrés")
    m = conversacion.abrir(conn, andres)
    m = _pulsar(conn, andres, "cafe_si", m)

    # Saludo corto ("HOLA") no quema turno ni ofrece cerrar
    m_hola = conversacion.responder(conn, andres, texto="HOLA")
    assert _botones(m_hola) == []
    assert "hola" in _texto(m_hola).lower()

    # Pregunta del mentor tampoco quema turno ni cierra
    m_preg = conversacion.responder(conn, andres, texto="¿Cómo se saca un certificado de origen?")
    assert _botones(m_preg) == []
    assert "documentado" in _texto(m_preg).lower()

    # Ahora una respuesta técnica real sí habilita el botón de terminar
    m_ok = conversacion.responder(
        conn, andres, texto="Primero reviso la factura comercial definitiva y el peso neto en bodega."
    )
    assert _botones(m_ok) == ["cafe_terminar"]


def test_directorio_enfoca_experto_sin_cambiar_usuario_y_sugiere_temas(conn):
    diana = _id(conn, "Diana")
    andres = _id(conn, "Andrés")
    m = conversacion.enfocar_experto(conn, diana, andres)
    assert conversacion.experto_enfocado(conn, diana) == andres
    assert "Estás consultando lo que sabe **Andrés**" in _texto(m)
    assert "Jefe de exportaciones" in _texto(m)
    assert 1 <= len(m[-1]["botones"]) <= 4
    assert all(b["accion"].startswith("consultar_saber:") for b in m[-1]["botones"])

    # Volver al chat general limpia el filtro
    m_gen = conversacion.limpiar_experto(conn, diana)
    assert conversacion.experto_enfocado(conn, diana) is None
    assert "chat general" in _texto(m_gen).lower()


def test_compartir_algo_que_se_guarda_procedimiento_con_autoria(conn):
    diana = _id(conn, "Diana")
    laura = _id(conn, "Laura")
    m = conversacion.iniciar_aporte_libre(conn, diana)
    assert "compartir lo que sabes" in _texto(m).lower()

    m = conversacion.responder(
        conn, diana,
        texto="Para controlar el inventario de bodega cuento los sacos por lote y verifico la humedad cada mañana.",
    )
    assert _botones(m) == ["aporte_terminar"]
    m = _pulsar(conn, diana, "aporte_terminar", m)
    assert "Esto es lo que entendí" in _texto(m)
    assert _botones(m) == ["aporte_bien", "aporte_corregir"]

    m = _pulsar(conn, diana, "aporte_bien", m)
    assert "a tu nombre" in _texto(m).lower()

    # Entra a la cola de aprobación de Laura con autoría de Diana
    pendientes = relevo.procedimientos_por_validar(conn)
    assert any(p["autor_id"] == diana and p["estado"] == "aprobado_autor" for p in pendientes)
    m_laura = conversacion.abrir(conn, laura)
    assert "Diana documentó" in _texto(m_laura)


# --- Especialistas de Negocios Internacionales (Exportadora Andina S.A.S.) ------------------------------

def test_especialistas_negocios_internacionales_y_documentacion_en_vivo(tmp_path, monkeypatch):
    from core import especialistas
    from seed.escenario_demo import cargar_escenario

    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    c = db.conectar()
    try:
        assert cargar_escenario(c)  # plantilla predeterminada: negocios_internacionales
        assert repositorio.obtener_empresa(c)["nombre"] == "Exportadora Andina S.A.S."
        esps = especialistas.listar_especialistas(c)
        assert len(esps) == 6
        por_nombre = {e["nombre"]: e for e in esps}
        andres = por_nombre["Andrés Gómez"]
        camila = por_nombre["Camila Restrepo"]

        # Base de conocimiento al arrancar: 14 procedimientos aprobados + 4 en cuarentena (invisibles al chat)
        assert len(repositorio.procedimientos_validados(c)) == 14
        assert len(relevo.procedimientos_por_validar(c)) == 4

        # Andrés tiene procedimiento interno validado -> cita autoría interna
        r_int = conversacion.conversar_con_especialista(c, andres["id"], andres["id"], "¿Cómo tramito el DEX ante la DIAN?")
        assert "📌 Procedimiento interno documentado por Andrés Gómez." in r_int["texto"]

        # Camila también tiene su procedimiento aprobado -> lo cita (nunca 'no sé')
        r_cam = conversacion.conversar_con_especialista(c, andres["id"], camila["id"], "¿Cómo saco un certificado de origen?")
        assert "📌 Procedimiento interno documentado por Camila Restrepo." in r_cam["texto"]
        assert "Todavía no lo tengo" not in r_cam["texto"]

        # Documentar en vivo para Camila: entra en cuarentena; al aprobarlo baja el Capital en Riesgo
        riesgo_antes = calculos.indicadores_empresa(c)["capital_riesgo_total"]
        res_doc = conversacion.documentar_proceso_en_vivo(
            c,
            autor_id=camila["id"],
            texto="Primero radico la declaración juramentada de origen en la DIAN y luego emito el certificado preferencial del TLC.",
        )
        assert res_doc["validado"] is False and res_doc["estado"] == "pendiente_validacion"
        assert calculos.indicadores_empresa(c)["capital_riesgo_total"] == riesgo_antes
        assert res_doc["proc_id"] in {p["id"] for p in relevo.procedimientos_por_validar(c)}
        # Aprobar un proceso en cuarentena de un saber aún sin respaldo baja el Capital en Riesgo
        laura = especialistas.obtener_responsable_panel(c)
        con_respaldo = {p["saber_id"] for p in repositorio.procedimientos_validados(c)}
        sin_respaldo = next(p for p in relevo.procedimientos_por_validar(c) if p["saber_id"] not in con_respaldo)
        res_ap = relevo.aprobar_desde_pendientes(c, laura["id"], sin_respaldo["id"])
        assert res_ap["despues"]["capital_riesgo_total"] < riesgo_antes
    finally:
        c.close()
