"""Pruebas de generación de PDF (incluyendo CP-10) y copia de seguridad (.zip)."""
from __future__ import annotations

import io
import zipfile

from core import bitacora, config, evidencias, reporte_pdf, repositorio, respaldo


class _ArchivoSimple:
    def __init__(self, nombre: str, contenido: bytes) -> None:
        self.name = nombre
        self._contenido = contenido

    def getvalue(self) -> bytes:
        return self._contenido


def _extraer_texto_pdf(pdf_bytes: bytes) -> str:
    """Extrae texto legible de un PDF generado por fpdf2 (soporta fuentes TrueType Unicode)."""
    import re
    import zlib

    def _unescape_pdf_str(raw: bytes) -> bytes:
        out = bytearray()
        i = 0
        n = len(raw)
        escapes = {ord("n"): 10, ord("r"): 13, ord("t"): 9, ord("b"): 8, ord("f"): 12}
        while i < n:
            if raw[i] == ord("\\") and i + 1 < n:
                nxt = raw[i + 1]
                out.append(escapes.get(nxt, nxt))
                i += 2
            else:
                out.append(raw[i])
                i += 1
        return bytes(out)

    streams: list[bytes] = []
    inicio = 0
    while True:
        idx = pdf_bytes.find(b"stream", inicio)
        if idx == -1:
            break
        fin = pdf_bytes.find(b"endstream", idx)
        if fin == -1:
            break
        crudo = pdf_bytes[idx + 6 : fin]
        if crudo.startswith(b"\r\n"):
            crudo = crudo[2:]
        elif crudo.startswith(b"\n"):
            crudo = crudo[1:]
        try:
            streams.append(zlib.decompress(crudo))
        except Exception:
            streams.append(crudo)
        inicio = fin + 9

    cmaps: list[dict[int, str]] = []
    for st_bytes in streams:
        txt = st_bytes.decode("latin-1", "ignore")
        if "begincmap" not in txt:
            continue
        cm: dict[int, str] = {}
        for bloque in re.findall(r"beginbfchar(.*?)endbfchar", txt, flags=re.S):
            for src, dst in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", bloque):
                cm[int(src, 16)] = chr(int(dst, 16))
        for bloque in re.findall(r"beginbfrange(.*?)endbfrange", txt, flags=re.S):
            for a, b, start in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>", bloque):
                for offset, code in enumerate(range(int(a, 16), int(b, 16) + 1)):
                    cm[code] = chr(int(start, 16) + offset)
            for a, b, arr in re.findall(r"<([0-9A-Fa-f]{4})>\s*<([0-9A-Fa-f]{4})>\s*\[([^\]]+)\]", bloque):
                dests = re.findall(r"<([0-9A-Fa-f]{4})>", arr)
                for code, dst in zip(range(int(a, 16), int(b, 16) + 1), dests):
                    cm[code] = chr(int(dst, 16))
        if cm:
            cmaps.append(cm)

    partes: list[str] = []
    for st_bytes in streams:
        if b"BT" not in st_bytes or b"ET" not in st_bytes:
            continue
        for m in re.finditer(rb"\((?:\\.|[^\\()])*\)", st_bytes):
            datos = _unescape_pdf_str(m.group(0)[1:-1])
            partes.append(datos.decode("latin-1", "ignore"))
            if len(datos) >= 2 and len(datos) % 2 == 0:
                codigos = [int.from_bytes(datos[i : i + 2], "big") for i in range(0, len(datos), 2)]
                for cm in cmaps:
                    dec = "".join(cm.get(c, "") for c in codigos)
                    if dec:
                        partes.append(dec)
    return "\n".join(partes)


def test_pdf_se_genera_con_datos_del_piloto_y_registra_bitacora(conn_piloto):
    """El PDF se genera sin error con el piloto, tiene cabecera PDF válida y deja rastro en bitácora."""
    personas = repositorio.listar_personas(conn_piloto)
    laura = next(p for p in personas if p["rol"] == "responsable")

    antes_bitacora = len(bitacora.listar(conn_piloto, entidad="reporte"))
    pdf_bytes = reporte_pdf.generar_pdf(conn_piloto, laura["id"])

    assert isinstance(pdf_bytes, bytes)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1500

    texto = _extraer_texto_pdf(pdf_bytes)
    assert "Contenido del reporte" in texto
    assert "Capital intelectual por componente" in texto
    assert "Procesos y cobertura de conocimiento" in texto
    assert "Capital humano" in texto
    assert "Capital estructural" in texto
    assert "Capital relacional" in texto
    assert "Gráfica de capital en riesgo por saber" in texto
    # Verifica que la bitácora usa descripciones legibles en lugar de JSON crudo
    assert "registró el saber" in texto

    despues_bitacora = bitacora.listar(conn_piloto, entidad="reporte")
    assert len(despues_bitacora) == antes_bitacora + 1
    assert despues_bitacora[0]["accion"] == "crear"
    assert despues_bitacora[0]["persona_id"] == laura["id"]


def test_cp10_archivo_alterado_falla_huella_y_pdf_lo_marca(conn_piloto):
    """CP-10: si se altera un archivo de evidencia en disco, verificar_huella da False y el PDF lo marca."""
    personas = repositorio.listar_personas(conn_piloto)
    laura = next(p for p in personas if p["rol"] == "responsable")
    saber = repositorio.listar_saberes(conn_piloto)[0]

    meta = evidencias.procesar_archivo(_ArchivoSimple("soporte.png", b"\x89PNG\r\n\x1a\noriginal"), saber["codigo"])

    # Inserta la evidencia y su entrada en bitácora para simular una evidencia real en la base.
    with conn_piloto:
        cur = conn_piloto.execute(
            """
            INSERT INTO evidencia (saber_id, tipo_archivo, nombre_original, ruta, sha256, tamano_bytes, soporte, subido_por)
            VALUES (?, ?, ?, ?, ?, ?, 'soportado', ?)
            """,
            (
                saber["id"],
                meta["tipo_archivo"],
                meta["nombre_original"],
                meta["ruta"],
                meta["sha256"],
                meta["tamano_bytes"],
                laura["id"],
            ),
        )
        ev_id = cur.lastrowid
        bitacora.registrar(conn_piloto, laura["id"], "adjuntar", "evidencia", ev_id, bitacora.detalle(None, meta))

    assert evidencias.verificar_huella(meta["ruta"], meta["sha256"]) is True

    # Altera el archivo en disco
    ruta_disco = config.DATA_DIR / meta["ruta"]
    ruta_disco.write_bytes(b"\x89PNG\r\n\x1a\nMODIFICADO_MALICIOSAMENTE")
    assert evidencias.verificar_huella(meta["ruta"], meta["sha256"]) is False

    # Genera el PDF y comprueba que marca "HUELLA NO COINCIDE"
    pdf_bytes = reporte_pdf.generar_pdf(conn_piloto, laura["id"])
    texto = _extraer_texto_pdf(pdf_bytes)
    assert "HUELLA NO COINCIDE" in texto

    # También debe quedar registrado en la bitácora del reporte que hubo 1 evidencia con alerta
    ultimo_reporte = bitacora.listar(conn_piloto, entidad="reporte")[0]
    assert ultimo_reporte["detalle"]["despues"]["evidencias_con_alerta"] == 1


def test_copia_zip_contiene_base_y_evidencias(conn_piloto):
    """La copia .zip incluye sigci.db y todos los archivos dentro de evidencias/."""
    meta = evidencias.procesar_archivo(_ArchivoSimple("audio.m4a", b"datos_m4a_prueba"), "SAB-001")

    zip_bytes = respaldo.exportar_zip()
    assert isinstance(zip_bytes, bytes)
    assert len(zip_bytes) > 0

    with zipfile.ZipFile(io.BytesIO(zip_bytes), "r") as zf:
        nombres = set(zf.namelist())
        assert "sigci.db" in nombres
        assert meta["ruta"] in nombres
        assert zf.read(meta["ruta"]) == b"datos_m4a_prueba"
