"""Pruebas de acciones de mejora, cálculo de ahorro comprobado y cortes mensuales."""
from __future__ import annotations

import pytest

from core import acciones, bitacora, evidencias, repositorio


class _ArchivoMini:
    def __init__(self, nombre: str, contenido: bytes) -> None:
        self.name = nombre
        self._contenido = contenido

    def getvalue(self) -> bytes:
        return self._contenido


def test_ahorro_accion_exige_cerrada_y_evidencia_verificada():
    base = {"valor_antes": 12.0, "valor_despues": 4.0, "valor_unitario_cop": 25000.0}

    # Pendiente o en curso -> 0
    assert acciones.ahorro_accion({**base, "estado": "pendiente", "evidencia_soporte": "verificado"}) == 0.0
    assert acciones.ahorro_accion({**base, "estado": "en_curso", "evidencia_soporte": "verificado"}) == 0.0

    # Cerrada pero evidencia solo 'soportado' o sin evidencia -> 0
    assert acciones.ahorro_accion({**base, "estado": "cerrada", "evidencia_soporte": "soportado"}) == 0.0
    assert acciones.ahorro_accion({**base, "estado": "cerrada", "evidencia_soporte": None}) == 0.0

    # Cerrada con evidencia 'verificado' -> calcula el ahorro
    assert acciones.ahorro_accion(
        {**base, "estado": "cerrada", "evidencia_soporte": "verificado"}
    ) == pytest.approx(200_000.0)

    # Modo estimado (solo_comprobado=False) calcula aunque aún no esté verificada
    assert acciones.ahorro_accion(
        {**base, "estado": "cerrada", "evidencia_soporte": "soportado"}, solo_comprobado=False
    ) == pytest.approx(200_000.0)


def test_crear_y_cerrar_accion_y_ahorro_total_en_bitacora(conn_piloto):
    personas = repositorio.listar_personas(conn_piloto)
    laura = next(p for p in personas if p["rol"] == "responsable")
    saber = repositorio.listar_saberes(conn_piloto)[0]

    accion_id = acciones.crear_accion(
        conn_piloto,
        laura["id"],
        {
            "saber_id": saber["id"],
            "descripcion": "Estandarizar lista de chequeo del DEX",
            "responsable_id": laura["id"],
            "fecha_inicio": "2026-11-01",
            "fecha_fin": "2026-11-30",
            "indicador": "Horas de reproceso al mes",
            "unidad": "horas",
            "valor_antes": 10.0,
            "valor_unitario_cop": 25000.0,
        },
    )
    assert accion_id > 0

    # Pasa a en_curso
    acciones.actualizar_estado_accion(conn_piloto, laura["id"], accion_id, "en_curso")
    ac = acciones.obtener_accion(conn_piloto, accion_id)
    assert ac["estado"] == "en_curso"

    # Adjunta evidencia (inicialmente 'soportado') y cierra
    meta = evidencias.procesar_archivo(_ArchivoMini("evidencia_cierre.png", b"\x89PNG\r\n\x1a\nok"), saber["codigo"])
    ev_id = acciones.registrar_evidencia_accion(conn_piloto, laura["id"], saber["id"], meta)
    acciones.actualizar_estado_accion(
        conn_piloto, laura["id"], accion_id, "cerrada", valor_despues=2.0, evidencia_id=ev_id
    )

    # Con evidencia 'soportado', el ahorro comprobado sigue siendo 0
    assert acciones.ahorro_total(conn_piloto) == 0.0
    assert repositorio.balance(conn_piloto)["ahorro_comprobado"] == 0.0

    # Cuando la evidencia pasa a 'verificado', el ahorro comprobado sube a 200.000
    with conn_piloto:
        conn_piloto.execute("UPDATE evidencia SET soporte = 'verificado' WHERE id = ?", (ev_id,))

    assert acciones.ahorro_total(conn_piloto) == pytest.approx(200_000.0)
    assert repositorio.balance(conn_piloto)["ahorro_comprobado"] == pytest.approx(200_000.0)
    ac_lista = next(a for a in acciones.listar_acciones(conn_piloto) if a["id"] == accion_id)
    assert acciones.ahorro_accion(ac_lista) == pytest.approx(200_000.0)

    # Bitácora debe tener crear, modificar y cerrar_accion
    logs = bitacora.listar(conn_piloto, entidad="accion_mejora", entidad_id=accion_id)
    acciones_registradas = [l["accion"] for l in logs]
    assert "crear" in acciones_registradas
    assert "modificar" in acciones_registradas
    assert "cerrar_accion" in acciones_registradas


def test_guardar_y_listar_cortes_mensuales(conn_piloto):
    personas = repositorio.listar_personas(conn_piloto)
    laura = next(p for p in personas if p["rol"] == "responsable")

    corte_id = acciones.guardar_corte_mensual(conn_piloto, laura["id"], fecha="2026-11-30")
    assert corte_id > 0

    cortes = acciones.cortes_mensuales(conn_piloto)
    assert len(cortes) == 1
    assert cortes[0]["fecha"] == "2026-11-30"
    assert cortes[0]["capital_riesgo"] > 0

    # No permite duplicado en la misma fecha sin permitir_actualizacion=True
    with pytest.raises(ValueError, match="Ya existe un corte"):
        acciones.guardar_corte_mensual(conn_piloto, laura["id"], fecha="2026-11-30")

    # Con permitir_actualizacion=True crea nuevo registro (sin borrar) y cortes_mensuales no repite fecha
    corte_id_2 = acciones.guardar_corte_mensual(
        conn_piloto, laura["id"], fecha="2026-11-30", permitir_actualizacion=True
    )
    assert corte_id_2 > corte_id
    cortes_act = acciones.cortes_mensuales(conn_piloto)
    assert len(cortes_act) == 1
    assert cortes_act[0]["id"] == corte_id_2

    logs = bitacora.listar(conn_piloto, entidad="corte_mensual", entidad_id=corte_id)
    assert len(logs) == 1
    assert logs[0]["accion"] == "crear"


def test_cerrar_accion_con_ahorro_negativo_exige_motivo(conn_piloto):
    personas = repositorio.listar_personas(conn_piloto)
    laura = next(p for p in personas if p["rol"] == "responsable")
    saber = repositorio.listar_saberes(conn_piloto)[0]

    accion_id = acciones.crear_accion(
        conn_piloto,
        laura["id"],
        {
            "saber_id": saber["id"],
            "descripcion": "Ajustar proceso de prueba",
            "responsable_id": laura["id"],
            "valor_antes": 5.0,
            "valor_unitario_cop": 25000.0,
        },
    )

    with pytest.raises(ValueError, match="motivo obligatorio"):
        acciones.actualizar_estado_accion(conn_piloto, laura["id"], accion_id, "cerrada", valor_despues=8.0)

    # Con motivo obligatorio permite cerrar y deja nota en bitácora
    acciones.actualizar_estado_accion(
        conn_piloto,
        laura["id"],
        accion_id,
        "cerrada",
        valor_despues=8.0,
        motivo_ahorro_negativo="Curva de adaptación inicial",
    )
    ac = acciones.obtener_accion(conn_piloto, accion_id)
    assert ac["estado"] == "cerrada"
    logs = bitacora.listar(conn_piloto, entidad="accion_mejora", entidad_id=accion_id)
    assert any("Curva de adaptación inicial" in str(l["detalle"].get("nota", "")) for l in logs)
