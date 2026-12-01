"""Generación de Certificado de Mentor en PDF con fpdf2 para relevos completados."""
from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from fpdf import FPDF

from core import calculos, config, repositorio

_RGB_PRIMARIO = (0, 128, 128)     # #008080
_RGB_ACENTO = (229, 169, 60)      # #E5A93C
_RGB_TEXTO = (10, 37, 64)         # #0A2540
_RGB_GRIS = (100, 116, 139)

_CANDIDATOS_FUENTE = (
    (Path("C:/Windows/Fonts/arial.ttf"), Path("C:/Windows/Fonts/arialbd.ttf"), Path("C:/Windows/Fonts/ariali.ttf")),
    (Path("C:/Windows/Fonts/calibri.ttf"), Path("C:/Windows/Fonts/calibrib.ttf"), Path("C:/Windows/Fonts/calibrii.ttf")),
    (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"), Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Oblique.ttf")),
)


class _PDFCertificado(FPDF):
    def __init__(self) -> None:
        super().__init__(orientation="L", unit="mm", format="A4")
        self.familia = "Helvetica"
        self.set_auto_page_break(auto=False)
        for reg, bold, ital in _CANDIDATOS_FUENTE:
            if reg.is_file():
                self.add_font("REL", "", str(reg))
                self.add_font("REL", "B", str(bold if bold.is_file() else reg))
                self.add_font("REL", "I", str(ital if ital.is_file() else reg))
                self.familia = "REL"
                break

    def txt(self, texto: Any) -> str:
        s = "" if texto is None else str(texto)
        if self.familia == "REL":
            return s
        return s.encode("latin-1", "replace").decode("latin-1")


def generar_certificado_mentor(
    empresa: dict[str, Any],
    mentor: dict[str, Any],
    saber: dict[str, Any],
    aprendiz: dict[str, Any],
    reduccion_riesgo_cop: float,
    bono_cop: float,
    fecha: str | None = None,
) -> bytes:
    """Genera un diploma PDF horizontal reconociendo el título de Mentor por un relevo completado."""
    nombre_app = getattr(config, "NOMBRE_APP", "Relevo")
    lema = getattr(config, "LEMA", "Que el conocimiento no se vaya con la persona")
    fecha_txt = fecha or datetime.now().strftime("%d/%m/%Y")

    pdf = _PDFCertificado()
    pdf.add_page()

    # Marco doble institucional
    pdf.set_draw_color(*_RGB_PRIMARIO)
    pdf.set_line_width(2.0)
    pdf.rect(10, 10, pdf.w - 20, pdf.h - 20)
    pdf.set_draw_color(*_RGB_ACENTO)
    pdf.set_line_width(0.8)
    pdf.rect(14, 14, pdf.w - 28, pdf.h - 28)

    # Encabezado
    pdf.set_y(24)
    pdf.set_font(pdf.familia, "B", 13)
    pdf.set_text_color(*_RGB_PRIMARIO)
    pdf.cell(0, 7, pdf.txt(f"{nombre_app.upper()}  ·  {empresa.get('nombre', 'Empresa')}"), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.set_font(pdf.familia, "I", 9.5)
    pdf.set_text_color(*_RGB_GRIS)
    pdf.cell(0, 6, pdf.txt(lema), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font(pdf.familia, "B", 26)
    pdf.set_text_color(*_RGB_TEXTO)
    pdf.cell(0, 12, pdf.txt("CERTIFICADO DE MENTORÍA"), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(3)
    pdf.set_font(pdf.familia, "", 12)
    pdf.set_text_color(*_RGB_GRIS)
    pdf.cell(0, 7, pdf.txt("Se otorga el título de Mentor a:"), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(2)
    pdf.set_font(pdf.familia, "B", 24)
    pdf.set_text_color(*_RGB_PRIMARIO)
    pdf.cell(0, 12, pdf.txt(mentor.get("nombre", "Mentor")), align="C", new_x="LMARGIN", new_y="NEXT")
    if mentor.get("cargo"):
        pdf.set_font(pdf.familia, "I", 11)
        pdf.set_text_color(*_RGB_GRIS)
        pdf.cell(0, 6, pdf.txt(mentor["cargo"]), align="C", new_x="LMARGIN", new_y="NEXT")

    pdf.ln(6)
    pdf.set_font(pdf.familia, "", 12)
    pdf.set_text_color(*_RGB_TEXTO)
    saber_txt = f"{saber.get('codigo', '')} — {saber.get('nombre', 'Saber clave')}".strip(" —")
    aprendiz_txt = aprendiz.get("nombre", "aprendiz")
    pdf.set_x(30)
    pdf.multi_cell(
        pdf.w - 60,
        7,
        pdf.txt(
            f"Por documentar y transferir exitosamente el saber «{saber_txt}» a {aprendiz_txt}, "
            "completando el ciclo de relevo (entrevista, procedimiento validado, simulacro aprobado y práctica confirmada)."
        ),
        align="C",
        new_x="LMARGIN",
        new_y="NEXT",
    )

    # Caja de impacto económico y bono
    pdf.ln(6)
    pdf.set_fill_color(244, 248, 249)
    pdf.set_draw_color(*_RGB_ACENTO)
    pdf.set_line_width(0.6)
    y_box = pdf.get_y()
    pdf.rect(52, y_box, pdf.w - 104, 20, style="DF")
    pdf.set_xy(55, y_box + 3)
    pdf.set_font(pdf.familia, "B", 11)
    pdf.set_text_color(*_RGB_TEXTO)
    pdf.cell(
        pdf.w - 110,
        7,
        pdf.txt(
            f"Riesgo eliminado para la empresa: {calculos.formato_pesos(reduccion_riesgo_cop)}    |    "
            f"Bono de reconocimiento: {calculos.formato_pesos(bono_cop)}"
        ),
        align="C",
        new_x="LMARGIN",
        new_y="NEXT",
    )
    pdf.set_x(55)
    pdf.set_font(pdf.familia, "", 9.5)
    pdf.set_text_color(*_RGB_GRIS)
    pdf.cell(pdf.w - 110, 6, pdf.txt(f"Fecha de emisión: {fecha_txt}"), align="C")

    # Líneas de firma
    y_firma = pdf.h - 38
    pdf.set_draw_color(*_RGB_TEXTO)
    pdf.set_line_width(0.3)
    pdf.line(48, y_firma, 128, y_firma)
    pdf.line(pdf.w - 128, y_firma, pdf.w - 48, y_firma)

    pdf.set_font(pdf.familia, "", 10)
    pdf.set_text_color(*_RGB_TEXTO)
    pdf.set_xy(48, y_firma + 2)
    pdf.cell(80, 5, pdf.txt("Dirección / Responsable"), align="C")
    pdf.set_xy(pdf.w - 128, y_firma + 2)
    pdf.cell(80, 5, pdf.txt(f"Mentor: {mentor.get('nombre', '')}"), align="C")

    # Pie
    pdf.set_xy(15, pdf.h - 19)
    pdf.set_font(pdf.familia, "I", 8.5)
    pdf.set_text_color(*_RGB_GRIS)
    pdf.cell(pdf.w - 30, 5, pdf.txt(config.ETIQUETA_PILOTO), align="C")

    return bytes(pdf.output())


def generar_certificado_relevo(conn: sqlite3.Connection, relevo_id: int) -> bytes:
    """Genera el certificado PDF consultando un relevo completado en la base de datos."""
    rel = conn.execute("SELECT * FROM relevo WHERE id = ?", (relevo_id,)).fetchone()
    if rel is None:
        raise ValueError(f"No existe el relevo #{relevo_id}.")
    rel = dict(rel)

    empresa = repositorio.obtener_empresa(conn) or {"nombre": "Empresa"}
    mentor = repositorio.obtener_persona(conn, rel["mentor_id"]) or {"nombre": "Mentor"}
    aprendiz = repositorio.obtener_persona(conn, rel["aprendiz_id"]) or {"nombre": "Aprendiz"}
    saber = repositorio.obtener_saber(conn, rel["saber_id"]) or {"codigo": "", "nombre": "Saber"}

    rec = conn.execute(
        "SELECT * FROM reconocimiento WHERE relevo_id = ? AND tipo = 'bono' ORDER BY id DESC LIMIT 1",
        (relevo_id,),
    ).fetchone()
    reduccion = float(rec["reduccion_riesgo_cop"]) if rec and rec["reduccion_riesgo_cop"] is not None else 0.0
    bono = float(rec["monto_cop"]) if rec and rec["monto_cop"] is not None else 0.0
    fecha = calculos.formato_fecha(rel.get("completado_en")) if rel.get("completado_en") else None

    return generar_certificado_mentor(
        empresa=empresa,
        mentor=mentor,
        saber=saber,
        aprendiz=aprendiz,
        reduccion_riesgo_cop=reduccion,
        bono_cop=bono,
        fecha=fecha,
    )
