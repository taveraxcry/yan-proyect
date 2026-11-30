"""SIGCI — punto de entrada: Entrar + Balance, y menú según el rol.

Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

import streamlit as st  # noqa: E402

from core import auth, config, repositorio  # noqa: E402

st.set_page_config(page_title="SIGCI", page_icon="☕", layout="wide")

conn = auth.conexion()


def etiqueta_piloto() -> None:
    if repositorio.es_piloto(conn):
        st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}** · {config.EMPRESA_PILOTO} es una empresa de ejemplo.")


# ---------------------------------------------------------------------------
# Entrar
# ---------------------------------------------------------------------------

def pagina_entrar() -> None:
    _, centro, _ = st.columns([1, 2, 1])
    with centro:
        st.title("☕ SIGCI")
        st.markdown("#### Lo que sabemos hacer, guardado y cuidado")
        etiqueta_piloto()
        personas = repositorio.listar_personas(conn)
        if not personas:
            st.info("Todavía no hay personas registradas.")
            return
        with st.form("entrar"):
            persona = st.selectbox(
                "¿Quién eres?", personas,
                format_func=lambda p: f"{p['nombre']} — {p['cargo'] or ''}",
            )
            pin = st.text_input("Tu PIN (4 números)", type="password", max_chars=4)
            if st.form_submit_button("Entrar", type="primary", width="stretch"):
                encontrada = repositorio.autenticar(conn, persona["id"], pin)
                if encontrada:
                    auth.iniciar_sesion(encontrada)
                    st.rerun()
                else:
                    st.error("El PIN no coincide. Intenta de nuevo.")
        if repositorio.es_piloto(conn):
            st.caption(f"Para probar: todas las personas del ejemplo usan el PIN {config.PIN_PILOTO}.")


# ---------------------------------------------------------------------------
# Balance (responsable)
# ---------------------------------------------------------------------------

def pagina_balance() -> None:
    auth.requerir_sesion("responsable")
    from ui.balance import mostrar_balance

    st.title("📊 Balance")
    mostrar_balance(conn)


# ---------------------------------------------------------------------------
# Menú
# ---------------------------------------------------------------------------

def pagina_si_existe(archivo: str, titulo: str, icono: str, **kwargs):
    ruta = RAIZ / "pages" / archivo
    return st.Page(str(ruta), title=titulo, icon=icono, **kwargs) if ruta.exists() else None


if not auth.hay_sesion():
    st.navigation([st.Page(pagina_entrar, title="Entrar", icon="🔑", url_path="entrar")],
                  position="hidden").run()
    st.stop()

responsable = auth.es_responsable()
pendientes = repositorio.contar_pendientes(conn)

with st.sidebar:
    st.markdown(f"**{st.session_state['nombre']}**")
    st.caption("Responsable" if responsable else "Colaborador")
    if responsable:
        if pendientes:
            st.warning(f"📥 **{pendientes}** aporte{'s' if pendientes != 1 else ''} por validar")
        else:
            st.success("📥 Nada pendiente por validar")
    if repositorio.es_piloto(conn):
        st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")
    if st.button("Salir", icon="🚪", width="stretch"):
        auth.cerrar_sesion()
        st.rerun()

if responsable:
    paginas = [
        st.Page(pagina_balance, title="Balance", icon="📊", url_path="balance", default=True),
        pagina_si_existe("1_Aportar.py", "Aportar", "✍️"),
        pagina_si_existe("2_Inventario.py", "Inventario", "📚"),
        pagina_si_existe("3_Validar.py", f"Validar ({pendientes})" if pendientes else "Validar", "✅"),
        pagina_si_existe("4_Acciones.py", "Acciones de mejora", "🛠️"),
        pagina_si_existe("5_Reporte_y_configuracion.py", "Reporte y configuración", "📄"),
    ]
else:
    paginas = [
        pagina_si_existe("1_Aportar.py", "Aportar", "✍️", default=True),
        pagina_si_existe("2_Inventario.py", "Inventario", "📚"),
    ]

st.navigation([p for p in paginas if p is not None]).run()
