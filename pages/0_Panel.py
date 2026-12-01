"""Panel (solo responsables): Balance, Relevos, Procesos, Inventario y Reporte y configuración en pestañas.

Reusa las páginas existentes: cada pestaña ejecuta la página correspondiente dentro del Panel.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from core import auth

auth.requerir_sesion("responsable")
conn = auth.conexion()
CARPETA = Path(__file__).resolve().parent

PESTANAS = {
    "📊 Balance": None,
    "🕸️ Mapa de Conocimiento": "12_Mapa_conocimiento.py",
    "🔁 Relevos": "7_Relevos.py",
    "🗺️ Procesos": "10_Procesos.py",
    "📚 Inventario": "5_Inventario.py",
    "📄 Reporte y configuración": "8_Reporte_y_configuracion.py",
    "⚙️ Configurar empresa": "11_Configurar_empresa.py",
}
disponibles = [k for k, v in PESTANAS.items() if v is None or (CARPETA / v).exists()]
pestana = st.segmented_control("Panel", disponibles, default=disponibles[0], key="panel_pestana",
                               label_visibility="collapsed") or disponibles[0]

if PESTANAS[pestana] is None:
    from ui.balance import mostrar_balance

    st.title("📊 Balance")
    auth.mostrar_aviso()
    mostrar_balance(conn)
else:
    ruta = CARPETA / PESTANAS[pestana]
    exec(compile(ruta.read_text(encoding="utf-8"), str(ruta), "exec"),  # noqa: S102 — páginas propias del proyecto
         {"__name__": "__main__", "__file__": str(ruta)})
