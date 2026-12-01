"""Balance ejecutivo de capital intelectual para el responsable.

Todas las cifras provienen de `core/repositorio.py` y `core/calculos.py`: esta pantalla
no realiza cálculos propios.
"""
from __future__ import annotations

import sqlite3
from typing import Any

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import analisis, calculos, config, repositorio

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
    """Gráfica Plotly de barras horizontales de capital en riesgo por saber, por semáforo."""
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
    altura = max(320, 38 * len(ordenadas) + 80)
    fig.update_layout(
        height=altura,
        margin=dict(l=10, r=120, t=20, b=30),
        xaxis=dict(
            title="Capital en riesgo (COP)",
            tickprefix="$",
            separatethousands=True,
            gridcolor="#E8EDF2",
        ),
        yaxis=dict(title="", automargin=True),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font=dict(color=config.COLOR_TEXTO, size=12),
    )
    return fig


def _grafica_por_componente(componentes: list[dict[str, Any]]) -> go.Figure:
    """Gráfica Plotly de barras agrupadas: ICC declarado vs. verificado por componente."""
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
        height=340,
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
    """Gráfica Plotly de barras agrupadas: % documentado y % probado por proceso."""
    nombres = [p.get("nombre", "Proceso") for p in procesos]
    doc = [float(p.get("pct_documentado", p.get("porcentaje_documentado", 0.0))) for p in procesos]
    prob = [float(p.get("pct_probado", p.get("porcentaje_probado", 0.0))) for p in procesos]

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
        height=340,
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
    """Renderiza el Balance completo para el rol responsable."""
    empresa = repositorio.obtener_empresa(conn)
    nombre_empresa = empresa["nombre"] if empresa else "Empresa"

    st.subheader(f"Balance de conocimiento — {nombre_empresa}")

    if repositorio.es_piloto(conn):
        st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")

    # Aviso de aportes en revisión
    pendientes = repositorio.contar_pendientes(conn)
    if pendientes > 0:
        texto = "1 aporte en revisión pendiente por validar." if pendientes == 1 else f"{pendientes} aportes en revisión pendientes por validar."
        st.warning(f"Tienes **{texto}** Revisa la sección **Validar** para actualizar los indicadores verificados.")
    else:
        st.info("No hay aportes pendientes de revisión en este momento.")

    # 4 tarjetas principales
    indicadores = repositorio.balance(conn)
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.metric(
            label="Conocimiento respaldado",
            value=calculos.formato_porcentaje(indicadores["icc_verificado"]),
            delta=f"Declarado: {calculos.formato_porcentaje(indicadores['icc_declarado'])}",
            delta_color="off",
        )
    with c2:
        st.metric(
            label="Dependencias críticas",
            value=str(indicadores["dependencias_verificadas"]),
            delta=f"Declaradas: {indicadores['dependencias_declaradas']}",
            delta_color="off",
        )
    with c3:
        st.metric(
            label="Capital en riesgo total",
            value=calculos.formato_pesos(indicadores["capital_riesgo_total"]),
            delta=f"Declarado: {calculos.formato_pesos(indicadores['capital_riesgo_total_declarado'])}",
            delta_color="off",
        )
    with c4:
        st.metric(
            label="Ahorro comprobado",
            value=calculos.formato_pesos(indicadores["ahorro_comprobado"]),
        )

    # Indicadores de Relevo (se muestran cuando existen las tablas/cálculos de Relevo)
    if hasattr(calculos, "indicadores_relevo"):
        try:
            ind_rel = calculos.indicadores_relevo(conn)
        except Exception:
            ind_rel = None
        if ind_rel:
            st.markdown("### Estado de los relevos y reconocimientos")
            r1, r2, r3, r4 = st.columns(4)
            r1.metric(
                "Relevos completados",
                str(ind_rel.get("relevos_completados", 0)),
                delta=f"Activos: {ind_rel.get('relevos_activos', 0)}",
                delta_color="off",
            )
            r2.metric(
                "Saberes capturados",
                str(ind_rel.get("saberes_capturados", 0)),
                delta=f"Lagunas abiertas: {ind_rel.get('lagunas_abiertas', 0)}",
                delta_color="off",
            )
            r3.metric(
                "Riesgo eliminado",
                calculos.formato_pesos(ind_rel.get("riesgo_eliminado_cop", 0)),
            )
            r4.metric(
                "Bonos por pagar",
                calculos.formato_pesos(ind_rel.get("bonos_pendientes_cop", 0)),
                delta=f"Pagados: {calculos.formato_pesos(ind_rel.get('bonos_pagados_cop', 0))}",
                delta_color="off",
            )

    evaluaciones = repositorio.evaluaciones(conn)
    if not evaluaciones:
        st.info("Aún no hay saberes registrados en el inventario.")
        return

    st.divider()

    # Top 5 de saberes por capital en riesgo
    st.markdown("### Top 5 de saberes por capital en riesgo")
    top5 = calculos.top_capital_riesgo(evaluaciones, k=5)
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

    # Gráfica Plotly de capital en riesgo por saber
    st.markdown("### Capital en riesgo por saber")
    st.caption("Color según semáforo de riesgo verificado: rojo ≥ 3,0 · amarillo 1,5 a 3,0 · verde < 1,5.")
    fig = _grafica_capital_en_riesgo(evaluaciones)
    st.plotly_chart(fig, width="stretch")

    st.divider()

    # Análisis por componente del capital intelectual
    st.markdown("### Capital intelectual por componente")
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

    st.divider()

    # Cobertura de procesos
    st.markdown("### Cobertura de procesos")
    try:
        procesos_cov = calculos.cobertura_procesos(conn)
    except (AttributeError, Exception):
        procesos_cov = None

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
                doc_v = float(p.get("pct_documentado", p.get("porcentaje_documentado", 0.0)))
                prob_v = float(p.get("pct_probado", p.get("porcentaje_probado", 0.0)))
                debil = p.get("paso_mas_debil")
                if isinstance(debil, dict):
                    debil_txt = debil.get("nombre") or "—"
                else:
                    debil_txt = str(debil) if debil else "—"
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

    st.divider()

    # Tabla "Aportes validados por persona" (sin ranking ni puntos)
    st.markdown("### Aportes validados por persona")
    personas_aportes = _aportes_validados_por_persona(conn)
    if not personas_aportes:
        st.info("Aún no hay personas activas registradas.")
    else:
        total_validados = sum(p["aportes_validados"] for p in personas_aportes)
        if total_validados == 0:
            st.info("Aún no hay aportes validados. Cuando el responsable valide evidencias aparecerán aquí.")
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
