"""Gestión de archivos de evidencia (fotos y audios) con huella SHA-256.

Este módulo NO escribe en la base de datos: únicamente valida, convierte (HEIC -> JPG),
guarda en disco bajo `config.EVIDENCIAS_DIR` y devuelve los metadatos para que el
repositorio los registre.
"""
from __future__ import annotations

import hashlib
import hmac
import io
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from PIL import Image
import pillow_heif

from core import config

# Registra el decodificador/codificador HEIF/HEIC en Pillow una sola vez.
pillow_heif.register_heif_opener()

_CARACTERES_SEGUROS = re.compile(r"[^A-Za-z0-9._-]+")


def _limpiar_segmento(texto: str | None, respaldo: str) -> str:
    if not texto or not str(texto).strip():
        return respaldo
    limpio = _CARACTERES_SEGUROS.sub("_", str(texto).strip()).strip("._")
    return limpio or respaldo


def _leer_bytes(archivo: Any) -> bytes:
    if isinstance(archivo, (bytes, bytearray)):
        return bytes(archivo)
    if hasattr(archivo, "getvalue"):
        return bytes(archivo.getvalue())
    if hasattr(archivo, "read"):
        pos = archivo.tell() if hasattr(archivo, "tell") else None
        datos = bytes(archivo.read())
        if pos is not None and hasattr(archivo, "seek"):
            try:
                archivo.seek(pos)
            except Exception:
                pass
        return datos
    raise ValueError("No se pudo leer el contenido del archivo de evidencia.")


def _sha256_bytes(datos: bytes) -> str:
    return hashlib.sha256(datos).hexdigest()


def _sha256_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with ruta.open("rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            h.update(bloque)
    return h.hexdigest()


def _carpeta_destino(codigo_saber: str | None) -> Path:
    subcarpeta = _limpiar_segmento(codigo_saber, config.CARPETA_SIN_SABER)
    destino = config.EVIDENCIAS_DIR / subcarpeta
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def _nombre_unico(extension: str) -> str:
    marca = datetime.now().strftime("%Y%m%d_%H%M%S")
    sufijo = uuid.uuid4().hex[:8]
    return f"{marca}_{sufijo}.{extension}"


def _convertir_heic_a_jpg(datos_heic: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(datos_heic)) as img:
            rgb = img.convert("RGB")
            salida = io.BytesIO()
            rgb.save(salida, format="JPEG", quality=90)
            return salida.getvalue()
    except Exception as exc:
        raise ValueError(f"No se pudo convertir la imagen HEIC a JPG: {exc}") from exc


def resolver_ruta(ruta_relativa: str | Path) -> Path:
    """Resuelve una ruta relativa a `config.DATA_DIR` de forma segura."""
    p = Path(ruta_relativa)
    if p.is_absolute():
        return p
    return config.DATA_DIR / p


def procesar_archivo(archivo_subido: Any, codigo_saber: str | None = None) -> dict[str, Any]:
    """Valida y guarda un archivo subido (foto o audio) en `data/evidencias/<codigo_saber>/`.

    Convierte imágenes HEIC a JPG automáticamente. Devuelve los metadatos del archivo
    guardado en disco, con `ruta` relativa a `config.DATA_DIR`.
    """
    if archivo_subido is None:
        raise ValueError("No se recibió ningún archivo para guardar.")

    nombre_original = getattr(archivo_subido, "name", "") or "evidencia"
    ext = Path(nombre_original).suffix.lstrip(".").lower()

    if ext in config.EXT_FOTO:
        tipo_archivo = "foto"
    elif ext in config.EXT_AUDIO:
        tipo_archivo = "audio"
    else:
        permitidos = ", ".join((*config.EXT_FOTO, *config.EXT_AUDIO))
        raise ValueError(
            f"Formato de archivo no admitido ('.{ext or 'sin extensión'}'). "
            f"Formatos permitidos: {permitidos}."
        )

    datos = _leer_bytes(archivo_subido)
    if not datos:
        raise ValueError("El archivo está vacío y no puede guardarse como evidencia.")
    if len(datos) > config.MAX_BYTES_ARCHIVO:
        limite_mb = config.MAX_BYTES_ARCHIVO // (1024 * 1024)
        raise ValueError(f"El archivo supera el tamaño máximo permitido de {limite_mb} MB.")

    ext_final = ext
    datos_finales = datos
    if ext == "heic":
        datos_finales = _convertir_heic_a_jpg(datos)
        ext_final = "jpg"
        if len(datos_finales) > config.MAX_BYTES_ARCHIVO:
            limite_mb = config.MAX_BYTES_ARCHIVO // (1024 * 1024)
            raise ValueError(
                f"La imagen convertida a JPG supera el tamaño máximo permitido de {limite_mb} MB."
            )

    carpeta = _carpeta_destino(codigo_saber)
    ruta_destino = carpeta / _nombre_unico(ext_final)
    ruta_destino.write_bytes(datos_finales)

    ruta_relativa = ruta_destino.relative_to(config.DATA_DIR).as_posix()
    return {
        "tipo_archivo": tipo_archivo,
        "nombre_original": nombre_original,
        "ruta": ruta_relativa,
        "sha256": _sha256_bytes(datos_finales),
        "tamano_bytes": len(datos_finales),
    }


def procesar_audio_grabado(datos: bytes | Any, codigo_saber: str | None = None) -> dict[str, Any]:
    """Guarda un audio grabado desde `st.audio_input` en formato `.wav`."""
    crudo = _leer_bytes(datos)
    if not crudo:
        raise ValueError("La grabación de audio está vacía.")
    if len(crudo) > config.MAX_BYTES_ARCHIVO:
        limite_mb = config.MAX_BYTES_ARCHIVO // (1024 * 1024)
        raise ValueError(f"La grabación supera el tamaño máximo permitido de {limite_mb} MB.")

    carpeta = _carpeta_destino(codigo_saber)
    ruta_destino = carpeta / _nombre_unico("wav")
    ruta_destino.write_bytes(crudo)

    ruta_relativa = ruta_destino.relative_to(config.DATA_DIR).as_posix()
    return {
        "tipo_archivo": "audio",
        "nombre_original": "grabacion.wav",
        "ruta": ruta_relativa,
        "sha256": _sha256_bytes(crudo),
        "tamano_bytes": len(crudo),
    }


def verificar_huella(ruta_relativa: str | None, sha256: str | None) -> bool:
    """Devuelve True si el archivo existe en disco y su SHA-256 coincide con el esperado."""
    if not ruta_relativa or not sha256:
        return False
    ruta = resolver_ruta(ruta_relativa)
    if not ruta.is_file():
        return False
    actual = _sha256_archivo(ruta)
    return hmac.compare_digest(actual.lower(), str(sha256).strip().lower())


def mostrar_evidencia(ruta_relativa: str | None, tipo_archivo: str) -> None:
    """Muestra una foto o un reproductor de audio en Streamlit, con aviso si falta el archivo."""
    import streamlit as st

    if not ruta_relativa:
        st.warning("Esta evidencia no tiene un archivo asociado.")
        return

    ruta = resolver_ruta(ruta_relativa)
    if not ruta.is_file():
        st.warning(f"No se encontró el archivo de evidencia en disco (`{ruta_relativa}`).")
        return

    if tipo_archivo == "foto":
        try:
            st.image(str(ruta), width="stretch")
        except Exception:
            st.warning(f"No se pudo mostrar la imagen de evidencia (`{ruta_relativa}`).")
    elif tipo_archivo == "audio":
        ext = ruta.suffix.lstrip(".").lower()
        formato = {
            "wav": "audio/wav",
            "mp3": "audio/mpeg",
            "m4a": "audio/mp4",
        }.get(ext, "audio/wav")
        st.audio(ruta.read_bytes(), format=formato)
    elif tipo_archivo == "texto":
        contenido = ruta.read_text(encoding="utf-8", errors="replace").strip()
        if contenido:
            st.markdown(f"> {contenido}")
        else:
            st.info(f"Archivo de evidencia de texto vacío (`{ruta_relativa}`).")
    else:
        st.info(f"Archivo de evidencia: `{ruta_relativa}`")
