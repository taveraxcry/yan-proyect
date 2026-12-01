"""Ciclo del relevo: un mentor transfiere un saber a un aprendiz.

crear → café (entrevista con la IA) → procedimiento (borrador → aprobado por su autor →
validado por un responsable) → aprendizaje → simulacro (≥ 80 %) → el mentor confirma
«Lo vi hacer la tarea» → completado: aprendiz nivel 2 verificado, documentación nivel 3,
reducción del capital en riesgo, bono para el mentor y título de Mentor.

Las escrituras usan las utilidades de core/repositorio.py: cada una va en una transacción
con su entrada en la bitácora. Los cálculos están en core/calculos.py.
La IA es core/ia.py (Gemini); si no existe o falla, se usa IASinInternet (guion local).
"""
from __future__ import annotations

import json
import logging
import re
import sqlite3
from typing import Any

from core import calculos, config, repositorio
from core.repositorio import ErrorSIGCI, _actualizar, _fila, _insertar, _log

# ---------------------------------------------------------------------------
# IA: core/ia.py si existe; si no, un respaldo local que cumple el mismo contrato
# ---------------------------------------------------------------------------

_PALABRAS_VACIAS = {
    "para", "como", "cuando", "donde", "que", "qué", "cómo", "cuál", "cual", "este", "esta", "esto", "estos",
    "porque", "pero", "sobre", "desde", "hasta", "entre", "tiene", "tengo", "hace", "hago", "debo", "puedo",
    "todo", "toda", "cada", "algo", "solo", "sólo", "muy", "más", "mas", "también", "tambien", "hacer", "sabe",
}

_DISTRACTORES = (
    "Saltarse la revisión final para ahorrar tiempo.",
    "Hacerlo de memoria, sin revisar ningún documento.",
    "Esperar a que otra persona lo haga cuando haya un problema.",
    "Cambiar el orden de los pasos según el día.",
    "Enviar el trabajo sin confirmar que quedó bien.",
    "Improvisar con lo que haya a mano, aunque no sea lo indicado.",
)


def _palabras(texto: str) -> set[str]:
    return {p for p in re.findall(r"[a-záéíóúñü0-9]+", calculos.normalizar_texto(texto)) if len(p) >= 4} - {
        calculos.normalizar_texto(p) for p in _PALABRAS_VACIAS}


def _frases(contenido_md: str) -> list[str]:
    """Afirmaciones útiles de un procedimiento: viñetas, pasos numerados y párrafos (sin títulos)."""
    frases = []
    for linea in contenido_md.splitlines():
        limpia = re.sub(r"^\s*(?:[-*]|\d+[.)])\s*", "", linea).strip().strip("*").strip()
        if not limpia or linea.lstrip().startswith("#") or limpia.endswith("?") or len(limpia) < 15:
            continue
        frases.append(limpia if limpia.endswith(".") else limpia + ".")
    return frases


class IASinInternet:
    """Respaldo local con el mismo contrato que core/ia.py (modo «sin_internet»)."""

    @staticmethod
    def estado() -> dict[str, Any]:
        return {"disponible": False, "modo": "sin_internet",
                "detalle": "Se usa el guion local de preguntas (sin internet)."}

    @staticmethod
    def siguiente_pregunta(saber: dict, mensajes: list[dict], lagunas: list[str]) -> dict[str, Any]:
        guion = list(config.PREGUNTAS_CAFE_GUION)
        plan = guion[:2] + [f"Un compañero preguntó: «{lag}». ¿Qué le responderías?" for lag in lagunas] + guion[2:]
        hechas = sum(1 for m in mensajes if m.get("autor") == "ia")
        if hechas >= len(plan):
            return {"texto": "¡Gracias! Con todo lo que me contaste ya puedo armar el procedimiento.",
                    "modo": "sin_internet", "terminar": True}
        texto = plan[hechas]
        if hechas == 0:
            texto = f"Hola. Hoy vamos a guardar cómo haces «{saber.get('nombre', 'esta tarea')}». {texto}"
        return {"texto": texto, "modo": "sin_internet", "terminar": False}

    @staticmethod
    def generar_procedimiento(saber: dict, mentor: str, mensajes: list[dict]) -> dict[str, Any]:
        pares, pregunta = [], None
        for m in mensajes:
            if m.get("autor") == "ia":
                pregunta = m.get("texto")
            elif (m.get("texto") or "").strip():
                pares.append((pregunta, m["texto"].strip()))
        lineas = [
            f"# Procedimiento: {saber.get('nombre', '')}",
            "",
            f"*Saber {saber.get('codigo', '')} · Autor: {mentor} · Escrito a partir del café con el mentor.*",
            "",
            "## Pasos",
            "",
        ]
        lineas += [f"{i}. {respuesta}" for i, (_, respuesta) in enumerate(pares, start=1)]
        lineas += ["", "## Lo que contó el mentor", ""]
        for pregunta_ia, respuesta in pares:
            lineas += [f"**{pregunta_ia or 'Comentario'}**", "", respuesta, ""]
        return {"contenido_md": "\n".join(lineas).strip() + "\n", "modo": "sin_internet"}

    @staticmethod
    def responder_consulta(pregunta: str, procedimientos: list[dict]) -> dict[str, Any]:
        claves = _palabras(pregunta)
        mejor, puntos = None, 0
        for p in procedimientos:
            comunes = len(claves & _palabras(p.get("contenido_md", "") + " " + p.get("saber", "")))
            if comunes > puntos:
                mejor, puntos = p, comunes
        if mejor is None or puntos < 2:
            return {"respuesta": "Todavía no hay un procedimiento que responda esto. Lo anoté como laguna "
                                 "para que un mentor lo cuente en su próximo café.",
                    "fuentes": [], "es_laguna": True, "modo": "sin_internet"}
        frases = sorted(_frases(mejor["contenido_md"]), key=lambda f: -len(claves & _palabras(f)))[:3]
        cuerpo = "\n".join(f"- {f}" for f in frases)
        return {"respuesta": f"Según el procedimiento de {mejor['autor']} ({mejor['saber']}):\n\n{cuerpo}",
                "fuentes": [{"procedimiento_id": mejor["id"], "saber": mejor["saber"], "autor": mejor["autor"]}],
                "es_laguna": False, "modo": "sin_internet"}

    @staticmethod
    def generar_simulacro(procedimiento: dict) -> dict[str, Any]:
        frases = _frases(procedimiento.get("contenido_md", "")) or ["Seguir el procedimiento validado paso a paso."]
        saber = procedimiento.get("saber") or procedimiento.get("saber_nombre") or "este saber"
        preguntas = []
        for i in range(config.PREGUNTAS_SIMULACRO):
            correcta_txt = frases[i % len(frases)]
            distractores = [_DISTRACTORES[(i + k) % len(_DISTRACTORES)] for k in range(3)]
            pos = i % 4
            opciones = distractores[:pos] + [correcta_txt] + distractores[pos:]
            preguntas.append({"pregunta": f"Pregunta {i + 1}. Según el procedimiento de «{saber}», "
                                          "¿cuál de estas afirmaciones es correcta?",
                              "opciones": opciones, "correcta": pos})
        return {"preguntas": preguntas, "modo": "sin_internet"}

    @staticmethod
    def responder_como_especialista(pregunta: str, especialista: dict, procedimientos: list[dict],
                                    historial_chat: list[dict] | None = None) -> dict[str, Any]:
        """Respaldo mínimo del chat por especialista: la guía de referencia de su perfil (nunca falla)."""
        guia = str(especialista.get("guia_referencia") or "").strip() or (
            f"Te oriento sobre {especialista.get('etiqueta_corta') or 'mi área'}: verifica primero los requisitos "
            "y soportes, documenta cada paso crítico y valida los datos clave antes de cerrar la operación.")
        return {"respuesta": f"{guia}\n\n_ℹ️ Guía general de referencia._", "fuentes": [], "uso_interno": False,
                "es_saludo": False, "modo": "sin_internet"}


def ia() -> Any:
    """El módulo core/ia.py de Gemini, o el respaldo local si aún no existe."""
    try:
        from core import ia as modulo  # type: ignore[attr-defined]
    except ImportError:
        return IASinInternet
    return modulo


def _llamar_ia(nombre: str, *args: Any, **kwargs: Any) -> dict[str, Any]:
    """Llama a la IA y, si algo falla (sin internet, error de Groq), usa el respaldo local."""
    try:
        resultado = getattr(ia(), nombre)(*args, **kwargs)
        if isinstance(resultado, dict):
            return resultado
    except Exception:  # noqa: BLE001 — la app nunca se cae por la IA
        logging.getLogger("sigci").exception("La IA falló en %s; se usa el respaldo local", nombre)
    respaldo = getattr(IASinInternet, nombre, None)
    if respaldo is None:
        return {}
    try:
        return respaldo(*args, **kwargs)
    except TypeError:  # el respaldo no acepta los argumentos opcionales
        return respaldo(*args)


def estado_ia() -> dict[str, Any]:
    """Estado de la IA para mostrar en pantalla."""
    try:
        return ia().estado()
    except Exception:  # noqa: BLE001
        return IASinInternet.estado()


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _relevo(conn: sqlite3.Connection, relevo_id: int) -> dict[str, Any]:
    r = repositorio.obtener_relevo(conn, relevo_id)
    if r is None:
        raise ErrorSIGCI("El relevo no existe.")
    return r


def _cambiar_estado(conn: sqlite3.Connection, actor: int, relevo: dict, nuevo: str, nota: str | None = None) -> None:
    """Cambia el estado del relevo dentro de la transacción en curso (con su entrada en la bitácora)."""
    if relevo["estado"] == nuevo:
        return
    cambios: dict[str, Any] = {"estado": nuevo}
    if nuevo == "completado":
        cambios["completado_en"] = repositorio.ahora_colombia()
    _actualizar(conn, "relevo", relevo["id"], cambios)
    _log(conn, actor, "modificar", "relevo", relevo["id"], {"estado": relevo["estado"]}, cambios, nota)
    relevo["estado"] = nuevo


def _exigir(condicion: bool, mensaje: str) -> None:
    if not condicion:
        raise ErrorSIGCI(mensaje)


def _saber_para_ia(conn: sqlite3.Connection, saber_id: int) -> dict[str, Any]:
    """El saber como lo recibe la IA, con los pasos de procesos ligados que aún no están documentados."""
    s = repositorio.obtener_saber(conn, saber_id)
    niveles = calculos.niveles_actividades(conn)
    pendientes = [a["nombre"] for a in repositorio.actividades_de_saber(conn, saber_id)
                  if niveles.get(a["id"]) in ("sin_respaldo", "declarado")]
    return {"id": s["id"], "codigo": s["codigo"], "nombre": s["nombre"], "descripcion": s["descripcion"],
            "area": s["area"], "actividades_pendientes": pendientes}


def _mensajes_para_ia(conn: sqlite3.Connection, entrevista_id: int) -> list[dict[str, Any]]:
    return [{"autor": m["autor"], "texto": m["texto"] or ""} for m in repositorio.listar_mensajes(conn, entrevista_id)]


# ---------------------------------------------------------------------------
# 1. Crear relevos y sugerencias
# ---------------------------------------------------------------------------

def crear_relevo(conn: sqlite3.Connection, actor: int, saber_id: int, mentor_id: int, aprendiz_id: int) -> int:
    """Crea un relevo en estado 'cafe'. Solo un responsable; el mentor debe tener nivel >= 3."""
    quien = repositorio.obtener_persona(conn, actor)
    _exigir(bool(quien and quien["rol"] == "responsable"), "Solo un responsable puede crear relevos.")
    saber = repositorio.obtener_saber(conn, saber_id)
    _exigir(saber is not None, "El saber no existe.")
    _exigir(mentor_id != aprendiz_id, "El mentor y el aprendiz deben ser personas distintas.")
    mentor, aprendiz = repositorio.obtener_persona(conn, mentor_id), repositorio.obtener_persona(conn, aprendiz_id)
    _exigir(bool(mentor and mentor["activo"] and aprendiz and aprendiz["activo"]),
            "El mentor y el aprendiz deben ser personas activas.")
    dom = repositorio.obtener_dominio(conn, saber_id, mentor_id)
    _exigir(bool(dom and dom["nivel"] >= config.NIVEL_MINIMO_MENTOR),
            f"{mentor['nombre']} necesita nivel {config.NIVEL_MINIMO_MENTOR} o más en este saber para ser mentor.")
    abierto = conn.execute("SELECT 1 FROM relevo WHERE saber_id = ? AND aprendiz_id = ? AND estado <> 'completado'",
                           (saber_id, aprendiz_id)).fetchone()
    _exigir(abierto is None, f"{aprendiz['nombre']} ya tiene un relevo abierto en este saber.")
    datos = {"saber_id": saber_id, "mentor_id": mentor_id, "aprendiz_id": aprendiz_id, "estado": "cafe",
             "creado_por": actor}
    with conn:
        id_ = _insertar(conn, "relevo", datos)
        _log(conn, actor, "crear", "relevo", id_, None,
             {**datos, "saber": saber["codigo"], "mentor": mentor["nombre"], "aprendiz": aprendiz["nombre"],
              "capital_riesgo_inicial": capital_riesgo_saber(conn, saber_id)})
    return id_


def capital_riesgo_saber(conn: sqlite3.Connection, saber_id: int) -> float:
    """Capital en riesgo (verificado) de un saber en este momento."""
    return next((e["capital_riesgo"] for e in repositorio.evaluaciones(conn) if e["id"] == saber_id), 0.0)


def capital_riesgo_inicial(conn: sqlite3.Connection, relevo_id: int) -> float | None:
    """Capital en riesgo del saber cuando se creó el relevo (guardado en la bitácora), o None."""
    from core import bitacora

    for entrada in bitacora.listar(conn, "relevo", relevo_id):
        if entrada["accion"] == "crear":
            return (entrada["detalle"].get("despues") or {}).get("capital_riesgo_inicial")
    return None


def sugerir_relevos(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Saberes con un mentor posible (nivel >= 3) y sin relevo abierto, ordenados por capital en riesgo,
    con la reducción de riesgo estimada si se completa un relevo."""
    empresa = repositorio.obtener_empresa(conn) or {"valor_hora": 0, "costo_dia_parada": 0}
    abiertos = {r["saber_id"] for r in repositorio.listar_relevos(conn) if r["estado"] != "completado"}
    dominios: dict[int, list] = {}
    for d in repositorio.listar_dominios(conn):
        dominios.setdefault(d["saber_id"], []).append(d)
    sugerencias = []
    for ev in repositorio.evaluaciones(conn):
        if ev["id"] in abiertos or ev["capital_riesgo"] <= 0:
            continue
        candidatos = [d for d in dominios.get(ev["id"], []) if d["nivel"] >= config.NIVEL_MINIMO_MENTOR]
        if not candidatos:
            continue
        mentor = max(candidatos, key=lambda d: (d["nivel"], d["verificado"]))
        saber = repositorio.obtener_saber(conn, ev["id"])
        est = calculos.estimar_reduccion_relevo(saber, dominios.get(ev["id"], []), empresa["valor_hora"],
                                                empresa["costo_dia_parada"])
        sugerencias.append({
            "saber_id": ev["id"], "codigo": ev["codigo"], "nombre": ev["nombre"], "criticidad": ev["criticidad"],
            "capital_riesgo": ev["capital_riesgo"], "dependencia": ev["dependencia_verificada"],
            "mentor_id": mentor["persona_id"], "mentor_nombre": mentor["persona_nombre"], "mentor_nivel": mentor["nivel"],
            "reduccion_estimada": est["reduccion"], "capital_despues": est["despues"],
        })
    return sorted(sugerencias, key=lambda s: s["capital_riesgo"], reverse=True)


# ---------------------------------------------------------------------------
# 2. Café (entrevista con la IA)
# ---------------------------------------------------------------------------

def _preguntar(conn: sqlite3.Connection, actor: int, entrevista: dict) -> dict[str, Any]:
    """Pide a la IA la siguiente pregunta y la guarda como mensaje (dentro de la transacción en curso)."""
    lagunas = [c["pregunta"] for c in repositorio.lagunas_abiertas(conn, entrevista["saber_id"])]
    resp = _llamar_ia("siguiente_pregunta", _saber_para_ia(conn, entrevista["saber_id"]),
                      _mensajes_para_ia(conn, entrevista["id"]), lagunas)
    texto = (resp.get("texto") or "").strip() or "Cuéntame algo más de cómo lo haces."
    id_ = _insertar(conn, "mensaje", {"entrevista_id": entrevista["id"], "autor": "ia", "texto": texto})
    _log(conn, actor, "crear", "mensaje", id_, None, {"entrevista_id": entrevista["id"], "autor": "ia"})
    return {
        "pregunta": texto,
        "terminar": bool(resp.get("terminar")),
        "modo": resp.get("modo"),
        "turno_valido": bool(resp.get("turno_valido", True)),
    }


def iniciar_entrevista(conn: sqlite3.Connection, actor: int, relevo_id: int) -> dict[str, Any]:
    """Abre el café del relevo (o devuelve el que está en curso) con la primera pregunta de la IA."""
    relevo = _relevo(conn, relevo_id)
    _exigir(actor == relevo["mentor_id"], "Solo el mentor de este relevo puede tener el café.")
    _exigir(relevo["estado"] == "cafe", "El café de este relevo ya terminó.")
    actual = repositorio.entrevista_de_relevo(conn, relevo_id)
    if actual and actual["estado"] == "en_curso":
        return actual
    modo = "ia" if estado_ia().get("modo") == "ia" else "guion"
    datos = {"relevo_id": relevo_id, "saber_id": relevo["saber_id"], "mentor_id": relevo["mentor_id"],
             "estado": "en_curso", "modo": modo}
    with conn:
        id_ = _insertar(conn, "entrevista", datos)
        _log(conn, actor, "crear", "entrevista", id_, None, datos)
        entrevista = {**datos, "id": id_}
        _preguntar(conn, actor, entrevista)
    return repositorio.entrevista_de_relevo(conn, relevo_id)


def agregar_mensaje(conn: sqlite3.Connection, actor: int, entrevista_id: int, texto: str | None,
                    audio: dict[str, Any] | None = None) -> dict[str, Any]:
    """El mentor responde (texto y/o audio ya guardado por core/evidencias.py) y la IA hace la siguiente pregunta.

    Devuelve {"pregunta", "terminar", "modo"}.
    """
    entrevista = _fila(conn, "entrevista", entrevista_id)
    _exigir(entrevista is not None, "El café no existe.")
    _exigir(actor == entrevista["mentor_id"], "Solo el mentor puede responder en este café.")
    _exigir(entrevista["estado"] == "en_curso", "Este café ya terminó.")
    texto = (texto or "").strip()
    _exigir(bool(texto or audio), "Escribe tu respuesta o adjunta un audio.")
    with conn:
        evidencia_id = None
        if audio:
            evidencia_id = repositorio._insertar_evidencia(conn, actor, entrevista["saber_id"], None, audio)
        id_ = _insertar(conn, "mensaje", {"entrevista_id": entrevista_id, "autor": "persona",
                                          "texto": texto or "(audio)", "evidencia_id": evidencia_id})
        _log(conn, actor, "crear", "mensaje", id_, None,
             {"entrevista_id": entrevista_id, "autor": "persona", "evidencia_id": evidencia_id})
        return _preguntar(conn, actor, entrevista)


def terminar_entrevista(conn: sqlite3.Connection, actor: int, entrevista_id: int) -> int:
    """Cierra el café y la IA escribe el procedimiento en borrador (autor = mentor). Devuelve su id."""
    entrevista = _fila(conn, "entrevista", entrevista_id)
    _exigir(entrevista is not None, "El café no existe.")
    _exigir(actor == entrevista["mentor_id"], "Solo el mentor puede terminar su café.")
    _exigir(entrevista["estado"] == "en_curso", "Este café ya terminó.")
    mensajes = _mensajes_para_ia(conn, entrevista_id)
    _exigir(any(m["autor"] == "persona" for m in mensajes), "Responde al menos una pregunta antes de terminar.")
    relevo = _relevo(conn, entrevista["relevo_id"])
    mentor = repositorio.obtener_persona(conn, actor)
    resp = _llamar_ia("generar_procedimiento", _saber_para_ia(conn, entrevista["saber_id"]), mentor["nombre"], mensajes)
    contenido = (resp.get("contenido_md") or "").strip()
    _exigir(bool(contenido), "No se pudo escribir el procedimiento. Intenta de nuevo.")
    with conn:
        _actualizar(conn, "entrevista", entrevista_id, {"estado": "terminada"})
        _log(conn, actor, "modificar", "entrevista", entrevista_id, {"estado": "en_curso"}, {"estado": "terminada"})
        datos = {"saber_id": entrevista["saber_id"], "relevo_id": relevo["id"], "autor_id": actor, "version": 1,
                 "contenido_md": contenido, "estado": "borrador"}
        proc_id = _insertar(conn, "procedimiento", datos)
        _log(conn, actor, "crear", "procedimiento", proc_id, None,
             {"saber_id": datos["saber_id"], "relevo_id": relevo["id"], "version": 1, "estado": "borrador",
              "modo_ia": resp.get("modo")})
        _cambiar_estado(conn, actor, relevo, "procedimiento")
    return proc_id


# ---------------------------------------------------------------------------
# 3. Procedimiento: versiones, aprobación del autor y validación
# ---------------------------------------------------------------------------

def _procedimiento_vigente(conn: sqlite3.Connection, procedimiento_id: int) -> dict[str, Any]:
    proc = repositorio.obtener_procedimiento(conn, procedimiento_id)
    _exigir(proc is not None, "El procedimiento no existe.")
    ultimo = repositorio.ultimo_procedimiento(conn, proc["relevo_id"]) if proc["relevo_id"] else proc
    _exigir(ultimo["id"] == proc["id"], "Esta no es la última versión del procedimiento.")
    return proc


def crear_procedimiento_libre(conn: sqlite3.Connection, actor: int, saber_id: int, contenido_md: str,
                              modo_ia: str = "sin_internet") -> int:
    """Crea un borrador de procedimiento a partir de un aporte voluntario (sin relevo asociado)."""
    saber = repositorio.obtener_saber(conn, saber_id)
    _exigir(saber is not None, "El saber no existe.")
    contenido = (contenido_md or "").strip()
    _exigir(len(contenido) >= 20, "El procedimiento quedó muy corto (mínimo 20 letras).")
    existentes = repositorio.listar_procedimientos(conn, saber_id=saber_id)
    version = (max((p["version"] for p in existentes), default=0)) + 1
    datos = {"saber_id": saber_id, "relevo_id": None, "autor_id": actor, "version": version,
             "contenido_md": contenido, "estado": "borrador"}
    with conn:
        proc_id = _insertar(conn, "procedimiento", datos)
        _log(conn, actor, "crear", "procedimiento", proc_id, None,
             {"saber_id": saber_id, "relevo_id": None, "version": version, "estado": "borrador",
              "modo_ia": modo_ia}, "Aporte voluntario desde el chat")
    return proc_id


def editar_procedimiento(conn: sqlite3.Connection, actor: int, procedimiento_id: int, contenido_md: str) -> int:
    """El autor corrige el borrador: se crea una versión nueva (la anterior no se toca). Devuelve su id."""
    proc = _procedimiento_vigente(conn, procedimiento_id)
    _exigir(actor == proc["autor_id"], "Solo el autor puede corregir su procedimiento.")
    _exigir(proc["estado"] == "borrador", "Solo se corrige un procedimiento en borrador.")
    contenido = (contenido_md or "").strip()
    _exigir(len(contenido) >= 20, "El procedimiento quedó muy corto (mínimo 20 letras).")
    if contenido == proc["contenido_md"].strip():
        return proc["id"]
    datos = {"saber_id": proc["saber_id"], "relevo_id": proc["relevo_id"], "autor_id": actor,
             "version": proc["version"] + 1, "contenido_md": contenido, "estado": "borrador"}
    with conn:
        id_ = _insertar(conn, "procedimiento", datos)
        _log(conn, actor, "crear", "procedimiento", id_, {"version": proc["version"]},
             {"version": datos["version"], "estado": "borrador"}, f"Versión {datos['version']} (corrección del autor)")
    return id_


def aprobar_procedimiento(conn: sqlite3.Connection, actor: int, procedimiento_id: int) -> int:
    """El autor aprueba su borrador: se guarda como evidencia de texto con SHA-256 y pasa a Validar.
    Devuelve el id de la evidencia."""
    proc = _procedimiento_vigente(conn, procedimiento_id)
    _exigir(actor == proc["autor_id"], "Solo el autor puede aprobar su procedimiento.")
    _exigir(proc["estado"] == "borrador", "Este procedimiento ya fue aprobado.")
    meta = repositorio.guardar_texto(proc["saber_codigo"], proc["contenido_md"])
    meta["nombre_original"] = f"procedimiento_{proc['saber_codigo']}_v{proc['version']}.md"
    with conn:
        ev_id = repositorio._insertar_evidencia(conn, actor, proc["saber_id"], None, meta)
        _actualizar(conn, "procedimiento", proc["id"], {"estado": "aprobado_autor", "evidencia_id": ev_id})
        _log(conn, actor, "modificar", "procedimiento", proc["id"], {"estado": "borrador"},
             {"estado": "aprobado_autor", "evidencia_id": ev_id, "sha256": meta["sha256"]})
    return ev_id


def validar_procedimiento(conn: sqlite3.Connection, validador: int, procedimiento_id: int) -> dict[str, Any]:
    """Un responsable (distinto del autor) valida: documentación del saber a nivel 2 (declarado y
    verificado), evidencia verificada, lagunas del saber atendidas y relevo a 'aprendizaje'."""
    proc = _procedimiento_vigente(conn, procedimiento_id)
    _exigir(proc["estado"] == "aprobado_autor", "El autor todavía no ha aprobado este procedimiento.")
    evidencia = _fila(conn, "evidencia", proc["evidencia_id"]) if proc["evidencia_id"] else None
    repositorio._exigir_validador(conn, validador, {proc["autor_id"], evidencia and evidencia["subido_por"]})
    saber = repositorio.obtener_saber(conn, proc["saber_id"])
    nota = f"Procedimiento validado (versión {proc['version']})"
    antes_balance = repositorio.balance(conn)
    with conn:
        _actualizar(conn, "procedimiento", proc["id"], {"estado": "validado"})
        _log(conn, validador, "validar", "procedimiento", proc["id"], {"estado": "aprobado_autor"},
             {"estado": "validado"}, nota)
        if evidencia:
            _actualizar(conn, "evidencia", evidencia["id"], {"soporte": "verificado"})
            _log(conn, validador, "validar", "evidencia", evidencia["id"], {"soporte": evidencia["soporte"]},
                 {"soporte": "verificado"}, nota)
        doc = {"nivel_doc_declarado": max(saber["nivel_doc_declarado"], config.NIVEL_DOC_PROCEDIMIENTO),
               "nivel_doc_verificado": max(saber["nivel_doc_verificado"], config.NIVEL_DOC_PROCEDIMIENTO)}
        antes_doc = {k: saber[k] for k in doc}
        if doc != antes_doc:
            _actualizar(conn, "saber", saber["id"], doc)
            _log(conn, validador, "validar", "saber", saber["id"], antes_doc, doc, nota)
        for laguna in repositorio.lagunas_abiertas(conn, saber["id"]):
            _actualizar(conn, "consulta", laguna["id"], {"atendida": 1})
            _log(conn, validador, "modificar", "consulta", laguna["id"], {"atendida": 0}, {"atendida": 1},
                 f"Atendida por el procedimiento de {saber['codigo']}")
        if proc["relevo_id"]:
            _cambiar_estado(conn, validador, _relevo(conn, proc["relevo_id"]), "aprendizaje")
    propuestas = proponer_coberturas(conn, validador, proc["id"])
    return {"antes": antes_balance, "despues": repositorio.balance(conn), "coberturas_propuestas": propuestas}


def proponer_coberturas(conn: sqlite3.Connection, actor: int, procedimiento_id: int) -> list[int]:
    """Pide a la IA (ia.mapear_procedimiento) qué pasos ligados al saber cubre un procedimiento validado y
    guarda esas coberturas SIN confirmar. Si la función no existe o falla, no propone nada (se marca a mano).
    Devuelve los ids de las coberturas propuestas."""
    proc = repositorio.obtener_procedimiento(conn, procedimiento_id)
    if proc is None or proc["estado"] != "validado":
        return []
    actividades = repositorio.actividades_de_saber(conn, proc["saber_id"])
    ya = {c["actividad_id"] for c in repositorio.listar_coberturas(conn, procedimiento_id=procedimiento_id)}
    actividades = [a for a in actividades if a["id"] not in ya]
    if not actividades:
        return []
    try:
        funcion = getattr(ia(), "mapear_procedimiento")
        resp = funcion({**proc, "saber": proc["saber_nombre"], "autor": proc["autor_nombre"]},
                       [{"id": a["id"], "nombre": a["nombre"], "descripcion": a["descripcion"],
                         "proceso": a["proceso_nombre"]} for a in actividades])
    except Exception:  # noqa: BLE001 — sin función o sin IA: el responsable marca a mano
        return []
    modo = resp.get("modo") if resp.get("modo") in ("ia", "sin_internet") else "sin_internet"
    validas = {a["id"] for a in actividades}
    propuestas = []
    for c in resp.get("coberturas") or []:
        if c.get("cubierta") and c.get("actividad_id") in validas:
            propuestas.append(repositorio.registrar_cobertura(
                conn, actor, c["actividad_id"], procedimiento_id, proc["autor_id"], c.get("fragmento"), modo,
                nota=f"Propuesta al validar el procedimiento de {proc['saber_codigo']}"))
    return propuestas


def cubrir_a_mano(conn: sqlite3.Connection, actor: int, procedimiento_id: int, actividad_id: int,
                  fragmento: str | None = None) -> int:
    """Un responsable (distinto del autor) marca a mano que un procedimiento validado cubre un paso."""
    proc = repositorio.obtener_procedimiento(conn, procedimiento_id)
    _exigir(proc is not None and proc["estado"] == "validado", "Solo se cubren pasos con procedimientos validados.")
    repositorio._exigir_validador(conn, actor, {proc["autor_id"]})
    cid = repositorio.registrar_cobertura(conn, actor, actividad_id, procedimiento_id, proc["autor_id"],
                                          fragmento, "manual", nota="Cobertura marcada a mano")
    repositorio.confirmar_cobertura(conn, actor, cid)
    return cid


def devolver_procedimiento(conn: sqlite3.Connection, validador: int, procedimiento_id: int, comentario: str) -> None:
    """Un responsable (distinto del autor) devuelve un procedimiento aprobado por su autor, con un comentario.
    Vuelve a 'borrador' para que el autor lo corrija (versión nueva); queda en la bitácora como 'rechazar'."""
    proc = _procedimiento_vigente(conn, procedimiento_id)
    _exigir(proc["estado"] == "aprobado_autor", "Ese procedimiento no está esperando aprobación.")
    repositorio._exigir_validador(conn, validador, {proc["autor_id"]})
    comentario = (comentario or "").strip()
    _exigir(len(comentario) >= 5, "Cuéntale al autor qué debe ajustar (mínimo 5 letras).")
    with conn:
        _actualizar(conn, "procedimiento", proc["id"], {"estado": "borrador"})
        _log(conn, validador, "rechazar", "procedimiento", proc["id"], {"estado": "aprobado_autor"},
             {"estado": "borrador", "comentario": comentario})


def responsable_para_validar(conn: sqlite3.Connection, autor_id: int | None) -> dict[str, Any] | None:
    """Un responsable activo distinto del autor (nadie valida lo propio), o None si no hay."""
    for p in repositorio.listar_personas(conn, solo_activas=True):
        if p["rol"] == "responsable" and p["id"] != autor_id:
            return p
    return None


def aprobar_desde_pendientes(conn: sqlite3.Connection, validador: int, procedimiento_id: int) -> dict[str, Any]:
    """✅ Aprobar en la bandeja 🔔 Pendientes: el procedimiento sale de cuarentena y pasa a respaldo oficial
    (el chat del especialista lo usa de inmediato, el Mapa lo pinta verde y baja el Capital en Riesgo).
    Devuelve {"antes": balance, "despues": balance}."""
    antes = repositorio.balance(conn)
    resultado = validar_procedimiento(conn, validador, procedimiento_id)
    for cid in resultado["coberturas_propuestas"]:
        repositorio.confirmar_cobertura(conn, validador, cid)
    return {"antes": antes, "despues": repositorio.balance(conn)}


def rechazar_desde_pendientes(conn: sqlite3.Connection, validador: int, procedimiento_id: int,
                              motivo: str | None = None) -> None:
    """❌ Rechazar en la bandeja 🔔 Pendientes: el procedimiento vuelve a borrador (nunca llega al chat) y el
    motivo queda en la bitácora para que el autor lo corrija con una versión nueva."""
    motivo = (motivo or "").strip() or "Rechazado en la bandeja de pendientes: revisa y vuelve a documentarlo."
    devolver_procedimiento(conn, validador, procedimiento_id, motivo)


def ultimo_comentario_devolucion(conn: sqlite3.Connection, procedimiento_id: int) -> dict[str, Any] | None:
    """El último comentario con que un responsable devolvió este procedimiento: {comentario, quien}, o None."""
    from core import bitacora

    for e in bitacora.listar(conn, "procedimiento", procedimiento_id):
        if e["accion"] == "rechazar":
            return {"comentario": (e["detalle"].get("despues") or {}).get("comentario"), "quien": e["persona_nombre"]}
    return None


def corregir_con_ia(conn: sqlite3.Connection, actor: int, procedimiento_id: int, correccion: str) -> int:
    """El autor dice con sus palabras qué cambiar; la IA reescribe el procedimiento con el café y esa corrección,
    y se guarda como versión nueva. Devuelve el id de la versión nueva."""
    proc = _procedimiento_vigente(conn, procedimiento_id)
    _exigir(actor == proc["autor_id"], "Solo el autor puede corregir su procedimiento.")
    correccion = (correccion or "").strip()
    _exigir(len(correccion) >= 3, "Cuéntame qué quieres cambiar.")
    entrevista = repositorio.entrevista_de_relevo(conn, proc["relevo_id"]) if proc["relevo_id"] else None
    mensajes = _mensajes_para_ia(conn, entrevista["id"]) if entrevista else []
    mensajes = mensajes + [{"autor": "ia", "texto": "¿Qué quieres corregir del procedimiento?"},
                           {"autor": "persona", "texto": correccion}]
    resp = _llamar_ia("generar_procedimiento", _saber_para_ia(conn, proc["saber_id"]), proc["autor_nombre"], mensajes)
    contenido = (resp.get("contenido_md") or "").strip()
    if not contenido or contenido == proc["contenido_md"].strip():
        contenido = proc["contenido_md"].rstrip() + "\n\n**Ajuste del autor:** " + correccion + "\n"
    return editar_procedimiento(conn, actor, proc["id"], contenido)


def crear_relevo_por_pregunta(conn: sqlite3.Connection, persona_id: int, saber_id: int, mentor_id: int) -> int | None:
    """Cuando alguien pregunta algo que nadie ha documentado, el asistente le pide al experto que lo cuente:
    crea un relevo (experto → quien preguntó) si no hay uno abierto en ese saber. Devuelve su id, o None
    si ya había uno abierto (la pregunta alimentará ese café)."""
    abierto = conn.execute("SELECT id FROM relevo WHERE saber_id = ? AND estado <> 'completado' ORDER BY id LIMIT 1",
                           (saber_id,)).fetchone()
    if abierto or persona_id == mentor_id:
        return None
    dom = repositorio.obtener_dominio(conn, saber_id, mentor_id)
    if not dom or dom["nivel"] < config.NIVEL_MINIMO_MENTOR:
        return None
    saber = repositorio.obtener_saber(conn, saber_id)
    mentor = repositorio.obtener_persona(conn, mentor_id)
    aprendiz = repositorio.obtener_persona(conn, persona_id)
    datos = {"saber_id": saber_id, "mentor_id": mentor_id, "aprendiz_id": persona_id, "estado": "cafe", "creado_por": None}
    with conn:
        id_ = _insertar(conn, "relevo", datos)
        _log(conn, None, "crear", "relevo", id_, None,
             {**datos, "saber": saber["codigo"], "mentor": mentor["nombre"], "aprendiz": aprendiz["nombre"],
              "capital_riesgo_inicial": capital_riesgo_saber(conn, saber_id)},
             f"Creado por el asistente: {aprendiz['nombre']} preguntó algo que solo {mentor['nombre']} sabe")
    return id_


def procedimientos_por_validar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Procedimientos aprobados por su autor que esperan la validación de un responsable (= en cuarentena:
    el chat no los ve hasta que alguien los apruebe)."""
    return [p for p in repositorio.listar_procedimientos(conn, estado=config.ESTADO_CUARENTENA)
            if not p["relevo_id"] or repositorio.ultimo_procedimiento(conn, p["relevo_id"])["id"] == p["id"]]


def vacios_de(conn: sqlite3.Connection, persona_id: int | None = None) -> list[dict[str, Any]]:
    """Preguntas sin respaldo propio (vacíos abiertos) que le tocan a la persona: todas si es responsable (o si
    no se indica persona); si no, solo las de su área (es la persona experta que representa al agente)."""
    lagunas = repositorio.lagunas_abiertas(conn)
    if persona_id is None:
        return lagunas
    persona = repositorio.obtener_persona(conn, persona_id)
    if persona and persona["rol"] == "responsable":
        return lagunas
    return [lag for lag in lagunas if lag.get("especialista_id") == persona_id]


def contar_bandeja(conn: sqlite3.Connection, persona_id: int | None = None) -> dict[str, int]:
    """Contador de 🔔 Pendientes de una persona (o de todo, sin persona):
    respuestas del chat por validar + procesos en cuarentena (solo responsables, que son quienes los validan) +
    preguntas sin respaldo de su área."""
    from core import cerebro

    respuestas = len(cerebro.por_validar(conn, persona_id))
    persona = repositorio.obtener_persona(conn, persona_id) if persona_id else None
    ve_cuarentena = persona_id is None or (persona is not None and persona["rol"] == "responsable")
    cuarentena = len(procedimientos_por_validar(conn)) if ve_cuarentena else 0
    vacios = len(vacios_de(conn, persona_id))
    return {"respuestas": respuestas, "cuarentena": cuarentena, "vacios": vacios,
            "total": respuestas + cuarentena + vacios}


# ---------------------------------------------------------------------------
# 4-5. Simulacro y confirmación del mentor
# ---------------------------------------------------------------------------

def _procedimiento_validado(conn: sqlite3.Connection, relevo: dict) -> dict[str, Any]:
    validados = repositorio.listar_procedimientos(conn, relevo_id=relevo["id"], estado="validado")
    _exigir(bool(validados), "El procedimiento de este relevo aún no está validado.")
    return validados[0]


def pedir_simulacro(conn: sqlite3.Connection, actor: int, relevo_id: int) -> int:
    """El aprendiz pide su simulacro (5 preguntas). Si tiene uno sin responder, se devuelve ese."""
    relevo = _relevo(conn, relevo_id)
    _exigir(actor == relevo["aprendiz_id"], "Solo el aprendiz de este relevo hace el simulacro.")
    _exigir(relevo["estado"] in ("aprendizaje", "simulacro"), "Este relevo todavía no está listo para el simulacro.")
    intentos = repositorio.listar_simulacros(conn, relevo_id)
    if intentos and intentos[0]["respuestas"] is None:
        return intentos[0]["id"]
    _exigir(not (intentos and intentos[0]["aprobado_prueba"]),
            "Ya aprobaste el simulacro: falta que tu mentor confirme que te vio hacer la tarea.")
    proc = _procedimiento_validado(conn, relevo)
    resp = _llamar_ia("generar_simulacro", {**proc, "saber": proc["saber_nombre"], "autor": proc["autor_nombre"]})
    preguntas = [p for p in resp.get("preguntas", []) if len(p.get("opciones", [])) >= 2 and "correcta" in p]
    if len(preguntas) < config.PREGUNTAS_SIMULACRO:
        preguntas = IASinInternet.generar_simulacro({**proc, "saber": proc["saber_nombre"]})["preguntas"]
    preguntas = preguntas[:config.PREGUNTAS_SIMULACRO]
    datos = {"relevo_id": relevo_id, "procedimiento_id": proc["id"],
             "preguntas_json": json.dumps(preguntas, ensure_ascii=False)}
    with conn:
        id_ = _insertar(conn, "simulacro", datos)
        _log(conn, actor, "crear", "simulacro", id_, None,
             {"relevo_id": relevo_id, "procedimiento_id": proc["id"], "intento": len(intentos) + 1,
              "modo_ia": resp.get("modo")})
        _cambiar_estado(conn, actor, relevo, "simulacro")
    return id_


def responder_simulacro(conn: sqlite3.Connection, actor: int, simulacro_id: int,
                        respuestas: list[int | None]) -> dict[str, Any]:
    """Califica el simulacro (se aprueba con 80 % o más). Devuelve {"puntaje", "aprobado"}."""
    sim = _fila(conn, "simulacro", simulacro_id)
    _exigir(sim is not None, "El simulacro no existe.")
    relevo = _relevo(conn, sim["relevo_id"])
    _exigir(actor == relevo["aprendiz_id"], "Solo el aprendiz responde su simulacro.")
    _exigir(sim["respuestas_json"] is None, "Este simulacro ya fue respondido. Pide uno nuevo para intentarlo otra vez.")
    preguntas = json.loads(sim["preguntas_json"] or "[]")
    _exigir(len(respuestas) == len(preguntas) and all(r is not None for r in respuestas),
            "Responde todas las preguntas.")
    puntaje = calculos.puntaje_simulacro(preguntas, respuestas)
    aprobado = calculos.simulacro_aprobado(puntaje)
    with conn:
        _actualizar(conn, "simulacro", simulacro_id, {"respuestas_json": json.dumps(respuestas), "puntaje": puntaje,
                                                      "aprobado_prueba": int(aprobado)})
        _log(conn, actor, "modificar", "simulacro", simulacro_id, {"puntaje": None},
             {"puntaje": round(puntaje, 4), "aprobado_prueba": int(aprobado)})
    return {"puntaje": puntaje, "aprobado": aprobado}


def confirmar_mentor(conn: sqlite3.Connection, actor: int, relevo_id: int) -> dict[str, Any]:
    """El mentor confirma «Lo vi hacer la tarea». Con el simulacro aprobado, completa el relevo:
    aprendiz nivel 2 verificado, documentación nivel 3, bono (pendiente) y título de Mentor.

    La reducción es la de todo el relevo: capital en riesgo del saber al crear el relevo menos el
    que queda al completarlo; el bono es porcentaje_bono × esa reducción.

    Devuelve {"antes", "despues", "reduccion", "bono", "porcentaje"}.
    """
    relevo = _relevo(conn, relevo_id)
    _exigir(actor == relevo["mentor_id"], "Solo el mentor de este relevo puede confirmar.")
    _exigir(relevo["estado"] == "simulacro", "Este relevo no está esperando la confirmación del mentor.")
    intentos = repositorio.listar_simulacros(conn, relevo_id)
    _exigir(bool(intentos and intentos[0]["aprobado_prueba"]), "El aprendiz todavía no ha aprobado el simulacro.")
    sim = intentos[0]
    saber = repositorio.obtener_saber(conn, relevo["saber_id"])
    empresa = repositorio.obtener_empresa(conn)
    porcentaje = empresa.get("porcentaje_bono") or config.PORCENTAJE_BONO_PREDETERMINADO
    nota = f"Relevo #{relevo_id} completado: {relevo['mentor_nombre']} → {relevo['aprendiz_nombre']}"
    antes = repositorio.balance(conn)
    with conn:
        _actualizar(conn, "simulacro", sim["id"], {"confirmado_mentor": 1})
        _log(conn, actor, "validar", "simulacro", sim["id"], {"confirmado_mentor": 0}, {"confirmado_mentor": 1},
             "El mentor confirmó que vio al aprendiz hacer la tarea")
        dom = repositorio.obtener_dominio(conn, relevo["saber_id"], relevo["aprendiz_id"])
        # Queda en nivel 2 verificado; solo se conserva un nivel mayor si ya estaba verificado.
        ya_verificado = bool(dom and dom["verificado"] and dom["nivel"] >= config.NIVEL_APRENDIZ_COMPLETADO)
        nuevo_nivel = dom["nivel"] if ya_verificado else config.NIVEL_APRENDIZ_COMPLETADO
        if dom is None:
            dom_id = _insertar(conn, "dominio", {"saber_id": relevo["saber_id"], "persona_id": relevo["aprendiz_id"],
                                                 "nivel": nuevo_nivel, "verificado": 1})
            antes_dom = {"persona": relevo["aprendiz_nombre"], "nivel": None, "verificado": 0}
        else:
            dom_id = dom["id"]
            conn.execute("UPDATE dominio SET nivel = ?, verificado = 1, actualizado_en = CURRENT_TIMESTAMP "
                         "WHERE id = ?", (nuevo_nivel, dom_id))
            antes_dom = {"persona": relevo["aprendiz_nombre"], "nivel": dom["nivel"], "verificado": dom["verificado"]}
        _log(conn, actor, "validar", "dominio", dom_id, antes_dom,
             {"persona": relevo["aprendiz_nombre"], "nivel": nuevo_nivel, "verificado": 1}, nota)
        doc = {"nivel_doc_declarado": max(saber["nivel_doc_declarado"], config.NIVEL_DOC_RELEVO_COMPLETO),
               "nivel_doc_verificado": max(saber["nivel_doc_verificado"], config.NIVEL_DOC_RELEVO_COMPLETO)}
        antes_doc = {k: saber[k] for k in doc}
        if doc != antes_doc:
            _actualizar(conn, "saber", saber["id"], doc)
            _log(conn, actor, "validar", "saber", saber["id"], antes_doc, doc, nota)
        despues = repositorio.balance(conn)
        # Reducción de todo el relevo: capital en riesgo del saber al crearlo vs. al completarlo
        # (incluye lo que bajó al validar el procedimiento del mentor).
        inicial = capital_riesgo_inicial(conn, relevo_id)
        final = capital_riesgo_saber(conn, relevo["saber_id"])
        reduccion = calculos.reduccion_riesgo(
            inicial if inicial is not None else antes["capital_riesgo_total"],
            final if inicial is not None else despues["capital_riesgo_total"])
        monto = calculos.bono(reduccion, porcentaje)
        for tipo, valor in (("bono", monto), ("titulo_mentor", None)):
            datos = {"persona_id": relevo["mentor_id"], "relevo_id": relevo_id, "tipo": tipo, "monto_cop": valor,
                     "reduccion_riesgo_cop": reduccion, "estado": "pendiente" if tipo == "bono" else "pagado"}
            rid = _insertar(conn, "reconocimiento", datos)
            _log(conn, actor, "crear", "reconocimiento", rid, None,
                 {"tipo": tipo, "persona": relevo["mentor_nombre"], "monto_cop": valor,
                  "reduccion_riesgo_cop": reduccion}, nota)
        _cambiar_estado(conn, actor, relevo, "completado", nota)
    return {"antes": antes, "despues": despues, "reduccion": reduccion, "bono": monto, "porcentaje": porcentaje}


# ---------------------------------------------------------------------------
# 6. Bonos
# ---------------------------------------------------------------------------

def pagar_bono(conn: sqlite3.Connection, actor: int, reconocimiento_id: int) -> None:
    """Un responsable marca un bono como pagado (nadie marca su propio bono)."""
    rec = _fila(conn, "reconocimiento", reconocimiento_id)
    _exigir(rec is not None and rec["tipo"] == "bono", "El bono no existe.")
    quien = repositorio.obtener_persona(conn, actor)
    _exigir(bool(quien and quien["rol"] == "responsable"), "Solo un responsable puede marcar bonos como pagados.")
    _exigir(actor != rec["persona_id"], "Nadie marca como pagado su propio bono: debe hacerlo otro responsable.")
    _exigir(rec["estado"] == "pendiente", "Este bono ya está pagado.")
    with conn:
        _actualizar(conn, "reconocimiento", reconocimiento_id, {"estado": "pagado"})
        _log(conn, actor, "modificar", "reconocimiento", reconocimiento_id, {"estado": "pendiente"},
             {"estado": "pagado", "monto_cop": rec["monto_cop"]}, "Bono pagado")


def paso_siguiente(relevo: dict[str, Any], persona_id: int) -> dict[str, Any] | None:
    """Qué le toca a esta persona en el relevo: {"texto", "pagina"} o None si no le toca nada."""
    es_mentor, es_aprendiz = persona_id == relevo["mentor_id"], persona_id == relevo["aprendiz_id"]
    estado = relevo["estado"]
    if estado == "cafe" and es_mentor:
        return {"texto": "Tener el café con la IA", "pagina": "cafe"}
    if estado == "procedimiento" and es_mentor:
        return {"texto": "Revisar y aprobar tu procedimiento", "pagina": "cafe"}
    if estado in ("aprendizaje", "simulacro") and es_aprendiz:
        return {"texto": "Estudiar y hacer el simulacro", "pagina": "simulacro"}
    if estado == "simulacro" and es_mentor:
        return {"texto": "Confirmar que viste hacer la tarea", "pagina": "simulacro"}
    return None
