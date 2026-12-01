"""Escenario demo de Relevo para CUALQUIER empresa, armado desde una plantilla (Datos ilustrativos).

Lee plantillas/<id>.json y crea, con core/repositorio.py y core/relevo.py (todo queda en la bitácora):
- la empresa, las personas (PIN 1234, pacto aceptado), los saberes con sus niveles y los procesos;
- desde la sección "demo": un relevo pasado completo (café, procedimiento validado con sus coberturas
  confirmadas, simulacro aprobado y bono pagado), la laguna y el relevo en vivo en estado 'cafe'.
Se arma siempre sin internet, para que las cifras sean iguales en cualquier equipo.
Si no existe la carpeta plantillas/, carga el piloto de respaldo (seed/piloto_cafe.py) sin demo.

Uso:
    python -m seed.escenario_demo                                  # plantilla predeterminada
    python -m seed.escenario_demo --plantilla salud_consultorio    # otra plantilla
    python -m seed.escenario_demo --lista                          # plantillas disponibles
    python -m seed.escenario_demo --desde-cero [--plantilla <id>]  # BORRA data/ y carga de nuevo
                                                                   # (cierra la app antes: Windows bloquea la base)
"""
from __future__ import annotations

import os
import sqlite3
import sys
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core import cerebro, config, procesos, relevo, repositorio  # noqa: E402
from seed.piloto_cafe import cargar_piloto  # noqa: E402


def _responsable_distinto(conn: sqlite3.Connection, *excluir: int) -> int:
    """Un responsable activo que no sea ninguna de las personas excluidas."""
    for p in repositorio.listar_personas(conn):
        if p["rol"] == "responsable" and p["id"] not in excluir:
            return p["id"]
    raise RuntimeError("La plantilla necesita al menos dos responsables para armar la demo.")


def _formatear_procedimiento_md(item: dict[str, Any]) -> str:
    """Convierte un procedimiento estructurado del JSON a Markdown operativo claro y completo."""
    if item.get("contenido_md"):
        return str(item["contenido_md"]).strip()
    pasos = "\n".join(f"{i}. {p}" for i, p in enumerate(item.get("paso_a_paso") or [], start=1))
    docs = "\n".join(f"- {d}" for d in (item.get("documentos_requeridos") or []))
    errores = "\n".join(f"- {e}" for e in (item.get("errores_comunes") or []))
    faqs = "\n".join(f"- {f}" for f in (item.get("preguntas_frecuentes") or []))
    claves = ", ".join(item.get("palabras_clave") or [])
    partes = [
        f"# {item.get('saber', '')} — {item.get('titulo', '')}",
        "",
        f"**Código:** {item.get('id', '')}  ",
        f"**Autor (especialista):** {item.get('especialista', '')} · **Área:** {item.get('area', '')}  ",
        f"**Normativa aplicable:** {item.get('normativa_aplicable', '')}",
        "",
        "## Objetivo",
        item.get("objetivo", ""),
        "",
        "## Paso a paso operativo",
        pasos,
    ]
    if docs:
        partes += ["", "## Documentos requeridos", docs]
    if errores:
        partes += ["", "## Errores comunes a evitar", errores]
    if faqs:
        partes += ["", "## Preguntas frecuentes", faqs]
    if claves:
        partes += ["", f"**Palabras clave:** {claves}"]
    return "\n".join(partes).strip()


def _respuestas_cafe(conn: sqlite3.Connection, saber_id: int) -> list[str]:
    """Respuestas del mentor en el café del relevo pasado, armadas con los pasos ligados al saber (datos de
    la plantilla, nada fijo en el código)."""
    saber = repositorio.obtener_saber(conn, saber_id)
    respuestas = [f"En «{a['nombre']}» hago esto: {a['descripcion'] or a['nombre']}"
                  for a in repositorio.actividades_de_saber(conn, saber_id)]
    return respuestas or [f"Para {saber['nombre'].lower()} sigo siempre los mismos pasos y reviso el resultado al final."]


def completar_relevo(conn: sqlite3.Connection, relevo_id: int, respuestas: list[str],
                     validador: int, pagador: int | None = None) -> dict[str, Any]:
    """Recorre un relevo completo: café → procedimiento → validación (con coberturas confirmadas) →
    simulacro aprobado → confirmación del mentor; si hay pagador, paga el bono. Devuelve el resultado."""
    r = repositorio.obtener_relevo(conn, relevo_id)
    mentor, aprendiz = r["mentor_id"], r["aprendiz_id"]
    entrevista = relevo.iniciar_entrevista(conn, mentor, relevo_id)
    for respuesta in respuestas:
        relevo.agregar_mensaje(conn, mentor, entrevista["id"], respuesta)
    proc = relevo.terminar_entrevista(conn, mentor, entrevista["id"])
    relevo.aprobar_procedimiento(conn, mentor, proc)
    validacion = relevo.validar_procedimiento(conn, validador, proc)
    for cid in validacion["coberturas_propuestas"]:
        repositorio.confirmar_cobertura(conn, validador, cid)
    if not validacion["coberturas_propuestas"]:
        # Sin propuestas de la IA: el responsable marca a mano los pasos ligados al saber.
        for act in repositorio.actividades_de_saber(conn, r["saber_id"]):
            relevo.cubrir_a_mano(conn, validador, proc, act["id"], act["descripcion"])
    sim = relevo.pedir_simulacro(conn, aprendiz, relevo_id)
    preguntas = repositorio.listar_simulacros(conn, relevo_id)[0]["preguntas"]
    relevo.responder_simulacro(conn, aprendiz, sim, [p["correcta"] for p in preguntas])
    resultado = relevo.confirmar_mentor(conn, mentor, relevo_id)
    if pagador is not None:
        bono = next(b for b in repositorio.listar_reconocimientos(conn, tipo="bono") if b["relevo_id"] == relevo_id)
        relevo.pagar_bono(conn, pagador, bono["id"])
    return resultado


def _aplicar_estado_demo(conn: sqlite3.Connection, consulta_id: int, q: dict[str, Any],
                        personas: dict[str, int]) -> None:
    """Lleva una respuesta del escenario demo a su estado (validada / confirmada) con las mismas reglas de la app."""
    estado = q.get("estado") or "pendiente"
    if estado in ("validada", "confirmada") and q.get("validado_por") in personas:
        cerebro.validar(conn, personas[q["validado_por"]], consulta_id)
    if estado == "confirmada" and q.get("confirmado_por") in personas:
        cerebro.validar(conn, personas[q["confirmado_por"]], consulta_id)


def cargar_escenario(conn: sqlite3.Connection, plantilla_id: str | None = None) -> bool:
    """Carga el escenario en una base vacía. Devuelve True si cargó y False si la base ya tenía empresa."""
    if repositorio.obtener_empresa(conn) is not None:
        return False
    plantilla = procesos.cargar_plantilla(plantilla_id or config.PLANTILLA_PREDETERMINADA)
    if plantilla is None:
        if plantilla_id:
            raise ValueError(f"No existe la plantilla «{plantilla_id}». Usa --lista para ver las disponibles.")
        cargar_piloto(conn)  # respaldo si aún no hay plantillas
        for p in repositorio.listar_personas(conn):
            repositorio.aceptar_pacto(conn, p["id"])
        return True

    anterior = os.environ.get("RELEVO_SIN_INTERNET")
    os.environ["RELEVO_SIN_INTERNET"] = "1"   # el escenario siempre se arma igual, sin internet
    try:
        ids = procesos.aplicar_plantilla(conn, plantilla)
        personas, saberes = ids["personas"], ids["saberes"]
        for persona_id in personas.values():
            repositorio.aceptar_pacto(conn, persona_id)

        demo = plantilla.get("demo") or {}
        pasado, en_vivo = demo.get("relevo_pasado"), demo.get("relevo_en_vivo")
        procedimientos_json = plantilla.get("procedimientos") or []
        proc_por_saber = {p.get("saber"): p for p in procedimientos_json if p.get("saber")}

        if pasado:
            mentor, aprendiz = personas[pasado["mentor"]], personas[pasado["aprendiz"]]
            creador = _responsable_distinto(conn, mentor, aprendiz)
            rid = relevo.crear_relevo(conn, creador, saberes[pasado["saber"]], mentor, aprendiz)
            item_pasado = proc_por_saber.get(pasado["saber"])
            respuestas_pasado = (
                list(item_pasado.get("paso_a_paso") or [])
                if item_pasado and item_pasado.get("paso_a_paso")
                else _respuestas_cafe(conn, saberes[pasado["saber"]])
            )
            completar_relevo(conn, rid, respuestas_pasado, validador=creador, pagador=creador)

        # Cargar procedimientos estructurados (14 aprobados + 4 pendiente_validacion en cuarentena)
        saber_pasado_cod = pasado["saber"] if pasado else None
        for item in procedimientos_json:
            cod_saber = item.get("saber")
            if not cod_saber or cod_saber == saber_pasado_cod:
                continue
            saber_id = saberes.get(cod_saber)
            autor_id = personas.get(item.get("especialista") or item.get("autor"))
            if not saber_id or not autor_id:
                continue
            md = _formatear_procedimiento_md(item)
            proc_id = relevo.crear_procedimiento_libre(conn, autor_id, saber_id, md)
            relevo.aprobar_procedimiento(conn, autor_id, proc_id)
            if item.get("estado", "aprobado") == "aprobado":
                validador = _responsable_distinto(conn, autor_id)
                validacion = relevo.validar_procedimiento(conn, validador, proc_id)
                for cid in validacion["coberturas_propuestas"]:
                    repositorio.confirmar_cobertura(conn, validador, cid)
                if not validacion["coberturas_propuestas"]:
                    for act in repositorio.actividades_de_saber(conn, saber_id):
                        relevo.cubrir_a_mano(conn, validador, proc_id, act["id"], act["descripcion"])

        for item in demo.get("procedimientos_iniciales") or []:
            saber_id = saberes.get(item["saber"])
            autor_id = personas.get(item["autor"])
            if not saber_id or not autor_id:
                continue
            validador = _responsable_distinto(conn, autor_id)
            proc_id = relevo.crear_procedimiento_libre(conn, autor_id, saber_id, item["contenido_md"])
            relevo.aprobar_procedimiento(conn, autor_id, proc_id)
            validacion = relevo.validar_procedimiento(conn, validador, proc_id)
            for cid in validacion["coberturas_propuestas"]:
                repositorio.confirmar_cobertura(conn, validador, cid)
            if not validacion["coberturas_propuestas"]:
                for act in repositorio.actividades_de_saber(conn, saber_id):
                    relevo.cubrir_a_mano(conn, validador, proc_id, act["id"], act["descripcion"])
        if en_vivo and demo.get("laguna"):
            laguna_id = repositorio.registrar_consulta(
                conn, personas[en_vivo["aprendiz"]], demo["laguna"],
                "Guía general de referencia. Pendiente documentar el procedimiento interno de origen y TLC.", [], True,
                saberes[en_vivo["saber"]], especialista_id=personas[en_vivo["mentor"]], origen="general")
            if demo.get("laguna_descartada_por") in personas:
                # La experta descarta la respuesta genérica: no entra al Cerebro y el vacío sigue abierto.
                cerebro.descartar(conn, personas[demo["laguna_descartada_por"]], laguna_id,
                                  "La guía general no responde el caso de la empresa: hay que documentarlo.")
        for q in demo.get("consultas_iniciales") or []:
            esp_id = personas.get(q.get("especialista"))
            sab_id = saberes.get(q.get("saber"))
            if not esp_id:
                continue
            quien = personas.get(q.get("preguntado_por")) or esp_id
            cid = repositorio.registrar_consulta(
                conn, quien, q["pregunta"], q.get("respuesta") or "", [],
                bool(q.get("es_laguna", False)), sab_id, especialista_id=esp_id, origen="general",
            )
            _aplicar_estado_demo(conn, cid, q, personas)
        if en_vivo:
            mentor, aprendiz = personas[en_vivo["mentor"]], personas[en_vivo["aprendiz"]]
            relevo.crear_relevo(conn, _responsable_distinto(conn, mentor, aprendiz), saberes[en_vivo["saber"]],
                                mentor, aprendiz)
    finally:
        if anterior is None:
            os.environ.pop("RELEVO_SIN_INTERNET", None)
        else:
            os.environ["RELEVO_SIN_INTERNET"] = anterior
    return True


def especialistas_faltantes(conn: sqlite3.Connection) -> list[str]:
    """Especialistas de la demo vigente que no existen en la base (activos o no)."""
    from core.especialistas import PERFILES_ESPECIALISTAS

    existentes = {r[0] for r in conn.execute("SELECT nombre FROM persona")}
    return [n for n in PERFILES_ESPECIALISTAS if n not in existentes]


def base_demo_obsoleta(conn: sqlite3.Connection) -> bool:
    """True si la base tiene datos pero le falta alguno de los 6 especialistas de Negocios Internacionales
    o si aún no tiene cargados los 18 procedimientos operativos vigentes: auth.conexion() la recrea.
    """
    if repositorio.obtener_empresa(conn) is None:
        return False
    if especialistas_faltantes(conn):
        return True
    if repositorio.es_piloto(conn) and len(repositorio.listar_procedimientos(conn)) < 18:
        return True
    if repositorio.es_piloto(conn) and not conn.execute(
            "SELECT 1 FROM consulta WHERE estado_validacion = 'confirmada' LIMIT 1").fetchone():
        return True   # demo anterior al Cerebro (sin respuestas confirmadas): se recrea con el escenario nuevo
    return False


def regenerar_base_demo(conn: sqlite3.Connection | None) -> sqlite3.Connection:
    """Recrea data/sigci.db con el escenario demo vigente SIN borrar el archivo.

    Arma la demo en una base temporal y la copia encima de la actual con la API de copia de SQLite
    (`backup`). Así funciona aunque otras sesiones o una conexión cacheada de un despliegue anterior tengan
    la base abierta (en Windows el archivo no se puede borrar mientras esté abierto; en Linux, borrarlo
    dejaba a esas conexiones apuntando a un archivo fantasma). Devuelve una conexión abierta a la base real.
    """
    import shutil

    from core import db

    if conn is None or not db.conexion_abierta(conn):
        conn = db.conectar()
    temporal = config.DB_PATH.with_name(config.DB_PATH.stem + "_regenerando.db")
    for archivo in (temporal, temporal.with_name(temporal.name + "-journal")):
        archivo.unlink(missing_ok=True)
    shutil.rmtree(config.EVIDENCIAS_DIR, ignore_errors=True)   # evidencias de la demo vieja (si se puede)
    nueva = db.conectar(temporal)
    try:
        cargar_escenario(nueva)
        nueva.commit()
        conn.commit()
        nueva.backup(conn)          # reemplaza todo el contenido de la base real, página por página
    finally:
        nueva.close()
        temporal.unlink(missing_ok=True)
    return conn


def _borrar_datos() -> None:
    """Borra la base y las evidencias de data/ (para --desde-cero)."""
    from core import db

    db.borrar_base()


def _argumento(nombre: str) -> str | None:
    if nombre in sys.argv:
        i = sys.argv.index(nombre)
        return sys.argv[i + 1] if i + 1 < len(sys.argv) else None
    return None


if __name__ == "__main__":
    from core import calculos, db

    if "--lista" in sys.argv:
        for pl in procesos.listar_plantillas():
            print(f"  {pl['id']:<22} {pl['nombre_plantilla']} ({pl['sector']})")
        sys.exit(0)
    plantilla_elegida = _argumento("--plantilla")
    if "--desde-cero" in sys.argv:
        try:
            _borrar_datos()
        except PermissionError:
            sys.exit("No se pudo borrar data/: cierra la app de Streamlit y vuelve a intentarlo.")
        print(f"Se borró la base de {config.DATA_DIR}")

    conexion = db.conectar()
    if cargar_escenario(conexion, plantilla_elegida):
        empresa = repositorio.obtener_empresa(conexion)
        print(f"Escenario demo cargado: {empresa['nombre']} (datos ilustrativos).")
    else:
        print("La base ya tenía una empresa; no se cargó nada. Usa --desde-cero para empezar de nuevo.")
    b = calculos.indicadores_empresa(conexion)
    r = calculos.indicadores_relevo(conexion)
    print(f"  Conocimiento respaldado: {calculos.formato_porcentaje(b['icc_verificado'])} comprobado "
          f"· {calculos.formato_porcentaje(b['icc_declarado'])} declarado")
    print(f"  Dependencias críticas: {b['dependencias_verificadas']} · Capital en riesgo: "
          f"{calculos.formato_pesos(b['capital_riesgo_total'])}")
    print(f"  Relevos: {r['relevos_completados']} completado(s), {r['relevos_activos']} en curso · "
          f"riesgo eliminado {calculos.formato_pesos(r['riesgo_eliminado_cop'])} · lagunas abiertas {r['lagunas_abiertas']}")
    for p in calculos.cobertura_procesos(conexion):
        print(f"  Proceso «{p['nombre']}»: {calculos.formato_porcentaje(p['porcentaje_documentado'], 0)} documentado")
