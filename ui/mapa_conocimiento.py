"""Mapa de Conocimiento visual (grafo interactivo Plotly + base de consultas filtrable)."""
from __future__ import annotations

import logging
import math
import sqlite3
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import calculos, config, especialistas, repositorio

_COLOR_ESPECIALISTA = "#1E3A8A"   # Azul Marino Institucional
_COLOR_SABER_OK = "#059669"       # Verde Esmeralda (documentado)
_COLOR_SABER_RIESGO = "#D97706"   # Ámbar Sobrio (en riesgo / pendiente)
_COLOR_PREGUNTA = "#2563EB"       # Azul Zafiro (consultas del chat)
_COLOR_ARISTA = "#CBD5E1"         # Línea fina pizarra


def _acortar(texto: str, maximo: int = 34) -> str:
    limpio = " ".join((texto or "").strip().split())
    return limpio if len(limpio) <= maximo else limpio[: maximo - 1].rstrip() + "…"


def construir_grafo_conocimiento(conn: sqlite3.Connection) -> tuple[go.Figure, dict[str, Any]]:
    """Construye el grafo interactivo (go.Scatter) conectando Especialistas, Saberes y Consultas."""
    esps = especialistas.listar_especialistas(conn)
    saberes = repositorio.listar_saberes(conn)
    dominios = repositorio.listar_dominios(conn)
    validados_ids = {p["saber_id"] for p in repositorio.procedimientos_validados(conn)}
    evals = {e["id"]: e for e in repositorio.evaluaciones(conn)}
    consultas = repositorio.listar_consultas_detalladas(conn)

    # Posiciones de especialistas en anillo interior (radio 1.4)
    n_esp = max(1, len(esps))
    pos_esp: dict[int, tuple[float, float]] = {}
    ang_esp: dict[int, float] = {}
    for i, e in enumerate(esps):
        ang = (2 * math.pi * i / n_esp) + (math.pi / 6)
        ang_esp[e["id"]] = ang
        pos_esp[e["id"]] = (1.4 * math.cos(ang), 1.4 * math.sin(ang))

    # Mapear cada saber a su especialista principal (mayor nivel >= 2)
    doms_por_saber: dict[int, list[dict[str, Any]]] = {}
    for d in dominios:
        if (d.get("nivel") or 0) >= config.NIVEL_MINIMO_DOMINIO:
            doms_por_saber.setdefault(d["saber_id"], []).append(d)

    saberes_por_esp: dict[int | None, list[dict[str, Any]]] = {}
    for s in saberes:
        candidatos = [d for d in doms_por_saber.get(s["id"], []) if d["persona_id"] in pos_esp]
        primario = max(candidatos, key=lambda d: (d.get("nivel") or 0, d.get("verificado") or 0), default=None)
        saberes_por_esp.setdefault(primario["persona_id"] if primario else None, []).append(s)

    # Posiciones de saberes en anillo medio (radio 2.8) cerca de su especialista principal
    pos_saber: dict[int, tuple[float, float]] = {}
    ang_saber: dict[int, float] = {}
    for esp_id, grupo in saberes_por_esp.items():
        base_ang = ang_esp.get(esp_id, 0.0) if esp_id is not None else 0.0
        k = len(grupo)
        for j, s in enumerate(grupo):
            offset = (j - (k - 1) / 2.0) * 0.28
            ang = base_ang + offset
            ang_saber[s["id"]] = ang
            pos_saber[s["id"]] = (2.8 * math.cos(ang), 2.8 * math.sin(ang))

    # Posiciones de consultas en anillo exterior (radio 4.15) cerca de su especialista o saber
    consultas_por_ancla: dict[str, list[dict[str, Any]]] = {}
    for q in consultas[:40]:  # hasta 40 consultas más recientes para mantener claridad visual
        ancla = f"e:{q['especialista_id']}" if q.get("especialista_id") in ang_esp else (
            f"s:{q['saber_id']}" if q.get("saber_id") in ang_saber else "x:0"
        )
        consultas_por_ancla.setdefault(ancla, []).append(q)

    pos_q: dict[int, tuple[float, float]] = {}
    for ancla, grupo in consultas_por_ancla.items():
        if ancla.startswith("e:"):
            base_ang = ang_esp[int(ancla[2:])]
        elif ancla.startswith("s:"):
            base_ang = ang_saber[int(ancla[2:])]
        else:
            base_ang = 0.0
        k = len(grupo)
        for j, q in enumerate(grupo):
            offset = (j - (k - 1) / 2.0) * 0.18
            ang = base_ang + offset
            radio = 4.15 + (0.28 if j % 2 == 1 else 0.0)
            pos_q[q["id"]] = (radio * math.cos(ang), radio * math.sin(ang))

    # Aristas (líneas finas #CBD5E1)
    edge_x: list[float | None] = []
    edge_y: list[float | None] = []

    def _agregar_arista(p1: tuple[float, float] | None, p2: tuple[float, float] | None) -> None:
        if p1 and p2:
            edge_x.extend([p1[0], p2[0], None])
            edge_y.extend([p1[1], p2[1], None])

    # 1. Especialista <-> Saber
    for s in saberes:
        for d in doms_por_saber.get(s["id"], []):
            _agregar_arista(pos_esp.get(d["persona_id"]), pos_saber.get(s["id"]))

    # 2. Consulta <-> Especialista y Consulta <-> Saber
    for q in consultas[:40]:
        pq = pos_q.get(q["id"])
        if q.get("especialista_id") in pos_esp:
            _agregar_arista(pq, pos_esp[q["especialista_id"]])
        if q.get("saber_id") in pos_saber:
            _agregar_arista(pq, pos_saber[q["saber_id"]])

    fig = go.Figure()

    # Trazo 0: Conexiones
    fig.add_trace(
        go.Scatter(
            x=edge_x,
            y=edge_y,
            mode="lines",
            line={"width": 1.3, "color": _COLOR_ARISTA},
            hoverinfo="none",
            showlegend=False,
        )
    )

    # Conteo de consultas por especialista para hover
    conteo_q_esp: dict[int, int] = {}
    for q in consultas:
        if q.get("especialista_id"):
            conteo_q_esp[q["especialista_id"]] = conteo_q_esp.get(q["especialista_id"], 0) + 1

    # Trazo 1: Especialistas (Azul Marino #1E3A8A, grandes)
    if esps:
        fig.add_trace(
            go.Scatter(
                x=[pos_esp[e["id"]][0] for e in esps],
                y=[pos_esp[e["id"]][1] for e in esps],
                mode="markers+text",
                name="Especialistas",
                text=[(str(e.get("nombre") or "?").split() or ["?"])[0] for e in esps],
                textposition="bottom center",
                textfont={"size": 12, "color": "#0F172A"},
                hoverinfo="text",
                hovertext=[
                    f"<b>{e.get('nombre') or '?'}</b><br>{e.get('cargo') or '—'} · {e.get('area') or 'General'}<br>"
                    f"Especialidad: {e.get('etiqueta_corta') or '—'}<br>"
                    f"Consultas atendidas: {conteo_q_esp.get(e['id'], 0)}"
                    for e in esps
                ],
                marker={
                    "size": 26,
                    "color": _COLOR_ESPECIALISTA,
                    "line": {"width": 2.5, "color": "#FFFFFF"},
                },
            )
        )

    # Trazo 2 y 3: Procesos / Saberes (Documentados verde #059669 vs En riesgo ámbar #D97706)
    sab_ok = [s for s in saberes if s["id"] in validados_ids and s["id"] in pos_saber]
    sab_riesgo = [s for s in saberes if s["id"] not in validados_ids and s["id"] in pos_saber]

    for grupo_s, nombre_trazo, color_s, estado_txt in (
        (sab_ok, "Procesos documentados", _COLOR_SABER_OK, "Documentado y validado"),
        (sab_riesgo, "Procesos en riesgo / pendientes", _COLOR_SABER_RIESGO, "Pendiente de documentar"),
    ):
        if not grupo_s:
            continue
        fig.add_trace(
            go.Scatter(
                x=[pos_saber[s["id"]][0] for s in grupo_s],
                y=[pos_saber[s["id"]][1] for s in grupo_s],
                mode="markers+text",
                name=nombre_trazo,
                text=[s.get("codigo") or "" for s in grupo_s],
                textposition="top center",
                textfont={"size": 10, "color": "#475569"},
                hoverinfo="text",
                hovertext=[
                    f"<b>{s.get('codigo') or ''} · {s.get('nombre') or ''}</b><br>"
                    f"Área: {s.get('area') or 'General'}<br>"
                    f"Estado: {estado_txt}<br>"
                    f"Capital en riesgo: {calculos.formato_pesos((evals.get(s['id']) or {}).get('capital_riesgo') or 0)}"
                    for s in grupo_s
                ],
                marker={
                    "size": 19,
                    "color": color_s,
                    "symbol": "diamond",
                    "line": {"width": 2, "color": "#FFFFFF"},
                },
            )
        )

    # Trazo 4: Preguntas del chat (Azul Zafiro #2563EB, pequeños)
    qs_visibles = [q for q in consultas[:40] if q["id"] in pos_q]
    if qs_visibles:
        fig.add_trace(
            go.Scatter(
                x=[pos_q[q["id"]][0] for q in qs_visibles],
                y=[pos_q[q["id"]][1] for q in qs_visibles],
                mode="markers",
                name="Consultas del chat",
                hoverinfo="text",
                hovertext=[
                    f"<b>Consulta:</b> {_acortar(q.get('pregunta') or '', 95)}<br>"
                    f"Especialista: {q.get('especialista_nombre') or 'Asistente general'}<br>"
                    f"Estado: {q.get('estado_respaldo') or '—'}<br>"
                    f"Fecha: {calculos.formato_fecha(q.get('creado_en'))}"
                    for q in qs_visibles
                ],
                marker={
                    "size": 11,
                    "color": _COLOR_PREGUNTA,
                    "line": {"width": 1.5, "color": "#FFFFFF"},
                },
            )
        )

    fig.update_layout(
        plot_bgcolor="#FFFFFF",
        paper_bgcolor="#FFFFFF",
        margin={"l": 10, "r": 10, "t": 44, "b": 10},
        height=500,
        hovermode="closest",
        legend={
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.01,
            "xanchor": "center",
            "x": 0.5,
            "font": {"size": 12, "color": "#0F172A"},
        },
        xaxis={"visible": False, "showgrid": False, "zeroline": False},
        yaxis={"visible": False, "showgrid": False, "zeroline": False, "scaleanchor": "x", "scaleratio": 1},
    )

    resumen = {
        "especialistas": len(esps),
        "saberes_documentados": len(sab_ok),
        "saberes_riesgo": len(sab_riesgo),
        "consultas_total": len(consultas),
    }
    return fig, resumen


def mostrar_mapa_conocimiento(conn: sqlite3.Connection) -> None:
    """Renderiza el Mapa de Conocimiento (grafo interactivo + tabla filtrable de consultas)."""
    st.title("🕸️ Mapa de Conocimiento")
    st.caption(
        "Visualización en vivo de cómo se conectan los especialistas, los procesos documentados y las consultas del chat."
    )

    try:
        fig, resumen = construir_grafo_conocimiento(conn)
    except Exception:  # noqa: BLE001 — si el grafo falla, la tabla de consultas igual se muestra
        logging.getLogger("sigci").exception("No se pudo construir el grafo del Mapa de Conocimiento")
        fig, resumen = None, None

    if resumen is not None:
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Especialistas", resumen["especialistas"])
        m2.metric("Procesos documentados", resumen["saberes_documentados"])
        m3.metric("Procesos en riesgo", resumen["saberes_riesgo"])
        m4.metric("Consultas recopiladas", resumen["consultas_total"])

    st.subheader("Mapa interactivo de conexiones")
    if fig is not None:
        st.plotly_chart(fig, width="stretch")
    else:
        st.info("El mapa visual no está disponible en este momento. La base de consultas sigue abajo.")

    st.divider()

    # Bloque 2: Base de Datos de Consultas (Tabla filtrable)
    st.subheader("Base de datos de consultas")
    consultas = repositorio.listar_consultas_detalladas(conn)
    if not consultas:
        st.info("Todavía no hay consultas registradas. Haz una pregunta en el Chat para verla aquí en tiempo real.")
        return

    especialistas_unicos = sorted(
        {c.get("especialista_nombre") or "Asistente general" for c in consultas}
    )

    f1, f2 = st.columns([2, 1])
    with f1:
        busqueda = st.text_input(
            "Buscar en preguntas o respuestas",
            placeholder="Ej.: DEX, certificado de origen, Incoterms, Formulario 2...",
            key="mapa_buscar_consulta",
        )
    with f2:
        filtro_esp = st.selectbox(
            "Filtrar por especialista",
            ["Todos"] + especialistas_unicos,
            key="mapa_filtro_especialista",
        )

    termino = calculos.normalizar_texto(busqueda or "")
    filtradas = []
    for c in consultas:
        esp_nom = c.get("especialista_nombre") or "Asistente general"
        if filtro_esp != "Todos" and esp_nom != filtro_esp:
            continue
        if termino:
            bolsa = calculos.normalizar_texto(
                f"{c.get('pregunta') or ''} {c.get('respuesta') or ''} {esp_nom} {c.get('saber_nombre') or ''}"
            )
            if termino not in bolsa:
                continue
        filtradas.append(
            {
                "Pregunta": c.get("pregunta") or "",
                "Especialista": esp_nom,
                "Proceso / Saber": (
                    f"{c['saber_codigo']} · {c['saber_nombre']}"
                    if c.get("saber_codigo")
                    else "Consulta general"
                ),
                "Estado": c.get("estado_respaldo") or "—",
                "Fecha": calculos.formato_fecha(c.get("creado_en")),
            }
        )

    if not filtradas:
        st.info("Ninguna consulta coincide con el filtro actual.")
        return

    df = pd.DataFrame(filtradas)
    st.dataframe(df, width="stretch", hide_index=True)
