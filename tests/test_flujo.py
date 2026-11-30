"""Prueba de flujo punta a punta (CP-08 y CP-09): Andrés -> Felipe -> Laura."""
from __future__ import annotations

import io

import pytest
from PIL import Image

from core import bitacora, evidencias, repositorio


class _FotoSubida:
    def __init__(self, nombre: str, contenido: bytes) -> None:
        self.name = nombre
        self._contenido = contenido

    def getvalue(self) -> bytes:
        return self._contenido


def _crear_jpg_en_memoria() -> bytes:
    img = Image.new("RGB", (80, 60), color=(0, 128, 128))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def test_cp09_flujo_andres_felipe_laura(conn_piloto):
    """CP-09: Andrés enseña SAB-001 a Felipe con foto; Laura valida; sube ICC y baja capital en riesgo."""
    personas = {p["nombre"]: p for p in repositorio.listar_personas(conn_piloto)}
    andres = personas["Andrés"]
    felipe = personas["Felipe"]
    laura = personas["Laura"]

    saberes = {s["codigo"]: s for s in repositorio.listar_saberes(conn_piloto)}
    sab001 = saberes["SAB-001"]

    # Estado inicial del piloto (nada verificado)
    bal_antes = repositorio.balance(conn_piloto)
    ev_sab001_antes = next(e for e in repositorio.evaluaciones(conn_piloto) if e["codigo"] == "SAB-001")
    assert bal_antes["icc_verificado"] == pytest.approx(0.0)
    assert ev_sab001_antes["solidez_verificada"] == pytest.approx(0.0)

    # 1. Andrés registra aporte "Algo que enseñé" en SAB-001 con una foto
    foto = _FotoSubida("lista_asistencia_dex.jpg", _crear_jpg_en_memoria())
    meta_foto = evidencias.procesar_archivo(foto, sab001["codigo"])

    aporte_id = repositorio.registrar_aporte(
        conn_piloto,
        persona_id=andres["id"],
        tipo="ensene",
        descripcion="Le enseñé a Felipe el trámite completo de exportación (DEX y certificado de origen).",
        saber_id=sab001["id"],
        archivos=[meta_foto],
    )

    aporte = repositorio.obtener_aporte(conn_piloto, aporte_id)
    assert aporte["estado"] == "en_revision"
    evs = repositorio.listar_evidencias(conn_piloto, aporte_id=aporte_id)
    assert len(evs) == 1
    assert evs[0]["soporte"] == "soportado"
    assert evidencias.verificar_huella(evs[0]["ruta"], evs[0]["sha256"]) is True

    # CP-08: Andrés no puede validar su propio aporte (ni es responsable ni puede autovalidarse)
    with pytest.raises(repositorio.ErrorSIGCI):
        repositorio.validar_aporte(
            conn_piloto,
            validador_id=andres["id"],
            aporte_id=aporte_id,
            cambio={"tipo": "dominio", "persona_id": felipe["id"], "nivel": 2},
        )

    # 2. Laura (responsable) valida el aporte y sube a Felipe a nivel 2 verificado en SAB-001
    resultado = repositorio.validar_aporte(
        conn_piloto,
        validador_id=laura["id"],
        aporte_id=aporte_id,
        cambio={"tipo": "dominio", "persona_id": felipe["id"], "nivel": 2},
    )

    bal_despues = resultado["despues"]
    ev_sab001_despues = next(e for e in repositorio.evaluaciones(conn_piloto) if e["codigo"] == "SAB-001")

    # 3. Comprueba los efectos en indicadores y capital en riesgo
    assert bal_despues["icc_verificado"] > bal_antes["icc_verificado"]
    assert ev_sab001_despues["solidez_verificada"] > ev_sab001_antes["solidez_verificada"]
    assert ev_sab001_despues["solidez_verificada"] == pytest.approx(15.0)
    assert ev_sab001_despues["capital_riesgo"] < ev_sab001_antes["capital_riesgo"]
    assert bal_despues["capital_riesgo_total"] < bal_antes["capital_riesgo_total"]

    # Verifica estado final en BD
    aporte_final = repositorio.obtener_aporte(conn_piloto, aporte_id)
    assert aporte_final["estado"] == "validado"
    ev_final = repositorio.listar_evidencias(conn_piloto, aporte_id=aporte_id)[0]
    assert ev_final["soporte"] == "verificado"
    dom_felipe = repositorio.obtener_dominio(conn_piloto, sab001["id"], felipe["id"])
    assert dom_felipe["nivel"] == 2
    assert dom_felipe["verificado"] == 1

    # 4. Comprueba que todo quedó registrado en la bitácora
    historial = bitacora.historial_saber(conn_piloto, sab001["id"])
    pares = {(h["accion"], h["entidad"]) for h in historial}
    assert ("crear", "aporte") in pares
    assert ("adjuntar", "evidencia") in pares
    assert ("validar", "dominio") in pares
    assert ("validar", "evidencia") in pares
    assert ("validar", "aporte") in pares
