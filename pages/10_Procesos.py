"""Procesos (responsable): mapa de procesos con la cobertura de conocimiento de cada paso,
y edición de procesos, pasos y ligas con saberes. Esta pantalla no calcula: usa core/calculos.py."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import auth, calculos, config, evidencias, repositorio

auth.requerir_sesion("responsable")
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("🗺️ Procesos")
st.caption("Cómo trabaja la empresa, paso a paso, y qué tan respaldado está cada paso por lo que sabe la gente.",
           help=config.RESPALDO_AYUDA)
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()

tab_mapa, tab_editar, tab_personas = st.tabs(["🗺️ Mapa", "✏️ Editar procesos", "👤 Por persona"])
coberturas = calculos.cobertura_procesos(conn)
saberes = {s["id"]: s for s in repositorio.listar_saberes(conn)}

# ---------------------------------------------------------------------------
# Mapa
# ---------------------------------------------------------------------------
with tab_mapa:
    if not coberturas:
        st.info("Todavía no hay procesos. Créalos en «✏️ Editar procesos» o con «Configurar empresa».")
    st.caption(" · ".join(config.RESPALDO_ETIQUETA[n] for n in config.NIVELES_RESPALDO))
    for proc in coberturas:
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
            c1.markdown(f"#### {proc['nombre']}")
            c1.caption(f"{proc['area'] or 'Sin área'} · responsable: {proc['responsable_nombre'] or '—'}")
            c2.metric("Documentado", calculos.formato_porcentaje(proc["porcentaje_documentado"], 0))
            c3.metric("Probado", calculos.formato_porcentaje(proc["porcentaje_probado"], 0))
            c4.metric("Capital en riesgo", calculos.formato_pesos(proc["capital_riesgo"]))
            st.progress(min(1.0, proc["porcentaje_documentado"] / 100),
                        text=f"{calculos.formato_porcentaje(proc['porcentaje_documentado'], 0)} de los pasos documentados")
            if not proc["actividades"]:
                st.caption("Este proceso todavía no tiene pasos.")
                continue
            columnas = st.columns(min(len(proc["actividades"]), 6))
            for i, act in enumerate(proc["actividades"]):
                with columnas[i % len(columnas)]:
                    with st.container(border=True):
                        st.markdown(f"**{act['orden']}. {act['nombre']}**")
                        st.caption(config.RESPALDO_ETIQUETA[act["nivel"]])
                        if st.button("Abrir", key=f"paso_{act['id']}", width="stretch"):
                            st.session_state["paso_abierto"] = act["id"]
            debil = proc["paso_mas_debil"]
            if debil and debil["nivel"] in ("sin_respaldo", "declarado"):
                st.warning(f"Paso más débil: **{debil['orden']}. {debil['nombre']}** "
                           f"({config.RESPALDO_ETIQUETA[debil['nivel']]}). Un relevo de sus saberes lo protegería.")

    # --- Detalle de un paso -------------------------------------------------------
    paso_id = st.session_state.get("paso_abierto")
    paso = repositorio.obtener_actividad(conn, paso_id) if paso_id else None
    if paso:
        nivel = calculos.niveles_actividades(conn).get(paso["id"], "sin_respaldo")
        st.divider()
        st.subheader(f"📍 Paso {paso['orden']}: {paso['nombre']}")
        st.caption(f"{repositorio.obtener_proceso(conn, paso['proceso_id'])['nombre']} · "
                   f"{config.RESPALDO_ETIQUETA[nivel]}")
        if paso["descripcion"]:
            st.write(paso["descripcion"])
        ligados = repositorio.saberes_de_actividad(conn, paso["id"])
        st.markdown("**Saberes que necesita este paso**")
        if not ligados:
            st.info("Este paso no tiene saberes ligados. Lígalos en «✏️ Editar procesos».")
        for s in ligados:
            personas = ", ".join(f"{d['persona_nombre']} ({d['nivel']}{' ✅' if d['verificado'] else ''})"
                                 for d in repositorio.listar_dominios(conn, s["id"])) or "nadie todavía"
            st.markdown(f"- **{s['codigo']} · {s['nombre']}** — lo saben: {personas}")
        st.markdown("**Quién lo respaldó**")
        cobs = repositorio.listar_coberturas(conn, actividad_id=paso["id"])
        if not cobs:
            st.info("Ningún procedimiento cubre todavía este paso.")
        for c in cobs:
            estado = "✅ confirmado" if c["confirmada"] else "⏳ por confirmar en Validar"
            st.markdown(f"- **{c['persona_nombre'] or '—'}**, con el procedimiento de {c['saber_codigo']} "
                        f"(versión {c['procedimiento_version']}), {calculos.formato_fecha(c['creado_en'])} · {estado}")
            if c["fragmento"]:
                st.caption(f"«{c['fragmento']}»")
            if c["evidencia_id"]:
                ev = next((e for e in repositorio.listar_evidencias(conn) if e["id"] == c["evidencia_id"]), None)
                if ev:
                    with st.expander(f"Ver el procedimiento (huella `{ev['sha256'][:12]}…`)"):
                        evidencias.mostrar_evidencia(ev["ruta"], ev["tipo_archivo"])

# ---------------------------------------------------------------------------
# Editar procesos, pasos y ligas
# ---------------------------------------------------------------------------
with tab_editar:
    personas = {p["id"]: p["nombre"] for p in repositorio.listar_personas(conn)}
    with st.expander("➕ Crear un proceso", expanded=not coberturas):
        with st.form("nuevo_proceso"):
            nombre = st.text_input("Nombre del proceso *", key="np_nombre", placeholder="Ej.: Atención al cliente")
            area = st.text_input("Área", key="np_area")
            descripcion = st.text_area("Descripción", key="np_desc")
            responsable = st.selectbox("Responsable del proceso", [None, *personas], key="np_resp",
                                       format_func=lambda i: "Sin asignar" if i is None else personas[i])
            if st.form_submit_button("Crear proceso", type="primary"):
                try:
                    repositorio.crear_proceso(conn, yo, {"nombre": nombre, "area": area.strip() or None,
                                                         "descripcion": descripcion.strip() or None,
                                                         "responsable_id": responsable})
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    auth.avisar(f"Proceso «{nombre.strip()}» creado. Ahora agrégale sus pasos.")
                    st.rerun()

    lista = repositorio.listar_procesos(conn)
    if lista:
        nombres = {p["id"]: p["nombre"] for p in lista}
        pid = st.selectbox("Proceso", list(nombres), format_func=nombres.get, key="editar_proceso")
        proc = repositorio.obtener_proceso(conn, pid)
        with st.form(f"corregir_proceso_{pid}"):
            st.markdown("**Corregir el proceso**")
            c_nombre = st.text_input("Nombre", value=proc["nombre"], key=f"cp_nombre_{pid}")
            c_area = st.text_input("Área", value=proc["area"] or "", key=f"cp_area_{pid}")
            c_desc = st.text_area("Descripción", value=proc["descripcion"] or "", key=f"cp_desc_{pid}")
            ids_resp = [None, *personas]
            c_resp = st.selectbox("Responsable", ids_resp, key=f"cp_resp_{pid}",
                                  index=ids_resp.index(proc["responsable_id"]) if proc["responsable_id"] in ids_resp else 0,
                                  format_func=lambda i: "Sin asignar" if i is None else personas[i])
            if st.form_submit_button("Guardar corrección"):
                try:
                    repositorio.actualizar_proceso(conn, yo, pid, {"nombre": c_nombre.strip(), "area": c_area,
                                                                   "descripcion": c_desc, "responsable_id": c_resp})
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    auth.avisar("Proceso corregido (el valor anterior queda en la bitácora).")
                    st.rerun()

        pasos = repositorio.listar_actividades(conn, pid)
        st.markdown("**Pasos**")
        if pasos:
            ligas: dict[int, list[str]] = {}
            for liga in repositorio.listar_ligas(conn):
                ligas.setdefault(liga["actividad_id"], []).append(liga["saber_codigo"])
            st.dataframe(pd.DataFrame([{"Orden": a["orden"], "Paso": a["nombre"], "Descripción": a["descripcion"] or "",
                                        "Saberes": ", ".join(ligas.get(a["id"], [])) or "—"} for a in pasos]),
                         hide_index=True, width="stretch")
        else:
            st.info("Este proceso todavía no tiene pasos.")
        with st.form(f"nuevo_paso_{pid}", clear_on_submit=True):
            st.markdown("**Agregar un paso**")
            n_nombre = st.text_input("Nombre del paso *", key=f"npaso_nombre_{pid}")
            n_desc = st.text_input("Descripción", key=f"npaso_desc_{pid}")
            if st.form_submit_button("Agregar paso"):
                try:
                    repositorio.crear_actividad(conn, yo, pid, {"nombre": n_nombre, "descripcion": n_desc.strip() or None})
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    auth.avisar("Paso agregado.")
                    st.rerun()
        if pasos:
            nombres_paso = {a["id"]: f"{a['orden']}. {a['nombre']}" for a in pasos}
            aid = st.selectbox("Paso a corregir o ligar", list(nombres_paso), format_func=nombres_paso.get,
                               key=f"editar_paso_{pid}")
            paso = repositorio.obtener_actividad(conn, aid)
            a1, a2 = st.columns(2)
            with a1, st.form(f"corregir_paso_{aid}"):
                st.markdown("**Corregir el paso**")
                e_nombre = st.text_input("Nombre", value=paso["nombre"], key=f"ep_nombre_{aid}")
                e_desc = st.text_input("Descripción", value=paso["descripcion"] or "", key=f"ep_desc_{aid}")
                e_orden = st.number_input("Orden", min_value=1, value=int(paso["orden"]), step=1, key=f"ep_orden_{aid}")
                if st.form_submit_button("Guardar paso"):
                    try:
                        repositorio.actualizar_actividad(conn, yo, aid, {"nombre": e_nombre.strip(), "descripcion": e_desc,
                                                                         "orden": int(e_orden)})
                    except repositorio.ErrorSIGCI as e:
                        st.error(str(e))
                    else:
                        auth.avisar("Paso corregido.")
                        st.rerun()
            with a2, st.form(f"ligar_{aid}"):
                st.markdown("**Ligar saberes a este paso**")
                ya = {s["id"] for s in repositorio.saberes_de_actividad(conn, aid)}
                opciones = [i for i in saberes if i not in ya]
                elegidos = st.multiselect("Saberes que necesita", opciones, key=f"ligar_sel_{aid}",
                                          format_func=lambda i: f"{saberes[i]['codigo']} · {saberes[i]['nombre']}")
                st.caption("Las ligas no se borran: si una sobra, corrige el paso.")
                if st.form_submit_button("Ligar"):
                    for sid in elegidos:
                        repositorio.ligar_saber(conn, yo, aid, sid)
                    auth.avisar(f"{len(elegidos)} saber(es) ligado(s) al paso.")
                    st.rerun()

# ---------------------------------------------------------------------------
# Por persona: pasos de procesos que respaldó
# ---------------------------------------------------------------------------
with tab_personas:
    personas = {p["id"]: p["nombre"] for p in repositorio.listar_personas(conn)}
    quien = st.selectbox("Persona", list(personas), format_func=personas.get, key="persona_pasos")
    suyos = repositorio.listar_coberturas(conn, persona_id=quien, confirmada=True)
    st.markdown(f"**Pasos de procesos que respaldó {personas[quien]}**")
    if not suyos:
        st.info("Todavía no respalda ningún paso. Lo hará cuando un procedimiento suyo se valide y se confirmen "
                "los pasos que cubre.")
    for c in suyos:
        st.markdown(f"- 📍 **{c['proceso_nombre']}** · paso {c['actividad_orden']}: {c['actividad_nombre']} "
                    f"(procedimiento de {c['saber_codigo']}, {calculos.formato_fecha(c['creado_en'])})")
