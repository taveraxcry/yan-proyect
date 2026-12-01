"""Café: la IA entrevista al mentor ("Cuéntame…") y escribe el procedimiento.

Después el mentor lo revisa, lo corrige (cada corrección es una versión nueva) y lo aprueba;
entonces pasa a Validar.
"""
from __future__ import annotations

import streamlit as st

from core import auth, calculos, config, evidencias, relevo, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]

st.title("☕ Café con la IA")
st.caption("Cuéntale a la IA cómo haces tu trabajo, con tus palabras. Ella lo convierte en un procedimiento "
           "que lleva tu nombre.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()

mios = [r for r in repositorio.listar_relevos(conn, persona_id=yo)
        if r["mentor_id"] == yo and r["estado"] != "completado"]
if not mios:
    st.info("No tienes cafés pendientes. Cuando el responsable te elija como mentor de un saber, "
            "lo verás aquí y en «Mis relevos».")
    st.stop()

nombres = {r["id"]: f"{r['saber_codigo']} · {r['saber_nombre']} — aprendiz: {r['aprendiz_nombre']}" for r in mios}
if st.session_state.get("relevo_cafe") not in nombres:
    actual = st.session_state.get("relevo_actual")
    st.session_state["relevo_cafe"] = actual if actual in nombres else next(iter(nombres))
relevo_id = st.selectbox("Relevo", list(nombres), format_func=nombres.get, key="relevo_cafe")
r = repositorio.obtener_relevo(conn, relevo_id)
st.progress(config.ORDEN_RELEVO.index(r["estado"]) / (len(config.ORDEN_RELEVO) - 1),
            text=config.ESTADOS_RELEVO[r["estado"]])


def ejecutar(funcion, *args):
    """Ejecuta una acción del relevo y muestra el error en lenguaje sencillo si no se puede."""
    try:
        return funcion(conn, yo, *args)
    except (repositorio.ErrorSIGCI, ValueError) as e:
        st.error(str(e))
        return None


# ---------------------------------------------------------------------------
# Paso 1: el café
# ---------------------------------------------------------------------------
if r["estado"] == "cafe":
    entrevista = repositorio.entrevista_de_relevo(conn, relevo_id)
    if entrevista is None or entrevista["estado"] != "en_curso":
        st.markdown(f"Vas a contarle a la IA cómo haces **{r['saber_nombre']}**, para que "
                    f"**{r['aprendiz_nombre']}** pueda aprenderlo. Son unas 4 preguntas; puedes responder "
                    "escribiendo o con un audio.")
        if st.button("☕ Empezar el café", type="primary", key="empezar_cafe"):
            if ejecutar(relevo.iniciar_entrevista, relevo_id):
                st.rerun()
        st.stop()

    ia = relevo.estado_ia()
    st.caption("🧠 La IA está conectada." if ia.get("modo") == "ia"
               else "🧠 La IA está en modo sin internet: usa un guion de preguntas.")
    mensajes = repositorio.listar_mensajes(conn, entrevista["id"])
    for m in mensajes:
        with st.chat_message("assistant" if m["autor"] == "ia" else "user",
                             avatar="🤖" if m["autor"] == "ia" else "🧑‍🏫"):
            st.markdown(m["texto"] or "")
            if m.get("audio_ruta"):
                evidencias.mostrar_evidencia(m["audio_ruta"], m.get("audio_tipo") or "audio")

    respuestas = sum(1 for m in mensajes if m["autor"] == "persona")
    texto = st.chat_input("Cuéntame…", key="cafe_chat")
    if texto:
        if ejecutar(relevo.agregar_mensaje, entrevista["id"], texto) is not None:
            st.rerun()

    with st.expander("🎙️ Responder con un audio"):
        grabacion = st.audio_input("Graba tu respuesta", key=f"audio_cafe_{entrevista['id']}_{respuestas}")
        subido = st.file_uploader("…o sube un audio (m4a, mp3 o wav)", type=list(config.EXT_AUDIO),
                                  key=f"archivo_cafe_{entrevista['id']}_{respuestas}")
        nota = st.text_input("Resumen en texto (opcional)", key=f"nota_audio_{entrevista['id']}_{respuestas}",
                             help="Ayuda a la IA a escribir el procedimiento si el audio es largo.")
        if st.button("Enviar audio", key=f"enviar_audio_{entrevista['id']}_{respuestas}"):
            if grabacion is None and subido is None:
                st.warning("Graba o sube un audio primero.")
            else:
                try:
                    meta = (evidencias.procesar_audio_grabado(grabacion, r["saber_codigo"]) if grabacion is not None
                            else evidencias.procesar_archivo(subido, r["saber_codigo"]))
                except ValueError as e:
                    st.error(str(e))
                else:
                    if ejecutar(relevo.agregar_mensaje, entrevista["id"], nota or "(respondió con un audio)",
                                meta) is not None:
                        st.rerun()

    st.divider()
    if respuestas == 0:
        st.caption("Responde al menos una pregunta para poder generar el procedimiento.")
    else:
        st.caption(f"Llevas {respuestas} respuesta{'s' if respuestas != 1 else ''}. Cuando sientas que ya "
                   "contaste lo importante, termina el café.")
        if st.button("✅ Terminar café y generar procedimiento", type="primary", key="terminar_cafe"):
            with st.spinner("Escribiendo tu procedimiento…"):
                proc = ejecutar(relevo.terminar_entrevista, entrevista["id"])
            if proc:
                auth.avisar("¡Gracias por el café! Ya está el borrador de tu procedimiento: revísalo y apruébalo.")
                st.rerun()
    st.stop()

# ---------------------------------------------------------------------------
# Paso 2: revisar, corregir y aprobar el procedimiento
# ---------------------------------------------------------------------------
proc = repositorio.ultimo_procedimiento(conn, relevo_id)
if proc is None:
    st.info("Este relevo todavía no tiene procedimiento.")
    st.stop()

st.subheader(f"📄 Tu procedimiento · versión {proc['version']}")
st.caption(f"Estado: **{config.ESTADOS_PROCEDIMIENTO[proc['estado']]}** · Autor: {proc['autor_nombre']}")

if proc["estado"] == "borrador":
    vista, corregir = st.tabs(["👀 Leer", "✏️ Corregir"])
    with vista:
        st.markdown(proc["contenido_md"])
    with corregir:
        st.caption("Cada corrección se guarda como una versión nueva; la anterior queda guardada tal cual.")
        nuevo = st.text_area("Procedimiento (puedes usar listas con 1. 2. 3.)", value=proc["contenido_md"],
                             height=360, key=f"editar_proc_{proc['id']}")
        if st.button("Guardar versión nueva", key=f"guardar_proc_{proc['id']}"):
            nuevo_id = ejecutar(relevo.editar_procedimiento, proc["id"], nuevo)
            if nuevo_id and nuevo_id != proc["id"]:
                auth.avisar(f"Guardaste la versión {proc['version'] + 1} de tu procedimiento.")
                st.rerun()
            elif nuevo_id:
                st.info("No hubo cambios.")
    st.divider()
    st.markdown("Si el procedimiento dice bien cómo lo haces, apruébalo. Después un responsable lo validará.")
    if st.button("✅ Apruebo este procedimiento", type="primary", key=f"aprobar_proc_{proc['id']}"):
        if ejecutar(relevo.aprobar_procedimiento, proc["id"]):
            auth.avisar("¡Listo! Tu procedimiento quedó con tu nombre y su huella digital. "
                        "Ahora lo revisará un responsable.")
            st.rerun()
else:
    if proc["estado"] == "aprobado_autor":
        st.info("⏳ Lo aprobaste. Ahora un responsable lo está revisando en «Validar».")
    else:
        st.success(f"✅ Validado. {r['aprendiz_nombre']} ya puede estudiarlo y preguntarle al Asistente.")
    st.markdown(proc["contenido_md"])

versiones = repositorio.listar_procedimientos(conn, relevo_id=relevo_id)
if len(versiones) > 1:
    with st.expander(f"Versiones anteriores ({len(versiones) - 1})"):
        for v in versiones[1:]:
            st.caption(f"Versión {v['version']} · {calculos.formato_fecha(v['creado_en'])}")
            st.markdown(v["contenido_md"])
