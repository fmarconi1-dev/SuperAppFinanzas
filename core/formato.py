"""Formato numérico argentino sin dependencias de ningún lugar (`places/`).

Vive en `core/` para que Inicio y Finanzas lo compartan sin importarse entre sí.
`places/finanzas/helpers/_format.py` lo re-exporta por compatibilidad.
"""

from __future__ import annotations

import math


def _is_nan(v) -> bool:
    return isinstance(v, float) and math.isnan(v)


def _es_ar(numero: float, decimales: int) -> str:
    """1234567.891 → '1.234.567,89' (puntos de miles, coma decimal)."""
    s = f"{numero:,.{decimales}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_pct(value: float | None, decimales: int = 1, signo: bool = False) -> str:
    """Porcentaje argentino: 9,2% / -9,2% (con `signo=True`, +9,2%).

    `value` ya viene en puntos porcentuales (9.2 = 9,2%). El menos es el ASCII
    "-" a propósito (st.metric decide la flecha mirando ese carácter).
    """
    if value is None or _is_nan(value):
        return "—"
    s = _es_ar(abs(value), decimales)
    if value < 0 and float(s.replace(".", "").replace(",", ".")) != 0:
        return f"-{s}%"
    return f"+{s}%" if signo else f"{s}%"
