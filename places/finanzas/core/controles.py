"""Controles de lo ya cargado: cobros repetidos y cargos del banco. Sin IA y sin escribir.

Lo pide Franco con la palabra `controles`. Mira lo que informaron **el banco y las
tarjetas** (`banco_filas` y `resumenes`), no `transacciones`: lo cargado a mano no
tiene comercio, y dos viajes de $13.000 en la semana son dos viajes.

* **Cobros que podrían estar repetidos:** mismo comercio y mismo monto exacto, con
  hasta `DIAS_REPETIDO` días entre uno y otro (Franco, 22/12/2026). No es el dedupe de
  la conciliación (que evita cargar dos veces una fila): son dos cobros reales.
* **Cargos del banco:** los que nunca son normales (intereses, punitorios, mora) se
  avisan siempre; una comisión o un cargo, si es nuevo o subió desde
  `AUMENTO_MINIMO`. Lo proporcional a lo que se compra (IVA, IIBB, percepciones,
  derechos de mercado) sube y baja con el consumo: se muestra y no se avisa.

Montos en **centavos enteros**, como en las dos tablas. Describe; no recomienda.
"""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional

from places.finanzas.core import conciliacion, tarjetas
from places.finanzas.core.comandos import normalizar

DIAS_REPETIDO = 3
#: Lo más viejo no se repite en cada consulta.
DIAS_VENTANA = 60
#: Una devolución del comercio salda uno de los cobros si llega hasta estos días después.
DIAS_DEVUELTO = 30
#: 5 % (Franco, 21/12/2026).
AUMENTO_MINIMO = 0.05

#: Nunca son normales: se avisan aunque también hayan estado el período anterior.
_SIEMPRE = ("interes", "punitorio", "mora")
#: Siguen a lo que se compra: que suban no dice nada.
_PROPORCIONALES = ("iva", "iibb", "percep", "perc.", "db.rg", "db rg", "imp.", "impuesto",
                   "comision y derechos de mercado")
#: Cómo empieza un movimiento de la caja que es un cargo del banco.
_CARGOS_CAJA = ("comision", "com. ", "cargo", "interes", "punitorio", "mora", "iva", "iibb",
                "imp.", "impuesto", "percep", "perc.")


@dataclass(frozen=True)
class Cobro:
    fecha: date
    comercio: str
    pesos: int       # positivo = lo que se cobró
    dolares: int
    origen: str      # "débito", "AMEX", "VISA"


@dataclass(frozen=True)
class Cargo:
    concepto: str
    monto: int       # positivo = lo que cobraron


# ---------------------------------------------------------------------------
# Cobros repetidos
# ---------------------------------------------------------------------------

def agrupar_repetidos(cobros: Iterable[Cobro]) -> list[list[Cobro]]:
    """Los grupos de 2 o más cobros iguales, cada uno a ≤ `DIAS_REPETIDO` días del anterior."""
    iguales: dict[tuple, list[Cobro]] = defaultdict(list)
    for c in cobros:
        iguales[(normalizar(c.comercio), c.pesos, c.dolares)].append(c)
    grupos = []
    for lista in iguales.values():
        lista.sort(key=lambda c: c.fecha)
        actual = lista[:1]
        for c in lista[1:]:
            if (c.fecha - actual[-1].fecha).days <= DIAS_REPETIDO:
                actual.append(c)
                continue
            grupos.append(actual)
            actual = [c]
        grupos.append(actual)
    return sorted((g for g in grupos if len(g) > 1), key=lambda g: g[-1].fecha, reverse=True)


def _cobros_de_la_caja(conn: sqlite3.Connection, wid: int) -> list[Cobro]:
    filas = conn.execute(
        "SELECT fecha, monto, tipo, comercio, tratamiento FROM banco_filas "
        "WHERE workspace_id = ? AND comercio IS NOT NULL ORDER BY orden", (wid,)).fetchall()
    cobros = [Cobro(date.fromisoformat(f["fecha"]), f["comercio"], -f["monto"], 0, "débito")
              for f in filas if f["monto"] < 0 and f["tratamiento"] in ("gasto", "desconocido")
              # Dos viajes iguales en el día son dos viajes.
              and not f["tipo"].startswith("PAGO EN TRANSPORTE")]
    # Lo que el comercio devolvió ya no está cobrado dos veces. Una transferencia de una
    # persona no cuenta: es plata que le mandan a Franco, no la anulación de un cobro.
    for f in filas:
        if f["monto"] <= 0 or f["tratamiento"] == "terceros":
            continue
        dia = date.fromisoformat(f["fecha"])
        anulado = next((c for c in reversed(cobros)
                        if c.pesos == f["monto"]
                        and normalizar(c.comercio) == normalizar(f["comercio"])
                        and 0 <= (dia - c.fecha).days <= DIAS_DEVUELTO), None)
        if anulado:
            cobros.remove(anulado)
    return cobros


def _cobros_de_tarjetas(resumenes: list) -> list[list[Cobro]]:
    """Los consumos, en listas que se comparan por separado.

    Una compra en cuotas aparece en cada resumen con la fecha de la compra: 04/12 y
    05/12 no son dos cobros. Se compara solo con la misma cuota del mismo resumen.
    """
    listas: dict[tuple, list[Cobro]] = defaultdict(list)
    for r in resumenes:
        for c in r.consumos:
            if c.pesos <= 0 and c.dolares <= 0:
                continue
            clave = (r.tarjeta, r.cierre, c.cuota) if c.cuota else ()
            listas[clave].append(Cobro(c.fecha, c.comercio, c.pesos, c.dolares, r.tarjeta))
    return list(listas.values())


def repetidos(conn: sqlite3.Connection, wid: int, resumenes: list, hoy: date) -> list[list[Cobro]]:
    listas = [_cobros_de_la_caja(conn, wid)] + _cobros_de_tarjetas(resumenes)
    desde = hoy - timedelta(days=DIAS_VENTANA)
    grupos = [g for lista in listas for g in agrupar_repetidos(lista) if g[-1].fecha >= desde]
    return sorted(grupos, key=lambda g: g[-1].fecha, reverse=True)


# ---------------------------------------------------------------------------
# Cargos del banco
# ---------------------------------------------------------------------------

def concepto(texto: str) -> str:
    """``IVA RG 4240 21%( 30824,58)`` → ``IVA RG 4240 21%``: sin la base, que cambia siempre."""
    return " ".join(re.sub(r"\([^)]*\)?", " ", texto).split())


def _empieza(texto: str, prefijos: tuple[str, ...]) -> bool:
    return normalizar(texto).startswith(prefijos)


def _es_grave(texto: str) -> bool:
    return any(p.startswith(_SIEMPRE) for p in normalizar(texto).split())


def _sumar(cargos: Iterable[Cargo]) -> dict[str, int]:
    total: dict[str, int] = defaultdict(int)
    for c in cargos:
        total[c.concepto] += c.monto
    return {k: v for k, v in total.items() if v > 0}


def revisar_cargos(actual: dict[str, int], anterior: Optional[dict[str, int]]) -> list[str]:
    """Un renglón por cargo; con ⚠️ los que merecen una mirada. `anterior=None`: sin historia."""
    renglones = []
    for nombre, monto in sorted(actual.items(), key=lambda x: -x[1]):
        aviso = ""
        antes = (anterior or {}).get(nombre)
        if _es_grave(nombre):
            aviso = "interés o recargo"
        elif _empieza(nombre, _PROPORCIONALES) or anterior is None:
            pass
        elif antes is None:
            aviso = "no estaba el período anterior"
        elif monto >= antes * (1 + AUMENTO_MINIMO):
            aviso = f"subió, antes {conciliacion.pesos_c(antes)}"
        renglones.append(f"  {'⚠️' if aviso else '•'} {nombre}: {conciliacion.pesos_c(monto)}"
                         + (f" ({aviso})" if aviso else ""))
    return renglones


def _cargos_de_la_caja(conn: sqlite3.Connection, wid: int) -> dict[tuple[int, int], list[Cargo]]:
    """Los cargos por mes. Un mes con movimientos y sin cargos figura vacío."""
    meses: dict[tuple[int, int], list[Cargo]] = {}
    for f in conn.execute("SELECT fecha, monto, tipo FROM banco_filas WHERE workspace_id = ? "
                          "ORDER BY orden", (wid,)):
        dia = date.fromisoformat(f["fecha"])
        cargos = meses.setdefault((dia.year, dia.month), [])
        if f["monto"] < 0 and _empieza(f["tipo"], _CARGOS_CAJA):
            cargos.append(Cargo(concepto(f["tipo"]), -f["monto"]))
    return meses


# ---------------------------------------------------------------------------
# La respuesta
# ---------------------------------------------------------------------------

def _texto_grupo(g: list[Cobro]) -> str:
    c = g[0]
    monto = (conciliacion.pesos_c(c.pesos) if c.pesos
             else "USD " + conciliacion.pesos_c(c.dolares).lstrip("$"))
    fechas = " y ".join(f"{x.fecha:%d/%m}" for x in g)
    return f"  ⚠️ {c.comercio}: {len(g)} veces {monto} ({c.origen}, {fechas})"


def _bloque_cargos(titulo: str, actual: dict[str, int],
                   anterior: Optional[dict[str, int]]) -> list[str]:
    if not actual:
        return [f"{titulo}: sin cargos"]
    nota = "" if anterior is not None else " (sin período anterior para comparar)"
    return [f"{titulo}{nota}:"] + revisar_cargos(actual, anterior)


def texto(conn: sqlite3.Connection, *, wid: int, hoy: date) -> str:
    """La respuesta al comando `controles`."""
    resumenes = [tarjetas._de_json(r["detalle"]) for r in conn.execute(
        "SELECT detalle FROM resumenes WHERE workspace_id = ? ORDER BY cierre", (wid,))]
    caja = conn.execute("SELECT MIN(fecha) AS desde, MAX(fecha) AS hasta FROM banco_filas "
                        "WHERE workspace_id = ?", (wid,)).fetchone()
    if not resumenes and not caja["hasta"]:
        return ("🔎 Todavía no tengo qué controlar: miro el extracto de la caja y los resúmenes "
                "de las tarjetas. Mandámelos como archivo.")

    por_tarjeta: dict[str, list] = defaultdict(list)
    for r in resumenes:
        por_tarjeta[r.tarjeta].append(r)
    miradas = []
    if caja["hasta"]:
        miradas.append(f"caja hasta el {date.fromisoformat(caja['hasta']):%d/%m}")
    miradas += [f"{t} hasta el cierre del {rs[-1].cierre:%d/%m}"
                for t, rs in sorted(por_tarjeta.items())]

    grupos = repetidos(conn, wid, resumenes, hoy)
    lineas = ["*🔎 Controles*", "Miré: " + " · ".join(miradas),
              f"\n*Cobros que podrían estar repetidos* (últimos {DIAS_VENTANA} días)"]
    lineas += [_texto_grupo(g) for g in grupos] or ["Ninguno."]

    lineas.append("\n*Cargos del banco*")
    if caja["hasta"]:
        meses = _cargos_de_la_caja(conn, wid)
        anio, mes = max(meses)
        previo = (anio, mes - 1) if mes > 1 else (anio - 1, 12)
        # El primer mes del extracto puede haber empezado por la mitad: no sirve de vara.
        primero = date.fromisoformat(caja["desde"])
        completo = previo in meses and (previo != (primero.year, primero.month)
                                        or primero.day == 1)
        lineas += _bloque_cargos(f"Caja, {mes:02d}/{anio}", _sumar(meses[(anio, mes)]),
                                 _sumar(meses[previo]) if completo else None)
    for t, rs in sorted(por_tarjeta.items()):
        cargos = [_sumar(Cargo(concepto(l.texto), l.pesos) for l in r.cargos) for r in rs[-2:]]
        lineas += _bloque_cargos(f"{t}, cierre {rs[-1].cierre:%d/%m}", cargos[-1],
                                 cargos[0] if len(cargos) > 1 else None)
    return "\n".join(lineas)
