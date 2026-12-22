"""Controles de lo ya cargado: cobros repetidos, aumentos y cargos. Sin IA y sin escribir.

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

* **Servicios y suscripciones:** el último pago contra el de hace un mes y el de hace
  tres; avisa desde `AUMENTO_MINIMO`. Se compara pago contra pago (no meses calendario:
  dos pagos pueden caer en el mismo mes) y en la moneda en que se cobra, para que una
  suba del dólar no parezca un aumento. De dónde salen: `servicios`.
* **Lo pagado en el año** de intereses y comisiones, aparte de los impuestos.

Montos en **centavos enteros**, como en las dos tablas. Describe; no recomienda.
"""

from __future__ import annotations

import re
import sqlite3
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Iterable, Optional

from core.formato import fmt_pct
from places.finanzas.core import conciliacion, tarjetas
from places.finanzas.core.comandos import normalizar

DIAS_REPETIDO = 3
#: Lo más viejo no se repite en cada consulta.
DIAS_VENTANA = 60
#: Una devolución del comercio salda uno de los cobros si llega hasta estos días después.
DIAS_DEVUELTO = 30
#: En % (Franco, 21/12/2026).
AUMENTO_MINIMO = 5
#: Cuántos días antes del último pago se busca el de hace un mes y el de hace tres.
HACE_UN_MES = (20, 45)
HACE_TRES_MESES = (75, 105)
MOTIVO_SERVICIOS = "Servicios"
#: Los pagos de la caja que son un servicio. `DEBITO DEBIN RECURRENTE` no: no dice de quién es.
_SERVICIOS_CAJA = ("PAGO DE SERVICIOS", "DEB. AUTOM. DE SERV.")

#: Nunca son normales: se avisan aunque también hayan estado el período anterior.
_SIEMPRE = ("interes", "punitorio", "mora")
#: Siguen a lo que se compra: que suban no dice nada.
_PROPORCIONALES = ("iva", "iibb", "percep", "perc.", "db.rg", "db rg", "imp.", "impuesto",
                   "comision y derechos de mercado")
#: Cómo empieza un movimiento de la caja que es un cargo del banco.
_CARGOS_CAJA = ("comision", "com. ", "cargo", "interes", "punitorio", "mora", "iva", "iibb",
                "imp.", "impuesto", "percep", "perc.")
#: Lo que se paga por usar el banco; el resto de los cargos son impuestos.
_INTERES_O_COMISION = ("comision", "com. ", "cargo", "interes", "punitorio", "mora")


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
        elif _subio(antes, monto):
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
# Servicios y suscripciones
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Servicio:
    nombre: str
    pagos: list[tuple[date, int]]   # por fecha
    hasta: date                     # hasta dónde se miró su fuente
    en_dolares: bool = False


def _subio(antes: int, ahora: int) -> bool:
    return ahora * 100 >= antes * (100 + AUMENTO_MINIMO)


def _sin_signos(comercio: str) -> str:
    """``GOOGLE *GOOGLE ONE`` y ``GOOGLE *GOOGLE*ONE`` son el mismo."""
    return normalizar(comercio.replace("*", " "))


def _seguidos(pagos: list[tuple[date, int]]) -> bool:
    """¿Hay dos pagos a menos de un mes entre los que se comparan? Entonces no se sabe cuál es cuál."""
    desde = pagos[-1][0] - timedelta(days=HACE_TRES_MESES[1])
    fechas = [f for f, _ in pagos if f >= desde]
    return any((b - a).days < HACE_UN_MES[0] for a, b in zip(fechas, fechas[1:]))


def _pago_de_hace(pagos: list[tuple[date, int]], ventana: tuple[int, int]) -> Optional[int]:
    ultimo = pagos[-1][0]
    montos = [m for f, m in pagos if ventana[0] <= (ultimo - f).days <= ventana[1]]
    return montos[-1] if montos else None


def _servicios_de_la_caja(conn: sqlite3.Connection, wid: int, hasta: date) -> list[Servicio]:
    pagos: dict[str, list] = defaultdict(list)
    for f in conn.execute("SELECT fecha, monto, tipo, comercio FROM banco_filas WHERE "
                          "workspace_id = ? AND monto < 0 AND comercio IS NOT NULL "
                          "ORDER BY fecha, orden", (wid,)):
        if f["tipo"].startswith(_SERVICIOS_CAJA):
            pagos[f["comercio"]].append((date.fromisoformat(f["fecha"]), -f["monto"]))
    return [Servicio(n, p, hasta) for n, p in pagos.items()]


def _servicios_de_tarjetas(conn: sqlite3.Connection, wid: int,
                           por_tarjeta: dict[str, list]) -> list[Servicio]:
    """Los consumos de un comercio que Franco puso en Servicios. Las cuotas no: no aumentan."""
    reglas = {(r["tipo"], _sin_signos(r["comercio"])) for r in conn.execute(
        "SELECT tipo, comercio, motivo FROM reglas_comercio WHERE workspace_id = ?", (wid,))
        if normalizar(r["motivo"]) == normalizar(MOTIVO_SERVICIOS)}
    servicios = []
    for tarjeta, resumenes in por_tarjeta.items():
        pagos: dict[tuple[str, bool], list] = defaultdict(list)
        nombres = {}
        for c in (c for r in resumenes for c in r.consumos):
            clave = _sin_signos(c.comercio)
            if c.cuota or (f"TARJETA {tarjeta}", clave) not in reglas:
                continue
            monto = c.dolares or c.pesos
            if monto > 0:
                nombres[clave] = c.comercio
                pagos[(clave, bool(c.dolares))].append((c.fecha, monto))
        servicios += [Servicio(nombres[n], sorted(p), resumenes[-1].cierre, usd)
                      for (n, usd), p in pagos.items()]
    return servicios


def _gastos_fijos_de_un_pago(conn: sqlite3.Connection, wid: int, hoy: date) -> list[Servicio]:
    """Las categorías de Gasto Fijo que se pagan una vez por mes (hoy, Expensas).

    Salen de lo cargado, que tiene más historia que el extracto. Las que tienen varios
    pagos por mes (Auto, Servicios) no: ahí no se sabe qué pago es cuál.
    """
    pagos: dict[str, list] = defaultdict(list)
    for t in conn.execute(
            "SELECT t.fecha, t.pasivos, t.motivo FROM transacciones t JOIN categorias c "
            "ON c.workspace_id = t.workspace_id AND c.motivo = t.motivo "
            "WHERE t.workspace_id = ? AND c.grupo = 'Gasto Fijo' AND t.pasivos > 0 "
            "AND t.fecha <= ? ORDER BY t.fecha, t.id", (wid, hoy.isoformat())):
        pagos[t["motivo"]].append((date.fromisoformat(t["fecha"]), round(t["pasivos"] * 100)))
    # Con un solo pago no se sabe si es mensual.
    return [Servicio(n, p, hoy) for n, p in pagos.items()
            if _pago_de_hace(p, HACE_UN_MES) is not None and not _seguidos(p)]


def servicios(conn: sqlite3.Connection, wid: int, por_tarjeta: dict[str, list],
              hasta_caja: Optional[date], hoy: date) -> list[Servicio]:
    """Los servicios vigentes. Uno que hace más de un mes que no se paga pudo darse de baja."""
    todos = (_servicios_de_la_caja(conn, wid, hasta_caja) if hasta_caja else [])
    todos += _servicios_de_tarjetas(conn, wid, por_tarjeta)
    todos += _gastos_fijos_de_un_pago(conn, wid, hoy)
    return [s for s in todos if (s.hasta - s.pagos[-1][0]).days <= HACE_UN_MES[1]]


def _monto(centavos: int, en_dolares: bool) -> str:
    texto_pesos = conciliacion.pesos_c(centavos)
    return "USD " + texto_pesos.lstrip("$") if en_dolares else texto_pesos


def revisar_servicio(s: Servicio) -> tuple[bool, str]:
    """(¿aumentó?, el renglón)."""
    ahora = s.pagos[-1][1]
    inicio = f"{s.nombre}: {_monto(ahora, s.en_dolares)}"
    if _seguidos(s.pagos):
        return False, f"  • {inicio} (más de un pago por mes: no lo comparo)"
    aviso, cambios = False, []
    for ventana, cuando in ((HACE_UN_MES, "un mes"), (HACE_TRES_MESES, "tres meses")):
        antes = _pago_de_hace(s.pagos, ventana)
        if antes is None:
            continue
        aviso = aviso or _subio(antes, ahora)
        cambios.append("igual que hace " + cuando if ahora == antes
                       else f"{fmt_pct((ahora - antes) / antes * 100, signo=True)} en {cuando}")
    detalle = ", ".join(cambios) or "sin un pago anterior para comparar"
    return aviso, f"  {'⚠️' if aviso else '•'} {inicio} ({detalle})"


def _bloque_servicios(lista: list[Servicio]) -> list[str]:
    if not lista:
        return ["No encontré ninguno."]
    revisados = sorted((revisar_servicio(s) for s in lista), key=lambda x: not x[0])
    return [renglon for _, renglon in revisados]


# ---------------------------------------------------------------------------
# Lo pagado en el año
# ---------------------------------------------------------------------------

def _renglon_anual(nombre: str, desde: date, cargos: list[Cargo]) -> str:
    propios = sum(c.monto for c in cargos if _empieza(c.concepto, _INTERES_O_COMISION)
                  or _es_grave(c.concepto))
    impuestos = sum(c.monto for c in cargos) - propios
    return (f"  • {nombre} (desde el {desde:%d/%m}): {conciliacion.pesos_c(propios)}"
            f" · impuestos {conciliacion.pesos_c(impuestos)}")


def _bloque_anual(conn: sqlite3.Connection, wid: int, por_tarjeta: dict[str, list],
                  hoy: date) -> list[str]:
    """Por fuente, desde el primer dato del año. En enero, sin datos nuevos, va el año anterior."""
    filas = [(date.fromisoformat(f["fecha"]), f) for f in conn.execute(
        "SELECT fecha, monto, tipo, tratamiento FROM banco_filas WHERE workspace_id = ? "
        "ORDER BY fecha, orden", (wid,))]
    anios = {d.year for d, _ in filas} | {r.cierre.year for rs in por_tarjeta.values() for r in rs}
    anio = hoy.year if hoy.year in anios else max(anios)
    lineas = [f"\n*Intereses y comisiones de {anio}*"]
    del_anio = [(d, f) for d, f in filas if d.year == anio]
    if del_anio:
        # La percepción RG 5617 se devuelve: no es plata gastada.
        lineas.append(_renglon_anual("Caja", del_anio[0][0], [
            Cargo(concepto(f["tipo"]), -f["monto"]) for _, f in del_anio
            if f["monto"] < 0 and f["tratamiento"] != "percepcion"
            and _empieza(f["tipo"], _CARGOS_CAJA)]))
    for t, rs in sorted(por_tarjeta.items()):
        if suyos := [r for r in rs if r.cierre.year == anio]:
            lineas.append(_renglon_anual(t, suyos[0].cierre, [
                Cargo(concepto(l.texto), l.pesos) for r in suyos for l in r.cargos]))
    return lineas


# ---------------------------------------------------------------------------
# La respuesta
# ---------------------------------------------------------------------------

def _texto_grupo(g: list[Cobro]) -> str:
    c = g[0]
    monto = _monto(c.pesos or c.dolares, not c.pesos)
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

    hasta_caja = date.fromisoformat(caja["hasta"]) if caja["hasta"] else None
    lineas.append(f"\n*Servicios y suscripciones* (aviso desde el {AUMENTO_MINIMO}%)")
    lineas += _bloque_servicios(servicios(conn, wid, por_tarjeta, hasta_caja, hoy))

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
    lineas += _bloque_anual(conn, wid, por_tarjeta, hoy)
    return "\n".join(lineas)
