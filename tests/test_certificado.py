"""Pruebas del generador de certificados de mentor (core/certificado.py)."""
from __future__ import annotations

from core import certificado


def test_generar_certificado_mentor_devuelve_pdf_valido():
    pdf_bytes = certificado.generar_certificado_mentor(
        empresa={"nombre": "Café Altura S.A.S."},
        mentor={"nombre": "Andrés", "cargo": "Comercio exterior"},
        saber={"codigo": "SAB-001", "nombre": "Tramitar la exportación (DEX y certificado de origen)"},
        aprendiz={"nombre": "Felipe"},
        reduccion_riesgo_cop=4_750_000.0,
        bono_cop=237_500.0,
        fecha="30/11/2026",
    )
    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1500
