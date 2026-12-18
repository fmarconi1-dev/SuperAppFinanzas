"""Formateadores compartidos por las vistas Streamlit.

Centralizar acá evita que el formato de pesos diverja entre Dashboard,
Mensual y Configuración (que fue el bug del primer round de screenshots).
"""

from __future__ import annotations

import math


def _is_nan(v) -> bool:
    return isinstance(v, float) and math.isnan(v)


def fmt_ars(value: float | None) -> str:
    """Pesos al estilo argentino con signo ANTES del símbolo: $1.234,56 / -$789,01.

    El signo va antes del $ para que st.metric lo interprete como delta negativo.
    """
    if value is None or _is_nan(value):
        return "—"
    neg = value < 0
    s = f"{abs(value):,.2f}"
    # 1,234,567.89 → 1.234.567,89
    s = s.replace(",", "X").replace(".", ",").replace("X", ".")
    return f"-${s}" if neg else f"${s}"


def fmt_ars_corto(value: float | None) -> str:
    """Versión compacta para cards de KPIs: $15,0M / $850K / $1.234 / -$789.

    Pensado para que números grandes se escaneen de un vistazo. El número
    exacto se puede mantener en el `help` del st.metric.
    """
    if value is None or _is_nan(value):
        return "—"
    neg = value < 0
    abs_v = abs(value)
    signo = "-" if neg else ""
    if abs_v >= 1_000_000:
        formatted = f"{abs_v / 1_000_000:.1f}".replace(".", ",")
        return f"{signo}${formatted}M"
    if abs_v >= 10_000:
        # 850K, 1.234K para valores muy grandes — pero hasta 9.999 mostramos exacto.
        formatted = f"{abs_v / 1_000:.0f}"
        return f"{signo}${formatted}K"
    return fmt_ars(value)


def _es_ar(numero: float, decimales: int) -> str:
    """1234567.891 → '1.234.567,89' (puntos de miles, coma decimal)."""
    s = f"{numero:,.{decimales}f}"
    return s.replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_usd(value: float | None) -> str:
    """Dólares al estilo argentino: USD 1.505,40."""
    if value is None or _is_nan(value):
        return "—"
    neg = value < 0
    return f"{'-' if neg else ''}USD {_es_ar(abs(value), 2)}"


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


MESES_CORTOS_ES = ["", "Ene", "Feb", "Mar", "Abr", "May", "Jun",
                   "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]


def fmt_mes_corto(fecha) -> str:
    """Timestamp/date → 'Ene 2026' (los meses de los gráficos, en español)."""
    return f"{MESES_CORTOS_ES[fecha.month]} {fecha.year}"
