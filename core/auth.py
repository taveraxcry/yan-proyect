"""PIN de 4 dígitos guardado con hash (PBKDF2-SHA256 con sal)."""
from __future__ import annotations

import hashlib
import hmac
import secrets

_ITERACIONES = 100_000


def pin_valido(pin: str) -> bool:
    return isinstance(pin, str) and len(pin) == 4 and pin.isdigit()


def hash_pin(pin: str) -> str:
    if not pin_valido(pin):
        raise ValueError("El PIN debe tener exactamente 4 dígitos.")
    sal = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(sal), _ITERACIONES)
    return f"pbkdf2${sal}${dk.hex()}"


def verificar_pin(pin: str, pin_hash: str) -> bool:
    try:
        _, sal, esperado = pin_hash.split("$")
    except (ValueError, AttributeError):
        return False
    dk = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), bytes.fromhex(sal), _ITERACIONES)
    return hmac.compare_digest(dk.hex(), esperado)


# ---------------------------------------------------------------------------
# Sesión en Streamlit: st.session_state["persona_id"], ["nombre"], ["rol"]
# ---------------------------------------------------------------------------
CLAVES_SESION = ("persona_id", "nombre", "rol")


def iniciar_sesion(persona: dict) -> None:
    import streamlit as st

    st.session_state["persona_id"] = persona["id"]
    st.session_state["nombre"] = persona["nombre"]
    st.session_state["rol"] = persona["rol"]


def cerrar_sesion() -> None:
    import streamlit as st

    for clave in CLAVES_SESION:
        st.session_state.pop(clave, None)


def hay_sesion() -> bool:
    import streamlit as st

    return st.session_state.get("persona_id") is not None


def es_responsable() -> bool:
    import streamlit as st

    return st.session_state.get("rol") == "responsable"


def requerir_sesion(rol: str | None = None) -> None:
    """Detiene la página si nadie ha entrado, o si el rol no corresponde."""
    import streamlit as st

    if not hay_sesion():
        st.warning("Primero entra con tu nombre y tu PIN (página principal).")
        st.stop()
    if rol and st.session_state.get("rol") != rol:
        st.error("Esta sección es solo para el responsable.")
        st.stop()


def conexion():
    """Conexión compartida (cacheada) a la base; carga el piloto si la base está vacía."""
    import streamlit as st

    @st.cache_resource
    def _abrir():
        from core import db
        from seed.piloto_cafe import cargar_piloto

        conn = db.conectar()
        cargar_piloto(conn)
        return conn

    return _abrir()
