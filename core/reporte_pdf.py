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

from core import analisis, bitacora, calculos, config, evidencias, repositorio

_RGB_PRIMARIO = (30, 58, 138)      # #1E3A8A
_RGB_ACENTO = (37, 99, 235)        # #2563EB
_RGB_TEXTO = (15, 23, 42)          # #0F172A
_RGB_ROJO = (220, 38, 38)          # #DC2626
_RGB_AMARILLO = (217, 119, 6)      # #D97706
_RGB_VERDE = (5, 150, 105)         # #059669
_RGB_GRIS = (71, 85, 105)          # #475569
_RGB_FONDO_SUAVE = (248, 250, 252) # #F8FAFC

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
        nombre_app = getattr(config, "NOMBRE_APP", "Relevo")
        self.set_font(self.familia, "I", 8)
        self.set_text_color(*_RGB_GRIS)
        self.cell(
            0,
            6,
            self.texto_seguro(f"{nombre_app} — Reporte de Capital Intelectual · {self.nombre_empresa}"),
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
    fecha_str = datetime.now().strftime("%d/%m/%Y %H:%M")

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
    nombre_app = getattr(config, "NOMBRE_APP", "Relevo")
    lema = getattr(config, "LEMA", "Sistema de Gestión del Conocimiento e Indicadores")
    pdf.set_fill_color(*_RGB_PRIMARIO)
    pdf.rect(0, 0, pdf.w, 34, style="F")
    pdf.set_y(10)
    pdf.set_font(pdf.familia, "B", 20)
    pdf.set_text_color(255, 255, 255)
    pdf.cell(0, 10, pdf.texto_seguro(f"{nombre_app} — Reporte de Capital Intelectual"), align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.familia, "", 10)
    pdf.cell(0, 6, pdf.texto_seguro(lema), align="C", new_x="LMARGIN", new_y="NEXT")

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
    pdf.ln(8)

    # Índice de contenido en la portada
    pdf.set_font(pdf.familia, "B", 11)
    pdf.set_text_color(*_RGB_PRIMARIO)
    pdf.cell(0, 7, pdf.texto_seguro("Contenido del reporte"), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font(pdf.familia, "", 9.5)
    pdf.set_text_color(*_RGB_TEXTO)
    secciones_indice = [
        "1. Indicadores principales",
        "2. Capital intelectual por componente",
        "3. Procesos y cobertura de conocimiento",
        "4. Gráfica de capital en riesgo por saber",
        "5. Inventario de saberes y capital en riesgo",
        "6. Verificación de evidencias (SHA-256)",
        "7. Bitácora completa de auditoría",
        "8. Aprobación y firma",
    ]
    for sec in secciones_indice:
        pdf.cell(0, 5.5, pdf.texto_seguro(f"   •  {sec}"), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)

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

    # 2. Capital intelectual por componente
    pdf.add_page()
    pdf.titulo_seccion("2. Capital intelectual por componente")
    componentes = analisis.resumen_por_componente(evaluaciones)
    anchos_c = [46, 18, 26, 26, 30, 44]
    enc_c = ["Componente", "Saberes", "ICC Decl.", "ICC Verif.", "Dep. críticas", "Capital en riesgo"]
    pdf.set_fill_color(*_RGB_PRIMARIO)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font(pdf.familia, "B", 8.5)
    for ancho, enc in zip(anchos_c, enc_c):
        pdf.cell(ancho, 7, pdf.texto_seguro(enc), border=1, align="C", fill=True)
    pdf.ln()

    pdf.set_font(pdf.familia, "", 8.5)
    for i, comp in enumerate(componentes):
        fondo = i % 2 == 1
        pdf.set_fill_color(*_RGB_FONDO_SUAVE)
        pdf.set_text_color(*_RGB_TEXTO)
        pdf.cell(anchos_c[0], 7, pdf.texto_seguro(comp["nombre_tecnico"]), border=1, align="L", fill=fondo)
        pdf.cell(anchos_c[1], 7, str(comp["num_saberes"]), border=1, align="C", fill=fondo)
        pdf.cell(
            anchos_c[2],
            7,
            pdf.texto_seguro(calculos.formato_porcentaje(comp["icc_declarado"])),
            border=1,
            align="R",
            fill=fondo,
        )
        pdf.cell(
            anchos_c[3],
            7,
            pdf.texto_seguro(calculos.formato_porcentaje(comp["icc_verificado"])),
            border=1,
            align="R",
            fill=fondo,
        )
        dep_txt = f"{comp['dependencias_verificadas']} ({comp['dependencias_declaradas']} decl.)"
        pdf.cell(anchos_c[4], 7, pdf.texto_seguro(dep_txt), border=1, align="C", fill=fondo)
        pdf.cell(
            anchos_c[5],
            7,
            pdf.texto_seguro(calculos.formato_pesos(comp["capital_riesgo"])),
            border=1,
            align="R",
            fill=fondo,
        )
        pdf.ln()

    # 3. Procesos y cobertura de conocimiento
    pdf.ln(6)
    pdf.titulo_seccion("3. Procesos y cobertura de conocimiento")
    try:
        procesos_cov = calculos.cobertura_procesos(conn)
    except Exception:
        procesos_cov = []

    _ETQ_RESPALDO = {
        "sin_respaldo": "Sin respaldo",
        "declarado": "Declarado",
        "documentado": "Documentado",
        "probado": "Probado",
    }
    if not procesos_cov:
        pdf.set_font(pdf.familia, "I", 9.5)
        pdf.cell(
            0,
            7,
            pdf.texto_seguro("Aún no hay procesos registrados en el mapa de procesos."),
            new_x="LMARGIN",
            new_y="NEXT",
        )
    else:
        for proc in procesos_cov:
            if pdf.get_y() > pdf.h - 40:
                pdf.add_page()
            doc_v = float(proc.get("pct_documentado", proc.get("porcentaje_documentado", 0.0)))
            prob_v = float(proc.get("pct_probado", proc.get("porcentaje_probado", 0.0)))
            cr_p = float(proc.get("capital_riesgo", 0.0))
            pdf.set_font(pdf.familia, "B", 9.5)
            pdf.set_text_color(*_RGB_PRIMARIO)
            pdf.cell(
                0,
                6,
                pdf.texto_seguro(
                    f"{proc.get('nombre', 'Proceso')} ({proc.get('area') or 'General'}) — "
                    f"Doc.: {calculos.formato_porcentaje(doc_v)} · Prob.: {calculos.formato_porcentaje(prob_v)} · "
                    f"CR: {calculos.formato_pesos(cr_p)}"
                ),
                new_x="LMARGIN",
                new_y="NEXT",
            )
            pdf.set_text_color(*_RGB_TEXTO)
            acts = proc.get("actividades") or []
            if acts:
                anchos_a = [14, 82, 34, 60]
                enc_a = ["Paso", "Actividad", "Respaldo", "Respaldado por"]
                pdf.set_fill_color(*_RGB_FONDO_SUAVE)
                pdf.set_font(pdf.familia, "B", 8)
                for an, en in zip(anchos_a, enc_a):
                    pdf.cell(an, 6, pdf.texto_seguro(en), border=1, align="C", fill=True)
                pdf.ln()
                pdf.set_font(pdf.familia, "", 8)
                for act in acts:
                    if pdf.get_y() > pdf.h - 22:
                        pdf.add_page()
                    nivel_raw = str(act.get("nivel") or act.get("respaldo") or "sin_respaldo")
                    nivel_txt = _ETQ_RESPALDO.get(nivel_raw, nivel_raw)
                    quien = act.get("respaldado_por") or act.get("autor") or "—"
                    if isinstance(quien, list):
                        quien = ", ".join(str(x) for x in quien) or "—"
                    nom_act = str(act.get("nombre") or "")
                    if len(nom_act) > 48:
                        nom_act = nom_act[:45] + "..."
                    pdf.cell(anchos_a[0], 6, str(act.get("orden", "")), border=1, align="C")
                    pdf.cell(anchos_a[1], 6, pdf.texto_seguro(nom_act), border=1, align="L")
                    pdf.cell(anchos_a[2], 6, pdf.texto_seguro(nivel_txt), border=1, align="C")
                    pdf.cell(anchos_a[3], 6, pdf.texto_seguro(str(quien)[:32]), border=1, align="L")
                    pdf.ln()
            pdf.ln(3)

    # 4. Gráfica de barras del capital en riesgo por saber (nativa en fpdf2)
    pdf.ln(4)
    pdf.titulo_seccion("4. Gráfica de capital en riesgo por saber")
    if not evaluaciones:
        pdf.set_font(pdf.familia, "I", 9.5)
        pdf.cell(0, 7, pdf.texto_seguro("No hay saberes activos para graficar."), new_x="LMARGIN", new_y="NEXT")
    else:
        ordenadas_cr = sorted(evaluaciones, key=lambda e: e["capital_riesgo"], reverse=True)
        max_cr = max((e["capital_riesgo"] for e in ordenadas_cr), default=0.0) or 1.0
        ancho_etiq = 58.0
        ancho_val = 28.0
        ancho_barra_max = (pdf.w - pdf.l_margin - pdf.r_margin) - ancho_etiq - ancho_val - 4.0
        alto_fila = 7.0

        pdf.set_font(pdf.familia, "", 7.5)
        for ev in ordenadas_cr:
            if pdf.get_y() > pdf.h - 24:
                pdf.add_page()
            y_act = pdf.get_y()
            etiq = f"{ev['codigo']} {ev['nombre']}"
            if len(etiq) > 34:
                etiq = etiq[:31] + "..."
            pdf.set_xy(pdf.l_margin, y_act)
            pdf.set_text_color(*_RGB_TEXTO)
            pdf.cell(ancho_etiq, alto_fila, pdf.texto_seguro(etiq), align="L")

            x_barra = pdf.l_margin + ancho_etiq + 2.0
            frac = max(0.0, min(1.0, float(ev["capital_riesgo"]) / max_cr))
            ancho_b = max(1.0, ancho_barra_max * frac) if ev["capital_riesgo"] > 0 else 0.0
            rgb_b = _SEMAFORO_RGB.get(ev["semaforo_verificado"], _RGB_PRIMARIO)
            # Fondo guía suave
            pdf.set_fill_color(236, 241, 245)
            pdf.rect(x_barra, y_act + 1.2, ancho_barra_max, alto_fila - 2.4, style="F")
            if ancho_b > 0:
                pdf.set_fill_color(*rgb_b)
                pdf.rect(x_barra, y_act + 1.2, ancho_b, alto_fila - 2.4, style="F")

            pdf.set_xy(x_barra + ancho_barra_max + 2.0, y_act)
            pdf.set_text_color(*_RGB_TEXTO)
            pdf.cell(ancho_val, alto_fila, pdf.texto_seguro(calculos.formato_pesos(ev["capital_riesgo"])), align="R")
            pdf.set_y(y_act + alto_fila)

        pdf.ln(2)
        pdf.set_font(pdf.familia, "I", 7.5)
        pdf.set_text_color(*_RGB_GRIS)
        pdf.cell(
            0,
            5,
            pdf.texto_seguro("Color de barra según semáforo de riesgo verificado: rojo >= 3,0 · amarillo 1,5 a 3,0 · verde < 1,5."),
            new_x="LMARGIN",
            new_y="NEXT",
        )
        pdf.set_text_color(*_RGB_TEXTO)

    # 5. Inventario de saberes
    pdf.add_page()
    pdf.titulo_seccion("5. Inventario de saberes y capital en riesgo")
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

    # 6. Evidencias y Bitácora completa con SHA-256
    pdf.add_page()
    pdf.titulo_seccion("6. Verificación de evidencias (SHA-256)")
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

    pdf.titulo_seccion("7. Bitácora completa de auditoría")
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
            fecha_col = calculos.formato_fecha(ent.get("fecha_hora"))
            descripcion = bitacora.describir(ent)
            linea = f"#{ent['id']} [{fecha_col}] {descripcion}"
            pdf.multi_cell(0, 4.5, pdf.texto_seguro(linea), new_x="LMARGIN", new_y="NEXT")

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

    # 8. Líneas de firma
    if pdf.get_y() > pdf.h - 50:
        pdf.add_page()
    pdf.ln(10)
    pdf.titulo_seccion("8. Aprobación y firma")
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
