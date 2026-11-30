"""Inventario de saberes y hoja de vida de cada saber.

Todos consultan; solo el responsable crea, corrige y asigna personas.
Esta pantalla no calcula: toma los indicadores de core/calculos.py.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import auth, bitacora, calculos, config, evidencias, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]
responsable = auth.es_responsable()

st.title("📚 Inventario de saberes")
st.caption("Lo que la empresa sabe hacer, quién lo sabe y qué tan protegido está.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")

ETQ_COMPONENTE = config.COMPONENTES_CORTO
OPC_NIVEL_DOM = list(config.ESCALA_DOMINIO)
OPC_NIVEL_DOC = list(config.ESCALA_DOCUMENTACION)


def texto_dominio(n: int) -> str:
    return f"{n} · {config.ESCALA_DOMINIO[n]}"


def texto_doc(n: int) -> str:
    return f"{n} · {config.ESCALA_DOCUMENTACION[n]}"


def campos_saber(prefijo: str, saber: dict | None = None) -> dict:
    """Campos del formulario de saber (crear o corregir)."""
    s = saber or {}
    areas = sorted({x["area"] for x in repositorio.listar_saberes(conn, solo_activos=False) if x["area"]})
    datos = {
        "nombre": st.text_input("Nombre del saber", value=s.get("nombre", ""), key=f"{prefijo}_nombre"),
        "descripcion": st.text_area("Descripción (opcional)", value=s.get("descripcion") or "",
                                    key=f"{prefijo}_desc"),
    }
    c1, c2, c3 = st.columns(3)
    with c1:
        area_actual = s.get("area") or ""
        opciones = areas + ([area_actual] if area_actual and area_actual not in areas else []) + ["Otra…"]
        elegida = st.selectbox("Área", opciones, index=opciones.index(area_actual) if area_actual in opciones else 0,
                               key=f"{prefijo}_area")
        nueva = st.text_input("Si es otra, escríbela", key=f"{prefijo}_area_nueva")
        datos["area"] = nueva.strip() if elegida == "Otra…" and nueva.strip() else (elegida if elegida != "Otra…" else None)
    with c2:
        comps = list(ETQ_COMPONENTE)
        datos["componente"] = st.selectbox(
            "Tipo de saber", comps, index=comps.index(s.get("componente", "humano")),
            format_func=lambda c: f"{ETQ_COMPONENTE[c]} — {config.COMPONENTES[c]}", key=f"{prefijo}_comp")
    with c3:
        datos["criticidad"] = st.slider("¿Qué tan crítico es? (1 a 5)", 1, 5, int(s.get("criticidad", 3)),
                                        key=f"{prefijo}_crit")
    c4, c5, c6 = st.columns(3)
    with c4:
        datos["horas_aprendizaje"] = st.number_input(
            "Horas para que alguien nuevo lo aprenda", 0.0, value=float(s.get("horas_aprendizaje", 0)),
            step=4.0, key=f"{prefijo}_horas")
    with c5:
        datos["dias_parada"] = st.number_input(
            "Días que se frena la operación si se pierde", 0.0, value=float(s.get("dias_parada", 0)),
            step=1.0, key=f"{prefijo}_dias")
    with c6:
        datos["nivel_doc_declarado"] = st.selectbox(
            "¿Cómo está documentado? (declarado)", OPC_NIVEL_DOC,
            index=int(s.get("nivel_doc_declarado", 0)), format_func=texto_doc, key=f"{prefijo}_doc")
    return datos


# ---------------------------------------------------------------------------
# Crear saber (solo responsable)
# ---------------------------------------------------------------------------
if responsable:
    with st.expander("➕ Registrar un saber nuevo"):
        with st.form("crear_saber", clear_on_submit=True):
            st.caption(f"Código asignado: **{repositorio.siguiente_codigo_saber(conn)}**")
            datos_nuevo = campos_saber("nuevo")
            if st.form_submit_button("Guardar saber", type="primary"):
                try:
                    repositorio.crear_saber(conn, yo, datos_nuevo)
                    st.success("Saber registrado.")
                    st.rerun()
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))

# ---------------------------------------------------------------------------
# Tabla con filtros y semáforo
# ---------------------------------------------------------------------------
filas = calculos.tabla_saberes(conn)
if not filas:
    st.info("Aún no hay saberes en el inventario."
            + (" Registra el primero con el botón de arriba." if responsable else ""))
    st.stop()

f1, f2, f3 = st.columns([2, 2, 1])
areas = sorted({f["area"] or "Sin área" for f in filas})
filtro_area = f1.multiselect("Área", areas, placeholder="Todas")
filtro_comp = f2.multiselect("Tipo de saber", list(ETQ_COMPONENTE), format_func=ETQ_COMPONENTE.get,
                             placeholder="Todos")
vista = f3.radio("Semáforo según", ["Comprobado", "Declarado"], horizontal=False,
                 help="Comprobado: solo cuenta lo validado con evidencia. Declarado: lo que la empresa dice.")

visibles = [
    f for f in filas
    if (not filtro_area or (f["area"] or "Sin área") in filtro_area)
    and (not filtro_comp or f["componente"] in filtro_comp)
]
if not visibles:
    st.info("Ningún saber coincide con esos filtros.")
    st.stop()

clave_sem = "semaforo_verificado" if vista == "Comprobado" else "semaforo_declarado"
clave_riesgo = "riesgo_verificado" if vista == "Comprobado" else "riesgo_declarado"
tabla = pd.DataFrame([
    {
        "Riesgo": config.SEMAFORO_ETIQUETA[f[clave_sem]],
        "Código": f["codigo"],
        "Saber": f["nombre"],
        "Área": f["area"] or "—",
        "Tipo": ETQ_COMPONENTE.get(f["componente"], "—"),
        "Criticidad": f["criticidad"],
        "Personas que lo dominan": f"{f['n_verificado']} comprobadas · {f['n_declarado']} declaradas",
        "Solidez comprobada": calculos.formato_porcentaje(f["s_verificada"]),
        "Solidez declarada": calculos.formato_porcentaje(f["s_declarada"]),
        "Valor del riesgo": f"{f[clave_riesgo]:.2f}".replace(".", ","),
        "Capital en riesgo": calculos.formato_pesos(f["capital_riesgo"]),
    }
    for f in visibles
])
st.caption("🔴 riesgo ≥ 3 · 🟠 entre 1,5 y 3 · 🟢 menor a 1,5 · Haz clic en una fila para abrir su hoja de vida.")
evento = st.dataframe(tabla, hide_index=True, width="stretch",
                      on_select="rerun", selection_mode="single-row", key="tabla_saberes")

# ---------------------------------------------------------------------------
# Hoja de vida
# ---------------------------------------------------------------------------
filas_sel = evento.selection.rows if evento and evento.selection else []
indice = filas_sel[0] if filas_sel else 0
elegido = st.selectbox(
    "Abrir hoja de vida de", visibles, index=indice,
    format_func=lambda f: f"{f['codigo']} — {f['nombre']}",
)
saber = repositorio.obtener_saber(conn, elegido["id"])
ev = elegido

st.divider()
st.header(f"{saber['codigo']} · {saber['nombre']}")
st.markdown(
    f"**Área:** {saber['area'] or '—'} · **Tipo:** {ETQ_COMPONENTE.get(saber['componente'], '—')} "
    f"· **Criticidad:** {saber['criticidad']} de 5"
)
if saber["descripcion"]:
    st.write(saber["descripcion"])

m1, m2, m3, m4 = st.columns(4)
m1.metric("Solidez comprobada", calculos.formato_porcentaje(ev["s_verificada"]),
          f"Declarada: {calculos.formato_porcentaje(ev['s_declarada'])}", delta_color="off",
          help="Qué tan protegido está: personas que lo dominan + documentación.")
m2.metric("Riesgo", config.SEMAFORO_ETIQUETA[ev["semaforo_verificado"]],
          f"Declarado: {config.SEMAFORO_ETIQUETA[ev['semaforo_declarado']]}", delta_color="off")
m3.metric("Costo de perderlo", calculos.formato_pesos(ev["exposicion"]),
          help="Horas de aprendizaje × valor hora + días de parada × costo del día.")
m4.metric("Capital en riesgo", calculos.formato_pesos(ev["capital_riesgo"]),
          f"Declarado: {calculos.formato_pesos(ev['capital_riesgo_declarado'])}", delta_color="off")

d1, d2, d3 = st.columns(3)
d1.markdown(f"**Documentación declarada:** {texto_doc(saber['nivel_doc_declarado'])}")
d2.markdown(f"**Documentación comprobada:** {texto_doc(saber['nivel_doc_verificado'])}")
d3.markdown(f"**Aprenderlo toma** {saber['horas_aprendizaje']:g} h · **sin él se frena** {saber['dias_parada']:g} días")

tab_personas, tab_evid, tab_hist = st.tabs(["👥 Quién lo sabe", "📎 Evidencias", "🕒 Línea de tiempo"])

with tab_personas:
    dominios = repositorio.listar_dominios(conn, saber["id"])
    if dominios:
        st.dataframe(pd.DataFrame([
            {
                "Persona": d["persona_nombre"],
                "Cargo": d["persona_cargo"] or "—",
                "Nivel": texto_dominio(d["nivel"]),
                "Estado": "✅ Comprobado" if d["verificado"] else "📝 Declarado",
            }
            for d in dominios
        ]), hide_index=True, width="stretch")
    else:
        st.info("Nadie tiene asignado este saber todavía.")

    if responsable:
        with st.form(f"asignar_{saber['id']}", clear_on_submit=True):
            st.markdown("**Asignar o corregir el nivel de una persona**")
            personas = repositorio.listar_personas(conn)
            a1, a2 = st.columns(2)
            persona = a1.selectbox("Persona", personas, format_func=lambda p: f"{p['nombre']} — {p['cargo'] or ''}")
            nivel = a2.selectbox("Nivel (declarado)", OPC_NIVEL_DOM, index=2, format_func=texto_dominio)
            st.caption("Un nivel ya comprobado solo cambia validando un aporte con evidencia.")
            if st.form_submit_button("Guardar nivel"):
                try:
                    repositorio.asignar_dominio(conn, yo, saber["id"], persona["id"], nivel)
                    st.success("Nivel guardado.")
                    st.rerun()
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))

with tab_evid:
    lista_evidencias = repositorio.listar_evidencias(conn, saber_id=saber["id"])
    if not lista_evidencias:
        st.info("Aún no hay evidencias para este saber. Cuando alguien comparta un aporte con fotos "
                "o audios, aparecerán aquí.")
    for e in lista_evidencias:
        estado = "✅ Comprobada" if e["soporte"] == "verificado" else "📎 Sin validar todavía"
        st.markdown(f"**{e['nombre_original'] or e['tipo_archivo']}** · {estado}  \n"
                    f"<small>Subida por {e['subido_por_nombre'] or '—'} el "
                    f"{calculos.formato_fecha(e['creado_en'])} · huella `{(e['sha256'] or '')[:12]}…`</small>",
                    unsafe_allow_html=True)
        if e["tipo_archivo"] == "texto":
            st.markdown(f"> {repositorio.texto_de_evidencia(e)}")
        else:
            evidencias.mostrar_evidencia(e["ruta"], e["tipo_archivo"])

    aportes = repositorio.listar_aportes(conn, saber_id=saber["id"])
    if aportes:
        st.markdown("**Aportes sobre este saber**")
        for a in aportes:
            tipo = config.TIPOS_APORTE.get(a["tipo"], (a["tipo"], ""))[0]
            st.markdown(f"- *{tipo}* — {a['persona_nombre']} ({config.ESTADOS_APORTE[a['estado']]}): "
                        f"{a['descripcion']}")

with tab_hist:
    historial = bitacora.historial_saber(conn, saber["id"])
    if not historial:
        st.info("Sin movimientos registrados.")
    for h in historial:
        st.markdown(f"`{calculos.formato_fecha(h['fecha_hora'])}` — {bitacora.describir(h)}")

if responsable:
    with st.expander("✏️ Corregir datos de este saber"):
        st.caption("No se borra nada: el valor anterior queda guardado en la línea de tiempo.")
        with st.form(f"corregir_{saber['id']}"):
            cambios = campos_saber(f"edit{saber['id']}", saber)
            if st.form_submit_button("Guardar corrección", type="primary"):
                try:
                    repositorio.actualizar_saber(conn, yo, saber["id"], cambios)
                    st.success("Corrección guardada.")
                    st.rerun()
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
