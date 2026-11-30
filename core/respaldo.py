"""Exportación de copia de seguridad completa (.zip) de la base y las evidencias."""
from __future__ import annotations

import io
import sqlite3
import tempfile
import zipfile
from pathlib import Path

from core import config


def exportar_zip() -> bytes:
    """Empaqueta `data/sigci.db` y `data/evidencias/` completos en un archivo .zip en memoria."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        db_path = Path(config.DB_PATH)
        if db_path.is_file():
            # Usa backup consistente de SQLite para evitar copias corruptas con la BD abierta.
            with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as tmp:
                tmp_path = Path(tmp.name)
            try:
                src = sqlite3.connect(db_path)
                dst = sqlite3.connect(tmp_path)
                try:
                    src.backup(dst)
                finally:
                    dst.close()
                    src.close()
                zf.write(tmp_path, arcname="sigci.db")
            finally:
                tmp_path.unlink(missing_ok=True)

        evidencias_dir = Path(config.EVIDENCIAS_DIR)
        if evidencias_dir.is_dir():
            archivos = sorted(p for p in evidencias_dir.rglob("*") if p.is_file())
            for archivo in archivos:
                rel = archivo.relative_to(evidencias_dir).as_posix()
                zf.write(archivo, arcname=f"evidencias/{rel}")
            if not archivos:
                # Incluye la carpeta vacía para que la estructura del respaldo quede clara.
                zf.writestr("evidencias/", "")

    return buffer.getvalue()
