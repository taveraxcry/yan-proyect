"""Simulacro: el aprendiz demuestra lo que aprendió (5 preguntas, se aprueba con 80 %) y el mentor
confirma que lo vio hacer la tarea. Al completarse, se celebra y se muestra el bono."""
from __future__ import annotations

import streamlit as st

from core import auth, calculos, config, relevo, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("🎯 Simulacro")
st.caption(f"El aprendiz responde {config.PREGUNTAS_SIMULACRO} preguntas sobre el procedimiento "
           f"(se aprueba con {round(config.UMBRAL_SIMULACRO * 100)} %) y el mentor confirma que lo vio hacer la tarea.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()

# Celebración recién completado el relevo (antes → después).
if "celebracion" in st.session_state:
    c = st.session_state.pop("celebracion")
    st.balloons()
    st.success(f"🎉 ¡Relevo completado! {c['aprendiz']} ya sabe {c['saber']} y {c['mentor']} recibe el título "
               "de **Mentor**.", icon="🏅")
    m1, m2, m3 = st.columns(3)
    m1.metric("Riesgo eliminado", calculos.formato_pesos(c["reduccion"]))
    m2.metric(f"Bono para {c['mentor']}", calculos.formato_pesos(c["bono"]),
              f"{calculos.formato_porcentaje(c['porcentaje'] * 100, 0)} del riesgo eliminado", delta_color="off")
    m3.metric("Capital en riesgo de la empresa", calculos.formato_pesos(c["despues"]),
              f"antes {calculos.formato_pesos(c['antes'])}", delta_color="off")

relevantes = [r for r in repositorio.listar_relevos(conn, persona_id=yo)
              if (r["aprendiz_id"] == yo and r["estado"] in ("aprendizaje", "simulacro", "completado"))
              or (r["mentor_id"] == yo and r["estado"] in ("simulacro", "completado"))]
if not relevantes:
    st.info("Todavía no tienes simulacros. Cuando el procedimiento de tu relevo esté validado, aquí "
            "podrás demostrar lo que aprendiste.")
    st.stop()

nombres = {r["id"]: f"{r['saber_codigo']} · {r['saber_nombre']} — {r['mentor_nombre']} → {r['aprendiz_nombre']}"
           f"{' ✅' if r['estado'] == 'completado' else ''}" for r in relevantes}
if st.session_state.get("relevo_simulacro") not in nombres:
    actual = st.session_state.get("relevo_actual")
    st.session_state["relevo_simulacro"] = actual if actual in nombres else next(iter(nombres))
relevo_id = st.selectbox("Relevo", list(nombres), format_func=nombres.get, key="relevo_simulacro")
r = repositorio.obtener_relevo(conn, relevo_id)
soy_aprendiz, soy_mentor = r["aprendiz_id"] == yo, r["mentor_id"] == yo
intentos = repositorio.listar_simulacros(conn, relevo_id)
ultimo = intentos[0] if intentos else None


def ejecutar(funcion, *args):
    try:
        return funcion(conn, yo, *args)
    except (repositorio.ErrorSIGCI, ValueError) as e:
        st.error(str(e))
        return None


def mostrar_resultado(sim: dict) -> None:
    """Resultado de un intento, pregunta por pregunta."""
    aciertos = round(sim["puntaje"] * len(sim["preguntas"]))
    texto = f"{aciertos} de {len(sim['preguntas'])} correctas ({calculos.formato_porcentaje(sim['puntaje'] * 100, 0)})"
    (st.success if sim["aprobado_prueba"] else st.warning)(
        f"{'✅ ¡Aprobaste!' if sim['aprobado_prueba'] else '↩️ Todavía no:'} {texto}.")
    with st.expander("Ver mis respuestas"):
        for i, (p, resp) in enumerate(zip(sim["preguntas"], sim["respuestas"] or []), start=1):
            ok = int(resp) == int(p["correcta"])
            st.markdown(f"{'✅' if ok else '❌'} **{i}.** {p['pregunta']}  \n"
                        f"Respuesta correcta: {p['opciones'][int(p['correcta'])]}")


# ---------------------------------------------------------------------------
# Relevo completado
# ---------------------------------------------------------------------------
if r["estado"] == "completado":
    bono = next((b for b in repositorio.listar_reconocimientos(conn, tipo="bono") if b["relevo_id"] == relevo_id), None)
    st.success(f"🎉 Este relevo se completó el {calculos.formato_fecha(r['completado_en'])}: "
               f"{r['aprendiz_nombre']} aprendió con {r['mentor_nombre']}.", icon="🏅")
    if bono:
        st.markdown(f"Riesgo eliminado: **{calculos.formato_pesos(bono['reduccion_riesgo_cop'])}** · "
                    f"Bono para {r['mentor_nombre']}: **{calculos.formato_pesos(bono['monto_cop'])}** "
                    f"({'pagado' if bono['estado'] == 'pagado' else 'por pagar'}).")
    st.stop()

# ---------------------------------------------------------------------------
# Vista del aprendiz
# ---------------------------------------------------------------------------
if soy_aprendiz:
    proc = next(iter(repositorio.listar_procedimientos(conn, relevo_id=relevo_id, estado="validado")), None)
    if proc:
        with st.expander(f"📖 Estudiar el procedimiento de {proc['autor_nombre']} (versión {proc['version']})",
                         expanded=ultimo is None):
            st.markdown(proc["contenido_md"])
        st.caption("¿Tienes dudas? Pregúntale al **Asistente** del menú: responde con lo que enseñaron tus "
                   "compañeros y te dice de quién es cada respuesta.")

    if ultimo and ultimo["respuestas"] is not None:
        mostrar_resultado(ultimo)
    if ultimo and ultimo["aprobado_prueba"]:
        st.info(f"⏳ Ahora {r['mentor_nombre']} tiene que confirmar que te vio hacer la tarea.")
    elif ultimo and ultimo["respuestas"] is None:
        st.subheader(f"Intento {len(intentos)}")
        with st.form(f"simulacro_{ultimo['id']}"):
            elegidas = []
            for i, p in enumerate(ultimo["preguntas"]):
                elegidas.append(st.radio(f"**{i + 1}.** {p['pregunta']}", list(range(len(p["opciones"]))),
                                         format_func=lambda k, p=p: p["opciones"][k], index=None,
                                         key=f"sim_{ultimo['id']}_{i}"))
            if st.form_submit_button("Enviar respuestas", type="primary"):
                if any(e is None for e in elegidas):
                    st.warning("Responde todas las preguntas antes de enviar.")
                else:
                    res = ejecutar(relevo.responder_simulacro, ultimo["id"], elegidas)
                    if res is not None:
                        auth.avisar("¡Aprobaste el simulacro! 🎉 Ahora tu mentor debe confirmar que te vio hacer "
                                    "la tarea." if res["aprobado"] else
                                    "Esta vez no alcanzaste el 80 %. Repasa el procedimiento e inténtalo de nuevo.")
                        st.rerun()
    else:
        etiqueta = "🔁 Intentar de nuevo" if ultimo else "🎯 Estoy listo: empezar el simulacro"
        if st.button(etiqueta, type="primary", key=f"pedir_sim_{relevo_id}"):
            if ejecutar(relevo.pedir_simulacro, relevo_id):
                st.rerun()
    if len(intentos) > 1:
        st.caption(f"Intentos guardados: {len(intentos)}.")

# ---------------------------------------------------------------------------
# Vista del mentor
# ---------------------------------------------------------------------------
if soy_mentor:
    st.subheader(f"Tu aprendiz: {r['aprendiz_nombre']}")
    respondidos = [s for s in intentos if s["respuestas"] is not None]
    if not respondidos:
        st.info(f"⏳ {r['aprendiz_nombre']} todavía no ha respondido el simulacro.")
    elif not ultimo["aprobado_prueba"]:
        st.info(f"⏳ {r['aprendiz_nombre']} lo intentó {len(respondidos)} vez(es) y todavía no lo aprueba.")
    else:
        st.success(f"{r['aprendiz_nombre']} aprobó el simulacro con "
                   f"{calculos.formato_porcentaje(ultimo['puntaje'] * 100, 0)}.")
        st.markdown(f"Para completar el relevo, confirma que **viste a {r['aprendiz_nombre']} hacer la tarea** "
                    "en la práctica.")
        if st.button("✅ Confirmo que lo vi hacer la tarea", type="primary", key=f"confirmar_{relevo_id}"):
            res = ejecutar(relevo.confirmar_mentor, relevo_id)
            if res:
                st.session_state["celebracion"] = {
                    "saber": f"{r['saber_codigo']} · {r['saber_nombre']}", "mentor": r["mentor_nombre"],
                    "aprendiz": r["aprendiz_nombre"], "reduccion": res["reduccion"], "bono": res["bono"],
                    "porcentaje": res["porcentaje"], "antes": res["antes"]["capital_riesgo_total"],
                    "despues": res["despues"]["capital_riesgo_total"]}
                st.rerun()
