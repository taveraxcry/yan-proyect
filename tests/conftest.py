"""Cada prueba usa una carpeta data/ temporal, nunca la base real."""
from __future__ import annotations

import pytest

from core import config, db


@pytest.fixture(autouse=True)
def _sin_regenerar_demo(monkeypatch):
    """Las pruebas cargan a propósito el piloto de Café Altura: que auth.conexion() no lo reemplace
    (la regeneración se prueba aparte, activándola a mano)."""
    monkeypatch.setattr(config, "REGENERAR_DEMO_OBSOLETA", False)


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
