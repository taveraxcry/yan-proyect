"""Catálogo de perfiles, avatares, saludos y preguntas frecuentes de los especialistas de Relevo.

Aporta metadatos conversacionales para la interfaz tipo WhatsApp corporativo y para el prompt
de rol en `core/ia.py`. Si la empresa usa otra plantilla, genera valores limpios automáticamente
a partir del cargo y el área de cada persona.
"""
from __future__ import annotations

import sqlite3
from typing import Any

from core import repositorio

PERFILES_ESPECIALISTAS: dict[str, dict[str, Any]] = {
    "Andrés Gómez": {
        "avatar": "🛃",
        "etiqueta_corta": "Aduanas y DEX",
        "saludo": (
            "¡Hola! Soy **Andrés Gómez**, Especialista en Aduanas y Exportaciones. "
            "Te ayudo con trámites del DEX ante la DIAN, subpartidas arancelarias y coordinación con agencia de aduanas. "
            "¿En qué te apoyo hoy?"
        ),
        "chips": [
            "¿Cómo tramito el DEX ante la DIAN?",
            "¿Qué documentos exige la agencia de aduanas?",
            "¿Cómo evito errores con la subpartida y el peso neto?",
        ],
        "guia_referencia": (
            "Para trámites de exportación ante la DIAN en Colombia, valida primero la subpartida arancelaria de 10 dígitos, "
            "cruza factura comercial, lista de empaque y peso neto, y radica la Solicitud de Autorización de Embarque (SAE) "
            "en MUISCA mediante tu agencia de aduanas para obtener el DEX definitivo."
        ),
    },
    "Camila Restrepo": {
        "avatar": "🌍",
        "etiqueta_corta": "Origen y TLC",
        "saludo": (
            "¡Hola! Soy **Camila Restrepo**, Especialista en Origen y TLC. "
            "Pregúntame sobre certificados de origen (DIAN/FNC), criterios de origen y cómo aprovechar aranceles preferenciales en TLC."
        ),
        "chips": [
            "¿Cómo saco un certificado de origen ante la DIAN?",
            "¿Qué es la declaración juramentada de origen?",
            "¿Cómo aprovecho un TLC para pagar menos arancel?",
        ],
        "guia_referencia": (
            "En Colombia, para emitir un certificado de origen preferencial bajo un TLC primero debes radicar la "
            "Declaración Juramentada de Origen en el portal de la DIAN (verificando el criterio de origen del acuerdo) "
            "y luego solicitar el certificado de origen asociado a la factura comercial antes del embarque."
        ),
    },
    "Mateo Vargas": {
        "avatar": "🚢",
        "etiqueta_corta": "Logística e Incoterms",
        "saludo": (
            "¡Hola! Soy **Mateo Vargas**, Coordinador de Logística Internacional. "
            "Te orientó sobre Incoterms 2020 (EXW, FOB, CIF, DDP), reservas con navieras, fletes, seguros y Bill of Lading."
        ),
        "chips": [
            "¿Qué diferencia hay entre FOB y CIF en Incoterms 2020?",
            "¿Qué debo revisar antes de aprobar el Bill of Lading?",
            "¿Con cuánta anticipación reservo el booking con la naviera?",
        ],
        "guia_referencia": (
            "En logística de exportación define desde la oferta el Incoterm 2020 exacto (en FOB entregas a bordo en puerto "
            "colombiano; en CIF sumas flete y seguro internacional), solicita booking con mínimo 10 días de anticipación "
            "y verifica cada dato del borrador del Bill of Lading (BL) antes de su emisión."
        ),
    },
    "Sofía Mendoza": {
        "avatar": "💱",
        "etiqueta_corta": "Divisas y Pagos",
        "saludo": (
            "¡Hola! Soy **Sofía Mendoza**, Analista de Finanzas y Divisas. "
            "Consúltame sobre cartas de crédito, giros directos, reintegro de divisas (Formulario 2 ante el Banco de la República) y costeo de exportación."
        ),
        "chips": [
            "¿Cómo legalizo el reintegro de divisas con el Formulario 2?",
            "¿Qué debo revisar en una carta de crédito antes de embarcar?",
            "¿Qué costos incluyo en una matriz de costeo de exportación?",
        ],
        "guia_referencia": (
            "Para reintegrar divisas de exportación en Colombia debes canalizarlas a través de un Intermediario del Mercado "
            "Cambiario (banco) diligenciando la Declaración de Cambio (Formulario 2) ante el Banco de la República con el "
            "número de DEX y numeral cambiario 1040."
        ),
    },
    "Julián Ortiz": {
        "avatar": "📋",
        "etiqueta_corta": "VUCE / INVIMA / ICA",
        "saludo": (
            "¡Hola! Soy **Julián Ortiz**, Líder de Vistos Buenos y Normativa. "
            "Te ayudo con trámites en la VUCE, permisos INVIMA e ICA, requisitos fitosanitarios y etiquetado internacional."
        ),
        "chips": [
            "¿Cómo verifico si mi producto necesita visto bueno en VUCE?",
            "¿Qué exige el ICA para un certificado fitosanitario?",
            "¿Qué requisitos revisa el INVIMA para exportar alimentos?",
        ],
        "guia_referencia": (
            "Antes de despachar, consulta la subpartida arancelaria en la Ventanilla Única de Comercio Exterior (VUCE) "
            "para confirmar si requiere visto bueno del INVIMA (registro/certificado de exportación) o del ICA "
            "(certificado fitosanitario o zoosanitario) y tramítalo antes de radicar la SAE."
        ),
    },
    "Valentina Cruz": {
        "avatar": "🤝",
        "etiqueta_corta": "Negociación Comercial",
        "saludo": (
            "¡Hola! Soy **Valentina Cruz**, Negociadora Comercial. "
            "Te acompaño con cotizaciones de exportación, contratos internacionales, facturas proforma y negociación con compradores del exterior."
        ),
        "chips": [
            "¿Qué debe incluir una cotización de exportación formal?",
            "¿Qué cláusulas clave pongo en un contrato internacional?",
            "¿Cómo estructuro el anticipo y saldo con un cliente nuevo?",
        ],
        "guia_referencia": (
            "Una cotización de exportación sólida especifica moneda (USD/EUR), Incoterm 2020 con puerto exacto, vigencia "
            "de la oferta, tiempo de entrega y forma de pago segura (anticipo + saldo contra copia de BL o carta de crédito "
            "irrevocable), respaldada por factura proforma firmada."
        ),
    },
}


def perfil_especialista(persona: dict[str, Any]) -> dict[str, Any]:
    """Enriquece una fila de `persona` con avatar, etiqueta corta, saludo, chips y guía de referencia."""
    nombre = str(persona.get("nombre") or "Especialista")
    cargo = str(persona.get("cargo") or persona.get("area") or "Especialista")
    area = str(persona.get("area") or "General")
    base = PERFILES_ESPECIALISTAS.get(nombre)
    if base:
        return {
            **persona,
            "avatar": base["avatar"],
            "etiqueta_corta": base["etiqueta_corta"],
            "saludo": base["saludo"],
            "chips": list(base["chips"]),
            "guia_referencia": base["guia_referencia"],
        }
    return {
        **persona,
        "avatar": "👤",
        "etiqueta_corta": cargo[:24],
        "saludo": (
            f"¡Hola! Soy **{nombre}**, {cargo} ({area}). "
            "Pregúntame cualquier duda práctica sobre mi área y te ayudo."
        ),
        "chips": [
            f"¿Cuál es el paso a paso principal en {area}?",
            f"¿Qué errores comunes debo evitar en {area}?",
            f"¿Qué documentos o soportes exige {area}?",
        ],
        "guia_referencia": (
            f"Como guía práctica en {area}, verifica primero los requisitos y soportes previos, "
            "documenta cada paso crítico y valida los datos clave antes del cierre operativo."
        ),
    }


def listar_especialistas(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Lista los especialistas visibles en la barra lateral (colaboradores activos en orden lógico)."""
    personas = repositorio.listar_personas(conn, solo_activas=True)
    colaboradores = [p for p in personas if p.get("rol") != "responsable"]
    if not colaboradores:
        colaboradores = personas
    orden_preferido = list(PERFILES_ESPECIALISTAS.keys())

    def _clave_orden(p: dict[str, Any]) -> tuple[int, str]:
        nom = p.get("nombre") or ""
        return (orden_preferido.index(nom) if nom in orden_preferido else 999, nom)

    colaboradores.sort(key=_clave_orden)
    return [perfil_especialista(p) for p in colaboradores]


def obtener_responsable_panel(conn: sqlite3.Connection) -> dict[str, Any] | None:
    """Devuelve la gerente/responsable (Laura) para abrir el Panel de Gerencia."""
    personas = repositorio.listar_personas(conn, solo_activas=True)
    for p in personas:
        if p.get("rol") == "responsable":
            return p
    return personas[0] if personas else None
