"""Aportar: cualquier persona comparte lo que sabe, con texto, fotos y audios.

Los archivos los guarda core/evidencias.py; la base la escribe core/repositorio.py.
"""
from __future__ import annotations

from pathlib import Path

import streamlit as st

from core import auth, calculos, config, evidencias, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("✍️ ¿Qué quieres compartir hoy?")
st.caption(f"Hola, {st.session_state['nombre']}. Lo que sabes vale: compártelo y queda guardado para todo el equipo.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()


def problemas_archivos(archivos: list, grabacion) -> list[str]:
    """Revisa los archivos antes de guardar nada (así no quedan archivos sueltos)."""
    problemas = []
    if len(archivos) > config.MAX_ARCHIVOS_APORTE:
        problemas.append(f"Puedes adjuntar hasta {config.MAX_ARCHIVOS_APORTE} archivos por aporte.")
    permitidas = (*config.EXT_FOTO, *config.EXT_AUDIO)
    limite_mb = config.MAX_BYTES_ARCHIVO // (1024 * 1024)
    for a in archivos:
        ext = Path(a.name).suffix.lstrip(".").lower()
        if ext not in permitidas:
            problemas.append(f"«{a.name}» no es un formato permitido (fotos: jpg, png o heic; audios: m4a, mp3 o wav).")
        elif a.size == 0:
            problemas.append(f"«{a.name}» está vacío.")
        elif a.size > config.MAX_BYTES_ARCHIVO:
            problemas.append(f"«{a.name}» pesa más de {limite_mb} MB.")
    if grabacion is not None and grabacion.size > config.MAX_BYTES_ARCHIVO:
        problemas.append(f"La grabación pesa más de {limite_mb} MB. Graba un audio más corto.")
    return problemas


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
    saberes = repositorio.listar_saberes(conn)
    ids_saber = [None] + [s["id"] for s in saberes]
    nombres_saber = {s["id"]: f"{s['codigo']} — {s['nombre']}" for s in saberes}
    if st.session_state.get(f"saber_{n_form}") not in ids_saber:
        st.session_state[f"saber_{n_form}"] = None

    with st.form(f"aporte_{n_form}"):
        st.markdown(f"#### {config.TIPOS_APORTE[tipo][0]}")
        descripcion = st.text_area(
            "Cuéntalo con tus palabras *", key=f"desc_{n_form}", height=140,
            max_chars=config.LARGO_MAXIMO_DESCRIPCION,
            placeholder="¿Qué hiciste, cómo lo hiciste y qué debería saber otra persona?",
        )
        saber_id = st.selectbox(
            "¿Con qué tema de la empresa tiene que ver? (opcional)", ids_saber, key=f"saber_{n_form}",
            format_func=lambda i: "No sé / ninguno" if i is None else nombres_saber.get(i, str(i)),
            help="Si no sabes, déjalo así: el responsable lo ubicará al revisarlo.",
        )
        archivos = st.file_uploader(
            "Fotos o audios (opcional)", accept_multiple_files=True,
            type=list(config.EXT_FOTO) + list(config.EXT_AUDIO), key=f"archivos_{n_form}",
            help=f"Fotos: jpg, png o heic (iPhone). Audios: m4a, mp3 o wav. Máximo "
                 f"{config.MAX_BYTES_ARCHIVO // (1024 * 1024)} MB por archivo y {config.MAX_ARCHIVOS_APORTE} archivos.",
        )
        grabacion = st.audio_input("O grábalo con tu voz (opcional)", key=f"voz_{n_form}")
        st.caption("* obligatorio. Tu aporte quedará **En revisión** hasta que un responsable lo valide.")
        enviado = st.form_submit_button("Enviar aporte", type="primary")

    if enviado:
        archivos = archivos or []
        texto = (descripcion or "").strip()
        problemas = problemas_archivos(archivos, grabacion)
        if len(texto) < config.LARGO_MINIMO_DESCRIPCION:
            problemas.insert(0, f"Cuéntalo con un poco más de detalle (mínimo {config.LARGO_MINIMO_DESCRIPCION} letras).")
        if problemas:
            for p in problemas:
                st.warning(p)
        else:
            saber = repositorio.obtener_saber(conn, saber_id) if saber_id else None
            codigo = saber["codigo"] if saber else None
            metas: list[dict] = []
            try:
                for a in archivos:
                    metas.append(evidencias.procesar_archivo(a, codigo))
                if grabacion is not None:
                    metas.append(evidencias.procesar_audio_grabado(grabacion, codigo))
                repositorio.registrar_aporte(conn, yo, tipo, texto, saber_id, metas)
            except (ValueError, repositorio.ErrorSIGCI) as e:
                # Si algo falla a mitad de camino, no deja archivos sueltos en disco.
                repositorio.descartar_archivos_sin_registrar(metas)
                st.error(f"No se pudo guardar tu aporte: {e}")
            else:
                n = len(metas)
                auth.avisar(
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
    with st.expander(f"{ICONOS[a['estado']]} {titulo}{tema} · {config.ESTADOS_APORTE[a['estado']]} "
                     f"· {calculos.formato_fecha(a['creado_en'])}"):
        st.write(a["descripcion"])
        if a["estado"] == "rechazado":
            st.warning(f"Comentario del responsable: {a['comentario_revision']}")
            if st.button("Corregir y enviar de nuevo", key=f"corregir_{a['id']}", icon="✏️"):
                st.session_state["tipo_aporte"] = a["tipo"]
                st.session_state["prellenar"] = {"descripcion": a["descripcion"], "saber_id": a["saber_id"]}
                st.rerun()
        for e in repositorio.listar_evidencias(conn, aporte_id=a["id"]):
            if e["tipo_archivo"] == "texto":
                continue
            st.caption(f"📎 {e['nombre_original']}")
            evidencias.mostrar_evidencia(e["ruta"], e["tipo_archivo"])
