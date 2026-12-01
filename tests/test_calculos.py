"""Casos de prueba de la especificación (CP-01 a CP-04 y CP-07) y pruebas del núcleo."""
from __future__ import annotations

import sqlite3

import pytest

from core import bitacora, calculos, config, db, repositorio


# Fixtures propias (tests/conftest.py es de Gemini; estas lo sobrescriben en este archivo).
@pytest.fixture
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "sigci.db")
    monkeypatch.setattr(config, "EVIDENCIAS_DIR", tmp_path / "evidencias")
    conexion = db.conectar()
    yield conexion
    conexion.close()


@pytest.fixture
def conn_piloto(conn):
    from seed.piloto_cafe import cargar_piloto

    cargar_piloto(conn)
    return conn


def _id_persona(conn, nombre):
    return next(p["id"] for p in repositorio.listar_personas(conn) if p["nombre"] == nombre)


# --- CP-01 a CP-04 ---------------------------------------------------------------

def test_cp01_solidez_n1_doc1():
    assert round(calculos.solidez(1, 1), 1) == 31.7


def test_cp02_solidez_n2_doc3():
    assert calculos.solidez(2, 3) == pytest.approx(90.0)


def test_cp03_capital_en_riesgo_sab001():
    e = calculos.exposicion(160, 10, 25000, 1500000)
    assert e == 19_000_000
    s_ver = calculos.solidez(1, 1)  # 31,7 %
    assert calculos.capital_en_riesgo(e, s_ver) == pytest.approx(12_983_333, abs=1)


def test_cp04_icc_sin_criticidad():
    assert calculos.icc([]) == 0
    assert calculos.icc([(0, 50.0), (0, 80.0)]) == 0


# --- CP-07 ------------------------------------------------------------------------

def test_cp07_bitacora_no_se_modifica_ni_se_borra(conn_piloto):
    with pytest.raises(sqlite3.DatabaseError, match="no se puede modificar"):
        conn_piloto.execute("UPDATE bitacora SET accion = 'otra' WHERE id = 1")
    with pytest.raises(sqlite3.DatabaseError, match="no se puede borrar"):
        conn_piloto.execute("DELETE FROM bitacora WHERE id = 1")
    assert conn_piloto.execute("SELECT COUNT(*) FROM bitacora").fetchone()[0] > 0


# --- Fórmulas -----------------------------------------------------------------------

@pytest.mark.parametrize("n,esperado", [(0, 0.0), (1, 0.3), (2, 0.8), (3, 1.0), (7, 1.0)])
def test_respaldo(n, esperado):
    assert calculos.respaldo(n) == esperado


@pytest.mark.parametrize("riesgo,color", [(3.0, "rojo"), (4.9, "rojo"), (2.99, "amarillo"),
                                          (1.5, "amarillo"), (1.49, "verde"), (0, "verde")])
def test_semaforo(riesgo, color):
    assert calculos.semaforo(riesgo) == color


def test_contar_personas_declarado_y_verificado():
    dominios = [{"nivel": 4, "verificado": 1}, {"nivel": 2, "verificado": 0}, {"nivel": 1, "verificado": 1}]
    assert calculos.contar_personas(dominios, verificado=False) == 2
    assert calculos.contar_personas(dominios, verificado=True) == 1


def test_dependencia_critica():
    assert calculos.es_dependencia_critica(4, 1)
    assert calculos.es_dependencia_critica(5, 0)
    assert not calculos.es_dependencia_critica(4, 2)
    assert not calculos.es_dependencia_critica(3, 0)


def test_ahorro_solo_acciones_cerradas_con_evidencia_verificada():
    acciones = [
        {"estado": "cerrada", "valor_antes": 10, "valor_despues": 4, "valor_unitario_cop": 1000, "evidencia_verificada": 1},
        {"estado": "cerrada", "valor_antes": 5, "valor_despues": 3, "valor_unitario_cop": 1000, "evidencia_verificada": 0},
        {"estado": "en_curso", "valor_antes": 9, "valor_despues": 1, "valor_unitario_cop": 1000, "evidencia_verificada": 1},
    ]
    assert calculos.ahorro_comprobado(acciones, verificado=True) == 6000
    assert calculos.ahorro_comprobado(acciones, verificado=False) == 8000


def test_formatos():
    assert calculos.formato_pesos(12345678.4) == "$12.345.678"
    assert calculos.formato_pesos(0) == "$0"
    assert calculos.formato_porcentaje(31.6667) == "31,7 %"


# --- Piloto y repositorio ---------------------------------------------------------------

def test_piloto_carga_completa_y_nada_verificado(conn_piloto):
    assert len(repositorio.listar_personas(conn_piloto)) == 9
    assert len(repositorio.listar_saberes(conn_piloto)) == 12
    assert conn_piloto.execute("SELECT COUNT(*) FROM dominio WHERE verificado = 1").fetchone()[0] == 0
    assert conn_piloto.execute("SELECT COUNT(*) FROM saber WHERE nivel_doc_verificado > 0").fetchone()[0] == 0
    # 1 empresa + 9 personas + 12 saberes + 19 dominios
    assert conn_piloto.execute("SELECT COUNT(*) FROM bitacora WHERE accion = 'crear'").fetchone()[0] == 41
    responsables = {p["nombre"] for p in repositorio.listar_personas(conn_piloto) if p["rol"] == "responsable"}
    assert responsables == {"Laura", "Jorge"}


def test_piloto_sab001_capital_en_riesgo(conn_piloto):
    ev = {e["codigo"]: e for e in repositorio.evaluaciones(conn_piloto)}
    sab = ev["SAB-001"]
    assert sab["exposicion"] == 19_000_000
    assert round(sab["solidez_declarada"], 1) == 31.7
    # Nada verificado: S verificada = 0, el CR es toda la exposición.
    assert sab["solidez_verificada"] == 0
    assert sab["capital_riesgo"] == 19_000_000


def test_balance_piloto_declarado_mayor_que_verificado(conn_piloto):
    b = repositorio.balance(conn_piloto)
    assert b["icc_verificado"] == 0
    assert b["icc_declarado"] > 0
    assert b["dependencias_verificadas"] == 8  # todos los de criticidad >= 4
    assert b["dependencias_declaradas"] == 5  # SAB-001, 002, 003, 007, 008


def test_pin_se_guarda_con_hash(conn_piloto):
    laura = next(p for p in repositorio.listar_personas(conn_piloto) if p["nombre"] == "Laura")
    assert "1234" not in laura["pin_hash"]
    assert repositorio.autenticar(conn_piloto, laura["id"], "1234")
    assert repositorio.autenticar(conn_piloto, laura["id"], "0000") is None


def test_nivel_verificado_no_se_cambia_a_mano(conn_piloto):
    saber = repositorio.listar_saberes(conn_piloto)[0]
    with pytest.raises(repositorio.ErrorSIGCI):
        repositorio.actualizar_saber(conn_piloto, 1, saber["id"], {"nivel_doc_verificado": 3})


def test_modificar_saber_deja_antes_y_despues(conn_piloto):
    from core import bitacora

    saber = repositorio.listar_saberes(conn_piloto)[0]
    repositorio.actualizar_saber(conn_piloto, 1, saber["id"], {"criticidad": 4})
    ultima = bitacora.listar(conn_piloto, "saber", saber["id"], limite=1)[0]
    assert ultima["accion"] == "modificar"
    assert ultima["detalle"]["antes"] == {"criticidad": 5}
    assert ultima["detalle"]["despues"] == {"criticidad": 4}


# --- Firmas acordadas con Gemini -----------------------------------------------------

def test_db_rutas_son_path_y_siguen_a_config(conn, tmp_path):
    from pathlib import Path

    assert isinstance(db.RUTA_DATA, Path) and db.RUTA_DATA == tmp_path
    assert db.RUTA_EVIDENCIAS == tmp_path / "evidencias"
    assert conn.row_factory is sqlite3.Row
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_bitacora_registrar_con_detalle(conn_piloto):
    id_ = bitacora.registrar(conn_piloto, 1, "adjuntar", "evidencia", 99, {"x": 1})
    conn_piloto.commit()
    fila = bitacora.listar(conn_piloto, "evidencia", 99)[0]
    assert fila["id"] == id_ and fila["detalle"] == {"x": 1}
    bitacora.registrar(conn_piloto, 1, "crear", "prueba", None, None)
    with pytest.raises(ValueError):
        bitacora.registrar(conn_piloto, 1, "borrar", "saber", 1, None)


def test_tabla_saberes_e_indicadores_empresa(conn_piloto):
    filas = calculos.tabla_saberes(conn_piloto)
    claves = {"id", "codigo", "nombre", "area", "componente", "criticidad", "s_declarada",
              "s_verificada", "riesgo_verificado", "exposicion", "capital_riesgo", "semaforo"}
    assert len(filas) == 12 and claves <= set(filas[0])
    assert all(f["semaforo"] in ("rojo", "amarillo", "verde") for f in filas)
    ind = calculos.indicadores_empresa(conn_piloto)
    assert {"icc_declarado", "icc_verificado", "dependencias_declaradas", "dependencias_verificadas",
            "capital_riesgo_total", "ahorro_comprobado"} <= set(ind)
    assert ind["capital_riesgo_total"] == pytest.approx(123_400_000)


def test_crear_y_actualizar_persona_y_empresa(conn_piloto):
    laura = _id_persona(conn_piloto, "Laura")
    nueva = repositorio.crear_persona(conn_piloto, laura, {
        "nombre": "Sofía", "cargo": "Practicante", "area": "Calidad", "rol": "colaborador",
        "pin": "4321", "autoriza_datos": True})
    assert repositorio.autenticar(conn_piloto, nueva, "4321")
    repositorio.actualizar_persona(conn_piloto, laura, nueva, {"cargo": "Analista", "pin": "9999"})
    assert repositorio.obtener_persona(conn_piloto, nueva)["cargo"] == "Analista"
    assert repositorio.autenticar(conn_piloto, nueva, "9999")
    ultima = bitacora.listar(conn_piloto, "persona", nueva, limite=1)[0]
    assert ultima["detalle"]["despues"]["pin"] == "(cambiado)"
    assert "9999" not in str(ultima["detalle"])
    with pytest.raises(repositorio.ErrorSIGCI):
        repositorio.crear_persona(conn_piloto, laura, {"nombre": "X", "pin": "12"})

    repositorio.actualizar_empresa(conn_piloto, laura, {"valor_hora": 30000})
    assert repositorio.obtener_empresa(conn_piloto)["valor_hora"] == 30000
    assert bitacora.listar(conn_piloto, "empresa", limite=1)[0]["detalle"]["antes"] == {"valor_hora": 25000}


def test_dominio_verificado_no_se_cambia_a_mano(conn_piloto):
    laura = _id_persona(conn_piloto, "Laura")
    andres = _id_persona(conn_piloto, "Andrés")
    saber = repositorio.listar_saberes(conn_piloto)[0]
    conn_piloto.execute("UPDATE dominio SET verificado = 1 WHERE saber_id = ? AND persona_id = ?",
                        (saber["id"], andres))
    with pytest.raises(repositorio.ErrorSIGCI):
        repositorio.asignar_dominio(conn_piloto, laura, saber["id"], andres, 2)


def test_historial_de_un_saber_incluye_sus_dominios(conn_piloto):
    saber = repositorio.listar_saberes(conn_piloto)[2]  # SAB-003: Laura y Andrés
    historial = bitacora.historial_saber(conn_piloto, saber["id"])
    entidades = [h["entidad"] for h in historial]
    assert entidades.count("saber") == 1 and entidades.count("dominio") == 2


# --- Bloque 3: aportes y evidencias (CP-05, CP-06) --------------------------------------

class _Subido:
    """Imita el UploadedFile de Streamlit."""

    def __init__(self, nombre: str, datos: bytes) -> None:
        self.name, self._datos = nombre, datos

    def getvalue(self) -> bytes:
        return self._datos

    def read(self) -> bytes:
        return self._datos


def _heic_bytes() -> bytes:
    import io

    import pillow_heif
    from PIL import Image

    pillow_heif.register_heif_opener()
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (0, 128, 128)).save(buf, format="HEIF")
    return buf.getvalue()


def _png_bytes() -> bytes:
    import io

    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (8, 8), (200, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


def _saber(conn, codigo):
    return next(s for s in repositorio.listar_saberes(conn) if s["codigo"] == codigo)


def test_cp05_aporte_con_foto_heic_queda_como_jpg(conn_piloto):
    from PIL import Image

    from core import evidencias

    andres, sab = _id_persona(conn_piloto, "Andrés"), _saber(conn_piloto, "SAB-001")
    meta = evidencias.procesar_archivo(_Subido("lista.HEIC", _heic_bytes()), sab["codigo"])
    aporte = repositorio.registrar_aporte(conn_piloto, andres, "ensene", "Le enseñé el DEX a Felipe",
                                          sab["id"], [meta])
    ev = repositorio.listar_evidencias(conn_piloto, aporte_id=aporte)
    assert len(ev) == 1 and ev[0]["tipo_archivo"] == "foto" and ev[0]["ruta"].endswith(".jpg")
    assert ev[0]["ruta"].startswith("evidencias/SAB-001/") and ev[0]["soporte"] == "soportado"
    with Image.open(config.DATA_DIR / ev[0]["ruta"]) as img:
        assert img.format == "JPEG"
    assert evidencias.verificar_huella(ev[0]["ruta"], ev[0]["sha256"])
    assert bitacora.listar(conn_piloto, "evidencia", ev[0]["id"])[0]["accion"] == "adjuntar"
    assert repositorio.obtener_aporte(conn_piloto, aporte)["estado"] == "en_revision"


def test_cp06_aporte_con_audio_m4a_y_grabacion(conn_piloto):
    from core import evidencias

    camilo = _id_persona(conn_piloto, "Camilo")
    m4a = b"\x00\x00\x00\x18ftypM4A \x00\x00\x00\x00M4A mp42isom" + b"\x00" * 64
    metas = [evidencias.procesar_archivo(_Subido("tostion.m4a", m4a), None),
             evidencias.procesar_audio_grabado(b"RIFF....WAVEfmt " + b"\x00" * 32, None)]
    aporte = repositorio.registrar_aporte(conn_piloto, camilo, "solucion", "Así calibro", None, metas)
    ev = sorted(repositorio.listar_evidencias(conn_piloto, aporte_id=aporte), key=lambda e: e["id"])
    assert [e["tipo_archivo"] for e in ev] == ["audio", "audio"]
    assert ev[0]["ruta"].endswith(".m4a") and ev[1]["ruta"].endswith(".wav")
    assert all(e["ruta"].startswith("evidencias/sin_saber/") for e in ev)
    assert (config.DATA_DIR / ev[0]["ruta"]).read_bytes() == m4a


def test_aporte_solo_texto_guarda_evidencia_de_texto_con_huella(conn_piloto):
    from core import evidencias

    diana = _id_persona(conn_piloto, "Diana")
    aporte = repositorio.registrar_aporte(conn_piloto, diana, "mejora", "Etiqueto los sacos por finca",
                                          _saber(conn_piloto, "SAB-005")["id"])
    ev = repositorio.listar_evidencias(conn_piloto, aporte_id=aporte)[0]
    assert ev["tipo_archivo"] == "texto"
    assert repositorio.texto_de_evidencia(ev) == "Etiqueto los sacos por finca"
    assert evidencias.verificar_huella(ev["ruta"], ev["sha256"])


def test_aporte_sin_descripcion_o_tipo_no_se_guarda(conn_piloto):
    diana = _id_persona(conn_piloto, "Diana")
    with pytest.raises(repositorio.ErrorSIGCI):
        repositorio.registrar_aporte(conn_piloto, diana, "mejora", "   ")
    with pytest.raises(repositorio.ErrorSIGCI):
        repositorio.registrar_aporte(conn_piloto, diana, "otro", "algo")
    assert repositorio.contar_pendientes(conn_piloto) == 0


# --- Bloque 4: validar (CP-08, CP-09) ---------------------------------------------------

def test_cp08_nadie_valida_lo_que_subio(conn_piloto):
    andres, felipe = _id_persona(conn_piloto, "Andrés"), _id_persona(conn_piloto, "Felipe")
    laura, jorge = _id_persona(conn_piloto, "Laura"), _id_persona(conn_piloto, "Jorge")
    sab = _saber(conn_piloto, "SAB-001")["id"]
    cambio = {"tipo": "dominio", "persona_id": andres, "nivel": 4}
    propio = repositorio.registrar_aporte(conn_piloto, andres, "se_hacer", "Tramito el DEX", sab)
    with pytest.raises(repositorio.ErrorSIGCI, match="responsable"):
        repositorio.validar_aporte(conn_piloto, andres, propio, cambio)   # colaborador, su propio aporte
    with pytest.raises(repositorio.ErrorSIGCI, match="responsable"):
        repositorio.validar_aporte(conn_piloto, felipe, propio, cambio)   # colaborador, aporte ajeno
    de_laura = repositorio.registrar_aporte(conn_piloto, laura, "se_hacer", "Negocio con compradores", sab)
    with pytest.raises(repositorio.ErrorSIGCI, match="Nadie valida"):
        repositorio.validar_aporte(conn_piloto, laura, de_laura, cambio)  # responsable, su propio aporte
    with pytest.raises(repositorio.ErrorSIGCI, match="Nadie valida"):
        repositorio.rechazar_aporte(conn_piloto, laura, de_laura, "no")
    assert repositorio.obtener_aporte(conn_piloto, de_laura)["estado"] == "en_revision"
    repositorio.validar_aporte(conn_piloto, jorge, de_laura, cambio)      # otro responsable sí
    assert repositorio.obtener_aporte(conn_piloto, de_laura)["estado"] == "validado"


def test_cp09_validar_sube_nivel_cambia_icc_y_capital_y_queda_en_bitacora(conn_piloto):
    andres, felipe = _id_persona(conn_piloto, "Andrés"), _id_persona(conn_piloto, "Felipe")
    laura = _id_persona(conn_piloto, "Laura")
    sab = _saber(conn_piloto, "SAB-001")
    aporte = repositorio.registrar_aporte(conn_piloto, andres, "ensene",
                                          "Le enseñé a Felipe el trámite de exportación", sab["id"])
    antes = calculos.indicadores_empresa(conn_piloto)

    res = repositorio.validar_aporte(conn_piloto, laura, aporte,
                                     {"tipo": "dominio", "persona_id": felipe, "nivel": 2})
    despues = calculos.indicadores_empresa(conn_piloto)
    assert res["antes"]["icc_verificado"] == antes["icc_verificado"] == 0
    assert despues["icc_verificado"] == pytest.approx(5 * 15 / 47)      # S verificada SAB-001 = 15 %
    assert despues["capital_riesgo_total"] == pytest.approx(antes["capital_riesgo_total"] - 2_850_000)
    assert res["despues"]["capital_riesgo_total"] == pytest.approx(despues["capital_riesgo_total"])

    dom = repositorio.obtener_dominio(conn_piloto, sab["id"], felipe)
    assert dom["nivel"] == 2 and dom["verificado"] == 1
    ev = repositorio.listar_evidencias(conn_piloto, aporte_id=aporte)
    assert all(e["soporte"] == "verificado" for e in ev)
    log_dom = bitacora.listar(conn_piloto, "dominio", dom["id"])[0]
    assert log_dom["accion"] == "validar" and log_dom["persona_id"] == laura
    assert log_dom["detalle"]["antes"]["nivel"] is None and log_dom["detalle"]["despues"]["nivel"] == 2
    log_ap = bitacora.listar(conn_piloto, "aporte", aporte)[0]
    assert log_ap["detalle"]["antes"] == {"estado": "en_revision"}
    assert log_ap["detalle"]["despues"]["estado"] == "validado"
    with pytest.raises(repositorio.ErrorSIGCI, match="ya fue revisado"):
        repositorio.validar_aporte(conn_piloto, laura, aporte,
                                   {"tipo": "dominio", "persona_id": felipe, "nivel": 3})


def test_validar_documentacion_y_asignar_saber_a_aporte_sin_tema(conn_piloto):
    paola, jorge = _id_persona(conn_piloto, "Paola"), _id_persona(conn_piloto, "Jorge")
    sab = _saber(conn_piloto, "SAB-011")  # doc declarado 3
    aporte = repositorio.registrar_aporte(conn_piloto, paola, "se_hacer", "Procedimiento de facturación")
    repositorio.validar_aporte(conn_piloto, jorge, aporte,
                               {"tipo": "documentacion", "nivel": 3, "saber_id": sab["id"]})
    s = repositorio.obtener_saber(conn_piloto, sab["id"])
    assert s["nivel_doc_verificado"] == 3 and s["nivel_doc_declarado"] == 3
    assert repositorio.obtener_aporte(conn_piloto, aporte)["saber_id"] == sab["id"]
    assert repositorio.listar_evidencias(conn_piloto, aporte_id=aporte)[0]["saber_id"] == sab["id"]


def test_validar_sin_saber_pide_elegir_uno(conn_piloto):
    paola, jorge = _id_persona(conn_piloto, "Paola"), _id_persona(conn_piloto, "Jorge")
    aporte = repositorio.registrar_aporte(conn_piloto, paola, "se_hacer", "Algo")
    with pytest.raises(repositorio.ErrorSIGCI, match="saber"):
        repositorio.validar_aporte(conn_piloto, jorge, aporte, {"tipo": "documentacion", "nivel": 1})
    assert repositorio.obtener_aporte(conn_piloto, aporte)["estado"] == "en_revision"


def test_rechazar_exige_comentario_y_no_cambia_indicadores(conn_piloto):
    luis, laura = _id_persona(conn_piloto, "Luis"), _id_persona(conn_piloto, "Laura")
    aporte = repositorio.registrar_aporte(conn_piloto, luis, "solucion", "Destrabé la trilladora",
                                          _saber(conn_piloto, "SAB-012")["id"])
    antes = calculos.indicadores_empresa(conn_piloto)
    with pytest.raises(repositorio.ErrorSIGCI, match="comentario"):
        repositorio.rechazar_aporte(conn_piloto, laura, aporte, "  ")
    repositorio.rechazar_aporte(conn_piloto, laura, aporte, "Falta la foto")
    a = repositorio.obtener_aporte(conn_piloto, aporte)
    assert a["estado"] == "rechazado" and a["comentario_revision"] == "Falta la foto"
    assert calculos.indicadores_empresa(conn_piloto) == antes
    assert bitacora.listar(conn_piloto, "aporte", aporte)[0]["accion"] == "rechazar"


def test_ahorro_coincide_con_acciones_de_gemini(conn_piloto):
    from core import acciones, evidencias

    laura, jorge = _id_persona(conn_piloto, "Laura"), _id_persona(conn_piloto, "Jorge")
    sab = _saber(conn_piloto, "SAB-004")
    accion = acciones.crear_accion(conn_piloto, jorge, {
        "saber_id": sab["id"], "descripcion": "Ficha de calibración", "responsable_id": jorge,
        "indicador": "Lotes reprocesados", "unidad": "lotes", "valor_antes": 10, "valor_unitario_cop": 50000})
    meta = evidencias.procesar_archivo(_Subido("ficha.png", _png_bytes()), sab["codigo"])
    ev_id = acciones.registrar_evidencia_accion(conn_piloto, jorge, sab["id"], meta)
    acciones.actualizar_estado_accion(conn_piloto, jorge, accion, "cerrada", valor_despues=4, evidencia_id=ev_id)

    def ahorro_gemini():
        return sum(acciones.ahorro_accion(f) for f in acciones.listar_acciones(conn_piloto))

    assert calculos.indicadores_empresa(conn_piloto)["ahorro_comprobado"] == 0 == ahorro_gemini()
    assert [e["id"] for e in repositorio.evidencias_sueltas_por_validar(conn_piloto)] == [ev_id]
    with pytest.raises(repositorio.ErrorSIGCI, match="Nadie valida"):
        repositorio.validar_evidencia(conn_piloto, jorge, ev_id)
    repositorio.validar_evidencia(conn_piloto, laura, ev_id)
    assert calculos.indicadores_empresa(conn_piloto)["ahorro_comprobado"] == 300_000 == ahorro_gemini()
    assert repositorio.evidencias_sueltas_por_validar(conn_piloto) == []


# --- Bloque 7: escenario demo -------------------------------------------------------------

def test_escenario_demo_de_relevo(conn, monkeypatch):
    from core import relevo
    from seed.escenario_demo import cargar_escenario

    monkeypatch.setenv("RELEVO_SIN_INTERNET", "1")
    assert cargar_escenario(conn) is True
    assert cargar_escenario(conn) is False  # no se duplica
    assert all(p["acepta_pacto"] for p in repositorio.listar_personas(conn))
    b = calculos.indicadores_empresa(conn)
    assert b["icc_verificado"] == pytest.approx(690 / 47)            # 14,7 %
    assert b["capital_riesgo_total"] == pytest.approx(114_425_000)
    assert b["dependencias_verificadas"] == 7
    assert b["ahorro_comprobado"] == pytest.approx(350_000)
    r = calculos.indicadores_relevo(conn)
    assert (r["relevos_completados"], r["relevos_activos"], r["lagunas_abiertas"]) == (1, 1, 1)
    assert r["bonos_pagados_cop"] == pytest.approx(150_000) and r["bonos_pendientes_cop"] == 0
    assert r["riesgo_eliminado_cop"] == pytest.approx(3_000_000)      # SAB-005: $3.400.000 → $400.000
    demo = repositorio.listar_relevos(conn, estado="cafe")
    assert [(d["saber_codigo"], d["mentor_nombre"], d["aprendiz_nombre"]) for d in demo] == [("SAB-001", "Andrés", "Felipe")]
    assert repositorio.obtener_dominio(conn, _saber(conn, "SAB-001")["id"], _id_persona(conn, "Felipe")) is None
    assert relevo.capital_riesgo_inicial(conn, demo[0]["id"]) == pytest.approx(16_150_000)


# --- Noche: evolución de la solidez, búsqueda y bloqueo de PIN ------------------------------

def test_evolucion_solidez_con_eventos_sinteticos():
    def ev(id_, entidad, entidad_id, accion, despues, fecha):
        return {"id": id_, "entidad": entidad, "entidad_id": entidad_id, "accion": accion,
                "fecha_hora": fecha, "detalle": {"antes": None, "despues": despues}}

    eventos = [
        ev(1, "saber", 1, "crear", {"nivel_doc_declarado": 1, "nivel_doc_verificado": 0}, "2026-11-01 10:00:00"),
        ev(2, "dominio", 7, "crear", {"persona": "Andrés", "nivel": 4}, "2026-11-01 10:00:00"),
        ev(3, "dominio", 7, "validar", {"persona": "Andrés", "nivel": 4, "verificado": 1}, "2026-11-10 09:00:00"),
        ev(4, "aporte", 3, "validar", {"estado": "validado"}, "2026-11-10 09:00:00"),   # se ignora
        ev(5, "dominio", 8, "validar", {"persona": "Felipe", "nivel": 2, "verificado": 1}, "2026-11-20 09:00:00"),
        ev(6, "saber", 1, "validar", {"nivel_doc_declarado": 3, "nivel_doc_verificado": 3}, "2026-11-25 09:00:00"),
    ]
    puntos = calculos.evolucion_solidez(eventos)
    assert [round(p["s_verificada"], 1) for p in puntos] == [0.0, 15.0, 40.0, 90.0]
    assert [round(p["s_declarada"], 1) for p in puntos] == [31.7, 31.7, 56.7, 90.0]
    assert puntos[0]["fecha_hora"] == "2026-11-01 10:00:00"   # crear saber + dominio en el mismo instante
    assert calculos.evolucion_solidez([]) == []


def test_evolucion_solidez_desde_la_bitacora_real(conn_piloto):
    andres, felipe, laura, jorge = (_id_persona(conn_piloto, n) for n in ("Andrés", "Felipe", "Laura", "Jorge"))
    sab = _saber(conn_piloto, "SAB-001")["id"]
    a1 = repositorio.registrar_aporte(conn_piloto, andres, "se_hacer", "Tramito el DEX", sab)
    repositorio.validar_aporte(conn_piloto, jorge, a1, {"tipo": "dominio", "persona_id": andres, "nivel": 4})
    a2 = repositorio.registrar_aporte(conn_piloto, andres, "ensene", "Le enseñé a Felipe", sab)
    repositorio.validar_aporte(conn_piloto, laura, a2, {"tipo": "dominio", "persona_id": felipe, "nivel": 2})
    puntos = calculos.evolucion_solidez(bitacora.eventos_solidez(conn_piloto, sab))
    finales = (round(puntos[-1]["s_verificada"], 1), round(puntos[-1]["s_declarada"], 1))
    actual = next(e for e in repositorio.evaluaciones(conn_piloto) if e["id"] == sab)
    assert finales == (round(actual["s_verificada"], 1), round(actual["s_declarada"], 1)) == (40.0, 56.7)
    fechas = [p["fecha_hora"] for p in puntos]
    assert len(fechas) == len(set(fechas))  # un punto por instante: el estado final de ese instante


def test_normalizar_texto_y_buscar_saberes(conn_piloto):
    assert calculos.normalizar_texto("  Andrés ÉXITO ") == "andres exito"
    ids = {s["codigo"]: s["id"] for s in repositorio.listar_saberes(conn_piloto)}
    assert repositorio.buscar_saberes(conn_piloto, "ANDRES") == {ids["SAB-001"], ids["SAB-003"], ids["SAB-008"]}
    assert repositorio.buscar_saberes(conn_piloto, "bodega") == {ids["SAB-010"]}
    assert repositorio.buscar_saberes(conn_piloto, "relaciones compradores") == {ids["SAB-003"]}
    assert repositorio.buscar_saberes(conn_piloto, "") == set(ids.values())


def test_bloqueo_de_pin_con_reloj_simulado():
    from core import auth

    reloj = [1000.0]
    ahora = lambda: reloj[0]  # noqa: E731
    auth.limpiar_fallos()
    for quedan in (4, 3, 2, 1):
        assert auth.registrar_fallo(42, ahora) == quedan
        assert auth.segundos_bloqueo(42, ahora) == 0
    assert auth.registrar_fallo(42, ahora) == 0
    assert auth.segundos_bloqueo(42, ahora) == config.BLOQUEO_SEGUNDOS
    reloj[0] += config.BLOQUEO_SEGUNDOS - 1
    assert auth.segundos_bloqueo(42, ahora) == 1
    reloj[0] += 1
    assert auth.segundos_bloqueo(42, ahora) == 0
    assert auth.segundos_bloqueo(7, ahora) == 0          # otra persona no queda bloqueada
    auth.limpiar_fallos()


# --- Noche: hallazgos de la revisión cruzada -------------------------------------------------

def test_siempre_queda_al_menos_un_responsable_activo(conn_piloto):
    laura, jorge = _id_persona(conn_piloto, "Laura"), _id_persona(conn_piloto, "Jorge")
    repositorio.actualizar_persona(conn_piloto, laura, jorge, {"rol": "colaborador"})   # queda Laura
    with pytest.raises(repositorio.ErrorSIGCI, match="al menos un responsable"):
        repositorio.actualizar_persona(conn_piloto, laura, laura, {"rol": "colaborador"})
    with pytest.raises(repositorio.ErrorSIGCI, match="al menos un responsable"):
        repositorio.actualizar_persona(conn_piloto, laura, laura, {"activo": False})
    repositorio.actualizar_persona(conn_piloto, laura, laura, {"cargo": "Gerente general"})  # otros cambios sí
    assert repositorio.obtener_persona(conn_piloto, laura)["rol"] == "responsable"


def test_etiqueta_de_piloto_sobrevive_al_cambio_de_nombre(conn_piloto):
    laura = _id_persona(conn_piloto, "Laura")
    repositorio.actualizar_empresa(conn_piloto, laura, {"nombre": "Mi Café S.A.S."})
    assert repositorio.es_piloto(conn_piloto)


def test_empresa_propia_no_es_piloto(conn):
    repositorio.crear_empresa(conn, None, {"nombre": "Tostadores del Sur"})
    assert not repositorio.es_piloto(conn)


# --- Hallazgos de la revisión cruzada de Gemini --------------------------------------------

def test_contar_por_validar_incluye_evidencias_sueltas(conn_piloto):
    from core import acciones

    jorge, luis = _id_persona(conn_piloto, "Jorge"), _id_persona(conn_piloto, "Luis")
    sab = _saber(conn_piloto, "SAB-012")
    assert repositorio.contar_por_validar(conn_piloto) == {"aportes": 0, "evidencias": 0, "procedimientos": 0, "total": 0}
    repositorio.registrar_aporte(conn_piloto, luis, "solucion", "Cambié la correa de la trilladora", sab["id"])
    meta = repositorio.guardar_texto("SAB-012", "Registro de la acción")
    acciones.registrar_evidencia_accion(conn_piloto, jorge, sab["id"], meta)
    assert repositorio.contar_por_validar(conn_piloto) == {"aportes": 1, "evidencias": 1, "procedimientos": 0, "total": 2}


def test_descartar_archivos_sin_registrar(conn_piloto):
    from core import evidencias

    meta = evidencias.procesar_archivo(_Subido("foto.png", _png_bytes()), "SAB-001")
    ruta = config.DATA_DIR / meta["ruta"]
    assert ruta.is_file()
    repositorio.descartar_archivos_sin_registrar([meta, {"ruta": None}])
    assert not ruta.exists()
