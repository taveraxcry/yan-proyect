"""Balance ejecutivo (primera pestaña del Panel de Relevo).

Muestra arriba 3 cifras clave (capital en riesgo, relevos activos, cobertura de procesos),
el bloque «Qué atender hoy» y el botón «¿Cómo funciona?»; el resto del análisis queda
organizado en secciones plegables.
"""
from __future__ import annotations

import sqlite3
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import analisis, calculos, config, repositorio
from ui.ayuda import mostrar_ayuda

_COLORES_SEMAFORO = {
    "rojo": config.COLOR_ROJO,
    "amarillo": config.COLOR_AMARILLO,
    "verde": config.COLOR_VERDE,
}

_ETIQUETAS_SEMAFORO = {
    "rojo": "🔴 Alto",
    "amarillo": "🟠 Medio",
    "verde": "🟢 Bajo",
}


def _aportes_validados_por_persona(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Lista alfabética (sin ranking ni puntos) de aportes validados por persona."""
    filas = conn.execute(
        """
        SELECT p.nombre, COALESCE(p.cargo, '') AS cargo, COALESCE(p.area, '') AS area,
               COUNT(a.id) AS aportes_validados
        FROM persona p
        LEFT JOIN aporte a
          ON a.persona_id = p.id AND a.estado = 'validado'
        WHERE p.activo = 1
        GROUP BY p.id
        ORDER BY p.nombre ASC
        """
    ).fetchall()
    return [dict(r) for r in filas]


def _grafica_capital_en_riesgo(evaluaciones: list[dict[str, Any]]) -> go.Figure:
    ordenadas = sorted(evaluaciones, key=lambda e: e["capital_riesgo"])
    etiquetas = [f"{e['codigo']} · {e['nombre']}" for e in ordenadas]
    valores = [e["capital_riesgo"] for e in ordenadas]
    colores = [_COLORES_SEMAFORO.get(e["semaforo_verificado"], config.COLOR_PRIMARIO) for e in ordenadas]
    textos = [calculos.formato_pesos(v) for v in valores]
    custom = [
        [
            calculos.formato_porcentaje(e["solidez_verificada"]),
            f"{e['riesgo_verificado']:.2f}".replace(".", ","),
            _ETIQUETAS_SEMAFORO.get(e["semaforo_verificado"], ""),
        ]
        for e in ordenadas
    ]

    fig = go.Figure(
        go.Bar(
            x=valores,
            y=etiquetas,
            orientation="h",
            marker_color=colores,
            text=textos,
            textposition="outside",
            cliponaxis=False,
            customdata=custom,
            hovertemplate=(
                "<b>%{y}</b><br>"
                "Capital en riesgo: %{text}<br>"
                "Solidez verificada: %{customdata[0]}<br>"
                "Riesgo verificado: %{customdata[1]} (%{customdata[2]})"
                "<extra></extra>"
            ),
        )
    )
    fig.update_layout(
        height=max(320, 38 * len(ordenadas) + 80),
        margin=dict(l=10, r=120, t=20, b=30),
        xaxis=dict(title="Capital en riesgo (COP)", tickprefix="$", separatethousands=True, gridcolor="#E8EDF2"),
        yaxis=dict(title="", automargin=True),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=config.COLOR_TEXTO, size=12),
    )
    return fig


def _grafica_por_componente(componentes: list[dict[str, Any]]) -> go.Figure:
    nombres = [c["nombre_tecnico"] for c in componentes]
    icc_dec = [c["icc_declarado"] for c in componentes]
    icc_ver = [c["icc_verificado"] for c in componentes]

    fig = go.Figure(
        data=[
            go.Bar(
                name="Declarado (%)",
                x=nombres,
                y=icc_dec,
                marker_color=config.COLOR_ACENTO,
                text=[calculos.formato_porcentaje(v) for v in icc_dec],
                textposition="outside",
            ),
            go.Bar(
                name="Verificado (%)",
                x=nombres,
                y=icc_ver,
                marker_color=config.COLOR_PRIMARIO,
                text=[calculos.formato_porcentaje(v) for v in icc_ver],
                textposition="outside",
            ),
        ]
    )
    fig.update_layout(
        barmode="group",
        height=320,
        margin=dict(l=10, r=10, t=30, b=30),
        yaxis=dict(title="Conocimiento respaldado (%)", range=[0, 110], gridcolor="#E8EDF2"),
        xaxis=dict(title=""),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=config.COLOR_TEXTO, size=12),
    )
    return fig


def _grafica_cobertura_procesos(procesos: list[dict[str, Any]]) -> go.Figure:
    nombres = [p.get("nombre", "Proceso") for p in procesos]
    doc = [float(p.get("porcentaje_documentado", p.get("pct_documentado", 0.0))) for p in procesos]
    prob = [float(p.get("porcentaje_probado", p.get("pct_probado", 0.0))) for p in procesos]

    fig = go.Figure(
        data=[
            go.Bar(
                name="Documentado (%)",
                x=nombres,
                y=doc,
                marker_color=config.COLOR_ACENTO,
                text=[calculos.formato_porcentaje(v) for v in doc],
                textposition="outside",
            ),
            go.Bar(
                name="Probado (%)",
                x=nombres,
                y=prob,
                marker_color=config.COLOR_PRIMARIO,
                text=[calculos.formato_porcentaje(v) for v in prob],
                textposition="outside",
            ),
        ]
    )
    fig.update_layout(
        barmode="group",
        height=320,
        margin=dict(l=10, r=10, t=30, b=30),
        yaxis=dict(title="Cobertura (%)", range=[0, 110], gridcolor="#E8EDF2"),
        xaxis=dict(title=""),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=config.COLOR_TEXTO, size=12),
    )
    return fig


def mostrar_balance(conn: sqlite3.Connection) -> None:
    """Renderiza el Balance ejecutivo como primera pestaña del Panel."""
    empresa = repositorio.obtener_empresa(conn)
    nombre_empresa = empresa["nombre"] if empresa else "Empresa"

    col_tit, col_ayuda = st.columns([4, 1])
    with col_tit:
        st.subheader(f"Resumen ejecutivo — {nombre_empresa}")
        if repositorio.es_piloto(conn):
            st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")
    with col_ayuda:
        with st.popover("❓ ¿Cómo funciona?", width="stretch"):
            mostrar_ayuda()

    indicadores = repositorio.balance(conn)
    evaluaciones = repositorio.evaluaciones(conn)

    try:
        ind_rel = calculos.indicadores_relevo(conn) if hasattr(calculos, "indicadores_relevo") else {}
    except Exception:
        ind_rel = {}

    try:
        procesos_cov = calculos.cobertura_procesos(conn) if hasattr(calculos, "cobertura_procesos") else None
    except Exception:
        procesos_cov = None

    # 1. Arriba: 3 cifras principales (capital en riesgo, relevos activos, cobertura de procesos)
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric(
            label="Capital en riesgo total",
            value=calculos.formato_pesos(indicadores["capital_riesgo_total"]),
            delta=f"Declarado: {calculos.formato_pesos(indicadores['capital_riesgo_total_declarado'])}",
            delta_color="off",
        )
    with c2:
        st.metric(
            label="Relevos activos",
            value=str(ind_rel.get("relevos_activos", 0)),
            delta=f"Completados: {ind_rel.get('relevos_completados', 0)}",
            delta_color="off",
        )
    with c3:
        if procesos_cov:
            prom_prob = sum(float(p.get("porcentaje_probado", p.get("pct_probado", 0.0))) for p in procesos_cov) / len(procesos_cov)
            prom_doc = sum(float(p.get("porcentaje_documentado", p.get("pct_documentado", 0.0))) for p in procesos_cov) / len(procesos_cov)
            st.metric(
                label="Cobertura de procesos",
                value=calculos.formato_porcentaje(prom_prob),
                delta=f"Documentado: {calculos.formato_porcentaje(prom_doc)}",
                delta_color="off",
            )
        else:
            st.metric(label="Cobertura de procesos", value="Sin procesos", delta="Disponible pronto", delta_color="off")

    # 2. Qué atender hoy
    st.markdown("### Qué atender hoy")
    pendientes_total = 0
    if hasattr(repositorio, "contar_por_validar"):
        try:
            pendientes_total = int(repositorio.contar_por_validar(conn).get("total", 0))
        except Exception:
            pendientes_total = repositorio.contar_pendientes(conn)
    else:
        pendientes_total = repositorio.contar_pendientes(conn)

    lagunas_abiertas = int(ind_rel.get("lagunas_abiertas", 0))
    bonos_pendientes = float(ind_rel.get("bonos_pendientes_cop", 0.0))
    top5 = calculos.top_capital_riesgo(evaluaciones, k=5) if evaluaciones else []

    alertas: list[str] = []
    if pendientes_total > 0:
        alertas.append(f"**{pendientes_total}** elemento(s) pendiente(s) por validar.")
    if lagunas_abiertas > 0:
        alertas.append(f"**{lagunas_abiertas}** duda(s) del equipo sin procedimiento que la responda.")
    if bonos_pendientes > 0:
        alertas.append(f"**{calculos.formato_pesos(bonos_pendientes)}** en bonos de mentores pendientes por pagar.")
    if top5:
        s_top = top5[0]
        alertas.append(
            f"Mayor riesgo actual: **{s_top['codigo']} · {s_top['nombre']}** "
            f"({calculos.formato_pesos(s_top['capital_riesgo'])})."
        )

    if alertas:
        st.warning("\n".join(f"- {a}" for a in alertas))
    else:
        st.success("Todo está al día. Puedes iniciar un nuevo relevo desde el chat o el Panel.")

    if not evaluaciones:
        st.info("Aún no hay saberes registrados en el inventario.")
        return

    # 3. Todo el detalle plegado para mantener la vista ejecutiva limpia
    with st.expander("📊 Indicadores detallados y reconocimientos", expanded=False):
        d1, d2, d3, d4 = st.columns(4)
        d1.metric(
            "Conocimiento respaldado",
            calculos.formato_porcentaje(indicadores["icc_verificado"]),
            delta=f"Declarado: {calculos.formato_porcentaje(indicadores['icc_declarado'])}",
            delta_color="off",
        )
        d2.metric(
            "Dependencias críticas",
            str(indicadores["dependencias_verificadas"]),
            delta=f"Declaradas: {indicadores['dependencias_declaradas']}",
            delta_color="off",
        )
        d3.metric(
            "Riesgo eliminado",
            calculos.formato_pesos(ind_rel.get("riesgo_eliminado_cop", 0)),
        )
        d4.metric(
            "Bonos por pagar",
            calculos.formato_pesos(bonos_pendientes),
            delta=f"Pagados: {calculos.formato_pesos(ind_rel.get('bonos_pagados_cop', 0))}",
            delta_color="off",
        )

    with st.expander("🗺️ Cobertura de procesos en detalle", expanded=False):
        if procesos_cov is None:
            st.info("Disponible pronto: el mapa de procesos con cobertura de conocimiento aparecerá aquí.")
        elif not procesos_cov:
            st.info("Aún no hay procesos registrados para calcular su cobertura.")
        else:
            col_gp, col_tp = st.columns([3, 2])
            with col_gp:
                st.plotly_chart(_grafica_cobertura_procesos(procesos_cov), width="stretch")
            with col_tp:
                filas_proc = []
                for p in procesos_cov:
                    doc_v = float(p.get("porcentaje_documentado", p.get("pct_documentado", 0.0)))
                    prob_v = float(p.get("porcentaje_probado", p.get("pct_probado", 0.0)))
                    debil = p.get("paso_mas_debil")
                    debil_txt = debil.get("nombre") if isinstance(debil, dict) else (str(debil) if debil else "—")
                    filas_proc.append(
                        {
                            "Proceso": p.get("nombre", "Proceso"),
                            "Documentado": calculos.formato_porcentaje(doc_v),
                            "Probado": calculos.formato_porcentaje(prob_v),
                            "Capital en riesgo": calculos.formato_pesos(float(p.get("capital_riesgo", 0.0))),
                            "Paso más débil": debil_txt,
                        }
                    )
                st.dataframe(pd.DataFrame(filas_proc), width="stretch", hide_index=True)

    with st.expander("🔥 Top 5 y gráfica de capital en riesgo por saber", expanded=False):
        filas_top5 = [
            {
                "Semáforo": _ETIQUETAS_SEMAFORO.get(e["semaforo_verificado"], ""),
                "Código": e["codigo"],
                "Saber": e["nombre"],
                "Criticidad": e["criticidad"],
                "Solidez verificada": calculos.formato_porcentaje(e["solidez_verificada"]),
                "Capital en riesgo": calculos.formato_pesos(e["capital_riesgo"]),
            }
            for e in top5
        ]
        st.dataframe(pd.DataFrame(filas_top5), width="stretch", hide_index=True)
        st.caption("Color según semáforo de riesgo verificado: rojo ≥ 3,0 · amarillo 1,5 a 3,0 · verde < 1,5.")
        st.plotly_chart(_grafica_capital_en_riesgo(evaluaciones), width="stretch")

    with st.expander("🧩 Capital intelectual por componente", expanded=False):
        componentes = analisis.resumen_por_componente(evaluaciones)
        col_graf, col_tab = st.columns([3, 2])
        with col_graf:
            st.plotly_chart(_grafica_por_componente(componentes), width="stretch")
        with col_tab:
            tabla_comp = pd.DataFrame(
                [
                    {
                        "Componente": c["nombre_tecnico"],
                        "Saberes": c["num_saberes"],
                        "ICC decl.": calculos.formato_porcentaje(c["icc_declarado"]),
                        "ICC verif.": calculos.formato_porcentaje(c["icc_verificado"]),
                        "Dep. críticas": f"{c['dependencias_verificadas']} ({c['dependencias_declaradas']} decl.)",
                        "Capital en riesgo": calculos.formato_pesos(c["capital_riesgo"]),
                    }
                    for c in componentes
                ]
            )
            st.dataframe(tabla_comp, width="stretch", hide_index=True)

    with st.expander("👥 Participación y aportes validados por persona", expanded=False):
        personas_aportes = _aportes_validados_por_persona(conn)
        if not personas_aportes:
            st.info("Aún no hay personas activas registradas.")
        else:
            tabla_personas = pd.DataFrame(
                [
                    {
                        "Persona": p["nombre"],
                        "Cargo": p["cargo"] or "—",
                        "Área": p["area"] or "—",
                        "Aportes validados": p["aportes_validados"],
                    }
                    for p in personas_aportes
                ]
            )
            st.dataframe(tabla_personas, width="stretch", hide_index=True)
