"""Interfaz del Cerebro: botones de validación (chat, Pendientes y Cerebro), página Cerebro e indicadores.

La pantalla no calcula nada: usa core/cerebro.py, core/base_oficial.py y core/calculos.py.
"""
from __future__ import annotations

import sqlite3
from typing import Any

import pandas as pd
import streamlit as st

from core import auth, base_oficial, calculos, cerebro, config, especialistas, repositorio


def persona_actual() -> int | None:
    """Quién está usando la app (lo elige «Entrar como» en la barra lateral)."""
    return st.session_state.get("persona_id")


# ---------------------------------------------------------------------------
# Botones [Validar] [Corregir y validar] [Descartar]
# ---------------------------------------------------------------------------

def botones_validacion(conn: sqlite3.Connection, consulta: dict[str, Any], prefijo: str) -> None:
    """Pie de estado y, si a la persona actual le toca, los tres botones bajo una respuesta del agente."""
    st.caption(cerebro.pie_estado(consulta))
    persona_id = persona_actual()
    a = cerebro.acciones(conn, persona_id, consulta)
    if not any(a.values()):
        return
    cid = consulta["id"]
    with st.container(horizontal=True):
        etiqueta_validar = "Validar" if consulta.get("estado_validacion") == "pendiente" else "Confirmar"
        if a["validar"] and st.button(etiqueta_validar, key=f"{prefijo}_validar_{cid}", type="primary",
                                      width="content"):
            _ejecutar(lambda: cerebro.validar(conn, persona_id, cid), "Respuesta validada.")
        if a["corregir"]:
            with st.popover("Corregir y validar"):
                texto = st.text_area("Respuesta corregida", value=consulta.get("texto_vigente") or "", height=220,
                                     key=f"{prefijo}_texto_{cid}")
                if st.button("Guardar corrección y validar", key=f"{prefijo}_corregir_{cid}", type="primary"):
                    _ejecutar(lambda: cerebro.corregir_y_validar(conn, persona_id, cid, texto),
                              "Respuesta corregida y validada. Falta la confirmación de otra persona del área.")
        if a["descartar"] and st.button("Descartar", key=f"{prefijo}_descartar_{cid}", width="content"):
            _ejecutar(lambda: cerebro.descartar(conn, persona_id, cid), "Respuesta descartada (queda en la bitácora).")


def _ejecutar(accion, aviso: str) -> None:
    try:
        resultado = accion()
    except repositorio.ErrorSIGCI as exc:
        st.error(str(exc))
        return
    if resultado == "confirmada":
        aviso = "Respuesta confirmada: ya es conocimiento verificado del Cerebro."
    elif resultado == "validada" and aviso == "Respuesta validada.":
        aviso = "Respuesta validada. La persona experta del área o un responsable la confirmará."
    auth.avisar(aviso)
    st.rerun()


def bloque_por_validar(conn: sqlite3.Connection, prefijo: str) -> None:
    """Respuestas que le tocan a la persona actual (según su rol y área)."""
    pendientes = cerebro.por_validar(conn, persona_actual())
    st.subheader(f"💬 Respuestas por validar ({len(pendientes)})")
    if persona_actual() is None:
        st.info("Elige quién eres en «Entrar como» (barra lateral) para ver lo que te toca validar.")
        return
    if not pendientes:
        st.success("No tienes respuestas por validar.", icon="✅")
        return
    for c in pendientes:
        with st.container(border=True):
            st.markdown(f"**«{c['pregunta']}»**")
            st.caption(f"Agente: {c.get('especialista_nombre') or '—'} · Preguntó: {c.get('persona_nombre') or '—'} · "
                       f"{calculos.formato_fecha(c.get('creado_en'))} · Nivel: {c['nivel']}")
            with st.expander("Ver respuesta", expanded=False):
                st.markdown(c["texto_vigente"])
            botones_validacion(conn, c, prefijo)


# ---------------------------------------------------------------------------
# Página Cerebro
# ---------------------------------------------------------------------------

def _aviso_archivos_mal_formados() -> None:
    if not auth.es_responsable():
        return
    for e in base_oficial.errores():
        st.warning(f"conocimiento_base/{e['archivo']} se ignoró porque está mal formado: {e['error']}", icon="⚠️")


def _seccion_empresa(conn: sqlite3.Connection, esp: dict[str, Any]) -> None:
    st.markdown("#### 🏢 Conocimiento de la empresa")
    busqueda = st.text_input("Buscar", key=f"cerebro_buscar_{esp['id']}", placeholder="Ej.: DEX, Formulario 2, FOB")
    items = cerebro.conocimiento_empresa(conn, esp["id"], busqueda)
    if not items:
        st.caption("Todavía no hay conocimiento validado de este agente." if not busqueda else "Sin resultados.")
        return
    for i in items:
        sello = "✓✓" if i["verificado"] else "✓"
        with st.expander(f"{sello} {i['titulo']}"):
            st.caption(f"Autor: {i['autor']} · Validado por: {i.get('validado_por') or '—'} · {i['fecha']} · "
                       f"Nivel: {i['nivel']}")
            st.markdown(i["texto"])


def _seccion_base_oficial(esp: dict[str, Any]) -> None:
    st.markdown("#### 📚 Base oficial (solo lectura)")
    agente_id = base_oficial.agente_id_de(esp["nombre"])
    fichas = base_oficial.fichas(agente_id)
    if not fichas:
        st.caption(f"Aún no hay fichas oficiales en conocimiento_base/{agente_id}.json.")
        return
    for f in fichas:
        aviso = " · ⚠️ verificar con la entidad" if f.get("vigencia") == "requiere_verificacion" else ""
        with st.expander(f"{f['id']} · {f['tema']}{aviso}"):
            st.markdown(f"**{f['pregunta_tipo']}**")
            st.markdown(f["respuesta_md"])
            if f.get("pasos"):
                st.markdown("\n".join(f"{n}. {p}" for n, p in enumerate(f["pasos"], start=1)))
            if f.get("entidades"):
                st.caption("Entidades: " + ", ".join(f["entidades"]))
            for fu in f.get("fuentes") or []:
                st.markdown(f"- Fuente: [{fu['titulo']}]({fu['url']}) · consultada el {fu.get('fecha_consulta') or '—'}")
            if f.get("nota"):
                st.caption(f"Nota: {f['nota']}")


def mostrar_cerebro(conn: sqlite3.Connection) -> None:
    """Página Cerebro: «Por validar» arriba y, por agente, el conocimiento de la empresa y la base oficial."""
    st.title("🧠 Cerebro de la empresa")
    st.caption("Lo que la empresa sabe y ya validó, agente por agente. Lo descartado no entra (queda en la bitácora).")
    auth.mostrar_aviso()
    _aviso_archivos_mal_formados()
    bloque_por_validar(conn, "cer")
    st.divider()
    lista = especialistas.listar_especialistas(conn)
    if not lista:
        st.info("No hay agentes registrados.")
        return
    pestanas = st.tabs([f"{e['avatar']} {e['nombre'].split()[0]}" for e in lista])
    for pestana, esp in zip(pestanas, lista):
        with pestana:
            st.markdown(f"**{esp['nombre']}** · {esp['etiqueta_corta']}")
            _seccion_empresa(conn, esp)
            _seccion_base_oficial(esp)


# ---------------------------------------------------------------------------
# Indicadores (Panel)
# ---------------------------------------------------------------------------

def mostrar_indicadores(conn: sqlite3.Connection) -> None:
    """Indicadores del Cerebro para el Panel de Gerencia."""
    st.title("🧠 Indicadores del Cerebro")
    if repositorio.es_piloto(conn):
        st.caption(config.ETIQUETA_PILOTO)
    _aviso_archivos_mal_formados()
    ind = calculos.indicadores_cerebro(conn, base_oficial.contar_por_agente())
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Preguntas hechas", ind["preguntas"])
    c2.metric("Respondidas desde el Cerebro o la base oficial",
              calculos.formato_porcentaje(ind["porcentaje_respondidas_propias"]))
    c3.metric("Pendientes de validar", ind["pendientes"])
    c4.metric("Validadas vs. confirmadas", f"{ind['validadas']} · {ind['confirmadas']}",
              help="Validadas por un usuario (declarado) · confirmadas por la persona experta o un responsable (verificado)")
    st.subheader("Por agente")
    st.dataframe(pd.DataFrame([{
        "Agente": a["agente"], "Conocimiento propio (declarado)": a["conocimiento_declarado"],
        "Conocimiento propio (verificado)": a["conocimiento_verificado"], "Fichas oficiales": a["fichas_oficiales"],
    } for a in ind["por_agente"]]), hide_index=True, width="stretch")
    col_a, col_b = st.columns(2)
    with col_a:
        st.subheader("Aportes al Cerebro por persona")
        st.dataframe(pd.DataFrame(ind["aportes_por_persona"], columns=["Persona", "Aportes"]),
                     hide_index=True, width="stretch")
    with col_b:
        st.subheader("Áreas con menos conocimiento propio")
        for a in ind["areas_con_menos"]:
            st.markdown(f"- **{a['agente']}**: {a['conocimiento_verificado']} verificado · "
                        f"{a['conocimiento_declarado']} declarado · {a['fichas_oficiales']} fichas oficiales")
