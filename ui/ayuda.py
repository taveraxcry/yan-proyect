"""Guía reutilizable '¿Cómo funciona?' para el Panel y la página de Ayuda.

Para colaboradores usa lenguaje 100 % sencillo. La sección académica (Intellectus,
Sveiby, SECI y fórmulas) solo se muestra a responsables.
"""
from __future__ import annotations

import pandas as pd
import streamlit as st

from core import auth, calculos, config


def _fmt_decimal(valor: float, decimales: int = 2) -> str:
    return f"{valor:.{decimales}f}".replace(".", ",")


def mostrar_ayuda() -> None:
    """Renderiza la guía completa de Relevo adaptada al rol actual."""
    nombre_app = getattr(config, "NOMBRE_APP", "Relevo")
    lema = getattr(config, "LEMA", "Que el conocimiento no se vaya con la persona")
    es_responsable = auth.es_responsable()

    st.subheader(f"❓ ¿Cómo funciona {nombre_app}?")
    st.caption(lema)

    st.write(
        f"**{nombre_app}** funciona como una **conversación**: no necesitas llenar formularios largos. "
        "Desde el chat, los expertos (**mentores**) cuentan cómo hacen su trabajo, los compañeros (**aprendices**) "
        "hacen preguntas y practican, y los gerentes consultan riesgos y prioridades."
    )
    st.info(
        "**Pacto de confianza (Ley 1581 de 2012):** Lo que compartes queda siempre con tu nombre, "
        "se usa para formar al equipo y **no para reemplazarte**. Cuando alguien aprende de ti y "
        "completa el relevo, recibes el título de Mentor y un bono."
    )

    st.markdown("#### El ciclo de un relevo dentro del chat")
    st.markdown(
        """
1. **☕ Conversación (Café):** el mentor conversa con el chat contando cómo hace una tarea paso a paso (texto o audio).
2. **📝 Procedimiento:** con esa charla se crea una guía con el nombre del mentor; al validarla un responsable, el paso del proceso queda **documentado**.
3. **💬 Preguntas en el chat:** cualquier aprendiz pregunta sus dudas y el chat responde citando al mentor autor (o registra una **laguna** si falta información).
4. **🎯 Simulacro y práctica:** el aprendiz responde 5 preguntas (aprueba con 80 % o más) y el mentor confirma *«Lo vi hacer la tarea»*; el paso queda **probado**.
5. **🏅 Reconocimiento:** baja el riesgo de la empresa y el mentor recibe su **Título de Mentor** y su **bono**.
"""
    )

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("**Dominio por persona (0 a 4)**")
        st.dataframe(
            pd.DataFrame([{"Nivel": k, "Significado": v} for k, v in config.ESCALA_DOMINIO.items()]),
            width="stretch",
            hide_index=True,
        )
    with c2:
        st.markdown("**Niveles de cobertura por paso del proceso**")
        st.dataframe(
            pd.DataFrame(
                [
                    {"Nivel": "Sin respaldo", "Significado": "Nadie domina el saber a nivel 2 o más."},
                    {"Nivel": "Declarado", "Significado": "Alguien lo sabe, sin procedimiento validado."},
                    {"Nivel": "Documentado", "Significado": "Tiene procedimiento validado que lo cubre."},
                    {"Nivel": "Probado", "Significado": "Además tiene simulacro aprobado y práctica confirmada."},
                ]
            ),
            width="stretch",
            hide_index=True,
        )

    st.warning("Regla clave: **nadie puede validar su propio trabajo ni borrar la bitácora**.")

    if es_responsable:
        st.divider()
        st.markdown("#### Modelo teórico y fórmulas (para responsables)")
        st.write(
            f"**{nombre_app}** integra el **Modelo Intellectus** (mapa de procesos como Capital Estructural), "
            "el enfoque de riesgo de **Sveiby** y el **ciclo SECI de Nonaka y Takeuchi** operando dentro del chat:"
        )
        st.dataframe(
            pd.DataFrame(
                [
                    {"Fase SECI": "Socialización", "En la conversación": "Acompañamiento práctico mentor ↔ aprendiz y confirmación en campo."},
                    {"Fase SECI": "Exteriorización", "En la conversación": "Charla del Café convertida en procedimiento escrito con autoría."},
                    {"Fase SECI": "Combinación", "En la conversación": "Validación, mapa de procesos y respuestas citadas en el chat."},
                    {"Fase SECI": "Interiorización", "En la conversación": "Simulacro práctico (≥ 80 %) y dominio verificado."},
                ]
            ),
            width="stretch",
            hide_index=True,
        )

        s_ej = calculos.solidez(1, 1)
        r_ej = calculos.riesgo(5, s_ej)
        e_ej = calculos.exposicion(160, 10, 25_000, 1_500_000)
        cr_ej = calculos.capital_en_riesgo(e_ej, s_ej)
        s_ej2 = calculos.solidez(2, 3)
        cr_ej2 = calculos.capital_en_riesgo(e_ej, s_ej2)
        reduccion_ej = cr_ej - cr_ej2
        bono_ej = reduccion_ej * 0.05

        with st.expander("Fórmulas y ejemplo numérico (aplicable a cualquier sector)", expanded=False):
            st.markdown(
                f"""
- **Respaldo R(n):** `0 → 0,0 · 1 → 0,3 · 2 → 0,8 · ≥ 3 → 1,0` (personas con nivel ≥ 2).
- **Solidez S (%):** `(R(n) + nivel_doc / 3) / 2 × 100`.
- **Riesgo:** `criticidad × (1 − S / 100)` (🔴 ≥ 3,0 · 🟠 1,5 a 3,0 · 🟢 < 1,5).
- **Exposición E:** `horas × valor_hora + días_parada × costo_día_parada`.
- **Capital en riesgo CR:** `E × (1 − S_verificada / 100)`.
- **Bono al mentor:** `porcentaje_bono × (CR_antes − CR_después)`.

**Ejemplo ilustrativo (cualquier sector):** saber de criticidad 5 con exposición **{calculos.formato_pesos(e_ej)}**:
antes (`n = 1`, `d = 1`) → Solidez **{calculos.formato_porcentaje(s_ej)}**, Riesgo **{_fmt_decimal(r_ej, 2)}**, CR **{calculos.formato_pesos(cr_ej)}**;
tras completar el relevo (`n = 2`, `d = 3`) → Solidez **{calculos.formato_porcentaje(s_ej2)}**, CR **{calculos.formato_pesos(cr_ej2)}**,
riesgo eliminado **{calculos.formato_pesos(reduccion_ej)}**, bono (5,0 %) = **{calculos.formato_pesos(bono_ej)}**.
"""
            )
