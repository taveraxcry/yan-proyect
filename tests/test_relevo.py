"""Pruebas del ciclo del relevo (core/relevo.py), cálculos de Relevo y migración de la base.

Funcionan sin internet: usan core/ia.py en su modo sin internet o el respaldo local de relevo.py.
"""
from __future__ import annotations

import sqlite3

import pytest

from core import bitacora, calculos, config, db, relevo, repositorio
from core.repositorio import ErrorSIGCI


@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    conexion = db.conectar()
    from seed.piloto_cafe import cargar_piloto

    cargar_piloto(conexion)
    yield conexion
    conexion.close()


def _id(conn, nombre):
    return next(p["id"] for p in repositorio.listar_personas(conn) if p["nombre"] == nombre)


def _saber(conn, codigo):
    return next(s for s in repositorio.listar_saberes(conn) if s["codigo"] == codigo)


RESPUESTAS_CAFE = [
    "Primero reviso la factura comercial y la lista de empaque del contenedor contra el contrato de venta.",
    "Luego diligencio la solicitud de autorización de embarque en el sistema MUISCA de la DIAN con la subpartida 0901.",
    "Pido el certificado de origen en VUCE adjuntando la declaración juramentada del productor.",
    "Si la DIAN rechaza el DEX, corrijo el valor FOB y vuelvo a transmitir antes del cierre del buque.",
]


def _relevo_hasta_validado(conn):
    """Laura crea el relevo SAB-001 Andrés → Felipe; Andrés tiene el café y aprueba; Laura valida."""
    laura, andres, felipe = _id(conn, "Laura"), _id(conn, "Andrés"), _id(conn, "Felipe")
    sab = _saber(conn, "SAB-001")
    rid = relevo.crear_relevo(conn, laura, sab["id"], andres, felipe)
    ent = relevo.iniciar_entrevista(conn, andres, rid)
    for r in RESPUESTAS_CAFE:
        relevo.agregar_mensaje(conn, andres, ent["id"], r)
    proc = relevo.terminar_entrevista(conn, andres, ent["id"])
    relevo.aprobar_procedimiento(conn, andres, proc)
    relevo.validar_procedimiento(conn, laura, proc)
    return rid, proc


def _aprobar_simulacro(conn, rid, aprendiz):
    sim_id = relevo.pedir_simulacro(conn, aprendiz, rid)
    sim = repositorio.listar_simulacros(conn, rid)[0]
    assert sim["id"] == sim_id
    return relevo.responder_simulacro(conn, aprendiz, sim_id, [p["correcta"] for p in sim["preguntas"]])


# --- Cálculos puros ---------------------------------------------------------------------

def test_reduccion_y_bono():
    assert calculos.reduccion_riesgo(19_000_000, 11_400_000) == 7_600_000
    assert calculos.bono(7_600_000, 0.05) == pytest.approx(380_000)
    assert calculos.bono(-100, 0.05) == 0


def test_puntaje_y_aprobacion_del_simulacro():
    preguntas = [{"correcta": i % 4} for i in range(5)]
    assert calculos.puntaje_simulacro(preguntas, [0, 1, 2, 3, 0]) == 1.0
    assert calculos.puntaje_simulacro(preguntas, [0, 1, 2, 3, 1]) == pytest.approx(0.8)
    assert calculos.simulacro_aprobado(0.8) and not calculos.simulacro_aprobado(0.6)
    assert calculos.puntaje_simulacro([], []) == 0


def test_estimar_reduccion_relevo_sab001():
    saber = {"criticidad": 5, "horas_aprendizaje": 160, "dias_parada": 10,
             "nivel_doc_declarado": 1, "nivel_doc_verificado": 0}
    dominios = [{"persona_id": 2, "nivel": 4, "verificado": 1}]   # Andrés comprobado
    est = calculos.estimar_reduccion_relevo(saber, dominios, 25000, 1500000, aprendiz_id=8)
    # Antes: n_ver=1, doc_ver=0 → S=15 % → CR=$16.150.000. Después: n_ver=2, doc_ver=3 → S=90 % → $1.900.000
    assert est["antes"] == pytest.approx(16_150_000)
    assert est["despues"] == pytest.approx(1_900_000)
    assert est["reduccion"] == pytest.approx(14_250_000)


def test_dominios_tras_relevo_no_verifica_un_nivel_alto_solo_declarado():
    dominios = [{"persona_id": 8, "nivel": 4, "verificado": 0}]
    assert calculos.dominios_tras_relevo(dominios, 8) == [{"persona_id": 8, "nivel": 2, "verificado": 1}]
    assert calculos.dominios_tras_relevo([{"persona_id": 8, "nivel": 3, "verificado": 1}], 8)[0]["nivel"] == 3


def test_resumen_relevo():
    r = calculos.resumen_relevo(
        [{"estado": "cafe"}, {"estado": "completado"}],
        [{"saber_id": 1, "estado": "validado"}, {"saber_id": 1, "estado": "validado"}, {"saber_id": 2, "estado": "borrador"}],
        [{"es_laguna": 1, "atendida": 0}, {"es_laguna": 1, "atendida": 1}, {"es_laguna": 0, "atendida": 0}],
        [{"tipo": "bono", "monto_cop": 100, "reduccion_riesgo_cop": 2000, "estado": "pendiente"},
         {"tipo": "bono", "monto_cop": 50, "reduccion_riesgo_cop": 1000, "estado": "pagado"},
         {"tipo": "titulo_mentor", "monto_cop": None, "reduccion_riesgo_cop": 1000, "estado": "pagado"}],
    )
    assert r == {"relevos_activos": 1, "relevos_completados": 1, "saberes_capturados": 1, "lagunas_abiertas": 1,
                 "bonos_pendientes_cop": 100, "bonos_pagados_cop": 50, "riesgo_eliminado_cop": 3000}


# --- Migración ------------------------------------------------------------------------------

def test_migracion_no_borra_datos_y_es_idempotente(tmp_path, monkeypatch):
    ruta = tmp_path / "vieja.db"
    vieja = sqlite3.connect(ruta)
    vieja.executescript(db.ESQUEMA)
    vieja.execute("INSERT INTO empresa (nombre) VALUES ('Vieja S.A.S.')")
    vieja.execute("INSERT INTO persona (nombre, rol, pin_hash) VALUES ('Ana', 'responsable', 'x')")
    vieja.execute("INSERT INTO bitacora (accion, entidad) VALUES ('crear', 'empresa')")
    vieja.commit()
    vieja.close()
    c = db.conectar(ruta)
    db.migrar_relevo(c)  # segunda vez: no falla
    assert c.execute("SELECT nombre, porcentaje_bono FROM empresa").fetchone()[:] == ("Vieja S.A.S.", 0.05)
    assert c.execute("SELECT acepta_pacto FROM persona").fetchone()[0] == 0
    assert c.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0] == 1
    tablas = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"relevo", "entrevista", "mensaje", "procedimiento", "consulta", "simulacro", "reconocimiento"} <= tablas


# --- Pacto ----------------------------------------------------------------------------------

def test_aceptar_pacto_queda_en_la_bitacora(conn):
    felipe = _id(conn, "Felipe")
    assert not repositorio.obtener_persona(conn, felipe)["acepta_pacto"]
    repositorio.aceptar_pacto(conn, felipe)
    p = repositorio.obtener_persona(conn, felipe)
    assert p["acepta_pacto"] == 1 and p["fecha_pacto"]
    assert "pacto" in bitacora.listar(conn, "persona", felipe, limite=1)[0]["detalle"]["nota"]
    repositorio.aceptar_pacto(conn, felipe)  # idempotente
    assert len([e for e in bitacora.listar(conn, "persona", felipe) if "pacto" in (e["detalle"].get("nota") or "")]) == 1


# --- Crear relevos ------------------------------------------------------------------------

def test_reglas_para_crear_relevo(conn):
    laura, andres, felipe = _id(conn, "Laura"), _id(conn, "Andrés"), _id(conn, "Felipe")
    sab1, sab3 = _saber(conn, "SAB-001"), _saber(conn, "SAB-003")
    with pytest.raises(ErrorSIGCI, match="responsable"):
        relevo.crear_relevo(conn, andres, sab1["id"], andres, felipe)
    with pytest.raises(ErrorSIGCI, match="distintas"):
        relevo.crear_relevo(conn, laura, sab1["id"], andres, andres)
    with pytest.raises(ErrorSIGCI, match="nivel 3"):
        relevo.crear_relevo(conn, laura, sab3["id"], andres, felipe)       # Andrés tiene nivel 1 en SAB-003
    rid = relevo.crear_relevo(conn, laura, sab1["id"], andres, felipe)
    assert repositorio.obtener_relevo(conn, rid)["estado"] == "cafe"
    with pytest.raises(ErrorSIGCI, match="ya tiene un relevo abierto"):
        relevo.crear_relevo(conn, laura, sab1["id"], andres, felipe)
    assert bitacora.listar(conn, "relevo", rid)[0]["accion"] == "crear"


def test_sugerir_relevos_ordenados_por_capital_en_riesgo(conn):
    sug = relevo.sugerir_relevos(conn)
    assert sug and sug == sorted(sug, key=lambda s: s["capital_riesgo"], reverse=True)
    assert sug[0]["codigo"] == "SAB-003" and sug[0]["mentor_nombre"] == "Laura"
    assert all(s["mentor_nivel"] >= 3 and s["reduccion_estimada"] > 0 for s in sug)
    relevo.crear_relevo(conn, _id(conn, "Laura"), _saber(conn, "SAB-001")["id"], _id(conn, "Andrés"), _id(conn, "Felipe"))
    assert "SAB-001" not in [s["codigo"] for s in relevo.sugerir_relevos(conn)]


# --- Ciclo completo ---------------------------------------------------------------------

def test_cafe_y_procedimiento_versionado(conn):
    laura, andres, felipe = _id(conn, "Laura"), _id(conn, "Andrés"), _id(conn, "Felipe")
    rid = relevo.crear_relevo(conn, laura, _saber(conn, "SAB-001")["id"], andres, felipe)
    with pytest.raises(ErrorSIGCI, match="mentor"):
        relevo.iniciar_entrevista(conn, felipe, rid)
    ent = relevo.iniciar_entrevista(conn, andres, rid)
    assert relevo.iniciar_entrevista(conn, andres, rid)["id"] == ent["id"]  # no duplica el café
    with pytest.raises(ErrorSIGCI, match="al menos una"):
        relevo.terminar_entrevista(conn, andres, ent["id"])
    r = relevo.agregar_mensaje(conn, andres, ent["id"], RESPUESTAS_CAFE[0])
    assert r["pregunta"]
    with pytest.raises(ErrorSIGCI):
        relevo.agregar_mensaje(conn, andres, ent["id"], "   ")
    relevo.agregar_mensaje(conn, andres, ent["id"], RESPUESTAS_CAFE[1])
    msgs = repositorio.listar_mensajes(conn, ent["id"])
    assert [m["autor"] for m in msgs] == ["ia", "persona", "ia", "persona", "ia"]

    p1 = relevo.terminar_entrevista(conn, andres, ent["id"])
    assert repositorio.obtener_relevo(conn, rid)["estado"] == "procedimiento"
    v1 = repositorio.obtener_procedimiento(conn, p1)
    assert v1["estado"] == "borrador" and v1["autor_id"] == andres and v1["version"] == 1
    assert "MUISCA" in v1["contenido_md"]

    with pytest.raises(ErrorSIGCI, match="autor"):
        relevo.editar_procedimiento(conn, laura, p1, "Otro contenido largo para el procedimiento.")
    p2 = relevo.editar_procedimiento(conn, andres, p1, v1["contenido_md"] + "\n5. Archivo copia del DEX aceptado.")
    assert p2 != p1 and repositorio.obtener_procedimiento(conn, p2)["version"] == 2
    assert repositorio.obtener_procedimiento(conn, p1)["contenido_md"] == v1["contenido_md"]  # v1 intacta
    with pytest.raises(sqlite3.DatabaseError, match="version nueva"):
        conn.execute("UPDATE procedimiento SET contenido_md = 'x' WHERE id = ?", (p1,))
    with pytest.raises(ErrorSIGCI, match="última versión"):
        relevo.aprobar_procedimiento(conn, andres, p1)

    ev = relevo.aprobar_procedimiento(conn, andres, p2)
    e = [x for x in repositorio.listar_evidencias(conn) if x["id"] == ev][0]
    assert e["tipo_archivo"] == "texto" and len(e["sha256"]) == 64 and e["soporte"] == "soportado"
    assert [p["id"] for p in relevo.procedimientos_por_validar(conn)] == [p2]
    assert repositorio.evidencias_sueltas_por_validar(conn) == []        # no aparece como evidencia suelta
    assert repositorio.contar_por_validar(conn)["procedimientos"] == 1


def test_nadie_valida_su_propio_procedimiento(conn):
    laura, jorge, camilo = _id(conn, "Laura"), _id(conn, "Jorge"), _id(conn, "Camilo")
    rid = relevo.crear_relevo(conn, laura, _saber(conn, "SAB-005")["id"], jorge, camilo)
    ent = relevo.iniciar_entrevista(conn, jorge, rid)
    relevo.agregar_mensaje(conn, jorge, ent["id"], "Marco cada saco con finca, fecha y número de lote al recibirlo.")
    proc = relevo.terminar_entrevista(conn, jorge, ent["id"])
    relevo.aprobar_procedimiento(conn, jorge, proc)
    with pytest.raises(ErrorSIGCI, match="Nadie valida"):
        relevo.validar_procedimiento(conn, jorge, proc)          # Jorge es responsable pero es el autor
    with pytest.raises(ErrorSIGCI, match="responsable"):
        relevo.validar_procedimiento(conn, camilo, proc)
    relevo.validar_procedimiento(conn, laura, proc)
    assert repositorio.obtener_procedimiento(conn, proc)["estado"] == "validado"


def test_ciclo_completo_con_simulacro_reprobado_y_bono(conn):
    laura, jorge, andres, felipe = (_id(conn, n) for n in ("Laura", "Jorge", "Andrés", "Felipe"))
    sab = _saber(conn, "SAB-001")
    empresa = repositorio.obtener_empresa(conn)
    estimada = calculos.estimar_reduccion_relevo(sab, repositorio.listar_dominios(conn, sab["id"]),
                                                 empresa["valor_hora"], empresa["costo_dia_parada"], felipe)
    assert estimada["reduccion"] == pytest.approx(12_350_000)   # la estimación coincide con el resultado real
    repositorio.registrar_consulta(conn, felipe, "¿Qué hago si la DIAN rechaza el DEX?",
                                   "Sin respuesta", [], True, sab["id"])
    assert calculos.indicadores_relevo(conn)["lagunas_abiertas"] == 1

    rid, proc = _relevo_hasta_validado(conn)
    s = repositorio.obtener_saber(conn, sab["id"])
    assert (s["nivel_doc_declarado"], s["nivel_doc_verificado"]) == (2, 2)
    assert repositorio.obtener_relevo(conn, rid)["estado"] == "aprendizaje"
    assert calculos.indicadores_relevo(conn)["lagunas_abiertas"] == 0      # el procedimiento atendió la laguna
    assert calculos.indicadores_relevo(conn)["saberes_capturados"] == 1

    with pytest.raises(ErrorSIGCI, match="aprendiz"):
        relevo.pedir_simulacro(conn, andres, rid)
    sim1 = relevo.pedir_simulacro(conn, felipe, rid)
    assert relevo.pedir_simulacro(conn, felipe, rid) == sim1                 # mismo intento sin responder
    preguntas = repositorio.listar_simulacros(conn, rid)[0]["preguntas"]
    assert len(preguntas) == 5 and all(len(p["opciones"]) == 4 for p in preguntas)
    with pytest.raises(ErrorSIGCI, match="todas"):
        relevo.responder_simulacro(conn, felipe, sim1, [0, 1])
    malas = [(p["correcta"] + 1) % 4 for p in preguntas]
    assert relevo.responder_simulacro(conn, felipe, sim1, malas) == {"puntaje": 0.0, "aprobado": False}
    with pytest.raises(ErrorSIGCI, match="todavía no ha aprobado"):
        relevo.confirmar_mentor(conn, andres, rid)

    assert _aprobar_simulacro(conn, rid, felipe) == {"puntaje": 1.0, "aprobado": True}
    assert len(repositorio.listar_simulacros(conn, rid)) == 2                # cada intento queda guardado
    with pytest.raises(ErrorSIGCI, match="Solo el mentor"):
        relevo.confirmar_mentor(conn, felipe, rid)

    antes = calculos.indicadores_empresa(conn)
    res = relevo.confirmar_mentor(conn, andres, rid)
    despues = calculos.indicadores_empresa(conn)
    assert despues["capital_riesgo_total"] < antes["capital_riesgo_total"]
    # Reducción de TODO el relevo en SAB-001: al crearlo $19.000.000 (nada comprobado); al completarlo
    # Felipe nivel 2 comprobado + documentación 3 → S = 65 % → $6.650.000. Reducción $12.350.000.
    assert relevo.capital_riesgo_inicial(conn, rid) == pytest.approx(19_000_000)
    assert res["reduccion"] == pytest.approx(12_350_000)
    assert res["bono"] == pytest.approx(617_500)
    dom = repositorio.obtener_dominio(conn, sab["id"], felipe)
    assert (dom["nivel"], dom["verificado"]) == (2, 1)
    s = repositorio.obtener_saber(conn, sab["id"])
    assert (s["nivel_doc_declarado"], s["nivel_doc_verificado"]) == (3, 3)
    assert repositorio.obtener_relevo(conn, rid)["estado"] == "completado"

    logros = repositorio.logros_persona(conn, andres)
    assert len(logros["titulos"]) == 1 and logros["personas_formadas"] == ["Felipe"]
    assert logros["bonos"][0]["estado"] == "pendiente" and logros["total_bonos_cop"] == pytest.approx(res["bono"])
    assert [p["codigo"] for p in logros["procedimientos_autor"]] == ["SAB-001"]
    assert repositorio.logros_persona(conn, felipe)["saberes_aprendidos"][0]["mentor"] == "Andrés"

    ind = calculos.indicadores_relevo(conn)
    assert ind["relevos_completados"] == 1 and ind["relevos_activos"] == 0
    assert ind["bonos_pendientes_cop"] == pytest.approx(res["bono"])
    assert ind["riesgo_eliminado_cop"] == pytest.approx(res["reduccion"])

    bono_id = logros["bonos"][0]["id"]
    with pytest.raises(ErrorSIGCI, match="responsable"):
        relevo.pagar_bono(conn, andres, bono_id)
    relevo.pagar_bono(conn, jorge, bono_id)
    ind = calculos.indicadores_relevo(conn)
    assert ind["bonos_pendientes_cop"] == 0 and ind["bonos_pagados_cop"] == pytest.approx(res["bono"])
    with pytest.raises(ErrorSIGCI, match="ya está pagado"):
        relevo.pagar_bono(conn, laura, bono_id)

    acciones = {(e["accion"], e["entidad"]) for e in bitacora.listar(conn)}
    for esperado in [("crear", "relevo"), ("crear", "entrevista"), ("crear", "mensaje"), ("crear", "procedimiento"),
                     ("validar", "procedimiento"), ("crear", "simulacro"), ("validar", "simulacro"),
                     ("validar", "dominio"), ("crear", "reconocimiento"), ("modificar", "reconocimiento")]:
        assert esperado in acciones


def test_nadie_marca_su_propio_bono(conn):
    laura, jorge, camilo = _id(conn, "Laura"), _id(conn, "Jorge"), _id(conn, "Camilo")
    rid = relevo.crear_relevo(conn, laura, _saber(conn, "SAB-005")["id"], jorge, camilo)
    ent = relevo.iniciar_entrevista(conn, jorge, rid)
    relevo.agregar_mensaje(conn, jorge, ent["id"], "Marco cada saco con finca, fecha y número de lote al recibirlo.")
    proc = relevo.terminar_entrevista(conn, jorge, ent["id"])
    relevo.aprobar_procedimiento(conn, jorge, proc)
    relevo.validar_procedimiento(conn, laura, proc)
    _aprobar_simulacro(conn, rid, camilo)
    relevo.confirmar_mentor(conn, jorge, rid)
    bono = repositorio.listar_reconocimientos(conn, persona_id=jorge, tipo="bono")[0]
    with pytest.raises(ErrorSIGCI, match="propio bono"):
        relevo.pagar_bono(conn, jorge, bono["id"])


# --- Consultas y asistente ---------------------------------------------------------------------

def test_consultas_utilidad_y_procedimientos_validados(conn):
    felipe, diana = _id(conn, "Felipe"), _id(conn, "Diana")
    _relevo_hasta_validado(conn)
    validados = repositorio.procedimientos_validados(conn)
    assert len(validados) == 1
    assert {"id", "saber_id", "saber", "autor", "contenido_md"} <= set(validados[0])
    assert validados[0]["autor"] == "Andrés"

    resp = relevo._llamar_ia("responder_consulta", "¿Cómo pido el certificado de origen en VUCE?", validados)
    assert not resp["es_laguna"] and resp["fuentes"][0]["autor"] == "Andrés"
    cid = repositorio.registrar_consulta(conn, felipe, "¿Cómo pido el certificado de origen?", resp["respuesta"],
                                         resp["fuentes"], resp["es_laguna"], validados[0]["saber_id"])
    with pytest.raises(ErrorSIGCI, match="Solo quien"):
        repositorio.marcar_utilidad_consulta(conn, diana, cid, True)
    repositorio.marcar_utilidad_consulta(conn, felipe, cid, False)          # no le sirvió → laguna
    c = repositorio.listar_consultas(conn, felipe)[0]
    assert c["util"] == 0 and c["es_laguna"] == 1
    assert len(repositorio.lagunas_abiertas(conn)) == 1


def test_paso_siguiente_segun_papel():
    r = {"mentor_id": 1, "aprendiz_id": 2, "estado": "cafe"}
    assert relevo.paso_siguiente(r, 1)["pagina"] == "cafe" and relevo.paso_siguiente(r, 2) is None
    r["estado"] = "simulacro"
    assert relevo.paso_siguiente(r, 2)["pagina"] == "simulacro" and relevo.paso_siguiente(r, 1)["pagina"] == "simulacro"
    r["estado"] = "completado"
    assert relevo.paso_siguiente(r, 1) is None
