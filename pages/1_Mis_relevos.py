"""Mis relevos: los relevos de cada persona como mentor y como aprendiz, y sus logros."""
from __future__ import annotations

import streamlit as st

from core import auth, calculos, config, relevo, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]

PAGINAS = {"cafe": "pages/2_Cafe.py", "simulacro": "pages/4_Simulacro.py"}

st.title("🤝 Mis relevos")
st.caption(config.LEMA)
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()

# --- Logros ----------------------------------------------------------------------
logros = repositorio.logros_persona(conn, yo)
pendientes = sum(b["monto_cop"] for b in logros["bonos"] if b["estado"] == "pendiente")
c1, c2, c3, c4 = st.columns(4)
c1.metric("🏅 Títulos de mentor", len(logros["titulos"]),
          help="Cada vez que alguien aprende de ti y lo confirmas, recibes un título de Mentor.")
c2.metric("💰 Bonos", calculos.formato_pesos(logros["total_bonos_cop"]),
          f"Por pagar: {calculos.formato_pesos(pendientes)}" if pendientes else None, delta_color="off",
          help="El bono es un porcentaje del riesgo que la empresa dejó de correr gracias a tu enseñanza.")
c3.metric("📘 Saberes que aprendí", len(logros["saberes_aprendidos"]))
c4.metric("👥 Personas que formé", len(logros["personas_formadas"]))

if logros["titulos"] or logros["saberes_aprendidos"] or logros["bonos"]:
    with st.expander("Ver el detalle de mis logros"):
        for t in logros["titulos"]:
            st.markdown(f"🏅 **Mentor** en {t['codigo']} · {t['saber']}: le enseñaste a {t['aprendiz']} "
                        f"({calculos.formato_fecha(t['fecha'])}).")
        for b in logros["bonos"]:
            estado = "✅ pagado" if b["estado"] == "pagado" else "⏳ por pagar"
            st.markdown(f"💰 Bono de **{calculos.formato_pesos(b['monto_cop'])}** ({estado}) por {b['codigo']}: "
                        f"la empresa dejó de arriesgar {calculos.formato_pesos(b['reduccion_riesgo_cop'])}.")
        for s in logros["saberes_aprendidos"]:
            st.markdown(f"📘 Aprendiste {s['codigo']} · {s['saber']} con {s['mentor']} "
                        f"({calculos.formato_fecha(s['fecha'])}).")


# --- Relevos -------------------------------------------------------------------------
def tarjeta(r: dict, como_mentor: bool) -> None:
    """Un relevo con su avance y el botón para continuar el paso que le toca a esta persona."""
    with st.container(border=True):
        otro = r["aprendiz_nombre"] if como_mentor else r["mentor_nombre"]
        papel = f"Le enseñas a **{otro}**" if como_mentor else f"Aprendes con **{otro}**"
        st.markdown(f"**{r['saber_codigo']} · {r['saber_nombre']}**  \n{papel}")
        paso = config.ORDEN_RELEVO.index(r["estado"])
        st.progress(paso / (len(config.ORDEN_RELEVO) - 1), text=config.ESTADOS_RELEVO[r["estado"]])
        if r["estado"] == "completado":
            st.caption(f"✅ Completado el {calculos.formato_fecha(r['completado_en'])}")
            return
        siguiente = relevo.paso_siguiente(r, yo)
        if siguiente is None:
            espera = {"cafe": f"{r['mentor_nombre']} está contando lo que sabe en el café.",
                      "procedimiento": "El procedimiento está en revisión.",
                      "aprendizaje": f"{r['aprendiz_nombre']} está estudiando el procedimiento.",
                      "simulacro": f"{r['aprendiz_nombre']} está haciendo el simulacro."}
            st.caption(f"⏳ {espera.get(r['estado'], 'En curso.')}")
            return
        if st.button(f"Continuar: {siguiente['texto']}", key=f"continuar_{r['id']}_{int(como_mentor)}",
                     type="primary", icon="➡️"):
            st.session_state["relevo_actual"] = r["id"]
            st.switch_page(PAGINAS[siguiente["pagina"]])


mios = repositorio.listar_relevos(conn, persona_id=yo)
como_mentor = [r for r in mios if r["mentor_id"] == yo]
como_aprendiz = [r for r in mios if r["aprendiz_id"] == yo]

col_m, col_a = st.columns(2)
with col_m:
    st.subheader("🧑‍🏫 Como mentor")
    if not como_mentor:
        st.info("Todavía no tienes relevos como mentor. Cuando el responsable te elija para enseñar "
                "algo que dominas, aparecerá aquí.")
    for r in como_mentor:
        tarjeta(r, True)
with col_a:
    st.subheader("🎓 Como aprendiz")
    if not como_aprendiz:
        st.info("Todavía no tienes relevos como aprendiz. Mientras tanto, pregúntale al Asistente: "
                "responde con lo que ya enseñaron tus compañeros.")
    for r in como_aprendiz:
        tarjeta(r, False)

# --- Pasos de procesos que respaldó esta persona ------------------------------------
st.divider()
st.subheader("📍 Pasos de procesos que respaldaste")
mis_pasos = repositorio.listar_coberturas(conn, persona_id=yo, confirmada=True)
if not mis_pasos:
    st.info("Todavía no respaldas pasos de procesos. Cuando un procedimiento tuyo se valide, los pasos que explica "
            "quedarán a tu nombre.")
for c in mis_pasos:
    st.markdown(f"- **{c['proceso_nombre']}** · paso {c['actividad_orden']}: {c['actividad_nombre']} "
                f"— con tu procedimiento de {c['saber_codigo']} ({calculos.formato_fecha(c['creado_en'])})")
