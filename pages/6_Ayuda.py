"""Página 6 — Ayuda y guía de uso de SIGCI (visible para todos los roles).

Para colaboradores usa exclusivamente lenguaje sencillo y cotidiano.
Los términos académicos del modelo (capital humano, estructural, relacional, ICC) y las
fórmulas detalladas se muestran únicamente en la sección para responsables.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core import auth, calculos, config  # noqa: E402

st.set_page_config(page_title="Ayuda — SIGCI", page_icon="❓", layout="wide")


def _fmt_decimal(valor: float, decimales: int = 2) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


es_responsable = auth.es_responsable()

st.title("❓ Ayuda y guía de SIGCI")
st.caption("Cómo funciona la aplicación, sus escalas y cómo se cuidan los saberes de la empresa.")

# ---------------------------------------------------------------------------
# 1. Qué es SIGCI (lenguaje sencillo para todos)
# ---------------------------------------------------------------------------
st.header("1. ¿Qué es SIGCI?")
st.write(
    "**SIGCI** es una herramienta local para guardar y cuidar lo que sabemos hacer en la empresa: "
    "quién domina cada tarea importante, qué tan bien está escrita y qué evidencias respaldan ese conocimiento."
)
st.info(
    "Todo funciona en este equipo, sin depender de internet. Ningún registro se borra: "
    "cada cambio queda anotado en un **historial protegido (bitácora)** y cada archivo adjunto recibe una "
    "**huella digital** que permite comprobar que no ha sido modificado."
)

# ---------------------------------------------------------------------------
# 2. Escalas de dominio y documentación
# ---------------------------------------------------------------------------
st.header("2. Escalas de evaluación")
c1, c2 = st.columns(2)

with c1:
    st.subheader("¿Qué tanto sabe hacer una persona? (0 a 4)")
    tabla_dom = pd.DataFrame(
        [{"Nivel": k, "Significado": v} for k, v in config.ESCALA_DOMINIO.items()]
    )
    st.dataframe(tabla_dom, width="stretch", hide_index=True)
    st.caption(
        f"Una persona cuenta como respaldo cuando está en nivel **{config.NIVEL_MINIMO_DOMINIO}** "
        f"(*{config.ESCALA_DOMINIO[config.NIVEL_MINIMO_DOMINIO]}*) o superior."
    )

with c2:
    st.subheader("¿Qué tan bien está escrito el saber? (0 a 3)")
    tabla_doc = pd.DataFrame(
        [{"Nivel": k, "Significado": v} for k, v in config.ESCALA_DOCUMENTACION.items()]
    )
    st.dataframe(tabla_doc, width="stretch", hide_index=True)
    st.caption("Entre mejor documentado esté un saber, más fácil es enseñarlo y menos depende de una sola persona.")

# ---------------------------------------------------------------------------
# 3. Niveles de soporte
# ---------------------------------------------------------------------------
st.header("3. Estados de respaldo: declarado, soportado y verificado")
s1, s2, s3 = st.columns(3)
with s1:
    st.markdown("#### 📝 Declarado")
    st.write(
        "Es lo que la empresa dice saber o tener escrito sin archivo todavía. "
        "Sirve como referencia inicial."
    )
with s2:
    st.markdown("#### 📎 Soportado")
    st.write(
        "Ya tiene una foto, audio o texto adjunto, pero está **En revisión** esperando "
        "que un responsable lo revise."
    )
with s3:
    st.markdown("#### ✅ Verificado")
    st.write(
        "Un **responsable distinto de quien subió la evidencia** la revisó y aprobó. "
        "Solo entonces cuenta como respaldo comprobado."
    )

st.warning("Regla importante: **nadie puede aprobar lo que subió**.")

# ---------------------------------------------------------------------------
# 4. Tipos de saberes y glosario sencillo (sin jerga académica)
# ---------------------------------------------------------------------------
st.header("4. Glosario sencillo")
glosario_base = [
    {"Término": "Saber", "Significado": "Tarea o conocimiento clave para que la empresa funcione bien."},
    {"Término": config.COMPONENTES["humano"], "Significado": "Habilidades, experiencia y criterio de las personas del equipo."},
    {"Término": config.COMPONENTES["estructural"], "Significado": "Guías, listas de chequeo, trámites y registros internos."},
    {"Término": config.COMPONENTES["relacional"], "Significado": "Vínculos y acuerdos con clientes, proveedores y aliados."},
    {"Término": "Evidencia", "Significado": "Foto, audio o texto que demuestra que alguien domina o documentó un saber."},
    {"Término": "Huella digital (SHA-256)", "Significado": "Código único de cada archivo; si cambia un solo detalle, la huella deja de coincidir."},
    {"Término": "Bitácora", "Significado": "Historial protegido que guarda cada cambio y no se puede editar ni borrar."},
    {"Término": "Datos ilustrativos", "Significado": "Etiqueta que señala los datos de ejemplo del piloto Café Altura S.A.S."},
]
st.dataframe(pd.DataFrame(glosario_base), width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# 5. Sección exclusiva para responsables: indicadores del Balance y modelo teórico
# ---------------------------------------------------------------------------
if es_responsable:
    st.divider()
    st.header("5. Indicadores del Balance y modelo teórico (para responsables)")

    indicadores_info = pd.DataFrame(
        [
            {
                "Indicador": "Conocimiento respaldado (ICC)",
                "Qué mide": "Porcentaje promedio de solidez de la empresa, ponderado por criticidad.",
                "Cómo leerlo": "Muestra primero el valor verificado y como referencia el declarado. La brecha muestra cuánto falta comprobar con evidencias.",
            },
            {
                "Indicador": "Dependencias críticas",
                "Qué mide": "Saberes con criticidad ≥ 4 que solo domina 1 persona (o ninguna).",
                "Cómo leerlo": "Cada dependencia crítica es un punto único de falla si esa persona falta.",
            },
            {
                "Indicador": "Capital en riesgo total",
                "Qué mide": "Impacto económico en pesos colombianos (COP) no cubierto por solidez verificada.",
                "Cómo leerlo": "Baja cada vez que se valida una capacitación o documentación.",
            },
            {
                "Indicador": "Ahorro comprobado",
                "Qué mide": "Suma de (valor antes − valor después) × valor unitario en acciones cerradas con evidencia verificada.",
                "Cómo leerlo": "Mide el retorno económico comprobado de las acciones de mejora.",
            },
        ]
    )
    st.dataframe(indicadores_info, width="stretch", hide_index=True)

    st.subheader("Componentes del capital intelectual")
    tabla_comp_teo = pd.DataFrame(
        [
            {"Nombre en la app": config.COMPONENTES["humano"], "Término del modelo": "Capital humano"},
            {"Nombre en la app": config.COMPONENTES["estructural"], "Término del modelo": "Capital estructural"},
            {"Nombre en la app": config.COMPONENTES["relacional"], "Término del modelo": "Capital relacional"},
        ]
    )
    st.dataframe(tabla_comp_teo, width="stretch", hide_index=True)

    with st.expander("Fórmulas y ejemplo numérico paso a paso (para responsables)", expanded=True):
        s_ej = calculos.solidez(1, 1)
        r_ej = calculos.riesgo(5, s_ej)
        e_ej = calculos.exposicion(160, 10, 25_000, 1_500_000)
        cr_ej = calculos.capital_en_riesgo(e_ej, s_ej)

        s_ej2 = calculos.solidez(2, 1)
        cr_ej2 = calculos.capital_en_riesgo(e_ej, s_ej2)

        st.markdown(
            f"""
1. **Respaldo humano R(n)** según el número de personas con nivel ≥ 2:
   - 0 personas → `0,0` · 1 persona → `0,3` · 2 personas → `0,8` · 3 o más → `1,0`.
2. **Documentación normalizada D:** `nivel_doc / 3`.
3. **Solidez S (%):** `(R(n) + D) / 2 × 100`.
4. **Riesgo:** `criticidad × (1 − S / 100)`.
   - 🔴 **Rojo:** ≥ 3,0 · 🟠 **Amarillo:** 1,5 a 3,0 · 🟢 **Verde:** < 1,5.
5. **Exposición E (COP):** `horas_aprendizaje × valor_hora + días_parada × costo_día_parada`.
6. **Capital en riesgo CR (COP):** `E × (1 − S_verificada / 100)`.
7. **Índice de Conocimiento Respaldado (ICC, %):** `Σ(criticidad × S) / Σ criticidad`.

**Ejemplo numérico con SAB-001 (Datos ilustrativos):**
Criticidad **5**, 160 horas de aprendizaje, 10 días de parada, valor hora **{calculos.formato_pesos(25_000)}**,
costo día de parada **{calculos.formato_pesos(1_500_000)}**:

- **Exposición E:** `160 × $25.000 + 10 × $1.500.000` = **{calculos.formato_pesos(e_ej)}**.
- **Con 1 persona (n = 1) y notas sueltas (d = 1):**
  - `R(1) = 0,3` y `D = 1 / 3 ≈ 0,333`.
  - **Solidez S:** `(0,3 + 0,333) / 2 × 100` = **{calculos.formato_porcentaje(s_ej)}**.
  - **Riesgo:** `5 × (1 − 0,317)` = **{_fmt_decimal(r_ej, 2)}** (🔴 rojo).
  - **Capital en riesgo CR:** **{calculos.formato_pesos(cr_ej)}**.
- **Si se capacita y valida a una segunda persona (n = 2, d = 1):**
  - `R(2) = 0,8`, la solidez sube a **{calculos.formato_porcentaje(s_ej2)}** y el capital en riesgo baja a **{calculos.formato_pesos(cr_ej2)}**.
"""
        )
