"""Página 3 — Asistente de conocimiento (visible para todos los roles).

Responde preguntas consultando únicamente procedimientos validados, cita al mentor autor
y registra lagunas de conocimiento cuando ningún procedimiento responde la duda.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from core import auth, config, ia, repositorio  # noqa: E402

st.set_page_config(
    page_title=f"Asistente — {getattr(config, 'NOMBRE_APP', 'Relevo')}",
    page_icon="💬",
    layout="wide",
)

auth.requerir_sesion()
conn = auth.conexion()
persona_id = int(st.session_state["persona_id"])
nombre_app = getattr(config, "NOMBRE_APP", "Relevo")

st.title(f"💬 Asistente de {nombre_app}")
st.caption(
    "Pregunta cualquier duda sobre cómo hacer una tarea en la empresa. "
    "El asistente responde usando solo procedimientos validados y cita a su autor."
)
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")

# Estado de la IA (Groq o sin internet)
est_ia = ia.estado()
if est_ia["disponible"]:
    st.success(f"🤖 Modo IA activo: {est_ia['detalle']}")
else:
    st.info(f"💻 Modo local sin internet: {est_ia['detalle']}")

# Carga de procedimientos validados (compatible aunque Claude Code esté terminando la migración)
if hasattr(repositorio, "procedimientos_validados"):
    try:
        procedimientos = repositorio.procedimientos_validados(conn)
    except Exception:
        procedimientos = []
else:
    procedimientos = []

with st.expander(f"📚 Procedimientos validados disponibles ({len(procedimientos)})", expanded=False):
    if not procedimientos:
        st.info(
            "Todavía no hay procedimientos validados. Cuando un mentor termine un Café y el responsable "
            "valide su procedimiento, aparecerá aquí."
        )
    else:
        for p in procedimientos:
            st.markdown(f"- **{p.get('saber', 'Saber')}** — documentado por **{p.get('autor', 'Mentor')}**")

# Historial de conversación en sesión
historial = st.session_state.setdefault("chat_asistente", [])

for idx, item in enumerate(historial):
    with st.chat_message("user"):
        st.write(item["pregunta"])
    with st.chat_message("assistant"):
        st.markdown(item["respuesta"])
        fuentes = item.get("fuentes") or []
        if fuentes:
            citas = " · ".join(f"**{f['saber']}** (autor: {f['autor']})" for f in fuentes)
            st.caption(f"📖 Fuentes: {citas}")
        elif item.get("es_laguna"):
            st.warning("🔎 Esta pregunta quedó registrada como una **laguna de conocimiento** para documentar.")

        consulta_id = item.get("consulta_id")
        if consulta_id and hasattr(repositorio, "marcar_utilidad_consulta") and item.get("util") is None:
            c_u1, c_u2, _ = st.columns([1, 1, 6])
            if c_u1.button("👍 Útil", key=f"util_si_{idx}_{consulta_id}"):
                try:
                    repositorio.marcar_utilidad_consulta(conn, persona_id, consulta_id, True)
                    item["util"] = True
                    st.rerun()
                except Exception as exc:
                    auth.mostrar_error_inesperado(exc)
            if c_u2.button("👎 No me sirvió", key=f"util_no_{idx}_{consulta_id}"):
                try:
                    repositorio.marcar_utilidad_consulta(conn, persona_id, consulta_id, False)
                    item["util"] = False
                    st.rerun()
                except Exception as exc:
                    auth.mostrar_error_inesperado(exc)
        elif item.get("util") is True:
            st.caption("👍 Marcaste esta respuesta como útil.")
        elif item.get("util") is False:
            st.caption("👎 Marcaste que esta respuesta necesita mejorar.")

# Entrada de nueva pregunta
pregunta = st.chat_input("Escribe tu pregunta sobre cualquier tarea o proceso de la empresa...")
if pregunta and pregunta.strip():
    try:
        res = ia.responder_consulta(pregunta.strip(), procedimientos)
        fuentes = res.get("fuentes") or []
        saber_id_match = None
        if fuentes:
            proc_match = next((p for p in procedimientos if p["id"] == fuentes[0]["procedimiento_id"]), None)
            if proc_match:
                saber_id_match = proc_match.get("saber_id")

        consulta_id = None
        if hasattr(repositorio, "registrar_consulta"):
            try:
                consulta_id = repositorio.registrar_consulta(
                    conn,
                    persona_id,
                    pregunta.strip(),
                    res["respuesta"],
                    fuentes,
                    bool(res["es_laguna"]),
                    saber_id_match,
                )
            except Exception:
                consulta_id = None

        historial.append(
            {
                "pregunta": pregunta.strip(),
                "respuesta": res["respuesta"],
                "fuentes": fuentes,
                "es_laguna": bool(res["es_laguna"]),
                "modo": res.get("modo", "sin_internet"),
                "consulta_id": consulta_id,
                "util": None,
            }
        )
        st.rerun()
    except Exception as exc:
        auth.mostrar_error_inesperado(exc)
