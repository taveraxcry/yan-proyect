"""Relevo (antes SIGCI): punto de entrada.

Entrar → pacto (la primera vez) → inicio según el rol: el responsable va al Balance y el
colaborador a «Mis relevos». El menú se arma con st.navigation según el rol.

Ejecutar:  streamlit run app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))

import streamlit as st  # noqa: E402

from core import auth, config, relevo, repositorio  # noqa: E402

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
# Balance (responsable)
# ---------------------------------------------------------------------------

def pagina_balance() -> None:
    """Balance del conocimiento (lo dibuja ui/balance.py)."""
    auth.requerir_sesion("responsable")
    from ui.balance import mostrar_balance

    st.title("📊 Balance")
    auth.mostrar_aviso()
    mostrar_balance(auth.conexion())


# ---------------------------------------------------------------------------
# Menú
# ---------------------------------------------------------------------------

def pagina_si_existe(archivo: str, titulo: str, icono: str, **kwargs):
    """st.Page para un archivo de pages/, o None si aún no existe."""
    ruta = RAIZ / "pages" / archivo
    return st.Page(str(ruta), title=titulo, icon=icono, **kwargs) if ruta.exists() else None


def barra_lateral(conn, responsable: bool, por_validar: dict) -> None:
    with st.sidebar:
        st.markdown(f"### 🤝 {config.NOMBRE_APP}")
        st.markdown(f"**{st.session_state['nombre']}**")
        st.caption("Responsable" if responsable else "Colaborador")
        if responsable:
            if por_validar["total"]:
                partes = []
                for clave, singular, plural in (("aportes", "aporte", "aportes"),
                                                ("procedimientos", "procedimiento", "procedimientos"),
                                                ("evidencias", "evidencia de acciones", "evidencias de acciones")):
                    n = por_validar.get(clave, 0)
                    if n:
                        partes.append(f"**{n}** {singular if n == 1 else plural}")
                st.warning(f"📥 {' y '.join(partes)} por validar")
            else:
                st.success("📥 Nada pendiente por validar")
        ia = relevo.estado_ia()
        st.caption("🧠 IA conectada" if ia.get("modo") == "ia" else "🧠 IA en modo sin internet (guion local)")
        if repositorio.es_piloto(conn):
            st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")
        if st.button("Salir", icon="🚪", width="stretch", key="salir"):
            auth.cerrar_sesion()
            st.rerun()


def menu() -> list:
    """Páginas visibles según el rol de quien entró."""
    conn = auth.conexion()
    responsable = auth.es_responsable()
    por_validar = repositorio.contar_por_validar(conn)
    pendientes = por_validar["total"]
    barra_lateral(conn, responsable, por_validar)

    comunes = [
        pagina_si_existe("1_Mis_relevos.py", "Mis relevos", "🤝", default=not responsable),
        pagina_si_existe("2_Cafe.py", "Café", "☕"),
        pagina_si_existe("3_Asistente.py", "Asistente", "💬"),
        pagina_si_existe("4_Simulacro.py", "Simulacro", "🎯"),
        pagina_si_existe("5_Inventario.py", "Inventario", "📚"),
    ]
    if responsable:
        # La primera vez (sin procesos), el responsable entra al asistente «Configurar empresa».
        primera_vez = repositorio.contar_procesos(conn) == 0 and (RAIZ / "pages" / "11_Configurar_empresa.py").exists()
        paginas = [
            st.Page(pagina_balance, title="Balance", icon="📊", url_path="balance", default=not primera_vez),
            *comunes,
            pagina_si_existe("6_Validar.py", f"Validar ({pendientes})" if pendientes else "Validar", "✅"),
            pagina_si_existe("7_Relevos.py", "Relevos", "🔁"),
            pagina_si_existe("10_Procesos.py", "Procesos", "🗺️"),
            pagina_si_existe("8_Reporte_y_configuracion.py", "Reporte y configuración", "📄"),
            pagina_si_existe("11_Configurar_empresa.py", "Configurar empresa", "⚙️", default=primera_vez),
            pagina_si_existe("9_Ayuda.py", "Ayuda", "❓"),
        ]
    else:
        paginas = [*comunes, pagina_si_existe("9_Ayuda.py", "Ayuda", "❓")]
    return [p for p in paginas if p is not None]


def acepto_pacto() -> bool:
    persona = repositorio.obtener_persona(auth.conexion(), st.session_state["persona_id"])
    return bool(persona and persona.get("acepta_pacto"))


try:
    if not auth.hay_sesion():
        st.navigation([st.Page(pagina_entrar, title="Entrar", icon="🔑", url_path="entrar")],
                      position="hidden").run()
    elif not acepto_pacto():
        st.navigation([st.Page(pagina_pacto, title="Pacto", icon="🤝", url_path="pacto")],
                      position="hidden").run()
    else:
        st.navigation(menu()).run()
except Exception as exc:  # noqa: BLE001 — ninguna traza técnica llega a la pantalla
    auth.mostrar_error_inesperado(exc)
