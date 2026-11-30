"""Página 4 — Acciones de mejora y evolución mensual (solo responsable)."""
from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from core import acciones, auth, calculos, config, evidencias, repositorio  # noqa: E402

st.set_page_config(page_title="Acciones de mejora — SIGCI", page_icon="🎯", layout="wide")

auth.requerir_sesion("responsable")
conn = auth.conexion()
actor_id = int(st.session_state["persona_id"])

st.title("Acciones de mejora y evolución mensual")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")
auth.mostrar_aviso()

_ETIQUETA_ESTADO = {
    "pendiente": "⏳ Pendiente",
    "en_curso": "🔄 En curso",
    "cerrada": "✅ Cerrada",
}

tab_acciones, tab_nueva, tab_evolucion = st.tabs(
    ["📋 Acciones registradas", "➕ Nueva acción", "📈 Evolución mensual"]
)

# ---------------------------------------------------------------------------
# Tab 1: Listado y actualización de estado / cierre con evidencia
# ---------------------------------------------------------------------------
with tab_acciones:
    lista = acciones.listar_acciones(conn)
    if not lista:
        st.info("Aún no hay acciones de mejora registradas. Crea la primera en la pestaña **Nueva acción**.")
    else:
        for ac in lista:
            ahorro_comp = acciones.ahorro_accion(ac, solo_comprobado=True)
            ahorro_est = acciones.ahorro_accion(ac, solo_comprobado=False)
            saber_lbl = f"{ac['saber_codigo']} · {ac['saber_nombre']}" if ac.get("saber_codigo") else "Sin saber específico"
            encabezado = (
                f"#{ac['id']} · {_ETIQUETA_ESTADO.get(ac['estado'], ac['estado'])} · "
                f"{ac['descripcion'][:70]}"
            )
            with st.expander(encabezado, expanded=(ac["estado"] != "cerrada")):
                c1, c2, c3 = st.columns(3)
                c1.write(f"**Saber:** {saber_lbl}")
                c2.write(f"**Responsable:** {ac.get('responsable_nombre') or 'Sin asignar'}")
                c3.write(f"**Fechas:** {ac.get('fecha_inicio') or '—'} → {ac.get('fecha_fin') or '—'}")

                m1, m2, m3, m4 = st.columns(4)
                m1.metric("Indicador", ac.get("indicador") or "—")
                m2.metric(
                    "Valor antes",
                    f"{ac['valor_antes']} {ac.get('unidad') or ''}".strip() if ac.get("valor_antes") is not None else "—",
                )
                m3.metric(
                    "Valor después",
                    f"{ac['valor_despues']} {ac.get('unidad') or ''}".strip() if ac.get("valor_despues") is not None else "—",
                )
                m4.metric(
                    "Ahorro comprobado",
                    calculos.formato_pesos(ahorro_comp),
                    delta=(
                        f"Declarado: {calculos.formato_pesos(ahorro_est)}"
                        if ac["estado"] == "cerrada" and ahorro_comp == 0 and ahorro_est > 0
                        else None
                    ),
                    delta_color="off",
                )

                if ac.get("evidencia_ruta"):
                    st.caption(
                        f"Evidencia adjunta: `{ac.get('evidencia_nombre')}` "
                        f"(estado: **{ac.get('evidencia_soporte') or 'soportado'}**)"
                    )
                    evidencias.mostrar_evidencia(ac["evidencia_ruta"], ac.get("evidencia_tipo") or "foto")

                st.divider()
                if ac["estado"] != "cerrada":
                    col_est, col_btn = st.columns([2, 1])
                    nuevo_estado = col_est.selectbox(
                        "Cambiar estado",
                        options=list(acciones.ESTADOS_ACCION),
                        index=acciones.ESTADOS_ACCION.index(ac["estado"]),
                        format_func=lambda e: _ETIQUETA_ESTADO[e],
                        key=f"estado_ac_{ac['id']}",
                    )

                    if nuevo_estado == "cerrada":
                        st.markdown("**Datos de cierre**")
                        valor_defecto_despues = (
                            float(ac["valor_despues"])
                            if ac.get("valor_despues") is not None
                            else float(ac.get("valor_antes") or 0.0)
                        )
                        val_despues = st.number_input(
                            f"Valor después ({ac.get('unidad') or 'unidad'})",
                            value=valor_defecto_despues,
                            key=f"despues_ac_{ac['id']}",
                        )
                        archivo_ev = st.file_uploader(
                            "Evidencia de cierre (foto o audio)",
                            type=list(config.EXT_FOTO + config.EXT_AUDIO),
                            key=f"ev_ac_{ac['id']}",
                        )
                        ahorro_prev = calculos.ahorro_accion(
                            ac.get("valor_antes"), val_despues, ac.get("valor_unitario_cop")
                        )
                        motivo_negativo = ""
                        if ahorro_prev < 0:
                            st.warning(
                                f"⚠️ El valor después es mayor que el valor antes "
                                f"(ahorro estimado: **{calculos.formato_pesos(ahorro_prev)}**). "
                                "Para confirmar el cierre debes explicar el motivo."
                            )
                            motivo_negativo = st.text_input(
                                "Motivo del ahorro negativo *",
                                placeholder="Ej.: Se requirió tiempo adicional de calibración durante el arranque.",
                                key=f"motivo_neg_{ac['id']}",
                            )
                        else:
                            st.info(f"Ahorro calculado al cerrar: **{calculos.formato_pesos(ahorro_prev)}**")

                        if st.button("Cerrar acción", type="primary", key=f"cerrar_ac_{ac['id']}"):
                            if archivo_ev is None and not ac.get("evidencia_id"):
                                st.error("Adjunta una evidencia (foto o audio) para cerrar la acción.")
                            elif ahorro_prev < 0 and not motivo_negativo.strip():
                                st.error("Debes escribir un motivo obligatorio para cerrar una acción con ahorro negativo.")
                            else:
                                try:
                                    ev_id = ac.get("evidencia_id")
                                    if archivo_ev is not None:
                                        meta = evidencias.procesar_archivo(archivo_ev, ac.get("saber_codigo"))
                                        ev_id = acciones.registrar_evidencia_accion(
                                            conn, actor_id, ac.get("saber_id"), meta
                                        )
                                    acciones.actualizar_estado_accion(
                                        conn,
                                        actor_id,
                                        ac["id"],
                                        "cerrada",
                                        valor_despues=val_despues,
                                        evidencia_id=ev_id,
                                        motivo_ahorro_negativo=motivo_negativo or None,
                                    )
                                    auth.avisar(
                                        f"Acción #{ac['id']} cerrada. Ahorro declarado: {calculos.formato_pesos(ahorro_prev)}."
                                    )
                                    st.rerun()
                                except (ValueError, repositorio.ErrorSIGCI) as exc:
                                    st.error(str(exc))
                                except Exception as exc:
                                    auth.mostrar_error_inesperado(exc)
                    else:
                        if col_btn.button("Actualizar estado", key=f"upd_ac_{ac['id']}"):
                            try:
                                acciones.actualizar_estado_accion(conn, actor_id, ac["id"], nuevo_estado)
                                auth.avisar(f"Estado de la acción #{ac['id']} actualizado.")
                                st.rerun()
                            except (ValueError, repositorio.ErrorSIGCI) as exc:
                                st.error(str(exc))
                            except Exception as exc:
                                auth.mostrar_error_inesperado(exc)
                else:
                    if ahorro_comp > 0:
                        st.success(f"Acción cerrada con evidencia verificada · Ahorro comprobado: **{calculos.formato_pesos(ahorro_comp)}**")
                    else:
                        st.info(
                            f"Acción cerrada (ahorro declarado: **{calculos.formato_pesos(ahorro_est)}**). "
                            "Otro responsable debe comprobar la evidencia en "
                            "**Validar → Evidencias de acciones de mejora por comprobar** para que sume al ahorro comprobado."
                        )

# ---------------------------------------------------------------------------
# Tab 2: Crear nueva acción de mejora
# ---------------------------------------------------------------------------
with tab_nueva:
    st.subheader("Registrar acción de mejora")
    saberes = repositorio.listar_saberes(conn)
    personas = repositorio.listar_personas(conn)
    empresa_actual = repositorio.obtener_empresa(conn) or {}
    valor_hora_defecto = float(empresa_actual.get("valor_hora") or 25000.0)

    opciones_saberes = {None: "Sin saber específico", **{s["id"]: f"{s['codigo']} · {s['nombre']}" for s in saberes}}
    opciones_personas = {None: "Sin asignar", **{p["id"]: p["nombre"] for p in personas}}

    with st.form("form_nueva_accion", clear_on_submit=False):
        descripcion = st.text_area("Descripción de la acción *")
        c1, c2 = st.columns(2)
        with c1:
            saber_id = st.selectbox(
                "Saber relacionado",
                options=list(opciones_saberes.keys()),
                format_func=lambda k: opciones_saberes[k],
            )
            fecha_inicio = st.date_input("Fecha de inicio", value=date.today())
            indicador = st.text_input("Indicador a mejorar", placeholder="Ej.: Horas de reproceso al mes")
            valor_antes = st.number_input("Valor antes *", min_value=0.0, step=1.0, value=1.0)
        with c2:
            responsable_id = st.selectbox(
                "Responsable de la acción",
                options=list(opciones_personas.keys()),
                format_func=lambda k: opciones_personas[k],
            )
            fecha_fin = st.date_input("Fecha estimada de cierre", value=date.today())
            unidad = st.text_input("Unidad", placeholder="Ej.: horas/mes, errores, días")
            valor_unitario = st.number_input("Valor unitario (COP)", min_value=0.0, step=1000.0, value=valor_hora_defecto)

        if st.form_submit_button("Crear acción de mejora", type="primary"):
            if not descripcion.strip():
                st.error("Escribe una descripción para la acción de mejora.")
            elif fecha_fin < fecha_inicio:
                st.error("La fecha estimada de cierre no puede ser anterior a la fecha de inicio.")
            elif valor_antes <= 0:
                st.error("El «Valor antes» debe ser mayor que 0 para poder medir el ahorro.")
            else:
                try:
                    nuevo_id = acciones.crear_accion(
                        conn,
                        actor_id,
                        {
                            "saber_id": saber_id,
                            "descripcion": descripcion,
                            "responsable_id": responsable_id,
                            "fecha_inicio": fecha_inicio.isoformat(),
                            "fecha_fin": fecha_fin.isoformat(),
                            "indicador": indicador.strip() or None,
                            "unidad": unidad.strip() or None,
                            "valor_antes": float(valor_antes),
                            "valor_unitario_cop": float(valor_unitario),
                        },
                    )
                    auth.avisar(f"Acción de mejora #{nuevo_id} creada y registrada en la bitácora.")
                    st.rerun()
                except (ValueError, repositorio.ErrorSIGCI) as exc:
                    st.error(str(exc))
                except Exception as exc:
                    auth.mostrar_error_inesperado(exc)

# ---------------------------------------------------------------------------
# Tab 3: Evolución mensual (corte_mensual)
# ---------------------------------------------------------------------------
with tab_evolucion:
    st.subheader("Evolución mensual de indicadores")
    st.write(
        "Guarda un corte mensual para conservar el histórico del conocimiento respaldado, "
        "las dependencias críticas, el capital en riesgo y el ahorro comprobado."
    )

    hoy_iso = date.today().isoformat()
    corte_hoy = acciones.corte_en_fecha(conn, hoy_iso)
    if corte_hoy is None:
        if st.button("📸 Guardar corte de este mes", type="primary"):
            try:
                acciones.guardar_corte_mensual(conn, actor_id, fecha=hoy_iso)
                auth.avisar("Corte mensual guardado y registrado en la bitácora.")
                st.rerun()
            except (ValueError, repositorio.ErrorSIGCI) as exc:
                st.error(str(exc))
            except Exception as exc:
                auth.mostrar_error_inesperado(exc)
    else:
        st.info(
            f"Ya existe un corte guardado para hoy (**{date.today().strftime('%d/%m/%Y')}**). "
            "Si los indicadores cambiaron, puedes registrar una versión actualizada (se crea un registro nuevo sin borrar el anterior)."
        )
        if st.button("🔄 Actualizar corte de hoy"):
            try:
                acciones.guardar_corte_mensual(conn, actor_id, fecha=hoy_iso, permitir_actualizacion=True)
                auth.avisar("Corte actualizado con un nuevo registro en la bitácora.")
                st.rerun()
            except (ValueError, repositorio.ErrorSIGCI) as exc:
                st.error(str(exc))
            except Exception as exc:
                auth.mostrar_error_inesperado(exc)

    cortes = acciones.cortes_mensuales(conn)
    if not cortes:
        st.info("Aún no hay cortes mensuales guardados. Usa el botón de arriba para registrar el primero.")
    else:
        fechas = [c["fecha"] for c in cortes]

        fig_icc = go.Figure()
        fig_icc.add_trace(
            go.Scatter(
                x=fechas,
                y=[c["icc_verificado"] for c in cortes],
                mode="lines+markers",
                name="Conocimiento respaldado (verificado %)",
                line=dict(color=config.COLOR_PRIMARIO, width=3),
            )
        )
        fig_icc.add_trace(
            go.Scatter(
                x=fechas,
                y=[c["icc_declarado"] for c in cortes],
                mode="lines+markers",
                name="Conocimiento respaldado (declarado %)",
                line=dict(color=config.COLOR_ACENTO, width=2, dash="dash"),
            )
        )
        fig_icc.update_layout(
            title="Evolución del conocimiento respaldado (%)",
            yaxis=dict(title="%", range=[0, 100]),
            xaxis=dict(title="Fecha"),
            height=340,
            margin=dict(l=20, r=20, t=40, b=30),
        )
        st.plotly_chart(fig_icc, width="stretch")

        fig_cr = go.Figure()
        fig_cr.add_trace(
            go.Bar(
                x=fechas,
                y=[c["capital_riesgo"] for c in cortes],
                name="Capital en riesgo (COP)",
                marker_color=config.COLOR_ROJO,
            )
        )
        fig_cr.add_trace(
            go.Bar(
                x=fechas,
                y=[c["ahorro"] for c in cortes],
                name="Ahorro comprobado (COP)",
                marker_color=config.COLOR_VERDE,
            )
        )
        fig_cr.update_layout(
            title="Capital en riesgo vs. ahorro comprobado (COP)",
            barmode="group",
            yaxis=dict(title="COP", tickprefix="$", separatethousands=True),
            xaxis=dict(title="Fecha"),
            height=340,
            margin=dict(l=20, r=20, t=40, b=30),
        )
        st.plotly_chart(fig_cr, width="stretch")

        tabla_cortes = pd.DataFrame(
            [
                {
                    "Fecha": c["fecha"],
                    "ICC declarado": calculos.formato_porcentaje(c["icc_declarado"] or 0),
                    "ICC verificado": calculos.formato_porcentaje(c["icc_verificado"] or 0),
                    "Dependencias críticas": c["dependencias"],
                    "Capital en riesgo": calculos.formato_pesos(c["capital_riesgo"] or 0),
                    "Ahorro comprobado": calculos.formato_pesos(c["ahorro"] or 0),
                }
                for c in cortes
            ]
        )
        st.dataframe(tabla_cortes, width="stretch", hide_index=True)
