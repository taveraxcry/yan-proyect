"""Todos los cálculos de SIGCI. Funciones puras: reciben datos, devuelven datos.

Ninguna pantalla calcula: usan estas funciones. Cada indicador se calcula en dos
versiones: declarado (lo que la empresa dice) y verificado (lo validado por un
responsable distinto de quien subió la evidencia).
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Any, Iterable, Mapping

from core import config

if TYPE_CHECKING:  # solo para los type hints
    import sqlite3

# ---------------------------------------------------------------------------
# Fórmulas básicas
# ---------------------------------------------------------------------------

def contar_personas(dominios: Iterable[Mapping[str, Any]], verificado: bool) -> int:
    """n = personas con nivel >= 2. En la versión verificada solo cuentan dominios verificados."""
    return sum(
        1
        for d in dominios
        if d["nivel"] >= config.NIVEL_MINIMO_DOMINIO and (not verificado or d["verificado"])
    )


def respaldo(n: int) -> float:
    """R(n): 0 → 0; 1 → 0,3; 2 → 0,8; 3 o más → 1,0."""
    if n < 0:
        raise ValueError("n no puede ser negativo")
    return config.RESPALDO.get(n, config.RESPALDO_MAXIMO)


def documentacion(nivel_doc: int) -> float:
    """D = nivel_doc / 3."""
    return nivel_doc / config.NIVEL_DOC_MAXIMO


def solidez(n: int, nivel_doc: int) -> float:
    """S = (R + D) / 2 × 100, en porcentaje."""
    return (respaldo(n) + documentacion(nivel_doc)) / 2 * 100


def riesgo(criticidad: float, s: float) -> float:
    """Riesgo = criticidad × (1 − S/100)."""
    return criticidad * (1 - s / 100)


def semaforo(valor_riesgo: float) -> str:
    """'rojo' si ≥ 3; 'amarillo' si ≥ 1,5; 'verde' si menor."""
    if valor_riesgo >= config.UMBRAL_ROJO:
        return "rojo"
    if valor_riesgo >= config.UMBRAL_AMARILLO:
        return "amarillo"
    return "verde"


def exposicion(horas: float, dias: float, valor_hora: float, costo_dia_parada: float) -> float:
    """E = horas_aprendizaje × valor_hora + dias_parada × costo_dia_parada."""
    return horas * valor_hora + dias * costo_dia_parada


def capital_en_riesgo(e: float, s: float) -> float:
    """CR = E × (1 − S/100). La fórmula oficial usa S verificada."""
    return e * (1 - s / 100)


def icc(pares: Iterable[tuple[float, float]]) -> float:
    """ICC = Σ(criticidad × S) / Σ criticidad. Si Σ criticidad = 0, devuelve 0."""
    pares = list(pares)
    total = sum(c for c, _ in pares)
    if total == 0:
        return 0.0
    return sum(c * s for c, s in pares) / total


def es_dependencia_critica(criticidad: int, n: int) -> bool:
    """Criticidad >= 4 y como máximo 1 persona que lo domina."""
    return criticidad >= config.CRITICIDAD_DEPENDENCIA and n <= config.MAX_PERSONAS_DEPENDENCIA


def ahorro_accion(valor_antes: float | None, valor_despues: float | None, valor_unitario: float | None) -> float:
    """(valor antes − valor después) × valor unitario; 0 si falta algún dato."""
    if valor_antes is None or valor_despues is None or valor_unitario is None:
        return 0.0
    return (valor_antes - valor_despues) * valor_unitario


def ahorro_comprobado(acciones: Iterable[Mapping[str, Any]], verificado: bool = True) -> float:
    """Σ (antes − después) × valor unitario de acciones cerradas.

    Verificado: solo las que tienen evidencia verificada. Declarado: todas las cerradas.
    """
    return sum(
        ahorro_accion(a.get("valor_antes"), a.get("valor_despues"), a.get("valor_unitario_cop"))
        for a in acciones
        if a.get("estado") == "cerrada" and (not verificado or a.get("evidencia_verificada"))
    )


# ---------------------------------------------------------------------------
# Evaluación de saberes y balance
# ---------------------------------------------------------------------------

def evaluar_saber(
    saber: Mapping[str, Any],
    dominios: Iterable[Mapping[str, Any]],
    valor_hora: float,
    costo_dia_parada: float,
) -> dict[str, Any]:
    """Devuelve todos los indicadores de un saber, en versión declarada y verificada."""
    dominios = list(dominios)
    n_dec = contar_personas(dominios, verificado=False)
    n_ver = contar_personas(dominios, verificado=True)
    s_dec = solidez(n_dec, saber["nivel_doc_declarado"])
    s_ver = solidez(n_ver, saber["nivel_doc_verificado"])
    r_dec = riesgo(saber["criticidad"], s_dec)
    r_ver = riesgo(saber["criticidad"], s_ver)
    e = exposicion(saber["horas_aprendizaje"], saber["dias_parada"], valor_hora, costo_dia_parada)
    return {
        "id": saber.get("id"),
        "codigo": saber.get("codigo"),
        "nombre": saber.get("nombre"),
        "area": saber.get("area"),
        "componente": saber.get("componente"),
        "criticidad": saber["criticidad"],
        "n_declarado": n_dec,
        "n_verificado": n_ver,
        "solidez_declarada": s_dec,
        "solidez_verificada": s_ver,
        "riesgo_declarado": r_dec,
        "riesgo_verificado": r_ver,
        "semaforo_declarado": semaforo(r_dec),
        "semaforo_verificado": semaforo(r_ver),
        "exposicion": e,
        "capital_riesgo": capital_en_riesgo(e, s_ver),
        "capital_riesgo_declarado": capital_en_riesgo(e, s_dec),
        "dependencia_declarada": es_dependencia_critica(saber["criticidad"], n_dec),
        "dependencia_verificada": es_dependencia_critica(saber["criticidad"], n_ver),
        # Nombres cortos acordados con Gemini (tabla_saberes):
        "s_declarada": s_dec,
        "s_verificada": s_ver,
        "semaforo": semaforo(r_ver),
    }


def balance(evaluaciones: Iterable[Mapping[str, Any]], acciones: Iterable[Mapping[str, Any]] = ()) -> dict[str, Any]:
    """Los 4 indicadores del balance, en versión declarada y verificada."""
    ev = list(evaluaciones)
    acciones = list(acciones)
    return {
        "icc_declarado": icc((e["criticidad"], e["solidez_declarada"]) for e in ev),
        "icc_verificado": icc((e["criticidad"], e["solidez_verificada"]) for e in ev),
        "dependencias_declaradas": sum(1 for e in ev if e["dependencia_declarada"]),
        "dependencias_verificadas": sum(1 for e in ev if e["dependencia_verificada"]),
        "capital_riesgo_total": sum(e["capital_riesgo"] for e in ev),
        "capital_riesgo_total_declarado": sum(e["capital_riesgo_declarado"] for e in ev),
        "ahorro_comprobado": ahorro_comprobado(acciones, verificado=True),
        "ahorro_declarado": ahorro_comprobado(acciones, verificado=False),
        "total_saberes": len(ev),
    }


def top_capital_riesgo(evaluaciones: Iterable[Mapping[str, Any]], k: int = 5) -> list[Mapping[str, Any]]:
    """Los k saberes con mayor capital en riesgo."""
    return sorted(evaluaciones, key=lambda e: e["capital_riesgo"], reverse=True)[:k]


# ---------------------------------------------------------------------------
# Evolución de la solidez reconstruida desde la bitácora
# ---------------------------------------------------------------------------

def evolucion_solidez(eventos: Iterable[Mapping[str, Any]]) -> list[dict[str, Any]]:
    """Reconstruye cómo cambió la solidez de UN saber, reproduciendo su bitácora en orden.

    `eventos`: entradas de bitácora del saber y de sus dominios, en orden cronológico
    (id ascendente), con `entidad`, `entidad_id`, `accion`, `fecha_hora` y `detalle`
    ({"antes", "despues"}). Devuelve un punto por cada cambio de solidez:
    {fecha_hora, s_declarada, s_verificada, n_declarado, n_verificado}.
    """
    doc_dec = doc_ver = 0
    dominios: dict[int, dict[str, int]] = {}
    puntos: list[dict[str, Any]] = []
    for ev in eventos:
        despues = (ev.get("detalle") or {}).get("despues") or {}
        entidad, accion = ev.get("entidad"), ev.get("accion")
        if entidad == "saber":
            doc_dec = int(despues.get("nivel_doc_declarado", doc_dec))
            doc_ver = int(despues.get("nivel_doc_verificado", doc_ver))
        elif entidad == "dominio":
            actual = dominios.setdefault(ev["entidad_id"], {"nivel": 0, "verificado": 0})
            if despues.get("nivel") is not None:
                actual["nivel"] = int(despues["nivel"])
            if accion == "validar":
                actual["verificado"] = 1
            elif "verificado" in despues:
                actual["verificado"] = int(despues["verificado"])
        else:
            continue
        lista = list(dominios.values())
        n_dec, n_ver = contar_personas(lista, verificado=False), contar_personas(lista, verificado=True)
        punto = {
            "fecha_hora": ev.get("fecha_hora"),
            "s_declarada": solidez(n_dec, doc_dec),
            "s_verificada": solidez(n_ver, doc_ver),
            "n_declarado": n_dec,
            "n_verificado": n_ver,
        }
        ultimo = puntos[-1] if puntos else None
        if ultimo and (ultimo["s_declarada"], ultimo["s_verificada"]) == (punto["s_declarada"], punto["s_verificada"]):
            continue
        if ultimo and ultimo["fecha_hora"] == punto["fecha_hora"]:
            puntos[-1] = punto  # mismo instante: queda el estado final de ese instante
        else:
            puntos.append(punto)
    return puntos


def normalizar_texto(texto: Any) -> str:
    """Minúsculas y sin tildes, para buscar 'andres' y encontrar 'Andrés'."""
    import unicodedata

    base = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode("ascii")
    return base.lower().strip()


# ---------------------------------------------------------------------------
# Relevo: reducción de riesgo, bono, simulacro e indicadores
# ---------------------------------------------------------------------------

def reduccion_riesgo(antes: float, despues: float) -> float:
    """Cuánto capital en riesgo se eliminó: antes − después (en COP)."""
    return antes - despues


def bono(reduccion: float, porcentaje: float) -> float:
    """Bono del mentor = porcentaje × reducción del riesgo (nunca negativo)."""
    return max(0.0, reduccion) * porcentaje


def dominios_tras_relevo(dominios: Iterable[Mapping[str, Any]], aprendiz_id: int | None) -> list[dict[str, Any]]:
    """Dominios del saber como quedarían al completar el relevo: el aprendiz con nivel 2 verificado."""
    resultado, encontrado = [], False
    for d in dominios:
        d = dict(d)
        if aprendiz_id is not None and d.get("persona_id") == aprendiz_id:
            if not (d.get("verificado") and int(d["nivel"]) >= config.NIVEL_APRENDIZ_COMPLETADO):
                d["nivel"] = config.NIVEL_APRENDIZ_COMPLETADO
            d["verificado"] = 1
            encontrado = True
        resultado.append(d)
    if not encontrado:
        resultado.append({"persona_id": aprendiz_id, "nivel": config.NIVEL_APRENDIZ_COMPLETADO, "verificado": 1})
    return resultado


def estimar_reduccion_relevo(
    saber: Mapping[str, Any], dominios: Iterable[Mapping[str, Any]], valor_hora: float,
    costo_dia_parada: float, aprendiz_id: int | None = None,
) -> dict[str, float]:
    """Capital en riesgo del saber antes y después de completar un relevo (aprendiz con nivel 2
    verificado y documentación probada por otra persona, nivel 3), y la reducción estimada."""
    dominios = list(dominios)
    antes = evaluar_saber(saber, dominios, valor_hora, costo_dia_parada)["capital_riesgo"]
    saber_despues = dict(saber)
    saber_despues["nivel_doc_verificado"] = max(int(saber["nivel_doc_verificado"]), config.NIVEL_DOC_RELEVO_COMPLETO)
    saber_despues["nivel_doc_declarado"] = max(int(saber["nivel_doc_declarado"]), config.NIVEL_DOC_RELEVO_COMPLETO)
    despues = evaluar_saber(saber_despues, dominios_tras_relevo(dominios, aprendiz_id),
                            valor_hora, costo_dia_parada)["capital_riesgo"]
    return {"antes": antes, "despues": despues, "reduccion": reduccion_riesgo(antes, despues)}


def puntaje_simulacro(preguntas: list[Mapping[str, Any]], respuestas: list[int | None]) -> float:
    """Fracción de respuestas correctas (0 a 1). Sin preguntas, 0."""
    if not preguntas:
        return 0.0
    aciertos = sum(1 for i, p in enumerate(preguntas)
                   if i < len(respuestas) and respuestas[i] is not None and int(respuestas[i]) == int(p["correcta"]))
    return aciertos / len(preguntas)


def simulacro_aprobado(puntaje: float) -> bool:
    """Se aprueba con 80 % o más."""
    return puntaje >= config.UMBRAL_SIMULACRO - 1e-9


def resumen_relevo(
    relevos: Iterable[Mapping[str, Any]], procedimientos: Iterable[Mapping[str, Any]],
    consultas: Iterable[Mapping[str, Any]], reconocimientos: Iterable[Mapping[str, Any]],
) -> dict[str, Any]:
    """Indicadores de Relevo a partir de filas de las tablas (función pura)."""
    relevos, reconocimientos = list(relevos), list(reconocimientos)
    bonos = [r for r in reconocimientos if r["tipo"] == "bono"]
    return {
        "relevos_activos": sum(1 for r in relevos if r["estado"] != "completado"),
        "relevos_completados": sum(1 for r in relevos if r["estado"] == "completado"),
        "saberes_capturados": len({p["saber_id"] for p in procedimientos if p["estado"] == "validado"}),
        "lagunas_abiertas": sum(1 for c in consultas if c["es_laguna"] and not c["atendida"]),
        "bonos_pendientes_cop": sum(b["monto_cop"] or 0 for b in bonos if b["estado"] == "pendiente"),
        "bonos_pagados_cop": sum(b["monto_cop"] or 0 for b in bonos if b["estado"] == "pagado"),
        "riesgo_eliminado_cop": sum(b["reduccion_riesgo_cop"] or 0 for b in bonos),
    }


# ---------------------------------------------------------------------------
# Atajos con conexión (firmas acordadas con Gemini). Leen con core/repositorio.py
# y calculan con las funciones puras de arriba.
# ---------------------------------------------------------------------------

def tabla_saberes(conn: "sqlite3.Connection") -> list[dict[str, Any]]:
    """Un dict por saber activo: id, codigo, nombre, area, componente, criticidad, s_declarada,
    s_verificada, riesgo_verificado, exposicion, capital_riesgo, semaforo (verificado), y más."""
    from core import repositorio  # import local: repositorio importa este módulo

    return repositorio.evaluaciones(conn)


def indicadores_relevo(conn: "sqlite3.Connection") -> dict[str, Any]:
    """relevos_activos, relevos_completados, saberes_capturados, lagunas_abiertas,
    bonos_pendientes_cop, bonos_pagados_cop y riesgo_eliminado_cop."""
    from core import repositorio

    return resumen_relevo(*repositorio.datos_relevo(conn))


def indicadores_empresa(conn: "sqlite3.Connection") -> dict[str, Any]:
    """icc_declarado, icc_verificado, dependencias_declaradas, dependencias_verificadas,
    capital_riesgo_total, ahorro_comprobado (y sus versiones declaradas)."""
    from core import repositorio

    return repositorio.balance(conn)


# ---------------------------------------------------------------------------
# Formato
# ---------------------------------------------------------------------------

def formato_pesos(valor: float) -> str:
    """12345678.4 → '$12.345.678'."""
    entero = round(valor)
    signo = "-" if entero < 0 else ""
    return f"{signo}${abs(entero):,}".replace(",", ".")


def formato_porcentaje(valor: float, decimales: int = 1) -> str:
    """31.666 → '31,7 %'."""
    return f"{valor:.{decimales}f}".replace(".", ",") + " %"


def formato_fecha(texto_utc: str | None) -> str:
    """'2026-11-30 14:05:00' (UTC, como lo guarda SQLite) → '30/11/2026 09:05' hora de Colombia."""
    from datetime import datetime, timedelta

    if not texto_utc:
        return "—"
    try:
        fecha = datetime.fromisoformat(str(texto_utc)) + timedelta(hours=config.ZONA_HORARIA_HORAS)
    except ValueError:
        return str(texto_utc)
    return fecha.strftime("%d/%m/%Y %H:%M")
