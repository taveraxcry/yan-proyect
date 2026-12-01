"""Orquestador del chat de Relevo: una máquina de estados por persona (guardada en la base).

Recibe lo que escribe la persona o el botón que pulsa y devuelve los mensajes del bot con sus botones.
Toda la lógica de negocio vive en core/relevo.py, core/repositorio.py y core/calculos.py; aquí solo se
conversa. Modos: libre, cafe (oferta, entrevista, revisión, corrección), aprobacion (y rechazo),
confirmacion, lectura y simulacro; además, mensajes de celebración.

Prioridad al abrir el chat: aprobaciones pendientes > café pendiente > confirmación de simulacro >
simulacro disponible > saludo libre. Nunca más de un tema a la vez; al cerrar uno, se ofrece el siguiente.

Tono: cálido, corto, en español colombiano neutro y sin términos técnicos.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from core import calculos, config, relevo, repositorio
from core.repositorio import ErrorSIGCI

Boton = dict[str, str]


def _b(accion: str, texto: str) -> Boton:
    return {"accion": accion, "texto": texto}


def _nombre_corto(texto: str, maximo: int = 34) -> str:
    """Acorta el nombre de un saber para mostrarlo limpio en un botón."""
    limpio = (texto or "").split("(")[0].strip() or (texto or "").strip()
    if len(limpio) <= maximo:
        return limpio
    return limpio[: maximo - 1].rstrip() + "…"


def _botones_sugerencias_libre(c: _Charla, limite: int = 3) -> list[Boton]:
    """Hasta 3 preguntas sugeridas a partir de los saberes reales de la empresa (evita hoja en blanco)."""
    validados = {p["saber_id"] for p in repositorio.procedimientos_validados(c.conn)}
    saberes = repositorio.listar_saberes(c.conn)
    ordenados = sorted(
        saberes,
        key=lambda s: (1 if s["id"] in validados else 0, s.get("criticidad", 0), s.get("codigo", "")),
        reverse=True,
    )
    return [
        _b(f"sugerencia:{s['id']}", f"¿Cómo {_nombre_corto(s['nombre'], 30).lower()}?")
        for s in ordenados[:limite]
    ]


def _etiqueta_persona(persona: dict[str, Any] | None) -> str:
    if not persona:
        return ""
    cargo = (persona.get("cargo") or "").strip()
    area = (persona.get("area") or "").strip()
    if cargo and area and cargo.lower() != area.lower():
        return f"{cargo} · {area}"
    return cargo or area


# ---------------------------------------------------------------------------
# Estado y mensajes
# ---------------------------------------------------------------------------

class _Charla:
    """Acumula los mensajes del bot de un turno y el estado de la conversación."""

    def __init__(self, conn: sqlite3.Connection, persona_id: int) -> None:
        self.conn, self.yo = conn, persona_id
        self.persona = repositorio.obtener_persona(conn, persona_id)
        estado = repositorio.obtener_conversacion(conn, persona_id)
        self.modo, self.datos = estado["modo"], estado["datos"]
        self.salida: list[dict[str, Any]] = []

    @property
    def nombre(self) -> str:
        return (self.persona or {}).get("nombre", "")

    @property
    def responsable(self) -> bool:
        return bool(self.persona and self.persona["rol"] == "responsable")

    def lista(self, clave: str) -> list:
        return self.datos.setdefault(clave, [])

    def tema(self, modo: str, **datos: Any) -> None:
        self.modo = modo
        self.datos["tema"] = datos

    def decir(self, texto: str, botones: list[Boton] | None = None, **extra: Any) -> None:
        self.salida.append({"autor": "bot", "texto": texto, "botones": botones or [], "extra": extra})

    def guardar(self) -> list[dict[str, Any]]:
        for m in self.salida:
            repositorio.agregar_chat(self.conn, self.yo, "bot", m["texto"], m["botones"], m["extra"])
        repositorio.guardar_conversacion(self.conn, self.yo, self.modo, self.datos)
        return self.salida


def historial(conn: sqlite3.Connection, persona_id: int, limite: int = 80) -> list[dict[str, Any]]:
    """Mensajes del chat (bot y persona) en orden, con los botones del último mensaje del bot."""
    return repositorio.listar_chat(conn, persona_id, limite)


# ---------------------------------------------------------------------------
# Temas pendientes y prioridad
# ---------------------------------------------------------------------------

def _items_aprobacion(c: _Charla) -> list[dict[str, Any]]:
    """Lo que este responsable puede aprobar (nunca lo propio): procedimientos y pasos de procesos."""
    if not c.responsable:
        return []
    items = [{"tipo": "procedimiento", "id": p["id"]} for p in relevo.procedimientos_por_validar(c.conn)
             if p["autor_id"] != c.yo]
    descartadas = set(c.lista("descartadas"))
    items += [{"tipo": "cobertura", "id": cob["id"]}
              for cob in repositorio.listar_coberturas(c.conn, confirmada=False)
              if cob["persona_id"] != c.yo and cob["id"] not in descartadas
              and cob["procedimiento_estado"] == "validado"]
    return items


def _relevos(c: _Charla) -> list[dict[str, Any]]:
    return [r for r in repositorio.listar_relevos(c.conn, persona_id=c.yo) if r["id"] not in c.lista("pospuestos")]


def _cafe_pendiente(c: _Charla) -> dict[str, Any] | None:
    for r in reversed(_relevos(c)):
        if r["mentor_id"] != c.yo:
            continue
        if r["estado"] == "cafe":
            return r
        if r["estado"] == "procedimiento":
            ultimo = repositorio.ultimo_procedimiento(c.conn, r["id"])
            if ultimo and ultimo["estado"] == "borrador":
                return r
    return None


def _confirmacion_pendiente(c: _Charla) -> dict[str, Any] | None:
    for r in reversed(_relevos(c)):
        if r["mentor_id"] == c.yo and r["estado"] == "simulacro":
            intentos = repositorio.listar_simulacros(c.conn, r["id"])
            if intentos and intentos[0]["aprobado_prueba"] and not intentos[0]["confirmado_mentor"]:
                return r
    return None


def _simulacro_disponible(c: _Charla) -> dict[str, Any] | None:
    for r in reversed(_relevos(c)):
        if r["aprendiz_id"] == c.yo and r["estado"] in ("aprendizaje", "simulacro"):
            intentos = repositorio.listar_simulacros(c.conn, r["id"])
            if not (intentos and intentos[0]["aprobado_prueba"]):
                return r
    return None


def _siguiente_tema(c: _Charla) -> tuple[str, Any] | None:
    """El tema pendiente de mayor prioridad, o None."""
    items = _items_aprobacion(c)
    if items:
        return "aprobacion", items[0]
    for tipo, buscar in (("cafe", _cafe_pendiente), ("confirmacion", _confirmacion_pendiente),
                         ("simulacro", _simulacro_disponible)):
        r = buscar(c)
        if r:
            return tipo, r
    return None


ETIQUETAS_TEMA = {
    "aprobacion": "📥 Ver lo que falta aprobar",
    "cafe": "☕ Tomarnos el café",
    "confirmacion": "✅ Confirmar a mi aprendiz",
    "simulacro": "🎯 Seguir con mi aprendizaje",
}


def _ofrecer(c: _Charla, tema: tuple[str, Any]) -> None:
    """Abre un tema: dice la propuesta y muestra sus botones."""
    tipo, carga = tema
    if tipo == "aprobacion":
        _mostrar_item(c, carga)
    elif tipo == "cafe":
        _ofrecer_cafe(c, carga)
    elif tipo == "confirmacion":
        c.tema("confirmacion", relevo_id=carga["id"])
        c.decir(f"{carga['aprendiz_nombre']} aprobó la prueba de «{carga['saber_nombre']}». 🎯 "
                f"¿Viste a {carga['aprendiz_nombre']} hacer la tarea de verdad?",
                [_b("confirmar_si", "Sí"), _b("confirmar_no", "Todavía no")])
    elif tipo == "simulacro":
        _ofrecer_aprendizaje(c, carga)


def _cerrar_tema(c: _Charla, despedida: str | None = None) -> None:
    """Cierra el tema actual y, si hay otro pendiente, lo ofrece con un botón."""
    c.tema("libre")
    siguiente = _siguiente_tema(c)
    if siguiente:
        c.decir((despedida + " " if despedida else "") + "Hay algo más pendiente. ¿Seguimos?",
                [_b("siguiente", ETIQUETAS_TEMA[siguiente[0]]), _b("libre", "Ahora no")])
    else:
        c.decir((despedida + " " if despedida else "") + "Si necesitas saber algo del trabajo, pregúntame. 🙂")


# ---------------------------------------------------------------------------
# Abrir el chat
# ---------------------------------------------------------------------------

def al_entrar(conn: sqlite3.Connection, persona_id: int) -> None:
    """Al iniciar sesión: los temas pospuestos con «Ahora no» se vuelven a proponer."""
    estado = repositorio.obtener_conversacion(conn, persona_id)
    datos = estado["datos"]
    datos["pospuestos"] = []
    datos.pop("experto_enfocado_id", None)
    repositorio.guardar_conversacion(conn, persona_id, estado["modo"], datos)


def experto_enfocado(conn: sqlite3.Connection, persona_id: int) -> int | None:
    """Id del compañero enfocado actualmente en el directorio, o None (chat general)."""
    return repositorio.obtener_conversacion(conn, persona_id)["datos"].get("experto_enfocado_id")


def enfocar_experto(conn: sqlite3.Connection, persona_id: int, experto_id: int) -> list[dict[str, Any]]:
    """Enfoca el chat en lo que sabe un compañero SIN cambiar la sesión ni el usuario logueado."""
    c = _Charla(conn, persona_id)
    exp = repositorio.obtener_persona(conn, experto_id)
    if exp is None or exp["id"] == persona_id:
        return []
    c.datos["experto_enfocado_id"] = exp["id"]
    c.tema("libre")
    saberes = repositorio.saberes_dominados_persona(conn, exp["id"], nivel_minimo=config.NIVEL_MINIMO_DOMINIO)[:4]
    detalle = _etiqueta_persona(exp)
    etiqueta = f" ({detalle})" if detalle else ""
    if saberes:
        texto = (
            f"Estás consultando lo que sabe **{exp['nombre']}**{etiqueta}. "
            "Pregúntale lo que necesites o elige uno de los temas que maneja:"
        )
        botones = [_b(f"consultar_saber:{s['id']}", _nombre_corto(s["nombre"], 34)) for s in saberes]
    else:
        texto = (
            f"Estás consultando lo que sabe **{exp['nombre']}**{etiqueta}. "
            "Pregúntale lo que necesites sobre su trabajo."
        )
        botones = []
    c.decir(texto, botones)
    return c.guardar()


def limpiar_experto(conn: sqlite3.Connection, persona_id: int) -> list[dict[str, Any]]:
    """Vuelve al chat general (limpia el filtro de experto)."""
    c = _Charla(conn, persona_id)
    c.datos.pop("experto_enfocado_id", None)
    c.tema("libre")
    c.decir("Volviste al **chat general**. Pregúntame lo que necesites o elige una sugerencia:",
            _botones_sugerencias_libre(c))
    return c.guardar()


def iniciar_aporte_libre(conn: sqlite3.Connection, persona_id: int) -> list[dict[str, Any]]:
    """Abre el flujo de captura proactiva («💡 Compartir algo que sé») en modo `aporte_libre`."""
    c = _Charla(conn, persona_id)
    c.datos.pop("experto_enfocado_id", None)
    c.tema("aporte_libre", saber_id=None, mensajes=[])
    c.decir(
        "¡Qué bueno que quieras compartir lo que sabes! 💡 "
        "Cuéntame qué tarea, truco o proceso quieres dejar guardado a tu nombre "
        "(puedes escribirme o mandarme un audio)."
    )
    return c.guardar()


def abrir(conn: sqlite3.Connection, persona_id: int) -> list[dict[str, Any]]:
    """Al abrir el chat: celebraciones nuevas y, si no hay un tema en curso, el tema de mayor prioridad
    (o un saludo con sugerencias). Devuelve los mensajes nuevos del bot."""
    c = _Charla(conn, persona_id)
    _celebraciones(c)
    tema = c.datos.get("tema") or {}
    if c.modo == "aprobacion" and {"tipo": tema.get("tipo"), "id": tema.get("id")} not in _items_aprobacion(c):
        c.tema("libre")   # otro responsable ya lo resolvió: el tema quedó viejo
    if c.modo == "libre":
        tema = _siguiente_tema(c)
        if tema:
            _ofrecer(c, tema)
        elif not repositorio.listar_chat(conn, persona_id, 1):
            c.decir(
                f"¡Hola, {c.nombre}! 👋 Soy el asistente de {config.NOMBRE_APP}. Pregúntame cómo se hace "
                "cualquier tarea de la empresa o elige una de estas ideas para empezar:",
                _botones_sugerencias_libre(c),
            )
    return c.guardar()


def _celebraciones(c: _Charla) -> None:
    """Logros que aún no se le han celebrado a esta persona (relevos completados)."""
    celebrados = c.lista("celebrados")
    for r in repositorio.listar_relevos(c.conn, persona_id=c.yo, estado="completado"):
        if r["id"] in celebrados:
            continue
        celebrados.append(r["id"])
        if r["aprendiz_id"] == c.yo:
            c.decir(f"🎉 ¡Felicitaciones, {c.nombre}! Ya sabes «{r['saber_nombre']}». "
                    f"{r['mentor_nombre']} confirmó que lo haces bien.")
        else:
            _celebrar_mentor(c, r)


def _celebrar_mentor(c: _Charla, r: dict[str, Any]) -> None:
    bono = next((b for b in repositorio.listar_reconocimientos(c.conn, persona_id=c.yo, tipo="bono")
                 if b["relevo_id"] == r["id"]), None)
    texto = f"🏅 ¡Ahora eres **Mentor** de «{r['saber_nombre']}»! Gracias a ti, {r['aprendiz_nombre']} ya sabe hacerlo"
    if bono:
        texto += (f" y la empresa dejó de arriesgar **{calculos.formato_pesos(bono['reduccion_riesgo_cop'])}**. "
                  f"Tu bono: **{calculos.formato_pesos(bono['monto_cop'])}** 💰")
    c.decir(texto + ".", certificado_relevo=r["id"])


# ---------------------------------------------------------------------------
# Responder
# ---------------------------------------------------------------------------

def responder(conn: sqlite3.Connection, persona_id: int, texto: str | None = None, accion: str | None = None,
              etiqueta: str | None = None, audio: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Procesa lo que la persona escribió (`texto`), el botón que pulsó (`accion`, `etiqueta`) o el audio
    que adjuntó (`audio`, ya guardado por core/evidencias.py). Devuelve los mensajes nuevos del bot."""
    c = _Charla(conn, persona_id)
    visible = etiqueta or texto or ("🎙️ (audio)" if audio else "")
    if visible:
        repositorio.agregar_chat(conn, persona_id, "persona", visible)
    try:
        if accion:
            _boton(c, accion)
        else:
            _texto(c, (texto or "").strip(), audio)
    except ErrorSIGCI as e:
        c.decir(f"Uy, no pude hacerlo: {e}")
    return c.guardar()


def _boton(c: _Charla, accion: str) -> None:
    tema = c.datos.get("tema") or {}
    nombre, _, arg = accion.partition(":")
    if nombre == "siguiente":
        siguiente = _siguiente_tema(c)
        if siguiente:
            _ofrecer(c, siguiente)
        else:
            _cerrar_tema(c, "Ya no tienes nada pendiente. 🙌")
    elif nombre == "libre":
        c.tema("libre")
        c.decir("Listo. Aquí estoy si me necesitas.")
    elif nombre in ("sugerencia", "consultar_saber"):
        saber = repositorio.obtener_saber(c.conn, int(arg)) if arg.isdigit() else None
        if saber is None:
            c.decir("No encontré ese tema. Escríbeme tu pregunta y con gusto te ayudo.")
        else:
            _pregunta_libre(c, f"¿Cómo se hace «{saber['nombre']}»?", saber_id_sugerido=saber["id"])
    elif nombre in ("util_si", "util_no"):
        repositorio.marcar_utilidad_consulta(c.conn, c.yo, int(arg), nombre == "util_si")
        c.decir("¡Qué bueno! 🙌" if nombre == "util_si" else
                "Gracias por decirme. Lo anoto para que alguien que sabe lo explique mejor.")
    elif nombre.startswith("aporte"):
        _boton_aporte_libre(c, nombre, tema)
    elif nombre.startswith("cafe"):
        _boton_cafe(c, nombre, tema)
    elif nombre in ("aprobar", "ver", "rechazar", "cob_si", "cob_no"):
        _boton_aprobacion(c, nombre, tema)
    elif nombre in ("confirmar_si", "confirmar_no"):
        _boton_confirmacion(c, nombre, tema)
    elif nombre in ("leer", "prueba", "mas_tarde") or nombre.startswith("op"):
        _boton_simulacro(c, nombre, arg, tema)
    else:
        c.decir("No entendí ese botón. Escríbeme lo que necesitas.")


def _texto(c: _Charla, texto: str, audio: dict[str, Any] | None) -> None:
    tema = c.datos.get("tema") or {}
    if c.modo == "cafe" and (texto or audio):
        _responder_en_cafe(c, tema, texto, audio)
    elif c.modo == "cafe_corrigiendo" and texto:
        nuevo = relevo.corregir_con_ia(c.conn, c.yo, tema["proc_id"], texto)
        c.tema("cafe_revision", relevo_id=tema["relevo_id"], proc_id=nuevo)
        _mostrar_procedimiento(c, nuevo, "Listo, lo ajusté. Así quedó:")
    elif c.modo == "aporte_libre" and (texto or audio):
        _responder_en_aporte_libre(c, tema, texto, audio)
    elif c.modo == "aporte_corrigiendo" and texto:
        nuevo = relevo.corregir_con_ia(c.conn, c.yo, tema["proc_id"], texto)
        c.tema("aporte_revision", saber_id=tema["saber_id"], proc_id=nuevo)
        _mostrar_procedimiento(c, nuevo, "Listo, lo ajusté. Así quedó:", prefijo="aporte")
    elif c.modo == "aprobacion_rechazo" and texto:
        proc = repositorio.obtener_procedimiento(c.conn, tema["proc_id"])
        relevo.devolver_procedimiento(c.conn, c.yo, tema["proc_id"], texto)
        _siguiente_aprobacion(c, f"Listo, le pedí a {proc['autor_nombre']} que lo ajuste. 👍")
    elif texto:
        pendiente = c.modo != "libre"
        _pregunta_libre(c, texto)
        if pendiente:
            c.decir("Cuando quieras, seguimos con lo que teníamos pendiente.",
                    [_b("siguiente", "Seguir"), _b("libre", "Ahora no")])
    elif audio:
        c.decir("Recibí tu audio. 🎙️ Los audios me sirven cuando me cuentas cómo haces una tarea en un café o al compartir algo que sabes.")


# ---------------------------------------------------------------------------
# Modo libre: preguntas al asistente y preguntas del responsable sobre la empresa
# ---------------------------------------------------------------------------

_INTENCIONES = {
    "riesgo": ("riesgo", "arriesg", "perder", "perdida", "plata"),
    "dependencias": ("indispensable", "imprescindible", "depend", "si se va", "solo sabe", "solo uno"),
    "bonos": ("bono", "pagar", "pago"),
    "procesos": ("proceso", "cobertura", "paso mas debil", "pasos"),
    "relevos": ("relevo", "ensenando", "aprendiendo", "como vamos"),
}


def _intencion_gerencia(texto: str) -> str | None:
    t = calculos.normalizar_texto(texto)
    for intencion, claves in _INTENCIONES.items():
        if any(k in t for k in claves):
            return intencion
    return None


def _datos_gerencia(conn: sqlite3.Connection) -> dict[str, Any]:
    b = calculos.indicadores_empresa(conn)
    ev = repositorio.evaluaciones(conn)
    quienes: dict[int, list[str]] = {}
    for d in repositorio.listar_dominios(conn):
        if d["nivel"] >= config.NIVEL_MINIMO_DOMINIO:
            quienes.setdefault(d["saber_id"], []).append(d["persona_nombre"])
    return {
        "balance": b, "relevo": calculos.indicadores_relevo(conn),
        # Formato que espera ia.responder_gerencia (Gemini):
        "saberes": ev, "cobertura_procesos": calculos.cobertura_procesos(conn),
        "pendientes": repositorio.contar_por_validar(conn)["total"],
        "top_riesgo": [{"saber": e["nombre"], "capital_riesgo": e["capital_riesgo"]}
                       for e in calculos.top_capital_riesgo(ev, 3)],
        "indispensables": [{"saber": e["nombre"], "persona": quienes.get(e["id"], ["nadie"])[0],
                            "capital_riesgo": e["capital_riesgo"]}
                           for e in sorted(ev, key=lambda e: -e["capital_riesgo"])
                           if e["dependencia_verificada"] and len(quienes.get(e["id"], [])) <= 1][:3],
        "procesos": [{"proceso": p["nombre"], "documentado_pct": round(p["porcentaje_documentado"]),
                      "paso_mas_debil": (p["paso_mas_debil"] or {}).get("nombre")}
                     for p in calculos.cobertura_procesos(conn)],
    }


def _respuesta_gerencia(c: _Charla, intencion: str, pregunta: str) -> str:
    datos = _datos_gerencia(c.conn)
    if intencion != "dependencias":   # «¿quién es indispensable?» se responde nombrando a las personas (abajo)
        try:
            resp = getattr(relevo.ia(), "responder_gerencia")(pregunta, datos)
            texto = (resp or {}).get("respuesta") or (resp or {}).get("texto")
            if texto:
                return texto
        except Exception:  # noqa: BLE001 — sin la función o sin IA: respuesta corta propia
            pass
    fp, b = calculos.formato_pesos, datos["balance"]
    if intencion == "riesgo":
        top = datos["top_riesgo"][0] if datos["top_riesgo"] else None
        return (f"Hoy la empresa tiene **{fp(b['capital_riesgo_total'])}** en riesgo si se pierde lo que sabe la gente."
                + (f" Lo más expuesto: «{top['saber']}» ({fp(top['capital_riesgo'])})." if top else ""))
    if intencion == "dependencias":
        if not datos["indispensables"]:
            return "Buenas noticias: ningún saber crítico depende de una sola persona. 🙌"
        lineas = [f"- Si se va **{i['persona']}**, nadie más sabe «{i['saber']}» ({fp(i['capital_riesgo'])} en riesgo)."
                  for i in datos["indispensables"]]
        return f"Hay {b['dependencias_verificadas']} saberes críticos que dependen de una sola persona. Los más delicados:\n" + "\n".join(lineas)
    if intencion == "bonos":
        r = datos["relevo"]
        return (f"Bonos por pagar: **{fp(r['bonos_pendientes_cop'])}**. Ya pagados: {fp(r['bonos_pagados_cop'])}. "
                f"Gracias a los relevos, la empresa dejó de arriesgar {fp(r['riesgo_eliminado_cop'])}.")
    if intencion == "procesos":
        if not datos["procesos"]:
            return "Todavía no hay procesos registrados."
        debil = min(datos["procesos"], key=lambda p: p["documentado_pct"])
        return (f"El proceso más desprotegido es «{debil['proceso']}»: {debil['documentado_pct']} % de sus pasos están "
                f"escritos" + (f"; el paso más débil es «{debil['paso_mas_debil']}»." if debil["paso_mas_debil"] else "."))
    r = datos["relevo"]
    return (f"Hay {r['relevos_activos']} relevo(s) en curso y {r['relevos_completados']} completado(s). "
            f"Preguntas sin respuesta: {r['lagunas_abiertas']}.")


def _saber_relacionado(c: _Charla, pregunta: str) -> int | None:
    """El saber más relacionado con una pregunta (IA si está; si no, coincidencia de palabras)."""
    saberes = repositorio.listar_saberes(c.conn)
    try:
        resp = getattr(relevo.ia(), "relacionar_saber")(pregunta, saberes)
        if resp and resp.get("saber_id"):
            return int(resp["saber_id"])
    except Exception:  # noqa: BLE001
        pass
    palabras = {p for p in calculos.normalizar_texto(pregunta).split() if len(p) >= 4}
    mejor, puntos = None, 0
    for s in saberes:
        pasos = " ".join(a["nombre"] for a in repositorio.actividades_de_saber(c.conn, s["id"]))
        bolsa = set(calculos.normalizar_texto(f"{s['nombre']} {s['descripcion'] or ''} {pasos}").split())
        comunes = len(palabras & bolsa)
        if comunes > puntos:
            mejor, puntos = s["id"], comunes
    return mejor


def _experto(c: _Charla, saber_id: int, preferido_id: int | None = None) -> dict[str, Any] | None:
    """Quien más sabe de un saber (nivel >= 2; prioriza al experto enfocado si domina el tema)."""
    candidatos = [d for d in repositorio.listar_dominios(c.conn, saber_id)
                  if d["persona_id"] != c.yo and d["nivel"] >= config.NIVEL_MINIMO_DOMINIO]
    if preferido_id is not None:
        for d in candidatos:
            if d["persona_id"] == preferido_id:
                return d
    return max(candidatos, key=lambda d: (d["nivel"], d["verificado"]), default=None)


def _pregunta_libre(c: _Charla, pregunta: str, saber_id_sugerido: int | None = None) -> None:
    c.tema("libre")
    exp_id = c.datos.get("experto_enfocado_id")
    exp_persona = repositorio.obtener_persona(c.conn, exp_id) if exp_id else None

    intencion = _intencion_gerencia(pregunta) if (c.responsable and exp_persona is None) else None
    if intencion:
        c.decir(_respuesta_gerencia(c, intencion, pregunta), [_b("panel", "Ver en el Panel")])
        return

    validados_lista = repositorio.procedimientos_validados(c.conn)
    historial_reciente = repositorio.listar_chat(c.conn, c.yo, 8)
    resp = relevo._llamar_ia(
        "responder_consulta",
        pregunta,
        validados_lista,
        historial_chat=historial_reciente,
        experto_enfocado=exp_persona,
    )
    if resp.get("es_saludo"):
        c.decir(resp.get("respuesta", "¡Hola! 👋 Pregúntame cómo se hace cualquier tarea de la empresa."))
        return

    fuentes = resp.get("fuentes") or []
    if not resp.get("es_laguna") and fuentes:
        validados = {p["id"]: p for p in validados_lista}
        saber_id = saber_id_sugerido or (validados.get(fuentes[0].get("procedimiento_id")) or {}).get("saber_id")
        cid = repositorio.registrar_consulta(c.conn, c.yo, pregunta, resp.get("respuesta"), fuentes, False, saber_id)
        autores_txt = []
        vistos_a: set[str] = set()
        for f in fuentes:
            nombre_a = (f.get("autor") or "").strip()
            if not nombre_a or nombre_a in vistos_a:
                continue
            vistos_a.add(nombre_a)
            cargo_a = (f.get("autor_cargo") or "").strip()
            autores_txt.append(f"{nombre_a}, {cargo_a}" if cargo_a else nombre_a)
        cuerpo = (resp.get("respuesta") or "").strip()
        pie = f"\n\n_Esto lo explicó {' y '.join(autores_txt)}._" if autores_txt and "Esto lo explicó" not in cuerpo else ""
        c.decir(cuerpo + pie,
                [_b(f"util_si:{cid}", "👍 Me sirvió"), _b(f"util_no:{cid}", "👎 No me sirvió")])
        return

    saber_id = saber_id_sugerido or _saber_relacionado(c, pregunta)
    repositorio.registrar_consulta(c.conn, c.yo, pregunta, resp.get("respuesta"), [], True, saber_id)
    experto = _experto(c, saber_id, preferido_id=exp_id) if saber_id else None
    if experto is None and exp_persona is not None and exp_persona["id"] != c.yo:
        experto = {
            "persona_id": exp_persona["id"],
            "persona_nombre": exp_persona["nombre"],
            "persona_cargo": exp_persona.get("cargo") or "",
        }
    if experto is None:
        c.decir("Todavía no tengo eso documentado y no encuentro a alguien que lo tenga registrado. Se lo cuento al "
                "responsable para que lo averigüe. 🙏")
        return
    if saber_id:
        relevo.crear_relevo_por_pregunta(c.conn, c.yo, saber_id, experto["persona_id"])
    cargo_exp = (experto.get("persona_cargo") or "").strip()
    firma_exp = f"{experto['persona_nombre']} ({cargo_exp})" if cargo_exp else experto["persona_nombre"]
    c.decir(
        f"Todavía no tengo eso documentado, pero **{firma_exp}** es quien más sabe del tema. "
        "Ya le dejé el aviso para preguntarle en su próximo café. 🙌"
    )


# ---------------------------------------------------------------------------
# Café (mentor)
# ---------------------------------------------------------------------------

def _ofrecer_cafe(c: _Charla, r: dict[str, Any]) -> None:
    proc = repositorio.ultimo_procedimiento(c.conn, r["id"])
    if r["estado"] == "procedimiento" and proc and proc["estado"] == "borrador":
        c.tema("cafe_revision", relevo_id=r["id"], proc_id=proc["id"])
        devuelto = relevo.ultimo_comentario_devolucion(c.conn, proc["id"])
        intro = (f"{devuelto['quien']} revisó tu procedimiento de «{r['saber_nombre']}» y te pide esto: "
                 f"«{devuelto['comentario']}». ¿Lo ajustamos?" if devuelto else
                 f"Tienes pendiente revisar tu procedimiento de «{r['saber_nombre']}».")
        _mostrar_procedimiento(c, proc["id"], intro)
        return
    c.tema("cafe_oferta", relevo_id=r["id"])
    c.decir(f"¡Hola, {c.nombre}! ☕ {r['aprendiz_nombre']} necesita aprender «{r['saber_nombre']}» y tú eres "
            "quien más sabe de eso. ¿Me regalas 5 minutos para contarme cómo lo haces?",
            [_b("cafe_si", "Dale"), _b("cafe_no", "Ahora no")])


def _ultima_pregunta(c: _Charla, entrevista_id: int) -> str:
    preguntas = [m for m in repositorio.listar_mensajes(c.conn, entrevista_id) if m["autor"] == "ia"]
    return preguntas[-1]["texto"] if preguntas else "Cuéntame cómo lo haces."


def _boton_cafe(c: _Charla, accion: str, tema: dict[str, Any]) -> None:
    if accion == "cafe_si":
        entrevista = relevo.iniciar_entrevista(c.conn, c.yo, tema["relevo_id"])
        c.tema("cafe", relevo_id=tema["relevo_id"], entrevista_id=entrevista["id"])
        c.decir(_ultima_pregunta(c, entrevista["id"]) +
                "\n\n_Puedes escribirme o mandarme un audio._")
    elif accion == "cafe_no":
        c.lista("pospuestos").append(tema.get("relevo_id"))
        _cerrar_tema(c, "Listo, te lo vuelvo a proponer después. 👍")
    elif accion == "cafe_terminar":
        proc_id = relevo.terminar_entrevista(c.conn, c.yo, tema["entrevista_id"])
        c.tema("cafe_revision", relevo_id=tema["relevo_id"], proc_id=proc_id)
        _mostrar_procedimiento(c, proc_id, "¡Gracias por el café! ☕ Esto es lo que entendí:")
    elif accion == "cafe_bien":
        relevo.aprobar_procedimiento(c.conn, c.yo, tema["proc_id"])
        r = repositorio.obtener_relevo(c.conn, tema["relevo_id"])
        _cerrar_tema(c, f"¡Gracias, {c.nombre}! 🙌 Quedó con tu nombre. Se lo paso a un responsable para que lo "
                        f"revise y después {r['aprendiz_nombre']} podrá estudiarlo.")
    elif accion == "cafe_corregir":
        c.tema("cafe_corrigiendo", relevo_id=tema["relevo_id"], proc_id=tema["proc_id"])
        c.decir("Claro. Escríbeme qué cambio y lo ajusto.")


def _tiene_respuesta_tecnica(mensajes: list[dict[str, Any]]) -> bool:
    """True si al menos un mensaje de la persona contiene explicación técnica real."""
    try:
        fn = getattr(relevo.ia(), "es_respuesta_tecnica")
        return any(m.get("autor") == "persona" and fn(str(m.get("texto") or "")) for m in mensajes)
    except Exception:  # noqa: BLE001
        return any(m.get("autor") == "persona" and str(m.get("texto") or "").strip() for m in mensajes)


def _responder_en_cafe(c: _Charla, tema: dict[str, Any], texto: str, audio: dict[str, Any] | None) -> None:
    resp = relevo.agregar_mensaje(c.conn, c.yo, tema["entrevista_id"], texto or "(respondió con un audio)", audio)
    mensajes_ent = repositorio.listar_mensajes(c.conn, tema["entrevista_id"])
    puede_terminar = bool(audio) or _tiene_respuesta_tecnica(mensajes_ent)
    botones = [_b("cafe_terminar", "Ya terminé, arma el procedimiento")] if puede_terminar else []
    c.decir(resp["pregunta"], botones)


def _mostrar_procedimiento(c: _Charla, proc_id: int, intro: str, prefijo: str = "cafe") -> None:
    proc = repositorio.obtener_procedimiento(c.conn, proc_id)
    c.decir(f"{intro}\n\n---\n\n{proc['contenido_md']}\n\n---\n\n¿Quedó bien?",
            [_b(f"{prefijo}_bien", "Quedó bien"), _b(f"{prefijo}_corregir", "Corregir")])


# ---------------------------------------------------------------------------
# Aporte libre («💡 Compartir algo que sé»)
# ---------------------------------------------------------------------------

def _titulo_saber_libre(texto: str) -> str:
    limpio = " ".join((texto or "").strip().split())
    if len(limpio) <= 75:
        return limpio[:1].upper() + limpio[1:] if limpio else "Conocimiento operativo"
    return limpio[:72].rstrip() + "…"


def _responder_en_aporte_libre(c: _Charla, tema: dict[str, Any], texto: str, audio: dict[str, Any] | None) -> None:
    contenido = (texto or "").strip() or "(respondió con un audio)"
    mensajes = list(tema.get("mensajes") or [])
    saber_id = tema.get("saber_id")

    if audio:
        repositorio.registrar_evidencia(c.conn, c.yo, audio, saber_id=saber_id)

    mensajes.append({"autor": "persona", "texto": contenido})

    es_util = bool(audio) or _tiene_respuesta_tecnica([{"autor": "persona", "texto": contenido}])
    if saber_id is None and es_util:
        saber_id = _saber_relacionado(c, contenido)
        if saber_id is None:
            saber_id = repositorio.crear_saber(
                c.conn,
                c.yo,
                {
                    "nombre": _titulo_saber_libre(contenido),
                    "area": (c.persona or {}).get("area") or "General",
                    "componente": "humano",
                    "criticidad": 3,
                },
                nota="Creado desde aporte voluntario en el chat",
            )

    if saber_id is not None:
        saber_ctx = relevo._saber_para_ia(c.conn, saber_id)
    else:
        saber_ctx = {
            "codigo": "",
            "nombre": "lo que quieres compartir",
            "area": (c.persona or {}).get("area") or "General",
            "descripcion": "Aporte voluntario de conocimiento",
            "actividades_pendientes": [],
        }

    resp = relevo._llamar_ia("siguiente_pregunta", saber_ctx, mensajes, [])
    pregunta_ia = (resp.get("texto") or "").strip() or "Cuéntame qué detalles clave o errores comunes debe cuidar alguien nuevo."
    mensajes.append({"autor": "ia", "texto": pregunta_ia})
    c.tema("aporte_libre", saber_id=saber_id, mensajes=mensajes)

    puede_terminar = saber_id is not None and (bool(audio) or _tiene_respuesta_tecnica(mensajes))
    botones = [_b("aporte_terminar", "Ya terminé, arma el procedimiento")] if puede_terminar else []
    c.decir(pregunta_ia, botones)


def _boton_aporte_libre(c: _Charla, accion: str, tema: dict[str, Any]) -> None:
    if accion == "aporte_terminar":
        saber_id = tema.get("saber_id")
        mensajes = list(tema.get("mensajes") or [])
        if saber_id is None or not mensajes:
            c.decir("Cuéntame primero un poco sobre la tarea o truco antes de armar el procedimiento.")
            return
        saber_ctx = relevo._saber_para_ia(c.conn, saber_id)
        resp = relevo._llamar_ia("generar_procedimiento", saber_ctx, c.nombre, mensajes)
        contenido = (resp.get("contenido_md") or "").strip()
        proc_id = relevo.crear_procedimiento_libre(
            c.conn, c.yo, saber_id, contenido, modo_ia=str(resp.get("modo") or "sin_internet")
        )
        c.tema("aporte_revision", saber_id=saber_id, proc_id=proc_id)
        _mostrar_procedimiento(c, proc_id, "¡Gracias por compartir! 💡 Esto es lo que entendí:", prefijo="aporte")
    elif accion == "aporte_bien":
        relevo.aprobar_procedimiento(c.conn, c.yo, tema["proc_id"])
        _cerrar_tema(
            c,
            f"¡Gracias, {c.nombre}! 🙌 Quedó guardado a tu nombre y se lo pasé a un responsable para aprobarlo.",
        )
    elif accion == "aporte_corregir":
        c.tema("aporte_corrigiendo", saber_id=tema["saber_id"], proc_id=tema["proc_id"])
        c.decir("Claro. Escríbeme qué cambio y lo ajusto.")


# ---------------------------------------------------------------------------
# Aprobaciones (responsables)
# ---------------------------------------------------------------------------

def _mostrar_item(c: _Charla, item: dict[str, Any]) -> None:
    if item["tipo"] == "procedimiento":
        proc = repositorio.obtener_procedimiento(c.conn, item["id"])
        c.tema("aprobacion", tipo="procedimiento", id=item["id"])
        c.decir(f"📥 {proc['autor_nombre']} documentó «{proc['saber_nombre']}». ¿Lo apruebas?",
                [_b("aprobar", "Aprobar"), _b("ver", "Ver"), _b("rechazar", "Rechazar")])
    else:
        cob = next(x for x in repositorio.listar_coberturas(c.conn) if x["id"] == item["id"])
        c.tema("aprobacion", tipo="cobertura", id=item["id"])
        texto = (f"📍 Lo que explicó {cob['persona_nombre']} cubre el paso «{cob['actividad_nombre']}» del proceso "
                 f"«{cob['proceso_nombre']}». ¿Lo confirmas?")
        if cob["fragmento"]:
            texto += f"\n\n> {cob['fragmento']}"
        c.decir(texto, [_b("cob_si", "Sí, lo explica"), _b("cob_no", "No")])


def _siguiente_aprobacion(c: _Charla, intro: str) -> None:
    items = _items_aprobacion(c)
    if items:
        c.decir(intro)
        _mostrar_item(c, items[0])
    else:
        _cerrar_tema(c, intro + " Ya no tienes nada pendiente por aprobar. 🙌")


def _boton_aprobacion(c: _Charla, accion: str, tema: dict[str, Any]) -> None:
    if accion == "ver":
        proc = repositorio.obtener_procedimiento(c.conn, tema["id"])
        c.decir(f"Esto escribió {proc['autor_nombre']}:\n\n---\n\n{proc['contenido_md']}\n\n---\n\n¿Lo apruebas?",
                [_b("aprobar", "Aprobar"), _b("rechazar", "Rechazar")])
    elif accion == "aprobar":
        proc = repositorio.obtener_procedimiento(c.conn, tema["id"])
        res = relevo.validar_procedimiento(c.conn, c.yo, tema["id"])
        antes, despues = res["antes"]["capital_riesgo_total"], res["despues"]["capital_riesgo_total"]
        _siguiente_aprobacion(c, f"✅ Aprobado. «{proc['saber_nombre']}» ya quedó escrito y {proc['autor_nombre']} "
                                 f"recibió el crédito. El riesgo de la empresa bajó de {calculos.formato_pesos(antes)} "
                                 f"a {calculos.formato_pesos(despues)}.")
    elif accion == "rechazar":
        proc = repositorio.obtener_procedimiento(c.conn, tema["id"])
        c.tema("aprobacion_rechazo", proc_id=tema["id"])
        c.decir(f"¿Qué le digo a {proc['autor_nombre']} que ajuste?")
    elif accion == "cob_si":
        repositorio.confirmar_cobertura(c.conn, c.yo, tema["id"])
        _siguiente_aprobacion(c, "📍 Listo, ese paso del proceso ya quedó respaldado.")
    elif accion == "cob_no":
        c.lista("descartadas").append(tema["id"])
        _siguiente_aprobacion(c, "Entendido, no lo cuento.")


# ---------------------------------------------------------------------------
# Confirmación del mentor
# ---------------------------------------------------------------------------

def _boton_confirmacion(c: _Charla, accion: str, tema: dict[str, Any]) -> None:
    r = repositorio.obtener_relevo(c.conn, tema["relevo_id"])
    if accion == "confirmar_no":
        c.lista("pospuestos").append(r["id"])
        _cerrar_tema(c, f"Listo. Cuando veas a {r['aprendiz_nombre']} hacerlo, me cuentas.")
        return
    relevo.confirmar_mentor(c.conn, c.yo, r["id"])
    r = repositorio.obtener_relevo(c.conn, r["id"])
    c.lista("celebrados").append(r["id"])
    _celebrar_mentor(c, r)
    _cerrar_tema(c)


# ---------------------------------------------------------------------------
# Aprendizaje y simulacro (aprendiz)
# ---------------------------------------------------------------------------

def _ofrecer_aprendizaje(c: _Charla, r: dict[str, Any]) -> None:
    proc = next(iter(repositorio.listar_procedimientos(c.conn, relevo_id=r["id"], estado="validado")), None)
    if proc and proc["id"] not in c.lista("leidos"):
        c.tema("lectura", relevo_id=r["id"], proc_id=proc["id"])
        c.decir(f"¡Hola, {c.nombre}! 📘 Ya está listo lo que {r['mentor_nombre']} explicó sobre «{r['saber_nombre']}». "
                "¿Lo leemos?", [_b("leer", "Leer"), _b("mas_tarde", "Más tarde")])
        return
    intentos = repositorio.listar_simulacros(c.conn, r["id"])
    c.tema("simulacro_oferta", relevo_id=r["id"])
    otra = " otra vez" if intentos and intentos[0]["respuestas"] is not None else ""
    c.decir(f"¿Te hago 5 preguntas rápidas{otra} sobre «{r['saber_nombre']}»? 🎯",
            [_b("prueba", "Dale"), _b("leer", "Leer primero"), _b("mas_tarde", "Más tarde")])


def _mostrar_pregunta(c: _Charla, sim: dict[str, Any], indice: int) -> None:
    p = sim["preguntas"][indice]
    c.decir(f"**Pregunta {indice + 1} de {len(sim['preguntas'])}.** {p['pregunta']}",
            [_b(f"op:{i}", op) for i, op in enumerate(p["opciones"])])


def _boton_simulacro(c: _Charla, accion: str, arg: str, tema: dict[str, Any]) -> None:
    r = repositorio.obtener_relevo(c.conn, tema["relevo_id"]) if tema.get("relevo_id") else None
    if r is None:
        c.decir("Ese tema ya se cerró. Escríbeme si necesitas algo.")
        return
    if accion == "mas_tarde":
        c.lista("pospuestos").append(r["id"])
        _cerrar_tema(c, "Listo, seguimos después. 📘")
    elif accion == "leer":
        proc = next(iter(repositorio.listar_procedimientos(c.conn, relevo_id=r["id"], estado="validado")), None)
        if proc and proc["id"] not in c.lista("leidos"):
            c.lista("leidos").append(proc["id"])
        c.tema("simulacro_oferta", relevo_id=r["id"])
        c.decir(f"Esto explicó {r['mentor_nombre']}:\n\n---\n\n{proc['contenido_md'] if proc else ''}\n\n---\n\n"
                "Cuando te sientas listo, ¿te hago 5 preguntas rápidas? 🎯",
                [_b("prueba", "Dale"), _b("mas_tarde", "Más tarde")])
    elif accion == "prueba":
        sim_id = relevo.pedir_simulacro(c.conn, c.yo, r["id"])
        sim = repositorio.listar_simulacros(c.conn, r["id"])[0]
        c.tema("simulacro", relevo_id=r["id"], simulacro_id=sim_id, respuestas=[])
        _mostrar_pregunta(c, sim, 0)
    elif accion == "op":
        respuestas = list(tema.get("respuestas") or []) + [int(arg)]
        sim = repositorio.listar_simulacros(c.conn, r["id"])[0]
        if len(respuestas) < len(sim["preguntas"]):
            c.tema("simulacro", relevo_id=r["id"], simulacro_id=tema["simulacro_id"], respuestas=respuestas)
            _mostrar_pregunta(c, sim, len(respuestas))
            return
        res = relevo.responder_simulacro(c.conn, c.yo, tema["simulacro_id"], respuestas)
        pct = calculos.formato_porcentaje(res["puntaje"] * 100, 0)
        if res["aprobado"]:
            _cerrar_tema(c, f"🎉 ¡Aprobaste con {pct}! Le voy a pedir a {r['mentor_nombre']} que confirme que te vio "
                            "hacerlo.")
        else:
            c.tema("simulacro_oferta", relevo_id=r["id"])
            c.decir(f"Sacaste {pct} y se necesita {round(config.UMBRAL_SIMULACRO * 100)} %. No pasa nada: ¿lo "
                    "repasamos y lo intentas otra vez?",
                    [_b("leer", "Leer otra vez"), _b("prueba", "Intentar de nuevo"), _b("mas_tarde", "Más tarde")])


# ---------------------------------------------------------------------------
# Chat de Especialistas (estilo WhatsApp corporativo) + Documentación en vivo
# ---------------------------------------------------------------------------

def historial_contacto(
    conn: sqlite3.Connection, persona_id: int, contacto_id: int, limite: int = 80
) -> list[dict[str, Any]]:
    """Mensajes persistidos en SQLite para la conversación con un especialista específico."""
    todos = repositorio.listar_chat(conn, persona_id, limite=400)
    filtrados = [m for m in todos if (m.get("extra") or {}).get("contacto_id") == contacto_id]
    return filtrados[-limite:]


def conversar_con_especialista(
    conn: sqlite3.Connection, persona_id: int, contacto_id: int, texto: str
) -> dict[str, Any]:
    """Envía un mensaje a un especialista, obtiene respuesta IA por rol y persiste ambos turnos en SQLite."""
    from core import especialistas

    limpio = (texto or "").strip()
    if not limpio:
        return {"autor": "bot", "texto": "", "botones": [], "extra": {"contacto_id": contacto_id}}

    contacto = repositorio.obtener_persona(conn, contacto_id)
    if contacto is None:
        raise ErrorSIGCI("El especialista seleccionado no existe.")
    if repositorio.obtener_persona(conn, persona_id) is None:
        # Sesión de una base anterior (p. ej. tras recrear la demo): sin esto el INSERT falla por llave foránea.
        raise ErrorSIGCI("Tu sesión es de una versión anterior de la base. Recarga la página para continuar.")
    perfil = especialistas.perfil_especialista(contacto)

    hist = historial_contacto(conn, persona_id, contacto_id, limite=10)
    repositorio.agregar_chat(conn, persona_id, "persona", limpio, [], {"contacto_id": contacto_id})

    from core import base_oficial, cerebro, ia as modulo_ia

    validados = repositorio.procedimientos_validados(conn)
    directa = None if modulo_ia.es_saludo_o_vacio(limpio) else cerebro.respuesta_confirmada_similar(conn, contacto_id, limpio)
    if directa:
        # Pregunta casi igual a una respuesta ya CONFIRMADA en el Cerebro: se responde directamente con ella.
        resp = {"respuesta": (modulo_ia.formatear_markdown(directa["texto_vigente"])
                              + f"\n\n_📌 {cerebro.cita(directa)}._"),
                "fuentes": [], "fichas": directa.get("fichas") or [], "uso_interno": True, "es_saludo": False,
                "origen": "cerebro_directo", "modo": "cerebro"}
    else:
        resp = relevo._llamar_ia(
            "responder_como_especialista", limpio, perfil, validados, historial_chat=hist,
            conocimiento_cerebro=cerebro.conocimiento_para_ia(conn, contacto_id, limpio),
            fichas_oficiales=base_oficial.buscar(base_oficial.agente_id_de(contacto.get("nombre")), limpio),
        )
    texto_bot = (resp.get("respuesta") or "").strip() or perfil["guia_referencia"]
    uso_interno = bool(resp.get("uso_interno", False))
    es_saludo = bool(resp.get("es_saludo", False))
    fuentes = resp.get("fuentes") or []
    fuera_de_area = bool(resp.get("fuera_de_area", False))
    origen = resp.get("origen") or ("cerebro" if uso_interno else "general")

    consulta_id = None
    if not es_saludo and not fuera_de_area:  # saludos y redirecciones no son respuestas que validar
        saberes_exp = repositorio.saberes_dominados_persona(conn, contacto_id, nivel_minimo=2)
        saber_id = None
        if fuentes:
            por_id = {p["id"]: p for p in validados}
            saber_id = (por_id.get(fuentes[0].get("procedimiento_id")) or {}).get("saber_id")
        if saber_id is None and directa:
            saber_id = directa.get("saber_id")
        if saber_id is None and saberes_exp:
            saber_id = saberes_exp[0]["id"]
        # Respuesta COMPLETA (antes se cortaba a 500 letras) y pendiente de validación: aparece en 🔔 Pendientes.
        # Es vacío (laguna) si no la respaldó el conocimiento propio de la empresa.
        consulta_id = repositorio.registrar_consulta(
            conn, persona_id, limpio, texto_bot, fuentes, origen not in ("cerebro", "cerebro_directo"), saber_id,
            especialista_id=contacto_id, origen=origen, fichas=resp.get("fichas") or [], heredar_de=directa,
        )

    extra = {
        "contacto_id": contacto_id,
        "consulta_id": consulta_id,
        "uso_interno": uso_interno,
        "es_saludo": es_saludo,
        "fuera_de_area": fuera_de_area,
        "redirigir_a": resp.get("redirigir_a"),
        "origen": origen,
        "modo": resp.get("modo", "sin_internet"),
    }
    repositorio.agregar_chat(conn, persona_id, "bot", texto_bot, [], extra)
    return {"autor": "bot", "texto": texto_bot, "botones": [], "extra": extra}


def documentar_proceso_en_vivo(
    conn: sqlite3.Connection,
    autor_id: int,
    texto: str,
    saber_id: int | None = None,
    audio: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Genera un procedimiento con autoría del especialista y lo deja EN CUARENTENA (pendiente de validación):
    el chat no lo usa hasta que alguien lo apruebe en 🔔 Pendientes."""
    autor = repositorio.obtener_persona(conn, autor_id)
    if autor is None:
        raise ErrorSIGCI("El especialista autor no existe.")
    contenido_entrada = (texto or "").strip()
    if not contenido_entrada and not audio:
        raise ErrorSIGCI("Describe el proceso por texto o adjunta un audio.")

    if saber_id is None:
        c_tmp = _Charla(conn, autor_id)
        saber_id = _saber_relacionado(c_tmp, contenido_entrada) if contenido_entrada else None
        if saber_id is None:
            saberes_autor = repositorio.saberes_dominados_persona(conn, autor_id, nivel_minimo=2)
            if saberes_autor:
                saber_id = saberes_autor[0]["id"]
            else:
                saber_id = repositorio.crear_saber(
                    conn,
                    autor_id,
                    {
                        "nombre": _titulo_saber_libre(contenido_entrada or f"Procedimiento de {autor['area']}"),
                        "area": autor.get("area") or "General",
                        "componente": "estructural",
                        "criticidad": 4,
                    },
                    nota="Creado desde «Documentar un proceso»",
                )

    if audio:
        repositorio.registrar_evidencia(conn, autor_id, audio, saber_id=saber_id)

    saber_ctx = relevo._saber_para_ia(conn, saber_id)
    mensajes_ia = [
        {"autor": "ia", "texto": f"Cuéntame paso a paso cómo ejecutas «{saber_ctx['nombre']}»."},
        {"autor": "persona", "texto": contenido_entrada or "(explicación grabada en audio)"},
    ]
    gen = relevo._llamar_ia("generar_procedimiento", saber_ctx, autor["nombre"], mensajes_ia)
    contenido_md = (gen.get("contenido_md") or "").strip()
    proc_id = relevo.crear_procedimiento_libre(
        conn, autor_id, saber_id, contenido_md, modo_ia=str(gen.get("modo") or "sin_internet")
    )
    # Cuarentena obligatoria ("cero basura en la IA"): el autor lo firma y queda pendiente de validación.
    # Nadie lo valida aquí: solo «✅ Aprobar» en 🔔 Pendientes lo vuelve respaldo oficial del chat.
    relevo.aprobar_procedimiento(conn, autor_id, proc_id)
    antes = despues = repositorio.balance(conn)

    saber = repositorio.obtener_saber(conn, saber_id)
    return {
        "proc_id": proc_id,
        "saber_id": saber_id,
        "saber_nombre": saber["nombre"],
        "saber_codigo": saber["codigo"],
        "autor_nombre": autor["nombre"],
        "contenido_md": contenido_md,
        "validado": False,
        "estado": "pendiente_validacion",
        "antes": antes,
        "despues": despues,
    }
