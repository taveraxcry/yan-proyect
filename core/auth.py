"""PIN de 4 dígitos guardado con hash (PBKDF2-SHA256 con sal)."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
import time
from typing import TYPE_CHECKING, Any, Callable

from core import config

if TYPE_CHECKING:  # solo para los type hints
    import sqlite3

_ITERACIONES = 100_000


def pin_valido(pin: str) -> bool:
    """True si el PIN son exactamente 4 dígitos."""
    return isinstance(pin, str) and len(pin) == 4 and pin.isdigit()


def hash_pin(pin: str) -> str:
    """Hash PBKDF2-SHA256 con sal aleatoria, en formato 'pbkdf2$sal$hash'."""
    if not pin_valido(pin):
        raise ValueError("El PIN debe tener exactamente 4 dígitos.")
    sal = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(sal), _ITERACIONES)
    return f"pbkdf2${sal}${dk.hex()}"


def verificar_pin(pin: str, pin_hash: str) -> bool:
    """Compara un PIN con su hash en tiempo constante."""
    try:
        _, sal, esperado = pin_hash.split("$")
    except (ValueError, AttributeError):
        return False
    dk = hashlib.pbkdf2_hmac("sha256", str(pin).encode(), bytes.fromhex(sal), _ITERACIONES)
    return hmac.compare_digest(dk.hex(), esperado)


# ---------------------------------------------------------------------------
# Bloqueo tras PIN errados (en memoria del servidor, por persona)
# ---------------------------------------------------------------------------
_fallos: dict[int, list[float]] = {}   # persona_id -> [intentos fallidos seguidos, bloqueado_hasta]


def segundos_bloqueo(persona_id: int, ahora: Callable[[], float] = time.time) -> int:
    """Segundos que faltan para poder intentar de nuevo (0 si no está bloqueada)."""
    _, hasta = _fallos.get(persona_id, (0, 0.0))
    return max(0, int(hasta - ahora() + 0.999))


def registrar_fallo(persona_id: int, ahora: Callable[[], float] = time.time) -> int:
    """Suma un PIN errado. Al llegar a MAX_INTENTOS_PIN bloquea BLOQUEO_SEGUNDOS.

    Devuelve cuántos intentos quedan antes del bloqueo (0 si quedó bloqueada).
    """
    intentos, _ = _fallos.get(persona_id, (0, 0.0))
    intentos += 1
    if intentos >= config.MAX_INTENTOS_PIN:
        _fallos[persona_id] = [0, ahora() + config.BLOQUEO_SEGUNDOS]
        return 0
    _fallos[persona_id] = [intentos, 0.0]
    return config.MAX_INTENTOS_PIN - intentos


def limpiar_fallos(persona_id: int | None = None) -> None:
    """Borra el conteo de fallos de una persona (o de todas si persona_id es None)."""
    if persona_id is None:
        _fallos.clear()
    else:
        _fallos.pop(persona_id, None)


# ---------------------------------------------------------------------------
# Sesión en Streamlit: st.session_state["persona_id"], ["nombre"], ["rol"]
# ---------------------------------------------------------------------------
CLAVES_SESION = ("persona_id", "nombre", "rol")


def iniciar_sesion(persona: dict[str, Any]) -> None:
    """Guarda persona_id, nombre y rol en st.session_state."""
    import streamlit as st

    st.session_state["persona_id"] = persona["id"]
    st.session_state["nombre"] = persona["nombre"]
    st.session_state["rol"] = persona["rol"]


def cerrar_sesion() -> None:
    """Quita los datos de la persona de la sesión."""
    import streamlit as st

    for clave in CLAVES_SESION:
        st.session_state.pop(clave, None)


def hay_sesion() -> bool:
    """True si alguien ya entró."""
    import streamlit as st

    return st.session_state.get("persona_id") is not None


def es_responsable() -> bool:
    """True si quien entró tiene rol responsable."""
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


def _base_obsoleta(conn: "sqlite3.Connection") -> bool:
    """True si hay que regenerar la demo (solo cuando config.REGENERAR_DEMO_OBSOLETA está activo)."""
    if not config.REGENERAR_DEMO_OBSOLETA:
        return False
    from seed.escenario_demo import base_demo_obsoleta

    return base_demo_obsoleta(conn)


_CANDADO_BASE = threading.Lock()   # una sola sesión a la vez migra o regenera la base


def preparar_base(conn: "sqlite3.Connection") -> "sqlite3.Connection":
    """Deja la base lista para la app y devuelve la conexión a usar.

    - Migra el esquema si le falta algo (tablas o columnas de Relevo).
    - Si es una demo obsoleta (p. ej. la vieja de Café Altura, o sin los 18 procedimientos), la recrea EN SITIO
      (seed/escenario_demo.regenerar_base_demo copia la demo nueva encima, sin borrar el archivo).
    - Si está vacía (primera vez, o un servidor que arranca sin data/), carga el escenario demo.
    Usa un candado: si dos sesiones llegan a la vez, la segunda espera y ya encuentra la base lista.
    """
    import logging

    from core import db, repositorio
    from seed.escenario_demo import cargar_escenario, regenerar_base_demo

    with _CANDADO_BASE:
        if not db.conexion_abierta(conn):
            conn = db.conectar()
        if not db.esquema_al_dia(conn):
            db.migrar_relevo(conn)
        if _base_obsoleta(conn):
            logging.getLogger("sigci").warning("Base demo obsoleta: se recrea data/sigci.db con el escenario vigente.")
            conn = regenerar_base_demo(conn)
        if repositorio.obtener_empresa(conn) is None:
            cargar_escenario(conn)
    return conn


def conexion() -> "sqlite3.Connection":
    """Conexión compartida (cacheada) a la base, siempre migrada y con la demo vigente.

    En cada recarga revisa (barato) que la conexión siga abierta, que el esquema esté al día y que la demo no
    sea obsoleta. Streamlit Cloud conserva el proceso, la caché y data/ entre despliegues: la conexión cacheada
    se reutiliza y se repara en sitio (nunca se cierra, porque otras sesiones la están usando).
    """
    import streamlit as st

    from core import db

    @st.cache_resource(show_spinner=False)
    def _abrir_base_relevo() -> "sqlite3.Connection":
        """Abre la base una sola vez por proceso, la migra y la deja lista (demo vigente)."""
        return preparar_base(db.conectar())

    conn = _abrir_base_relevo()
    if not db.conexion_abierta(conn):        # alguien la cerró: se descarta y se abre otra
        _abrir_base_relevo.clear()
        return _abrir_base_relevo()
    if not db.esquema_al_dia(conn) or _base_obsoleta(conn):
        reparada = preparar_base(conn)
        if reparada is not conn:
            _abrir_base_relevo.clear()
            return _abrir_base_relevo()
    return conn


def mostrar_error_inesperado(exc: BaseException) -> None:
    """Muestra un mensaje amigable (sin traceback) y deja el detalle en la consola del servidor."""
    import logging

    import streamlit as st

    logging.getLogger("sigci").exception("Error inesperado en la interfaz", exc_info=exc)
    st.error("😕 Algo salió mal al mostrar esta pantalla. Intenta de nuevo; si vuelve a pasar, "
             "avisa al responsable. Tus datos guardados no se perdieron.")


def avisar(mensaje: str) -> None:
    """Guarda una confirmación para mostrarla después del st.rerun()."""
    import streamlit as st

    st.session_state["_aviso_sigci"] = mensaje


def mostrar_aviso() -> None:
    """Muestra (una sola vez) la confirmación guardada con avisar()."""
    import streamlit as st

    mensaje = st.session_state.pop("_aviso_sigci", None)
    if mensaje:
        st.success(mensaje, icon="✅")
        st.toast(mensaje, icon="✅")
