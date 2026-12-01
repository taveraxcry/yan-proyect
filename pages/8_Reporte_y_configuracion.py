"""Página 8 — Reporte PDF, certificados de mentoría, respaldo y configuración (solo responsable)."""
from __future__ import annotations

import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core import (  # noqa: E402
    auth,
    bitacora,
    calculos,
    certificado,
    config,
    ia,
    reporte_pdf,
    repositorio,
    respaldo,
)

nombre_app = getattr(config, "NOMBRE_APP", "Relevo")

auth.requerir_sesion("responsable")
conn = auth.conexion()
actor_id = int(st.session_state["persona_id"])

st.title(f"📄 Reporte y configuración — {nombre_app}")
if repositorio.es_piloto(conn):
    st.caption(f"🏷️ {config.ETIQUETA_PILOTO}")
auth.mostrar_aviso()

tab_reporte, tab_empresa, tab_personas, tab_bitacora = st.tabs(
    ["📄 Reporte y respaldo", "🏢 Empresa", "👥 Personas", "📜 Bitácora"]
)

# ---------------------------------------------------------------------------
# Tab 1: Reporte PDF, Certificados de Mentor y Copia de seguridad (.zip)
# ---------------------------------------------------------------------------
with tab_reporte:
    st.subheader("Reporte ejecutivo y de auditoría (PDF)")
    st.write(
        "Genera el documento PDF con índice, los 4 indicadores, análisis por componente, "
        "gráfica de capital en riesgo, inventario, verificación SHA-256 de evidencias, "
        "bitácora legible en hora de Colombia y líneas de firma."
    )

    if st.button("Generar PDF", type="primary"):
        try:
            with st.spinner("Generando reporte PDF y verificando huellas..."):
                pdf_bytes = reporte_pdf.generar_pdf(conn, actor_id)
            st.session_state["ultimo_pdf_sigci"] = pdf_bytes
            st.session_state["ultimo_pdf_nombre"] = f"reporte_{nombre_app.lower()}_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf"
            st.success("Reporte PDF generado correctamente y registrado en la bitácora.")
        except Exception as exc:
            auth.mostrar_error_inesperado(exc)

    if "ultimo_pdf_sigci" in st.session_state:
        st.download_button(
            label="⬇️ Descargar reporte PDF",
            data=st.session_state["ultimo_pdf_sigci"],
            file_name=st.session_state.get("ultimo_pdf_nombre", "reporte_relevo.pdf"),
            mime="application/pdf",
        )

    st.divider()

    # Certificados de mentoría (si existen relevos completados)
    st.subheader("Certificados de mentoría (PDF)")
    try:
        relevos_comp = conn.execute(
            """
            SELECT r.id, s.codigo AS saber_codigo, s.nombre AS saber_nombre,
                   pm.nombre AS mentor_nombre, pa.nombre AS aprendiz_nombre
            FROM relevo r
            JOIN saber s ON s.id = r.saber_id
            JOIN persona pm ON pm.id = r.mentor_id
            JOIN persona pa ON pa.id = r.aprendiz_id
            WHERE r.estado = 'completado'
            ORDER BY r.id DESC
            """
        ).fetchall()
        relevos_comp = [dict(r) for r in relevos_comp]
    except Exception:
        relevos_comp = []

    if not relevos_comp:
        st.info("Cuando se complete un relevo, aquí podrás descargar el Certificado de Mentoría en PDF.")
    else:
        opciones_rel = {
            r["id"]: f"Relevo #{r['id']} · {r['saber_codigo']} · Mentor: {r['mentor_nombre']} → Aprendiz: {r['aprendiz_nombre']}"
            for r in relevos_comp
        }
        rel_sel = st.selectbox("Selecciona un relevo completado", list(opciones_rel), format_func=opciones_rel.get)
        if st.button("Generar certificado de mentoría"):
            try:
                cert_bytes = certificado.generar_certificado_relevo(conn, rel_sel)
                st.session_state["ultimo_cert_pdf"] = cert_bytes
                st.session_state["ultimo_cert_nombre"] = f"certificado_mentor_relevo_{rel_sel}.pdf"
                st.success("Certificado generado correctamente.")
            except Exception as exc:
                auth.mostrar_error_inesperado(exc)
        if "ultimo_cert_pdf" in st.session_state:
            st.download_button(
                label="⬇️ Descargar certificado PDF",
                data=st.session_state["ultimo_cert_pdf"],
                file_name=st.session_state.get("ultimo_cert_nombre", "certificado_mentor.pdf"),
                mime="application/pdf",
            )

    st.divider()

    st.subheader("Copia de seguridad completa (.zip)")
    st.write("Incluye la base de datos `sigci.db` y todos los archivos de `evidencias/`.")
    if st.button("Preparar copia de seguridad (.zip)"):
        try:
            with st.spinner("Empaquetando base de datos y evidencias..."):
                zip_bytes = respaldo.exportar_zip()
            st.session_state["ultimo_zip_sigci"] = zip_bytes
            st.session_state["ultimo_zip_nombre"] = f"respaldo_{nombre_app.lower()}_{datetime.now().strftime('%Y%m%d_%H%M')}.zip"
            st.success("Copia de seguridad lista para descargar.")
        except Exception as exc:
            auth.mostrar_error_inesperado(exc)

    if "ultimo_zip_sigci" in st.session_state:
        st.download_button(
            label="⬇️ Descargar copia de seguridad (.zip)",
            data=st.session_state["ultimo_zip_sigci"],
            file_name=st.session_state.get("ultimo_zip_nombre", "respaldo_relevo.zip"),
            mime="application/zip",
        )

# ---------------------------------------------------------------------------
# Tab 2: Datos de la empresa (incluye porcentaje_bono si existe)
# ---------------------------------------------------------------------------
with tab_empresa:
    st.subheader("Datos de la empresa")
    empresa = repositorio.obtener_empresa(conn)
    if not empresa:
        st.info("Aún no hay una empresa registrada en la base de datos.")
    else:
        tiene_bono = "porcentaje_bono" in empresa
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

            porcentaje_bono_pct = 5.0
            if tiene_bono:
                porcentaje_bono_pct = st.number_input(
                    "Porcentaje de bono al mentor sobre el riesgo eliminado (%)",
                    min_value=0.0,
                    max_value=50.0,
                    step=0.5,
                    value=float(empresa.get("porcentaje_bono") or 0.05) * 100.0,
                )

            st.caption(
                f"Valores formateados: hora {calculos.formato_pesos(valor_hora)} · "
                f"día de parada {calculos.formato_pesos(costo_dia_parada)}"
                + (f" · bono {calculos.formato_porcentaje(porcentaje_bono_pct)}" if tiene_bono else "")
            )

            st.divider()
            estado_ia_actual = ia.estado()
            if estado_ia_actual.get("disponible"):
                st.caption("🟢 **IA en línea conectada** (Groq activo).")
            else:
                st.caption("⚪ **IA en línea pendiente de clave** (opcional: pega tu clave gratuita de Groq para activar respuestas con IA en línea).")
            groq_key_input = st.text_input(
                "Clave de IA en línea (Groq API Key, opcional)",
                value=empresa.get("groq_api_key") or "",
                type="password",
                placeholder="gsk_...",
                help="Obtén una clave gratuita en console.groq.com/keys. También puedes ponerla en .streamlit/secrets.toml o como variable GROQ_API_KEY.",
            )

            if st.form_submit_button("Guardar cambios", type="primary"):
                if not nombre.strip():
                    st.error("El nombre de la empresa es obligatorio.")
                else:
                    try:
                        datos_emp = {
                            "nombre": nombre.strip(),
                            "sector": sector.strip(),
                            "num_empleados": int(num_empleados),
                            "valor_hora": float(valor_hora),
                            "costo_dia_parada": float(costo_dia_parada),
                            "groq_api_key": groq_key_input.strip(),
                        }
                        if tiene_bono:
                            datos_emp["porcentaje_bono"] = float(porcentaje_bono_pct) / 100.0
                        repositorio.actualizar_empresa(conn, actor_id, datos_emp)
                        auth.avisar("Datos de la empresa actualizados y registrados en la bitácora.")
                        st.rerun()
                    except (repositorio.ErrorSIGCI, ValueError) as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        auth.mostrar_error_inesperado(exc)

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
                    "Pacto": ("Aceptado" if p.get("acepta_pacto") else "Pendiente") if "acepta_pacto" in p else "—",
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
        with st.form("form_nueva_persona", clear_on_submit=False):
            p_nombre = st.text_input("Nombre completo *")
            p_cargo = st.text_input("Cargo")
            p_area = st.text_input("Área")
            p_rol = st.selectbox(
                "Rol",
                options=["colaborador", "responsable"],
                format_func=lambda r: "Responsable" if r == "responsable" else "Colaborador",
            )
            p_pin = st.text_input("PIN de 4 dígitos *", max_chars=4, type="password")
            p_autoriza = st.checkbox(
                "Autoriza el tratamiento de sus datos personales (Ley 1581 de 2012)",
                value=False,
            )
            if st.form_submit_button("Crear persona", type="primary"):
                nombres_existentes = {p["nombre"].strip().lower() for p in personas}
                if p_nombre.strip().lower() in nombres_existentes:
                    st.error(
                        f"Ya existe una persona registrada con el nombre «{p_nombre.strip()}». "
                        "Agrega el apellido o un distintivo para diferenciarla al entrar."
                    )
                else:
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
                        auth.avisar(f"Persona {p_nombre.strip()} creada correctamente.")
                        st.rerun()
                    except (repositorio.ErrorSIGCI, ValueError) as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        auth.mostrar_error_inesperado(exc)

    with col_corregir:
        st.markdown("#### Corregir persona existente")
        if not personas:
            st.info("Registra primero una persona.")
        else:
            opciones = {
                p["id"]: f"{p['nombre']} ({'Responsable' if p['rol'] == 'responsable' else 'Colaborador'})"
                for p in personas
            }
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
                e_pin_nuevo = st.text_input(
                    "Nuevo PIN de 4 dígitos (opcional, dejar vacío para mantener)",
                    max_chars=4,
                    type="password",
                )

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
                        if sel_id == actor_id and (e_rol != "responsable" or not e_activo):
                            auth.cerrar_sesion()
                            st.rerun()
                        auth.avisar("Cambios de persona guardados y registrados en la bitácora.")
                        st.rerun()
                    except (repositorio.ErrorSIGCI, ValueError) as exc:
                        st.error(str(exc))
                    except Exception as exc:
                        auth.mostrar_error_inesperado(exc)

# ---------------------------------------------------------------------------
# Tab 4: Bitácora completa (solo lectura)
# ---------------------------------------------------------------------------
with tab_bitacora:
    st.subheader("Bitácora de auditoría (solo lectura)")
    st.caption("Todas las operaciones quedan registradas de forma inmutable en hora de Colombia.")

    todas = bitacora.listar(conn)
    if not todas:
        st.info("No hay registros en la bitácora.")
    else:
        entidades = sorted({e["entidad"] for e in todas})
        acciones_b = sorted({e["accion"] for e in todas})
        personas_b = sorted({e.get("persona_nombre") or "Sistema" for e in todas})

        f1, f2, f3 = st.columns(3)
        with f1:
            filtro_entidad = st.selectbox("Entidad", options=["Todas", *entidades])
        with f2:
            filtro_accion = st.selectbox("Acción", options=["Todas", *acciones_b])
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
                    "Fecha y hora (Colombia)": calculos.formato_fecha(e["fecha_hora"]),
                    "Persona": e.get("persona_nombre") or "Sistema",
                    "Acción": e["accion"],
                    "Entidad": e["entidad"],
                    "Descripción": bitacora.describir(e),
                }
                for e in filtradas
            ]
        )
        st.dataframe(tabla_b, width="stretch", hide_index=True)
