"""Base oficial: fichas de conocimiento verificado por agente, en conocimiento_base/<agente_id>.json.

Solo LEE esa carpeta (la mantiene Gemini). Cada archivo se carga y valida al iniciar y otra vez cuando cambia su
fecha de modificación. Un archivo mal formado se ignora, se registra en el log y queda en `errores()` para que la
interfaz avise solo a los responsables.

Formato de cada archivo:
    {"agente_id": "...", "area": "...", "actualizado": "AAAA-MM-DD",
     "fichas": [{"id": "ADU-001", "tema": "...", "pregunta_tipo": "¿...?", "respuesta_md": "...",
                 "pasos": ["..."], "entidades": ["..."], "normas": [{"nombre": "...", "numero": "...", "anio": "..."}],
                 "fuentes": [{"titulo": "...", "url": "...", "fecha_consulta": "AAAA-MM-DD"}],
                 "palabras_clave": ["..."], "vigencia": "verificado | requiere_verificacion", "nota": "..."}]}
"""
from __future__ import annotations

import json
import logging
import re
import threading
import unicodedata
from datetime import date
from pathlib import Path
from typing import Any

from core import config

_log = logging.getLogger("sigci")
_candado = threading.Lock()
# ruta -> {"mtime": float, "datos": dict | None, "error": str | None}
_cache: dict[str, dict[str, Any]] = {}

ADVERTENCIA_VERIFICAR = "verificar con la entidad"
_STOP = {
    "que", "como", "cual", "cuales", "cuando", "donde", "para", "por", "con", "los", "las", "del", "una", "uno",
    "unos", "unas", "the", "este", "esta", "esto", "ese", "esa", "son", "hay", "hago", "debo", "puedo", "tengo",
    "mis", "sus", "nos", "les", "mas", "muy", "sin", "sobre", "entre", "desde", "hasta", "segun", "cada",
}


# ---------------------------------------------------------------------------
# Validación del formato
# ---------------------------------------------------------------------------

def _es_fecha(valor: Any) -> bool:
    try:
        date.fromisoformat(str(valor))
    except ValueError:
        return False
    return True


def _lista_de_textos(valor: Any) -> bool:
    return isinstance(valor, list) and all(isinstance(x, str) for x in valor)


def validar_archivo(datos: Any, nombre_archivo: str = "") -> list[str]:
    """Lista de problemas de formato (vacía si el archivo es válido)."""
    errores: list[str] = []
    if not isinstance(datos, dict):
        return ["la raíz del JSON debe ser un objeto"]
    agente = datos.get("agente_id")
    if agente not in config.AGENTES_IDS:
        errores.append(f"agente_id «{agente}» no existe en la app (usa uno de: {', '.join(config.AGENTES_IDS)})")
    elif nombre_archivo and Path(nombre_archivo).stem != agente:
        errores.append(f"el archivo debería llamarse {agente}.json")
    if not isinstance(datos.get("area"), str) or not datos.get("area", "").strip():
        errores.append("falta «area»")
    if not _es_fecha(datos.get("actualizado")):
        errores.append("«actualizado» debe ser una fecha AAAA-MM-DD")
    fichas = datos.get("fichas")
    if not isinstance(fichas, list):
        return errores + ["«fichas» debe ser una lista"]
    vistos: set[str] = set()
    for i, f in enumerate(fichas, start=1):
        lugar = f"ficha {i}"
        if not isinstance(f, dict):
            errores.append(f"{lugar}: debe ser un objeto")
            continue
        lugar = f"ficha {f.get('id') or i}"
        for campo in ("id", "tema", "pregunta_tipo", "respuesta_md"):
            if not isinstance(f.get(campo), str) or not f[campo].strip():
                errores.append(f"{lugar}: falta «{campo}»")
        if f.get("id") in vistos:
            errores.append(f"{lugar}: id repetido")
        vistos.add(f.get("id"))
        for campo in ("pasos", "entidades", "palabras_clave"):
            if campo in f and not _lista_de_textos(f[campo]):
                errores.append(f"{lugar}: «{campo}» debe ser una lista de textos")
        normas = f.get("normas", [])
        if not isinstance(normas, list) or not all(isinstance(n, dict) and n.get("nombre") for n in normas):
            errores.append(f"{lugar}: «normas» debe ser una lista de objetos con «nombre»")
        fuentes = f.get("fuentes")
        if not isinstance(fuentes, list) or not fuentes:
            errores.append(f"{lugar}: necesita al menos una fuente")
        else:
            for fu in fuentes:
                if not (isinstance(fu, dict) and fu.get("titulo") and fu.get("url")):
                    errores.append(f"{lugar}: cada fuente necesita «titulo» y «url»")
                    break
                if fu.get("fecha_consulta") and not _es_fecha(fu["fecha_consulta"]):
                    errores.append(f"{lugar}: «fecha_consulta» debe ser AAAA-MM-DD")
                    break
        if f.get("vigencia") not in config.VIGENCIAS_FICHA:
            errores.append(f"{lugar}: «vigencia» debe ser {' o '.join(config.VIGENCIAS_FICHA)}")
    return errores


# ---------------------------------------------------------------------------
# Carga con recarga por fecha de modificación
# ---------------------------------------------------------------------------

def _carpeta() -> Path:
    return Path(config.CONOCIMIENTO_BASE_DIR)


def _cargar_archivo(ruta: Path) -> dict[str, Any]:
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {"datos": None, "error": f"JSON inválido: {exc}"}
    problemas = validar_archivo(datos, ruta.name)
    if problemas:
        return {"datos": None, "error": "; ".join(problemas[:5]) + (" …" if len(problemas) > 5 else "")}
    return {"datos": datos, "error": None}


def _refrescar() -> None:
    """Relee los archivos nuevos o modificados y olvida los borrados."""
    carpeta = _carpeta()
    with _candado:
        presentes = {str(r): r for r in carpeta.glob("*.json")} if carpeta.is_dir() else {}
        for clave in list(_cache):
            if clave not in presentes:
                del _cache[clave]
        for clave, ruta in presentes.items():
            try:
                mtime = ruta.stat().st_mtime
            except OSError:
                continue
            previo = _cache.get(clave)
            if previo and previo["mtime"] == mtime:
                continue
            cargado = _cargar_archivo(ruta)
            _cache[clave] = {"mtime": mtime, **cargado}
            if cargado["error"]:
                _log.warning("conocimiento_base/%s ignorado: %s", ruta.name, cargado["error"])


def cargar() -> dict[str, dict[str, Any]]:
    """Archivos válidos por agente_id: {agente_id: datos}."""
    _refrescar()
    salida: dict[str, dict[str, Any]] = {}
    for entrada in _cache.values():
        if entrada["datos"]:
            salida[entrada["datos"]["agente_id"]] = entrada["datos"]
    return salida


def errores() -> list[dict[str, str]]:
    """Archivos ignorados por mal formados: [{archivo, error}] (para el aviso a los responsables)."""
    _refrescar()
    return [{"archivo": Path(r).name, "error": e["error"]} for r, e in sorted(_cache.items()) if e["error"]]


def limpiar_cache() -> None:
    """Olvida lo cargado (lo usan las pruebas al cambiar de carpeta)."""
    with _candado:
        _cache.clear()


# ---------------------------------------------------------------------------
# Consulta
# ---------------------------------------------------------------------------

def agente_id_de(nombre_especialista: str | None) -> str | None:
    """agente_id del especialista (por su nombre), o None si no es uno de los agentes."""
    for agente_id, nombre in config.AGENTES_IDS.items():
        if nombre == nombre_especialista:
            return agente_id
    return None


def fichas(agente_id: str | None) -> list[dict[str, Any]]:
    """Todas las fichas válidas de un agente (con su agente_id y área), o [] si no hay archivo."""
    datos = cargar().get(agente_id or "")
    if not datos:
        return []
    return [{**f, "agente_id": agente_id, "area": datos.get("area"), "actualizado": datos.get("actualizado")}
            for f in datos["fichas"]]


def contar_por_agente() -> dict[str, int]:
    """Cuántas fichas oficiales tiene cada agente (0 si no hay archivo)."""
    datos = cargar()
    return {a: len((datos.get(a) or {}).get("fichas") or []) for a in config.AGENTES_IDS}


def _normalizar(texto: Any) -> str:
    nfkd = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def _palabras(texto: Any) -> set[str]:
    return {p for p in re.findall(r"[a-z0-9]{3,}", _normalizar(texto)) if p not in _STOP}


def buscar(agente_id: str | None, pregunta: str, n: int | None = None) -> list[dict[str, Any]]:
    """Las fichas más relevantes del agente para la pregunta (máximo `n`, por defecto 3).

    Puntaje sin tildes: palabras clave pesan 3, tema y pregunta tipo 2, respuesta y pasos 1. Las fichas con
    vigencia «requiere_verificacion» llevan la advertencia «verificar con la entidad».
    """
    n = n or config.MAX_FICHAS_RELEVANTES
    consulta = _palabras(pregunta)
    if not consulta:
        return []
    puntuadas: list[tuple[int, dict[str, Any]]] = []
    for f in fichas(agente_id):
        claves = set().union(*(_palabras(k) for k in f.get("palabras_clave") or [])) if f.get("palabras_clave") else set()
        puntaje = (3 * len(consulta & claves) + 2 * len(consulta & _palabras(f.get("tema")))
                   + 2 * len(consulta & _palabras(f.get("pregunta_tipo")))
                   + len(consulta & _palabras(f"{f.get('respuesta_md')} {' '.join(f.get('pasos') or [])}")))
        if puntaje > 0:
            puntuadas.append((puntaje, f))
    puntuadas.sort(key=lambda x: x[0], reverse=True)
    salida = []
    for puntaje, f in puntuadas[:n]:
        ficha = {**f, "puntaje": puntaje}
        if f.get("vigencia") == "requiere_verificacion":
            ficha["advertencia"] = ADVERTENCIA_VERIFICAR
        salida.append(ficha)
    return salida
