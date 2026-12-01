"""Capa de inteligencia artificial de Relevo con respaldo 100 % local sin internet.

Usa Groq (API compatible con OpenAI) cuando existe `GROQ_API_KEY` en `st.secrets` o
en variables de entorno (y no está activo `RELEVO_SIN_INTERNET=1`). Si no hay clave
o falla la red, responde automáticamente en modo `"sin_internet"` con el mismo contrato.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import Any

import requests

from core import config

_GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
_MODELO_GROQ = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")
_TIMEOUT_SEG = 20

_STOPWORDS = {
    "a", "al", "algo", "algun", "alguna", "ante", "asi", "aun", "bajo", "bien",
    "cada", "como", "con", "contra", "cual", "cuales", "cuando", "de", "del",
    "desde", "donde", "dos", "el", "ella", "ellas", "ellos", "en", "entre", "era",
    "es", "esa", "esas", "ese", "eso", "esos", "esta", "estan", "estas", "este",
    "esto", "estos", "fue", "ha", "hace", "hacer", "hacia", "han", "hasta", "hay",
    "la", "las", "le", "les", "lo", "los", "mas", "me", "mi", "mis", "mucho",
    "muy", "nada", "ni", "no", "nos", "nuestra", "nuestro", "o", "otra", "otro",
    "para", "pero", "poco", "por", "porque", "que", "quien", "se", "sea", "segun",
    "ser", "si", "sin", "sobre", "solo", "son", "su", "sus", "tambien", "tan",
    "te", "tengo", "ti", "tiene", "tienen", "toda", "todas", "todo", "todos",
    "tu", "tus", "un", "una", "unas", "uno", "unos", "va", "van", "vez", "y", "ya",
}


# ---------------------------------------------------------------------------
# Configuración y cliente Groq
# ---------------------------------------------------------------------------

def _obtener_api_key() -> str | None:
    if os.environ.get("RELEVO_SIN_INTERNET", "").strip() == "1":
        return None
    clave = os.environ.get("GROQ_API_KEY", "").strip()
    if clave:
        return clave
    try:
        import streamlit as st

        valor = st.secrets.get("GROQ_API_KEY", "")
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    except Exception:
        pass
    return None


def estado() -> dict[str, Any]:
    """Indica si la IA en la nube (Groq) está configurada o si se opera sin internet."""
    clave = _obtener_api_key()
    if clave:
        return {
            "disponible": True,
            "modo": "ia",
            "detalle": f"Groq activo (modelo {_MODELO_GROQ}).",
        }
    return {
        "disponible": False,
        "modo": "sin_internet",
        "detalle": "Sin GROQ_API_KEY: operando con guion y búsqueda local sin internet.",
    }


def _llamar_groq(mensajes_llm: list[dict[str, str]], esperar_json: bool = False) -> str | None:
    clave = _obtener_api_key()
    if not clave:
        return None
    payload: dict[str, Any] = {
        "model": _MODELO_GROQ,
        "messages": mensajes_llm,
        "temperature": 0.3,
        "max_tokens": 1200,
    }
    if esperar_json:
        payload["response_format"] = {"type": "json_object"}
    try:
        resp = requests.post(
            _GROQ_URL,
            headers={
                "Authorization": f"Bearer {clave}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=_TIMEOUT_SEG,
        )
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None


def _extraer_json(texto: str | None) -> dict[str, Any] | None:
    if not texto:
        return None
    limpio = texto.strip()
    if limpio.startswith("```"):
        limpio = re.sub(r"^```(?:json)?\s*|\s*```$", "", limpio, flags=re.S).strip()
    try:
        obj = json.loads(limpio)
        return obj if isinstance(obj, dict) else None
    except Exception:
        m = re.search(r"\{.*\}", limpio, flags=re.S)
        if not m:
            return None
        try:
            obj = json.loads(m.group(0))
            return obj if isinstance(obj, dict) else None
        except Exception:
            return None


# ---------------------------------------------------------------------------
# Utilidades de texto (normalización y extracción sin internet)
# ---------------------------------------------------------------------------

def _normalizar(texto: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(texto or "").lower())
    return "".join(ch for ch in nfkd if not unicodedata.combining(ch))


def _tokens_clave(texto: str) -> set[str]:
    norm = _normalizar(texto)
    palabras = re.findall(r"[a-z0-9]{3,}", norm)
    return {p for p in palabras if p not in _STOPWORDS}


def _extraer_oraciones(contenido_md: str) -> list[str]:
    lineas_limpias: list[str] = []
    for linea in (contenido_md or "").splitlines():
        s = linea.strip()
        if not s or s.startswith("#") or s.startswith("---") or s.startswith("**Autor"):
            continue
        s = re.sub(r"^[-*•]\s+", "", s)
        s = re.sub(r"^\d+\.\s+", "", s)
        s = re.sub(r"\*\*([^*]+)\*\*", r"\1", s)
        s = s.strip()
        if len(s) >= 18:
            lineas_limpias.append(s)
    return lineas_limpias


def _cargar_plantillas() -> list[dict[str, Any]]:
    carpeta = config.BASE_DIR / "plantillas"
    if not carpeta.is_dir():
        return []
    salida: list[dict[str, Any]] = []
    for archivo in sorted(carpeta.glob("*.json")):
        try:
            salida.append(json.loads(archivo.read_text(encoding="utf-8")))
        except Exception:
            continue
    return salida


def _plantilla_mas_parecida(texto_consulta: str) -> dict[str, Any] | None:
    plantillas = _cargar_plantillas()
    if not plantillas:
        return None
    tokens_q = _tokens_clave(texto_consulta)
    if not tokens_q:
        return plantillas[0]
    mejor = plantillas[0]
    mejor_score = -1
    for pl in plantillas:
        texto_pl = " ".join(
            [
                str(pl.get("nombre_plantilla", "")),
                str(pl.get("sector", "")),
                str(pl.get("descripcion", "")),
                str((pl.get("empresa") or {}).get("sector", "")),
                " ".join(str(p.get("nombre", "")) + " " + str(p.get("descripcion", "")) for p in pl.get("procesos") or []),
            ]
        )
        score = len(tokens_q & _tokens_clave(texto_pl))
        score += 2 * len(tokens_q & _tokens_clave(f"{pl.get('sector', '')} {pl.get('nombre_plantilla', '')}"))
        if score > mejor_score:
            mejor_score = score
            mejor = pl
    return mejor


def _texto_actividad(act: Any) -> str:
    if isinstance(act, dict):
        nombre = str(act.get("nombre", "")).strip()
        desc = str(act.get("descripcion", "")).strip()
        return f"{nombre} ({desc})" if desc and desc.lower() != nombre.lower() else nombre
    return str(act).strip()


# ---------------------------------------------------------------------------
# 1. Entrevista del Café: siguiente_pregunta
# ---------------------------------------------------------------------------

def siguiente_pregunta(
    saber: dict[str, Any],
    mensajes: list[dict[str, Any]],
    lagunas: list[str] | None = None,
) -> dict[str, Any]:
    """Genera la siguiente pregunta cálida para entrevistar al mentor en el Café.

    Si `saber` incluye `"actividades_pendientes"`, pregunta de forma natural por cada una.
    """
    nombre = saber.get("nombre") or "este saber"
    codigo = saber.get("codigo") or ""
    lagunas = [str(l).strip() for l in (lagunas or []) if str(l).strip()]
    pendientes = [
        _texto_actividad(a)
        for a in (saber.get("actividades_pendientes") or [])
        if _texto_actividad(a)
    ]
    respuestas_persona = [m for m in (mensajes or []) if m.get("autor") == "persona"]
    n_resp = len(respuestas_persona)

    # Intento con Groq si está configurado
    if _obtener_api_key():
        historial_txt = "\n".join(
            f"- {'Mentor' if m.get('autor') == 'persona' else 'Entrevistador'}: {m.get('texto', '')}"
            for m in (mensajes or [])
        ) or "(Inicio de la conversación)"
        lagunas_txt = "\n".join(f"- {l}" for l in lagunas) if lagunas else "Ninguna"
        pendientes_txt = "\n".join(f"- {p}" for p in pendientes) if pendientes else "Ninguna"
        sistema = (
            "Eres un entrevistador cálido y cercano de una empresa que ayuda a un mentor "
            "a documentar lo que sabe hacer, sin importar el sector. Habla de tú, en español sencillo, "
            "sin tecnicismos. Haz una sola pregunta corta y concreta por turno (tono cercano como 'Cuéntame…'). "
            "Si hay actividades pendientes del proceso, asegúrate de preguntar de forma natural por ellas. "
            "Cuando ya tengas contexto, paso a paso, errores comunes, actividades pendientes cubiertas y cierre "
            "(al menos 4 respuestas del mentor), marca terminar=true e invita a generar el procedimiento. "
            'Responde SOLO JSON válido: {"texto": "...", "terminar": false}.'
        )
        usuario = (
            f"Saber: {codigo} — {nombre}\n"
            f"Área: {saber.get('area') or 'General'}\n"
            f"Descripción: {saber.get('descripcion') or 'Sin descripción'}\n"
            f"Actividades del proceso pendientes por cubrir:\n{pendientes_txt}\n"
            f"Lagunas del equipo por resolver:\n{lagunas_txt}\n"
            f"Conversación hasta ahora ({n_resp} respuestas del mentor):\n{historial_txt}"
        )
        parsed = _extraer_json(
            _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                esperar_json=True,
            )
        )
        if parsed and isinstance(parsed.get("texto"), str) and parsed["texto"].strip():
            return {
                "texto": parsed["texto"].strip(),
                "modo": "ia",
                "terminar": bool(parsed.get("terminar", n_resp >= max(4, 2 + len(pendientes)))),
            }

    # Respaldo determinista sin internet
    etiqueta_saber = f"{codigo} ({nombre})" if codigo else nombre

    # Si hay actividades pendientes del proceso, dedica una pregunta por cada actividad
    if pendientes:
        if n_resp == 0:
            return {
                "texto": (
                    f"¡Hola! Qué bueno tomarnos este café para guardar lo que sabes de **{etiqueta_saber}**. "
                    f"Cuéntame sobre el paso «{pendientes[0]}»: ¿cómo lo haces en la práctica y qué revisas antes de empezar?"
                ),
                "modo": "sin_internet",
                "terminar": False,
            }
        if n_resp < len(pendientes):
            act_actual = pendientes[n_resp]
            return {
                "texto": (
                    f"Muy claro. Sigamos con el siguiente paso del proceso: «{act_actual}». "
                    "Cuéntame cómo lo ejecutas y qué detalles clave debe cuidar alguien nuevo."
                ),
                "modo": "sin_internet",
                "terminar": False,
            }
        if n_resp == len(pendientes):
            if lagunas:
                return {
                    "texto": (
                        f"Además, en el equipo quedó esta duda pendiente: «{lagunas[0]}». "
                        "Cuéntame cómo la resuelves y cuáles son los errores más comunes que debemos evitar."
                    ),
                    "modo": "sin_internet",
                    "terminar": False,
                }
            return {
                "texto": (
                    "Para cerrar, cuéntame cuáles son los errores más frecuentes en esta tarea "
                    "y qué comprobación final haces antes de darla por terminada."
                ),
                "modo": "sin_internet",
                "terminar": False,
            }
        return {
            "texto": (
                f"¡Excelente! Ya cubrimos las actividades clave de **{etiqueta_saber}**. "
                "Si quieres agregar un último consejo práctico hazlo ahora, o pulsa "
                "«Terminar café y generar procedimiento» para armar tu guía."
            ),
            "modo": "sin_internet",
            "terminar": True,
        }

    # Guion estándar sin actividades pendientes específicas
    if n_resp == 0:
        return {
            "texto": (
                f"¡Hola! Qué bueno tomarnos este café para guardar lo que sabes de **{etiqueta_saber}**. "
                "Cuéntame desde el comienzo: ¿cuándo te toca hacer esta tarea y qué revisas o alistas antes de empezar?"
            ),
            "modo": "sin_internet",
            "terminar": False,
        }
    if n_resp == 1:
        return {
            "texto": (
                "Muy claro. Ahora cuéntame el paso a paso: "
                "¿cuáles son los pasos principales en orden para hacer bien esta tarea de principio a fin?"
            ),
            "modo": "sin_internet",
            "terminar": False,
        }
    if n_resp == 2:
        return {
            "texto": (
                "Buenísimo. Cuéntame ahora sobre los detalles que solo da la experiencia: "
                "¿cuáles son los errores más comunes de alguien nuevo y cómo los evitas tú?"
            ),
            "modo": "sin_internet",
            "terminar": False,
        }
    if n_resp == 3:
        if lagunas:
            return {
                "texto": (
                    f"Además, en el equipo quedó esta duda pendiente: «{lagunas[0]}». "
                    "Cuéntame cómo la resuelves en la práctica y qué verificas al final para dar la tarea por bien hecha."
                ),
                "modo": "sin_internet",
                "terminar": False,
            }
        return {
            "texto": (
                "Para cerrar el recorrido, cuéntame: ¿qué formatos, herramientas o comprobaciones finales "
                "revisas antes de dar la tarea por terminada?"
            ),
            "modo": "sin_internet",
            "terminar": False,
        }
    return {
        "texto": (
            f"¡Excelente! Ya reunimos todo lo clave sobre **{etiqueta_saber}**. "
            "Si quieres añadir un último consejo práctico puedes escribirlo, o pulsa "
            "«Terminar café y generar procedimiento» para armar tu guía."
        ),
        "modo": "sin_internet",
        "terminar": True,
    }


# ---------------------------------------------------------------------------
# 2. Generación de procedimiento: generar_procedimiento
# ---------------------------------------------------------------------------

def generar_procedimiento(
    saber: dict[str, Any],
    mentor: str,
    mensajes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Sintetiza la entrevista del Café en un procedimiento claro en Markdown."""
    nombre = saber.get("nombre") or "Procedimiento"
    codigo = saber.get("codigo") or ""
    encabezado = f"{codigo} — {nombre}" if codigo else nombre
    respuestas = [
        str(m.get("texto", "")).strip()
        for m in (mensajes or [])
        if m.get("autor") == "persona" and str(m.get("texto", "")).strip()
    ]

    if _obtener_api_key() and respuestas:
        conversacion = "\n".join(
            f"- {'Mentor' if m.get('autor') == 'persona' else 'Entrevistador'}: {m.get('texto', '')}"
            for m in (mensajes or [])
        )
        sistema = (
            "Redacta un procedimiento operativo claro, práctico y fiel a lo que dijo el mentor, "
            "en español sencillo y formato Markdown. No inventes pasos que el mentor no mencionó. "
            "Incluye: título, autor (mentor), cuándo se hace y preparación, paso a paso numerado, "
            "errores comunes y consejos prácticos, y verificación final."
        )
        usuario = f"Saber: {encabezado}\nMentor: {mentor}\nEntrevista:\n{conversacion}"
        salida = _llamar_groq(
            [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
            esperar_json=False,
        )
        if salida and len(salida) > 60:
            return {"contenido_md": salida, "modo": "ia"}

    # Modo sin internet: estructura clara conservando íntegro lo dicho por el mentor
    bloques: list[str] = [
        f"# {encabezado}",
        "",
        f"**Autor (mentor):** {mentor}  ",
        f"**Área:** {saber.get('area') or 'General'}",
        "",
    ]
    if not respuestas:
        bloques.extend(
            [
                "## Descripción general",
                saber.get("descripcion") or f"Guía práctica para ejecutar {nombre}.",
                "",
                "## Paso a paso",
                "1. Revisar los insumos e información previa antes de iniciar.",
                "2. Ejecutar la actividad siguiendo los estándares de la empresa.",
                "3. Verificar el resultado final con el responsable del área.",
            ]
        )
        return {"contenido_md": "\n".join(bloques), "modo": "sin_internet"}

    bloques.extend(["## 1. Cuándo se realiza y preparación", respuestas[0], ""])

    if len(respuestas) >= 2:
        bloques.append("## 2. Paso a paso")
        pasos_crudos = [
            p.strip()
            for p in re.split(r"[\n;]+", respuestas[1])
            if p.strip()
        ]
        if len(pasos_crudos) <= 1:
            bloques.append(f"1. {respuestas[1]}")
        else:
            for idx, paso in enumerate(pasos_crudos, start=1):
                paso_limpio = re.sub(r"^\d+[\.\)]\s*", "", paso)
                bloques.append(f"{idx}. {paso_limpio}")
        bloques.append("")

    if len(respuestas) >= 3:
        bloques.extend(["## 3. Errores comunes y consejos prácticos", f"- {respuestas[2]}", ""])

    if len(respuestas) >= 4:
        bloques.append("## 4. Verificación final y notas adicionales")
        for extra in respuestas[3:]:
            bloques.append(f"- {extra}")
        bloques.append("")
    else:
        bloques.extend(
            [
                "## 4. Verificación final",
                "- Confirmar que los soportes y registros queden completos antes de cerrar la tarea.",
                "",
            ]
        )

    return {"contenido_md": "\n".join(bloques).strip(), "modo": "sin_internet"}


# ---------------------------------------------------------------------------
# 3. Asistente de consultas: responder_consulta
# ---------------------------------------------------------------------------

def responder_consulta(
    pregunta: str,
    procedimientos: list[dict[str, Any]],
) -> dict[str, Any]:
    """Responde una pregunta citando únicamente procedimientos validados; detecta lagunas."""
    pregunta_limpia = (pregunta or "").strip()
    if not pregunta_limpia or not procedimientos:
        return {
            "respuesta": (
                "Todavía no hay procedimientos validados que respondan esta pregunta. "
                "La dejé anotada como una laguna de conocimiento para que el equipo la documente."
            ),
            "fuentes": [],
            "es_laguna": True,
            "modo": "sin_internet",
        }

    tokens_preg = _tokens_clave(pregunta_limpia)
    puntuados: list[tuple[int, dict[str, Any]]] = []
    for proc in procedimientos:
        texto_proc = f"{proc.get('saber', '')} {proc.get('autor', '')} {proc.get('contenido_md', '')}"
        tokens_proc = _tokens_clave(texto_proc)
        coincidencias = len(tokens_preg & tokens_proc)
        # Bonifica coincidencia directa en el nombre del saber
        coincidencias += 2 * len(tokens_preg & _tokens_clave(proc.get("saber", "")))
        if coincidencias > 0:
            puntuados.append((coincidencias, proc))

    puntuados.sort(key=lambda par: par[0], reverse=True)
    relevantes = [p for _, p in puntuados[:3]]

    if not relevantes:
        return {
            "respuesta": (
                f"No encontré información validada en los procedimientos actuales sobre «{pregunta_limpia}». "
                "Registré esta duda como una **laguna de conocimiento** para que un mentor la resuelva en un próximo café."
            ),
            "fuentes": [],
            "es_laguna": True,
            "modo": "sin_internet",
        }

    # Intento con Groq si está configurado
    if _obtener_api_key():
        contexto = "\n\n".join(
            f"[ID={p['id']} | Saber={p.get('saber', '')} | Autor={p.get('autor', '')}]\n{p.get('contenido_md', '')}"
            for p in relevantes
        )
        sistema = (
            "Eres el asistente de conocimiento de una pyme. Responde en español sencillo SOLO con la "
            "información de los procedimientos entregados. Cita siempre el nombre del autor (mentor) "
            "y el saber. Si los procedimientos NO responden la pregunta, marca es_laguna=true. "
            'Devuelve SOLO JSON válido: {"respuesta": "...", "es_laguna": false, "ids_usados": [1]}.'
        )
        usuario = f"Pregunta del aprendiz: {pregunta_limpia}\n\nProcedimientos validados:\n{contexto}"
        parsed = _extraer_json(
            _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                esperar_json=True,
            )
        )
        if parsed and isinstance(parsed.get("respuesta"), str) and parsed["respuesta"].strip():
            es_laguna = bool(parsed.get("es_laguna", False))
            ids_usados = set(parsed.get("ids_usados") or [])
            fuentes_ia = [
                {
                    "procedimiento_id": p["id"],
                    "saber": p.get("saber", ""),
                    "autor": p.get("autor", ""),
                }
                for p in relevantes
                if not es_laguna and (not ids_usados or p["id"] in ids_usados)
            ]
            return {
                "respuesta": parsed["respuesta"].strip(),
                "fuentes": fuentes_ia,
                "es_laguna": es_laguna,
                "modo": "ia",
            }

    # Modo sin internet: selecciona los fragmentos más relevantes y cita al autor
    principal = relevantes[0]
    oraciones = _extraer_oraciones(principal.get("contenido_md", ""))
    oraciones_rank = sorted(
        oraciones,
        key=lambda o: len(tokens_preg & _tokens_clave(o)),
        reverse=True,
    )
    extracto = oraciones_rank[:3] if oraciones_rank else [principal.get("contenido_md", "").strip()[:300]]
    cuerpo = "\n".join(f"- {o}" for o in extracto if o)

    fuentes = [
        {
            "procedimiento_id": p["id"],
            "saber": p.get("saber", ""),
            "autor": p.get("autor", ""),
        }
        for p in relevantes[:2]
    ]
    respuesta = (
        f"Según el procedimiento de **{principal.get('saber', 'este saber')}** "
        f"documentado por **{principal.get('autor', 'el mentor')}**:\n\n"
        f"{cuerpo}"
    )
    return {
        "respuesta": respuesta,
        "fuentes": fuentes,
        "es_laguna": False,
        "modo": "sin_internet",
    }


# ---------------------------------------------------------------------------
# 4. Simulacro práctico: generar_simulacro
# ---------------------------------------------------------------------------

def _validar_preguntas(preguntas: Any) -> list[dict[str, Any]] | None:
    if not isinstance(preguntas, list) or len(preguntas) != 5:
        return None
    limpias: list[dict[str, Any]] = []
    for item in preguntas:
        if not isinstance(item, dict):
            return None
        enunciado = str(item.get("pregunta", "")).strip()
        opciones = item.get("opciones")
        correcta = item.get("correcta")
        if (
            not enunciado
            or not isinstance(opciones, list)
            or len(opciones) != 4
            or not all(isinstance(o, str) and o.strip() for o in opciones)
            or not isinstance(correcta, int)
            or not (0 <= correcta <= 3)
        ):
            return None
        limpias.append(
            {
                "pregunta": enunciado,
                "opciones": [o.strip() for o in opciones],
                "correcta": correcta,
            }
        )
    return limpias


def generar_simulacro(procedimiento: dict[str, Any]) -> dict[str, Any]:
    """Genera exactamente 5 preguntas de opción múltiple (4 opciones cada una) para el simulacro."""
    saber = procedimiento.get("saber") or procedimiento.get("saber_nombre") or "este procedimiento"
    autor = procedimiento.get("autor") or procedimiento.get("autor_nombre") or "el mentor"
    contenido = procedimiento.get("contenido_md") or ""

    if _obtener_api_key() and contenido.strip():
        sistema = (
            "Crea exactamente 5 preguntas prácticas de opción múltiple en español sencillo para verificar "
            "que un aprendiz entendió el procedimiento. Cada pregunta debe tener exactamente 4 opciones "
            "y un índice entero 'correcta' entre 0 y 3. "
            'Responde SOLO JSON válido: {"preguntas": [{"pregunta": "...", "opciones": ["a","b","c","d"], "correcta": 0}]}.'
        )
        usuario = f"Saber: {saber}\nAutor: {autor}\nProcedimiento:\n{contenido}"
        parsed = _extraer_json(
            _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                esperar_json=True,
            )
        )
        validas = _validar_preguntas(parsed.get("preguntas") if parsed else None)
        if validas:
            return {"preguntas": validas, "modo": "ia"}

    # Respaldo determinista sin internet: siempre 5 preguntas válidas basadas en el procedimiento
    oraciones = _extraer_oraciones(contenido)

    def _recortar(txt: str, maximo: int = 110) -> str:
        t = txt.strip()
        return t if len(t) <= maximo else t[: maximo - 3].rstrip() + "..."

    paso_1 = _recortar(oraciones[0]) if len(oraciones) >= 1 else f"Revisar los requisitos previos de {saber}."
    paso_2 = _recortar(oraciones[1]) if len(oraciones) >= 2 else f"Seguir en orden el procedimiento documentado de {saber}."
    paso_3 = _recortar(oraciones[2]) if len(oraciones) >= 3 else "Verificar errores frecuentes antes de avanzar."
    paso_4 = _recortar(oraciones[-1]) if len(oraciones) >= 4 else "Confirmar soportes y cierre completo de la tarea."

    preguntas = [
        {
            "pregunta": f"¿Cuál es el tema principal de este procedimiento documentado por {autor}?",
            "opciones": [
                saber,
                "Mantenimiento eléctrico externo de la sede",
                "Campaña de publicidad en redes sociales",
                "Selección de personal directivo",
            ],
            "correcta": 0,
        },
        {
            "pregunta": f"Al iniciar la tarea de «{saber}», ¿qué indica la guía?",
            "opciones": [
                "Omitir la preparación previa para ahorrar tiempo",
                paso_1,
                "Improvisar el orden sin revisar requisitos",
                "Delegar el inicio sin dejar registro",
            ],
            "correcta": 1,
        },
        {
            "pregunta": f"Durante la ejecución de «{saber}», ¿cuál acción corresponde al procedimiento?",
            "opciones": [
                "Saltarse los pasos intermedios si hay afán",
                "Cambiar los criterios sin avisar al equipo",
                paso_2,
                "Cerrar la tarea sin hacer comprobaciones",
            ],
            "correcta": 2,
        },
        {
            "pregunta": "¿Qué recomienda la guía para evitar errores o asegurar la calidad?",
            "opciones": [
                "Ignorar las alertas o inconsistencias menores",
                "Repetir el trabajo solo si el cliente reclama",
                "Evitar consultar al mentor cuando surjan dudas",
                paso_3,
            ],
            "correcta": 3,
        },
        {
            "pregunta": f"Para dar por bien cerrada la tarea de «{saber}», ¿qué corresponde hacer?",
            "opciones": [
                paso_4,
                "Darla por terminada sin verificar soportes",
                "Borrar el historial para empezar en blanco",
                "Aprobar el propio trabajo sin validación del mentor",
            ],
            "correcta": 0,
        },
    ]
    return {"preguntas": preguntas, "modo": "sin_internet"}


# ---------------------------------------------------------------------------
# 5. Mapa de procesos: mapear_procedimiento, sugerir_procesos, sugerir_saberes
# ---------------------------------------------------------------------------

def mapear_procedimiento(
    procedimiento: dict[str, Any],
    actividades: list[dict[str, Any]],
) -> dict[str, Any]:
    """Determina qué actividades (pasos) de un proceso quedan cubiertas por un procedimiento."""
    contenido = str(procedimiento.get("contenido_md") or "").strip()
    if not actividades:
        return {"coberturas": [], "modo": "sin_internet"}

    # Intento con Groq si está configurado
    if _obtener_api_key() and contenido:
        lista_act = "\n".join(
            f"- ID={a.get('id')} | {a.get('nombre', '')}: {a.get('descripcion', '')}"
            for a in actividades
        )
        sistema = (
            "Analiza un procedimiento operativo y una lista de actividades de un proceso de cualquier empresa. "
            "Indica para cada actividad si el procedimiento explica o cubre esa actividad (cubierta=true/false) "
            "y extrae un fragmento corto literal del procedimiento que la respalde (vacío si no la cubre). "
            'Devuelve SOLO JSON válido: {"coberturas": [{"actividad_id": 1, "cubierta": true, "fragmento": "..."}]}.'
        )
        usuario = f"Procedimiento:\n{contenido}\n\nActividades:\n{lista_act}"
        parsed = _extraer_json(
            _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                esperar_json=True,
            )
        )
        if parsed and isinstance(parsed.get("coberturas"), list):
            por_id = {c.get("actividad_id"): c for c in parsed["coberturas"] if isinstance(c, dict)}
            if all(a.get("id") in por_id for a in actividades):
                return {
                    "coberturas": [
                        {
                            "actividad_id": a.get("id"),
                            "cubierta": bool(por_id[a.get("id")].get("cubierta")),
                            "fragmento": str(por_id[a.get("id")].get("fragmento") or "").strip()[:180],
                        }
                        for a in actividades
                    ],
                    "modo": "ia",
                }

    # Respaldo sin internet: similitud por palabras clave sin tildes con umbral
    tokens_proc = _tokens_clave(contenido + " " + str(procedimiento.get("saber") or ""))
    oraciones = _extraer_oraciones(contenido)
    coberturas: list[dict[str, Any]] = []

    for act in actividades:
        act_id = act.get("id")
        texto_act = f"{act.get('nombre', '')} {act.get('descripcion', '')}"
        tokens_act = _tokens_clave(texto_act)
        if not tokens_act or not tokens_proc:
            coberturas.append({"actividad_id": act_id, "cubierta": False, "fragmento": ""})
            continue

        comunes = tokens_act & tokens_proc
        proporcion = len(comunes) / max(1, len(tokens_act))
        cubierta = len(comunes) >= 2 or (len(tokens_act) <= 3 and len(comunes) >= 1) or proporcion >= 0.35

        fragmento = ""
        if cubierta and oraciones:
            mejor_or = max(oraciones, key=lambda o: len(tokens_act & _tokens_clave(o)))
            fragmento = mejor_or[:180]
        elif cubierta:
            fragmento = contenido[:180]

        coberturas.append(
            {
                "actividad_id": act_id,
                "cubierta": bool(cubierta),
                "fragmento": fragmento,
            }
        )

    return {"coberturas": coberturas, "modo": "sin_internet"}


def sugerir_procesos(empresa: dict[str, Any]) -> dict[str, Any]:
    """Propone de 3 a 5 procesos clave (con 4 a 7 actividades cada uno) para cualquier empresa."""
    nombre = str(empresa.get("nombre") or "la empresa").strip()
    sector = str(empresa.get("sector") or "").strip()
    descripcion = str(empresa.get("descripcion") or "").strip()

    if _obtener_api_key():
        sistema = (
            "Eres un consultor de procesos para pymes de cualquier sector. "
            "Con base únicamente en el nombre, sector y descripción de la empresa, propón entre 3 y 5 procesos "
            "clave del negocio, cada uno con 4 a 7 actividades ordenadas (orden 1..n). "
            "Usa español sencillo, sin suponer un sector distinto al indicado. "
            'Devuelve SOLO JSON válido: {"procesos": [{"nombre": "...", "descripcion": "...", "area": "...", '
            '"actividades": [{"orden": 1, "nombre": "...", "descripcion": "..."}]}]}.'
        )
        usuario = f"Empresa: {nombre}\nSector: {sector or 'No especificado'}\nDescripción: {descripcion or 'Sin descripción adicional'}"
        parsed = _extraer_json(
            _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                esperar_json=True,
            )
        )
        if parsed and isinstance(parsed.get("procesos"), list) and 3 <= len(parsed["procesos"]) <= 5:
            limpios = []
            for p in parsed["procesos"]:
                acts = p.get("actividades") or []
                if isinstance(p, dict) and p.get("nombre") and 4 <= len(acts) <= 7:
                    limpios.append(
                        {
                            "nombre": str(p["nombre"]).strip(),
                            "descripcion": str(p.get("descripcion") or "").strip(),
                            "area": str(p.get("area") or "Operaciones").strip(),
                            "actividades": [
                                {
                                    "orden": idx,
                                    "nombre": str(a.get("nombre") or f"Paso {idx}").strip(),
                                    "descripcion": str(a.get("descripcion") or "").strip(),
                                }
                                for idx, a in enumerate(acts, start=1)
                            ],
                        }
                    )
            if len(limpios) >= 3:
                return {"procesos": limpios, "modo": "ia"}

    # Respaldo sin internet: plantilla más parecida por sector o palabras clave
    pl = _plantilla_mas_parecida(f"{sector} {descripcion} {nombre}")
    if pl and pl.get("procesos"):
        procesos_pl = [
            {
                "nombre": p["nombre"],
                "descripcion": p.get("descripcion", ""),
                "area": p.get("area", "Operaciones"),
                "actividades": [
                    {
                        "orden": idx,
                        "nombre": a["nombre"],
                        "descripcion": a.get("descripcion", ""),
                    }
                    for idx, a in enumerate(p.get("actividades") or [], start=1)
                ],
            }
            for p in pl["procesos"]
        ]
        return {"procesos": procesos_pl, "modo": "sin_internet"}

    # Fallback genérico si no hubiera carpeta plantillas/
    genericos = [
        {
            "nombre": "Atención comercial y venta",
            "descripcion": "Captación de clientes, cotización y cierre de pedidos.",
            "area": "Comercial",
            "actividades": [
                {"orden": 1, "nombre": "Recibir solicitud del cliente", "descripcion": "Registrar necesidad y plazo."},
                {"orden": 2, "nombre": "Preparar propuesta o cotización", "descripcion": "Calcular costos y tiempos."},
                {"orden": 3, "nombre": "Confirmar condiciones y pedido", "descripcion": "Acordar entrega y pago."},
                {"orden": 4, "nombre": "Hacer seguimiento posventa", "descripcion": "Confirmar satisfacción del cliente."},
            ],
        },
        {
            "nombre": "Operación y entrega del servicio o producto",
            "descripcion": "Alistamiento, ejecución principal, control de calidad y entrega.",
            "area": "Operaciones",
            "actividades": [
                {"orden": 1, "nombre": "Alistar insumos y herramientas", "descripcion": "Verificar disponibilidad antes de iniciar."},
                {"orden": 2, "nombre": "Ejecutar la actividad principal", "descripcion": "Cumplir estándares de la empresa."},
                {"orden": 3, "nombre": "Verificar calidad antes de entregar", "descripcion": "Revisar criterios de aceptación."},
                {"orden": 4, "nombre": "Realizar entrega y registro", "descripcion": "Dejar constancia con el cliente."},
            ],
        },
        {
            "nombre": "Administración y control financiero",
            "descripcion": "Facturación, compras, cartera y cumplimiento legal.",
            "area": "Administración",
            "actividades": [
                {"orden": 1, "nombre": "Gestionar compras a proveedores", "descripcion": "Reponer insumos críticos a tiempo."},
                {"orden": 2, "nombre": "Emitir facturación y cobros", "descripcion": "Facturar entregas y controlar cartera."},
                {"orden": 3, "nombre": "Liquidar nómina y obligaciones", "descripcion": "Cumplir pagos laborales y fiscales."},
                {"orden": 4, "nombre": "Consolidar cierre mensual", "descripcion": "Revisar resultados y respaldos."},
            ],
        },
    ]
    return {"procesos": genericos, "modo": "sin_internet"}


def sugerir_saberes(proceso: dict[str, Any]) -> dict[str, Any]:
    """Propone saberes clave (verbo + objeto + contexto) asociados a los pasos de un proceso."""
    nombre_proc = str(proceso.get("nombre") or "Proceso").strip()
    desc_proc = str(proceso.get("descripcion") or "").strip()
    acts_proc = proceso.get("actividades") or []

    if _obtener_api_key():
        acts_txt = "\n".join(
            f"- Paso {a.get('orden', i)}: {a.get('nombre', '')} — {a.get('descripcion', '')}"
            for i, a in enumerate(acts_proc, start=1)
        )
        sistema = (
            "Eres un especialista en gestión del conocimiento para pymes de cualquier sector. "
            "Para el proceso entregado, propone de 3 a 6 saberes clave con nombre en forma "
            "'verbo en infinitivo + objeto + contexto'. Cada saber debe indicar componente "
            "('humano'|'estructural'|'relacional'), criticidad (1..5), horas_aprendizaje, dias_parada "
            "y lista de números de orden de actividades que cubre. "
            'Devuelve SOLO JSON válido: {"saberes": [{"nombre": "...", "componente": "humano", '
            '"criticidad": 4, "horas_aprendizaje": 60, "dias_parada": 3, "actividades": [1]}]}.'
        )
        usuario = f"Proceso: {nombre_proc}\nDescripción: {desc_proc}\nActividades:\n{acts_txt}"
        parsed = _extraer_json(
            _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                esperar_json=True,
            )
        )
        if parsed and isinstance(parsed.get("saberes"), list) and parsed["saberes"]:
            limpios = []
            for s in parsed["saberes"]:
                if isinstance(s, dict) and s.get("nombre"):
                    comp = s.get("componente", "humano")
                    if comp not in ("humano", "estructural", "relacional"):
                        comp = "humano"
                    limpios.append(
                        {
                            "nombre": str(s["nombre"]).strip(),
                            "componente": comp,
                            "criticidad": max(1, min(5, int(s.get("criticidad", 3)))),
                            "horas_aprendizaje": max(0.0, float(s.get("horas_aprendizaje", 40))),
                            "dias_parada": max(0.0, float(s.get("dias_parada", 2))),
                            "actividades": [int(x) for x in (s.get("actividades") or [1])],
                        }
                    )
            if limpios:
                return {"saberes": limpios, "modo": "ia"}

    # Respaldo sin internet: busca el proceso más parecido en las plantillas sectoriales
    texto_busqueda = " ".join(
        [nombre_proc, desc_proc, str(proceso.get("area") or ""), str(proceso.get("sector") or "")]
        + [f"{a.get('nombre', '')} {a.get('descripcion', '')}" for a in acts_proc]
    )
    pl = _plantilla_mas_parecida(texto_busqueda)
    if pl and pl.get("procesos") and pl.get("saberes"):
        tokens_q = _tokens_clave(texto_busqueda)
        mejor_proc = max(
            pl["procesos"],
            key=lambda p: len(
                tokens_q
                & _tokens_clave(
                    p.get("nombre", "")
                    + " "
                    + p.get("descripcion", "")
                    + " "
                    + " ".join(a.get("nombre", "") for a in p.get("actividades") or [])
                )
            ),
        )
        saberes_por_cod = {s["codigo"]: s for s in pl["saberes"]}
        ordenes_por_cod: dict[str, list[int]] = {}
        for act in mejor_proc.get("actividades") or []:
            for cod in act.get("saberes") or []:
                ordenes_por_cod.setdefault(cod, []).append(int(act["orden"]))

        sugeridos = []
        for cod, ordenes in ordenes_por_cod.items():
            s = saberes_por_cod.get(cod)
            if s:
                sugeridos.append(
                    {
                        "nombre": s["nombre"],
                        "componente": s["componente"],
                        "criticidad": int(s["criticidad"]),
                        "horas_aprendizaje": float(s["horas_aprendizaje"]),
                        "dias_parada": float(s["dias_parada"]),
                        "actividades": sorted(set(ordenes)),
                    }
                )
        if sugeridos:
            return {"saberes": sugeridos, "modo": "sin_internet"}

    # Fallback genérico si no hubiera plantillas
    return {
        "saberes": [
            {
                "nombre": f"Ejecutar y controlar las actividades clave de {nombre_proc.lower()}",
                "componente": "estructural",
                "criticidad": 4,
                "horas_aprendizaje": 60.0,
                "dias_parada": 3.0,
                "actividades": [int(a.get("orden", i)) for i, a in enumerate(acts_proc, start=1)] or [1],
            }
        ],
        "modo": "sin_internet",
    }
