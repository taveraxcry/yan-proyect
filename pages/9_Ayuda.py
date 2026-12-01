"""Página 9 — Ayuda de Relevo (delega en ui/ayuda.py)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from core import config  # noqa: E402
from ui.ayuda import mostrar_ayuda  # noqa: E402

nombre_app = getattr(config, "NOMBRE_APP", "Relevo")
st.set_page_config(page_title=f"Ayuda — {nombre_app}", page_icon="❓", layout="wide")

mostrar_ayuda()
