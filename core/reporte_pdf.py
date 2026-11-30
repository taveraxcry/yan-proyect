"""Generación de reporte ejecutivo y de auditoría en PDF con fpdf2.

Incluye:
1. Portada con empresa, fecha y quién lo generó.
2. Los 4 indicadores del balance (declarado y verificado).
3. Inventario de saberes con solidez declarada y verificada, riesgo y capital en riesgo.
4. Evidencias y bitácora completa con huella SHA-256, marcando en rojo
   "HUELLA NO COINCIDE" las que fallen `evidencias.verificar_huella`.
5. Líneas de firma del responsable y fecha.
6. Pie "Datos ilustrativos" en cada página.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from fpdf import FPDF

from core import bitacora, calculos, config, evidencias, repositorio

_RGB_PRIMARIO = (0, 128, 128)      # #008080
_RGB_ACENTO = (229, 169, 60)       # #E5A93C
_RGB_TEXTO = (10, 37, 64)          # #0A2540
_RGB_ROJO = (211, 47, 47)          # #D32F2F
_RGB_AMARILLO = (245, 124, 0)      # #F57C00
_RGB_VERDE = (56, 142, 60)         # #388E3C
_RGB_GRIS = (100, 116, 139)
_RGB_FONDO_SUAVE = (244, 248, 249)

_SEMAFORO_RGB = {
    "rojo": _RGB_ROJO,
    "amarillo": _RGB_AMARILLO,
    "verde": _RGB_VERDE,
}

_CANDIDATOS_FUENTE = (
    # Windows
    (
        Path("C:/Windows/Fonts/arial.ttf"),
        Path("C:/Windows/Fonts/arialbd.ttf"),
        Path("C:/Windows/Fonts/ariali.ttf"),
    ),
    (
        Path("C:/Windows/Fonts/calibri.ttf"),
        Path("C:/Windows/Fonts/calibrib.ttf"),
        Path("C:/Windows/Fonts/calibrii.ttf"),
    ),
    # Linux
    (
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf"),
    ),
    (
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf"),
        Path("/usr/share/fonts/truetype/liberation/LiberationSans-Italic.ttf"),
    ),
)


class _PDFSIGCI(FPDF):
    def __init__(self, nombre_empresa: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self.nombre_empresa = nombre_empresa
        self.familia = "Helvetica"
        self.set_auto_page_break(auto=True, margin=18)
        self.alias_nb_pages()
        self._configurar_fuente()

    def _configurar_fuente(self) -> None:
        for regular, bold, italic in _CANDIDATOS_FUENTE:
            if regular.is_file():
                self.add_font("SIGCI", "", str(regular))
                self.add_font("SIGCI", "B", str(bold if bold.is_file() else regular))
                self.add_font("SIGCI", "I", str(italic if italic.is_file() else regular))
                self.familia = "SIGCI"
                return

    def texto_seguro(self, texto: Any) -> str:
        s = "" if texto is None else str(texto)
        if self.familia == "SIGCI":
            return s
        return s.encode("latin-1", "replace").decode("latin-1")

    def header(self) -> None:
        if self.page_no() == 1:
            return
        self.set_font(self.familia, "I", 8)
        self.set_text_color(*_RGB_GRIS)
        self.cell(
            0,
            6,
            self.texto_seguro(f"SIGCI — Reporte de Capital Intelectual · {self.nombre_empresa}"),
            align="L",
            new_x="LMARGIN",
            new_y="NEXT",
        )
        self.set_draw_color(*_RGB_PRIMARIO)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.ln(3)

    def footer(self) -> None:
        self.set_y(-14)
        self.set_draw_color(210, 220, 226)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.set_font(self.familia, "I", 8)
        self.set_text_color(*_RGB_GRIS)
        self.cell(0, 6, self.texto_seguro(config.ETIQUETA_PILOTO), align="L")
        self.set_x(self.l_margin)
        self.cell(0, 6, self.texto_seguro(f"Página {self.page_no()} / {{nb}}"), align="R")

    def titulo_seccion(self, titulo: str) -> None:
        self.ln(3)
        self.set_font(self.familia, "B", 13)
        self.set_text_color(*_RGB_PRIMARIO)
        self.cell(0, 8, self.texto_seguro(titulo), new_x="LMARGIN", new_y="NEXT")
        self.set_draw_color(*_RGB_ACENTO)
        self.set_line_width(0.6)
        self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        self.set_line_width(0.2)
        self.ln(3)
        self.set_text_color(*_RGB_TEXTO)


def _listar_evidencias(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    filas = conn.execute(
        """
        SELECT e.*, p.nombre AS subido_por_nombre, s.codigo AS saber_codigo
        FROM evidencia e
        LEFT JOIN persona p ON p.id = e.subido_por
        LEFT JOIN saber s ON s.id = e.saber_id
        ORDER BY e.id ASC
        """
    ).fetchall()
    return [dict(r) for r in filas]


def _resumen_detalle(detalle: Any) -> str:
    if not detalle:
        return ""
    if isinstance(detalle, str):
        try:
            detalle = json.loads(detalle)
        except Exception:
            return detalle[:120]
    if not isinstance(detalle, dict):
        return str(detalle)[:120]
    partes: list[str] = []
    if detalle.get("despues"):
        partes.append(f"después={json.dumps(detalle['despues'], ensure_ascii=False)}")
    if detalle.get("antes"):
        partes.append(f"antes={json.dumps(detalle['antes'], ensure_ascii=False)}")
    if detalle.get("nota"):
        partes.append(f"nota={detalle['nota']}")
    texto = " | ".join(partes)
    return texto[:160] + ("..." if len(texto) > 160 else "")


def generar_pdf(conn: sqlite3.Connection, persona_id: int | None) -> bytes:
    """Genera el reporte completo de SIGCI en bytes PDF y registra el evento en la bitácora."""
    empresa = repositorio.obtener_empresa(conn) or {
        "nombre": "Empresa sin configurar",
        "sector": "",
        "num_empleados": 0,
        "valor_hora": 0,
        "costo_dia_parada": 0,
    }
    generador = repositorio.obtener_persona(conn, persona_id) if persona_id else None
    nombre_generador = generador["nombre"] if generador else "Sistema"
    cargo_generador = (generador.get("cargo") or "") if generador else ""
    fecha_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    indicadores = repositorio.balance(conn)
    evaluaciones = repositorio.evaluaciones(conn)
    lista_evidencias = _listar_evidencias(conn)
    evidencias_por_id = {e["id"]: e for e in lista_evidencias}

    # Verifica la integridad de todas las evidencias con archivo en disco.
    estado_huellas: dict[int, bool] = {}
    evidencias_con_alerta = 0
    for ev in lista_evidencias:
        if ev.get("ruta") and ev.get("sha256"):
            ok = evidencias.verificar_huella(ev["ruta"], ev["sha256"])
            estado_huellas[ev["id"]] = ok
            if not ok:
                evidencias_con_alerta += 1

    # 1. Portada
    pdf = _PDFSIGCI(empresa["nombre"])
    pdf.add_page()

    # Banda superior de portada
    pdf.set_fill_color(*_RGB_PRIMARIO)
    pdf.rect(0, 0, pdf.w, 34, style="F")
    pdf.set_y(10)
    pdf.set_font(pdf.familia, "B", 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 10, pdf.texto_seguro("SIGCI — Reporte de Capital Intelectual"), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.familia, "", 10)
    pdf.cell(0, 6, pdf.texto_seguro("Sistema de Gestión del Conocimiento e Indicadores"), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(16)
    pdf.set_text_color(*_RGB_TEXTO)
    pdf.set_font(pdf.familia, "B", 18)
    pdf.cell(0, 10, pdf.texto_seguro(empresa["nombre"]), align="C", new_x="LMARGIN", new_y="NEXT")
    if empresa.get("sector"):
        pdf.set_font(pdf.familia, "", 11)
        pdf.set_text_color(*_RGB_GRIS)
        pdf.cell(0, 7, pdf.texto_seguro(empresa["sector"]), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(8)
    pdf.set_fill_color(*_RGB_FONDO_SUAVE)
    pdf.set_draw_color(*_RGB_PRIMARIO)
    y_caja = pdf.get_y()
    pdf.rect(pdf.l_margin + 15, y_caja, pdf.w - pdf.l_margin - pdf.r_margin - 30, 38, style="DF")
    pdf.set_xy(pdf.l_margin + 20, y_caja + 5)
    pdf.set_text_color(*_RGB_TEXTO)
    pdf.set_font(pdf.familia, "B", 10)
    pdf.cell(45, 7, pdf.texto_seguro("Fecha de generación:"))
    pdf.set_font(pdf.familia, "", 10)
    pdf.cell(0, 7, pdf.texto_seguro(fecha_str), new_x="LMARGIN", new_y="NEXT")

    pdf.set_x(pdf.l_margin + 20)
    pdf.set_font(pdf.familia, "B", 10)
    pdf.cell(45, 7, pdf.texto_seguro("Generado por:"))
    pdf.set_font(pdf.familia, "", 10)
    etiqueta_gen = f"{nombre_generador} ({cargo_generador})" if cargo_generador else nombre_generador
    pdf.cell(0, 7, pdf.texto_seguro(etiqueta_gen), new_x="LMARGIN", new_y="NEXT")

    pdf.set_x(pdf.l_margin + 20)
    pdf.set_font(pdf.familia, "B", 10)
    pdf.cell(45, 7, pdf.texto_seguro("Valor hora / Día parada:"))
    pdf.set_font(pdf.familia, "", 10)
    pdf.cell(
        0,
        7,
        pdf.texto_seguro(
            f"{calculos.formato_pesos(empresa.get('valor_hora', 0))} / "
            f"{calculos.formato_pesos(empresa.get('costo_dia_parada', 0))}"
        ),
        new_x="LMARGIN",
        new_y="NEXT",
    )

    pdf.set_x(pdf.l_margin + 20)
    pdf.set_font(pdf.familia, "B", 10)
    pdf.cell(45, 7, pdf.texto_seguro("Integridad evidencias:"))
    if evidencias_con_alerta > 0:
        pdf.set_font(pdf.familia, "B", 10)
        pdf.set_text_color(*_RGB_ROJO)
        pdf.cell(
            0,
            7,
            pdf.texto_seguro(f"ALERTA: {evidencias_con_alerta} evidencia(s) con HUELLA NO COINCIDE"),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    else:
        pdf.set_font(pdf.familia, "", 10)
        pdf.set_text_color(*_RGB_VERDE)
        pdf.cell(
            0,
            7,
            pdf.texto_seguro(f"Todas las evidencias verificadas correctamente ({len(estado_huellas)})"),
            new_x="LMARGIN",
            new_y="NEXT",
        )

    pdf.set_text_color(*_RGB_TEXTO)
    pdf.ln(14)

    # 2. Los 4 indicadores
    pdf.titulo_seccion("1. Indicadores principales")
    tarjetas = [
        (
            "Conocimiento respaldado (ICC)",
            f"Verificado: {calculos.formato_porcentaje(indicadores['icc_verificado'])}",
            f"Declarado: {calculos.formato_porcentaje(indicadores['icc_declarado'])}",
        ),
        (
            "Dependencias críticas",
            f"Verificadas: {indicadores['dependencias_verificadas']}",
            f"Declaradas: {indicadores['dependencias_declaradas']}",
        ),
        (
            "Capital en riesgo total",
            calculos.formato_pesos(indicadores["capital_riesgo_total"]),
            f"Declarado: {calculos.formato_pesos(indicadores['capital_riesgo_total_declarado'])}",
        ),
        (
            "Ahorro comprobado",
            calculos.formato_pesos(indicadores["ahorro_comprobado"]),
            f"Declarado: {calculos.formato_pesos(indicadores['ahorro_declarado'])}",
        ),
    ]
    ancho_util = pdf.w - pdf.l_margin - pdf.r_margin
    ancho_tarjeta = (ancho_util - 6) / 2
    for idx, (titulo, principal, secundario) in enumerate(tarjetas):
        col = idx % 2
        if col == 0:
            y_fila = pdf.get_y()
        x = pdf.l_margin + col * (ancho_tarjeta + 6)
        pdf.set_fill_color(*_RGB_FONDO_SUAVE)
        pdf.set_draw_color(200, 214, 222)
        pdf.rect(x, y_fila, ancho_tarjeta, 22, style="DF")
        pdf.set_xy(x + 3, y_fila + 2)
        pdf.set_font(pdf.familia, "B", 9)
        pdf.set_text_color(*_RGB_PRIMARIO)
        pdf.cell(ancho_tarjeta - 6, 5, pdf.texto_seguro(titulo))
        pdf.set_xy(x + 3, y_fila + 8)
        pdf.set_font(pdf.familia, "B", 12)
        pdf.set_text_color(*_RGB_TEXTO)
        pdf.cell(ancho_tarjeta - 6, 6, pdf.texto_seguro(principal))
        pdf.set_xy(x + 3, y_fila + 15)
        pdf.set_font(pdf.familia, "", 8.5)
        pdf.set_text_color(*_RGB_GRIS)
        pdf.cell(ancho_tarjeta - 6, 5, pdf.texto_seguro(secundario))
        if col == 1:
            pdf.set_y(y_fila + 26)
    pdf.set_text_color(*_RGB_TEXTO)

    # 3. Inventario de saberes
    pdf.add_page()
    pdf.titulo_seccion("2. Inventario de saberes y capital en riesgo")
    if not evaluaciones:
        pdf.set_font(pdf.familia, "I", 10)
        pdf.cell(0, 8, pdf.texto_seguro("No hay saberes activos registrados."), new_x="LMARGIN", new_y="NEXT")
    else:
        anchos = [19, 63, 14, 21, 21, 18, 34]
        encabezados = ["Código", "Saber", "Crit.", "S. Decl.", "S. Verif.", "Riesgo", "Capital en riesgo"]
        pdf.set_fill_color(*_RGB_PRIMARIO)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font(pdf.familia, "B", 8.5)
        for ancho, enc in zip(anchos, encabezados):
            pdf.cell(ancho, 7, pdf.texto_seguro(enc), border=1, align="C", fill=True)
        pdf.ln()

        pdf.set_font(pdf.familia, "", 8)
        for i, ev in enumerate(evaluaciones):
            if pdf.get_y() > pdf.h - 26:
                pdf.add_page()
                pdf.set_fill_color(*_RGB_PRIMARIO)
                pdf.set_text_color(255, 255, 255)
                pdf.set_font(pdf.familia, "B", 8.5)
                for ancho, enc in zip(anchos, encabezados):
                    pdf.cell(ancho, 7, pdf.texto_seguro(enc), border=1, align="C", fill=True)
                pdf.ln()
                pdf.set_font(pdf.familia, "", 8)

            fondo = i % 2 == 1
            pdf.set_fill_color(*_RGB_FONDO_SUAVE)
            pdf.set_text_color(*_RGB_TEXTO)
            nombre = ev["nombre"] if len(ev["nombre"]) <= 38 else ev["nombre"][:35] + "..."
            riesgo_txt = f"{ev['riesgo_verificado']:.2f}".replace(".", ",")

            pdf.cell(anchos[0], 6.5, pdf.texto_seguro(ev["codigo"]), border=1, align="C", fill=fondo)
            pdf.cell(anchos[1], 6.5, pdf.texto_seguro(nombre), border=1, align="L", fill=fondo)
            pdf.cell(anchos[2], 6.5, str(ev["criticidad"]), border=1, align="C", fill=fondo)
            pdf.cell(
                anchos[3],
                6.5,
                pdf.texto_seguro(calculos.formato_porcentaje(ev["solidez_declarada"])),
                border=1,
                align="R",
                fill=fondo,
            )
            pdf.cell(
                anchos[4],
                6.5,
                pdf.texto_seguro(calculos.formato_porcentaje(ev["solidez_verificada"])),
                border=1,
                align="R",
                fill=fondo,
            )
            rgb_sem = _SEMAFORO_RGB.get(ev["semaforo_verificado"], _RGB_TEXTO)
            pdf.set_text_color(*rgb_sem)
            pdf.set_font(pdf.familia, "B", 8)
            pdf.cell(anchos[5], 6.5, pdf.texto_seguro(riesgo_txt), border=1, align="C", fill=fondo)
            pdf.set_font(pdf.familia, "", 8)
            pdf.set_text_color(*_RGB_TEXTO)
            pdf.cell(
                anchos[6],
                6.5,
                pdf.texto_seguro(calculos.formato_pesos(ev["capital_riesgo"])),
                border=1,
                align="R",
                fill=fondo,
            )
            pdf.ln()

    # 4. Evidencias y Bitácora completa con SHA-256
    pdf.add_page()
    pdf.titulo_seccion("3. Verificación de evidencias (SHA-256)")
    if not lista_evidencias:
        pdf.set_font(pdf.familia, "I", 9.5)
        pdf.cell(0, 7, pdf.texto_seguro("Aún no hay evidencias adjuntas registradas."), new_x="LMARGIN", new_y="NEXT")
    else:
        for ev in lista_evidencias:
            if pdf.get_y() > pdf.h - 30:
                pdf.add_page()
            ev_id = ev["id"]
            ok = estado_huellas.get(ev_id, True)
            pdf.set_font(pdf.familia, "B", 8.5)
            pdf.set_text_color(*_RGB_TEXTO)
            encabezado_ev = (
                f"Evidencia #{ev_id} · {ev.get('tipo_archivo', '')} · "
                f"{ev.get('nombre_original') or '(sin archivo)'} · "
                f"Saber: {ev.get('saber_codigo') or 'sin saber'} · Estado: {ev.get('soporte', '')}"
            )
            pdf.multi_cell(0, 5, pdf.texto_seguro(encabezado_ev), new_x="LMARGIN", new_y="NEXT")

            pdf.set_font(pdf.familia, "", 7.5)
            sha = ev.get("sha256") or "N/A"
            if ev.get("ruta") and ev.get("sha256"):
                if ok:
                    pdf.set_text_color(*_RGB_VERDE)
                    estado_txt = "OK (huella verificada)"
                else:
                    pdf.set_text_color(*_RGB_ROJO)
                    pdf.set_font(pdf.familia, "B", 8)
                    estado_txt = "HUELLA NO COINCIDE"
            else:
                pdf.set_text_color(*_RGB_GRIS)
                estado_txt = "Sin archivo en disco"

            pdf.multi_cell(
                0,
                4.5,
                pdf.texto_seguro(f"   SHA-256: {sha}  |  Verificación: {estado_txt}"),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.set_text_color(*_RGB_TEXTO)
            pdf.ln(1)

    pdf.titulo_seccion("4. Bitácora completa de auditoría")
    entradas = list(reversed(bitacora.listar(conn)))  # orden cronológico ascendente
    if not entradas:
        pdf.set_font(pdf.familia, "I", 9.5)
        pdf.cell(0, 7, pdf.texto_seguro("La bitácora no tiene entradas."), new_x="LMARGIN", new_y="NEXT")
    else:
        for ent in entradas:
            if pdf.get_y() > pdf.h - 26:
                pdf.add_page()
            pdf.set_font(pdf.familia, "B", 8)
            pdf.set_text_color(*_RGB_TEXTO)
            quien = ent.get("persona_nombre") or "Sistema"
            linea = (
                f"#{ent['id']} [{ent['fecha_hora']}] {quien} — "
                f"{ent['accion'].upper()} {ent['entidad']} #{ent.get('entidad_id') or '-'}"
            )
            pdf.multi_cell(0, 4.5, pdf.texto_seguro(linea), new_x="LMARGIN", new_y="NEXT")

            resumen = _resumen_detalle(ent.get("detalle"))
            if resumen:
                pdf.set_font(pdf.familia, "", 7.5)
                pdf.set_text_color(*_RGB_GRIS)
                pdf.multi_cell(0, 4, pdf.texto_seguro(f"   {resumen}"), new_x="LMARGIN", new_y="NEXT")

            if ent.get("entidad") == "evidencia" and ent.get("entidad_id") in evidencias_por_id:
                ev = evidencias_por_id[ent["entidad_id"]]
                sha = ev.get("sha256")
                if sha:
                    ok = estado_huellas.get(ev["id"], True)
                    if ok:
                        pdf.set_font(pdf.familia, "", 7.5)
                        pdf.set_text_color(*_RGB_VERDE)
                        pdf.multi_cell(
                            0,
                            4,
                            pdf.texto_seguro(f"   SHA-256: {sha} [OK]"),
                            new_x="LMARGIN",
                            new_y="NEXT",
                        )
                    else:
                        pdf.set_font(pdf.familia, "B", 8)
                        pdf.set_text_color(*_RGB_ROJO)
                        pdf.multi_cell(
                            0,
                            4.5,
                            pdf.texto_seguro(f"   SHA-256: {sha} [HUELLA NO COINCIDE]"),
                            new_x="LMARGIN",
                            new_y="NEXT",
                        )
            pdf.set_text_color(*_RGB_TEXTO)

    # 5. Líneas de firma
    if pdf.get_y() > pdf.h - 50:
        pdf.add_page()
    pdf.ln(10)
    pdf.titulo_seccion("5. Aprobación y firma")
    pdf.ln(12)
    y_firma = pdf.get_y()
    pdf.set_draw_color(*_RGB_TEXTO)
    pdf.line(pdf.l_margin, y_firma, pdf.l_margin + 80, y_firma)
    pdf.line(pdf.l_margin + 100, y_firma, pdf.w - pdf.r_margin, y_firma)

    pdf.set_font(pdf.familia, "", 9)
    pdf.set_xy(pdf.l_margin, y_firma + 2)
    pdf.cell(80, 5, pdf.texto_seguro(f"Responsable: {nombre_generador}"), align="C")
    pdf.set_xy(pdf.l_margin + 100, y_firma + 2)
    pdf.cell(pdf.w - pdf.r_margin - (pdf.l_margin + 100), 5, pdf.texto_seguro("Fecha"), align="C")
    if cargo_generador:
        pdf.set_xy(pdf.l_margin, y_firma + 7)
        pdf.set_font(pdf.familia, "I", 8.5)
        pdf.set_text_color(*_RGB_GRIS)
        pdf.cell(80, 5, pdf.texto_seguro(cargo_generador), align="C")

    contenido_pdf = bytes(pdf.output())

    # Registra la generación del reporte en la bitácora inmutable.
    with conn:
        bitacora.registrar(
            conn,
            persona_id,
            "crear",
            "reporte",
            None,
            bitacora.detalle(
                None,
                {
                    "empresa": empresa["nombre"],
                    "evidencias_verificadas": len(estado_huellas),
                    "evidencias_con_alerta": evidencias_con_alerta,
                },
            ),
        )

    return contenido_pdf
