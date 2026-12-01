"""Página 12 — Mapa de Conocimiento (grafo interactivo + base de datos de consultas)."""
from __future__ import annotations

from core import auth
from ui.mapa_conocimiento import mostrar_mapa_conocimiento

conn = auth.conexion()
mostrar_mapa_conocimiento(conn)
