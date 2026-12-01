"""Página 12 — Mapa de Conocimiento (grafo interactivo + base de datos de consultas).

auth.conexion() deja la base migrada (columna consulta.especialista_id incluida) y con la demo vigente
antes de cualquier consulta, aunque la página se abra sola o dentro del Panel.
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
if str(RAIZ) not in sys.path:
    sys.path.insert(0, str(RAIZ))

from core import auth  # noqa: E402

try:
    from ui.mapa_conocimiento import mostrar_mapa_conocimiento

    mostrar_mapa_conocimiento(auth.conexion())
except Exception as exc:  # noqa: BLE001 — st.rerun/st.stop son BaseException y no se atrapan aquí
    auth.mostrar_error_inesperado(exc)
