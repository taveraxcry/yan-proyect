"""Aportar: el colaborador comparte lo que sabe, con texto, fotos y audios.

Los archivos los guarda core/evidencias.py (Gemini); la base la escribe core/repositorio.py.
"""
from __future__ import annotations

import streamlit as st

from core import auth, calculos, config, evidencias, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("✍️ ¿Qué quieres compartir hoy?")
st.caption(f"Hola, {st.session_state['nombre']}. Lo que sabes vale: compártelo y queda guardado para todos.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")

if "aporte_ok" in st.session_state:
    st.success(st.session_state.pop("aporte_ok"))

# --- 1. Elegir el tipo -------------------------------------------------------
tipo = st.session_state.get("tipo_aporte")
columnas = st.columns(4)
for col, (clave, (titulo, ejemplo)) in zip(columnas, config.TIPOS_APORTE.items()):
    with col:
        if st.button(titulo, key=f"btn_{clave}", width="stretch",
                     type="primary" if tipo == clave else "secondary"):
            st.session_state["tipo_aporte"] = clave
            st.rerun()
        st.caption(ejemplo)

if not tipo:
    st.info("👆 Elige una opción para empezar.")
else:
    # --- 2. Contarlo ---------------------------------------------------------
    # Cada envío exitoso usa un formulario nuevo (así se limpian también los archivos).
    n_form = st.session_state.setdefault("n_form_aporte", 0)
    previo = st.session_state.pop("prellenar", None)
    if previo:
        st.session_state[f"desc_{n_form}"] = previo["descripcion"]
        st.session_state[f"saber_{n_form}"] = previo["saber_id"]
    ids_saber = [None] + [s["id"] for s in repositorio.listar_saberes(conn)]
    nombres_saber = {s["id"]: f"{s['codigo']} — {s['nombre']}" for s in repositorio.listar_saberes(conn)}

    with st.form(f"aporte_{n_form}"):
        st.markdown(f"#### {config.TIPOS_APORTE[tipo][0]}")
        descripcion = st.text_area(
            "Cuéntalo con tus palabras", key=f"desc_{n_form}", height=140,
            placeholder="¿Qué hiciste, cómo lo hiciste y qué debería saber otra persona?",
        )
        saber_id = st.selectbox(
            "¿Con qué tema de la empresa tiene que ver? (opcional)", ids_saber, key=f"saber_{n_form}",
            format_func=lambda i: "No sé / ninguno" if i is None else nombres_saber.get(i, str(i)),
        )
        saber = repositorio.obtener_saber(conn, saber_id) if saber_id else None
        archivos = st.file_uploader(
            "Fotos o audios (opcional)", accept_multiple_files=True,
            type=list(config.EXT_FOTO) + list(config.EXT_AUDIO),
            help="Fotos: jpg, png o heic (iPhone). Audios: m4a, mp3 o wav. Máximo 20 MB por archivo.",
        )
        grabacion = st.audio_input("O grábalo con tu voz (opcional)")
        enviado = st.form_submit_button("Enviar aporte", type="primary")

    if enviado:
        codigo = saber["codigo"] if saber else None
        try:
            if not descripcion.strip():
                raise repositorio.ErrorSIGCI("Cuéntanos con tus palabras qué quieres compartir.")
            metas = [evidencias.procesar_archivo(a, codigo) for a in (archivos or [])]
            if grabacion is not None:
                metas.append(evidencias.procesar_audio_grabado(grabacion, codigo))
            repositorio.registrar_aporte(conn, yo, tipo, descripcion, saber["id"] if saber else None, metas)
        except (ValueError, repositorio.ErrorSIGCI) as e:
            st.error(str(e))
        else:
            n = len(metas)
            st.session_state["aporte_ok"] = (
                "¡Gracias! Tu aporte quedó **En revisión**"
                + (f" con {n} archivo{'s' if n != 1 else ''}." if n else ".")
                + " Un responsable lo revisará."
            )
            st.session_state.pop("tipo_aporte", None)
            st.session_state["n_form_aporte"] = n_form + 1
            st.rerun()

# --- 3. Mis aportes ----------------------------------------------------------
st.divider()
st.subheader("Mis aportes")
mios = repositorio.listar_aportes(conn, persona_id=yo)
if not mios:
    st.info("Todavía no has compartido nada. ¡Tu primer aporte puede ayudar a alguien mañana!")

ICONOS = {"en_revision": "⏳", "validado": "✅", "rechazado": "↩️"}
for a in mios:
    titulo = config.TIPOS_APORTE.get(a["tipo"], (a["tipo"], ""))[0]
    tema = f" · {a['saber_codigo']}" if a["saber_codigo"] else ""
    with st.expander(f"{ICONOS[a['estado']]} {titulo}{tema} — {config.ESTADOS_APORTE[a['estado']]} "
                     f"· {calculos.formato_fecha(a['creado_en'])}"):
        st.write(a["descripcion"])
        if a["estado"] == "rechazado":
            st.warning(f"Comentario del responsable: {a['comentario_revision']}")
            if st.button("Corregir y enviar de nuevo", key=f"corregir_{a['id']}"):
                st.session_state["tipo_aporte"] = a["tipo"]
                st.session_state["prellenar"] = {"descripcion": a["descripcion"], "saber_id": a["saber_id"]}
                st.rerun()
        for e in repositorio.listar_evidencias(conn, aporte_id=a["id"]):
            if e["tipo_archivo"] == "texto":
                continue
            st.caption(f"📎 {e['nombre_original']}")
            evidencias.mostrar_evidencia(e["ruta"], e["tipo_archivo"])
