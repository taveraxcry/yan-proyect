"""Configurar empresa (responsable): asistente de 5 pasos para dejar Relevo listo en CUALQUIER empresa.

a) datos de la empresa · b) cómo crear los procesos (plantilla del sector, sugerencia de la IA o a mano) ·
c) revisar y editar procesos y pasos · d) saberes de cada proceso, ligados a sus pasos · e) personas y niveles.
Todo queda editable después (Procesos, Inventario y Reporte y configuración).
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import auth, config, procesos, relevo, repositorio

auth.requerir_sesion("responsable")
conn = auth.conexion()
yo = st.session_state["persona_id"]

PASOS = ["1 · Empresa", "2 · Procesos", "3 · Revisar procesos", "4 · Saberes", "5 · Personas y niveles"]
paso = st.session_state.setdefault("cfg_paso", 0)

st.title("⚙️ Configurar empresa")
st.caption(f"{config.NOMBRE_APP} sirve para cualquier empresa: cuéntanos cómo trabaja la tuya. "
           "Todo se puede cambiar después.")
if repositorio.contar_procesos(conn) == 0:
    st.info("👋 Es la primera vez: este asistente te ayuda a crear los procesos de tu empresa, sus pasos y los "
            "saberes que necesita cada paso.")
auth.mostrar_aviso()
st.progress((paso + 1) / len(PASOS), text=PASOS[paso])


def ir(n: int) -> None:
    st.session_state["cfg_paso"] = n
    st.rerun()


def llamar_ia(nombre: str, *args):
    """Llama a una función de la IA de sugerencias; None si no existe o falla."""
    try:
        return getattr(relevo.ia(), nombre)(*args)
    except Exception:  # noqa: BLE001
        return None


def navegacion(siguiente: bool = True) -> None:
    a, b = st.columns(2)
    if paso > 0 and a.button("← Atrás", key=f"cfg_atras_{paso}"):
        ir(paso - 1)
    if siguiente and paso < len(PASOS) - 1 and b.button("Siguiente →", key=f"cfg_siguiente_{paso}"):
        ir(paso + 1)


# ---------------------------------------------------------------------------
# a) Datos de la empresa
# ---------------------------------------------------------------------------
if paso == 0:
    e = repositorio.obtener_empresa(conn) or {}
    with st.form("cfg_empresa"):
        nombre = st.text_input("Nombre de la empresa *", value=e.get("nombre", ""), key="cfg_nombre")
        sector = st.text_input("Sector", value=e.get("sector") or "", key="cfg_sector",
                               placeholder="Ej.: salud, manufactura, comercio, tecnología…")
        descripcion = st.text_area("¿Qué hace la empresa? (con tus palabras)", value=e.get("descripcion") or "",
                                   key="cfg_descripcion", help="La IA lo usa para sugerirte procesos.")
        c1, c2, c3 = st.columns(3)
        empleados = c1.number_input("Empleados", min_value=1, value=int(e.get("num_empleados") or 5), key="cfg_empleados")
        valor_hora = c2.number_input("Valor de una hora de trabajo (COP)", min_value=0.0, step=1000.0,
                                     value=float(e.get("valor_hora") or 25000), key="cfg_valor_hora")
        costo_dia = c3.number_input("Costo de un día con la operación frenada (COP)", min_value=0.0, step=50000.0,
                                    value=float(e.get("costo_dia_parada") or 1500000), key="cfg_costo_dia")
        if st.form_submit_button("Guardar y seguir", type="primary"):
            if len(nombre.strip()) < 2:
                st.warning("Escribe el nombre de la empresa.")
            else:
                repositorio.actualizar_empresa(conn, yo, {
                    "nombre": nombre.strip(), "sector": sector.strip() or None, "descripcion": descripcion.strip() or None,
                    "num_empleados": int(empleados), "valor_hora": float(valor_hora), "costo_dia_parada": float(costo_dia)})
                auth.avisar("Datos de la empresa guardados.")
                ir(1)

# ---------------------------------------------------------------------------
# b) Cómo crear los procesos
# ---------------------------------------------------------------------------
elif paso == 1:
    existentes = repositorio.listar_procesos(conn)
    if existentes:
        st.success(f"La empresa ya tiene {len(existentes)} proceso(s). Puedes agregar más o pasar a los saberes.")
    opcion = st.radio("¿Cómo quieres crear los procesos?", ["Usar una plantilla de mi sector",
                                                            "Que la IA me sugiera procesos", "Crearlos yo"],
                      key="cfg_opcion")
    if opcion == "Usar una plantilla de mi sector":
        plantillas = procesos.listar_plantillas()
        if not plantillas:
            st.info("No hay plantillas disponibles. Elige otra opción.")
        else:
            nombres = {p["id"]: f"{p['nombre_plantilla']} ({p['sector']})" for p in plantillas}
            pid = st.selectbox("Plantilla", list(nombres), format_func=nombres.get, key="cfg_plantilla")
            st.caption(next(p["descripcion"] for p in plantillas if p["id"] == pid))
            if st.button("Usar esta plantilla", type="primary", key="cfg_usar_plantilla"):
                st.session_state["cfg_procesos"] = procesos.procesos_de_plantilla(procesos.cargar_plantilla(pid))
                ir(2)
    elif opcion == "Que la IA me sugiera procesos":
        if st.button("✨ Sugerir procesos", type="primary", key="cfg_sugerir_procesos"):
            with st.spinner("Pensando en cómo trabaja tu empresa…"):
                resp = llamar_ia("sugerir_procesos", repositorio.obtener_empresa(conn) or {})
            if not resp or not resp.get("procesos"):
                st.warning("La IA no pudo sugerir procesos en este momento. Usa una plantilla o créalos tú.")
            else:
                st.session_state["cfg_procesos"] = [
                    {"nombre": p.get("nombre", ""), "descripcion": p.get("descripcion", ""), "area": p.get("area", ""),
                     "actividades": [{"orden": a.get("orden", i), "nombre": a.get("nombre", ""),
                                      "descripcion": a.get("descripcion", "")}
                                     for i, a in enumerate(p.get("actividades") or [], start=1)]}
                    for p in resp["procesos"]]
                ir(2)
    else:
        if st.button("Empezar en blanco", type="primary", key="cfg_en_blanco"):
            st.session_state["cfg_procesos"] = [{"nombre": "", "descripcion": "", "area": "", "actividades": []}]
            ir(2)
    navegacion()

# ---------------------------------------------------------------------------
# c) Revisar y editar procesos y pasos antes de guardar
# ---------------------------------------------------------------------------
elif paso == 2:
    borrador = st.session_state.get("cfg_procesos")
    if not borrador:
        st.info("No hay procesos por revisar. Vuelve al paso anterior para crearlos.")
        navegacion()
        st.stop()
    st.caption("Revisa los nombres y los pasos. En cada tabla puedes agregar, cambiar o quitar filas antes de guardar.")
    editados = []
    for i, pr in enumerate(borrador):
        with st.container(border=True):
            c1, c2 = st.columns([2, 1])
            nombre = c1.text_input("Proceso", value=pr["nombre"], key=f"cfg_pr_nombre_{i}")
            area = c2.text_input("Área", value=pr.get("area") or "", key=f"cfg_pr_area_{i}")
            descripcion = st.text_input("Descripción", value=pr.get("descripcion") or "", key=f"cfg_pr_desc_{i}")
            tabla = pd.DataFrame(pr["actividades"] or [{"orden": 1, "nombre": "", "descripcion": ""}],
                                 columns=["orden", "nombre", "descripcion"])
            pasos = st.data_editor(tabla, num_rows="dynamic", key=f"cfg_pr_pasos_{i}", width="stretch",
                                   column_config={"orden": st.column_config.NumberColumn("Orden", min_value=1, step=1),
                                                  "nombre": "Paso", "descripcion": "Descripción"})
            editados.append({"nombre": nombre, "area": area, "descripcion": descripcion,
                             "actividades": [r for r in pasos.to_dict("records") if str(r.get("nombre") or "").strip()]})
    if st.button("➕ Agregar otro proceso", key="cfg_otro_proceso"):
        st.session_state["cfg_procesos"] = editados + [{"nombre": "", "descripcion": "", "area": "", "actividades": []}]
        st.rerun()
    if st.button("💾 Guardar procesos", type="primary", key="cfg_guardar_procesos"):
        validos = [p for p in editados if len(p["nombre"].strip()) >= 3]
        if not validos:
            st.warning("Escribe el nombre de al menos un proceso (mínimo 3 letras).")
        else:
            try:
                for p in validos:
                    procesos.guardar_proceso(conn, yo, {
                        "nombre": p["nombre"].strip(), "area": p["area"].strip() or None,
                        "descripcion": p["descripcion"].strip() or None,
                        "actividades": [{"orden": int(a.get("orden") or k), "nombre": str(a["nombre"]).strip(),
                                         "descripcion": str(a.get("descripcion") or "").strip() or None}
                                        for k, a in enumerate(p["actividades"], start=1)]})
            except (repositorio.ErrorSIGCI, ValueError) as e:
                st.error(str(e))
            else:
                st.session_state.pop("cfg_procesos", None)
                auth.avisar(f"Guardaste {len(validos)} proceso(s). Ahora define qué saberes necesita cada uno.")
                ir(3)
    navegacion(siguiente=False)

# ---------------------------------------------------------------------------
# d) Saberes de cada proceso, ligados a sus pasos
# ---------------------------------------------------------------------------
elif paso == 3:
    lista = repositorio.listar_procesos(conn)
    if not lista:
        st.info("Primero crea los procesos.")
    borradores = st.session_state.setdefault("cfg_saberes", {})
    for pr in lista:
        pasos = repositorio.listar_actividades(conn, pr["id"])
        ligados = {s["codigo"] for a in pasos for s in repositorio.saberes_de_actividad(conn, a["id"])}
        with st.expander(f"{pr['nombre']} · {len(pasos)} pasos · {len(ligados)} saberes ligados",
                         expanded=pr["id"] in borradores or not ligados):
            if st.button("✨ Sugerir saberes", key=f"cfg_sugerir_saberes_{pr['id']}"):
                resp = llamar_ia("sugerir_saberes", {"nombre": pr["nombre"], "descripcion": pr["descripcion"],
                                                     "actividades": [{"orden": a["orden"], "nombre": a["nombre"],
                                                                      "descripcion": a["descripcion"]} for a in pasos]})
                if not resp or not resp.get("saberes"):
                    st.warning("La IA no pudo sugerir saberes ahora. Escríbelos en la tabla.")
                else:
                    borradores[pr["id"]] = [{"nombre": s["nombre"], "componente": s.get("componente", "humano"),
                                             "criticidad": int(s.get("criticidad", 3)),
                                             "horas_aprendizaje": float(s.get("horas_aprendizaje", 0)),
                                             "dias_parada": float(s.get("dias_parada", 0)),
                                             "pasos": ", ".join(str(o) for o in s.get("actividades", []))}
                                            for s in resp["saberes"]]
                    st.rerun()
            st.caption("Pasos: " + " · ".join(f"{a['orden']}. {a['nombre']}" for a in pasos))
            tabla = pd.DataFrame(borradores.get(pr["id"]) or [],
                                 columns=["nombre", "componente", "criticidad", "horas_aprendizaje", "dias_parada", "pasos"])
            editado = st.data_editor(tabla, num_rows="dynamic", key=f"cfg_saberes_tabla_{pr['id']}", width="stretch",
                                     column_config={
                                         "nombre": "Saber (verbo + qué)",
                                         "componente": st.column_config.SelectboxColumn(
                                             "Tipo", options=list(config.COMPONENTES_CORTO)),
                                         "criticidad": st.column_config.NumberColumn("Criticidad (1-5)", min_value=1, max_value=5),
                                         "horas_aprendizaje": st.column_config.NumberColumn("Horas para aprenderlo", min_value=0),
                                         "dias_parada": st.column_config.NumberColumn("Días frenados si se pierde", min_value=0),
                                         "pasos": st.column_config.TextColumn("Pasos (números, ej. 1, 3)")})
            if st.button("💾 Guardar saberes y ligarlos", key=f"cfg_guardar_saberes_{pr['id']}", type="primary"):
                creados = 0
                orden_a_id = {a["orden"]: a["id"] for a in pasos}
                try:
                    for fila in editado.to_dict("records"):
                        if len(str(fila.get("nombre") or "").strip()) < 3:
                            continue
                        sid = repositorio.crear_saber(conn, yo, {
                            "nombre": str(fila["nombre"]).strip(), "area": pr["area"],
                            "componente": fila.get("componente") if fila.get("componente") in config.COMPONENTES_CORTO else "humano",
                            "criticidad": int(fila.get("criticidad") or 3),
                            "horas_aprendizaje": float(fila.get("horas_aprendizaje") or 0),
                            "dias_parada": float(fila.get("dias_parada") or 0)})
                        creados += 1
                        for texto in str(fila.get("pasos") or "").replace(";", ",").split(","):
                            if texto.strip().isdigit() and int(texto) in orden_a_id:
                                repositorio.ligar_saber(conn, yo, orden_a_id[int(texto)], sid)
                except (repositorio.ErrorSIGCI, ValueError) as e:
                    st.error(str(e))
                else:
                    borradores.pop(pr["id"], None)
                    auth.avisar(f"Guardaste {creados} saber(es) de «{pr['nombre']}» y los ligaste a sus pasos.")
                    st.rerun()
    st.caption("También puedes ligar saberes que ya existen a cada paso desde la página «Procesos».")
    navegacion()

# ---------------------------------------------------------------------------
# e) Personas y su nivel en cada saber
# ---------------------------------------------------------------------------
else:
    personas = repositorio.listar_personas(conn)
    saberes = repositorio.listar_saberes(conn)
    c1, c2 = st.columns(2)
    with c1, st.form("cfg_persona", clear_on_submit=True):
        st.markdown("**Registrar una persona**")
        p_nombre = st.text_input("Nombre *", key="cfg_p_nombre")
        p_cargo = st.text_input("Cargo", key="cfg_p_cargo")
        p_area = st.text_input("Área", key="cfg_p_area")
        p_rol = st.selectbox("Rol", ["colaborador", "responsable"], key="cfg_p_rol",
                             format_func=lambda r: r.capitalize())
        p_pin = st.text_input("PIN de 4 números *", type="password", max_chars=4, key="cfg_p_pin")
        if st.form_submit_button("Registrar persona"):
            try:
                repositorio.crear_persona(conn, yo, {"nombre": p_nombre, "cargo": p_cargo.strip() or None,
                                                     "area": p_area.strip() or None, "rol": p_rol, "pin": p_pin})
            except repositorio.ErrorSIGCI as e:
                st.error(str(e))
            else:
                auth.avisar(f"{p_nombre.strip()} quedó registrada. Al entrar por primera vez verá el pacto.")
                st.rerun()
    with c2, st.form("cfg_nivel"):
        st.markdown("**¿Qué tan bien sabe cada persona cada saber?**")
        if not personas or not saberes:
            st.caption("Registra primero personas y saberes.")
            st.form_submit_button("Guardar nivel", disabled=True)
        else:
            nombres_p = {p["id"]: p["nombre"] for p in personas}
            nombres_s = {s["id"]: f"{s['codigo']} · {s['nombre']}" for s in saberes}
            persona_id = st.selectbox("Persona", list(nombres_p), format_func=nombres_p.get, key="cfg_n_persona")
            saber_id = st.selectbox("Saber", list(nombres_s), format_func=nombres_s.get, key="cfg_n_saber")
            nivel = st.selectbox("Nivel", list(config.ESCALA_DOMINIO), index=2, key="cfg_n_nivel",
                                 format_func=lambda n: f"{n} · {config.ESCALA_DOMINIO[n]}", help=config.AYUDA_DOMINIO)
            if st.form_submit_button("Guardar nivel"):
                try:
                    repositorio.asignar_dominio(conn, yo, saber_id, persona_id, nivel)
                except repositorio.ErrorSIGCI as e:
                    st.error(str(e))
                else:
                    auth.avisar(f"Nivel de {nombres_p[persona_id]} guardado.")
                    st.rerun()
    dominios = repositorio.listar_dominios(conn)
    if dominios:
        codigos = {s["id"]: s["codigo"] for s in saberes}
        matriz = pd.DataFrame([{"Persona": d["persona_nombre"], "Saber": codigos.get(d["saber_id"], "?"),
                                "Nivel": d["nivel"]} for d in dominios])
        st.dataframe(matriz.pivot_table(index="Persona", columns="Saber", values="Nivel", aggfunc="max").astype(object).fillna("—"),
                     width="stretch")
    navegacion(siguiente=False)
    if st.button("✅ Terminar", type="primary", key="cfg_terminar"):
        st.session_state["cfg_paso"] = 0
        auth.avisar("¡Listo! Tu empresa quedó configurada. Revisa el mapa en «Procesos» y crea los primeros relevos.")
        # «Procesos» es una pestaña del Panel (no una página de la navegación): el Panel la abre al recargar.
        st.session_state["_panel_ir_a"] = "🗺️ Procesos"
        st.rerun()
