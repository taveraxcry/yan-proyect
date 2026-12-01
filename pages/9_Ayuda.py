"""Página 9 — Ayuda y guía de Relevo (visible para todos los roles).

Para colaboradores usa lenguaje 100 % sencillo y cercano.
Los términos académicos del modelo (Intellectus, Sveiby, SECI de Nonaka y Takeuchi,
capital humano/estructural/relacional, ICC y fórmulas) se muestran solo a responsables.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402
import streamlit as st  # noqa: E402

from core import auth, calculos, config  # noqa: E402

nombre_app = getattr(config, "NOMBRE_APP", "Relevo")
lema = getattr(config, "LEMA", "Que el conocimiento no se vaya con la persona")
st.set_page_config(page_title=f"Ayuda — {nombre_app}", page_icon="❓", layout="wide")


def _fmt_decimal(valor: float, decimales: int = 2) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


es_responsable = auth.es_responsable()

st.title(f"❓ Ayuda — {nombre_app}")
st.caption(f"{lema}. Guía sencilla sobre cómo funciona el sistema de relevos y respaldo del conocimiento.")

# ---------------------------------------------------------------------------
# 1. Qué es Relevo y el Pacto
# ---------------------------------------------------------------------------
st.header(f"1. ¿Qué es {nombre_app}?")
st.write(
    f"**{nombre_app}** ayuda a que las personas con experiencia (**mentores**) compartan lo que saben "
    "con otros compañeros (**aprendices**) en una charla guiada, reciban reconocimiento y un bono cuando "
    "alguien aprende de ellos, y la empresa reduzca el riesgo de quedarse sin saber hacer una tarea clave."
)
st.info(
    "**El Pacto de confianza (Ley 1581 de 2012):** Lo que compartes queda siempre con tu nombre, "
    "se usa para formar a tu equipo y **no para reemplazarte**. Cuando un compañero aprende de ti y "
    "completa el relevo, recibes el título de Mentor y un bono."
)

# ---------------------------------------------------------------------------
# 2. Cómo funciona un relevo paso a paso
# ---------------------------------------------------------------------------
st.header("2. ¿Cómo funciona un relevo y el mapa de procesos?")
st.markdown(
    """
1. **🗺️ Mapa de procesos:** la empresa define sus procesos, los pasos de cada uno y qué saberes requiere cada paso.
2. **☕ Café:** el mentor conversa con el asistente (por texto o audio) contando cómo hace la tarea paso a paso.
3. **📝 Procedimiento:** con esa charla se arma un borrador que el mentor revisa, edita y aprueba con su nombre; al validarlo un responsable, los pasos cubiertos pasan a **documentado**.
4. **💬 Aprendizaje con el Asistente:** el aprendiz estudia la guía y pregunta dudas al Asistente (que siempre cita al mentor autor).
5. **🎯 Simulacro:** el aprendiz responde 5 preguntas prácticas (aprueba con 80 % o más) y el mentor confirma *«Lo vi hacer la tarea»*; el paso queda **probado**.
6. **🏅 Reconocimiento:** el aprendiz queda respaldado en el saber, el mentor recibe su **título de Mentor** y se calcula su **bono**.
"""
)

st.subheader("Niveles de cobertura de cada paso del proceso")
tabla_pasos = pd.DataFrame(
    [
        {"Nivel": "Sin respaldo", "Qué significa": "Nadie en el equipo domina todavía el saber a nivel 2 o más."},
        {"Nivel": "Declarado", "Qué significa": "Alguien sabe hacerlo, pero aún no hay procedimiento validado."},
        {"Nivel": "Documentado", "Qué significa": "Ya existe un procedimiento validado que cubre ese paso."},
        {"Nivel": "Probado", "Qué significa": "Además del procedimiento validado, un aprendiz aprobó el simulacro y la práctica."},
    ]
)
st.dataframe(tabla_pasos, width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# 3. Escalas y estados de respaldo
# ---------------------------------------------------------------------------
st.header("3. Escalas y estados de respaldo")
c1, c2 = st.columns(2)

with c1:
    st.subheader("¿Qué tanto sabe hacer una persona? (0 a 4)")
    tabla_dom = pd.DataFrame([{"Nivel": k, "Significado": v} for k, v in config.ESCALA_DOMINIO.items()])
    st.dataframe(tabla_dom, width="stretch", hide_index=True)
    st.caption(
        f"Una persona cuenta como respaldo desde nivel **{config.NIVEL_MINIMO_DOMINIO}** "
        f"(*{config.ESCALA_DOMINIO[config.NIVEL_MINIMO_DOMINIO]}*)."
    )

with c2:
    st.subheader("¿Qué tan bien está escrito el saber? (0 a 3)")
    tabla_doc = pd.DataFrame([{"Nivel": k, "Significado": v} for k, v in config.ESCALA_DOCUMENTACION.items()])
    st.dataframe(tabla_doc, width="stretch", hide_index=True)
    st.caption("Cuando un procedimiento se valida pasa a nivel 2; cuando un aprendiz lo prueba en un relevo pasa a nivel 3.")

s1, s2, s3 = st.columns(3)
s1.markdown("#### 📝 Declarado\nLo que la empresa dice saber sin evidencia validada todavía.")
s2.markdown("#### 📎 Soportado\nTiene archivo o procedimiento en revisión, pendiente de validación.")
s3.markdown("#### ✅ Verificado\nAprobado por un responsable distinto de quien subió la evidencia.")

st.warning("Regla de control: **nadie puede validar su propio trabajo ni borrar el historial (bitácora)**.")

# ---------------------------------------------------------------------------
# 4. Glosario sencillo (sin jerga académica)
# ---------------------------------------------------------------------------
st.header("4. Glosario sencillo")
glosario_base = [
    {"Término": "Mentor / Aprendiz", "Significado": "Papeles dentro de un relevo: puedes ser mentor en un saber y aprendiz en otro."},
    {"Término": "Café", "Significado": "Charla guiada para capturar lo que sabe un mentor sin llenar formatos largos."},
    {"Término": "Laguna", "Significado": "Pregunta hecha al Asistente que todavía ningún procedimiento validado responde."},
    {"Término": "Saber", "Significado": "Tarea o conocimiento clave para que la empresa opere bien."},
    {"Término": config.COMPONENTES["humano"], "Significado": "Experiencia, criterio y habilidades del equipo."},
    {"Término": config.COMPONENTES["estructural"], "Significado": "Procedimientos, guías, trámites y registros internos."},
    {"Término": config.COMPONENTES["relacional"], "Significado": "Vínculos y acuerdos con clientes, proveedores y aliados."},
    {"Término": "Huella digital (SHA-256)", "Significado": "Código único de cada archivo para comprobar que no ha sido alterado."},
]
st.dataframe(pd.DataFrame(glosario_base), width="stretch", hide_index=True)

# ---------------------------------------------------------------------------
# 5. Sección exclusiva para responsables: modelo teórico y fórmulas
# ---------------------------------------------------------------------------
if es_responsable:
    st.divider()
    st.header("5. Modelo teórico e indicadores del Balance (para responsables)")

    st.write(
        f"**{nombre_app}** integra el enfoque de **Capital Intelectual** (Modelo Intellectus y Monitor de Activos Intangibles de Sveiby) "
        "con la espiral **SECI** de creación de conocimiento de **Nonaka y Takeuchi**:"
    )
    tabla_seci = pd.DataFrame(
        [
            {"Fase SECI": "Socialización", "En la app": "Acompañamiento práctico mentor ↔ aprendiz y confirmación en campo."},
            {"Fase SECI": "Exteriorización", "En la app": "Entrevista en el Café convertida en procedimiento escrito con autoría."},
            {"Fase SECI": "Combinación", "En la app": "Validación, inventario, biblioteca del Asistente y detección de lagunas."},
            {"Fase SECI": "Interiorización", "En la app": "Estudio con el Asistente, simulacro práctico (≥ 80 %) y dominio verificado."},
        ]
    )
    st.dataframe(tabla_seci, width="stretch", hide_index=True)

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
        s_ej2 = calculos.solidez(2, 3)
        cr_ej2 = calculos.capital_en_riesgo(e_ej, s_ej2)
        reduccion_ej = cr_ej - cr_ej2
        bono_ej = reduccion_ej * 0.05

        st.markdown(
            f"""
1. **Respaldo humano R(n)** (personas con nivel ≥ 2): `0 → 0,0 · 1 → 0,3 · 2 → 0,8 · ≥ 3 → 1,0`.
2. **Documentación normalizada D:** `nivel_doc / 3`.
3. **Solidez S (%):** `(R(n) + D) / 2 × 100`.
4. **Riesgo:** `criticidad × (1 − S / 100)` (🔴 ≥ 3,0 · 🟠 1,5 a 3,0 · 🟢 < 1,5).
5. **Exposición E (COP):** `horas_aprendizaje × valor_hora + días_parada × costo_día_parada`.
6. **Capital en riesgo CR (COP):** `E × (1 − S_verificada / 100)`.
7. **ICC (%):** `Σ(criticidad × S) / Σ criticidad`.
8. **Reducción de riesgo y bono al mentor:** `bono = porcentaje_bono × (CR_antes − CR_después)`.

**Ejemplo numérico ilustrativo (aplicable a cualquier sector — manufactura, salud, comercio, tecnología o agroindustria):**
Supongamos un saber crítico de nivel **5** con 160 horas de aprendizaje, 10 días de parada, valor hora **{calculos.formato_pesos(25_000)}** y costo por día de parada **{calculos.formato_pesos(1_500_000)}**:
- Exposición `E` = `160 × $25.000 + 10 × $1.500.000` = **{calculos.formato_pesos(e_ej)}**.
- Antes del relevo (`n = 1`, `d = 1`): Solidez **{calculos.formato_porcentaje(s_ej)}**, Riesgo **{_fmt_decimal(r_ej, 2)}**, Capital en riesgo **{calculos.formato_pesos(cr_ej)}**.
- Al completar el relevo (`n = 2`, `d = 3`): Solidez **{calculos.formato_porcentaje(s_ej2)}**, Capital en riesgo **{calculos.formato_pesos(cr_ej2)}**.
- **Riesgo eliminado:** **{calculos.formato_pesos(reduccion_ej)}** → con bono del 5,0 %, el mentor recibe **{calculos.formato_pesos(bono_ej)}**.
"""
        )
