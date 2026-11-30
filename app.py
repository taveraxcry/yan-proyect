"""SIGCI: punto de entrada. Pantalla Entrar, Balance del responsable y menú según el rol.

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


# ---------------------------------------------------------------------------
# Entrar
# ---------------------------------------------------------------------------

def pagina_entrar() -> None:
    """Elegir el nombre y escribir el PIN de 4 dígitos (con bloqueo tras 5 errores)."""
    conn = auth.conexion()
    _, centro, _ = st.columns([1, 2, 1])
    with centro:
        st.title("☕ SIGCI")
        st.markdown("#### Lo que sabemos hacer, guardado y cuidado")
        if repositorio.es_piloto(conn):
            st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}** · {config.EMPRESA_PILOTO} es una empresa de ejemplo.")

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
# Balance (responsable)
# ---------------------------------------------------------------------------

def pagina_balance() -> None:
    """Balance del conocimiento (lo dibuja ui/balance.py)."""
    auth.requerir_sesion("responsable")
    from ui.balance import mostrar_balance

    st.title("📊 Balance")
    mostrar_balance(auth.conexion())


# ---------------------------------------------------------------------------
# Menú
# ---------------------------------------------------------------------------

def pagina_si_existe(archivo: str, titulo: str, icono: str, **kwargs):
    """st.Page para un archivo de pages/, o None si aún no existe."""
    ruta = RAIZ / "pages" / archivo
    return st.Page(str(ruta), title=titulo, icon=icono, **kwargs) if ruta.exists() else None


def menu() -> list:
    """Páginas visibles según el rol de quien entró."""
    conn = auth.conexion()
    responsable = auth.es_responsable()
    por_validar = repositorio.contar_por_validar(conn)
    pendientes = por_validar["total"]

    with st.sidebar:
        st.markdown(f"**{st.session_state['nombre']}**")
        st.caption("Responsable" if responsable else "Colaborador")
        if responsable:
            if pendientes:
                partes = []
                if por_validar["aportes"]:
                    n = por_validar["aportes"]
                    partes.append(f"**{n}** aporte{'s' if n != 1 else ''}")
                if por_validar["evidencias"]:
                    n = por_validar["evidencias"]
                    partes.append(f"**{n}** evidencia{'s' if n != 1 else ''} de acciones")
                st.warning(f"📥 {' y '.join(partes)} por validar")
            else:
                st.success("📥 Nada pendiente por validar")
        if repositorio.es_piloto(conn):
            st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")
        if st.button("Salir", icon="🚪", width="stretch", key="salir"):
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
            pagina_si_existe("6_Ayuda.py", "Ayuda", "❓"),
        ]
    else:
        paginas = [
            pagina_si_existe("1_Aportar.py", "Aportar", "✍️", default=True),
            pagina_si_existe("2_Inventario.py", "Inventario", "📚"),
            pagina_si_existe("6_Ayuda.py", "Ayuda", "❓"),
        ]
    return [p for p in paginas if p is not None]


try:
    if not auth.hay_sesion():
        st.navigation([st.Page(pagina_entrar, title="Entrar", icon="🔑", url_path="entrar")],
                      position="hidden").run()
    else:
        st.navigation(menu()).run()
except Exception as exc:  # noqa: BLE001 — ninguna traza técnica llega a la pantalla
    auth.mostrar_error_inesperado(exc)
