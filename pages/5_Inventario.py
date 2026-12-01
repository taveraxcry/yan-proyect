"""Inventario de saberes y hoja de vida de cada saber.

Todos consultan; solo el responsable crea, corrige y asigna personas.
Esta pantalla no calcula: toma los indicadores de core/calculos.py.
"""
from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import auth, bitacora, calculos, config, evidencias, repositorio

auth.requerir_sesion()
conn = auth.conexion()
yo = st.session_state["persona_id"]
responsable = auth.es_responsable()

ETQ_COMPONENTE = config.COMPONENTES_CORTO
OPC_NIVEL_DOM = list(config.ESCALA_DOMINIO)
OPC_NIVEL_DOC = list(config.ESCALA_DOCUMENTACION)
OTRA_AREA = "Otra área…"


def texto_dominio(n: int) -> str:
    return f"{n} · {config.ESCALA_DOMINIO[n]}"


def texto_doc(n: int) -> str:
    return f"{n} · {config.ESCALA_DOCUMENTACION[n]}"


def campos_saber(prefijo: str, saber: dict | None = None) -> dict:
    """Campos del formulario de saber (crear o corregir). Devuelve los datos escritos."""
    s = saber or {}
    areas = sorted({x["area"] for x in repositorio.listar_saberes(conn, solo_activos=False) if x["area"]})
    datos = {
        "nombre": st.text_input("Nombre del saber *", value=s.get("nombre", ""), max_chars=120,
                                key=f"{prefijo}_nombre",
                                placeholder="Ej.: Preparar muestras para clientes nuevos"),
        "descripcion": st.text_area("Descripción (opcional)", value=s.get("descripcion") or "", max_chars=1000,
                                    key=f"{prefijo}_desc"),
    }
    c1, c2, c3 = st.columns(3)
    with c1:
        area_actual = s.get("area") or ""
        opciones = areas + ([area_actual] if area_actual and area_actual not in areas else []) + [OTRA_AREA]
        elegida = st.selectbox("Área", opciones,
                               index=opciones.index(area_actual) if area_actual in opciones else 0,
                               key=f"{prefijo}_area")
        nueva = st.text_input("Si elegiste otra área, escríbela", max_chars=60, key=f"{prefijo}_area_nueva")
        datos["area"] = nueva.strip() if elegida == OTRA_AREA else elegida
    with c2:
        comps = list(ETQ_COMPONENTE)
        datos["componente"] = st.selectbox(
            "Tipo de saber", comps, index=comps.index(s.get("componente") or "humano"),
            format_func=lambda c: f"{ETQ_COMPONENTE[c]}: {config.COMPONENTES[c].lower()}", key=f"{prefijo}_comp",
            help="Personas: está en la experiencia de alguien. Procesos: está en documentos o rutinas. "
                 "Relaciones: depende del trato con clientes, proveedores o aliados.")
    with c3:
        datos["criticidad"] = st.slider("¿Qué tan crítico es? (1 a 5)", 1, 5, int(s.get("criticidad", 3)),
                                        key=f"{prefijo}_crit", help=config.AYUDA_CRITICIDAD)
    c4, c5, c6 = st.columns(3)
    with c4:
        datos["horas_aprendizaje"] = st.number_input(
            "Horas para que alguien nuevo lo aprenda", min_value=0.0, max_value=10000.0,
            value=float(s.get("horas_aprendizaje", 0)), step=4.0, key=f"{prefijo}_horas")
    with c5:
        datos["dias_parada"] = st.number_input(
            "Días que se frena la operación si se pierde", min_value=0.0, max_value=365.0,
            value=float(s.get("dias_parada", 0)), step=1.0, key=f"{prefijo}_dias")
    with c6:
        datos["nivel_doc_declarado"] = st.selectbox(
            "¿Qué tan escrito está? (declarado)", OPC_NIVEL_DOC,
            index=int(s.get("nivel_doc_declarado", 0)), format_func=texto_doc, key=f"{prefijo}_doc",
            help=config.AYUDA_DOCUMENTACION)
    return datos


def errores_saber(datos: dict) -> list[str]:
    """Validaciones de formulario con mensajes claros."""
    problemas = []
    if len(datos["nombre"].strip()) < 3:
        problemas.append("Escribe el nombre del saber (mínimo 3 letras).")
    if not datos["area"]:
        problemas.append("Elegiste «Otra área»: escribe el nombre del área.")
    return problemas


def guardar_saber(datos: dict, saber_id: int | None) -> None:
    problemas = errores_saber(datos)
    if problemas:
        for p in problemas:
            st.warning(p)
        return
    try:
        if saber_id is None:
            nuevo = repositorio.crear_saber(conn, yo, datos)
            auth.avisar(f"Saber «{datos['nombre'].strip()}» registrado con el código "
                        f"{repositorio.obtener_saber(conn, nuevo)['codigo']}.")
            st.session_state["abrir_saber"] = nuevo
        else:
            repositorio.actualizar_saber(conn, yo, saber_id, datos)
            auth.avisar("Corrección guardada. El valor anterior quedó en la línea de tiempo.")
    except repositorio.ErrorSIGCI as e:
        st.error(str(e))
        return
    st.rerun()


# ---------------------------------------------------------------------------
# Encabezado y alta de saberes
# ---------------------------------------------------------------------------
st.title("📚 Inventario de saberes")
st.caption("Lo que la empresa sabe hacer, quién lo sabe y qué tan protegido está.")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ **{config.ETIQUETA_PILOTO}**")
auth.mostrar_aviso()

if responsable:
    with st.expander("➕ Registrar un saber nuevo"):
        with st.form("crear_saber"):
            st.caption(f"Código que se asignará: **{repositorio.siguiente_codigo_saber(conn)}** · * obligatorio")
            datos_nuevo = campos_saber("nuevo")
            if st.form_submit_button("Guardar saber", type="primary"):
                guardar_saber(datos_nuevo, None)

# ---------------------------------------------------------------------------
# Búsqueda, filtros, tabla y CSV
# ---------------------------------------------------------------------------
filas = calculos.tabla_saberes(conn)
if not filas:
    st.info("Aún no hay saberes en el inventario."
            + (" Registra el primero con «Registrar un saber nuevo»." if responsable
               else " Cuando el responsable los registre, aparecerán aquí."))
    st.stop()

busqueda = st.text_input("🔎 Buscar", key="buscar_saber", max_chars=80,
                         placeholder="Palabra, área o persona. Ej.: exportación, bodega, Paola")
f1, f2, f3 = st.columns([2, 2, 1])
areas = sorted({f["area"] or "Sin área" for f in filas})
filtro_area = f1.multiselect("Área", areas, placeholder="Todas", key="filtro_area")
filtro_comp = f2.multiselect("Tipo de saber", list(ETQ_COMPONENTE), format_func=ETQ_COMPONENTE.get,
                             placeholder="Todos", key="filtro_comp")
vista = f3.radio("Semáforo según", ["Comprobado", "Declarado"], key="vista_semaforo",
                 help=config.AYUDA_COMPROBADO)

coinciden = repositorio.buscar_saberes(conn, busqueda) if busqueda.strip() else None
visibles = [
    f for f in filas
    if (coinciden is None or f["id"] in coinciden)
    and (not filtro_area or (f["area"] or "Sin área") in filtro_area)
    and (not filtro_comp or f["componente"] in filtro_comp)
]
if not visibles:
    st.info("Ningún saber coincide con la búsqueda o los filtros. Prueba con otra palabra o quita filtros.")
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
c_info, c_csv = st.columns([4, 1])
c_info.caption(f"{len(visibles)} de {len(filas)} saberes · 🔴 riesgo ≥ 3 · 🟠 entre 1,5 y 3 · 🟢 menor a 1,5 "
               "· Haz clic en una fila para abrir su hoja de vida.")
csv = pd.DataFrame([
    {
        "Código": f["codigo"], "Saber": f["nombre"], "Área": f["area"] or "",
        "Tipo": ETQ_COMPONENTE.get(f["componente"], ""), "Criticidad": f["criticidad"],
        "Personas comprobadas": f["n_verificado"], "Personas declaradas": f["n_declarado"],
        "Solidez comprobada (%)": round(f["s_verificada"], 1), "Solidez declarada (%)": round(f["s_declarada"], 1),
        "Riesgo comprobado": round(f["riesgo_verificado"], 2), "Riesgo declarado": round(f["riesgo_declarado"], 2),
        "Semáforo comprobado": f["semaforo_verificado"], "Exposición (COP)": round(f["exposicion"]),
        "Capital en riesgo (COP)": round(f["capital_riesgo"]),
    }
    for f in visibles
]).to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")
c_csv.download_button("⬇️ Descargar CSV", csv, file_name="inventario_saberes.csv", mime="text/csv",
                      key="descargar_csv", width="stretch",
                      help="Se abre en Excel. Incluye solo los saberes que ves en la tabla.")

evento = st.dataframe(tabla, hide_index=True, width="stretch",
                      on_select="rerun", selection_mode="single-row", key="tabla_saberes")

# ---------------------------------------------------------------------------
# Hoja de vida
# ---------------------------------------------------------------------------
ids_visibles = [f["id"] for f in visibles]
nombres = {f["id"]: f"{f['codigo']} — {f['nombre']}" for f in visibles}
filas_sel = evento.selection.rows if evento and evento.selection else []
if filas_sel and filas_sel[0] < len(visibles) and st.session_state.get("_fila_tabla") != filas_sel[0]:
    st.session_state["abrir_saber"] = visibles[filas_sel[0]]["id"]
st.session_state["_fila_tabla"] = filas_sel[0] if filas_sel else None
if st.session_state.get("abrir_saber") not in ids_visibles:
    st.session_state["abrir_saber"] = ids_visibles[0]
saber_id = st.selectbox("Abrir hoja de vida de", ids_visibles, format_func=nombres.get, key="abrir_saber")
saber = repositorio.obtener_saber(conn, saber_id)
ev = next(f for f in visibles if f["id"] == saber_id)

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
          help="Qué tan protegido está: personas que lo dominan (nivel 2 o más) y qué tan escrito está. "
               + config.AYUDA_COMPROBADO)
m2.metric("Riesgo", config.SEMAFORO_ETIQUETA[ev["semaforo_verificado"]],
          f"Declarado: {config.SEMAFORO_ETIQUETA[ev['semaforo_declarado']]}", delta_color="off",
          help="Criticidad × (1 − solidez). 🔴 3 o más · 🟠 de 1,5 a 3 · 🟢 menos de 1,5.")
m3.metric("Costo de perderlo", calculos.formato_pesos(ev["exposicion"]),
          help="Horas de aprendizaje × valor hora + días de parada × costo del día de parada.")
m4.metric("Capital en riesgo", calculos.formato_pesos(ev["capital_riesgo"]),
          f"Declarado: {calculos.formato_pesos(ev['capital_riesgo_declarado'])}", delta_color="off",
          help="La parte del costo de perderlo que no está protegida (según lo comprobado).")

d1, d2, d3 = st.columns(3)
d1.markdown(f"**Documentación declarada:** {texto_doc(saber['nivel_doc_declarado'])}",
            help=config.AYUDA_DOCUMENTACION)
d2.markdown(f"**Documentación comprobada:** {texto_doc(saber['nivel_doc_verificado'])}",
            help=config.AYUDA_DOCUMENTACION)
horas_txt = f"{saber['horas_aprendizaje']:g}".replace(".", ",")
dias_txt = f"{saber['dias_parada']:g}".replace(".", ",")
d3.markdown(f"**Aprenderlo toma** {horas_txt} h · **sin él se frena** {dias_txt} días")

tab_personas, tab_proc, tab_relevos, tab_evid, tab_evol, tab_hist = st.tabs(
    ["👥 Quién lo sabe", "📄 Procedimientos", "🤝 Relevos", "📎 Evidencias", "📈 Evolución", "🕒 Línea de tiempo"])

with tab_proc:
    procedimientos = repositorio.listar_procedimientos(conn, saber_id=saber["id"])
    if not procedimientos:
        st.info("Este saber todavía no tiene procedimiento. Se escribe en el café de un relevo.")
    for pr in procedimientos:
        icono = {"borrador": "📝", "aprobado_autor": "⏳", "validado": "✅"}[pr["estado"]]
        with st.expander(f"{icono} Versión {pr['version']} · de {pr['autor_nombre'] or '—'} · "
                         f"{config.ESTADOS_PROCEDIMIENTO[pr['estado']]} · {calculos.formato_fecha(pr['creado_en'])}",
                         expanded=pr is procedimientos[0] and pr["estado"] == "validado"):
            st.markdown(pr["contenido_md"])

with tab_relevos:
    relevos_saber = repositorio.listar_relevos(conn, saber_id=saber["id"])
    if not relevos_saber:
        st.info("Este saber todavía no tiene relevos."
                + (" Puedes crear uno en «Relevos»." if responsable else ""))
    for rv in relevos_saber:
        cierre = f" · completado el {calculos.formato_fecha(rv['completado_en'])}" if rv["completado_en"] else ""
        st.markdown(f"- 🧑‍🏫 **{rv['mentor_nombre']}** → 🎓 **{rv['aprendiz_nombre']}** · "
                    f"{config.ESTADOS_RELEVO[rv['estado']]}{cierre}")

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
        personas = repositorio.listar_personas(conn)
        nombres_p = {p["id"]: f"{p['nombre']} · {p['cargo'] or 'sin cargo'}" for p in personas}
        with st.form(f"asignar_{saber['id']}"):
            st.markdown("**Asignar o corregir el nivel declarado de una persona**")
            a1, a2 = st.columns(2)
            persona_id = a1.selectbox("Persona", list(nombres_p), format_func=nombres_p.get,
                                      key=f"asignar_persona_{saber['id']}")
            nivel = a2.selectbox("Nivel (declarado)", OPC_NIVEL_DOM, index=2, format_func=texto_dominio,
                                 key=f"asignar_nivel_{saber['id']}", help=config.AYUDA_DOMINIO)
            st.caption("Un nivel ya comprobado solo cambia validando un aporte con evidencia.")
            if st.form_submit_button("Guardar nivel"):
                try:
                    repositorio.asignar_dominio(conn, yo, saber["id"], persona_id, nivel)
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    auth.avisar(f"Nivel de {nombres_p[persona_id].split(' · ')[0]} guardado: {texto_dominio(nivel)}.")
                    st.rerun()

with tab_evid:
    lista_evidencias = repositorio.listar_evidencias(conn, saber_id=saber["id"])
    if not lista_evidencias:
        st.info("Aún no hay evidencias para este saber. Cuando alguien comparta un aporte con texto, "
                "fotos o audios, aparecerán aquí.")
    for e in lista_evidencias:
        estado = "✅ Comprobada" if e["soporte"] == "verificado" else "📎 Sin validar todavía"
        st.markdown(f"**{e['nombre_original'] or e['tipo_archivo']}** · {estado}  \n"
                    f"<small>Subida por {e['subido_por_nombre'] or '—'} el "
                    f"{calculos.formato_fecha(e['creado_en'])} · huella `{(e['sha256'] or '')[:12]}…`</small>",
                    unsafe_allow_html=True)
        evidencias.mostrar_evidencia(e["ruta"], e["tipo_archivo"])

    aportes = repositorio.listar_aportes(conn, saber_id=saber["id"])
    if aportes:
        st.markdown("**Aportes sobre este saber**")
        for a in aportes:
            tipo = config.TIPOS_APORTE.get(a["tipo"], (a["tipo"], ""))[0]
            st.markdown(f"- *{tipo}*, de {a['persona_nombre']} ({config.ESTADOS_APORTE[a['estado']]}): "
                        f"{a['descripcion']}")

with tab_evol:
    puntos = calculos.evolucion_solidez(bitacora.eventos_solidez(conn, saber["id"]))
    if len(puntos) < 2:
        st.info("Todavía no hay cambios: la solidez se mantiene desde que se registró el saber. "
                "Cada validación nueva agregará un punto a esta gráfica.")
    if puntos:
        fechas = [calculos.formato_fecha(p["fecha_hora"]) for p in puntos]
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=fechas, y=[p["s_verificada"] for p in puntos], name="Comprobada",
                                 customdata=[calculos.formato_porcentaje(p["s_verificada"]) for p in puntos],
                                 mode="lines+markers", line=dict(color=config.COLOR_PRIMARIO, width=3, shape="hv"),
                                 hovertemplate="%{x}<br>Comprobada: %{customdata}<extra></extra>"))
        fig.add_trace(go.Scatter(x=fechas, y=[p["s_declarada"] for p in puntos], name="Declarada",
                                 customdata=[calculos.formato_porcentaje(p["s_declarada"]) for p in puntos],
                                 mode="lines+markers", line=dict(color=config.COLOR_ACENTO, dash="dash", shape="hv"),
                                 hovertemplate="%{x}<br>Declarada: %{customdata}<extra></extra>"))
        fig.update_layout(height=320, margin=dict(l=10, r=10, t=30, b=10), separators=",.",
                          yaxis=dict(range=[0, 105], ticksuffix=" %"),
                          xaxis=dict(type="category"), legend=dict(orientation="h", y=1.12),
                          font=dict(color=config.COLOR_TEXTO), plot_bgcolor="rgba(0,0,0,0)")
        st.plotly_chart(fig, width="stretch", key=f"evol_{saber['id']}")
        st.caption("Reconstruida desde la bitácora: cada punto es un cambio en personas o en documentación.")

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
                guardar_saber(cambios, saber["id"])
