"""Página 6 — Ayuda y guía del modelo SIGCI (visible para todos los roles)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core import calculos, config  # noqa: E402

st.set_page_config(page_title="Ayuda — SIGCI", page_icon="❓", layout="wide")

st.title("❓ Ayuda y guía del modelo SIGCI")
st.caption("Explicación sencilla de cómo funciona SIGCI, sus escalas, fórmulas e indicadores.")

# ---------------------------------------------------------------------------
# 1. Qué es SIGCI
# ---------------------------------------------------------------------------
st.header("1. ¿Qué es SIGCI?")
st.write(
    "**SIGCI (Sistema de Gestión de Capital Intelectual)** es una herramienta local para que una pyme "
    "identifique qué sabe hacer, quién lo domina, qué tan bien está documentado y cuánto le costaría "
    "perder ese conocimiento en pesos colombianos (COP)."
)
st.info(
    "Todo funciona de manera local (sin internet ni servicios externos). Ningún registro se borra: "
    "cada cambio queda guardado en una **bitácora inmutable** y cada archivo adjunto tiene una "
    "**huella digital SHA-256** que permite comprobar que no ha sido alterado."
)

# ---------------------------------------------------------------------------
# 2. Escalas de dominio y documentación
# ---------------------------------------------------------------------------
st.header("2. Escalas de evaluación")
c1, c2 = st.columns(2)

with c1:
    st.subheader("Dominio por persona (0 a 4)")
    tabla_dom = pd.DataFrame(
        [{"Nivel": k, "Significado": v} for k, v in config.ESCALA_DOMINIO.items()]
    )
    st.dataframe(tabla_dom, width="stretch", hide_index=True)
    st.caption(
        f"Para los cálculos de respaldo humano solo cuentan las personas con nivel "
        f"**≥ {config.NIVEL_MINIMO_DOMINIO}** (*{config.ESCALA_DOMINIO[config.NIVEL_MINIMO_DOMINIO]}*)."
    )

with c2:
    st.subheader("Documentación del saber (0 a 3)")
    tabla_doc = pd.DataFrame(
        [{"Nivel": k, "Significado": v} for k, v in config.ESCALA_DOCUMENTACION.items()]
    )
    st.dataframe(tabla_doc, width="stretch", hide_index=True)
    st.caption("La documentación normalizada se calcula como `nivel / 3` (entre 0 y 1).")

# ---------------------------------------------------------------------------
# 3. Niveles de soporte
# ---------------------------------------------------------------------------
st.header("3. Niveles de soporte: declarado, soportado y verificado")
s1, s2, s3 = st.columns(3)
with s1:
    st.markdown("#### 📝 Declarado")
    st.write(
        "Es lo que la empresa dice saber o tener documentado sin archivo de respaldo todavía. "
        "Solo cuenta en los **indicadores declarados**."
    )
with s2:
    st.markdown("#### 📎 Soportado")
    st.write(
        "Tiene un aporte o evidencia adjunta (texto, foto o audio con huella SHA-256), pero aún "
        "está **En revisión**. Sigue contando únicamente en los indicadores declarados."
    )
with s3:
    st.markdown("#### ✅ Verificado")
    st.write(
        "Un **responsable distinto de quien subió la evidencia** la revisó y validó. "
        "Solo entonces actualiza los **indicadores verificados** y reduce el capital en riesgo."
    )

st.warning("Regla clave de gobernanza: **nadie puede validar lo que subió**.")

# ---------------------------------------------------------------------------
# 4. Fórmulas con ejemplo numérico
# ---------------------------------------------------------------------------
st.header("4. Fórmulas y ejemplo numérico paso a paso")

st.markdown(
    """
1. **Respaldo humano $R(n)$** según el número $n$ de personas con nivel $\\ge 2$:
   - $0$ personas → `0,0` · $1$ persona → `0,3` · $2$ personas → `0,8` · $3$ o más personas → `1,0`.
2. **Documentación normalizada $D$:** $D = \\text{nivel\\_doc} / 3$.
3. **Solidez del saber $S$ (%):** $S = \\frac{R(n) + D}{2} \\times 100$.
4. **Riesgo:** $\\text{Riesgo} = \\text{criticidad} \\times (1 - S/100)$.
   - 🔴 **Rojo:** $\\ge 3{,}0$ · 🟠 **Amarillo:** $1{,}5$ a $3{,}0$ · 🟢 **Verde:** $< 1{,}5$.
5. **Exposición económica $E$ (COP):** $E = (\\text{horas\\_aprendizaje} \\times \\text{valor\\_hora}) + (\\text{días\\_parada} \\times \\text{costo\\_día\\_parada})$.
6. **Capital en riesgo $CR$ (COP):** $CR = E \\times (1 - S_{\\text{verificada}}/100)$.
7. **Conocimiento respaldado (ICC, %):** $\\text{ICC} = \\frac{\\sum (\\text{criticidad}_i \\times S_i)}{\\sum \\text{criticidad}_i}$.
"""
)

with st.expander("Ejemplo numérico con SAB-001 (Datos ilustrativos)", expanded=True):
    s_ej = calculos.solidez(1, 1)
    r_ej = calculos.riesgo(5, s_ej)
    e_ej = calculos.exposicion(160, 10, 25_000, 1_500_000)
    cr_ej = calculos.capital_en_riesgo(e_ej, s_ej)

    s_ej2 = calculos.solidez(2, 1)
    cr_ej2 = calculos.capital_en_riesgo(e_ej, s_ej2)

    st.markdown(
        f"""
Supongamos el saber **SAB-001** (*Tramitar la exportación*, criticidad **5**, 160 horas de aprendizaje,
10 días de parada, valor hora **{calculos.formato_pesos(25_000)}**, costo día parada **{calculos.formato_pesos(1_500_000)}**):

- **Exposición total $E$:** $160 \\times \\$25.000 + 10 \\times \\$1.500.000 =$ **{calculos.formato_pesos(e_ej)}**.
- **Con 1 persona ($n=1$) y notas sueltas ($d=1$):**
  - $R(1) = 0{{,}}3$ y $D = 1/3 \\approx 0{{,}}333$.
  - Solidez $S = \\frac{{0{{,}}3 + 0{{,}}333}}{{2}} \\times 100 =$ **{calculos.formato_porcentaje(s_ej)}**.
  - Riesgo $= 5 \\times (1 - 0{{,}}317) =$ **{r_ej:.2f}** (🔴 rojo).
  - Capital en riesgo $CR =$ **{calculos.formato_pesos(cr_ej)}**.
- **Si se capacita y valida a una segunda persona ($n=2$, $d=1$):**
  - $R(2) = 0{{,}}8$, la solidez sube a **{calculos.formato_porcentaje(s_ej2)}** y el capital en riesgo baja a **{calculos.formato_pesos(cr_ej2)}**.
"""
    )

# ---------------------------------------------------------------------------
# 5. Qué significa cada indicador del Balance
# ---------------------------------------------------------------------------
st.header("5. ¿Qué significa cada indicador del Balance?")
indicadores_info = pd.DataFrame(
    [
        {
            "Indicador": "Conocimiento respaldado (ICC)",
            "Qué mide": "Porcentaje promedio de solidez de la empresa, ponderado por criticidad.",
            "Cómo leerlo": "Muestra primero el valor verificado y como referencia el declarado. La brecha indica cuánto falta respaldar con evidencias.",
        },
        {
            "Indicador": "Dependencias críticas",
            "Qué mide": "Saberes con criticidad ≥ 4 que solo domina 1 persona (o ninguna).",
            "Cómo leerlo": "Cada dependencia crítica es un punto único de falla si esa persona se ausenta.",
        },
        {
            "Indicador": "Capital en riesgo total",
            "Qué mide": "Suma en pesos colombianos (COP) del impacto económico no cubierto por solidez verificada.",
            "Cómo leerlo": "Baja cada vez que se valida una capacitación o documentación sobre un saber.",
        },
        {
            "Indicador": "Ahorro comprobado",
            "Qué mide": "Suma de (valor antes − valor después) × valor unitario en acciones cerradas con evidencia verificada.",
            "Cómo leerlo": "Cuantifica el retorno económico comprobado de las mejoras implementadas.",
        },
    ]
)
st.dataframe(indicadores_info, width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# 6. Glosario corto
# ---------------------------------------------------------------------------
st.header("6. Glosario corto")
glosario = pd.DataFrame(
    [
        {"Término": "Saber", "Definición": "Conocimiento o habilidad clave para que la empresa opere y entregue valor."},
        {"Término": "Capital humano", "Definición": f"{config.COMPONENTES['humano']}: habilidades, criterio y experiencia del equipo."},
        {"Término": "Capital estructural", "Definición": f"{config.COMPONENTES['estructural']}: procedimientos, listas de chequeo y sistemas internos."},
        {"Término": "Capital relacional", "Definición": f"{config.COMPONENTES['relacional']}: vínculos y negociación con clientes, proveedores y aliados."},
        {"Término": "Evidencia", "Definición": "Archivo (texto, foto o audio) que demuestra que una persona domina o documentó un saber."},
        {"Término": "Huella SHA-256", "Definición": "Código único calculado sobre cada archivo; si cambia un solo byte, la huella deja de coincidir."},
        {"Término": "Bitácora inmutable", "Definición": "Registro histórico protegido por la base de datos que no se puede editar ni borrar."},
        {"Término": "Datos ilustrativos", "Definición": "Etiqueta que identifica los datos de ejemplo del piloto Café Altura S.A.S."},
    ]
)
st.dataframe(glosario, width="stretch", hide_index=True)
