"""Rendimiento: con 200 saberes, el balance y el inventario responden en menos de 2 segundos."""
from __future__ import annotations

import random
import time
from pathlib import Path

import pytest
import streamlit as st
from streamlit.testing.v1 import AppTest

from core import auth, calculos, config, db, repositorio
from seed.piloto_cafe import cargar_piloto

APP = str(Path(__file__).resolve().parent.parent / "app.py")
N_SABERES = 200
LIMITE_SEGUNDOS = 2.0


@pytest.fixture(scope="module")
def base_grande(tmp_path_factory):
    """Piloto + 188 saberes generados (200 en total), con 2 a 3 personas cada uno y varias validaciones."""
    carpeta = tmp_path_factory.mktemp("rendimiento")
    mp = pytest.MonkeyPatch()
    mp.setattr(config, "DATA_DIR", carpeta)
    mp.setattr(config, "DB_PATH", carpeta / "sigci.db")
    mp.setattr(config, "EVIDENCIAS_DIR", carpeta / "evidencias")
    st.cache_resource.clear()
    conn = db.conectar()
    cargar_piloto(conn)
    azar = random.Random(2026)
    personas = repositorio.listar_personas(conn)
    for p in personas:
        repositorio.aceptar_pacto(conn, p["id"])
    ids = {p["nombre"]: p["id"] for p in personas}
    proceso = repositorio.crear_proceso(conn, ids["Laura"], {"nombre": "Proceso de prueba"})
    repositorio.crear_actividad(conn, ids["Laura"], proceso, {"nombre": "Paso de prueba"})
    areas = ["Producción", "Calidad", "Bodega", "Comercial", "Contabilidad", "Compras"]
    for i in range(N_SABERES - 12):
        saber_id = repositorio.crear_saber(conn, ids["Laura"], {
            "nombre": f"Saber generado {i + 1}", "area": azar.choice(areas),
            "componente": azar.choice(["humano", "estructural", "relacional"]), "criticidad": azar.randint(1, 5),
            "horas_aprendizaje": azar.randint(8, 400), "dias_parada": azar.randint(0, 15),
            "nivel_doc_declarado": azar.randint(0, 3)})
        for p in azar.sample(personas, azar.randint(2, 3)):
            repositorio.asignar_dominio(conn, ids["Laura"], saber_id, p["id"], azar.randint(1, 4))
        if i % 10 == 0:  # algunas validaciones con evidencia de texto
            autor = azar.choice([p for p in personas if p["rol"] == "colaborador"])
            aporte = repositorio.registrar_aporte(conn, autor["id"], "se_hacer", f"Evidencia del saber {i + 1}", saber_id)
            repositorio.validar_aporte(conn, ids["Jorge"], aporte, {"tipo": "documentacion", "nivel": 2})
    yield conn
    conn.close()
    st.cache_resource.clear()
    mp.undo()


def _cronometrar(funcion, repeticiones: int = 3) -> float:
    mejor = float("inf")
    for _ in range(repeticiones):
        inicio = time.perf_counter()
        funcion()
        mejor = min(mejor, time.perf_counter() - inicio)
    return mejor


def test_hay_200_saberes(base_grande):
    assert len(repositorio.listar_saberes(base_grande)) == N_SABERES


def test_calculos_del_balance_e_inventario_rapidos(base_grande):
    t_balance = _cronometrar(lambda: calculos.indicadores_empresa(base_grande))
    t_tabla = _cronometrar(lambda: calculos.tabla_saberes(base_grande))
    t_buscar = _cronometrar(lambda: repositorio.buscar_saberes(base_grande, "producción laura"))
    print(f"\nbalance {t_balance * 1000:.0f} ms · tabla {t_tabla * 1000:.0f} ms · búsqueda {t_buscar * 1000:.0f} ms")
    assert t_balance < LIMITE_SEGUNDOS and t_tabla < LIMITE_SEGUNDOS and t_buscar < LIMITE_SEGUNDOS


def _entrar_como_laura() -> AppTest:
    conn = auth.conexion()
    laura = next(p for p in repositorio.listar_personas(conn) if p["nombre"] == "Laura")
    at = AppTest.from_file(APP, default_timeout=60).run()
    at.selectbox(key="entrar_persona").set_value(laura["id"])
    at.text_input(key="entrar_pin").input("1234")
    next(b for b in at.button if b.label == "Entrar").click().run()
    at.run()  # sincroniza la página tras el cambio de navegación
    return at


def test_pantallas_de_balance_e_inventario_en_menos_de_2_segundos(base_grande):
    auth.limpiar_fallos()
    at = _entrar_como_laura()
    assert not at.exception
    at.switch_page("pages/0_Panel.py").run()
    assert not at.exception
    t_balance = _cronometrar(lambda: at.run(), repeticiones=2)          # Balance es la primera pestaña del Panel
    assert [t.value for t in at.title] == ["📊 Balance"] and len(at.metric) >= 3
    at.switch_page("pages/5_Inventario.py").run()
    assert not at.exception and len(at.dataframe[0].value) == N_SABERES
    t_inventario = _cronometrar(lambda: at.run(), repeticiones=2)
    print(f"\npantalla Balance {t_balance:.2f} s · pantalla Inventario {t_inventario:.2f} s")
    assert t_balance < LIMITE_SEGUNDOS, f"Balance tardó {t_balance:.2f} s"
    assert t_inventario < LIMITE_SEGUNDOS, f"Inventario tardó {t_inventario:.2f} s"
