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
_MODELO_GROQ = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
_MODELOS_GROQ_FALLBACK = ("openai/gpt-oss-20b", "qwen/qwen3.8-27b")
_TIMEOUT_SEG = 20

_SALUDOS_Y_CORTOS = {
    "hola", "buenas", "buenos", "dias", "tardes", "noches", "hey", "ey", "alo",
    "ok", "okay", "si", "listo", "dale", "claro", "bien", "gracias", "perfecto",
    "vale", "genial", "super", "entendido", "de", "acuerdo", "ya", "voy",
    "empecemos", "comencemos", "saludos", "holi", "que", "tal", "como", "estas",
    "estoy", "aqui", "aca", "emm", "eh", "mmm", "aja", "sip", "nope", "no",
}

_PREFIJOS_PREGUNTA = (
    "como se ", "como hago ", "como puedo ", "que es ", "donde se ", "quien sabe ",
    "cual es ", "cuales son ", "por que ", "puedes explicar", "me puedes decir",
    "me explicas", "sabes como ", "donde encuentro ", "que hago si ",
)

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

def _clave_desde_db() -> str | None:
    """Lee la clave opcional de Groq guardada en la tabla `empresa` (si existe la base)."""
    try:
        import sqlite3

        if not config.DB_PATH.exists():
            return None
        conn = sqlite3.connect(config.DB_PATH)
        try:
            fila = conn.execute("SELECT groq_api_key FROM empresa ORDER BY id LIMIT 1").fetchone()
            if fila and isinstance(fila[0], str) and fila[0].strip():
                return fila[0].strip()
        finally:
            conn.close()
    except Exception:
        pass
    return None


def _obtener_api_key() -> str | None:
    if os.environ.get("RELEVO_SIN_INTERNET", "").strip() == "1":
        return None
    # 1. st.secrets (.streamlit/secrets.toml)
    try:
        import streamlit as st

        valor = st.secrets.get("GROQ_API_KEY", "")
        if isinstance(valor, str) and valor.strip():
            return valor.strip()
    except Exception:
        pass
    # 2. Variable de entorno
    clave = os.environ.get("GROQ_API_KEY", "").strip()
    if clave:
        return clave
    # 3. Campo opcional en la tabla empresa (Panel → Configuración)
    return _clave_desde_db()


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
        "detalle": "Sin GROQ_API_KEY: operando en modo local sin internet.",
    }


def _llamar_groq(mensajes_llm: list[dict[str, str]], esperar_json: bool = False) -> str | None:
    clave = _obtener_api_key()
    if not clave:
        return None
    modelos = [_MODELO_GROQ] + [m for m in _MODELOS_GROQ_FALLBACK if m != _MODELO_GROQ]
    headers = {
        "Authorization": f"Bearer {clave}",
        "Content-Type": "application/json",
    }
    for modelo in modelos:
        for usar_json_fmt in ([True, False] if esperar_json else [False]):
            payload: dict[str, Any] = {
                "model": modelo,
                "messages": mensajes_llm,
                "temperature": 0.2,
                "max_tokens": 2000,
            }
            if usar_json_fmt:
                payload["response_format"] = {"type": "json_object"}
            if modelo.startswith("openai/gpt-oss"):
                payload["reasoning_effort"] = "medium"
            try:
                resp = requests.post(_GROQ_URL, headers=headers, json=payload, timeout=_TIMEOUT_SEG)
                if resp.status_code == 400 and usar_json_fmt:
                    continue
                resp.raise_for_status()
                data = resp.json()
                contenido = (data["choices"][0]["message"].get("content") or "").strip()
                if contenido:
                    return contenido
            except Exception:
                break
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


def es_saludo_o_vacio(texto: str) -> bool:
    """True si el mensaje es solo un saludo corto, confirmación o relleno sin contenido técnico."""
    limpio = (texto or "").strip()
    if not limpio:
        return True
    if "?" in limpio or "¿" in limpio:
        # Si es solo "¿cómo estás?" o "¿qué tal?", es saludo; otras preguntas no son saludo
        palabras_q = re.findall(r"[a-z0-9]+", _normalizar(limpio))
        return bool(palabras_q) and all(p in _SALUDOS_Y_CORTOS for p in palabras_q)
    norm = _normalizar(limpio)
    palabras = re.findall(r"[a-z0-9]+", norm)
    if not palabras:
        return True
    if all(p in _SALUDOS_Y_CORTOS for p in palabras):
        return True
    if len(palabras) < 4:
        tokens_utiles = _tokens_clave(limpio) - _SALUDOS_Y_CORTOS
        if not tokens_utiles:
            return True
    return False


def es_pregunta_usuario(texto: str) -> bool:
    """True si el usuario está haciendo una pregunta en lugar de explicar un paso técnico."""
    limpio = (texto or "").strip()
    if not limpio:
        return False
    if es_saludo_o_vacio(limpio):
        return False
    if "?" in limpio or "¿" in limpio:
        return True
    norm = _normalizar(limpio)
    return any(norm.startswith(pref) for pref in _PREFIJOS_PREGUNTA)


def es_respuesta_tecnica(texto: str) -> bool:
    """True si el mensaje contiene explicación útil (no es saludo corto ni pregunta del usuario)."""
    limpio = (texto or "").strip()
    return bool(limpio) and not es_saludo_o_vacio(limpio) and not es_pregunta_usuario(limpio)


def _acortar_respuesta(texto: str, max_lineas: int = 7) -> str:
    """Garantiza respuestas breves (máximo 6-8 líneas) aptas para una interfaz de chat."""
    lineas = [ln.rstrip() for ln in (texto or "").strip().splitlines() if ln.strip()]
    if len(lineas) <= max_lineas:
        return "\n".join(lineas)
    return "\n".join(lineas[:max_lineas])


_MARCA_NUMERADA = re.compile(r"(?<![\w.,/])(\d{1,2})[.)]\s+(?=\S)")
_ES_ITEM = re.compile(r"^\s*(\d{1,2}[.)]|[-*•])\s+")


def _partir_numeracion_en_linea(linea: str) -> str:
    """«Resumen. 1. Paso uno 2. Paso dos» → cada paso en su propia línea (solo si los números son seguidos)."""
    marcas = list(_MARCA_NUMERADA.finditer(linea))
    if len(marcas) < 2:
        return linea
    mejor: list[re.Match] = []
    actual: list[re.Match] = [marcas[0]]
    for m in marcas[1:]:
        if int(m.group(1)) == int(actual[-1].group(1)) + 1:
            actual.append(m)
        else:
            mejor = max(mejor, actual, key=len)
            actual = [m]
    mejor = max(mejor, actual, key=len)
    if len(mejor) < 2:
        return linea
    partes, previo = [], 0
    for m in mejor:
        if m.start() > previo:
            partes.append(linea[previo:m.start()].rstrip())
        previo = m.start()
    partes.append(linea[previo:])
    return "\n".join(p for p in partes if p.strip())


def formatear_markdown(texto: str | None) -> str:
    """Deja la respuesta en Markdown real: listas numeradas y viñetas una por línea (hoy salían pegadas en un
    párrafo) y una línea en blanco entre párrafos y antes/después de cada lista."""
    if not texto:
        return ""
    plano = str(texto).replace("\r\n", "\n").replace("\\n", "\n")
    lineas: list[str] = []
    for linea in plano.split("\n"):
        linea = _partir_numeracion_en_linea(linea.rstrip())
        linea = re.sub(r"\s+[•·]\s+", "\n- ", linea)
        lineas.extend(linea.split("\n"))
    salida: list[str] = []
    previo = None
    for linea in lineas:
        if not linea.strip():
            previo = "blanco"
            continue
        es_item = bool(_ES_ITEM.match(linea))
        if es_item and linea.lstrip().startswith("•"):
            linea = linea.replace("•", "-", 1)
        tipo = "item" if es_item else "texto"
        if salida and not (tipo == "item" and previo == "item"):
            salida.append("")
        salida.append(linea.rstrip() if es_item else linea.strip())
        previo = tipo
    return "\n".join(salida)


def _limitar_lineas(texto: str, max_lineas: int = 45) -> str:
    """Recorta respuestas desbordadas sin quitar las líneas en blanco (que separan párrafos y listas)."""
    lineas = (texto or "").strip().split("\n")
    return "\n".join(lineas[:max_lineas]).strip()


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
# 1. Entrevista del Café: siguiente_pregunta y conversar_cafe
# ---------------------------------------------------------------------------

def _pregunta_guion_paso(
    etiqueta_saber: str,
    n_resp: int,
    pendientes: list[str],
    lagunas: list[str],
) -> tuple[str, bool]:
    """Devuelve (pregunta_concreta, terminar) según el número de respuestas técnicas válidas."""
    if pendientes:
        if n_resp == 0:
            return (
                f"Cuéntame sobre el paso «{pendientes[0]}» de **{etiqueta_saber}**: "
                "¿cómo lo haces en la práctica y qué revisas antes de empezar?",
                False,
            )
        if n_resp < len(pendientes):
            return (
                f"Muy claro. Sigamos con el siguiente paso del proceso: «{pendientes[n_resp]}». "
                "Cuéntame cómo lo ejecutas y qué detalles clave debe cuidar alguien nuevo.",
                False,
            )
        if n_resp == len(pendientes):
            if lagunas:
                return (
                    f"Además, en el equipo quedó esta duda pendiente: «{lagunas[0]}». "
                    "Cuéntame cómo la resuelves y cuáles son los errores más comunes que debemos evitar.",
                    False,
                )
            return (
                "Para cerrar, cuéntame cuáles son los errores más frecuentes en esta tarea "
                "y qué comprobación final haces antes de darla por terminada.",
                False,
            )
        return (
            f"¡Excelente! Ya cubrimos las actividades clave de **{etiqueta_saber}**. "
            "Si quieres agregar un último consejo práctico hazlo ahora, o pulsa el botón para armar tu guía.",
            True,
        )

    if n_resp == 0:
        return (
            f"Cuéntame desde el comienzo sobre **{etiqueta_saber}**: "
            "¿cuándo te toca hacer esta tarea y qué revisas o alistas antes de empezar?",
            False,
        )
    if n_resp == 1:
        return (
            "Muy claro. Ahora cuéntame el paso a paso: "
            "¿cuáles son los pasos principales en orden para hacer bien esta tarea de principio a fin?",
            False,
        )
    if n_resp == 2:
        return (
            "Buenísimo. Cuéntame ahora sobre los detalles que solo da la experiencia: "
            "¿cuáles son los errores más comunes de alguien nuevo y cómo los evitas tú?",
            False,
        )
    if n_resp == 3:
        if lagunas:
            return (
                f"Además, en el equipo quedó esta duda pendiente: «{lagunas[0]}». "
                "Cuéntame cómo la resuelves en la práctica y qué verificas al final para dar la tarea por bien hecha.",
                False,
            )
        return (
            "Para cerrar el recorrido, cuéntame: ¿qué formatos, herramientas o comprobaciones finales "
            "revisas antes de dar la tarea por terminada?",
            False,
        )
    return (
        f"¡Excelente! Ya reunimos todo lo clave sobre **{etiqueta_saber}**. "
        "Si quieres añadir un último consejo práctico puedes escribirlo, o pulsa el botón para armar tu guía.",
        True,
    )


def siguiente_pregunta(
    saber: dict[str, Any],
    mensajes: list[dict[str, Any]],
    lagunas: list[str] | None = None,
) -> dict[str, Any]:
    """Genera la siguiente pregunta cálida para entrevistar al mentor en el Café.

    Lee el historial completo y reacciona al último mensaje del usuario: saludos cortos
    o preguntas del mentor no queman turnos ni cierran la entrevista.
    """
    nombre = saber.get("nombre") or "este saber"
    codigo = saber.get("codigo") or ""
    etiqueta_saber = f"{codigo} ({nombre})" if codigo else nombre
    lagunas = [str(l).strip() for l in (lagunas or []) if str(l).strip()]
    pendientes = [
        _texto_actividad(a)
        for a in (saber.get("actividades_pendientes") or [])
        if _texto_actividad(a)
    ]

    mensajes_lista = list(mensajes or [])
    respuestas_persona = [m for m in mensajes_lista if m.get("autor") == "persona"]
    respuestas_validas = [m for m in respuestas_persona if es_respuesta_tecnica(str(m.get("texto") or ""))]
    n_resp = len(respuestas_validas)
    ultimo_msg = str(respuestas_persona[-1].get("texto") or "").strip() if respuestas_persona else ""
    ultimo_es_valido = (not respuestas_persona) or es_respuesta_tecnica(ultimo_msg)

    # Intento con Groq si está configurado
    if _obtener_api_key():
        lagunas_txt = "\n".join(f"- {l}" for l in lagunas) if lagunas else "Ninguna"
        pendientes_txt = "\n".join(f"- {p}" for p in pendientes) if pendientes else "Ninguna"
        sistema = (
            "Eres un entrevistador cálido y cercano de una empresa colombiana que ayuda a un mentor "
            "a documentar lo que sabe hacer, en español colombiano neutro, de tú y sin tecnicismos. "
            "Responde en máximo 4 a 6 líneas cortas.\n"
            "REGLAS CRÍTICAS DE CONVERSACIÓN:\n"
            "1. Lee y reacciona SIEMPRE primero a lo último que escribió el usuario.\n"
            "2. Si el usuario solo saluda ('Hola', 'Buenas', 'Listo', 'Ok'), salúdalo con calidez y hazle "
            "la primera pregunta concreta sobre cómo realiza la tarea, con terminar=false.\n"
            "3. Si el usuario hace una pregunta en medio del café (ej. '¿cómo se saca un certificado?'), "
            "respóndele brevemente o aclárale con amabilidad que justo quieres documentar cómo lo hace él "
            "en la empresa, y retoma la pregunta sin saltar bruscamente de tema (terminar=false).\n"
            "4. Si el usuario da una explicación útil, reconoce un detalle específico de lo que dijo "
            "('Buen punto lo de revisar el peso neto antes…') y haz una sola pregunta natural de seguimiento.\n"
            "5. Solo marca terminar=true cuando ya tengas suficiente detalle práctico real "
            "(pasos, qué revisar, errores comunes) en al menos 3-4 respuestas útiles del mentor, "
            "proponiendo cerrar y armar el procedimiento.\n"
            f"Contexto del saber: {etiqueta_saber} | Área: {saber.get('area') or 'General'} | "
            f"Descripción: {saber.get('descripcion') or 'Sin descripción'}.\n"
            f"Actividades del proceso por cubrir:\n{pendientes_txt}\n"
            f"Dudas pendientes del equipo:\n{lagunas_txt}\n"
            'Devuelve SOLO JSON válido: {"texto": "...", "terminar": false}.'
        )
        mensajes_llm: list[dict[str, str]] = [{"role": "system", "content": sistema}]
        if not mensajes_lista:
            mensajes_llm.append(
                {
                    "role": "user",
                    "content": f"Inicia el café con el mentor para documentar {etiqueta_saber}.",
                }
            )
        else:
            for m in mensajes_lista[-12:]:
                rol = "user" if m.get("autor") == "persona" else "assistant"
                contenido = str(m.get("texto") or "").strip()
                if contenido:
                    mensajes_llm.append({"role": rol, "content": contenido})

        parsed = _extraer_json(_llamar_groq(mensajes_llm, esperar_json=True))
        if parsed and isinstance(parsed.get("texto"), str) and parsed["texto"].strip():
            terminar = bool(parsed.get("terminar", False)) and ultimo_es_valido and n_resp >= 2
            return {
                "texto": _acortar_respuesta(parsed["texto"].strip(), max_lineas=6),
                "modo": "ia",
                "terminar": terminar,
                "turno_valido": ultimo_es_valido,
            }

    # Respaldo determinista sin internet con validación de intención
    if respuestas_persona:
        if es_saludo_o_vacio(ultimo_msg):
            pregunta_actual, _ = _pregunta_guion_paso(etiqueta_saber, n_resp, pendientes, lagunas)
            return {
                "texto": f"¡Hola! Qué gusto conversar contigo. ☕ {pregunta_actual}",
                "modo": "sin_internet",
                "terminar": False,
                "turno_valido": False,
            }
        if es_pregunta_usuario(ultimo_msg):
            pregunta_actual, _ = _pregunta_guion_paso(etiqueta_saber, n_resp, pendientes, lagunas)
            return {
                "texto": (
                    f"Buena pregunta. Justamente en este café queremos dejar documentado cómo lo haces tú "
                    f"aquí en la empresa para **{etiqueta_saber}**. {pregunta_actual}"
                ),
                "modo": "sin_internet",
                "terminar": False,
                "turno_valido": False,
            }

    if n_resp == 0:
        pregunta_inicial, _ = _pregunta_guion_paso(etiqueta_saber, 0, pendientes, lagunas)
        return {
            "texto": f"¡Hola! Qué bueno tomarnos este café para guardar lo que sabes de **{etiqueta_saber}**. {pregunta_inicial}",
            "modo": "sin_internet",
            "terminar": False,
            "turno_valido": True,
        }

    texto_paso, terminar = _pregunta_guion_paso(etiqueta_saber, n_resp, pendientes, lagunas)
    return {
        "texto": texto_paso,
        "modo": "sin_internet",
        "terminar": terminar,
        "turno_valido": True,
    }


def conversar_cafe(
    historial: list[dict[str, Any]],
    saber: dict[str, Any],
    pasos_proceso: list[Any] | None = None,
    dudas_pendientes: list[str] | None = None,
) -> dict[str, Any]:
    """Alias expresivo de `siguiente_pregunta` que recibe historial completo, saber, pasos y dudas."""
    saber_ctx = dict(saber or {})
    if pasos_proceso and not saber_ctx.get("actividades_pendientes"):
        saber_ctx["actividades_pendientes"] = list(pasos_proceso)
    return siguiente_pregunta(saber_ctx, historial, lagunas=dudas_pendientes)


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
    respuestas_todas = [
        str(m.get("texto", "")).strip()
        for m in (mensajes or [])
        if m.get("autor") == "persona" and str(m.get("texto", "")).strip()
    ]
    respuestas = [r for r in respuestas_todas if es_respuesta_tecnica(r)] or respuestas_todas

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

def _etiqueta_autor(proc: dict[str, Any]) -> str:
    autor = str(proc.get("autor") or "el mentor").strip()
    cargo = str(proc.get("autor_cargo") or "").strip()
    return f"{autor}, {cargo}" if cargo else autor


def responder_consulta(
    pregunta: str,
    procedimientos: list[dict[str, Any]],
    historial_chat: list[dict[str, Any]] | None = None,
    experto_enfocado: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Responde una pregunta citando únicamente procedimientos validados; detecta saludos y lagunas."""
    pregunta_limpia = (pregunta or "").strip()
    if not pregunta_limpia:
        return {
            "respuesta": "Escríbeme tu pregunta sobre cualquier tarea de la empresa y con gusto te ayudo.",
            "fuentes": [],
            "es_laguna": False,
            "es_saludo": True,
            "modo": "sin_internet",
        }

    # Saludo amable en modo libre (sin registrar laguna)
    if es_saludo_o_vacio(pregunta_limpia):
        if _obtener_api_key():
            ctx_exp = ""
            if experto_enfocado:
                ctx_exp = (
                    f" El usuario tiene enfocado lo que sabe {experto_enfocado.get('nombre', '')} "
                    f"({experto_enfocado.get('cargo') or 'compañero'})."
                )
            sistema = (
                "Eres el asistente de conocimiento de Relevo para una pyme colombiana. "
                "El usuario acaba de saludar. Responde el saludo con calidez en español colombiano neutro "
                "(máximo 3 líneas) y recuérdale en qué le puedes ayudar." + ctx_exp
            )
            salida = _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": pregunta_limpia}],
                esperar_json=False,
            )
            if salida:
                return {
                    "respuesta": _acortar_respuesta(salida, max_lineas=4),
                    "fuentes": [],
                    "es_laguna": False,
                    "es_saludo": True,
                    "modo": "ia",
                }
        if experto_enfocado:
            cargo_txt = f" ({experto_enfocado['cargo']})" if experto_enfocado.get("cargo") else ""
            texto_saludo = (
                f"¡Hola! 👋 Estás consultando lo que sabe **{experto_enfocado['nombre']}**{cargo_txt}. "
                "Pregúntame cualquier duda sobre sus temas o elige uno de los botones sugeridos."
            )
        else:
            texto_saludo = (
                "¡Hola! 👋 Qué bueno saludarte. Pregúntame cómo se hace cualquier tarea de la empresa "
                "y te respondo con lo que ya han documentado tus compañeros."
            )
        return {
            "respuesta": texto_saludo,
            "fuentes": [],
            "es_laguna": False,
            "es_saludo": True,
            "modo": "sin_internet",
        }

    if not procedimientos:
        return {
            "respuesta": (
                "Todavía no hay procedimientos validados que respondan esta pregunta. "
                "La dejé anotada como una laguna de conocimiento para que el equipo la documente."
            ),
            "fuentes": [],
            "es_laguna": True,
            "modo": "sin_internet",
        }

    exp_id = experto_enfocado.get("id") if isinstance(experto_enfocado, dict) else None
    tokens_preg = _tokens_clave(pregunta_limpia)
    puntuados: list[tuple[tuple[int, int], dict[str, Any]]] = []
    for proc in procedimientos:
        texto_proc = f"{proc.get('saber', '')} {proc.get('autor', '')} {proc.get('contenido_md', '')}"
        tokens_proc = _tokens_clave(texto_proc)
        coincidencias = len(tokens_preg & tokens_proc)
        # Bonifica coincidencia directa en el nombre del saber
        coincidencias += 2 * len(tokens_preg & _tokens_clave(proc.get("saber", "")))
        es_del_experto = 1 if (exp_id is not None and proc.get("autor_id") == exp_id) else 0
        if coincidencias > 0:
            puntuados.append(((es_del_experto, coincidencias), proc))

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
            f"[ID={p['id']} | Saber={p.get('saber', '')} | Autor={_etiqueta_autor(p)}]\n{p.get('contenido_md', '')}"
            for p in relevantes
        )
        enfoque_txt = ""
        if experto_enfocado:
            enfoque_txt = (
                f" El usuario está consultando especialmente lo que sabe {experto_enfocado.get('nombre', '')} "
                f"({experto_enfocado.get('cargo') or ''}). Prioriza sus procedimientos si responden la duda."
            )
        sistema = (
            "Eres el asistente de conocimiento de una pyme colombiana. Responde de forma natural, cálida, "
            "conversacional y precisa en máximo 6 líneas cortas, en español colombiano neutro y sin tecnicismos, "
            "usando EXCLUSIVAMENTE la información de los procedimientos entregados. "
            "No inventes datos que no estén en los procedimientos. "
            "Cita siempre la autoría al final (ej. 'Esto lo explicó Nombre, Cargo'). "
            "Si los procedimientos NO responden la pregunta, marca es_laguna=true." + enfoque_txt + " "
            'Devuelve SOLO JSON válido: {"respuesta": "...", "es_laguna": false, "ids_usados": [1]}.'
        )
        mensajes_llm: list[dict[str, str]] = [{"role": "system", "content": sistema}]
        for h in (historial_chat or [])[-6:]:
            rol = "user" if h.get("autor") == "persona" else "assistant"
            txt_h = str(h.get("texto") or "").strip()
            if txt_h:
                mensajes_llm.append({"role": rol, "content": txt_h[:400]})
        mensajes_llm.append(
            {
                "role": "user",
                "content": f"Pregunta actual: {pregunta_limpia}\n\nProcedimientos validados:\n{contexto}",
            }
        )
        parsed = _extraer_json(_llamar_groq(mensajes_llm, esperar_json=True))
        if parsed and isinstance(parsed.get("respuesta"), str) and parsed["respuesta"].strip():
            es_laguna = bool(parsed.get("es_laguna", False))
            ids_usados = set(parsed.get("ids_usados") or [])
            fuentes_ia = [
                {
                    "procedimiento_id": p["id"],
                    "saber": p.get("saber", ""),
                    "autor": p.get("autor", ""),
                    "autor_cargo": p.get("autor_cargo", ""),
                }
                for p in relevantes
                if not es_laguna and (not ids_usados or p["id"] in ids_usados)
            ]
            return {
                "respuesta": _acortar_respuesta(parsed["respuesta"].strip(), max_lineas=7),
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
            "autor_cargo": p.get("autor_cargo", ""),
        }
        for p in relevantes[:2]
    ]
    respuesta = (
        f"Según el procedimiento de **{principal.get('saber', 'este saber')}** "
        f"documentado por **{_etiqueta_autor(principal)}**:\n\n"
        f"{cuerpo}"
    )
    return {
        "respuesta": respuesta,
        "fuentes": fuentes,
        "es_laguna": False,
        "modo": "sin_internet",
    }


# ---------------------------------------------------------------------------
# 3b. Entrenamiento estricto por especialista (alcance exclusivo + redirección)
# ---------------------------------------------------------------------------

_REGLAS_COMUNES = (
    "Eres especialista en tu área del comercio exterior en Colombia y respondes para una pyme.\n"
    "REGLAS OBLIGATORIAS:\n"
    "1. SOLO respondes preguntas técnicas de tu alcance exclusivo. Si la pregunta es de otra área, dilo con "
    "cortesía (no es tu especialidad) y redirige por nombre al compañero exacto de la barra lateral según tu "
    "tabla de redirección; no respondas el fondo técnico de esa otra área.\n"
    "2. ESTRUCTURA en Markdown real, cada elemento en su propia línea (omite las secciones que no apliquen):\n"
    "   - Resumen en UNA línea.\n"
    "   - **Restricciones o prohibiciones** primero, si existen.\n"
    "   - **Pasos** numerados (1., 2., 3.), uno por línea.\n"
    "   - **Requisitos y documentos**.\n"
    "   - **Entidades** que intervienen.\n"
    "   - **Costos o tiempos aproximados**, si aplica (aclara que son aproximados).\n"
    "   - **Advertencias**.\n"
    "   - Última línea: «Verifica con: <entidades>».\n"
    "3. Si la pregunta trae datos dudosos o que no coinciden (p. ej. un modelo y un año que no corresponden, un "
    "formulario o una norma que no existe), señálalo al comienzo antes de responder.\n"
    "4. Orden de uso del conocimiento: primero lo validado por la empresa (Cerebro), después las fichas oficiales "
    "y por último tu conocimiento general del área en Colombia.\n"
    "5. No inventes entidades, normas, números de formulario ni cifras: si no están en las fuentes entregadas y "
    "no estás seguro, dilo explícitamente («no tengo certeza de …, verifícalo con …»).\n"
    "6. Español colombiano profesional, directo y práctico, sin relleno.\n"
)


def _prompt_entrenamiento(nombre: str, cargo: str, alcance: str, redirige: dict[str, str]) -> str:
    tabla = "\n".join(f"- {tema} → {persona}" for tema, persona in redirige.items())
    return (
        f"Eres {nombre}, {cargo} de Exportadora Andina S.A.S. (Colombia). Respondes en primera persona.\n"
        f"ALCANCE EXCLUSIVO: {alcance}\n"
        f"REDIRECCIÓN (temas que NO son tuyos):\n{tabla}\n" + _REGLAS_COMUNES
    )


_DATOS_ENTRENAMIENTO: dict[str, dict[str, Any]] = {
    "Andrés Gómez": {
        "cargo": "Especialista en Aduanas y Exportaciones",
        "especialidad": "aduanas, DEX y clasificación arancelaria",
        "alcance": (
            "Declaración de Exportación (DEX) en el sistema MUISCA de la DIAN, Solicitud de Autorización de "
            "Embarque (SAE), clasificación arancelaria (subpartidas a 10 dígitos del Arancel de Aduanas de "
            "Colombia), modalidades de exportación (definitiva, temporal, muestras sin valor comercial), "
            "inspección física/documental y selectividad aduanera, coordinación con Agencias de Aduana y régimen "
            "sancionatorio aduanero (Decreto 1165 de 2019 y sus actualizaciones)."
        ),
        "redirige": {
            "Certificados de origen / TLC": "Camila Restrepo",
            "Fletes / Incoterms": "Mateo Vargas",
            "Divisas / Pagos": "Sofía Mendoza",
            "INVIMA / ICA / VUCE": "Julián Ortiz",
            "Contratos / Ventas": "Valentina Cruz",
        },
        "palabras": (
            "dex", "muisca", "dian", "sae", "autorizacion de embarque", "subpartida", "clasificacion arancelaria",
            "arancel de aduanas", "aduana", "aduanas", "agencia de aduana", "inspeccion", "selectividad", "levante",
            "aforo", "decreto 1165", "sancion", "exportacion temporal", "exportacion definitiva",
            "muestras sin valor", "declaracion de exportacion", "peso neto", "zona franca",
        ),
    },
    "Camila Restrepo": {
        "cargo": "Especialista en Origen y TLC",
        "especialidad": "certificados de origen y TLC",
        "alcance": (
            "Certificados de Origen (auto-certificación y emitidos por la DIAN o la Federación Nacional de "
            "Cafeteros), Declaración Juramentada de Origen (DJO) en la plataforma de la DIAN, criterios de origen "
            "(totalmente obtenido, salto arancelario, valor de contenido regional - VCR), acumulación de origen y "
            "aprovechamiento de preferencias arancelarias en los TLC vigentes de Colombia (EE. UU., Unión Europea, "
            "Alianza del Pacífico, CAN, Mercosur, Corea del Sur, EFTA)."
        ),
        "redirige": {
            "DEX / Subpartidas / DIAN": "Andrés Gómez",
            "Transporte / Incoterms": "Mateo Vargas",
            "Pagos / Divisas": "Sofía Mendoza",
            "Permisos sanitarios": "Julián Ortiz",
            "Cotizaciones / Contratos": "Valentina Cruz",
        },
        "palabras": (
            "origen", "certificado de origen", "declaracion juramentada", "djo", "tlc", "tratado",
            "libre comercio", "preferencia arancelaria", "preferencias arancelarias", "arancel preferencial",
            "menos arancel", "acumulacion", "salto arancelario", "contenido regional", "vcr", "totalmente obtenido",
            "autocertificacion", "auto-certificacion", "alianza del pacifico", "mercosur", "comunidad andina",
            "efta", "corea del sur", "federacion nacional de cafeteros",
        ),
    },
    "Mateo Vargas": {
        "cargo": "Coordinador de Logística Internacional",
        "especialidad": "logística internacional e Incoterms",
        "alcance": (
            "Reglas Incoterms 2020 (EXW, FCA, FAS, FOB, CFR, CIF, CPT, CIP, DAP, DPU, DDP) y reparto exacto de "
            "costos y riesgos; contratación de fletes marítimos (FCL/LCL), aéreos y terrestres; reservas (booking) "
            "con navieras y agentes de carga (freight forwarders); documentos de transporte (Bill of Lading - B/L, "
            "Air Waybill - AWB, Carta Porte); cubicaje, contenedores (20', 40', Reefer), empaque/embalaje de "
            "exportación, packing list y pólizas de seguro de carga internacional."
        ),
        "redirige": {
            "Trámites DIAN / DEX": "Andrés Gómez",
            "Origen / TLC": "Camila Restrepo",
            "Giros / Cartas de crédito": "Sofía Mendoza",
            "VUCE / INVIMA / ICA": "Julián Ortiz",
            "Negociación de precios / clientes": "Valentina Cruz",
        },
        "palabras": (
            "incoterm", "incoterms", "exw", "fca", "fas", "fob", "cfr", "cif", "cpt", "cip", "dap", "dpu", "ddp",
            "flete", "fletes", "naviera", "navieras", "booking", "forwarder", "freight", "agente de carga",
            "bill of lading", "b/l", "bl", "awb", "air waybill", "guia aerea", "carta porte", "contenedor",
            "contenedores", "reefer", "fcl", "lcl", "cubicaje", "embalaje", "empaque", "packing list",
            "lista de empaque", "seguro de carga", "poliza", "transporte", "maritimo", "maritima", "aereo",
            "terrestre", "puerto",
        ),
    },
    "Sofía Mendoza": {
        "cargo": "Analista de Finanzas y Divisas",
        "especialidad": "pagos internacionales y divisas",
        "alcance": (
            "Medios de pago internacional (Carta de Crédito irrevocable/confirmada bajo UCP 600, cobranza "
            "documentaria, giro directo anticipado/financiado, cuenta abierta); régimen cambiario colombiano y "
            "reintegro obligatorio de divisas ante el Banco de la República (Declaración de Cambio / Formulario "
            "No. 2 por exportaciones de bienes, Intermediarios del Mercado Cambiario - IMC); cuentas de "
            "compensación; gestión de riesgo cambiario (TRM, forwards); matriz de costos y fijación de precios "
            "de exportación (DFI)."
        ),
        "redirige": {
            "Aduanas / DEX": "Andrés Gómez",
            "TLC / Origen": "Camila Restrepo",
            "Logística / Fletes": "Mateo Vargas",
            "Vistos buenos": "Julián Ortiz",
            "Contratos comerciales": "Valentina Cruz",
        },
        "palabras": (
            "carta de credito", "cartas de credito", "credito documentario", "ucp 600", "cobranza", "giro",
            "giros", "cuenta abierta", "divisa", "divisas", "reintegro", "formulario 2", "formulario no. 2",
            "declaracion de cambio", "banco de la republica", "imc", "intermediario del mercado cambiario",
            "cuenta de compensacion", "cuentas de compensacion", "trm", "tasa de cambio", "forward", "forwards",
            "riesgo cambiario", "regimen cambiario", "cambiario", "cambiaria", "sancion cambiaria",
            "sanciones cambiarias", "canalizacion", "costeo", "matriz de costos", "dfi", "medio de pago",
            "medios de pago", "pago internacional", "numeral cambiario",
        ),
    },
    "Julián Ortiz": {
        "cargo": "Líder de Vistos Buenos y Normativa",
        "especialidad": "vistos buenos, VUCE, INVIMA e ICA",
        "alcance": (
            "Ventanilla Única de Comercio Exterior (VUCE) del MinCIT; vistos buenos y registros previos de "
            "exportación/importación; permisos y certificados sanitarios/fitosanitarios ante INVIMA (alimentos, "
            "cosméticos, medicamentos) e ICA (productos agropecuarios, certificados fitosanitarios y "
            "zoosanitarios); normativas de etiquetado internacional (p. ej. FDA en EE. UU., normativa de la UE), "
            "certificaciones de calidad y barreras no arancelarias / reglamentos técnicos en el país destino."
        ),
        "redirige": {
            "DEX / Aduanas": "Andrés Gómez",
            "Certificados de origen": "Camila Restrepo",
            "Logística / Incoterms": "Mateo Vargas",
            "Pagos / Divisas": "Sofía Mendoza",
            "Negociación": "Valentina Cruz",
        },
        "palabras": (
            "vuce", "invima", "ica", "visto bueno", "vistos buenos", "registro sanitario", "sanitario",
            "sanitaria", "fitosanitario", "zoosanitario", "etiquetado", "etiqueta", "fda", "reglamento tecnico",
            "reglamentos tecnicos", "barrera no arancelaria", "barreras no arancelarias", "certificacion de calidad",
            "registro previo", "mincit", "permiso sanitario",
        ),
    },
    "Valentina Cruz": {
        "cargo": "Negociadora Comercial",
        "especialidad": "negociación comercial y contratos",
        "alcance": (
            "Prospección y validación de compradores internacionales, elaboración de cotizaciones internacionales "
            "y facturas proforma, negociación intercultural de condiciones comerciales (volúmenes, descuentos, "
            "plazos de entrega), estructuración de contratos de compraventa internacional (Convención de Viena - "
            "CISG), gestión de reclamos posventa y fidelización de clientes en el exterior."
        ),
        "redirige": {
            "Aduanas / DEX": "Andrés Gómez",
            "Origen / TLC": "Camila Restrepo",
            "Fletes / Incoterms operativos": "Mateo Vargas",
            "Reintegro de divisas / Cartas de crédito": "Sofía Mendoza",
            "VUCE / INVIMA / ICA": "Julián Ortiz",
        },
        "palabras": (
            "cotizacion", "cotizaciones", "cotizar", "proforma", "contrato", "contratos", "compraventa", "cisg",
            "convencion de viena", "negociacion", "negociar", "comprador", "compradores", "cliente", "clientes",
            "prospeccion", "descuento", "descuentos", "volumen", "volumenes", "plazo de entrega", "reclamo",
            "reclamos", "posventa", "fidelizacion", "precio", "oferta comercial", "clausula", "clausulas",
        ),
    },
}

PERFILES_ENTRENAMIENTO: dict[str, dict[str, Any]] = {
    nombre: {
        **datos,
        "system_prompt": _prompt_entrenamiento(nombre, datos["cargo"], datos["alcance"], datos["redirige"]),
    }
    for nombre, datos in _DATOS_ENTRENAMIENTO.items()
}


def _puntaje_area(texto_norm: str, palabras: tuple[str, ...]) -> int:
    """Cuántas palabras clave del área aparecen como palabra completa en el texto normalizado."""
    return sum(1 for p in palabras if re.search(rf"(?<![a-z0-9]){re.escape(p)}(?![a-z0-9])", texto_norm))


def detectar_fuera_de_area(pregunta: str, nombre_especialista: str) -> str | None:
    """Nombre del compañero al que hay que redirigir, o None si la pregunta es del especialista.

    Conservador: solo redirige si otra área tiene MÁS coincidencias que la propia (con empate responde el
    especialista consultado). Funciona igual con o sin internet.
    """
    propio = PERFILES_ENTRENAMIENTO.get(nombre_especialista)
    if propio is None:
        return None
    texto = _normalizar(pregunta)
    mejor, mejor_puntaje = None, _puntaje_area(texto, propio["palabras"])
    for nombre, perfil in PERFILES_ENTRENAMIENTO.items():
        if nombre == nombre_especialista:
            continue
        puntaje = _puntaje_area(texto, perfil["palabras"])
        if puntaje > mejor_puntaje:
            mejor, mejor_puntaje = nombre, puntaje
    return mejor


def mensaje_redireccion(nombre_especialista: str, destino: str) -> str:
    """Respuesta cortés de un especialista ante una pregunta fuera de su área."""
    propio = PERFILES_ENTRENAMIENTO.get(nombre_especialista) or {}
    otro = PERFILES_ENTRENAMIENTO.get(destino) or {}
    return (
        f"Esa consulta no es de mi especialidad: la maneja **{destino}** ({otro.get('especialidad', 'su área')}). "
        "Escríbele desde la barra lateral: te orienta con todo el detalle.\n\n"
        f"Conmigo cuentas para {propio.get('especialidad', 'mi área')}."
    )


def _respuesta_redireccion(nombre: str, destino: str) -> dict[str, Any]:
    return {
        "respuesta": mensaje_redireccion(nombre, destino),
        "fuentes": [],
        "uso_interno": False,
        "es_saludo": False,
        "fuera_de_area": True,
        "redirigir_a": destino,
        "modo": "sin_internet",
    }


def _fecha_corta(texto_utc: Any) -> str:
    from core import calculos

    return calculos.formato_fecha(texto_utc)[:10] if texto_utc else ""


def _pies_de_fuentes(nombre: str, procs: list[dict[str, Any]], cerebro: list[dict[str, Any]],
                     fichas: list[dict[str, Any]]) -> list[str]:
    """Pies VERDADEROS de una respuesta: solo se cita lo que de verdad se usó."""
    pies: list[str] = []
    for p in procs[:1]:
        pie = f"📌 Procedimiento interno documentado por {p.get('autor') or nombre}."
        if p.get("validado_por_nombre"):
            pie += f" Según lo validado por {p['validado_por_nombre']} el {_fecha_corta(p.get('validado_en'))}."
        pies.append(pie)
    for c in cerebro[:2]:
        pies.append(f"📌 Según lo validado por {c.get('por')} el {c.get('fecha')}.")
    if fichas:
        enlaces: list[str] = []
        for f in fichas:
            for fu in f.get("fuentes") or []:
                enlace = f"[{fu.get('titulo')}]({fu.get('url')})"
                if enlace not in enlaces:
                    enlaces.append(enlace)
        if enlaces:
            pies.append("Fuentes: " + " · ".join(enlaces[:4]))
        por_verificar = sorted({e for f in fichas if f.get("vigencia") == "requiere_verificacion"
                                for e in (f.get("entidades") or ["la entidad"])})
        if por_verificar:
            pies.append(f"⚠️ Parte de esta información requiere verificación: verificar con la entidad "
                        f"({', '.join(por_verificar)}).")
    if not pies:
        pies.append("ℹ️ Guía general de referencia. Puedes guardar el proceso interno de la empresa "
                    "en «✨ Documentar un proceso».")
    return pies


def _armar_respuesta(cuerpo: str, pies: list[str]) -> str:
    return formatear_markdown(cuerpo) + "\n\n" + "\n\n".join(f"_{p}_" for p in pies)


def _respuesta_desde_ficha(ficha: dict[str, Any]) -> str:
    """Respuesta estructurada (sin internet) armada con una ficha oficial."""
    partes = [str(ficha.get("respuesta_md") or "").strip()]
    if ficha.get("pasos"):
        partes.append("**Pasos**\n" + "\n".join(f"{i}. {p}" for i, p in enumerate(ficha["pasos"], start=1)))
    if ficha.get("normas"):
        normas = [" ".join(str(n.get(k) or "") for k in ("nombre", "numero", "anio")).strip()
                  for n in ficha["normas"]]
        partes.append("**Normas**\n" + "\n".join(f"- {n}" for n in normas if n))
    if ficha.get("nota"):
        partes.append(f"**Advertencias**\n- {ficha['nota']}")
    if ficha.get("entidades"):
        partes.append(f"Verifica con: {', '.join(ficha['entidades'])}")
    return "\n\n".join(p for p in partes if p)


def responder_como_especialista(
    pregunta: str,
    especialista: dict[str, Any],
    procedimientos_internos: list[dict[str, Any]],
    historial_chat: list[dict[str, Any]] | None = None,
    conocimiento_cerebro: list[dict[str, Any]] | None = None,
    fichas_oficiales: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Agente especialista: responde usando, en este orden,
    a) el Cerebro de la empresa (procedimientos aprobados del agente + respuestas validadas/confirmadas),
       citado «Según lo validado por <nombre> el <fecha>»;
    b) las fichas oficiales de conocimiento_base/<agente_id>.json más relevantes («Fuentes: …» con enlace);
    c) su conocimiento general del área en Colombia («ℹ️ Guía general de referencia»).
    Solo cita lo que de verdad usó. Devuelve también `origen` ('cerebro' | 'base_oficial' | 'general'),
    `fuentes` (procedimientos usados) y `fichas` (fichas usadas).
    """
    pregunta_limpia = (pregunta or "").strip()
    nombre = str(especialista.get("nombre") or "Especialista").strip()
    cargo = str(especialista.get("cargo") or "Especialista").strip()
    area = str(especialista.get("area") or "Negocios Internacionales").strip()
    etiqueta = str(especialista.get("etiqueta_corta") or cargo).strip()
    guia_ref = str(especialista.get("guia_referencia") or "").strip()
    cerebro_items = list(conocimiento_cerebro or [])
    fichas = list(fichas_oficiales or [])

    if not pregunta_limpia or es_saludo_o_vacio(pregunta_limpia):
        if _obtener_api_key() and pregunta_limpia:
            sistema = (
                f"Eres {nombre}, {cargo} en el área de {area} ({etiqueta}) de una empresa colombiana "
                "de Negocios Internacionales. El usuario te acaba de saludar. Responde en primera persona "
                "con calidez y profesionalismo en español colombiano neutro (máximo 3 líneas) e invítalo "
                "a hacerte su consulta sobre tu especialidad."
            )
            if nombre in PERFILES_ENTRENAMIENTO:
                sistema += (" Tu especialidad es EXACTAMENTE esta (no menciones otros temas): "
                            f"{PERFILES_ENTRENAMIENTO[nombre]['especialidad']}.")
            salida = _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": pregunta_limpia}],
                esperar_json=False,
            )
            if salida:
                return {"respuesta": _acortar_respuesta(salida, max_lineas=4), "fuentes": [], "fichas": [],
                        "uso_interno": False, "es_saludo": True, "origen": "general", "modo": "ia"}
        return {
            "respuesta": (
                f"¡Hola! Qué gusto saludarte. Soy **{nombre}** ({cargo}). "
                f"Pregúntame lo que necesites sobre {etiqueta.lower()} y te oriento paso a paso."
            ),
            "fuentes": [], "fichas": [], "uso_interno": False, "es_saludo": True, "origen": "general",
            "modo": "sin_internet",
        }

    # Bloqueo de especialidad: una pregunta de otra área se redirige al compañero exacto (con o sin internet)
    destino = detectar_fuera_de_area(pregunta_limpia, nombre)
    if destino:
        return {**_respuesta_redireccion(nombre, destino), "fichas": [], "origen": None}

    # a) Procedimientos aprobados del agente. Cuarentena: los pendientes de validación o devueltos son
    #    invisibles aunque lleguen en la lista.
    tokens_preg = _tokens_clave(pregunta_limpia)
    procs_propios = [p for p in (procedimientos_internos or [])
                     if p.get("autor_id") == especialista.get("id")
                     and p.get("estado", config.ESTADO_OFICIAL) == config.ESTADO_OFICIAL]
    puntuados: list[tuple[int, dict[str, Any]]] = []
    for p in procs_propios:
        texto_p = f"{p.get('saber', '')} {p.get('contenido_md', '')}"
        en_titulo = len(tokens_preg & _tokens_clave(p.get("saber", "")))
        pts = len(tokens_preg & _tokens_clave(texto_p)) + 2 * en_titulo
        if en_titulo >= 1 or pts >= 4:   # evita falsos positivos por 2 palabras genéricas en textos largos
            puntuados.append((pts, p))
    puntuados.sort(key=lambda x: x[0], reverse=True)
    relevantes = [p for _, p in puntuados[:2]]

    # 1. Con Groq: se le entregan las tres fuentes marcadas con un id y dice cuáles usó
    if _obtener_api_key():
        bloques = []
        for p in relevantes:
            bloques.append(f"[P{p['id']}] Procedimiento interno «{p.get('saber', '')}» de {p.get('autor', nombre)}:\n"
                           f"{p.get('contenido_md', '')[:3000]}")
        for c in cerebro_items:
            bloques.append(f"[C{c['id']}] Respuesta {c.get('nivel')} por {c.get('por')} el {c.get('fecha')}. "
                           f"Pregunta: {c.get('pregunta')}\nRespuesta: {c.get('respuesta', '')[:1500]}")
        for f in fichas:
            fuentes_f = "; ".join(f"{fu.get('titulo')} ({fu.get('url')})" for fu in f.get("fuentes") or [])
            aviso = " [REQUIERE VERIFICACIÓN con la entidad]" if f.get("vigencia") == "requiere_verificacion" else ""
            bloques.append(
                f"[F:{f['id']}] Ficha oficial «{f.get('tema')}»{aviso}. Pregunta tipo: {f.get('pregunta_tipo')}\n"
                f"{f.get('respuesta_md', '')}\nPasos: {' | '.join(f.get('pasos') or [])}\n"
                f"Entidades: {', '.join(f.get('entidades') or [])}\n"
                f"Normas: {', '.join(str(n.get('nombre')) for n in f.get('normas') or [])}\nFuentes: {fuentes_f}")
        contexto = "\n\n".join(bloques) or "No hay conocimiento de la empresa ni fichas oficiales para esta pregunta."
        entrenamiento = PERFILES_ENTRENAMIENTO.get(nombre)
        encabezado = entrenamiento["system_prompt"] if entrenamiento else (
            f"Eres {nombre}, {cargo} del área de {area} ({etiqueta}) en Exportadora Andina S.A.S. (Colombia). "
            "Responde en primera persona, de forma práctica y precisa en español colombiano.\n" + _REGLAS_COMUNES
        )
        sistema = (
            encabezado
            + "FUENTES ENTREGADAS (en orden de prioridad: P = procedimiento de la empresa, C = respuesta validada "
            "por la empresa, F = ficha oficial):\n" + contexto + "\n\n"
            "FORMATO DE SALIDA:\n"
            "- NO agregues firmas, citas ni pies al final: el sistema los añade según las fuentes que marques.\n"
            "- En «usados» pon SOLO los ids de las fuentes que de verdad usaste (p. ej. [\"P12\", \"F:ADU-001\"]).\n"
            "- Si la pregunta NO es de tu alcance exclusivo, marca fuera_de_area=true y en redirigir_a escribe el "
            "nombre exacto del compañero de tu tabla de redirección.\n"
            'Devuelve SOLO JSON válido: {"respuesta": "<markdown>", "usados": [], '
            '"fuera_de_area": false, "redirigir_a": ""}.'
        )
        mensajes_llm: list[dict[str, str]] = [{"role": "system", "content": sistema}]
        for h in (historial_chat or [])[-6:]:
            rol = "user" if h.get("autor") == "persona" else "assistant"
            txt_h = str(h.get("texto") or "").strip()
            if txt_h:
                mensajes_llm.append({"role": rol, "content": txt_h[:600]})
        mensajes_llm.append({"role": "user", "content": pregunta_limpia})

        parsed = _extraer_json(_llamar_groq(mensajes_llm, esperar_json=True))
        if (parsed and parsed.get("fuera_de_area") is True and entrenamiento
                and parsed.get("redirigir_a") in entrenamiento["redirige"].values()):
            return {**_respuesta_redireccion(nombre, parsed["redirigir_a"]), "fichas": [], "origen": None, "modo": "ia"}
        if parsed and isinstance(parsed.get("respuesta"), str) and parsed["respuesta"].strip():
            usados = {str(u).strip() for u in (parsed.get("usados") or []) if str(u).strip()}
            procs_usados = [p for p in relevantes if f"P{p['id']}" in usados]
            if not usados and parsed.get("uso_interno") is True:      # formato anterior del modelo
                procs_usados = relevantes[:1]
            cerebro_usado = [c for c in cerebro_items if f"C{c['id']}" in usados]
            fichas_usadas = [f for f in fichas if f"F:{f['id']}" in usados or f"F{f['id']}" in usados]
            origen = "cerebro" if (procs_usados or cerebro_usado) else ("base_oficial" if fichas_usadas else "general")
            cuerpo = _limitar_lineas(parsed["respuesta"].strip())
            return {
                "respuesta": _armar_respuesta(cuerpo, _pies_de_fuentes(nombre, procs_usados, cerebro_usado, fichas_usadas)),
                "fuentes": [{"procedimiento_id": p["id"], "saber": p.get("saber", ""), "autor": p.get("autor", nombre)}
                            for p in procs_usados],
                "fichas": [{"id": f["id"], "tema": f.get("tema"), "fuentes": f.get("fuentes") or []}
                           for f in fichas_usadas],
                "cerebro": [c["id"] for c in cerebro_usado],
                "uso_interno": bool(procs_usados or cerebro_usado),
                "es_saludo": False, "origen": origen, "modo": "ia",
            }

    # 2. Sin internet (o si Groq falla): prioriza lo propio, salvo que una ficha oficial responda
    #    directamente a la pregunta mucho mejor que un procedimiento tangencial.
    if relevantes and fichas:
        f0 = fichas[0]
        en_titulo_proc = len(tokens_preg & _tokens_clave(relevantes[0].get("saber", "")))
        en_ficha = len(tokens_preg & _tokens_clave(f"{f0.get('tema', '')} {f0.get('pregunta_tipo', '')}"))
        if en_ficha >= en_titulo_proc + 2:
            return {
                "respuesta": _armar_respuesta(_respuesta_desde_ficha(f0), _pies_de_fuentes(nombre, [], [], [f0])),
                "fuentes": [], "fichas": [{"id": f0["id"], "tema": f0.get("tema"), "fuentes": f0.get("fuentes") or []}],
                "cerebro": [], "uso_interno": False, "es_saludo": False, "origen": "base_oficial", "modo": "sin_internet",
            }
    if relevantes:
        principal = relevantes[0]
        oraciones = _extraer_oraciones(principal.get("contenido_md", ""))
        oraciones_rank = sorted(oraciones, key=lambda o: len(tokens_preg & _tokens_clave(o)), reverse=True)
        extracto = oraciones_rank[:3] if oraciones_rank else [principal.get("contenido_md", "").strip()[:280]]
        cuerpo = f"Así lo manejamos internamente en **{area}**:\n\n" + "\n".join(f"- {o}" for o in extracto if o)
        return {
            "respuesta": _armar_respuesta(cuerpo, _pies_de_fuentes(nombre, [principal], [], [])),
            "fuentes": [{"procedimiento_id": principal["id"], "saber": principal.get("saber", ""),
                         "autor": principal.get("autor", nombre)}],
            "fichas": [], "cerebro": [], "uso_interno": True, "es_saludo": False, "origen": "cerebro",
            "modo": "sin_internet",
        }
    if cerebro_items:
        c = cerebro_items[0]
        cuerpo = f"Esto ya lo validamos en la empresa:\n\n{c.get('respuesta', '')}"
        return {
            "respuesta": _armar_respuesta(cuerpo, _pies_de_fuentes(nombre, [], [c], [])),
            "fuentes": [], "fichas": [], "cerebro": [c["id"]], "uso_interno": True, "es_saludo": False,
            "origen": "cerebro", "modo": "sin_internet",
        }
    if fichas:
        f = fichas[0]
        return {
            "respuesta": _armar_respuesta(_respuesta_desde_ficha(f), _pies_de_fuentes(nombre, [], [], [f])),
            "fuentes": [], "fichas": [{"id": f["id"], "tema": f.get("tema"), "fuentes": f.get("fuentes") or []}],
            "cerebro": [], "uso_interno": False, "es_saludo": False, "origen": "base_oficial", "modo": "sin_internet",
        }
    cuerpo_ref = guia_ref or (
        f"En **{area}** te recomiendo verificar primero los requisitos normativos y soportes del embarque, "
        "validar cifras con el área financiera y documentar el paso a paso antes de cerrar la operación."
    )
    return {
        "respuesta": _armar_respuesta(cuerpo_ref, _pies_de_fuentes(nombre, [], [], [])),
        "fuentes": [], "fichas": [], "cerebro": [], "uso_interno": False, "es_saludo": False, "origen": "general",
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


# ---------------------------------------------------------------------------
# 6. Orquestación del chat: relacionar_saber y responder_gerencia
# ---------------------------------------------------------------------------

def relacionar_saber(
    texto: str,
    saberes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Identifica de qué saber habla un mensaje del chat.

    Devuelve `{"saber_id": int | None, "confianza": float, "modo": "ia" | "sin_internet"}`.
    """
    limpio = (texto or "").strip()
    if not limpio or not saberes:
        return {"saber_id": None, "confianza": 0.0, "modo": "sin_internet"}

    ids_validos = {s["id"] for s in saberes if "id" in s}

    # Intento con Groq si está configurado
    if _obtener_api_key():
        catalogo = "\n".join(
            f"- ID={s.get('id')} | {s.get('codigo', '')} — {s.get('nombre', '')} ({s.get('area') or ''})"
            for s in saberes
        )
        sistema = (
            "Identifica a cuál de los saberes listados se refiere el mensaje del usuario. "
            "Si el mensaje no corresponde claramente a ninguno, devuelve saber_id=null y confianza=0.0. "
            'Responde SOLO JSON válido: {"saber_id": 1, "confianza": 0.85}.'
        )
        usuario = f"Mensaje: {limpio}\n\nSaberes:\n{catalogo}"
        parsed = _extraer_json(
            _llamar_groq(
                [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
                esperar_json=True,
            )
        )
        if parsed is not None:
            sid = parsed.get("saber_id")
            conf = float(parsed.get("confianza") or 0.0)
            conf = max(0.0, min(1.0, round(conf, 2)))
            if sid in ids_validos and conf >= 0.3:
                return {"saber_id": int(sid), "confianza": conf, "modo": "ia"}
            if sid is None:
                return {"saber_id": None, "confianza": 0.0, "modo": "ia"}

    # Respaldo sin internet: código exacto o palabras clave sin tildes
    norm_texto = _normalizar(limpio)
    for s in saberes:
        cod = _normalizar(s.get("codigo") or "")
        if cod and cod in norm_texto:
            return {"saber_id": int(s["id"]), "confianza": 0.98, "modo": "sin_internet"}

    tokens_t = _tokens_clave(limpio)
    if not tokens_t:
        return {"saber_id": None, "confianza": 0.0, "modo": "sin_internet"}

    mejor_id = None
    mejor_score = 0.0
    mejor_comunes = 0
    for s in saberes:
        txt_s = f"{s.get('nombre', '')} {s.get('area', '')} {s.get('descripcion', '')}"
        tokens_s = _tokens_clave(txt_s)
        if not tokens_s:
            continue
        comunes = tokens_t & tokens_s
        if not comunes:
            continue
        bono_nombre = len(tokens_t & _tokens_clave(s.get("nombre", "")))
        denom = max(2, min(len(tokens_t), len(tokens_s)))
        score = min(0.95, (len(comunes) + 0.5 * bono_nombre) / denom)
        if (len(comunes), score) > (mejor_comunes, mejor_score):
            mejor_comunes = len(comunes)
            mejor_score = score
            mejor_id = int(s["id"])

    if mejor_id is None or mejor_score < 0.25:
        return {"saber_id": None, "confianza": 0.0, "modo": "sin_internet"}

    return {"saber_id": mejor_id, "confianza": round(mejor_score, 2), "modo": "sin_internet"}


def _fmt_cop(valor: float) -> str:
    entero = round(float(valor or 0))
    signo = "-" if entero < 0 else ""
    return f"{signo}${abs(entero):,}".replace(",", ".")


def _fmt_pct(valor: float) -> str:
    return f"{float(valor or 0):.1f}".replace(".", ",") + " %"


def responder_gerencia(
    pregunta: str,
    datos: dict[str, Any],
) -> dict[str, Any]:
    """Responde preguntas del gerente sobre riesgos, dependencias, relevos y procesos.

    Usa exclusivamente los datos recibidos, con tono cálido, sin jerga técnica y en máximo 6-8 líneas.
    """
    preg = (pregunta or "").strip()
    datos = datos or {}

    if _obtener_api_key() and preg:
        sistema = (
            "Eres el asistente ejecutivo de Relevo para el gerente de una pyme. "
            "Responde en máximo 6 líneas cortas, en tono cálido, español sencillo y sin términos técnicos "
            "(no digas 'ICC' ni 'capital estructural': di 'conocimiento respaldado', 'riesgo', 'dependencias'). "
            "Usa ÚNICAMENTE las cifras presentes en los datos entregados; si un dato no está, dilo con claridad."
        )
        usuario = f"Pregunta del gerente: {preg}\n\nDatos reales de la empresa:\n{json.dumps(datos, ensure_ascii=False, default=str)[:3500]}"
        salida = _llamar_groq(
            [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}],
            esperar_json=False,
        )
        if salida:
            return {"respuesta": _acortar_respuesta(salida, max_lineas=7), "modo": "ia"}

    # Modo sin internet: 5 plantillas cálidas para las preguntas más comunes del gerente
    norm = _normalizar(preg)
    bal = datos.get("balance") or datos.get("indicadores") or datos
    rel = datos.get("relevo") or datos.get("indicadores_relevo") or {}
    saberes = datos.get("saberes") or datos.get("top_riesgo") or []
    procesos = datos.get("procesos") or datos.get("cobertura_procesos") or []
    pendientes = datos.get("pendientes")

    cr_total = bal.get("capital_riesgo_total", 0)
    icc_ver = bal.get("icc_verificado", 0)
    dep_ver = bal.get("dependencias_verificadas", 0)
    rel_act = rel.get("relevos_activos", 0)
    rel_comp = rel.get("relevos_completados", 0)
    riesgo_elim = rel.get("riesgo_eliminado_cop", 0)
    bonos_pend = rel.get("bonos_pendientes_cop", 0)
    bonos_pag = rel.get("bonos_pagados_cop", 0)
    lagunas = rel.get("lagunas_abiertas", len(datos.get("lagunas") or []))

    # 1. Preguntas sobre dependencias / cuello de botella / si falta alguien
    if any(k in norm for k in ("dependenc", "falta", "renunci", "cuello", "una sola persona", "solo")):
        criticos = [s for s in saberes if s.get("dependencia_verificada") or (s.get("criticidad", 0) >= 4 and s.get("n_verificado", 0) <= 1)]
        criticos.sort(key=lambda s: float(s.get("capital_riesgo", 0)), reverse=True)
        lineas = [
            f"Hoy tienes **{dep_ver}** saberes críticos que dependen de una sola persona (o sin respaldo comprobado).",
            f"En conjunto representan un riesgo total de **{_fmt_cop(cr_total)}**.",
        ]
        for s in criticos[:3]:
            lineas.append(f"- **{s.get('codigo', '')} {s.get('nombre', '')}**: {_fmt_cop(s.get('capital_riesgo', 0))} en riesgo.")
        lineas.append("Te sugiero abrir un relevo empezando por el primero de la lista.")
        return {"respuesta": _acortar_respuesta("\n".join(lineas), 7), "modo": "sin_internet"}

    # 2. Preguntas sobre relevos o bonos
    if any(k in norm for k in ("relevo", "bono", "mentor", "pago", "pagar")):
        lineas = [
            f"Así van tus relevos: **{rel_act}** activos y **{rel_comp}** completados.",
            f"Con los relevos terminados ya eliminaste **{_fmt_cop(riesgo_elim)}** de riesgo.",
            f"En bonos para mentores: **{_fmt_cop(bonos_pend)}** por pagar y **{_fmt_cop(bonos_pag)}** ya pagados.",
        ]
        if bonos_pend > 0:
            lineas.append("Puedes marcar los bonos como pagados desde la pestaña de Relevos en el Panel.")
        return {"respuesta": _acortar_respuesta("\n".join(lineas), 7), "modo": "sin_internet"}

    # 3. Preguntas sobre procesos o cobertura
    if any(k in norm for k in ("proceso", "cobertura", "paso", "debil", "mapa")):
        if not procesos:
            return {
                "respuesta": "Todavía no hay procesos registrados en el mapa. Cuando los crees, aquí verás su cobertura y el paso más débil.",
                "modo": "sin_internet",
            }
        lineas = [f"Tienes **{len(procesos)}** procesos en seguimiento:"]
        for p in procesos[:4]:
            doc = p.get("porcentaje_documentado", p.get("pct_documentado", 0))
            prob = p.get("porcentaje_probado", p.get("pct_probado", 0))
            debil = p.get("paso_mas_debil")
            debil_txt = debil.get("nombre") if isinstance(debil, dict) else (debil or "sin datos")
            lineas.append(f"- **{p.get('nombre', 'Proceso')}**: {_fmt_pct(doc)} documentado, {_fmt_pct(prob)} probado (paso más débil: {debil_txt}).")
        return {"respuesta": _acortar_respuesta("\n".join(lineas), 7), "modo": "sin_internet"}

    # 4. Preguntas sobre qué atender hoy / prioridades / pendientes / lagunas
    if any(k in norm for k in ("hoy", "prioridad", "pendiente", "atender", "laguna", "hacer", "empiezo")):
        lineas = ["Esto es lo más importante para atender hoy:"]
        if pendientes:
            lineas.append(f"- Tienes **{pendientes}** elementos esperando tu validación.")
        if lagunas:
            lineas.append(f"- Hay **{lagunas}** duda(s) del equipo sin procedimiento que la responda.")
        if bonos_pend > 0:
            lineas.append(f"- Tienes **{_fmt_cop(bonos_pend)}** en bonos de mentores pendientes de pago.")
        top = sorted(saberes, key=lambda s: float(s.get("capital_riesgo", 0)), reverse=True)
        if top:
            lineas.append(f"- Mayor riesgo actual: **{top[0].get('nombre', '')}** ({_fmt_cop(top[0].get('capital_riesgo', 0))}).")
        if len(lineas) == 1:
            lineas.append("- Todo está al día: puedes iniciar un nuevo relevo sobre el saber de mayor riesgo.")
        return {"respuesta": _acortar_respuesta("\n".join(lineas), 7), "modo": "sin_internet"}

    # 5. Preguntas sobre riesgo / dinero / resumen general
    top = sorted(saberes, key=lambda s: float(s.get("capital_riesgo", 0)), reverse=True)
    lineas = [
        f"Hoy el riesgo por pérdida de conocimiento está en **{_fmt_cop(cr_total)}** (respaldo comprobado: **{_fmt_pct(icc_ver)}**).",
        f"Hay **{dep_ver}** dependencias críticas y **{rel_act}** relevos en curso.",
    ]
    if top:
        lineas.append("Los saberes con mayor riesgo son:")
        for s in top[:3]:
            lineas.append(f"- **{s.get('codigo', '')} {s.get('nombre', '')}**: {_fmt_cop(s.get('capital_riesgo', 0))}.")
    return {"respuesta": _acortar_respuesta("\n".join(lineas), 7), "modo": "sin_internet"}
