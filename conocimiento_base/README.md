# Base de Conocimiento Oficial de Agentes — Relevo

**Fecha de actualización:** `2026-12-01`  
**Total de agentes:** 6  
**Total de fichas:** 72 (**62** `verificado` · **10** `requiere_verificacion`)

Esta carpeta contiene las fichas de conocimiento verificadas en fuentes oficiales colombianas e internacionales para los 6 especialistas de Negocios Internacionales de **Relevo**.

---

## Tabla de equivalencias (`agente_id`) y resumen de fichas

> Todos los `agente_id` coinciden exactamente con `core/config.py` (`AGENTES_IDS`) y cargan en `core/base_oficial.py` con **0 errores**:

| `agente_id` | Archivo | Especialista / Área | Total fichas | `verificado` | `requiere_verificacion` |
|---|---|---|---:|---:|---:|
| `aduanas` | `conocimiento_base/aduanas.json` | Andrés Gómez — Aduanas y DEX | 12 | 8 | 4 |
| `origen_tlc` | `conocimiento_base/origen_tlc.json` | Camila Restrepo — Origen y TLC | 12 | 11 | 1 |
| `logistica` | `conocimiento_base/logistica.json` | Mateo Vargas — Logística e Incoterms | 12 | 12 | 0 |
| `finanzas_divisas` | `conocimiento_base/finanzas_divisas.json` | Sofía Mendoza — Divisas y Pagos | 12 | 10 | 2 |
| `vistos_buenos` | `conocimiento_base/vistos_buenos.json` | Julián Ortiz — VUCE / INVIMA / ICA | 12 | 11 | 1 |
| `negociacion` | `conocimiento_base/negociacion.json` | Valentina Cruz — Negociación Comercial | 12 | 10 | 2 |
| **Total** | **6 archivos JSON** | **6 especialistas** | **72** | **62** | **10** |

---

## Formato JSON validado

Cada archivo `conocimiento_base/<agente_id>.json` sigue este esquema exacto:

```json
{
  "agente_id": "aduanas_dex",
  "area": "Aduanas y DEX",
  "actualizado": "2026-12-01",
  "fichas": [
    {
      "id": "ADU-001",
      "tema": "...",
      "pregunta_tipo": "¿...?",
      "respuesta_md": "Respuesta clara en Markdown, con listas en líneas separadas",
      "pasos": ["..."],
      "entidades": ["..."],
      "normas": [{"nombre": "...", "numero": "...", "anio": "..."}],
      "fuentes": [{"titulo": "...", "url": "https://...", "fecha_consulta": "2026-12-01"}],
      "palabras_clave": ["..."],
      "vigencia": "verificado",
      "nota": "..."
    }
  ]
}
```

## Criterios de verificación aplicados
- Todas las URLs citadas fueron abiertas y verificadas en vivo el `2026-12-01` (DIAN, Función Pública — Decreto 1165 de 2019, MinCIT, `tlc.gov.co`, VUCE, Banco de la República, INVIMA, ICA / SISPAP, Superintendencia de Transporte, SPRBUN, ProColombia / Colombia Trade, Cámara de Comercio Internacional — Incoterms® 2020).
- Las cifras variables (tarifas de arancel, IVA, UVT, TRM, tarifas de entidades y fletes) indican explícitamente cómo y dónde consultarlas en la entidad oficial en lugar de fijar valores que caducan.
- Las fichas donde un texto normativo completo no pudo abrirse directamente (p. ej. `secretariasenado.gov.co` por timeout o decretos con enlace roto en Función Pública) o donde aplican umbrales/reglamentos específicos cambiantes quedaron marcadas explícitamente como `"requiere_verificacion"` con la explicación en `"nota"`.
