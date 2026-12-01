"""Relevos (responsable): crear relevos a partir de las sugerencias, seguirlos, ver las lagunas
abiertas y marcar los bonos como pagados."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import auth, calculos, config, relevo, repositorio

auth.requerir_sesion("responsable")
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("🔁 Relevos")
st.caption(f"{config.LEMA}. Elige quién enseña qué a quién y mide cuánto riesgo se elimina.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()

ind = calculos.indicadores_relevo(conn)
c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Relevos en curso", ind["relevos_activos"])
c2.metric("Relevos completados", ind["relevos_completados"])
c3.metric("Saberes capturados", ind["saberes_capturados"], help="Saberes con un procedimiento validado.")
c4.metric("Preguntas sin respuesta", ind["lagunas_abiertas"],
          help="Lagunas: lo que el Asistente no supo responder y nadie ha enseñado todavía.")
c5.metric("Riesgo eliminado", calculos.formato_pesos(ind["riesgo_eliminado_cop"]),
          f"Bonos por pagar: {calculos.formato_pesos(ind['bonos_pendientes_cop'])}", delta_color="off")

tab_crear, tab_todos, tab_lagunas, tab_bonos = st.tabs(
    ["➕ Crear relevo", "📋 Todos los relevos", "❓ Lagunas", "💰 Bonos"])

# ---------------------------------------------------------------------------
# Crear relevo a partir de las sugerencias
# ---------------------------------------------------------------------------
with tab_crear:
    sugerencias = relevo.sugerir_relevos(conn)
    if sugerencias:
        st.markdown("**Sugerencias:** saberes con más dinero en riesgo que tienen alguien que puede enseñarlos.")
        st.dataframe(pd.DataFrame([
            {
                "Código": s["codigo"], "Saber": s["nombre"], "Criticidad": s["criticidad"],
                "Dependencia crítica": "⚠️ Sí" if s["dependencia"] else "No",
                "Capital en riesgo": calculos.formato_pesos(s["capital_riesgo"]),
                "Mentor posible": f"{s['mentor_nombre']} (nivel {s['mentor_nivel']})",
                "Riesgo que se elimina si se completa": calculos.formato_pesos(s["reduccion_estimada"]),
            }
            for s in sugerencias
        ]), hide_index=True, width="stretch")
    else:
        st.info("No hay sugerencias: todos los saberes con un posible mentor ya tienen un relevo en curso.")

    saberes = repositorio.listar_saberes(conn)
    orden = [s["saber_id"] for s in sugerencias] + [s["id"] for s in saberes
                                                     if s["id"] not in {x["saber_id"] for x in sugerencias}]
    nombres_saber = {s["id"]: f"{s['codigo']} · {s['nombre']}" for s in saberes}
    st.markdown("**Nuevo relevo**")
    saber_id = st.selectbox("Saber", orden, format_func=nombres_saber.get, key="nuevo_saber")
    dominios = repositorio.listar_dominios(conn, saber_id)
    mentores = {d["persona_id"]: f"{d['persona_nombre']} (nivel {d['nivel']})" for d in dominios
                if d["nivel"] >= config.NIVEL_MINIMO_MENTOR}
    if not mentores:
        st.warning(f"Nadie tiene nivel {config.NIVEL_MINIMO_MENTOR} o más en este saber: no hay quién lo enseñe todavía.")
    else:
        personas = {p["id"]: p["nombre"] for p in repositorio.listar_personas(conn)}
        a, b = st.columns(2)
        mentor_id = a.selectbox("Mentor (quien enseña)", list(mentores), format_func=mentores.get, key="nuevo_mentor",
                                help=f"Debe tener nivel {config.NIVEL_MINIMO_MENTOR} o más en el saber.")
        aprendices = [pid for pid in personas if pid != mentor_id]
        aprendiz_id = b.selectbox("Aprendiz (quien aprende)", aprendices, format_func=personas.get,
                                  key="nuevo_aprendiz")
        saber = repositorio.obtener_saber(conn, saber_id)
        empresa = repositorio.obtener_empresa(conn)
        est = calculos.estimar_reduccion_relevo(saber, dominios, empresa["valor_hora"], empresa["costo_dia_parada"],
                                                aprendiz_id)
        porcentaje = empresa.get("porcentaje_bono") or config.PORCENTAJE_BONO_PREDETERMINADO
        st.caption(f"Si este relevo se completa, el capital en riesgo de {saber['codigo']} pasa de "
                   f"{calculos.formato_pesos(est['antes'])} a {calculos.formato_pesos(est['despues'])} y el bono "
                   f"estimado para el mentor es {calculos.formato_pesos(calculos.bono(est['reduccion'], porcentaje))}.")
        if st.button("Crear relevo", type="primary", key="crear_relevo"):
            try:
                relevo.crear_relevo(conn, yo, saber_id, mentor_id, aprendiz_id)
            except repositorio.ErrorSIGCI as e:
                st.error(str(e))
            else:
                auth.avisar(f"Relevo creado: {personas[mentor_id]} le enseñará {saber['codigo']} a "
                            f"{personas[aprendiz_id]}. Empieza con el café.")
                st.rerun()

# ---------------------------------------------------------------------------
# Todos los relevos
# ---------------------------------------------------------------------------
with tab_todos:
    todos = repositorio.listar_relevos(conn)
    if not todos:
        st.info("Todavía no hay relevos.")
    else:
        st.dataframe(pd.DataFrame([
            {
                "Saber": f"{r['saber_codigo']} · {r['saber_nombre']}", "Mentor": r["mentor_nombre"],
                "Aprendiz": r["aprendiz_nombre"], "Paso": config.ESTADOS_RELEVO[r["estado"]],
                "Creado": calculos.formato_fecha(r["creado_en"]),
                "Completado": calculos.formato_fecha(r["completado_en"]) if r["completado_en"] else "—",
            }
            for r in todos
        ]), hide_index=True, width="stretch")

# ---------------------------------------------------------------------------
# Lagunas abiertas
# ---------------------------------------------------------------------------
with tab_lagunas:
    lagunas = repositorio.lagunas_abiertas(conn)
    if not lagunas:
        st.info("No hay preguntas sin respuesta. 🎉")
    else:
        st.caption("Preguntas que el Asistente no pudo responder. En el próximo café sobre ese saber, la IA se "
                   "las hará al mentor; al validar el procedimiento quedan atendidas.")
        for c in lagunas:
            tema = f"{c['saber_codigo']} · {c['saber_nombre']}" if c["saber_codigo"] else "sin saber asignado"
            st.markdown(f"- «{c['pregunta']}» — {c['persona_nombre'] or '—'}, {tema} "
                        f"({calculos.formato_fecha(c['creado_en'])})")

# ---------------------------------------------------------------------------
# Bonos
# ---------------------------------------------------------------------------
with tab_bonos:
    bonos = repositorio.listar_reconocimientos(conn, tipo="bono")
    if not bonos:
        st.info("Todavía no hay bonos. Se generan al completar un relevo.")
    pendientes = [b for b in bonos if b["estado"] == "pendiente"]
    for b in pendientes:
        with st.container(border=True):
            st.markdown(f"💰 **{calculos.formato_pesos(b['monto_cop'])}** para **{b['persona_nombre']}** por enseñar "
                        f"{b['saber_codigo']} a {b['aprendiz_nombre']} · riesgo eliminado "
                        f"{calculos.formato_pesos(b['reduccion_riesgo_cop'])}")
            if b["persona_id"] == yo:
                st.caption("Este bono es tuyo: debe marcarlo como pagado otro responsable.")
            elif st.button("Marcar como pagado", key=f"pagar_{b['id']}", icon="✅"):
                try:
                    relevo.pagar_bono(conn, yo, b["id"])
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    auth.avisar(f"Bono de {b['persona_nombre']} marcado como pagado (queda en la bitácora).")
                    st.rerun()
    pagados = [b for b in bonos if b["estado"] == "pagado"]
    if pagados:
        st.markdown("**Pagados**")
        st.dataframe(pd.DataFrame([
            {"Mentor": b["persona_nombre"], "Saber": b["saber_codigo"], "Aprendiz": b["aprendiz_nombre"],
             "Bono": calculos.formato_pesos(b["monto_cop"]),
             "Riesgo eliminado": calculos.formato_pesos(b["reduccion_riesgo_cop"])}
            for b in pagados
        ]), hide_index=True, width="stretch")
