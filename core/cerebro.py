"""Cerebro de la empresa: validación de las respuestas de los agentes y conocimiento propio por agente.

Niveles de una respuesta (consulta.estado_validacion):
- 'pendiente'  : respuesta del agente sin revisar.
- 'validada'   : la validó (o corrigió y validó) quien preguntó o alguien del área → cuenta como DECLARADO.
- 'confirmada' : la confirmó la persona experta del área (la que representa al agente) o un responsable
                 → cuenta como VERIFICADO.
- 'descartada' : no entra al Cerebro, pero queda en la bitácora.
Reglas: nadie confirma algo que él mismo corrigió. Toda escritura usa core/repositorio.py y deja en la
bitácora el texto y el estado antes y después.
"""
from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from typing import Any

from core import calculos, config, repositorio
from core.repositorio import ErrorSIGCI, _actualizar, _fila, _log

_SQL = (
    "SELECT c.*, pp.nombre AS persona_nombre, pe.nombre AS especialista_nombre, pe.area AS especialista_area, "
    "pv.nombre AS validado_por_nombre, pc.nombre AS confirmado_por_nombre, pr.nombre AS corregido_por_nombre, "
    "pd.nombre AS descartado_por_nombre "
    "FROM consulta c LEFT JOIN persona pp ON pp.id = c.persona_id LEFT JOIN persona pe ON pe.id = c.especialista_id "
    "LEFT JOIN persona pv ON pv.id = c.validado_por LEFT JOIN persona pc ON pc.id = c.confirmado_por "
    "LEFT JOIN persona pr ON pr.id = c.corregido_por LEFT JOIN persona pd ON pd.id = c.descartado_por"
)
_STOP = {"que", "como", "cual", "cuales", "cuando", "donde", "para", "por", "con", "los", "las", "del", "una",
         "uno", "este", "esta", "ese", "esa", "hay", "debo", "puedo", "tengo", "mis", "sus", "mas", "muy", "sin",
         "entre", "desde", "hasta", "cada", "se", "el", "la", "de", "en", "un", "y", "o", "a", "es", "lo", "le"}


# ---------------------------------------------------------------------------
# Lectura
# ---------------------------------------------------------------------------

def _enriquecer(d: dict[str, Any]) -> dict[str, Any]:
    d["texto_vigente"] = d.get("respuesta_validada") or d.get("respuesta") or ""
    d["fichas"] = json.loads(d.get("fichas_json") or "[]")
    d["nivel"] = config.ESTADOS_RESPUESTA.get(d.get("estado_validacion") or "pendiente", "")
    return d


def obtener(conn: sqlite3.Connection, consulta_id: int) -> dict[str, Any] | None:
    """Una respuesta con los nombres de quien preguntó, el agente y quien validó / confirmó / corrigió."""
    r = conn.execute(_SQL + " WHERE c.id = ?", (consulta_id,)).fetchone()
    return _enriquecer(dict(r)) if r else None


def obtener_varias(conn: sqlite3.Connection, ids: list[int]) -> dict[int, dict[str, Any]]:
    """Varias respuestas por id (para dibujar el chat de una vez)."""
    if not ids:
        return {}
    marcas = ",".join("?" for _ in ids)
    filas = conn.execute(_SQL + f" WHERE c.id IN ({marcas})", list(ids)).fetchall()
    return {r["id"]: _enriquecer(dict(r)) for r in filas}


def _es_responsable(persona: dict[str, Any] | None) -> bool:
    return bool(persona) and persona.get("rol") == "responsable"


def puede_confirmar(persona: dict[str, Any] | None, consulta: dict[str, Any]) -> bool:
    """La persona experta del área (la que representa al agente) o un responsable."""
    return bool(persona) and (_es_responsable(persona) or persona["id"] == consulta.get("especialista_id"))


def acciones(conn: sqlite3.Connection, persona_id: int | None, consulta: dict[str, Any]) -> dict[str, bool]:
    """Qué botones ve esta persona bajo esta respuesta: validar, corregir (y validar) y descartar."""
    persona = repositorio.obtener_persona(conn, persona_id) if persona_id else None
    estado = consulta.get("estado_validacion")
    nada = {"validar": False, "corregir": False, "descartar": False}
    if not persona or estado not in ("pendiente", "validada"):
        return nada
    pregunto = persona["id"] == consulta.get("persona_id")
    experto = puede_confirmar(persona, consulta)
    if estado == "pendiente":
        puede = pregunto or experto
        return {"validar": puede, "corregir": puede, "descartar": puede}
    # validada: solo falta la confirmación del experto o de un responsable que NO la haya corregido
    confirma = experto and persona["id"] != consulta.get("corregido_por")
    return {"validar": confirma, "corregir": experto, "descartar": experto}


def por_validar(conn: sqlite3.Connection, persona_id: int | None) -> list[dict[str, Any]]:
    """Respuestas en las que esta persona tiene algo que hacer (según su rol y su área), más antiguas primero.

    - Pendientes: quien preguntó, la persona experta del área y los responsables.
    - Validadas por un usuario: la persona experta del área y los responsables (para confirmar), menos quien
      la corrigió.
    """
    if persona_id is None:
        filas = conn.execute(_SQL + " WHERE c.estado_validacion IN ('pendiente','validada') "
                             "AND c.especialista_id IS NOT NULL ORDER BY c.id").fetchall()
        return [_enriquecer(dict(r)) for r in filas]
    filas = conn.execute(_SQL + " WHERE c.estado_validacion IN ('pendiente','validada') "
                         "AND c.especialista_id IS NOT NULL ORDER BY c.id").fetchall()
    salida = []
    for r in filas:
        c = _enriquecer(dict(r))
        a = acciones(conn, persona_id, c)
        if any(a.values()):
            salida.append({**c, "acciones": a})
    return salida


def pie_estado(consulta: dict[str, Any] | None) -> str:
    """Pie de la respuesta según su nivel de validación."""
    if not consulta:
        return ""
    estado = consulta.get("estado_validacion")
    if estado == "confirmada":
        return f"✓✓ Confirmado por {consulta.get('confirmado_por_nombre') or 'el área'}"
    if estado == "validada":
        corregida = " (corregida)" if consulta.get("corregido_por") else ""
        return f"✓ Validado por {consulta.get('validado_por_nombre') or 'el usuario'}{corregida}"
    if estado == "descartada":
        return f"Descartada por {consulta.get('descartado_por_nombre') or 'el área'}"
    return "Respuesta del agente · pendiente de validación"


# ---------------------------------------------------------------------------
# Escritura (todo queda en la bitácora con el antes y el después)
# ---------------------------------------------------------------------------

def _exigir_consulta(conn: sqlite3.Connection, consulta_id: int) -> dict[str, Any]:
    c = obtener(conn, consulta_id)
    if c is None:
        raise ErrorSIGCI("La respuesta no existe.")
    return c


def _ahora(conn: sqlite3.Connection) -> str:
    return conn.execute("SELECT CURRENT_TIMESTAMP").fetchone()[0]


def _foto(c: dict[str, Any]) -> dict[str, Any]:
    return {"estado_validacion": c.get("estado_validacion"), "respuesta": c.get("texto_vigente"),
            "validado_por": c.get("validado_por"), "confirmado_por": c.get("confirmado_por")}


def validar(conn: sqlite3.Connection, actor_id: int, consulta_id: int) -> str:
    """[Validar]. Si la valida quien preguntó → 'validada' (declarado). Si la valida la persona experta del área
    o un responsable → 'confirmada' (verificado). Devuelve el estado nuevo."""
    c = _exigir_consulta(conn, consulta_id)
    a = acciones(conn, actor_id, c)
    if not a["validar"]:
        if c["estado_validacion"] == "validada" and actor_id == c.get("corregido_por"):
            raise ErrorSIGCI("Nadie confirma algo que él mismo corrigió: debe confirmarlo otra persona del área.")
        raise ErrorSIGCI("Esta respuesta no te toca validarla (solo quien preguntó, la persona experta del área "
                         "o un responsable).")
    persona = repositorio.obtener_persona(conn, actor_id)
    ahora = _ahora(conn)
    if puede_confirmar(persona, c):
        cambios = {"estado_validacion": "confirmada", "confirmado_por": actor_id, "confirmado_en": ahora}
        if not c.get("validado_por"):
            cambios.update({"validado_por": actor_id, "validado_en": ahora})
        nota = "Respuesta confirmada en el Cerebro (verificado)"
    else:
        cambios = {"estado_validacion": "validada", "validado_por": actor_id, "validado_en": ahora}
        nota = "Respuesta validada por quien preguntó (declarado)"
    with conn:
        _actualizar(conn, "consulta", consulta_id, cambios)
        _log(conn, actor_id, "validar", "consulta", consulta_id, _foto(c), {**_foto(c), **cambios}, nota)
    return cambios["estado_validacion"]


def corregir_y_validar(conn: sqlite3.Connection, actor_id: int, consulta_id: int, texto: str) -> str:
    """[Corregir y validar]: guarda el texto corregido y la deja 'validada'. La confirmación tiene que darla
    otra persona (experta del área o responsable), nunca quien corrigió."""
    c = _exigir_consulta(conn, consulta_id)
    if not acciones(conn, actor_id, c)["corregir"]:
        raise ErrorSIGCI("Esta respuesta no te toca corregirla.")
    limpio = (texto or "").strip()
    if len(limpio) < 10:
        raise ErrorSIGCI("Escribe la respuesta corregida (mínimo 10 letras).")
    ahora = _ahora(conn)
    cambios = {"respuesta_validada": limpio, "corregido_por": actor_id, "estado_validacion": "validada",
               "validado_por": actor_id, "validado_en": ahora, "confirmado_por": None, "confirmado_en": None}
    with conn:
        _actualizar(conn, "consulta", consulta_id, cambios)
        _log(conn, actor_id, "modificar", "consulta", consulta_id, _foto(c),
             {"estado_validacion": "validada", "respuesta": limpio, "validado_por": actor_id, "confirmado_por": None},
             "Respuesta corregida y validada (falta la confirmación de otra persona del área)")
    return "validada"


def descartar(conn: sqlite3.Connection, actor_id: int, consulta_id: int, motivo: str | None = None) -> None:
    """[Descartar]: la respuesta no entra al Cerebro; queda en la bitácora."""
    c = _exigir_consulta(conn, consulta_id)
    if not acciones(conn, actor_id, c)["descartar"]:
        raise ErrorSIGCI("Esta respuesta no te toca descartarla.")
    cambios = {"estado_validacion": "descartada", "descartado_por": actor_id}
    with conn:
        _actualizar(conn, "consulta", consulta_id, cambios)
        _log(conn, actor_id, "rechazar", "consulta", consulta_id, _foto(c), {**_foto(c), **cambios},
             (motivo or "").strip() or "Respuesta descartada: no entra al Cerebro")


# ---------------------------------------------------------------------------
# Conocimiento de la empresa por agente
# ---------------------------------------------------------------------------

def _palabras(texto: Any) -> set[str]:
    nfkd = unicodedata.normalize("NFKD", str(texto or "").lower())
    plano = "".join(ch for ch in nfkd if not unicodedata.combining(ch))
    return {p for p in re.findall(r"[a-z0-9]{3,}", plano) if p not in _STOP}


def respuestas_del_cerebro(conn: sqlite3.Connection, especialista_id: int | None = None,
                           estados: tuple[str, ...] = ("validada", "confirmada")) -> list[dict[str, Any]]:
    """Respuestas validadas o confirmadas (más recientes primero), de un agente o de todos."""
    marcas = ",".join("?" for _ in estados)
    sql, params = _SQL + f" WHERE c.estado_validacion IN ({marcas})", list(estados)
    if especialista_id is not None:
        sql += " AND c.especialista_id = ?"
        params.append(especialista_id)
    return [_enriquecer(dict(r)) for r in conn.execute(sql + " ORDER BY c.id DESC", params).fetchall()]


def _quien_y_cuando(c: dict[str, Any]) -> tuple[str, str]:
    if c.get("estado_validacion") == "confirmada":
        return c.get("confirmado_por_nombre") or "el área", calculos.formato_fecha(c.get("confirmado_en"))[:10]
    return c.get("validado_por_nombre") or "el usuario", calculos.formato_fecha(c.get("validado_en"))[:10]


def conocimiento_para_ia(conn: sqlite3.Connection, especialista_id: int, pregunta: str,
                         limite: int = 3) -> list[dict[str, Any]]:
    """Respuestas validadas/confirmadas del agente relevantes para la pregunta (confirmadas primero), con el
    nombre y la fecha para citarlas: «Según lo validado por <nombre> el <fecha>»."""
    consulta = _palabras(pregunta)
    puntuadas = []
    for c in respuestas_del_cerebro(conn, especialista_id):
        en_preg = consulta & _palabras(c["pregunta"])
        en_resp = consulta & _palabras(c["texto_vigente"])
        distintas = en_preg | en_resp
        pts = len(en_preg) * 2 + len(en_resp)
        if len(distintas) >= 2 and pts >= 3:
            puntuadas.append((pts + (1 if c["estado_validacion"] == "confirmada" else 0), c))
    puntuadas.sort(key=lambda x: x[0], reverse=True)
    salida = []
    for _, c in puntuadas[:limite]:
        nombre, fecha = _quien_y_cuando(c)
        salida.append({"id": c["id"], "pregunta": c["pregunta"], "respuesta": c["texto_vigente"],
                       "nivel": c["estado_validacion"], "por": nombre, "fecha": fecha})
    return salida


def respuesta_confirmada_similar(conn: sqlite3.Connection, especialista_id: int, pregunta: str
                                 ) -> dict[str, Any] | None:
    """Una respuesta CONFIRMADA del agente a una pregunta casi igual (para responder directamente con ella)."""
    nueva = _palabras(pregunta)
    if len(nueva) < 2:
        return None
    mejor, mejor_jac = None, 0.0
    for c in respuestas_del_cerebro(conn, especialista_id, estados=("confirmada",)):
        previa = _palabras(c["pregunta"])
        if not previa:
            continue
        comun = nueva & previa
        contencion = len(comun) / len(nueva)
        jaccard = len(comun) / len(nueva | previa)
        if (contencion >= config.SIMILITUD_CONTENCION_MIN and jaccard >= config.SIMILITUD_JACCARD_MIN
                and jaccard > mejor_jac):
            mejor, mejor_jac = c, jaccard
    return mejor


def cita(c: dict[str, Any]) -> str:
    """«Según lo validado por <nombre> el <fecha>» de una respuesta del Cerebro."""
    nombre, fecha = _quien_y_cuando(c)
    return f"Según lo validado por {nombre} el {fecha}"


def conocimiento_empresa(conn: sqlite3.Connection, especialista_id: int, busqueda: str = "") -> list[dict[str, Any]]:
    """Lo que el Cerebro sabe de un agente: procedimientos aprobados + respuestas validadas y confirmadas,
    con autor, fecha y nivel. `busqueda` filtra por texto (sin tildes)."""
    items: list[dict[str, Any]] = []
    for p in repositorio.procedimientos_validados(conn):
        if p["autor_id"] != especialista_id:
            continue
        items.append({"tipo": "procedimiento", "titulo": f"{p['codigo']} · {p['saber']}", "texto": p["contenido_md"],
                      "autor": p["autor"], "validado_por": p.get("validado_por_nombre"),
                      "fecha": calculos.formato_fecha(p.get("validado_en")), "nivel": "Confirmado (verificado)",
                      "verificado": True})
    for c in respuestas_del_cerebro(conn, especialista_id):
        nombre, _ = _quien_y_cuando(c)
        fecha = c.get("confirmado_en") if c["estado_validacion"] == "confirmada" else c.get("validado_en")
        items.append({"tipo": "respuesta", "titulo": c["pregunta"], "texto": c["texto_vigente"],
                      "autor": c.get("corregido_por_nombre") or f"Agente (preguntó {c.get('persona_nombre')})",
                      "validado_por": nombre, "fecha": calculos.formato_fecha(fecha), "nivel": c["nivel"],
                      "verificado": c["estado_validacion"] == "confirmada"})
    termino = calculos.normalizar_texto(busqueda or "")
    if termino:
        items = [i for i in items if termino in calculos.normalizar_texto(f"{i['titulo']} {i['texto']} {i['autor']}")]
    return items
