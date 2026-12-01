"""Validar: el responsable revisa procedimientos, aportes y evidencias. Nadie valida lo que subió.

Al validar se elige qué cambia (nivel de una persona o documentación del saber) y las
evidencias pasan a "verificado". Todo queda en la bitácora con antes y después.
"""
from __future__ import annotations

import streamlit as st

from core import auth, calculos, config, evidencias, relevo, repositorio

auth.requerir_sesion("responsable")
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("✅ Validar")
st.caption("Revisa lo que compartió el equipo. Lo que valides pasa a contar como **comprobado**.",
           help=config.AYUDA_COMPROBADO)
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()

# Resultado de la última validación (antes → después).
if "resultado_validacion" in st.session_state:
    r = st.session_state.pop("resultado_validacion")
    a, d = r["antes"], r["despues"]
    st.success(r["mensaje"], icon="✅")
    c1, c2, c3 = st.columns(3)
    c1.metric("Conocimiento respaldado (comprobado)", calculos.formato_porcentaje(d["icc_verificado"]),
              f"antes {calculos.formato_porcentaje(a['icc_verificado'])}", delta_color="off")
    c2.metric("Dependencias críticas (comprobadas)", d["dependencias_verificadas"],
              f"antes {a['dependencias_verificadas']}", delta_color="off")
    c3.metric("Capital en riesgo", calculos.formato_pesos(d["capital_riesgo_total"]),
              f"antes {calculos.formato_pesos(a['capital_riesgo_total'])}", delta_color="off")

personas = repositorio.listar_personas(conn)
saberes = repositorio.listar_saberes(conn)
nombre_saber = {s["id"]: f"{s['codigo']} — {s['nombre']}" for s in saberes}
nombre_persona = {p["id"]: p["nombre"] for p in personas}


def mostrar_evidencias(lista: list[dict]) -> None:
    if not lista:
        st.caption("Sin archivos adjuntos.")
    for e in lista:
        st.caption(f"📎 {e['nombre_original'] or e['tipo_archivo']} · huella `{(e['sha256'] or '')[:12]}…`")
        evidencias.mostrar_evidencia(e["ruta"], e["tipo_archivo"])


# ---------------------------------------------------------------------------
# Aportes en revisión
# ---------------------------------------------------------------------------
pendientes = repositorio.listar_aportes(conn, estado="en_revision")
st.subheader(f"Aportes en revisión ({len(pendientes)})")
if not pendientes:
    st.info("🎉 Bandeja limpia: no hay aportes por revisar.")
if not saberes and pendientes:
    st.warning("Para validar un aporte primero debe existir al menos un saber en el Inventario.")

for ap in reversed(pendientes):  # los más antiguos primero
    tipo_txt = config.TIPOS_APORTE.get(ap["tipo"], (ap["tipo"], ""))[0]
    tema = nombre_saber.get(ap["saber_id"], "sin tema asignado")
    with st.expander(f"⏳ {tipo_txt}, de {ap['persona_nombre']} · {tema} · {calculos.formato_fecha(ap['creado_en'])}"):
        st.write(ap["descripcion"])
        lista = [e for e in repositorio.listar_evidencias(conn, aporte_id=ap["id"])]
        mostrar_evidencias([e for e in lista if e["tipo_archivo"] != "texto"])

        if yo == ap["persona_id"] or any(e["subido_por"] == yo for e in lista):
            st.info("Este aporte es tuyo: debe validarlo otro responsable.")
            continue
        if not saberes:
            continue

        st.markdown("---")
        validar_col, rechazar_col = st.columns([3, 2])
        with validar_col:
            st.markdown("**Validar: ¿qué cambia?**")
            saber_id = ap["saber_id"]
            if saber_id is None:
                saber_id = st.selectbox("¿A qué saber corresponde?", list(nombre_saber),
                                        format_func=nombre_saber.get, key=f"saber_{ap['id']}",
                                        help="El aporte llegó sin tema: elige el saber al que pertenece.")
            saber = repositorio.obtener_saber(conn, saber_id)
            que = st.radio("Qué cambia", ["El nivel de una persona", "La documentación del saber"],
                           key=f"que_{ap['id']}", horizontal=True, label_visibility="collapsed",
                           help="Elige un solo cambio por aporte.")
            if que == "El nivel de una persona":
                ids = list(nombre_persona)
                persona_id = st.selectbox(
                    "Persona", ids, index=ids.index(ap["persona_id"]) if ap["persona_id"] in ids else 0,
                    format_func=nombre_persona.get, key=f"persona_{ap['id']}",
                    help="Si alguien enseñó, elige a quien aprendió.")
                dom = repositorio.obtener_dominio(conn, saber_id, persona_id)
                if dom:
                    st.caption(f"Nivel actual: {dom['nivel']} · {config.ESCALA_DOMINIO[dom['nivel']]} "
                               f"({'comprobado' if dom['verificado'] else 'declarado'})")
                else:
                    st.caption("Esta persona aún no tiene nivel en este saber.")
                nivel = st.selectbox("Nuevo nivel comprobado", list(config.ESCALA_DOMINIO),
                                     index=dom["nivel"] if dom else 2, key=f"nivel_{ap['id']}",
                                     format_func=lambda n: f"{n} · {config.ESCALA_DOMINIO[n]}",
                                     help=config.AYUDA_DOMINIO)
                cambio = {"tipo": "dominio", "persona_id": persona_id, "nivel": nivel, "saber_id": saber_id}
                resumen = f"{nombre_persona[persona_id]} quedó con nivel {nivel} comprobado en {saber['codigo']}"
            else:
                dec, ver = saber["nivel_doc_declarado"], saber["nivel_doc_verificado"]
                st.caption(f"Documentación actual: declarada {dec} ({config.ESCALA_DOCUMENTACION[dec]}) · "
                           f"comprobada {ver} ({config.ESCALA_DOCUMENTACION[ver]})")
                nivel = st.selectbox("Nuevo nivel de documentación comprobado", list(config.ESCALA_DOCUMENTACION),
                                     index=saber["nivel_doc_declarado"], key=f"doc_{ap['id']}",
                                     format_func=lambda n: f"{n} · {config.ESCALA_DOCUMENTACION[n]}",
                                     help=config.AYUDA_DOCUMENTACION)
                cambio = {"tipo": "documentacion", "nivel": nivel, "saber_id": saber_id}
                resumen = f"la documentación de {saber['codigo']} quedó en nivel {nivel} comprobado"

            if st.button("Validar", type="primary", key=f"validar_{ap['id']}", icon="✅"):
                try:
                    res = repositorio.validar_aporte(conn, yo, ap["id"], cambio)
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    st.session_state["resultado_validacion"] = {
                        **res, "mensaje": f"Aporte de {ap['persona_nombre']} validado: {resumen}. Así cambió el balance:"}
                    st.rerun()

        with rechazar_col:
            st.markdown("**Devolver con comentario**")
            comentario = st.text_area("Comentario para la persona *", key=f"coment_{ap['id']}", max_chars=500,
                                      placeholder="Ej.: falta la foto de la lista de asistencia.")
            if st.button("Rechazar", key=f"rechazar_{ap['id']}", icon="↩️"):
                if len((comentario or "").strip()) < 5:
                    st.warning("Escribe un comentario (mínimo 5 letras) para que la persona sepa qué mejorar.")
                else:
                    try:
                        repositorio.rechazar_aporte(conn, yo, ap["id"], comentario)
                    except repositorio.ErrorSIGCI as e:
                        st.error(str(e))
                    else:
                        auth.avisar(f"Aporte devuelto a {ap['persona_nombre']} con tu comentario. "
                                    "Lo verá en «Mis aportes» y podrá corregirlo.")
                        st.rerun()

# ---------------------------------------------------------------------------
# Procedimientos de los relevos (aprobados por su autor)
# ---------------------------------------------------------------------------
st.divider()
procs = relevo.procedimientos_por_validar(conn)
st.subheader(f"Procedimientos aprobados por su autor ({len(procs)})")
if not procs:
    st.info("No hay procedimientos esperando validación.")
else:
    st.caption("Al validarlo, el saber queda con procedimiento escrito (nivel 2, comprobado), las preguntas "
               "sin respuesta sobre ese saber se dan por atendidas y el aprendiz puede empezar a estudiar.")
for pr in procs:
    with st.expander(f"📄 {pr['saber_codigo']} · {pr['saber_nombre']} — de {pr['autor_nombre']} "
                     f"(versión {pr['version']})"):
        st.markdown(pr["contenido_md"])
        ev = next((e for e in repositorio.listar_evidencias(conn, saber_id=pr["saber_id"])
                   if e["id"] == pr["evidencia_id"]), None)
        if ev:
            st.caption(f"Huella SHA-256: `{ev['sha256']}`")
        if pr["autor_id"] == yo:
            st.info("Este procedimiento es tuyo: debe validarlo otro responsable.")
        elif st.button("✅ Validar procedimiento", type="primary", key=f"validar_proc_{pr['id']}"):
            try:
                res = relevo.validar_procedimiento(conn, yo, pr["id"])
            except repositorio.ErrorSIGCI as e:
                st.error(str(e))
            else:
                st.session_state["resultado_validacion"] = {
                    **res, "mensaje": f"Procedimiento de {pr['autor_nombre']} validado: {pr['saber_codigo']} "
                                      "ya tiene procedimiento escrito y comprobado. Así cambió el balance:"}
                st.rerun()

# ---------------------------------------------------------------------------
# Pasos de procesos que cubre cada procedimiento validado (coberturas)
# ---------------------------------------------------------------------------
pendientes_cob = []
for pv in repositorio.procedimientos_validados(conn):
    ligadas = repositorio.actividades_de_saber(conn, pv["saber_id"])
    coberturas = repositorio.listar_coberturas(conn, procedimiento_id=pv["id"])
    confirmadas = {c["actividad_id"] for c in coberturas if c["confirmada"]}
    por_confirmar = [c for c in coberturas if not c["confirmada"]]
    sin_marcar = [a for a in ligadas if a["id"] not in confirmadas and a["id"] not in {c["actividad_id"] for c in por_confirmar}]
    if por_confirmar or sin_marcar:
        pendientes_cob.append((pv, por_confirmar, sin_marcar))

st.divider()
st.subheader(f"Pasos de procesos por confirmar ({len(pendientes_cob)})")
if not pendientes_cob:
    st.info("No hay pasos de procesos por confirmar.")
else:
    st.caption("Marca los pasos que el procedimiento realmente explica. Al confirmarlos, esos pasos quedan "
               "🟢 documentados en el mapa de procesos y a nombre de su autor.", help=config.RESPALDO_AYUDA)
for pv, por_confirmar, sin_marcar in pendientes_cob:
    with st.expander(f"📍 {pv['codigo']} · {pv['saber']} — procedimiento de {pv['autor']}",
                     expanded=bool(por_confirmar)):
        if pv["autor_id"] == yo:
            st.info("Este procedimiento es tuyo: otro responsable debe confirmar qué pasos cubre.")
            continue
        marcadas = []
        for c in por_confirmar:
            if st.checkbox(f"{c['proceso_nombre']} · paso {c['actividad_orden']}: {c['actividad_nombre']}",
                           value=True, key=f"cob_{c['id']}",
                           help=f"Propuesto por la IA ({c['modo']})."):
                marcadas.append(("confirmar", c["id"], None))
            if c["fragmento"]:
                st.caption(f"«{c['fragmento']}»")
        for a in sin_marcar:
            if st.checkbox(f"{a['proceso_nombre']} · paso {a['orden']}: {a['nombre']} (marcar a mano)",
                           value=False, key=f"cob_mano_{pv['id']}_{a['id']}"):
                marcadas.append(("mano", a["id"], a["descripcion"]))
        if st.button("✅ Confirmar pasos marcados", key=f"confirmar_cob_{pv['id']}", type="primary"):
            if not marcadas:
                st.warning("Marca al menos un paso.")
            else:
                try:
                    for tipo, ident, fragmento in marcadas:
                        if tipo == "confirmar":
                            repositorio.confirmar_cobertura(conn, yo, ident)
                        else:
                            relevo.cubrir_a_mano(conn, yo, pv["id"], ident, fragmento)
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    auth.avisar(f"Confirmaste {len(marcadas)} paso(s) cubierto(s) por el procedimiento de {pv['autor']}.")
                    st.rerun()

# ---------------------------------------------------------------------------
# Evidencias sueltas (p. ej. de acciones de mejora)
# ---------------------------------------------------------------------------
st.subheader("Evidencias de acciones de mejora por comprobar")
sueltas = repositorio.evidencias_sueltas_por_validar(conn)
if not sueltas:
    st.info("No hay evidencias de acciones de mejora pendientes.")
else:
    st.caption("Al comprobarlas, el ahorro de la acción cerrada cuenta como ahorro comprobado.")
for e in sueltas:
    nombre_ev = e["nombre_original"] or e["tipo_archivo"]
    with st.expander(f"📎 {nombre_ev}, de {e['subido_por_nombre'] or '—'} · "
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
                auth.avisar(f"Evidencia «{nombre_ev}» comprobada.")
                st.rerun()
