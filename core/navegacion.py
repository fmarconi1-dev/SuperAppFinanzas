"""Navegación entre los lugares de Secretario con botones (Inicio ↔ Finanzas).

`app.py` deja los objetos `st.Page` en `st.session_state["_paginas_nav"]`
(`st.switch_page` necesita el objeto: las páginas son funciones, no archivos).
Para caer en una pestaña concreta de Finanzas, se deja la intención en
`finanzas_ir_a`; `places/finanzas/home.py` la aplica antes de dibujar las
pestañas.
"""

from __future__ import annotations

import streamlit as st

#: Clave de la intención «abrir Finanzas en esta pestaña».
CLAVE_IR_A = "finanzas_ir_a"


def ir_a(lugar: str, pestana: str | None = None) -> None:
    """Navega a «inicio» o «finanzas» (con la pestaña de Finanzas a abrir)."""
    paginas = st.session_state.get("_paginas_nav") or {}
    pagina = paginas.get(lugar)
    if pagina is None:      # fuera de la app real (tests aislados): no navega
        return
    if pestana:
        st.session_state[CLAVE_IR_A] = pestana
    st.switch_page(pagina)
