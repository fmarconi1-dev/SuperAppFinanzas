"""Ayudas de Plotly compartidas por las vistas: ejes de fecha en español.

Plotly pinta los meses del eje en inglés (Jan, Apr, Aug) y el bundle que trae
Streamlit no incluye el idioma español. En vez de depender de un locale, se
arman a mano los rótulos del eje: `Ene 2026`, `Jul 2026`…
"""

from __future__ import annotations

import pandas as pd

from places.finanzas.helpers._format import fmt_mes_corto


def ticks_meses_es(desde, hasta, max_ticks: int = 8) -> tuple[list, list[str]]:
    """Posiciones y rótulos en español de un eje de fechas, un tick por k meses.

    `k` se elige (1, 2, 3, 6, 12, 24…) para que no haya más de `max_ticks`.
    """
    ini = pd.Timestamp(desde).replace(day=1).normalize()
    fin = pd.Timestamp(hasta).normalize()
    meses = (fin.year - ini.year) * 12 + (fin.month - ini.month) + 1
    paso = next((k for k in (1, 2, 3, 6, 12, 24, 36, 60) if meses / k <= max_ticks), 60)
    posiciones = list(pd.date_range(ini, fin, freq=pd.DateOffset(months=paso)))
    return posiciones, [fmt_mes_corto(p) for p in posiciones]


def eje_fechas_en_espanol(fig, desde, hasta) -> None:
    """Rotula el eje X de `fig` (de fechas) en español y deja el hover en dd/mm/aaaa."""
    posiciones, rotulos = ticks_meses_es(desde, hasta)
    fig.update_xaxes(tickmode="array", tickvals=posiciones, ticktext=rotulos,
                     hoverformat="%d/%m/%Y", automargin=True)
