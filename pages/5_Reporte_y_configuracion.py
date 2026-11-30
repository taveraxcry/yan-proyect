"""Página 5 — Reporte PDF, copia de seguridad, configuración y bitácora (solo responsable)."""
from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core import bitacora, calculos, config, db, reporte_pdf, repositorio, respaldo  # noqa: E402
from seed.piloto_cafe import cargar_piloto  # noqa: E402

st.set_page_config(page_title="Reporte y configuración — SIGCI", page_icon="📄", layout="wide")


@st.cache_resource
def _obtener_conexion():
    conn = db.conectar()
    cargar_piloto(conn)
    return conn


def _verificar_responsable() -> int:
    persona_id = st.session_state.get("persona_id")
    rol = st.session_state.get("rol")
    if not persona_id:
        st.warning("Debes iniciar sesión en la página principal para acceder a esta sección.")
        st.stop()
    if rol != "responsable":
        st.error("Esta sección es exclusiva para usuarios con rol de **responsable**.")
        st.stop()
    return int(persona_id)


conn = _obtener_conexion()
actor_id = _verificar_responsable()

st.title("Reporte y configuración")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")

tab_reporte, tab_empresa, tab_personas, tab_bitacora = st.tabs(
    ["📄 Reporte y respaldo", "🏢 Empresa", "👥 Personas", "📜 Bitácora"]
)

# ---------------------------------------------------------------------------
# Tab 1: Reporte PDF y Copia de seguridad (.zip)
# ---------------------------------------------------------------------------
with tab_reporte:
    st.subheader("Reporte ejecutivo y de auditoría (PDF)")
    st.write(
        "Genera el documento PDF con los 4 indicadores, el inventario de saberes, "
        "la verificación de huellas SHA-256 de las evidencias, la bitácora completa y las líneas de firma."
    )

    if st.button("Generar PDF", type="primary"):
        with st.spinner("Generando reporte PDF y verificando huellas..."):
            pdf_bytes = reporte_pdf.generar_pdf(conn, actor_id)
        st.session_state["ultimo_pdf_sigci"] = pdf_bytes
        st.session_state["ultimo_pdf_nombre"] = f"reporte_sigci_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
        st.success("Reporte PDF generado correctamente y registrado en la bitácora.")

    if "ultimo_pdf_sigci" in st.session_state:
        st.download_button(
            label="⬇️ Descargar reporte PDF",
            data=st.session_state["ultimo_pdf_sigci"],
            file_name=st.session_state.get("ultimo_pdf_nombre", "reporte_sigci.pdf"),
            mime="application/pdf",
        )

    st.divider()

    st.subheader("Copia de seguridad completa (.zip)")
    st.write("Incluye la base de datos `sigci.db` y todos los archivos de `evidencias/`.")
    if st.button("Preparar copia de seguridad (.zip)"):
        with st.spinner("Empaquetando base de datos y evidencias..."):
            zip_bytes = respaldo.exportar_zip()
        st.session_state["ultimo_zip_sigci"] = zip_bytes
        st.session_state["ultimo_zip_nombre"] = f"respaldo_sigci_{datetime.now().strftime('%Y%m%d_%H%M')}.zip"
        st.success("Copia de seguridad lista para descargar.")

    if "ultimo_zip_sigci" in st.session_state:
        st.download_button(
            label="⬇️ Descargar copia de seguridad (.zip)",
            data=st.session_state["ultimo_zip_sigci"],
            file_name=st.session_state.get("ultimo_zip_nombre", "respaldo_sigci.zip"),
            mime="application/zip",
        )

# ---------------------------------------------------------------------------
# Tab 2: Datos de la empresa
# ---------------------------------------------------------------------------
with tab_empresa:
    st.subheader("Datos de la empresa")
    empresa = repositorio.obtener_empresa(conn)
    if not empresa:
        st.info("Aún no hay una empresa registrada en la base de datos.")
    else:
        with st.form("form_empresa"):
            nombre = st.text_input("Nombre de la empresa", value=empresa.get("nombre") or "")
            sector = st.text_input("Sector", value=empresa.get("sector") or "")
            c1, c2, c3 = st.columns(3)
            with c1:
                num_empleados = st.number_input(
                    "Número de empleados",
                    min_value=1,
                    step=1,
                    value=int(empresa.get("num_empleados") or 1),
                )
            with c2:
                valor_hora = st.number_input(
                    "Valor hora (COP)",
                    min_value=0.0,
                    step=1000.0,
                    value=float(empresa.get("valor_hora") or 25000.0),
                )
            with c3:
                costo_dia_parada = st.number_input(
                    "Costo día de parada (COP)",
                    min_value=0.0,
                    step=50000.0,
                    value=float(empresa.get("costo_dia_parada") or 1500000.0),
                )

            st.caption(
                f"Valores actuales formateados: hora {calculos.formato_pesos(valor_hora)} · "
                f"día de parada {calculos.formato_pesos(costo_dia_parada)}"
            )
            guardar_emp = st.form_submit_button("Guardar cambios", type="primary")
            if guardar_emp:
                if not nombre.strip():
                    st.error("El nombre de la empresa es obligatorio.")
                else:
                    try:
                        repositorio.actualizar_empresa(
                            conn,
                            actor_id,
                            {
                                "nombre": nombre.strip(),
                                "sector": sector.strip(),
                                "num_empleados": int(num_empleados),
                                "valor_hora": float(valor_hora),
                                "costo_dia_parada": float(costo_dia_parada),
                            },
                        )
                        st.success("Datos de la empresa actualizados y registrados en la bitácora.")
                        st.rerun()
                    except repositorio.ErrorSIGCI as exc:
                        st.error(str(exc))

# ---------------------------------------------------------------------------
# Tab 3: Personas y autorización de datos (Ley 1581 de 2012)
# ---------------------------------------------------------------------------
with tab_personas:
    st.subheader("Personas del equipo")
    personas = repositorio.listar_personas(conn, solo_activas=False)
    if personas:
        tabla_p = pd.DataFrame(
            [
                {
                    "Nombre": p["nombre"],
                    "Cargo": p.get("cargo") or "—",
                    "Área": p.get("area") or "—",
                    "Rol": "Responsable" if p["rol"] == "responsable" else "Colaborador",
                    "Autoriza datos (Ley 1581)": "Sí" if p["autoriza_datos"] else "No",
                    "Estado": "Activo" if p["activo"] else "Inactivo",
                }
                for p in personas
            ]
        )
        st.dataframe(tabla_p, width="stretch", hide_index=True)
    else:
        st.info("No hay personas registradas.")

    st.divider()
    col_nueva, col_corregir = st.columns(2)

    with col_nueva:
        st.markdown("#### Registrar nueva persona")
        with st.form("form_nueva_persona", clear_on_submit=True):
            p_nombre = st.text_input("Nombre completo *")
            p_cargo = st.text_input("Cargo")
            p_area = st.text_input("Área")
            p_rol = st.selectbox("Rol", options=["colaborador", "responsable"], format_func=lambda r: "Responsable" if r == "responsable" else "Colaborador")
            p_pin = st.text_input("PIN de 4 dígitos *", max_chars=4, type="password")
            p_autoriza = st.checkbox(
                "Autoriza el tratamiento de sus datos personales (Ley 1581 de 2012)",
                value=False,
            )
            if st.form_submit_button("Crear persona", type="primary"):
                try:
                    repositorio.crear_persona(
                        conn,
                        actor_id,
                        {
                            "nombre": p_nombre,
                            "cargo": p_cargo.strip() or None,
                            "area": p_area.strip() or None,
                            "rol": p_rol,
                            "pin": p_pin,
                            "autoriza_datos": p_autoriza,
                        },
                    )
                    st.success(f"Persona **{p_nombre.strip()}** creada correctamente.")
                    st.rerun()
                except repositorio.ErrorSIGCI as exc:
                    st.error(str(exc))

    with col_corregir:
        st.markdown("#### Corregir persona existente")
        if not personas:
            st.info("Registra primero una persona.")
        else:
            opciones = {p["id"]: f"{p['nombre']} ({p['rol']})" for p in personas}
            sel_id = st.selectbox("Selecciona una persona", options=list(opciones.keys()), format_func=lambda i: opciones[i])
            sel = next(p for p in personas if p["id"] == sel_id)

            with st.form("form_corregir_persona"):
                e_nombre = st.text_input("Nombre", value=sel["nombre"])
                e_cargo = st.text_input("Cargo", value=sel.get("cargo") or "")
                e_area = st.text_input("Área", value=sel.get("area") or "")
                e_rol = st.selectbox(
                    "Rol",
                    options=["colaborador", "responsable"],
                    index=0 if sel["rol"] == "colaborador" else 1,
                    format_func=lambda r: "Responsable" if r == "responsable" else "Colaborador",
                )
                e_autoriza = st.checkbox(
                    "Autoriza tratamiento de datos (Ley 1581 de 2012)",
                    value=bool(sel["autoriza_datos"]),
                )
                e_activo = st.checkbox("Persona activa", value=bool(sel["activo"]))
                e_pin_nuevo = st.text_input("Nuevo PIN de 4 dígitos (opcional, dejar vacío para mantener)", max_chars=4, type="password")

                if st.form_submit_button("Corregir datos"):
                    try:
                        datos_act = {
                            "nombre": e_nombre.strip(),
                            "cargo": e_cargo.strip() or None,
                            "area": e_area.strip() or None,
                            "rol": e_rol,
                            "autoriza_datos": e_autoriza,
                            "activo": e_activo,
                        }
                        if e_pin_nuevo.strip():
                            datos_act["pin"] = e_pin_nuevo.strip()
                        repositorio.actualizar_persona(conn, actor_id, sel_id, datos_act)
                        st.success("Cambios guardados y registrados en la bitácora.")
                        st.rerun()
                    except repositorio.ErrorSIGCI as exc:
                        st.error(str(exc))

# ---------------------------------------------------------------------------
# Tab 4: Bitácora completa (solo lectura)
# ---------------------------------------------------------------------------
with tab_bitacora:
    st.subheader("Bitácora de auditoría (solo lectura)")
    st.caption("Todas las operaciones quedan registradas de forma inmutable.")

    todas = bitacora.listar(conn)
    if not todas:
        st.info("No hay registros en la bitácora.")
    else:
        entidades = sorted({e["entidad"] for e in todas})
        acciones = sorted({e["accion"] for e in todas})
        personas_b = sorted({e.get("persona_nombre") or "Sistema" for e in todas})

        f1, f2, f3 = st.columns(3)
        with f1:
            filtro_entidad = st.selectbox("Entidad", options=["Todas", *entidades])
        with f2:
            filtro_accion = st.selectbox("Acción", options=["Todas", *acciones])
        with f3:
            filtro_persona = st.selectbox("Persona", options=["Todas", *personas_b])

        filtradas = [
            e
            for e in todas
            if (filtro_entidad == "Todas" or e["entidad"] == filtro_entidad)
            and (filtro_accion == "Todas" or e["accion"] == filtro_accion)
            and (filtro_persona == "Todas" or (e.get("persona_nombre") or "Sistema") == filtro_persona)
        ]

        st.caption(f"Mostrando {len(filtradas)} de {len(todas)} registros.")
        tabla_b = pd.DataFrame(
            [
                {
                    "ID": e["id"],
                    "Fecha y hora": e["fecha_hora"],
                    "Persona": e.get("persona_nombre") or "Sistema",
                    "Acción": e["accion"],
                    "Entidad": e["entidad"],
                    "ID entidad": e.get("entidad_id") if e.get("entidad_id") is not None else "—",
                    "Detalle": json.dumps(e.get("detalle") or {}, ensure_ascii=False),
                }
                for e in filtradas
            ]
        )
        st.dataframe(tabla_b, width="stretch", hide_index=True)
