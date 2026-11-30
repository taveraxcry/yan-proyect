"""Validar: el responsable revisa aportes y evidencias. Nadie valida lo que subió.

Al validar se elige qué cambia (nivel de una persona o documentación del saber) y las
evidencias pasan a "verificado". Todo queda en la bitácora con antes y después.
"""
from __future__ import annotations

import streamlit as st

from core import auth, calculos, config, evidencias, repositorio

auth.requerir_sesion("responsable")
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("✅ Validar aportes")
st.caption("Revisa lo que compartió el equipo. Lo que valides pasa a contar como **comprobado**.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")

# Resultado de la última validación (antes → después).
if "resultado_validacion" in st.session_state:
    r = st.session_state.pop("resultado_validacion")
    a, d = r["antes"], r["despues"]
    st.success(r["mensaje"])
    c1, c2, c3 = st.columns(3)
    c1.metric("Conocimiento respaldado (comprobado)", calculos.formato_porcentaje(d["icc_verificado"]),
              f"antes {calculos.formato_porcentaje(a['icc_verificado'])}", delta_color="off")
    c2.metric("Dependencias críticas (comprobadas)", d["dependencias_verificadas"],
              f"antes {a['dependencias_verificadas']}", delta_color="off")
    c3.metric("Capital en riesgo", calculos.formato_pesos(d["capital_riesgo_total"]),
              f"antes {calculos.formato_pesos(a['capital_riesgo_total'])}", delta_color="off")
if "aviso_validar" in st.session_state:
    st.success(st.session_state.pop("aviso_validar"))

personas = repositorio.listar_personas(conn)
saberes = repositorio.listar_saberes(conn)
nombre_saber = {s["id"]: f"{s['codigo']} — {s['nombre']}" for s in saberes}
nombre_persona = {p["id"]: p["nombre"] for p in personas}


def mostrar_evidencias(lista: list[dict]) -> None:
    for e in lista:
        st.caption(f"📎 {e['nombre_original'] or e['tipo_archivo']} · huella `{(e['sha256'] or '')[:12]}…`")
        if e["tipo_archivo"] == "texto":
            st.markdown(f"> {repositorio.texto_de_evidencia(e)}")
        else:
            evidencias.mostrar_evidencia(e["ruta"], e["tipo_archivo"])


# ---------------------------------------------------------------------------
# Aportes en revisión
# ---------------------------------------------------------------------------
pendientes = repositorio.listar_aportes(conn, estado="en_revision")
st.subheader(f"Aportes en revisión ({len(pendientes)})")
if not pendientes:
    st.info("🎉 Bandeja limpia: no hay aportes por revisar.")

for ap in reversed(pendientes):  # los más antiguos primero
    tipo_txt = config.TIPOS_APORTE.get(ap["tipo"], (ap["tipo"], ""))[0]
    tema = nombre_saber.get(ap["saber_id"], "sin tema asignado")
    with st.expander(f"⏳ {tipo_txt} — {ap['persona_nombre']} · {tema} · {calculos.formato_fecha(ap['creado_en'])}"):
        st.write(ap["descripcion"])
        lista = repositorio.listar_evidencias(conn, aporte_id=ap["id"])
        mostrar_evidencias(lista)

        if yo == ap["persona_id"] or any(e["subido_por"] == yo for e in lista):
            st.info("Este aporte es tuyo: debe validarlo otro responsable.")
            continue

        st.markdown("---")
        validar_col, rechazar_col = st.columns([3, 2])
        with validar_col:
            st.markdown("**Validar: ¿qué cambia?**")
            saber_id = ap["saber_id"]
            if saber_id is None:
                saber_id = st.selectbox("¿A qué saber corresponde?", list(nombre_saber),
                                        format_func=nombre_saber.get, key=f"saber_{ap['id']}")
            saber = repositorio.obtener_saber(conn, saber_id)
            que = st.radio("Qué cambia", ["El nivel de una persona", "La documentación del saber"],
                           key=f"que_{ap['id']}", horizontal=True, label_visibility="collapsed")
            if que == "El nivel de una persona":
                ids = list(nombre_persona)
                persona_id = st.selectbox(
                    "Persona", ids, index=ids.index(ap["persona_id"]), format_func=nombre_persona.get,
                    key=f"persona_{ap['id']}",
                    help="Si alguien enseñó, elige a quien aprendió.")
                dom = repositorio.obtener_dominio(conn, saber_id, persona_id)
                if dom:
                    st.caption(f"Nivel actual: {dom['nivel']} · {config.ESCALA_DOMINIO[dom['nivel']]} "
                               f"({'comprobado' if dom['verificado'] else 'declarado'})")
                else:
                    st.caption("Esta persona aún no tiene nivel en este saber.")
                nivel = st.selectbox("Nuevo nivel comprobado", list(config.ESCALA_DOMINIO),
                                     index=dom["nivel"] if dom else 2, key=f"nivel_{ap['id']}",
                                     format_func=lambda n: f"{n} · {config.ESCALA_DOMINIO[n]}")
                cambio = {"tipo": "dominio", "persona_id": persona_id, "nivel": nivel, "saber_id": saber_id}
            else:
                st.caption(f"Documentación actual: declarada {saber['nivel_doc_declarado']} · "
                           f"comprobada {saber['nivel_doc_verificado']}")
                nivel = st.selectbox("Nuevo nivel de documentación comprobado", list(config.ESCALA_DOCUMENTACION),
                                     index=saber["nivel_doc_declarado"], key=f"doc_{ap['id']}",
                                     format_func=lambda n: f"{n} · {config.ESCALA_DOCUMENTACION[n]}")
                cambio = {"tipo": "documentacion", "nivel": nivel, "saber_id": saber_id}

            if st.button("Validar", type="primary", key=f"validar_{ap['id']}", icon="✅"):
                try:
                    res = repositorio.validar_aporte(conn, yo, ap["id"], cambio)
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    st.session_state["resultado_validacion"] = {
                        **res, "mensaje": f"Aporte de {ap['persona_nombre']} validado. Así cambió el balance:"}
                    st.rerun()

        with rechazar_col:
            st.markdown("**Rechazar**")
            comentario = st.text_area("Comentario para la persona", key=f"coment_{ap['id']}",
                                      placeholder="Ej.: falta la foto de la lista de asistencia.")
            if st.button("Rechazar", key=f"rechazar_{ap['id']}", icon="↩️"):
                try:
                    repositorio.rechazar_aporte(conn, yo, ap["id"], comentario)
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    st.session_state["aviso_validar"] = (f"Aporte devuelto a {ap['persona_nombre']} "
                                                         "con tu comentario.")
                    st.rerun()

# ---------------------------------------------------------------------------
# Evidencias sueltas (p. ej. de acciones de mejora)
# ---------------------------------------------------------------------------
sueltas = repositorio.evidencias_sueltas_por_validar(conn)
if sueltas:
    st.subheader(f"Evidencias de acciones de mejora por comprobar ({len(sueltas)})")
    st.caption("Al comprobarlas, el ahorro de la acción cerrada cuenta como ahorro comprobado.")
    for e in sueltas:
        with st.expander(f"📎 {e['nombre_original']} — {e['subido_por_nombre'] or '—'} · "
                         f"{e['saber_codigo'] or 'sin saber'} · {calculos.formato_fecha(e['creado_en'])}"):
            mostrar_evidencias([e])
            if e["subido_por"] == yo:
                st.info("Esta evidencia la subiste tú: debe comprobarla otro responsable.")
            elif st.button("Marcar como comprobada", key=f"ev_{e['id']}", icon="✅"):
                try:
                    repositorio.validar_evidencia(conn, yo, e["id"])
                except repositorio.ErrorSIGCI as err:
                    st.error(str(err))
                else:
                    st.session_state["aviso_validar"] = "Evidencia comprobada."
                    st.rerun()
