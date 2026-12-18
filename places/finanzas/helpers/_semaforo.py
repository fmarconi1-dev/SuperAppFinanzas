"""Semáforo de Previsión vs Realidad (Mensual): criterio financiero por grupo.

- **Gastos** (Gasto Fijo / Gasto Variable / Sin categorizar): gastar de más es
  malo. ≤100 % de lo previsto → verde; hasta 110 % → ámbar; más → rojo.
- **Ingresos e Inversión/Ahorro**: la lógica inversa. ≥100 % de lo previsto →
  verde; entre 80 % y 100 % → ámbar; menos de 80 % → rojo.
- **Sin previsión** (previsto 0): no hay meta contra qué medir → gris, nunca un
  porcentaje infinito.

Módulo puro (sin Streamlit): se testea solo.
"""

from __future__ import annotations

import math
from typing import Optional

VERDE = "#10B981"
AMBAR = "#FBBF24"
ROJO = "#F43F5E"
GRIS = "#A1A1AA"

SIN_META = "Sin meta"

_GRUPOS_GASTO = ("Gasto Fijo", "Gasto Variable", "Sin categorizar")

#: Grupo "representante" para pintar una fila de TOTAL de gastos: los totales no
#: tienen grupo propio, y `color_semaforo` solo necesita saber si la fila es de
#: gasto (pasarse es malo). Cualquier grupo de `_GRUPOS_GASTO` da el mismo color.
GRUPO_TOTAL_GASTOS = "Gasto Fijo"


def _hay(valor: Optional[float]) -> bool:
    return valor is not None and not (isinstance(valor, float) and math.isnan(valor))


def pct_consumido(real: float, previsto: float) -> Optional[float]:
    """real / previsto × 100, o None si no hay previsión (sin dividir por cero)."""
    if not previsto:
        return None
    return real / previsto * 100


def desvio_pct(real: float, previsto: float) -> Optional[float]:
    """(real − previsto) / previsto × 100, o None si no hay previsión."""
    if not previsto:
        return None
    return (real - previsto) / previsto * 100


def es_de_gasto(grupo: str) -> bool:
    return grupo in _GRUPOS_GASTO


def color_semaforo(grupo: str, pct: Optional[float]) -> str:
    """Color del semáforo para un % consumido según el grupo."""
    if not _hay(pct):
        return GRIS
    if es_de_gasto(grupo):
        if pct <= 100:
            return VERDE
        return AMBAR if pct <= 110 else ROJO
    if pct >= 100:
        return VERDE
    return AMBAR if pct >= 80 else ROJO


def color_por_signo(valor: Optional[float], gasto: bool = False) -> str:
    """Color de un desvío absoluto: en gastos positivo es malo; en el resto, bueno."""
    if not _hay(valor) or abs(valor) < 0.005:
        return GRIS
    bueno = valor < 0 if gasto else valor > 0
    return VERDE if bueno else ROJO


def barra_texto(pct: Optional[float], ancho: int = 10) -> str:
    """Barra de progreso en texto: '███████░░░ 70%'. '' si no hay previsión."""
    if not _hay(pct):
        return ""
    llenos = max(0, min(ancho, round(min(pct, 100) / 100 * ancho)))
    return "█" * llenos + "░" * (ancho - llenos) + f" {pct:.0f}%"
