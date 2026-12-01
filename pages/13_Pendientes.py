"""Página 13 — 🔔 Pendientes: procesos en cuarentena por validar y preguntas del chat sin respaldo."""
from __future__ import annotations

from core import auth

try:
    from ui.pendientes import mostrar_pendientes

    mostrar_pendientes(auth.conexion())
except Exception as exc:  # noqa: BLE001 — st.rerun/st.switch_page son BaseException y no se atrapan aquí
    auth.mostrar_error_inesperado(exc)
