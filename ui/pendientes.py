"""Bandeja 🔔 Pendientes: gobernanza del conocimiento ("cero basura en la IA").

1. Procesos en cuarentena por validar: «✅ Aprobar» los vuelve respaldo oficial del chat (nodo verde en el Mapa y
   menos Capital en Riesgo); «❌ Rechazar» los devuelve a borrador con un motivo (nunca llegan al chat).
2. Preguntas sin respaldo detectadas en el chat: «✍️ Documentar» abre el formulario ya preparado; «Descartar» la
   cierra (queda en la bitácora).
La pantalla no calcula nada: usa core/relevo.py y core/repositorio.py.
"""
from __future__ import annotations

import sqlite3
from typing import Any

import streamlit as st

from core import auth, calculos, config, especialistas, relevo, repositorio


def _preparar_documentacion(conn: sqlite3.Connection, consulta: dict[str, Any]) -> None:
    """Callback de «✍️ Documentar»: abre «✨ Documentar un proceso» con el especialista y el proceso elegidos."""
    ids_especialistas = {e["id"] for e in especialistas.listar_especialistas(conn)}
    st.session_state["modo_documentar"] = True
    if consulta.get("especialista_id") in ids_especialistas:
        st.session_state["doc_autor_id"] = consulta["especialista_id"]
        st.session_state["contacto_activo_id"] = consulta["especialista_id"]
    st.session_state["doc_saber_id"] = consulta.get("saber_id") or 0
    st.session_state["doc_texto"] = f"Pregunta que hay que responder: «{consulta['pregunta']}»\n\nPaso a paso: "


def _bloque_cuarentena(conn: sqlite3.Connection, procs: list[dict[str, Any]], persona_id: int | None) -> None:
    st.subheader(f"🛡️ Procesos en cuarentena por validar ({len(procs)})")
    st.caption("Ningún proceso nuevo llega al chat de los especialistas hasta que un responsable lo apruebe aquí.")
    if not procs:
        st.success("Todos los procedimientos documentados están aprobados y activos en los especialistas.", icon="✅")
        return
    persona = repositorio.obtener_persona(conn, persona_id) if persona_id else None
    for proc in procs:
        # Aprueba la persona que está usando la app, si es responsable y no es la autora (nadie valida lo propio)
        validador = persona if (persona and persona["rol"] == "responsable"
                                and persona["id"] != proc["autor_id"]) else None
        autor = proc.get("autor_nombre") or "Especialista"
        with st.container(border=True):
            st.markdown(f"**{proc['saber_codigo']} · {proc['saber_nombre']}**")
            st.caption(
                f"Especialista / área: {proc.get('autor_area') or 'General'} · Autor: {autor}"
                f"{' (' + proc['autor_cargo'] + ')' if proc.get('autor_cargo') else ''} · Versión {proc['version']} · "
                f"{calculos.formato_fecha(proc.get('creado_en'))} · "
                f"Estado: **{config.ETIQUETA_ESTADO_PROCEDIMIENTO[config.ESTADO_CUARENTENA]}**"
            )
            with st.expander("Ver paso a paso", expanded=len(procs) == 1):
                st.markdown(proc["contenido_md"])
            motivo = st.text_input("Motivo si lo rechazas (opcional)", key=f"pend_motivo_{proc['id']}",
                                   placeholder="Ej.: faltan los documentos que exige la DIAN")
            with st.container(horizontal=True):
                aprobar = st.button("✅ Aprobar", key=f"pend_aprobar_{proc['id']}", type="primary",
                                    width="content", disabled=validador is None)
                rechazar = st.button("❌ Rechazar", key=f"pend_rechazar_{proc['id']}", width="content",
                                     disabled=validador is None)
            if validador is None:
                st.caption("Lo aprueba un responsable distinto del autor (nadie valida lo propio).")
                continue
            if aprobar:
                try:
                    res = relevo.aprobar_desde_pendientes(conn, validador["id"], proc["id"])
                except repositorio.ErrorSIGCI as exc:
                    st.error(str(exc))
                else:
                    auth.avisar(
                        f"«{proc['saber_nombre']}» quedó aprobado: ya es respaldo oficial en el chat de {autor}. "
                        f"Capital en riesgo: {calculos.formato_pesos(res['antes']['capital_riesgo_total'])} → "
                        f"{calculos.formato_pesos(res['despues']['capital_riesgo_total'])}."
                    )
                    st.rerun()
            if rechazar:
                try:
                    relevo.rechazar_desde_pendientes(conn, validador["id"], proc["id"], motivo)
                except repositorio.ErrorSIGCI as exc:
                    st.error(str(exc))
                else:
                    auth.avisar(f"«{proc['saber_nombre']}» fue rechazado y devuelto a {autor}. No llegará al chat.")
                    st.rerun()


def _bloque_vacios(conn: sqlite3.Connection, lagunas: list[dict[str, Any]]) -> None:
    st.subheader(f"❓ Preguntas sin respaldo detectadas en el chat ({len(lagunas)})")
    st.caption("Dudas que los especialistas respondieron solo con la guía general porque no hay proceso interno aprobado.")
    if not lagunas:
        st.success("Todas las preguntas del chat tienen un proceso interno aprobado que las respalda.", icon="✅")
        return
    for lag in lagunas:
        proceso = f"{lag['saber_codigo']} · {lag['saber_nombre']}" if lag.get("saber_codigo") else "Tema general"
        with st.container(border=True):
            st.markdown(f"**«{lag['pregunta']}»**")
            st.caption(f"Especialista: **{lag.get('especialista_nombre') or 'Asistente general'}** · "
                       f"Proceso relacionado: {proceso} · {calculos.formato_fecha(lag.get('creado_en'))}")
            with st.container(horizontal=True):
                if st.button("✍️ Documentar", key=f"pend_documentar_{lag['id']}", type="primary", width="content",
                             on_click=_preparar_documentacion, args=(conn, lag)):
                    st.switch_page("pages/0_Chat.py")
                if st.button("Descartar", key=f"pend_desc_lag_{lag['id']}", width="content"):
                    repositorio.marcar_laguna_atendida(conn, st.session_state.get("persona_id"), lag["id"])
                    auth.avisar("Pregunta descartada de la bandeja (queda registrada en la bitácora).")
                    st.rerun()


def mostrar_pendientes(conn: sqlite3.Connection) -> None:
    """Bandeja de la persona actual: respuestas por validar, procesos en cuarentena (responsables), preguntas
    sin respaldo de su área y la nota de la fase Beta."""
    from ui.cerebro import bloque_por_validar, persona_actual

    st.title("🔔 Pendientes")
    auth.mostrar_aviso()
    persona_id = persona_actual()
    conteo = relevo.contar_bandeja(conn, persona_id)
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Total pendientes", conteo["total"])
    c2.metric("Respuestas por validar", conteo["respuestas"])
    c3.metric("Procesos en cuarentena", conteo["cuarentena"])
    c4.metric("Preguntas sin respaldo", conteo["vacios"])
    st.divider()
    bloque_por_validar(conn, "pend")
    if auth.es_responsable():
        st.divider()
        _bloque_cuarentena(conn, relevo.procedimientos_por_validar(conn), persona_id)
    st.divider()
    # más recientes primero
    _bloque_vacios(conn, list(reversed(relevo.vacios_de(conn, persona_id))))
    st.divider()
    st.caption(config.NOTA_FASE_BETA)
