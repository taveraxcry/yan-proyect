"""Chat: la pantalla única de Relevo. Todo se hace conversando con el asistente (core/conversacion.py)."""
from __future__ import annotations

import streamlit as st

from core import auth, config, conversacion, evidencias, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title(f"🤝 {config.NOMBRE_APP}")
st.caption(config.LEMA)
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")

# Al abrir el chat (una vez por sesión): celebraciones y el tema de mayor prioridad.
if st.session_state.get("chat_abierto") != yo:
    conversacion.abrir(conn, yo)
    st.session_state["chat_abierto"] = yo


def certificado(relevo_id: int) -> bytes | None:
    """PDF del certificado de mentoría (módulo de Gemini), o None si no está disponible."""
    try:
        from core import certificado as cert
        return cert.generar_certificado_relevo(conn, relevo_id)
    except Exception:  # noqa: BLE001
        return None


mensajes = conversacion.historial(conn, yo)
for m in mensajes:
    with st.chat_message("assistant" if m["autor"] == "bot" else "user",
                         avatar="🤝" if m["autor"] == "bot" else "🙂"):
        st.markdown(m["texto"] or "")
        relevo_id = (m.get("extra") or {}).get("certificado_relevo")
        if relevo_id:
            pdf = certificado(relevo_id)
            if pdf:
                st.download_button("📄 Descargar mi certificado", pdf, file_name=f"certificado_mentor_{relevo_id}.pdf",
                                   mime="application/pdf", key=f"cert_{m['id']}")

# Botones de respuesta rápida compactos alineados a la izquierda debajo del último mensaje del bot.
ultimo = mensajes[-1] if mensajes else None
if ultimo and ultimo["autor"] == "bot" and ultimo["botones"]:
    with st.container(horizontal=True):
        for i, boton in enumerate(ultimo["botones"]):
            if st.button(boton["texto"], key=f"b{ultimo['id']}_{i}", width="content"):
                if boton["accion"] == "panel":
                    st.switch_page("pages/0_Panel.py")
                conversacion.responder(conn, yo, accion=boton["accion"], etiqueta=boton["texto"])
                st.rerun()

# En el café o en aporte voluntario, la persona puede responder con un audio.
estado = repositorio.obtener_conversacion(conn, yo)
if estado["modo"] in ("cafe", "aporte_libre"):
    with st.expander("🎙️ Responder con un audio"):
        n = len(mensajes)
        grabacion = st.audio_input("Graba tu respuesta", key=f"voz_{n}")
        subido = st.file_uploader("…o sube un audio", type=list(config.EXT_AUDIO), key=f"archivo_voz_{n}")
        if st.button("Enviar audio", key=f"enviar_voz_{n}", width="content"):
            if grabacion is None and subido is None:
                st.warning("Graba o sube un audio primero.")
            else:
                tema = estado["datos"].get("tema") or {}
                codigo = None
                if tema.get("relevo_id"):
                    codigo = (repositorio.obtener_relevo(conn, tema["relevo_id"]) or {}).get("saber_codigo")
                elif tema.get("saber_id"):
                    codigo = (repositorio.obtener_saber(conn, tema["saber_id"]) or {}).get("codigo")
                try:
                    meta = (evidencias.procesar_audio_grabado(grabacion, codigo) if grabacion is not None
                            else evidencias.procesar_archivo(subido, codigo))
                except ValueError as e:
                    st.error(str(e))
                else:
                    conversacion.responder(conn, yo, audio=meta)
                    st.rerun()

texto = st.chat_input("Escribe aquí…", key="chat")
if texto:
    conversacion.responder(conn, yo, texto=texto)
    st.rerun()
