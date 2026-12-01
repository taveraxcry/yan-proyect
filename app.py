"""Relevo (antes SIGCI): punto de entrada.

Entrar → pacto (la primera vez) → Chat (pantalla única para todos). Los responsables tienen además el
Panel (Balance, Relevos, Procesos, Inventario y Reporte y configuración). La barra lateral solo muestra
el nombre, el Panel (si es responsable) y Salir.

Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

import streamlit as st  # noqa: E402

from core import auth, config, conversacion, repositorio  # noqa: E402

st.set_page_config(page_title=config.NOMBRE_APP, page_icon="🤝", layout="wide")


def etiqueta_piloto() -> None:
    conn = auth.conexion()
    if repositorio.es_piloto(conn):
        nombre = (repositorio.obtener_empresa(conn) or {}).get("nombre", "La empresa")
        st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}** · {nombre} es una empresa de ejemplo.")


# ---------------------------------------------------------------------------
# Entrar
# ---------------------------------------------------------------------------

def pagina_entrar() -> None:
    """Elegir el nombre y escribir el PIN de 4 dígitos (con bloqueo tras 5 errores)."""
    conn = auth.conexion()
    _, centro, _ = st.columns([1, 2, 1])
    with centro:
        st.title(f"🤝 {config.NOMBRE_APP}")
        st.markdown(f"#### {config.LEMA}")
        etiqueta_piloto()

        personas = repositorio.listar_personas(conn)
        if not personas:
            st.info("Todavía no hay personas registradas. Pide al responsable que configure el equipo.")
            return
        nombres = {p["id"]: f"{p['nombre']} · {p['cargo'] or 'sin cargo'}" for p in personas}

        with st.form("entrar"):
            persona_id = st.selectbox("¿Quién eres?", list(nombres), format_func=nombres.get,
                                      key="entrar_persona")
            pin = st.text_input("Tu PIN (4 números)", type="password", max_chars=4, key="entrar_pin",
                                help="Es la clave de 4 números que te dio el responsable.")
            enviado = st.form_submit_button("Entrar", type="primary", width="stretch")

        if enviado:
            espera = auth.segundos_bloqueo(persona_id)
            if espera:
                st.error(f"🔒 Demasiados intentos fallidos. Espera {espera} segundos antes de intentar de nuevo.")
            elif not auth.pin_valido(pin or ""):
                st.warning("El PIN debe tener exactamente 4 números.")
            else:
                encontrada = repositorio.autenticar(conn, persona_id, pin)
                if encontrada:
                    auth.limpiar_fallos(persona_id)
                    auth.iniciar_sesion(encontrada)
                    conversacion.al_entrar(conn, encontrada["id"])
                    st.session_state.pop("chat_abierto", None)
                    st.rerun()
                quedan = auth.registrar_fallo(persona_id)
                if quedan:
                    st.error(f"El PIN no coincide. Te quedan {quedan} intento{'s' if quedan != 1 else ''}.")
                else:
                    st.error(f"🔒 Fallaste {config.MAX_INTENTOS_PIN} veces seguidas. Por seguridad, "
                             f"espera {config.BLOQUEO_SEGUNDOS} segundos antes de intentar de nuevo.")
        if repositorio.es_piloto(conn):
            st.caption(f"Para probar: todas las personas del ejemplo usan el PIN {config.PIN_PILOTO}.")


# ---------------------------------------------------------------------------
# Pacto (Ley 1581 de 2012)
# ---------------------------------------------------------------------------

def pagina_pacto() -> None:
    """La primera vez que alguien entra, debe aceptar el pacto para continuar."""
    conn = auth.conexion()
    _, centro, _ = st.columns([1, 2, 1])
    with centro:
        st.title(f"🤝 Bienvenido a {config.NOMBRE_APP}, {st.session_state['nombre']}")
        st.markdown(f"#### {config.LEMA}")
        st.info(f"**Nuestro pacto**\n\n{config.TEXTO_PACTO}", icon="🤝")
        st.caption("Tratamos tus datos según la Ley 1581 de 2012 (protección de datos personales). "
                   "Puedes pedir al responsable consultar, corregir o retirar tu autorización.")
        acepta = st.checkbox("Leí el pacto y lo acepto", key="acepta_pacto")
        c1, c2 = st.columns(2)
        if c1.button("Aceptar y continuar", type="primary", disabled=not acepta, width="stretch", key="btn_pacto"):
            repositorio.aceptar_pacto(conn, st.session_state["persona_id"])
            auth.avisar("¡Gracias! Ya puedes empezar.")
            st.rerun()
        if c2.button("Salir", width="stretch", key="pacto_salir"):
            auth.cerrar_sesion()
            st.rerun()


# ---------------------------------------------------------------------------
# Menú: Chat para todos y Panel para responsables
# ---------------------------------------------------------------------------
CHAT = RAIZ / "pages" / "0_Chat.py"
PANEL = RAIZ / "pages" / "0_Panel.py"


def _acortar_tema(texto: str, maximo: int = 28) -> str:
    limpio = (texto or "").split("(")[0].strip() or (texto or "").strip()
    return limpio if len(limpio) <= maximo else limpio[: maximo - 1].rstrip() + "…"


def menu() -> list:
    """Chat (para todos) y Panel (solo responsables), con perfil, aporte proactivo y directorio de expertos."""
    conn = auth.conexion()
    yo = st.session_state["persona_id"]
    persona = repositorio.obtener_persona(conn, yo) or {}
    responsable = auth.es_responsable()
    chat = st.Page(str(CHAT), title="Chat", icon="💬", default=True)
    panel = st.Page(str(PANEL), title="Panel", icon="📊") if responsable else None

    cargo = (persona.get("cargo") or "").strip()
    area = (persona.get("area") or "").strip()
    if cargo and area and cargo.lower() != area.lower():
        subtitulo = f"{cargo} · {area}"
    else:
        subtitulo = cargo or area or "Equipo"

    creditos = repositorio.creditos_autoria(conn, yo)
    total_creditos = creditos["total"]
    if total_creditos == 1:
        badge_autoria = "🏅 1 saber a tu nombre"
    elif total_creditos > 1:
        badge_autoria = f"🏅 {total_creditos} saberes a tu nombre"
    else:
        badge_autoria = "✨ Aún sin saberes documentados"

    enfocado_id = conversacion.experto_enfocado(conn, yo)
    st.session_state["experto_enfocado_id"] = enfocado_id
    directorio = repositorio.directorio_expertos(conn, excluir_persona_id=yo)

    with st.sidebar:
        st.markdown(f"### 🤝 {config.NOMBRE_APP}")

        # 1. Perfil del usuario actual
        st.markdown(f"**{persona.get('nombre') or st.session_state['nombre']}**")
        st.caption(f"{subtitulo}\n\n{badge_autoria}")

        # 2. Botón de captura proactiva
        if st.button("💡 Compartir algo que sé", width="stretch", key="btn_compartir_saber"):
            conversacion.iniciar_aporte_libre(conn, yo)
            st.session_state["experto_enfocado_id"] = None
            st.session_state["chat_abierto"] = yo
            st.switch_page(chat)

        st.divider()

        # 3. Directorio de expertos ("¿A quién quieres consultar?")
        st.markdown("**¿A quién quieres consultar?**")
        tipo_gen = "primary" if enfocado_id is None else "secondary"
        if st.button("💬 Chat general", width="stretch", type=tipo_gen, key="dir_general"):
            if enfocado_id is not None:
                conversacion.limpiar_experto(conn, yo)
            st.session_state["experto_enfocado_id"] = None
            st.session_state["chat_abierto"] = yo
            st.switch_page(chat)

        for exp in directorio:
            cargo_exp = exp["cargo"] or exp["area"] or "Equipo"
            tema_exp = _acortar_tema(exp["tema_principal"]) if exp["tema_principal"] else ""
            etiqueta = f"👤 {exp['nombre']} · {cargo_exp}"
            if tema_exp:
                etiqueta += f"\n{tema_exp}"
            tipo_btn = "primary" if enfocado_id == exp["id"] else "secondary"
            if st.button(etiqueta, width="stretch", type=tipo_btn, key=f"dir_exp_{exp['id']}"):
                # Nunca cambia la sesión ni el usuario logueado; solo enfoca al experto en el chat.
                conversacion.enfocar_experto(conn, yo, exp["id"])
                st.session_state["experto_enfocado_id"] = exp["id"]
                st.session_state["chat_abierto"] = yo
                st.switch_page(chat)

        st.divider()

        # 4. Acciones de sistema (al final)
        if panel is not None:
            if st.button("📊 Panel", width="stretch", key="ir_panel"):
                st.switch_page(panel)
        if st.button("Salir", icon="🚪", width="stretch", key="salir"):
            auth.cerrar_sesion()
            st.session_state.pop("chat_abierto", None)
            st.session_state.pop("experto_enfocado_id", None)
            st.rerun()
    return [p for p in (chat, panel) if p is not None]


def acepto_pacto() -> bool:
    persona = repositorio.obtener_persona(auth.conexion(), st.session_state["persona_id"])
    return bool(persona and persona.get("acepta_pacto"))


try:
    # Garantiza que data/sigci.db exista y tenga el escenario demo cargado (p. ej. al desplegar en Streamlit Cloud)
    auth.conexion()
    if not auth.hay_sesion():
        st.navigation([st.Page(pagina_entrar, title="Entrar", icon="🔑", url_path="entrar")],
                      position="hidden").run()
    elif not acepto_pacto():
        st.navigation([st.Page(pagina_pacto, title="Pacto", icon="🤝", url_path="pacto")],
                      position="hidden").run()
    else:
        st.navigation(menu(), position="hidden").run()
except Exception as exc:  # noqa: BLE001 — ninguna traza técnica llega a la pantalla
    auth.mostrar_error_inesperado(exc)
