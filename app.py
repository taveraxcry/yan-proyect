"""Relevo: Chat de Especialistas en Negocios Internacionales + Panel de Gerencia.

Entrada directa al chat sin pantalla bloqueante de PIN: barra lateral tipo WhatsApp corporativo
con los 6 especialistas de Exportadora Andina S.A.S., captura proactiva de procesos y acceso
al Panel de Gerencia (Balance, Relevos, Procesos, Inventario y Reporte PDF).

Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

import streamlit as st  # noqa: E402

try:
    from core import auth, config, especialistas, relevo, repositorio  # noqa: E402
except Exception:  # noqa: BLE001 — si un módulo no carga en el servidor, se avisa y el detalle queda en el log
    import logging
    import traceback

    logging.getLogger("sigci").error("La app no pudo cargar sus módulos:\n%s", traceback.format_exc())
    st.error("😕 La aplicación no pudo iniciar. El detalle quedó en el registro del servidor (Manage app → logs).")
    st.stop()

st.set_page_config(
    page_title=f"{config.NOMBRE_APP} · Negocios Internacionales",
    page_icon="🌐",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Ingeniería de color B2B (Regla 60-30-10, WCAG AA/AAA)
# ---------------------------------------------------------------------------
_CSS_EJECUTIVO = """
<style>
:root {
    --relevo-bg: #FFFFFF;
    --relevo-sidebar: #F8FAFC;
    --relevo-surface: #F1F5F9;
    --relevo-border: #E2E8F0;
    --relevo-text: #0F172A;
    --relevo-subtext: #475569;
    --relevo-navy: #1E3A8A;
    --relevo-sapphire: #2563EB;
    --relevo-emerald: #059669;
}

/* Lienzo limpio 60 % dominante */
.stApp {
    background-color: var(--relevo-bg);
    color: var(--relevo-text);
}

/* Barra lateral 30 % pizarra frío */
[data-testid="stSidebar"] {
    background-color: var(--relevo-sidebar);
    border-right: 1px solid var(--relevo-border);
}

/* Contactos y botones en barra lateral: alineados a la izquierda, sobrios */
[data-testid="stSidebar"] button {
    text-align: left !important;
    justify-content: flex-start !important;
    border-radius: 10px !important;
    transition: background-color 0.15s ease, border-color 0.15s ease;
}

[data-testid="stSidebar"] button[kind="secondary"] {
    background-color: #FFFFFF !important;
    color: var(--relevo-text) !important;
    border: 1px solid var(--relevo-border) !important;
}

[data-testid="stSidebar"] button[kind="secondary"]:hover {
    background-color: var(--relevo-surface) !important;
    border-color: #CBD5E1 !important;
}

[data-testid="stSidebar"] button[kind="primary"] {
    background-color: var(--relevo-navy) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--relevo-navy) !important;
}

/* Chips compactos del chat */
.stMain button[kind="secondary"] {
    background-color: var(--relevo-surface) !important;
    color: var(--relevo-text) !important;
    border: 1px solid var(--relevo-border) !important;
    border-radius: 999px !important;
    font-size: 0.88rem !important;
}

.stMain button[kind="secondary"]:hover {
    background-color: #E2E8F0 !important;
    border-color: var(--relevo-sapphire) !important;
    color: var(--relevo-navy) !important;
}

.stMain button[kind="primary"] {
    background-color: var(--relevo-navy) !important;
    color: #FFFFFF !important;
    border: 1px solid var(--relevo-navy) !important;
    border-radius: 8px !important;
}

/* Cabecera ejecutiva del especialista activo */
.relevo-header {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 14px 18px;
    margin-bottom: 16px;
    background-color: var(--relevo-sidebar);
    border: 1px solid var(--relevo-border);
    border-left: 4px solid var(--relevo-navy);
    border-radius: 12px;
}

.relevo-avatar {
    font-size: 1.9rem;
    line-height: 1;
    width: 46px;
    height: 46px;
    display: flex;
    align-items: center;
    justify-content: center;
    background-color: #FFFFFF;
    border: 1px solid var(--relevo-border);
    border-radius: 50%;
}

.relevo-nombre {
    font-size: 1.08rem;
    font-weight: 700;
    color: var(--relevo-text);
    margin: 0;
}

.relevo-cargo {
    font-size: 0.86rem;
    color: var(--relevo-subtext);
    margin: 2px 0 0 0;
}

.relevo-status {
    font-size: 0.80rem;
    font-weight: 600;
    color: var(--relevo-emerald);
    margin-top: 3px;
}

.relevo-brand-title {
    font-size: 1.35rem;
    font-weight: 800;
    color: var(--relevo-navy);
    letter-spacing: -0.02em;
    margin: 0;
}

.relevo-brand-sub {
    font-size: 0.82rem;
    color: var(--relevo-subtext);
    margin: 2px 0 12px 0;
}
</style>
"""

CHAT = RAIZ / "pages" / "0_Chat.py"
PANEL = RAIZ / "pages" / "0_Panel.py"
MAPA = RAIZ / "pages" / "12_Mapa_conocimiento.py"
PENDIENTES = RAIZ / "pages" / "13_Pendientes.py"
CEREBRO = RAIZ / "pages" / "14_Cerebro.py"

# Acento sobrio (ámbar #D97706) del botón 🔔 Pendientes cuando hay algo por revisar.
_CSS_PENDIENTES_ACTIVO = """
<style>
[data-testid="stSidebar"] .st-key-btn_pendientes button {
    background-color: #FFFBEB !important;
    color: #92400E !important;
    border: 1px solid #D97706 !important;
    border-left: 4px solid #D97706 !important;
    font-weight: 700 !important;
}
[data-testid="stSidebar"] .st-key-btn_pendientes button:hover {
    background-color: #FEF3C7 !important;
}
</style>
"""


def _inicializar_sesion_directa(conn) -> list[dict]:
    """Garantiza sesión activa directa sin pantalla de PIN y devuelve los 6 especialistas."""
    lista_esp = especialistas.listar_especialistas(conn)
    # Una sesión abierta antes de recrear la base apunta a personas que ya no existen: se descarta.
    ids_vigentes = {p["id"] for p in repositorio.listar_personas(conn)}
    if st.session_state.get("persona_id") not in ids_vigentes:
        auth.cerrar_sesion()
    if st.session_state.get("usuario_chat_id") not in ids_vigentes:
        st.session_state.pop("usuario_chat_id", None)
    if not auth.hay_sesion():
        usuario_default = lista_esp[0] if lista_esp else (repositorio.listar_personas(conn) or [None])[0]
        if usuario_default is not None:
            auth.iniciar_sesion(usuario_default)
            st.session_state["usuario_chat_id"] = usuario_default["id"]
    if "usuario_chat_id" not in st.session_state and auth.hay_sesion():
        st.session_state["usuario_chat_id"] = st.session_state["persona_id"]
    if lista_esp and st.session_state.get("contacto_activo_id") not in {e["id"] for e in lista_esp}:
        st.session_state["contacto_activo_id"] = lista_esp[0]["id"]
    # El selector «Entrar como» refleja siempre a la persona de la sesión (se fija antes de dibujarlo)
    if st.session_state.get("persona_activa_id") != st.session_state.get("persona_id"):
        st.session_state["persona_activa_id"] = st.session_state.get("persona_id")
    return lista_esp


def _entrar_como(conn) -> None:
    """Callback de «Entrar como»: cambia la persona que usa la app (y su chat, sus pendientes y sus permisos)."""
    persona = repositorio.obtener_persona(conn, st.session_state.get("persona_activa_id"))
    if persona is not None:
        auth.iniciar_sesion(persona)
        st.session_state["usuario_chat_id"] = persona["id"]


def _elegir_contacto(contacto_id: int) -> None:
    """Callback: fija el especialista activo antes de recargar (sobrevive a st.switch_page)."""
    st.session_state["contacto_activo_id"] = contacto_id
    st.session_state["modo_documentar"] = False


def _modo_documentar(activo: bool) -> None:
    """Callback: entra o sale del modo «Documentar un proceso»."""
    st.session_state["modo_documentar"] = activo


def _abrir_panel(conn) -> None:
    """Callback: el Panel de Gerencia se abre con la sesión del responsable."""
    resp = especialistas.obtener_responsable_panel(conn)
    if resp is not None:
        auth.iniciar_sesion(resp)
        st.session_state["usuario_chat_id"] = resp["id"]
        st.session_state["persona_activa_id"] = resp["id"]
    st.session_state["modo_documentar"] = False


def menu(conn) -> list:
    """Barra lateral tipo WhatsApp corporativo con los 6 especialistas, Documentar, Mapa y Panel."""
    lista_esp = _inicializar_sesion_directa(conn)
    chat = st.Page(str(CHAT), title="Chat", icon="💬", default=True)
    mapa = st.Page(str(MAPA), title="Mapa de Conocimiento", icon="🕸️")
    panel = st.Page(str(PANEL), title="Panel de Gerencia", icon="📊")
    pendientes = st.Page(str(PENDIENTES), title="Pendientes", icon="🔔")
    cerebro_pag = st.Page(str(CEREBRO), title="Cerebro", icon="🧠")
    # Contador de la persona actual: lo que le toca según su rol y su área
    total_pendientes = relevo.contar_bandeja(conn, st.session_state.get("persona_id"))["total"]
    personas = {p["id"]: p for p in repositorio.listar_personas(conn)}

    contacto_activo_id = st.session_state.get("contacto_activo_id")
    en_documentar = bool(st.session_state.get("modo_documentar"))

    with st.sidebar:
        st.markdown(
            f'<div class="relevo-brand-title">🌐 {config.NOMBRE_APP}</div>'
            '<div class="relevo-brand-sub">Especialistas en Negocios Internacionales</div>',
            unsafe_allow_html=True,
        )

        # Quién está usando la app (define qué le toca validar y confirmar)
        st.selectbox(
            "👤 Entrar como", list(personas), key="persona_activa_id",
            format_func=lambda pid: f"{personas[pid]['nombre']} · {personas[pid].get('cargo') or personas[pid]['rol']}",
            on_change=_entrar_como, args=(conn,),
        )

        # 🔔 Pendientes: siempre visible, con el contador real (cuarentena + preguntas sin respaldo)
        if total_pendientes > 0:
            st.markdown(_CSS_PENDIENTES_ACTIVO, unsafe_allow_html=True)
        if st.button(f"🔔 Pendientes ({total_pendientes})", width="stretch", key="btn_pendientes",
                     help="Respuestas por validar, procesos en cuarentena y preguntas sin respaldo que te tocan",
                     on_click=_modo_documentar, args=(False,)):
            st.switch_page(pendientes)

        # Lista de especialistas (contactos)
        for esp in lista_esp:
            es_activo = (not en_documentar) and (contacto_activo_id == esp["id"])
            etiqueta = f"{esp['avatar']} **{esp['nombre']}** · 🟢\n{esp['etiqueta_corta']}"
            if st.button(
                etiqueta,
                width="stretch",
                type="primary" if es_activo else "secondary",
                key=f"contacto_{esp['id']}",
                on_click=_elegir_contacto,
                args=(esp["id"],),
            ):
                st.switch_page(chat)

        st.divider()

        # Botones discretos al pie de la barra lateral
        if st.button(
            "✨ Documentar un proceso",
            width="stretch",
            type="primary" if en_documentar else "secondary",
            key="btn_documentar_proceso",
            on_click=_modo_documentar,
            args=(True,),
        ):
            st.switch_page(chat)

        if st.button("🧠 Cerebro", width="stretch", key="ir_cerebro", on_click=_modo_documentar, args=(False,)):
            st.switch_page(cerebro_pag)

        if st.button("🕸️ Mapa de Conocimiento", width="stretch", key="ir_mapa",
                     on_click=_modo_documentar, args=(False,)):
            st.switch_page(mapa)

        if st.button("📊 Panel de Gerencia", width="stretch", key="ir_panel",
                     on_click=_abrir_panel, args=(conn,)):
            st.switch_page(panel)

    return [chat, mapa, panel, pendientes, cerebro_pag]


try:
    st.markdown(_CSS_EJECUTIVO, unsafe_allow_html=True)
    # Garantiza que data/sigci.db exista, esté migrada y tenga la demo vigente (Exportadora Andina): una base
    # vieja de Café Altura que quedó en el servidor se recrea sola (ver auth.preparar_base).
    conexion = auth.conexion()
    st.navigation(menu(conexion), position="hidden").run()
except Exception as exc:  # noqa: BLE001 — ninguna traza técnica llega a la pantalla
    auth.mostrar_error_inesperado(exc)
