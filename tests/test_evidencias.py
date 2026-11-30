"""Pruebas de manejo de evidencias (CP-05, CP-06 y verificación de huella)."""
from __future__ import annotations

import io
from pathlib import Path

import pillow_heif
import pytest
from PIL import Image

from core import config, evidencias


class ArchivoFalso:
    """Simula un UploadedFile de Streamlit."""

    def __init__(self, nombre: str, contenido: bytes) -> None:
        self.name = nombre
        self._contenido = contenido

    def getvalue(self) -> bytes:
        return self._contenido


def _crear_heic_en_memoria() -> bytes:
    img = Image.new("RGB", (64, 48), color=(0, 128, 128))
    heif_file = pillow_heif.from_pillow(img)
    buf = io.BytesIO()
    heif_file.save(buf, quality=80)
    return buf.getvalue()


def test_cp05_foto_heic_se_guarda_como_jpg(conn):
    """CP-05: una foto HEIC se convierte y guarda como JPG válido y pasa verificar_huella."""
    datos_heic = _crear_heic_en_memoria()
    subido = ArchivoFalso("lista_asistencia.HEIC", datos_heic)

    meta = evidencias.procesar_archivo(subido, "SAB-001")

    assert meta["tipo_archivo"] == "foto"
    assert meta["nombre_original"] == "lista_asistencia.HEIC"
    assert meta["ruta"].startswith("evidencias/SAB-001/")
    assert meta["ruta"].endswith(".jpg")
    assert meta["tamano_bytes"] > 0
    assert len(meta["sha256"]) == 64

    ruta_disco = config.DATA_DIR / meta["ruta"]
    assert ruta_disco.is_file()
    with Image.open(ruta_disco) as img:
        assert img.format == "JPEG"
        assert img.size == (64, 48)

    assert evidencias.verificar_huella(meta["ruta"], meta["sha256"]) is True


def test_cp06_audio_m4a_se_guarda_con_huella(conn):
    """CP-06: un audio M4A se guarda como audio en la carpeta correcta con su huella SHA-256."""
    # Cabecera mínima ftyp M4A para simular un archivo .m4a
    datos_m4a = b"\x00\x00\x00\x20ftypM4A \x00\x00\x00\x00M4A mp42isom" + b"\x00" * 128
    subido = ArchivoFalso("explicacion_tostion.m4a", datos_m4a)

    meta = evidencias.procesar_archivo(subido, "SAB-004")

    assert meta["tipo_archivo"] == "audio"
    assert meta["nombre_original"] == "explicacion_tostion.m4a"
    assert meta["ruta"].startswith("evidencias/SAB-004/")
    assert meta["ruta"].endswith(".m4a")
    assert meta["tamano_bytes"] == len(datos_m4a)
    assert evidencias.verificar_huella(meta["ruta"], meta["sha256"]) is True


def test_audio_grabado_se_guarda_como_wav_sin_saber(conn):
    """st.audio_input sin saber relacionado guarda en evidencias/sin_saber/*.wav."""
    datos_wav = b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 32
    meta = evidencias.procesar_audio_grabado(datos_wav, None)

    assert meta["tipo_archivo"] == "audio"
    assert meta["nombre_original"] == "grabacion.wav"
    assert meta["ruta"].startswith("evidencias/sin_saber/")
    assert meta["ruta"].endswith(".wav")
    assert evidencias.verificar_huella(meta["ruta"], meta["sha256"]) is True


def test_rechaza_formato_no_admitido(conn):
    subido = ArchivoFalso("malicioso.exe", b"MZ\x90\x00")
    with pytest.raises(ValueError, match="Formato de archivo no admitido"):
        evidencias.procesar_archivo(subido, "SAB-001")


def test_rechaza_archivo_mayor_a_20mb(conn):
    grande = ArchivoFalso("enorme.mp3", b"a" * (config.MAX_BYTES_ARCHIVO + 1))
    with pytest.raises(ValueError, match="20 MB"):
        evidencias.procesar_archivo(grande, "SAB-001")


def test_verificar_huella_detecta_alteracion_y_archivo_faltante(conn):
    subido = ArchivoFalso("foto.png", b"\x89PNG\r\n\x1a\ncontenido_original")
    meta = evidencias.procesar_archivo(subido, "SAB-002")

    assert evidencias.verificar_huella(meta["ruta"], meta["sha256"]) is True

    # Altera un byte en disco
    ruta_disco = config.DATA_DIR / meta["ruta"]
    ruta_disco.write_bytes(b"\x89PNG\r\n\x1a\ncontenido_alterado")
    assert evidencias.verificar_huella(meta["ruta"], meta["sha256"]) is False

    # Archivo inexistente
    assert evidencias.verificar_huella("evidencias/SAB-002/no_existe.png", meta["sha256"]) is False
