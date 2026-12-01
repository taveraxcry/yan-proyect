"""Única puerta de escritura a la base de datos.

Cada escritura se hace en una transacción (`with conn:`) que incluye su entrada en la
bitácora: o quedan las dos, o ninguna. Aquí no se borra nada; corregir es escribir
de nuevo, y la bitácora guarda el antes y el después.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from core import auth, bitacora, calculos, config


class ErrorSIGCI(Exception):
    """Error de regla de negocio, con un mensaje listo para mostrar en pantalla."""


# ---------------------------------------------------------------------------
# Utilidades internas
# ---------------------------------------------------------------------------

def _fila(conn: sqlite3.Connection, tabla: str, id_: int) -> dict[str, Any] | None:
    """Una fila de `tabla` por id, como dict (None si no existe)."""
    r = conn.execute(f"SELECT * FROM {tabla} WHERE id = ?", (id_,)).fetchone()
    return dict(r) if r else None


def _insertar(conn: sqlite3.Connection, tabla: str, datos: dict[str, Any]) -> int:
    """INSERT de `datos` en `tabla`; devuelve el id nuevo. Solo se usa dentro de una transacción."""
    columnas = ", ".join(datos)
    marcas = ", ".join("?" for _ in datos)
    cur = conn.execute(f"INSERT INTO {tabla} ({columnas}) VALUES ({marcas})", tuple(datos.values()))
    return cur.lastrowid


def _actualizar(conn: sqlite3.Connection, tabla: str, id_: int, cambios: dict[str, Any]) -> None:
    """UPDATE de `cambios` en la fila `id_` de `tabla`. Solo se usa dentro de una transacción."""
    asignaciones = ", ".join(f"{c} = ?" for c in cambios)
    conn.execute(f"UPDATE {tabla} SET {asignaciones} WHERE id = ?", (*cambios.values(), id_))


def _diferencias(actual: dict[str, Any], cambios: dict[str, Any]) -> tuple[dict, dict]:
    # Un texto vacío equivale a "sin dato" (None): no cuenta como cambio.
    """Compara la fila actual con los cambios y devuelve (antes, despues) solo de lo que cambia."""
    for k, v in list(cambios.items()):
        if isinstance(v, str) and not v.strip():
            cambios[k] = None
    antes = {k: actual.get(k) for k in cambios if actual.get(k) != cambios[k]}
    despues = {k: cambios[k] for k in antes}
    return antes, despues


def _log(conn: sqlite3.Connection, actor_id: int | None, accion: str, entidad: str, entidad_id: int | None,
         antes: dict[str, Any] | None = None, despues: dict[str, Any] | None = None,
         nota: str | None = None) -> int:
    """Atajo para registrar en la bitácora con el detalle estándar {antes, despues, nota}."""
    return bitacora.registrar(conn, actor_id, accion, entidad, entidad_id,
                              bitacora.detalle(antes, despues, nota))


# ---------------------------------------------------------------------------
# Empresa
# ---------------------------------------------------------------------------
CAMPOS_EMPRESA = ("nombre", "sector", "descripcion", "num_empleados", "valor_hora", "costo_dia_parada",
                  "porcentaje_bono", "groq_api_key")


def _enmascarar_empresa(datos: dict[str, Any]) -> dict[str, Any]:
    """Oculta la clave de Groq antes de escribir en la bitácora inmutable."""
    if "groq_api_key" not in datos:
        return datos
    copia = dict(datos)
    copia["groq_api_key"] = "(configurada)" if copia["groq_api_key"] else "(sin clave)"
    return copia


def obtener_empresa(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """La empresa registrada (la app maneja una sola), o None."""
    r = conn.execute("SELECT * FROM empresa ORDER BY id LIMIT 1").fetchone()
    return dict(r) if r else None


def crear_empresa(conn: sqlite3.Connection, persona_id: int | None, datos: dict[str, Any],
                  nota: str | None = None) -> int:
    """Crea la empresa y lo registra en la bitácora."""
    datos = {k: v for k, v in datos.items() if k in CAMPOS_EMPRESA}
    if not str(datos.get("nombre", "")).strip():
        raise ErrorSIGCI("El nombre de la empresa es obligatorio.")
    with conn:
        id_ = _insertar(conn, "empresa", datos)
        _log(conn, persona_id, "crear", "empresa", id_, None, _enmascarar_empresa(datos), nota)
    return id_


def actualizar_empresa(conn: sqlite3.Connection, persona_id: int, datos: dict[str, Any]) -> None:
    """Actualiza la (única) empresa. Si no existe, la crea."""
    actual = obtener_empresa(conn)
    if actual is None:
        crear_empresa(conn, persona_id, datos)
        return
    cambios = {k: v for k, v in datos.items() if k in CAMPOS_EMPRESA}
    antes, despues = _diferencias(actual, cambios)
    if not despues:
        return
    with conn:
        _actualizar(conn, "empresa", actual["id"], despues)
        _log(conn, persona_id, "modificar", "empresa", actual["id"],
             _enmascarar_empresa(antes), _enmascarar_empresa(despues))


# ---------------------------------------------------------------------------
# Personas
# ---------------------------------------------------------------------------
CAMPOS_PERSONA = ("nombre", "cargo", "area", "rol", "autoriza_datos", "activo")


def listar_personas(conn: sqlite3.Connection, solo_activas: bool = True) -> list[dict[str, Any]]:
    """Personas ordenadas por nombre (por defecto, solo las activas)."""
    sql = "SELECT * FROM persona" + (" WHERE activo = 1" if solo_activas else "") + " ORDER BY nombre"
    return [dict(r) for r in conn.execute(sql).fetchall()]


def obtener_persona(conn: sqlite3.Connection, persona_id: int) -> dict[str, Any] | None:
    """Una persona por id (con su pin_hash), o None."""
    return _fila(conn, "persona", persona_id)


def _normalizar_persona(datos: dict[str, Any]) -> dict[str, Any]:
    """Deja solo los campos permitidos y valida el rol."""
    limpio = {k: v for k, v in datos.items() if k in CAMPOS_PERSONA}
    for k in ("autoriza_datos", "activo"):
        if k in limpio:
            limpio[k] = int(bool(limpio[k]))
    if "rol" in limpio and limpio["rol"] not in ("responsable", "colaborador"):
        raise ErrorSIGCI("El rol debe ser 'responsable' o 'colaborador'.")
    if "nombre" in limpio:
        limpio["nombre"] = str(limpio["nombre"]).strip()
    return limpio


def crear_persona(conn: sqlite3.Connection, persona_id_actor: int | None, datos: dict[str, Any],
                  nota: str | None = None) -> int:
    """datos: nombre, cargo, area, rol, pin (4 dígitos), autoriza_datos."""
    limpio = _normalizar_persona(datos)
    limpio.setdefault("rol", "colaborador")
    if not limpio.get("nombre"):
        raise ErrorSIGCI("El nombre es obligatorio.")
    pin = str(datos.get("pin", ""))
    if not auth.pin_valido(pin):
        raise ErrorSIGCI("El PIN debe tener exactamente 4 dígitos.")
    with conn:
        id_ = _insertar(conn, "persona", {**limpio, "pin_hash": auth.hash_pin(pin)})
        _log(conn, persona_id_actor, "crear", "persona", id_, None, limpio, nota)
    return id_


def actualizar_persona(conn: sqlite3.Connection, persona_id_actor: int, persona_id: int,
                       datos: dict[str, Any]) -> None:
    """Cambia datos de una persona. Si `datos` trae "pin", también cambia el PIN."""
    pin = datos.get("pin")
    cambios = _normalizar_persona(datos)
    actual = obtener_persona(conn, persona_id)
    if actual is None:
        raise ErrorSIGCI("La persona no existe.")
    deja_de_ser_responsable = actual["rol"] == "responsable" and actual["activo"] and (
        cambios.get("rol", "responsable") != "responsable" or not cambios.get("activo", 1))
    if deja_de_ser_responsable:
        otros = conn.execute(
            "SELECT COUNT(*) FROM persona WHERE rol = 'responsable' AND activo = 1 AND id <> ?", (persona_id,)
        ).fetchone()[0]
        if otros == 0:
            raise ErrorSIGCI("Debe quedar al menos un responsable activo: asigna primero el rol a otra persona.")
    antes, despues = _diferencias(actual, cambios)
    if pin:
        if not auth.pin_valido(str(pin)):
            raise ErrorSIGCI("El PIN debe tener exactamente 4 dígitos.")
        antes["pin"], despues["pin"] = "(oculto)", "(cambiado)"
    if not despues:
        return
    with conn:
        columnas = {k: v for k, v in despues.items() if k != "pin"}
        if pin:
            columnas["pin_hash"] = auth.hash_pin(str(pin))
        _actualizar(conn, "persona", persona_id, columnas)
        _log(conn, persona_id_actor, "modificar", "persona", persona_id, antes, despues)


def autenticar(conn: sqlite3.Connection, persona_id: int, pin: str) -> dict[str, Any] | None:
    """La persona si está activa y el PIN coincide; si no, None."""
    p = obtener_persona(conn, persona_id)
    if p and p["activo"] and auth.verificar_pin(pin, p["pin_hash"]):
        return p
    return None


# ---------------------------------------------------------------------------
# Saberes
# ---------------------------------------------------------------------------
CAMPOS_SABER = (
    "codigo", "nombre", "descripcion", "area", "componente", "criticidad",
    "horas_aprendizaje", "dias_parada", "nivel_doc_declarado", "estado",
)


def listar_saberes(conn: sqlite3.Connection, solo_activos: bool = True) -> list[dict[str, Any]]:
    """Saberes ordenados por código (por defecto, solo los activos)."""
    sql = "SELECT * FROM saber" + (" WHERE estado = 'activo'" if solo_activos else "") + " ORDER BY codigo"
    return [dict(r) for r in conn.execute(sql).fetchall()]


def obtener_saber(conn: sqlite3.Connection, saber_id: int) -> dict[str, Any] | None:
    """Un saber por id, o None."""
    return _fila(conn, "saber", saber_id)


def siguiente_codigo_saber(conn: sqlite3.Connection) -> str:
    """Siguiente código libre con formato SAB-001."""
    r = conn.execute("SELECT codigo FROM saber WHERE codigo LIKE 'SAB-%' ORDER BY codigo DESC LIMIT 1").fetchone()
    numero = int(r["codigo"].split("-")[1]) + 1 if r else 1
    return f"SAB-{numero:03d}"


def crear_saber(conn: sqlite3.Connection, persona_id: int | None, datos: dict[str, Any],
                nota: str | None = None) -> int:
    """Crea un saber (con nivel de documentación verificado en 0) y lo registra en la bitácora."""
    datos = {k: v for k, v in datos.items() if k in CAMPOS_SABER}
    if not str(datos.get("nombre", "")).strip():
        raise ErrorSIGCI("El nombre del saber es obligatorio.")
    datos["nombre"] = datos["nombre"].strip()
    if not datos.get("codigo"):
        datos["codigo"] = siguiente_codigo_saber(conn)
    # El nivel verificado nunca se fija al crear: solo cambia al validar una evidencia.
    datos["nivel_doc_verificado"] = 0
    datos["creado_por"] = persona_id
    try:
        with conn:
            id_ = _insertar(conn, "saber", datos)
            _log(conn, persona_id, "crear", "saber", id_, None, datos, nota)
    except sqlite3.IntegrityError as e:
        raise ErrorSIGCI(f"No se pudo crear el saber (¿código repetido?): {e}") from e
    return id_


def actualizar_saber(conn: sqlite3.Connection, persona_id: int, saber_id: int, datos: dict[str, Any]) -> None:
    """Corrige datos de un saber guardando antes y después. Nunca cambia el nivel verificado."""
    if "nivel_doc_verificado" in datos:
        raise ErrorSIGCI("El nivel verificado solo cambia al validar una evidencia.")
    cambios = {k: v for k, v in datos.items() if k in CAMPOS_SABER and k != "codigo"}
    antes, despues = _diferencias(obtener_saber(conn, saber_id), cambios)
    if not despues:
        return
    try:
        with conn:
            _actualizar(conn, "saber", saber_id, despues)
            _log(conn, persona_id, "modificar", "saber", saber_id, antes, despues)
    except sqlite3.IntegrityError as e:
        raise ErrorSIGCI(f"No se pudo guardar: {e}") from e



def buscar_saberes(conn: sqlite3.Connection, texto: str) -> set[int]:
    """Ids de los saberes activos que coinciden con `texto` (RF-20).

    Busca, sin importar tildes ni mayúsculas, en código, nombre, descripción, área, tipo de saber
    y nombres de las personas que lo dominan. Cada palabra del texto debe aparecer en algún campo.
    """
    palabras = calculos.normalizar_texto(texto).split()
    if not palabras:
        return {s["id"] for s in listar_saberes(conn)}
    personas: dict[int, list[str]] = {}
    for d in conn.execute(
        "SELECT d.saber_id, p.nombre FROM dominio d JOIN persona p ON p.id = d.persona_id"
    ).fetchall():
        personas.setdefault(d["saber_id"], []).append(d["nombre"])
    encontrados = set()
    for s in listar_saberes(conn):
        campos = [s["codigo"], s["nombre"], s["descripcion"], s["area"], s["componente"],
                  config.COMPONENTES_CORTO.get(s["componente"] or "", ""), *personas.get(s["id"], [])]
        bolsa = " ".join(calculos.normalizar_texto(c) for c in campos)
        if all(pal in bolsa for pal in palabras):
            encontrados.add(s["id"])
    return encontrados


# ---------------------------------------------------------------------------
# Dominio (quién sabe qué)
# ---------------------------------------------------------------------------

def listar_dominios(conn: sqlite3.Connection, saber_id: int | None = None) -> list[dict[str, Any]]:
    """Niveles de las personas (de un saber o de todos), con nombre y cargo."""
    sql = (
        "SELECT d.*, p.nombre AS persona_nombre, p.cargo AS persona_cargo "
        "FROM dominio d JOIN persona p ON p.id = d.persona_id"
    )
    params: tuple = ()
    if saber_id is not None:
        sql += " WHERE d.saber_id = ?"
        params = (saber_id,)
    sql += " ORDER BY d.nivel DESC, p.nombre"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def obtener_dominio(conn: sqlite3.Connection, saber_id: int, persona_id: int) -> dict[str, Any] | None:
    """El nivel de una persona en un saber, o None."""
    r = conn.execute(
        "SELECT * FROM dominio WHERE saber_id = ? AND persona_id = ?", (saber_id, persona_id)
    ).fetchone()
    return dict(r) if r else None


def asignar_dominio(
    conn: sqlite3.Connection, persona_id_actor: int | None, saber_id: int, persona_id: int, nivel: int,
    nota: str | None = None,
) -> int:
    """Nivel declarado de una persona en un saber (lo asigna el responsable).

    Si el nivel ya está verificado, no se cambia a mano: se cambia validando un aporte.
    """
    if not 0 <= nivel <= 4:
        raise ErrorSIGCI("El nivel debe estar entre 0 y 4.")
    actual = obtener_dominio(conn, saber_id, persona_id)
    if actual is not None and actual["nivel"] == nivel:
        return actual["id"]
    if actual is not None and actual["verificado"]:
        raise ErrorSIGCI("Este nivel ya está verificado. Para cambiarlo, valida un aporte con evidencia.")
    persona = obtener_persona(conn, persona_id)
    if persona is None:
        raise ErrorSIGCI("La persona no existe.")
    with conn:
        if actual is None:
            id_ = _insertar(conn, "dominio", {"saber_id": saber_id, "persona_id": persona_id, "nivel": nivel})
            _log(conn, persona_id_actor, "crear", "dominio", id_, None,
                 {"saber_id": saber_id, "persona_id": persona_id, "persona": persona["nombre"], "nivel": nivel}, nota)
            return id_
        conn.execute(
            "UPDATE dominio SET nivel = ?, actualizado_en = CURRENT_TIMESTAMP WHERE id = ?",
            (nivel, actual["id"]),
        )
        _log(conn, persona_id_actor, "modificar", "dominio", actual["id"],
             {"persona": persona["nombre"], "nivel": actual["nivel"]},
             {"persona": persona["nombre"], "nivel": nivel}, nota)
        return actual["id"]


# ---------------------------------------------------------------------------
# Aportes y evidencias
# ---------------------------------------------------------------------------

def listar_aportes(
    conn: sqlite3.Connection, estado: str | None = None, persona_id: int | None = None,
    saber_id: int | None = None,
) -> list[dict[str, Any]]:
    """Aportes con nombre de la persona y del saber, filtrables por estado, persona o saber."""
    sql = (
        "SELECT a.*, p.nombre AS persona_nombre, s.codigo AS saber_codigo, s.nombre AS saber_nombre "
        "FROM aporte a JOIN persona p ON p.id = a.persona_id LEFT JOIN saber s ON s.id = a.saber_id WHERE 1=1"
    )
    params: list[Any] = []
    for campo, valor in (("a.estado", estado), ("a.persona_id", persona_id), ("a.saber_id", saber_id)):
        if valor is not None:
            sql += f" AND {campo} = ?"
            params.append(valor)
    sql += " ORDER BY a.id DESC"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def contar_pendientes(conn: sqlite3.Connection) -> int:
    """Cuántos aportes están en revisión."""
    return conn.execute("SELECT COUNT(*) FROM aporte WHERE estado = 'en_revision'").fetchone()[0]


def contar_por_validar(conn: sqlite3.Connection) -> dict[str, int]:
    """Lo que espera revisión de un responsable: aportes en revisión y evidencias sueltas sin comprobar."""
    aportes = contar_pendientes(conn)
    evidencias = len(evidencias_sueltas_por_validar(conn))
    procedimientos = conn.execute(
        "SELECT COUNT(*) FROM procedimiento WHERE estado = 'aprobado_autor'").fetchone()[0]
    return {"aportes": aportes, "evidencias": evidencias, "procedimientos": procedimientos,
            "total": aportes + evidencias + procedimientos}


def descartar_archivos_sin_registrar(metas: list[dict[str, Any]]) -> None:
    """Borra del disco archivos ya guardados que NO llegaron a registrarse en la base.

    Se usa cuando un aporte falla a mitad de camino (por ejemplo, el segundo archivo está dañado):
    así no quedan archivos sueltos. Nunca toca archivos que tengan fila en `evidencia`.
    """
    for meta in metas:
        ruta = meta.get("ruta")
        if ruta:
            (config.DATA_DIR / ruta).unlink(missing_ok=True)


def listar_evidencias(conn: sqlite3.Connection, saber_id: int | None = None,
                      aporte_id: int | None = None) -> list[dict[str, Any]]:
    """Evidencias con quién las subió y el estado del aporte, filtrables por saber o aporte."""
    sql = (
        "SELECT e.*, p.nombre AS subido_por_nombre, a.estado AS aporte_estado "
        "FROM evidencia e LEFT JOIN persona p ON p.id = e.subido_por "
        "LEFT JOIN aporte a ON a.id = e.aporte_id WHERE 1=1"
    )
    params: list[Any] = []
    if saber_id is not None:
        sql += " AND e.saber_id = ?"
        params.append(saber_id)
    if aporte_id is not None:
        sql += " AND e.aporte_id = ?"
        params.append(aporte_id)
    sql += " ORDER BY e.id DESC"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def guardar_texto(codigo_saber: str | None, texto: str) -> dict[str, Any]:
    """Guarda el texto de un aporte como archivo .txt, para que tenga huella SHA-256 verificable."""
    import hashlib
    import uuid
    from datetime import datetime

    carpeta = config.EVIDENCIAS_DIR / (codigo_saber or config.CARPETA_SIN_SABER)
    carpeta.mkdir(parents=True, exist_ok=True)
    ruta = carpeta / f"{datetime.now():%Y%m%d_%H%M%S}_{uuid.uuid4().hex[:8]}.txt"
    datos = texto.encode("utf-8")
    ruta.write_bytes(datos)
    return {
        "tipo_archivo": "texto",
        "nombre_original": "descripcion.txt",
        "ruta": ruta.relative_to(config.DATA_DIR).as_posix(),
        "sha256": hashlib.sha256(datos).hexdigest(),
        "tamano_bytes": len(datos),
    }


def texto_de_evidencia(evidencia: dict[str, Any]) -> str:
    """Contenido de una evidencia de tipo texto ('' si el archivo no está)."""
    ruta = config.DATA_DIR / (evidencia.get("ruta") or "")
    return ruta.read_text(encoding="utf-8") if evidencia.get("ruta") and ruta.is_file() else ""


def _insertar_evidencia(conn: sqlite3.Connection, persona_id: int | None, saber_id: int | None,
                        aporte_id: int | None, meta: dict[str, Any]) -> int:
    """Inserta una evidencia con soporte 'soportado' y registra 'adjuntar' (sin commit)."""
    datos = {
        "saber_id": saber_id, "aporte_id": aporte_id,
        "tipo_archivo": meta["tipo_archivo"], "nombre_original": meta.get("nombre_original"),
        "ruta": meta.get("ruta"), "sha256": meta.get("sha256"), "tamano_bytes": meta.get("tamano_bytes"),
        "soporte": "soportado", "subido_por": persona_id,
    }
    id_ = _insertar(conn, "evidencia", datos)
    _log(conn, persona_id, "adjuntar", "evidencia", id_, None, datos)
    return id_


def registrar_evidencia(conn: sqlite3.Connection, persona_id: int, meta: dict[str, Any],
                        saber_id: int | None = None, aporte_id: int | None = None) -> int:
    """Inserta en `evidencia` un archivo ya guardado por core/evidencias.py y lo registra."""
    with conn:
        return _insertar_evidencia(conn, persona_id, saber_id, aporte_id, meta)


def registrar_aporte(
    conn: sqlite3.Connection, persona_id: int, tipo: str, descripcion: str,
    saber_id: int | None = None, archivos: list[dict[str, Any]] | None = None,
) -> int:
    """Crea un aporte "En revisión" con sus evidencias, todo en una transacción.

    `archivos` son los dict que devuelve core/evidencias.py (ya guardados en disco).
    Si no trae archivos, el texto de la descripción se guarda como evidencia de texto.
    """
    if tipo not in config.TIPOS_APORTE:
        raise ErrorSIGCI("Elige qué quieres compartir.")
    if not descripcion or not descripcion.strip():
        raise ErrorSIGCI("Cuéntanos con tus palabras qué quieres compartir.")
    archivos = list(archivos or [])
    saber = obtener_saber(conn, saber_id) if saber_id else None
    if not archivos:
        archivos = [guardar_texto(saber["codigo"] if saber else None, descripcion.strip())]
    datos = {"persona_id": persona_id, "tipo": tipo, "descripcion": descripcion.strip(), "saber_id": saber_id}
    with conn:
        aporte_id = _insertar(conn, "aporte", datos)
        _log(conn, persona_id, "crear", "aporte", aporte_id, None, {**datos, "estado": "en_revision"})
        for meta in archivos:
            _insertar_evidencia(conn, persona_id, saber_id, aporte_id, meta)
    return aporte_id


def obtener_aporte(conn: sqlite3.Connection, aporte_id: int) -> dict[str, Any] | None:
    """Un aporte por id, o None."""
    return _fila(conn, "aporte", aporte_id)


def evidencias_sueltas_por_validar(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Evidencias sin aporte (p. ej. de acciones de mejora) que aún no están verificadas."""
    sql = (
        "SELECT e.*, p.nombre AS subido_por_nombre, s.codigo AS saber_codigo, s.nombre AS saber_nombre "
        "FROM evidencia e LEFT JOIN persona p ON p.id = e.subido_por LEFT JOIN saber s ON s.id = e.saber_id "
        "WHERE e.aporte_id IS NULL AND e.soporte = 'soportado' "
        "AND e.id NOT IN (SELECT evidencia_id FROM procedimiento WHERE evidencia_id IS NOT NULL) "
        "AND e.id NOT IN (SELECT evidencia_id FROM mensaje WHERE evidencia_id IS NOT NULL) ORDER BY e.id"
    )
    return [dict(r) for r in conn.execute(sql).fetchall()]


# ---------------------------------------------------------------------------
# Validar y rechazar (solo responsable, nunca lo propio)
# ---------------------------------------------------------------------------

def _exigir_validador(conn: sqlite3.Connection, validador_id: int, autores: set[int | None]) -> None:
    """Lanza ErrorSIGCI si quien valida no es responsable o si es autor de lo que valida."""
    validador = obtener_persona(conn, validador_id)
    if not validador or validador["rol"] != "responsable":
        raise ErrorSIGCI("Solo un responsable puede validar o rechazar.")
    if validador_id in autores:
        raise ErrorSIGCI("Nadie valida lo que subió: este aporte debe revisarlo otro responsable.")


def validar_aporte(
    conn: sqlite3.Connection, validador_id: int, aporte_id: int, cambio: dict[str, Any],
) -> dict[str, Any]:
    """Valida un aporte: aplica UN cambio verificado y marca sus evidencias como verificadas.

    cambio = {"tipo": "dominio", "persona_id": int, "nivel": 0-4, ["saber_id"]}
           | {"tipo": "documentacion", "nivel": 0-3, ["saber_id"]}
    Devuelve {"antes": balance, "despues": balance} para mostrar el efecto.
    """
    aporte = obtener_aporte(conn, aporte_id)
    if aporte is None:
        raise ErrorSIGCI("El aporte no existe.")
    if aporte["estado"] != "en_revision":
        raise ErrorSIGCI("Este aporte ya fue revisado.")
    evidencias = listar_evidencias(conn, aporte_id=aporte_id)
    _exigir_validador(conn, validador_id, {aporte["persona_id"], *(e["subido_por"] for e in evidencias)})
    if not evidencias:
        raise ErrorSIGCI("El aporte no tiene evidencias para validar.")

    saber_id = aporte["saber_id"] or cambio.get("saber_id")
    saber = obtener_saber(conn, saber_id) if saber_id else None
    if saber is None:
        raise ErrorSIGCI("Elige a qué saber corresponde este aporte.")
    nivel = int(cambio.get("nivel", -1))
    nota = f"Validado con el aporte #{aporte_id}"
    balance_antes = balance(conn)

    with conn:
        if aporte["saber_id"] is None:
            conn.execute("UPDATE aporte SET saber_id = ? WHERE id = ?", (saber_id, aporte_id))
            conn.execute("UPDATE evidencia SET saber_id = ? WHERE aporte_id = ?", (saber_id, aporte_id))
            _log(conn, validador_id, "modificar", "aporte", aporte_id, {"saber_id": None},
                 {"saber_id": saber_id, "saber": saber["codigo"]})

        if cambio.get("tipo") == "dominio":
            if not 0 <= nivel <= 4:
                raise ErrorSIGCI("El nivel de dominio debe estar entre 0 y 4.")
            persona = obtener_persona(conn, cambio.get("persona_id"))
            if persona is None:
                raise ErrorSIGCI("Elige la persona cuyo nivel cambia.")
            actual = obtener_dominio(conn, saber_id, persona["id"])
            if actual is None:
                dom_id = _insertar(conn, "dominio", {"saber_id": saber_id, "persona_id": persona["id"],
                                                     "nivel": nivel, "verificado": 1})
                antes = {"persona": persona["nombre"], "nivel": None, "verificado": 0}
            else:
                dom_id = actual["id"]
                conn.execute("UPDATE dominio SET nivel = ?, verificado = 1, actualizado_en = CURRENT_TIMESTAMP "
                             "WHERE id = ?", (nivel, dom_id))
                antes = {"persona": persona["nombre"], "nivel": actual["nivel"], "verificado": actual["verificado"]}
            _log(conn, validador_id, "validar", "dominio", dom_id, antes,
                 {"persona": persona["nombre"], "nivel": nivel, "verificado": 1}, nota)
            resumen = {"cambio": "dominio", "persona": persona["nombre"], "nivel": nivel}

        elif cambio.get("tipo") == "documentacion":
            if not 0 <= nivel <= 3:
                raise ErrorSIGCI("El nivel de documentación debe estar entre 0 y 3.")
            antes = {"nivel_doc_declarado": saber["nivel_doc_declarado"],
                     "nivel_doc_verificado": saber["nivel_doc_verificado"]}
            despues = {"nivel_doc_declarado": max(saber["nivel_doc_declarado"], nivel),
                       "nivel_doc_verificado": nivel}
            _actualizar(conn, "saber", saber_id, despues)
            _log(conn, validador_id, "validar", "saber", saber_id, antes, despues, nota)
            resumen = {"cambio": "documentacion", "nivel": nivel}
        else:
            raise ErrorSIGCI("Elige qué cambia: el nivel de una persona o la documentación del saber.")

        for e in evidencias:
            conn.execute("UPDATE evidencia SET soporte = 'verificado' WHERE id = ?", (e["id"],))
            _log(conn, validador_id, "validar", "evidencia", e["id"], {"soporte": e["soporte"]},
                 {"soporte": "verificado"}, nota)
        conn.execute("UPDATE aporte SET estado = 'validado' WHERE id = ?", (aporte_id,))
        _log(conn, validador_id, "validar", "aporte", aporte_id, {"estado": "en_revision"},
             {"estado": "validado", **resumen})

    return {"antes": balance_antes, "despues": balance(conn)}


def rechazar_aporte(conn: sqlite3.Connection, validador_id: int, aporte_id: int, comentario: str) -> None:
    """Devuelve un aporte con comentario obligatorio; no cambia ningún indicador."""
    aporte = obtener_aporte(conn, aporte_id)
    if aporte is None:
        raise ErrorSIGCI("El aporte no existe.")
    if aporte["estado"] != "en_revision":
        raise ErrorSIGCI("Este aporte ya fue revisado.")
    evidencias = listar_evidencias(conn, aporte_id=aporte_id)
    _exigir_validador(conn, validador_id, {aporte["persona_id"], *(e["subido_por"] for e in evidencias)})
    if not comentario or not comentario.strip():
        raise ErrorSIGCI("Escribe un comentario para que la persona sepa qué mejorar.")
    with conn:
        conn.execute("UPDATE aporte SET estado = 'rechazado', comentario_revision = ? WHERE id = ?",
                     (comentario.strip(), aporte_id))
        _log(conn, validador_id, "rechazar", "aporte", aporte_id, {"estado": "en_revision"},
             {"estado": "rechazado", "comentario": comentario.strip()})


def validar_evidencia(conn: sqlite3.Connection, validador_id: int, evidencia_id: int) -> None:
    """Marca como verificada una evidencia suelta (sin aporte), p. ej. de una acción de mejora."""
    e = _fila(conn, "evidencia", evidencia_id)
    if e is None:
        raise ErrorSIGCI("La evidencia no existe.")
    if e["soporte"] == "verificado":
        return
    _exigir_validador(conn, validador_id, {e["subido_por"]})
    with conn:
        conn.execute("UPDATE evidencia SET soporte = 'verificado' WHERE id = ?", (evidencia_id,))
        _log(conn, validador_id, "validar", "evidencia", evidencia_id, {"soporte": e["soporte"]},
             {"soporte": "verificado"})


# ---------------------------------------------------------------------------
# Lecturas combinadas para los cálculos
# ---------------------------------------------------------------------------

def evaluaciones(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Indicadores de cada saber activo (el cálculo lo hace core/calculos.py)."""
    empresa = obtener_empresa(conn) or {"valor_hora": 0, "costo_dia_parada": 0}
    dominios_por_saber: dict[int, list] = {}
    for d in listar_dominios(conn):
        dominios_por_saber.setdefault(d["saber_id"], []).append(d)
    return [
        calculos.evaluar_saber(s, dominios_por_saber.get(s["id"], []),
                               empresa["valor_hora"], empresa["costo_dia_parada"])
        for s in listar_saberes(conn)
    ]


def acciones_para_ahorro(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Acciones de mejora con la marca `evidencia_verificada` para calcular el ahorro."""
    sql = (
        "SELECT a.*, (e.soporte = 'verificado') AS evidencia_verificada "
        "FROM accion_mejora a LEFT JOIN evidencia e ON e.id = a.evidencia_id"
    )
    return [dict(r) for r in conn.execute(sql).fetchall()]


def balance(conn: sqlite3.Connection) -> dict[str, Any]:
    """Los indicadores de la empresa (declarados y verificados) calculados por core/calculos.py."""
    return calculos.balance(evaluaciones(conn), acciones_para_ahorro(conn))


def es_piloto(conn: sqlite3.Connection) -> bool:
    """True si los datos son del piloto (para mostrar la etiqueta 'Datos ilustrativos').

    Usa la marca que deja el seed en la bitácora (inmutable), así la etiqueta no desaparece
    aunque se cambie el nombre de la empresa; también reconoce el nombre del piloto.
    """
    if not obtener_empresa(conn):
        return False
    marca = conn.execute(
        "SELECT 1 FROM bitacora WHERE entidad = 'empresa' AND accion = 'crear' AND detalle LIKE ? LIMIT 1",
        ("%Carga del piloto%",),
    ).fetchone()
    return marca is not None


# ---------------------------------------------------------------------------
# Relevo: pacto, consultas y lecturas (las escrituras del ciclo están en core/relevo.py)
# ---------------------------------------------------------------------------

def ahora_colombia() -> str:
    """Fecha y hora actual de Colombia en texto ISO (para fecha_pacto)."""
    from datetime import datetime, timedelta, timezone

    return datetime.now(timezone(timedelta(hours=config.ZONA_HORARIA_HORAS))).strftime("%Y-%m-%d %H:%M:%S")


def aceptar_pacto(conn: sqlite3.Connection, persona_id: int) -> None:
    """La persona acepta el pacto (Ley 1581 de 2012): se guarda la fecha y queda en la bitácora."""
    persona = obtener_persona(conn, persona_id)
    if persona is None:
        raise ErrorSIGCI("La persona no existe.")
    if persona.get("acepta_pacto"):
        return
    fecha = ahora_colombia()
    with conn:
        _actualizar(conn, "persona", persona_id, {"acepta_pacto": 1, "fecha_pacto": fecha})
        _log(conn, persona_id, "modificar", "persona", persona_id,
             {"acepta_pacto": 0}, {"acepta_pacto": 1, "fecha_pacto": fecha},
             "Aceptó el pacto de Relevo (Ley 1581 de 2012)")


def registrar_consulta(
    conn: sqlite3.Connection, persona_id: int, pregunta: str, respuesta: str | None,
    fuentes: list[dict[str, Any]] | None, es_laguna: bool, saber_id: int | None,
    especialista_id: int | None = None, origen: str | None = None,
    fichas: list[dict[str, Any]] | None = None, heredar_de: dict[str, Any] | None = None,
) -> int:
    """Guarda una pregunta con la respuesta COMPLETA del agente, sus fuentes y el especialista consultado.

    Toda respuesta nace «pendiente de validación» (aparece en 🔔 Pendientes). Excepción: si se respondió
    directamente con una respuesta ya confirmada del Cerebro (`heredar_de`), nace confirmada y la referencia.
    origen: 'cerebro_directo' | 'cerebro' | 'base_oficial' | 'general'.
    """
    import json

    if not pregunta or not pregunta.strip():
        raise ErrorSIGCI("Escribe tu pregunta.")
    datos = {
        "persona_id": persona_id, "pregunta": pregunta.strip(), "respuesta": respuesta,
        "fuentes_json": json.dumps(fuentes or [], ensure_ascii=False), "es_laguna": int(bool(es_laguna)),
        "saber_id": saber_id, "especialista_id": especialista_id, "origen": origen,
        "fichas_json": json.dumps(fichas or [], ensure_ascii=False), "estado_validacion": "pendiente",
    }
    if heredar_de:
        datos.update({"estado_validacion": "confirmada", "respuesta_base_id": heredar_de["id"],
                      "validado_por": heredar_de.get("validado_por"), "validado_en": heredar_de.get("validado_en"),
                      "confirmado_por": heredar_de.get("confirmado_por"),
                      "confirmado_en": heredar_de.get("confirmado_en")})
    with conn:
        id_ = _insertar(conn, "consulta", datos)
        _log(conn, persona_id, "crear", "consulta", id_, None,
             {"pregunta": datos["pregunta"], "es_laguna": datos["es_laguna"], "saber_id": saber_id,
              "especialista_id": especialista_id, "origen": origen, "estado_validacion": datos["estado_validacion"],
              "respuesta_base_id": datos.get("respuesta_base_id")},
             "Respondida con una respuesta confirmada del Cerebro" if heredar_de else None)
    return id_


def marcar_utilidad_consulta(conn: sqlite3.Connection, persona_id: int, consulta_id: int, util: bool) -> None:
    """La persona dice si la respuesta le sirvió. Si no sirvió, la consulta queda como laguna."""
    actual = _fila(conn, "consulta", consulta_id)
    if actual is None:
        raise ErrorSIGCI("La consulta no existe.")
    if actual["persona_id"] != persona_id:
        raise ErrorSIGCI("Solo quien hizo la pregunta puede calificar la respuesta.")
    cambios = {"util": int(bool(util))}
    if not util:
        cambios["es_laguna"] = 1
    antes, despues = _diferencias(actual, cambios)
    if not despues:
        return
    with conn:
        _actualizar(conn, "consulta", consulta_id, despues)
        _log(conn, persona_id, "modificar", "consulta", consulta_id, antes, despues)


def lagunas_abiertas(conn: sqlite3.Connection, saber_id: int | None = None) -> list[dict[str, Any]]:
    """Preguntas que el Asistente no pudo responder y que ningún procedimiento validado ha cubierto."""
    sql = ("SELECT c.*, p.nombre AS persona_nombre, s.codigo AS saber_codigo, s.nombre AS saber_nombre, "
           "s.area AS saber_area, pe.nombre AS especialista_nombre "
           "FROM consulta c LEFT JOIN persona p ON p.id = c.persona_id LEFT JOIN saber s ON s.id = c.saber_id "
           "LEFT JOIN persona pe ON pe.id = c.especialista_id "
           "WHERE c.es_laguna = 1 AND c.atendida = 0")
    params: tuple = ()
    if saber_id is not None:
        sql += " AND c.saber_id = ?"
        params = (saber_id,)
    return [dict(r) for r in conn.execute(sql + " ORDER BY c.id", params).fetchall()]


def marcar_laguna_atendida(
    conn: sqlite3.Connection,
    actor_id: int | None,
    consulta_id: int,
    nota: str = "Atendida o descartada desde Bandeja de Pendientes",
) -> None:
    """Marca una consulta sin respaldo (laguna) como atendida y registra el cambio en bitácora."""
    actual = _fila(conn, "consulta", consulta_id)
    if actual is None:
        raise ErrorSIGCI("La consulta no existe.")
    if actual.get("atendida"):
        return
    with conn:
        _actualizar(conn, "consulta", consulta_id, {"atendida": 1})
        _log(conn, actor_id, "modificar", "consulta", consulta_id, {"atendida": 0}, {"atendida": 1}, nota)


def listar_consultas(conn: sqlite3.Connection, persona_id: int | None = None) -> list[dict[str, Any]]:
    """Consultas al Asistente (más recientes primero), opcionalmente de una persona."""
    if persona_id is None:
        filas = conn.execute("SELECT * FROM consulta ORDER BY id DESC").fetchall()
    else:
        filas = conn.execute("SELECT * FROM consulta WHERE persona_id = ? ORDER BY id DESC", (persona_id,)).fetchall()
    return [dict(r) for r in filas]


def listar_consultas_detalladas(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Consultas con nombre/cargo del especialista, saber relacionado y estado de respaldo."""
    sql = (
        "SELECT c.*, "
        "p.nombre AS persona_nombre, "
        "pe.nombre AS especialista_nombre, pe.cargo AS especialista_cargo, pe.area AS especialista_area, "
        "s.codigo AS saber_codigo, s.nombre AS saber_nombre "
        "FROM consulta c "
        "LEFT JOIN persona p ON p.id = c.persona_id "
        "LEFT JOIN persona pe ON pe.id = c.especialista_id "
        "LEFT JOIN saber s ON s.id = c.saber_id "
        "ORDER BY c.id DESC"
    )
    salida = []
    for r in conn.execute(sql).fetchall():
        d = dict(r)
        d["estado_respaldo"] = "Sin documentar" if d.get("es_laguna") else "Respaldado"
        salida.append(d)
    return salida


_SQL_RELEVO = (
    "SELECT r.*, s.codigo AS saber_codigo, s.nombre AS saber_nombre, "
    "m.nombre AS mentor_nombre, a.nombre AS aprendiz_nombre "
    "FROM relevo r JOIN saber s ON s.id = r.saber_id JOIN persona m ON m.id = r.mentor_id "
    "JOIN persona a ON a.id = r.aprendiz_id"
)


def obtener_relevo(conn: sqlite3.Connection, relevo_id: int) -> dict[str, Any] | None:
    """Un relevo con nombres de saber, mentor y aprendiz, o None."""
    r = conn.execute(_SQL_RELEVO + " WHERE r.id = ?", (relevo_id,)).fetchone()
    return dict(r) if r else None


def listar_relevos(conn: sqlite3.Connection, persona_id: int | None = None, saber_id: int | None = None,
                   estado: str | None = None) -> list[dict[str, Any]]:
    """Relevos (más recientes primero), filtrables por persona (como mentor o aprendiz), saber o estado."""
    sql, params = _SQL_RELEVO + " WHERE 1=1", []
    if persona_id is not None:
        sql += " AND (r.mentor_id = ? OR r.aprendiz_id = ?)"
        params += [persona_id, persona_id]
    if saber_id is not None:
        sql += " AND r.saber_id = ?"
        params.append(saber_id)
    if estado is not None:
        sql += " AND r.estado = ?"
        params.append(estado)
    return [dict(r) for r in conn.execute(sql + " ORDER BY r.id DESC", params).fetchall()]


def entrevista_de_relevo(conn: sqlite3.Connection, relevo_id: int) -> dict[str, Any] | None:
    """La entrevista (café) más reciente de un relevo, o None."""
    r = conn.execute("SELECT * FROM entrevista WHERE relevo_id = ? ORDER BY id DESC LIMIT 1", (relevo_id,)).fetchone()
    return dict(r) if r else None


def listar_mensajes(conn: sqlite3.Connection, entrevista_id: int) -> list[dict[str, Any]]:
    """Mensajes del café en orden, con la ruta del audio si lo hay."""
    sql = ("SELECT m.*, e.ruta AS audio_ruta, e.tipo_archivo AS audio_tipo FROM mensaje m "
           "LEFT JOIN evidencia e ON e.id = m.evidencia_id WHERE m.entrevista_id = ? ORDER BY m.id")
    return [dict(r) for r in conn.execute(sql, (entrevista_id,)).fetchall()]


_SQL_PROC = (
    "SELECT pr.*, s.codigo AS saber_codigo, s.nombre AS saber_nombre, "
    "p.nombre AS autor_nombre, p.cargo AS autor_cargo, p.area AS autor_area "
    "FROM procedimiento pr JOIN saber s ON s.id = pr.saber_id LEFT JOIN persona p ON p.id = pr.autor_id"
)


def obtener_procedimiento(conn: sqlite3.Connection, procedimiento_id: int) -> dict[str, Any] | None:
    """Un procedimiento (una versión) con nombres de saber y autor, o None."""
    r = conn.execute(_SQL_PROC + " WHERE pr.id = ?", (procedimiento_id,)).fetchone()
    return dict(r) if r else None


def listar_procedimientos(conn: sqlite3.Connection, saber_id: int | None = None, relevo_id: int | None = None,
                          estado: str | None = None) -> list[dict[str, Any]]:
    """Versiones de procedimientos (más recientes primero), filtrables por saber, relevo o estado."""
    sql, params = _SQL_PROC + " WHERE 1=1", []
    for campo, valor in (("pr.saber_id", saber_id), ("pr.relevo_id", relevo_id), ("pr.estado", estado)):
        if valor is not None:
            sql += f" AND {campo} = ?"
            params.append(valor)
    return [dict(r) for r in conn.execute(sql + " ORDER BY pr.id DESC", params).fetchall()]


def ultimo_procedimiento(conn: sqlite3.Connection, relevo_id: int) -> dict[str, Any] | None:
    """La versión más reciente del procedimiento de un relevo, o None."""
    lista = listar_procedimientos(conn, relevo_id=relevo_id)
    return lista[0] if lista else None


def procedimientos_validados(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Última versión validada de cada saber: {id, saber_id, saber, autor, contenido_md}
    (+ codigo, autor_id, autor_cargo, autor_area, version). Es la base de conocimiento del Asistente."""
    vistos: set[int] = set()
    resultado = []
    # Quién validó cada procedimiento y cuándo (de la bitácora): para citar «Según lo validado por X el …»
    validaciones: dict[int, dict[str, Any]] = {}
    for r in conn.execute(
            "SELECT b.entidad_id, b.fecha_hora, p.nombre FROM bitacora b LEFT JOIN persona p ON p.id = b.persona_id "
            "WHERE b.entidad = 'procedimiento' AND b.accion = 'validar' ORDER BY b.id").fetchall():
        validaciones[r[0]] = {"validado_por_nombre": r[2], "validado_en": r[1]}
    for p in listar_procedimientos(conn, estado="validado"):  # de la más reciente a la más antigua
        if p["saber_id"] in vistos:
            continue
        vistos.add(p["saber_id"])
        resultado.append({
            "id": p["id"], "saber_id": p["saber_id"], "saber": p["saber_nombre"], "codigo": p["saber_codigo"],
            "autor": p["autor_nombre"], "autor_id": p["autor_id"],
            "autor_cargo": p.get("autor_cargo") or "", "autor_area": p.get("autor_area") or "",
            "version": p["version"], "contenido_md": p["contenido_md"], "estado": p["estado"],
            **validaciones.get(p["id"], {"validado_por_nombre": None, "validado_en": None}),
        })
    return resultado


def listar_simulacros(conn: sqlite3.Connection, relevo_id: int) -> list[dict[str, Any]]:
    """Intentos de simulacro de un relevo (más recientes primero), con preguntas y respuestas decodificadas."""
    import json

    filas = []
    for r in conn.execute("SELECT * FROM simulacro WHERE relevo_id = ? ORDER BY id DESC", (relevo_id,)).fetchall():
        d = dict(r)
        d["preguntas"] = json.loads(d["preguntas_json"] or "[]")
        d["respuestas"] = json.loads(d["respuestas_json"]) if d["respuestas_json"] else None
        filas.append(d)
    return filas


def listar_reconocimientos(conn: sqlite3.Connection, persona_id: int | None = None,
                           estado: str | None = None, tipo: str | None = None) -> list[dict[str, Any]]:
    """Bonos y títulos de mentor, con nombres de persona, saber y aprendiz."""
    sql = ("SELECT rc.*, p.nombre AS persona_nombre, s.codigo AS saber_codigo, s.nombre AS saber_nombre, "
           "a.nombre AS aprendiz_nombre FROM reconocimiento rc JOIN persona p ON p.id = rc.persona_id "
           "LEFT JOIN relevo r ON r.id = rc.relevo_id LEFT JOIN saber s ON s.id = r.saber_id "
           "LEFT JOIN persona a ON a.id = r.aprendiz_id WHERE 1=1")
    params: list[Any] = []
    for campo, valor in (("rc.persona_id", persona_id), ("rc.estado", estado), ("rc.tipo", tipo)):
        if valor is not None:
            sql += f" AND {campo} = ?"
            params.append(valor)
    return [dict(r) for r in conn.execute(sql + " ORDER BY rc.id DESC", params).fetchall()]


def logros_persona(conn: sqlite3.Connection, persona_id: int) -> dict[str, Any]:
    """Logros: {titulos, bonos, saberes_aprendidos, procedimientos_autor, personas_formadas} (+ total_bonos_cop)."""
    recon = listar_reconocimientos(conn, persona_id=persona_id)
    titulos = [{"saber": r["saber_nombre"], "codigo": r["saber_codigo"], "aprendiz": r["aprendiz_nombre"],
                "fecha": r["creado_en"]} for r in recon if r["tipo"] == "titulo_mentor"]
    bonos = [{"id": r["id"], "saber": r["saber_nombre"], "codigo": r["saber_codigo"],
              "monto_cop": r["monto_cop"] or 0, "reduccion_riesgo_cop": r["reduccion_riesgo_cop"] or 0,
              "estado": r["estado"], "fecha": r["creado_en"]} for r in recon if r["tipo"] == "bono"]
    completados = listar_relevos(conn, persona_id=persona_id, estado="completado")
    aprendidos = [{"saber": r["saber_nombre"], "codigo": r["saber_codigo"], "mentor": r["mentor_nombre"],
                   "fecha": r["completado_en"]} for r in completados if r["aprendiz_id"] == persona_id]
    formadas = sorted({r["aprendiz_nombre"] for r in completados if r["mentor_id"] == persona_id})
    autor = [p for p in procedimientos_validados(conn) if p["autor_id"] == persona_id]
    return {
        "titulos": titulos, "bonos": bonos, "saberes_aprendidos": aprendidos,
        "procedimientos_autor": autor, "personas_formadas": formadas,
        "total_bonos_cop": sum(b["monto_cop"] for b in bonos),
    }


def datos_relevo(conn: sqlite3.Connection) -> tuple[list, list, list, list]:
    """Filas crudas para calculos.resumen_relevo: relevos, procedimientos, consultas y reconocimientos."""
    def todas(tabla: str) -> list[dict[str, Any]]:
        return [dict(r) for r in conn.execute(f"SELECT * FROM {tabla}").fetchall()]

    return todas("relevo"), todas("procedimiento"), todas("consulta"), todas("reconocimiento")


# ---------------------------------------------------------------------------
# Procesos, pasos (actividades), ligas con saberes y coberturas
# ---------------------------------------------------------------------------
CAMPOS_PROCESO = ("nombre", "descripcion", "area", "responsable_id")
CAMPOS_ACTIVIDAD = ("nombre", "descripcion", "orden")


def contar_procesos(conn: sqlite3.Connection) -> int:
    """Cuántos procesos tiene la empresa."""
    return conn.execute("SELECT COUNT(*) FROM proceso").fetchone()[0]


def listar_procesos(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Procesos con el nombre de su responsable, en orden de creación."""
    sql = ("SELECT pr.*, p.nombre AS responsable_nombre FROM proceso pr "
           "LEFT JOIN persona p ON p.id = pr.responsable_id ORDER BY pr.id")
    return [dict(r) for r in conn.execute(sql).fetchall()]


def obtener_proceso(conn: sqlite3.Connection, proceso_id: int) -> dict[str, Any] | None:
    """Un proceso por id, o None."""
    return _fila(conn, "proceso", proceso_id)


def crear_proceso(conn: sqlite3.Connection, persona_id: int | None, datos: dict[str, Any],
                  nota: str | None = None) -> int:
    """Crea un proceso (nombre obligatorio) y lo registra en la bitácora."""
    limpio = {k: v for k, v in datos.items() if k in CAMPOS_PROCESO}
    limpio["nombre"] = str(limpio.get("nombre") or "").strip()
    if len(limpio["nombre"]) < 3:
        raise ErrorSIGCI("Escribe el nombre del proceso (mínimo 3 letras).")
    with conn:
        id_ = _insertar(conn, "proceso", limpio)
        _log(conn, persona_id, "crear", "proceso", id_, None, limpio, nota)
    return id_


def actualizar_proceso(conn: sqlite3.Connection, persona_id: int, proceso_id: int, datos: dict[str, Any]) -> None:
    """Corrige datos de un proceso (queda el antes y el después)."""
    cambios = {k: v for k, v in datos.items() if k in CAMPOS_PROCESO}
    if "nombre" in cambios and len(str(cambios["nombre"] or "").strip()) < 3:
        raise ErrorSIGCI("El nombre del proceso debe tener al menos 3 letras.")
    actual = obtener_proceso(conn, proceso_id)
    if actual is None:
        raise ErrorSIGCI("El proceso no existe.")
    antes, despues = _diferencias(actual, cambios)
    if not despues:
        return
    with conn:
        _actualizar(conn, "proceso", proceso_id, despues)
        _log(conn, persona_id, "modificar", "proceso", proceso_id, antes, despues)


def listar_actividades(conn: sqlite3.Connection, proceso_id: int | None = None) -> list[dict[str, Any]]:
    """Pasos (actividades) en orden, con el nombre de su proceso."""
    sql = ("SELECT a.*, pr.nombre AS proceso_nombre FROM actividad a JOIN proceso pr ON pr.id = a.proceso_id")
    params: tuple = ()
    if proceso_id is not None:
        sql += " WHERE a.proceso_id = ?"
        params = (proceso_id,)
    return [dict(r) for r in conn.execute(sql + " ORDER BY a.proceso_id, a.orden, a.id", params).fetchall()]


def obtener_actividad(conn: sqlite3.Connection, actividad_id: int) -> dict[str, Any] | None:
    """Un paso por id, o None."""
    return _fila(conn, "actividad", actividad_id)


def crear_actividad(conn: sqlite3.Connection, persona_id: int | None, proceso_id: int, datos: dict[str, Any],
                    nota: str | None = None) -> int:
    """Agrega un paso a un proceso (si no trae orden, va al final)."""
    if obtener_proceso(conn, proceso_id) is None:
        raise ErrorSIGCI("El proceso no existe.")
    limpio = {k: v for k, v in datos.items() if k in CAMPOS_ACTIVIDAD}
    limpio["nombre"] = str(limpio.get("nombre") or "").strip()
    if len(limpio["nombre"]) < 3:
        raise ErrorSIGCI("Escribe el nombre del paso (mínimo 3 letras).")
    if not limpio.get("orden"):
        ultimo = conn.execute("SELECT MAX(orden) FROM actividad WHERE proceso_id = ?", (proceso_id,)).fetchone()[0]
        limpio["orden"] = (ultimo or 0) + 1
    limpio["proceso_id"] = proceso_id
    with conn:
        id_ = _insertar(conn, "actividad", limpio)
        _log(conn, persona_id, "crear", "actividad", id_, None, limpio, nota)
    return id_


def actualizar_actividad(conn: sqlite3.Connection, persona_id: int, actividad_id: int, datos: dict[str, Any]) -> None:
    """Corrige un paso (nombre, descripción u orden)."""
    cambios = {k: v for k, v in datos.items() if k in CAMPOS_ACTIVIDAD}
    if "nombre" in cambios and len(str(cambios["nombre"] or "").strip()) < 3:
        raise ErrorSIGCI("El nombre del paso debe tener al menos 3 letras.")
    actual = obtener_actividad(conn, actividad_id)
    if actual is None:
        raise ErrorSIGCI("El paso no existe.")
    antes, despues = _diferencias(actual, cambios)
    if not despues:
        return
    with conn:
        _actualizar(conn, "actividad", actividad_id, despues)
        _log(conn, persona_id, "modificar", "actividad", actividad_id, antes, despues)


def ligar_saber(conn: sqlite3.Connection, persona_id: int | None, actividad_id: int, saber_id: int,
                nota: str | None = None) -> int:
    """Liga un saber a un paso (si ya estaba ligado, no hace nada). Las ligas no se borran."""
    existente = conn.execute("SELECT id FROM actividad_saber WHERE actividad_id = ? AND saber_id = ?",
                             (actividad_id, saber_id)).fetchone()
    if existente:
        return existente["id"]
    if obtener_actividad(conn, actividad_id) is None or obtener_saber(conn, saber_id) is None:
        raise ErrorSIGCI("El paso o el saber no existen.")
    with conn:
        id_ = _insertar(conn, "actividad_saber", {"actividad_id": actividad_id, "saber_id": saber_id})
        _log(conn, persona_id, "crear", "actividad_saber", id_, None,
             {"actividad_id": actividad_id, "saber_id": saber_id}, nota)
    return id_


def listar_ligas(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Todas las ligas paso–saber, con código y nombre del saber."""
    sql = ("SELECT l.*, s.codigo AS saber_codigo, s.nombre AS saber_nombre FROM actividad_saber l "
           "JOIN saber s ON s.id = l.saber_id ORDER BY l.actividad_id, s.codigo")
    return [dict(r) for r in conn.execute(sql).fetchall()]


def saberes_de_actividad(conn: sqlite3.Connection, actividad_id: int) -> list[dict[str, Any]]:
    """Saberes ligados a un paso."""
    sql = ("SELECT s.* FROM saber s JOIN actividad_saber l ON l.saber_id = s.id "
           "WHERE l.actividad_id = ? ORDER BY s.codigo")
    return [dict(r) for r in conn.execute(sql, (actividad_id,)).fetchall()]


def actividades_de_saber(conn: sqlite3.Connection, saber_id: int) -> list[dict[str, Any]]:
    """Pasos ligados a un saber, con el nombre de su proceso."""
    sql = ("SELECT a.*, pr.nombre AS proceso_nombre FROM actividad a JOIN proceso pr ON pr.id = a.proceso_id "
           "JOIN actividad_saber l ON l.actividad_id = a.id WHERE l.saber_id = ? ORDER BY a.proceso_id, a.orden")
    return [dict(r) for r in conn.execute(sql, (saber_id,)).fetchall()]


def registrar_cobertura(conn: sqlite3.Connection, actor: int | None, actividad_id: int,
                        procedimiento_id: int | None, persona_id: int | None, fragmento: str | None,
                        modo: str, confirmada: bool = False, nota: str | None = None) -> int:
    """Registra que un procedimiento (de persona_id) respalda un paso. Nunca se borra."""
    if modo not in ("ia", "sin_internet", "manual"):
        raise ErrorSIGCI("Modo de cobertura no válido.")
    datos = {"actividad_id": actividad_id, "procedimiento_id": procedimiento_id, "persona_id": persona_id,
             "fragmento": (fragmento or "").strip()[:500] or None, "modo": modo, "confirmada": int(bool(confirmada))}
    with conn:
        id_ = _insertar(conn, "cobertura", datos)
        _log(conn, actor, "crear", "cobertura", id_, None, datos, nota)
    return id_


def confirmar_cobertura(conn: sqlite3.Connection, actor: int, cobertura_id: int) -> None:
    """Un responsable (distinto del autor del procedimiento) confirma que el procedimiento cubre el paso."""
    c = _fila(conn, "cobertura", cobertura_id)
    if c is None:
        raise ErrorSIGCI("La cobertura no existe.")
    if c["confirmada"]:
        return
    _exigir_validador(conn, actor, {c["persona_id"]})
    with conn:
        _actualizar(conn, "cobertura", cobertura_id, {"confirmada": 1})
        _log(conn, actor, "validar", "cobertura", cobertura_id, {"confirmada": 0}, {"confirmada": 1})


def listar_coberturas(conn: sqlite3.Connection, actividad_id: int | None = None,
                      procedimiento_id: int | None = None, persona_id: int | None = None,
                      confirmada: bool | None = None) -> list[dict[str, Any]]:
    """Coberturas con paso, proceso, autor, saber y estado del procedimiento (más recientes primero)."""
    sql = ("SELECT c.*, a.nombre AS actividad_nombre, a.orden AS actividad_orden, pr.id AS proceso_id, "
           "pr.nombre AS proceso_nombre, p.nombre AS persona_nombre, pc.estado AS procedimiento_estado, "
           "pc.version AS procedimiento_version, pc.evidencia_id AS evidencia_id, s.codigo AS saber_codigo, "
           "s.nombre AS saber_nombre FROM cobertura c JOIN actividad a ON a.id = c.actividad_id "
           "JOIN proceso pr ON pr.id = a.proceso_id LEFT JOIN persona p ON p.id = c.persona_id "
           "LEFT JOIN procedimiento pc ON pc.id = c.procedimiento_id LEFT JOIN saber s ON s.id = pc.saber_id WHERE 1=1")
    params: list[Any] = []
    for campo, valor in (("c.actividad_id", actividad_id), ("c.procedimiento_id", procedimiento_id),
                         ("c.persona_id", persona_id)):
        if valor is not None:
            sql += f" AND {campo} = ?"
            params.append(valor)
    if confirmada is not None:
        sql += " AND c.confirmada = ?"
        params.append(int(bool(confirmada)))
    return [dict(r) for r in conn.execute(sql + " ORDER BY c.id DESC", params).fetchall()]


def datos_cobertura(conn: sqlite3.Connection) -> dict[str, Any]:
    """Filas crudas para calcular la cobertura de procesos (calculos.resumen_coberturas)."""
    completados = {r["saber_id"] for r in conn.execute("SELECT saber_id FROM relevo WHERE estado = 'completado'")}
    return {
        "procesos": listar_procesos(conn),
        "actividades": listar_actividades(conn),
        "ligas": [dict(r) for r in conn.execute("SELECT actividad_id, saber_id FROM actividad_saber")],
        "dominios": listar_dominios(conn),
        "coberturas": [dict(r) for r in conn.execute(
            "SELECT c.actividad_id, c.confirmada, pc.estado AS procedimiento_estado FROM cobertura c "
            "LEFT JOIN procedimiento pc ON pc.id = c.procedimiento_id")],
        "saberes_con_relevo_completo": completados,
        "capital_por_saber": {e["id"]: e["capital_riesgo"] for e in evaluaciones(conn)},
    }


# ---------------------------------------------------------------------------
# Chat: estado de la conversación e historial de cada persona
# (memoria de la interfaz: NO va a la bitácora; las acciones que el chat dispara
# —consultas, relevos, validaciones, bonos— sí quedan registradas por sus funciones)
# ---------------------------------------------------------------------------

def obtener_conversacion(conn: sqlite3.Connection, persona_id: int) -> dict[str, Any]:
    """{modo, datos} de la conversación de una persona (modo 'libre' si no hay)."""
    import json

    r = conn.execute("SELECT modo, datos_json FROM conversacion WHERE persona_id = ?", (persona_id,)).fetchone()
    if r is None:
        return {"modo": "libre", "datos": {}}
    return {"modo": r["modo"], "datos": json.loads(r["datos_json"] or "{}")}


def guardar_conversacion(conn: sqlite3.Connection, persona_id: int, modo: str, datos: dict[str, Any]) -> None:
    """Guarda el estado de la conversación de una persona."""
    import json

    with conn:
        conn.execute(
            "INSERT INTO conversacion (persona_id, modo, datos_json, actualizado_en) VALUES (?, ?, ?, CURRENT_TIMESTAMP) "
            "ON CONFLICT(persona_id) DO UPDATE SET modo = excluded.modo, datos_json = excluded.datos_json, "
            "actualizado_en = CURRENT_TIMESTAMP",
            (persona_id, modo, json.dumps(datos, ensure_ascii=False)))


def agregar_chat(conn: sqlite3.Connection, persona_id: int, autor: str, texto: str,
                 botones: list[dict[str, str]] | None = None, extra: dict[str, Any] | None = None) -> int:
    """Agrega un mensaje al historial del chat de una persona."""
    import json

    with conn:
        cur = conn.execute(
            "INSERT INTO chat (persona_id, autor, texto, botones_json, extra_json) VALUES (?, ?, ?, ?, ?)",
            (persona_id, autor, texto, json.dumps(botones or [], ensure_ascii=False),
             json.dumps(extra or {}, ensure_ascii=False)))
    return cur.lastrowid


def listar_chat(conn: sqlite3.Connection, persona_id: int, limite: int = 80) -> list[dict[str, Any]]:
    """Últimos mensajes del chat de una persona, en orden cronológico."""
    import json

    filas = conn.execute("SELECT * FROM chat WHERE persona_id = ? ORDER BY id DESC LIMIT ?", (persona_id, limite)).fetchall()
    resultado = []
    for r in reversed(filas):
        d = dict(r)
        d["botones"] = json.loads(d.pop("botones_json") or "[]")
        d["extra"] = json.loads(d.pop("extra_json") or "{}")
        resultado.append(d)
    return resultado


# ---------------------------------------------------------------------------
# Directorio de expertos y crédito de autoría
# ---------------------------------------------------------------------------

def saberes_dominados_persona(
    conn: sqlite3.Connection, persona_id: int, nivel_minimo: int = 2
) -> list[dict[str, Any]]:
    """Saberes activos donde la persona tiene nivel >= nivel_minimo, ordenados por criticidad y nivel."""
    sql = (
        "SELECT s.id, s.codigo, s.nombre, s.area, s.criticidad, d.nivel, d.verificado "
        "FROM dominio d JOIN saber s ON s.id = d.saber_id "
        "WHERE d.persona_id = ? AND d.nivel >= ? AND s.estado = 'activo' "
        "ORDER BY s.criticidad DESC, d.nivel DESC, s.codigo"
    )
    return [dict(r) for r in conn.execute(sql, (persona_id, nivel_minimo)).fetchall()]


def creditos_autoria(conn: sqlite3.Connection, persona_id: int) -> dict[str, int]:
    """Procedimientos aprobados/validados y títulos de Mentor a nombre de la persona."""
    procs = conn.execute(
        "SELECT COUNT(DISTINCT saber_id) FROM procedimiento "
        "WHERE autor_id = ? AND estado IN ('aprobado_autor', 'validado')",
        (persona_id,),
    ).fetchone()[0]
    titulos = conn.execute(
        "SELECT COUNT(*) FROM reconocimiento WHERE persona_id = ? AND tipo = 'titulo_mentor'",
        (persona_id,),
    ).fetchone()[0]
    return {"procedimientos": int(procs), "titulos": int(titulos), "total": int(max(procs, titulos))}


def directorio_expertos(conn: sqlite3.Connection, excluir_persona_id: int | None = None) -> list[dict[str, Any]]:
    """Compañeros activos con su cargo, área y tema principal (saber más crítico con nivel >= 2)."""
    salida = []
    for p in listar_personas(conn, solo_activas=True):
        if excluir_persona_id is not None and p["id"] == excluir_persona_id:
            continue
        saberes = saberes_dominados_persona(conn, p["id"], nivel_minimo=config.NIVEL_MINIMO_DOMINIO)
        salida.append({
            "id": p["id"],
            "nombre": p["nombre"],
            "cargo": p.get("cargo") or "",
            "area": p.get("area") or "",
            "rol": p.get("rol") or "colaborador",
            "tema_principal": saberes[0]["nombre"] if saberes else "",
            "saberes": saberes,
        })
    return salida
