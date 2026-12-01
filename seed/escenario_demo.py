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

from core import config, procesos, relevo, repositorio  # noqa: E402
from seed.piloto_cafe import cargar_piloto  # noqa: E402


def _responsable_distinto(conn: sqlite3.Connection, *excluir: int) -> int:
    """Un responsable activo que no sea ninguna de las personas excluidas."""
    for p in repositorio.listar_personas(conn):
        if p["rol"] == "responsable" and p["id"] not in excluir:
            return p["id"]
    raise RuntimeError("La plantilla necesita al menos dos responsables para armar la demo.")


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

        pasado, en_vivo = demo.get("relevo_pasado"), demo.get("relevo_en_vivo")
        if pasado:
            mentor, aprendiz = personas[pasado["mentor"]], personas[pasado["aprendiz"]]
            creador = _responsable_distinto(conn, mentor, aprendiz)
            rid = relevo.crear_relevo(conn, creador, saberes[pasado["saber"]], mentor, aprendiz)
            completar_relevo(conn, rid, _respuestas_cafe(conn, saberes[pasado["saber"]]),
                             validador=creador, pagador=creador)
        if en_vivo and demo.get("laguna"):
            repositorio.registrar_consulta(
                conn, personas[en_vivo["aprendiz"]], demo["laguna"],
                "Guía general de referencia. Pendiente documentar el procedimiento interno de origen y TLC.", [], True,
                saberes[en_vivo["saber"]], especialista_id=personas[en_vivo["mentor"]])
        for q in demo.get("consultas_iniciales") or []:
            esp_id = personas.get(q.get("especialista"))
            sab_id = saberes.get(q.get("saber"))
            if not esp_id:
                continue
            repositorio.registrar_consulta(
                conn, esp_id, q["pregunta"], q.get("respuesta") or "", [],
                bool(q.get("es_laguna", False)), sab_id, especialista_id=esp_id,
            )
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


def nombres_empresas_demo() -> set[str]:
    """Nombres de empresa de todas las demos conocidas (cada plantilla y el piloto de respaldo)."""
    from seed.piloto_cafe import NOMBRE_EMPRESA

    nombres = {NOMBRE_EMPRESA}
    for pl in procesos.listar_plantillas():
        datos = procesos.cargar_plantilla(pl["id"]) or {}
        nombre = (datos.get("empresa") or {}).get("nombre")
        if nombre:
            nombres.add(nombre)
    return nombres


def especialistas_faltantes(conn: sqlite3.Connection) -> list[str]:
    """Especialistas de la demo vigente que no existen en la base (activos o no)."""
    from core.especialistas import PERFILES_ESPECIALISTAS

    existentes = {r[0] for r in conn.execute("SELECT nombre FROM persona")}
    return [n for n in PERFILES_ESPECIALISTAS if n not in existentes]


def base_demo_obsoleta(conn: sqlite3.Connection) -> bool:
    """True si la base es una demo vieja (p. ej. Café Altura) a la que le falta algún especialista.

    Una empresa real configurada por el usuario (nombre que no es de ninguna demo) nunca se toca.
    """
    empresa = repositorio.obtener_empresa(conn)
    if empresa is None or not especialistas_faltantes(conn):
        return False
    return empresa["nombre"] in nombres_empresas_demo()


def regenerar_base_demo(conn: sqlite3.Connection | None) -> sqlite3.Connection:
    """Cierra la conexión, borra data/sigci.db y la recrea con el escenario demo vigente."""
    from core import db

    if conn is not None:
        try:
            conn.close()
        except sqlite3.Error:
            pass
    db.borrar_base()
    nueva = db.conectar()
    cargar_escenario(nueva)
    return nueva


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
