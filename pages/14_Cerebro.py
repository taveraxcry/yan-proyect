"""Página 14 — 🧠 Cerebro: por validar, conocimiento de la empresa y base oficial de cada agente."""
from __future__ import annotations

from core import auth

try:
    from ui.cerebro import mostrar_cerebro

    mostrar_cerebro(auth.conexion())
except Exception as exc:  # noqa: BLE001 — st.rerun/st.switch_page son BaseException y no se atrapan aquí
    auth.mostrar_error_inesperado(exc)
