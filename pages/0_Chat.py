"""Chat de Especialistas en Negocios Internacionales + Captura de Procesos (Relevo)."""
from __future__ import annotations

import streamlit as st

from core import auth, config, conversacion, especialistas, evidencias, repositorio

conn = auth.conexion()
lista_esp = especialistas.listar_especialistas(conn)

if not lista_esp:
    st.info("Todavía no hay especialistas registrados. Configura el equipo desde el Panel de Gerencia.")
    st.stop()

usuario_chat_id = st.session_state.get("usuario_chat_id") or st.session_state.get("persona_id") or lista_esp[0]["id"]
if repositorio.obtener_persona(conn, usuario_chat_id) is None:   # sesión de una base anterior
    usuario_chat_id = lista_esp[0]["id"]
    st.session_state["usuario_chat_id"] = usuario_chat_id


def _enviar(pregunta: str) -> None:
    """Envía la pregunta al especialista; si algo falla, avisa sin tumbar la pantalla."""
    try:
        conversacion.conversar_con_especialista(conn, usuario_chat_id, contacto["id"], pregunta)
    except repositorio.ErrorSIGCI as exc:
        st.session_state["_aviso_chat"] = str(exc)
    except Exception as exc:  # noqa: BLE001 — el chat nunca se cae
        import logging

        logging.getLogger("sigci").exception("Error al responder en el chat", exc_info=exc)
        st.session_state["_aviso_chat"] = "No pude responder en este momento. Intenta de nuevo en unos segundos."
contacto_id = st.session_state.get("contacto_activo_id")
contacto = next((e for e in lista_esp if e["id"] == contacto_id), lista_esp[0])
st.session_state["contacto_activo_id"] = contacto["id"]


# ---------------------------------------------------------------------------
# Modo 1: ✨ Documentar un proceso (texto o audio con autoría)
# ---------------------------------------------------------------------------
if st.session_state.get("modo_documentar"):
    st.markdown("### ✨ Documentar un proceso interno")
    st.caption(
        "Guarda el paso a paso con el nombre del especialista responsable. Entra en cuarentena "
        "(🔔 Pendientes) y solo llega al chat cuando alguien lo aprueba."
    )

    guardado = st.session_state.pop("_doc_resultado", None)
    if guardado:
        st.success(
            f"Procedimiento guardado con autoría de **{guardado['autor_nombre']}** en "
            f"**{guardado['saber_codigo']} · {guardado['saber_nombre']}**. Quedó **en cuarentena "
            "(pendiente de validación)**: revísalo en 🔔 Pendientes para aprobarlo."
        )
        with st.expander("Ver procedimiento generado", expanded=True):
            st.markdown(guardado["contenido_md"])

    saberes = repositorio.listar_saberes(conn)
    opciones_esp = {e["id"]: f"{e['avatar']} {e['nombre']} — {e['etiqueta_corta']}" for e in lista_esp}
    indice_default = list(opciones_esp).index(contacto["id"]) if contacto["id"] in opciones_esp else 0
    # Valores que llegan preelegidos desde 🔔 Pendientes («✍️ Documentar»): se validan antes de dibujar.
    if st.session_state.get("doc_autor_id") not in opciones_esp:
        st.session_state.pop("doc_autor_id", None)
    preelegido_autor = "doc_autor_id" in st.session_state

    col_a, col_b = st.columns(2)
    with col_a:
        autor_id = st.selectbox(
            "Especialista autor del proceso",
            list(opciones_esp),
            index=None if preelegido_autor else indice_default,
            format_func=opciones_esp.get,
            key="doc_autor_id",
        )
    with col_b:
        opciones_sab = {0: "Detectar automáticamente según lo que escriba"}
        for s in saberes:
            opciones_sab[s["id"]] = f"{s['codigo']} · {s['nombre']}"
        if st.session_state.get("doc_saber_id") not in opciones_sab:
            st.session_state.pop("doc_saber_id", None)
        saber_sel = st.selectbox(
            "Proceso o saber asociado",
            list(opciones_sab),
            format_func=opciones_sab.get,
            key="doc_saber_id",
        )

    explicacion = st.text_area(
        "Explica el paso a paso, documentos clave y errores frecuentes",
        height=150,
        placeholder="Ej.: Para emitir el certificado de origen ante la DIAN primero verifico la declaración juramentada...",
        key="doc_texto",
    )

    with st.expander("🎙️ O adjunta una nota de voz / audio"):
        grabacion = st.audio_input("Graba tu explicación", key="doc_audio_grabado")
        subido = st.file_uploader("…o sube un archivo de audio", type=list(config.EXT_AUDIO), key="doc_audio_subido")

    c1, c2 = st.columns([1, 1])
    with c1:
        guardar = st.button("Guardar y documentar proceso", type="primary", width="content", key="btn_guardar_doc")
    with c2:
        if st.button("💬 Volver al chat", width="content", key="btn_volver_chat_doc"):
            st.session_state["modo_documentar"] = False
            st.rerun()

    if guardar:
        if not (explicacion or "").strip() and grabacion is None and subido is None:
            st.warning("Escribe los pasos del proceso o adjunta un audio antes de guardar.")
        else:
            meta_audio = None
            saber_id_final = saber_sel if saber_sel != 0 else None
            codigo_sab = (repositorio.obtener_saber(conn, saber_id_final) or {}).get("codigo") if saber_id_final else None
            try:
                if grabacion is not None:
                    meta_audio = evidencias.procesar_audio_grabado(grabacion, codigo_sab)
                elif subido is not None:
                    meta_audio = evidencias.procesar_archivo(subido, codigo_sab)
                resultado = conversacion.documentar_proceso_en_vivo(
                    conn,
                    autor_id=autor_id,
                    texto=explicacion,
                    saber_id=saber_id_final,
                    audio=meta_audio,
                )
            except (repositorio.ErrorSIGCI, ValueError) as exc:
                st.error(str(exc))
            else:
                # Se recarga para que el contador 🔔 Pendientes de la barra lateral suba al instante.
                st.session_state["_doc_resultado"] = resultado
                st.session_state.pop("doc_texto", None)
                st.rerun()
    st.stop()


# ---------------------------------------------------------------------------
# Modo 2: Chat estilo WhatsApp Corporativo con el especialista activo
# ---------------------------------------------------------------------------
st.markdown(
    f"""
    <div class="relevo-header">
        <div class="relevo-avatar">{contacto['avatar']}</div>
        <div>
            <div class="relevo-nombre">{contacto['nombre']}</div>
            <div class="relevo-cargo">{contacto['cargo']} · {contacto['area']}</div>
            <div class="relevo-status">● En línea · Asistente entrenado</div>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

mensajes = conversacion.historial_contacto(conn, usuario_chat_id, contacto["id"])

if not mensajes:
    # Cero hoja en blanco: saludo en primera persona + 3 chips compactos de su especialidad
    with st.chat_message("assistant", avatar=contacto["avatar"]):
        st.markdown(contacto["saludo"])
    with st.container(horizontal=True):
        for idx, pregunta_chip in enumerate(contacto["chips"][:3]):
            if st.button(pregunta_chip, key=f"chip_{contacto['id']}_{idx}", width="content"):
                _enviar(pregunta_chip)
                st.rerun()
else:
    from core import cerebro, ia as modulo_ia
    from ui.cerebro import botones_validacion

    consultas = cerebro.obtener_varias(
        conn, [(m.get("extra") or {}).get("consulta_id") for m in mensajes if (m.get("extra") or {}).get("consulta_id")])
    for m in mensajes:
        es_bot = m["autor"] == "bot"
        with st.chat_message("assistant" if es_bot else "user",
                             avatar=contacto["avatar"] if es_bot else "🙂"):
            consulta = consultas.get((m.get("extra") or {}).get("consulta_id")) if es_bot else None
            if consulta and consulta.get("respuesta_validada"):
                st.markdown(modulo_ia.formatear_markdown(consulta["respuesta_validada"]))   # versión corregida
            else:
                st.markdown(modulo_ia.formatear_markdown(m["texto"]) if es_bot else (m["texto"] or ""))
            if consulta:
                # Pie del nivel (pendiente / ✓ validado / ✓✓ confirmado) y [Validar] [Corregir y validar] [Descartar]
                botones_validacion(conn, consulta, "chat")

auth.mostrar_aviso()
aviso_chat = st.session_state.pop("_aviso_chat", None)
if aviso_chat:
    st.warning(aviso_chat)

primer_nombre = contacto["nombre"].split()[0]
texto = st.chat_input(f"Escribe tu pregunta para {primer_nombre}...", key="chat")
if texto:
    _enviar(texto)
    st.rerun()
