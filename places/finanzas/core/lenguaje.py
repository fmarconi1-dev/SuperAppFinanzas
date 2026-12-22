"""Lenguaje natural en el Secretario (Fase E, ADR-0012): Gemini traduce, el código decide.

Cuando `comandos.procesar` no entiende un mensaje (o lo entiende con una
categoría nueva, la señal medida de que leyó mal: «5000 en el chino»), se le
pide a Gemini **la orden en la gramática de siempre**. Esa orden:

* se valida contra los mismos parsers (`clasificar`): si no es una orden que
  el bot entiende, se descarta y Franco recibe la respuesta de siempre;
* si **escribe** algo (un gasto, un `ok`, un `deshacer`, un evento), no corre:
  se le muestra a Franco («Entendí: …») y corre solo con su *sí* (un
  `pendiente` de tipo `traduccion`, que vence a los 10 minutos);
* si solo **consulta** (`resumen`, `agenda`, `ayuda`), corre directo.

Gemini también puede repreguntar (falta un dato) o contestar una duda sobre la
propuesta abierta, solo con lo que dice el contexto. Si no contesta, se dice.
El cliente llega inyectado (`traductor`): acá no hay red.
"""

from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, datetime, timedelta
from typing import Any, Callable, Optional

from core.api.gemini import GeminiNoDisponible
from places.finanzas.core import agenda as ag
from places.finanzas.core import lotes, saldos
from places.finanzas.core.comandos import (
    AYUDA,
    EntradaInvalida,
    Respuesta,
    _RE_COMANDO_AGENDA,
    _RE_FECHA_INICIO,
    _RE_MONTO_INICIO,
    _borrar_pendiente,
    _cantidad,
    _leer_respuesta_lote,
    _texto_propuesta,
    guardar_estado,
    orden_de,
    normalizar,
    parsear_fecha,
    parsear_gasto,
)
from places.finanzas.core.transactions import all_motivos

#: Órdenes que solo leen: corren sin pedir el *sí*.
CONSULTAS = {"resumen", "saldo", "controles", "agenda", "semana", "ayuda", "help", "comandos",
             "balances todas", "balances todos"}

_DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

_CORRECCIONES = (
    "Correcciones a una propuesta abierta (por número de renglón, separadas por coma): "
    "N categoría · N no (no se carga) · N es ID (es ese gasto ya cargado) · "
    "N efectivo / N tarjeta / N banco (para lo que sobra; banco = un pago del banco que ya cargó) · N ya cargado (un pago de tarjeta que "
    "Franco ya cargó a mano) · varios a la vez: «del 38 al 56 efectivo», «5 y 7 no», "
    "«sacá el 5» (= 5 no) · «sobrantes efectivo» / «sobrantes tarjeta» (todos los "
    "sobrantes sin decidir) · «ver sobrantes» · ok (acepta) · cancelar (descarta). "
    "Un débito con una categoría de ingreso resta de ese ingreso: «el 8 se resta de "
    "Haberes SBT» es «8 Haberes SBT»."
)

#: Dónde pone Franco lo que Gemini no puede adivinar (Franco, 4/11/2026, después
#: de la prueba en Fly: la nafta iba a Transportes y la farmacia a Otros ingresos).
PISTAS = (
    "Auto: nafta, peaje, seguro del auto, service, estacionamiento.",
    "Compras: súper, chino, farmacia, ferretería.",
    "Impuestos: comisiones y gastos del banco, IVA, percepciones.",
)

#: Palabras con las que Franco acepta una propuesta en el mismo mensaje. Sin una
#: de estas, un "ok" que agrega Gemini se saca: con el *sí* a la traducción se
#: aplicaría la conciliación entera (prueba en Fly del 4/11: «el del mecánico
#: ponelo en auto» → «4 auto, ok»). "va" no está: «la ferretería va en compras».
_ACEPTA = {"dale", "ok", "okay", "listo", "confirmo", "acepto", "aceptalo", "aplicalo",
           "aplica", "cargalo", "cargalos", "correcto", "perfecto"}


def _sin_ok_no_pedido(orden: str, texto: str, cantidad: int) -> Optional[str]:
    """La orden sin el `ok` final si Franco no aceptó en su mensaje (None si no queda nada)."""
    r = _leer_respuesta_lote(orden, cantidad) if cantidad else None
    if r is None or not r.aceptar or set(re.findall(r"[a-z]+", normalizar(texto))) & _ACEPTA:
        return orden
    if not r.correcciones:
        return None
    return ", ".join(orden_de(n, que) for n, que in r.correcciones)


# -- Los días de la semana los resuelve el código, no Gemini (Fly, 17/12/2026: «pagué el
# seguro del auto 60 mil el lunes» → 12/12, un sábado; hoy era jueves 17 y «el lunes» es
# el 14). El modelo calcula mal las fechas, así que si el mensaje nombra un día de la
# semana, la fecha de la orden tiene que ser **esa**: si no, se corrige o se descarta.

_NUM_DIA = {"lunes": 0, "martes": 1, "miercoles": 2, "jueves": 3, "viernes": 4,
            "sabado": 5, "domingo": 6}
_RE_DIA = re.compile(r"\b(" + "|".join(_NUM_DIA) + r")\b")
_RE_FECHA_EN_MENSAJE = re.compile(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b")
_RE_PARECE_FECHA = re.compile(r"^\s*(?:\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{4}-\d{1,2}-\d{1,2})\s*$")
_RE_HACIA_ADELANTE = re.compile(r"\b(proximo|que viene|siguiente)\b")


def fecha_del_dia(dia: int, hoy: date, *, futuro: bool) -> date:
    """El `dia` (0 = lunes) más cercano: el último que pasó (un gasto) o el próximo, hoy
    incluido (un evento). Un gasto «del jueves» dicho un jueves es el de la semana pasada."""
    if futuro:
        return hoy + timedelta(days=(dia - hoy.weekday()) % 7)
    return hoy - timedelta(days=(hoy.weekday() - dia) % 7 or 7)


def _fechas_que_dijo(mensaje: str, hoy: date) -> set[date]:
    """Las fechas que el mensaje nombra sin ambigüedad: hoy, ayer, mañana, DD/MM…"""
    t = normalizar(mensaje)
    fechas: set[date] = set()
    for palabra, dias in (("hoy", 0), ("ayer", -1), ("anteayer", -2), ("antes de ayer", -2),
                          ("antier", -2), ("manana", 1), ("pasado manana", 2)):
        if re.search(rf"\b{palabra}\b", t):
            fechas.add(hoy + timedelta(days=dias))
    for crudo in _RE_FECHA_EN_MENSAJE.findall(t):
        # Un gasto mira para atrás (`parsear_fecha`, rechaza el futuro) y la agenda para
        # adelante (`parsear_fecha_agenda`, pasa al año que viene): vale cualquiera.
        for leer, falla in ((parsear_fecha, EntradaInvalida), (ag.parsear_fecha_agenda, ag.AgendaInvalida)):
            try:
                if (f := leer(crudo, hoy)) is not None:
                    fechas.add(f)
            except falla:
                pass
    return fechas


def _fecha_del_mensaje(mensaje: str, fecha: Optional[date], hoy: date, *,
                       futuro: bool) -> tuple[bool, Optional[date]]:
    """(hace falta cambiarla, la fecha que corresponde) para una `fecha` de la orden.

    Sin día de la semana en el mensaje, no hay nada que controlar (la fecha va como está).
    Con uno solo, la fecha tiene que ser ese día o una que el mensaje diga; si no, es esa.
    Con varios y una fecha que no se explica, no se sabe cuál es: (True, None) = descartar.
    """
    t = normalizar(mensaje)
    dias = sorted({_NUM_DIA[d] for d in _RE_DIA.findall(t)})
    if not dias or _RE_HACIA_ADELANTE.search(t):
        return False, fecha
    esperadas = {fecha_del_dia(d, hoy, futuro=futuro) for d in dias}
    if fecha in esperadas or fecha in _fechas_que_dijo(mensaje, hoy):
        return False, fecha
    return True, (next(iter(esperadas)) if len(dias) == 1 else None)


_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "setiembre", "octubre", "noviembre", "diciembre")
_RE_DIJO_UN_CUANDO = re.compile(
    r"\b(hace|pasad[oa]s?|anterior|semana|mes|dias?|anoche|ayer|anteayer|antier|antes|ultim[oa]s?|"
    r"principio|fin|finde|" + "|".join(_MESES) + r")\b")


def _fecha_inventada(mensaje: str, fecha: date, hoy: date) -> bool:
    """¿La fecha de un gasto no sale de nada de lo que dijo Franco?

    Fly, 17/12: «me cobraron 2 lucas de comisión en el banco» → «ayer 2000, Impuestos».
    Un gasto sin fecha es de hoy; una fecha que no es hoy tiene que tener un porqué en el
    mensaje: una palabra de cuándo (ayer, hace, pasado, un mes…), una fecha, un día de la
    semana o el número del día («el 12»). Si no, la inventó Gemini.
    """
    if fecha == hoy:
        return False
    t = normalizar(mensaje)
    if _RE_DIJO_UN_CUANDO.search(t) or _RE_DIA.search(t):
        return False
    if fecha in _fechas_que_dijo(mensaje, hoy):
        return False
    return fecha.day not in {int(x) for x in re.findall(r"(?<![\d.,])(\d{1,2})(?![\d.,]\d)", t)}


def _con_dias_de_la_semana(orden: str, mensaje: str, hoy: date) -> Optional[str]:
    """La orden con las fechas de los días de la semana que el mensaje nombra resueltas
    por el código. None si no se puede saber cuál es (varios días y una fecha dudosa)."""
    salida = []
    for renglon in orden.splitlines():
        nuevo = _renglon_con_dia(renglon, mensaje, hoy)
        if nuevo is None:
            return None
        salida.append(nuevo)
    return "\n".join(salida)


def _renglon_con_dia(renglon: str, mensaje: str, hoy: date) -> Optional[str]:
    if m := _RE_COMANDO_AGENDA.match(renglon):                    # evento: / tarea:
        comando, cuerpo = m.group(1).lower(), m.group(2)
        partes = [p for p in ag._RE_SEPARADOR.split(cuerpo.strip()) if p]
        leer = ag.parsear_evento if comando == "evento" else ag.parsear_tarea
        try:
            fecha = leer(cuerpo, hoy)
            f = date.fromisoformat(fecha["fecha"]) if fecha["fecha"] else None
        except ag.AgendaInvalida:
            # Una fecha que el bot rechaza (Fly, 17/12: «el sábado a las 21» → 17/10/2026,
            # ya pasada) también se arregla si el mensaje dice el día de la semana.
            if not partes or not _RE_PARECE_FECHA.match(partes[0]):
                return renglon                                    # `clasificar` la descarta
            f = hoy - timedelta(days=3650)                        # una fecha que no sirve
        cambiar, nueva = _fecha_del_mensaje(mensaje, f, hoy, futuro=True)
        if not cambiar:
            return renglon
        if nueva is None:
            return None
        resto = partes[1:] if f is not None else partes           # una tarea puede no traer fecha
        return f"{comando}: " + ", ".join([nueva.isoformat(), *resto])
    if m := re.match(r"^(\s*#\d+\s+fecha\s+)(\S+)\s*$", renglon, re.IGNORECASE):   # #505 fecha …
        try:
            f = parsear_fecha(m.group(2), hoy)
        except EntradaInvalida:
            return renglon
        cambiar, nueva = _fecha_del_mensaje(mensaje, f, hoy, futuro=False)
        if not cambiar:
            return renglon
        return None if nueva is None else f"{m.group(1)}{nueva:%d/%m/%Y}"
    if "," not in renglon:
        return renglon
    try:
        g = parsear_gasto(renglon, hoy)
    except EntradaInvalida:
        return renglon
    cambiar, nueva = _fecha_del_mensaje(mensaje, g.fecha, hoy, futuro=False)
    if not cambiar and not _fecha_inventada(mensaje, g.fecha, hoy):
        return renglon
    if cambiar and nueva is None:
        return None
    resto = renglon.strip()
    if (f := _RE_FECHA_INICIO.match(resto)) and _RE_MONTO_INICIO.match(resto[f.end():]):
        resto = resto[f.end():]                                   # fuera la fecha de Gemini
    return f"{nueva:%d/%m/%Y}, {resto}" if cambiar else resto      # sin fecha = hoy


# -- Lo que Gemini no sabe hacer solo (Fly, 17/12/2026, pruebas del paso 4). Cada una es una
# corrección o un descarte en código, con su test: el modelo no contesta siempre igual.

_RE_SOLO_ELECCION = re.compile(r"^\s*(?:\d+|todas|todos)(?:[\s,]+(?:\d+|todas|todos))*\s*$", re.IGNORECASE)
_RE_FIMA_EFECTIVO = re.compile(r"^(\s*)fima\s+(efectivo|efvo)\b", re.IGNORECASE)
_HORA_EN_PALABRAS = {"una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6,
                     "siete": 7, "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12}


def _con_la_gramatica(orden: str, mensaje: str) -> str:
    """Balances y saldos con la forma que entiende el bot.

    * «mostrame todos los balances» → «balances» (la lista de la semana) en vez de
      «balances todas»; «el 1, el 3 y el 7» de los balances → «1 3 7» sin la palabra
      *balances* (el bot no sabe a qué se refiere sin una lista abierta).
    * «en efectivo me quedan 98 lucas» → «fima efectivo 98000»: el *fima* sobra.
    """
    t, o = normalizar(mensaje), normalizar(orden).strip(" .")
    if "balance" in t:
        pide_todas = re.search(r"\b(todos|todas|resto|demas)\b", t)
        if o == "balances" and pide_todas:
            return "balances todas"
        if o in ("balances todas", "balances todos") and not pide_todas:
            return "balances"          # «qué balances hay esta semana?» es la lista de la semana
        if _RE_SOLO_ELECCION.match(o):
            return "balances " + re.sub(r"[\s,]+", " ", orden.strip(" .,"))
    return _RE_FIMA_EFECTIVO.sub(r"\1\2", orden)


def _horas_que_dijo(mensaje: str) -> set[int]:
    """Las horas (0–23) que el mensaje nombra: «a las 15», «15:30», «las tres», «mediodía»."""
    t = normalizar(mensaje)
    t = re.sub(r"\b\d{1,2}/\d{1,2}(?:/\d{2,4})?\b", " ", t)           # las fechas no son horas
    horas = {int(x) for x in re.findall(r"(?<![\d.,:])(\d{1,2})(?![\d.,]\d)", t) if int(x) < 24}
    for palabra, h in _HORA_EN_PALABRAS.items():
        if re.search(rf"\b(?:las|la)\s+{palabra}\b", t):
            horas.add(h)
    if "mediodia" in t:
        horas.add(12)
    if "medianoche" in t:
        horas |= {0, 12}
    return horas


def _dijo_la_hora(h: int, dichas: set[int]) -> bool:
    return h in dichas or (h >= 12 and h - 12 in dichas) or (h == 0 and 12 in dichas)


def _sin_horas_inventadas(orden: str, mensaje: str, hoy: date) -> Optional[str]:
    """Un evento solo lleva las horas que el mensaje dijo.

    Fly, 17/12: «el viernes tengo dentista» → «evento: viernes, 15:00-16:00, Dentista».
    Si la hora de inicio no está en el mensaje, no se agenda (None); si lo que sobra es
    la de fin (un «a las 15» al que Gemini le puso una hora de duración), se la saca.
    """
    renglones = []
    for renglon in orden.splitlines():
        m = _RE_COMANDO_AGENDA.match(renglon)
        if not m or m.group(1).lower() != "evento":
            renglones.append(renglon)
            continue
        try:
            ev = ag.parsear_evento(m.group(2), hoy)
        except ag.AgendaInvalida:
            renglones.append(renglon)
            continue
        dichas = _horas_que_dijo(mensaje)
        if ev["hora_inicio"] and not _dijo_la_hora(int(ev["hora_inicio"][:2]), dichas):
            return None
        if ev["hora_fin"] and not _dijo_la_hora(int(ev["hora_fin"][:2]), dichas):
            ev["hora_fin"] = None
            renglon = "evento: " + ", ".join(
                x for x in (ev["fecha"], ev["hora_inicio"], ev["titulo"], ev["descripcion"]) if x)
        renglones.append(renglon)
    return "\n".join(renglones)


def _sin_fecha_como_monto(orden: str, hoy: date) -> Optional[str]:
    """Un «25/12, Pagar seguro» no es un gasto: es una fecha leída como la cuenta 25 ÷ 12.

    Fly, 17/12: «tengo que pagar el seguro antes del 30/12» → «25/12, Pagar seguro», un
    gasto de $2,08. Un monto que es solo «DD/MM» se descarta: los gastos con cuenta
    llevan montos de verdad (`12.000/3`).
    """
    for renglon in orden.splitlines():
        if "," not in renglon:
            continue
        try:
            g = parsear_gasto(renglon, hoy)
        except EntradaInvalida:
            continue
        if g.cuenta and re.fullmatch(r"\d{1,2}/\d{1,2}", g.cuenta):
            return None
    return orden


def _corregida(orden: str, mensaje: str, hoy: date) -> Optional[str]:
    """La traducción de Gemini con todas las correcciones de código, o None si hay que descartarla."""
    orden = _con_la_gramatica(orden, mensaje)
    for paso in (lambda o: _con_dias_de_la_semana(o, mensaje, hoy),
                 lambda o: _sin_horas_inventadas(o, mensaje, hoy),
                 lambda o: _sin_fecha_como_monto(o, hoy)):
        if (orden := paso(orden)) is None:
            return None
    return orden


# -- ¿Qué renglones nombró Franco? (segunda corrida en Fly, 4/11/2026: «el profe es
# salidas, el mecánico auto y el resto como dijiste, dale» → Gemini les inventó
# categoría a los renglones que no nombró). Una corrección solo vale para un renglón
# que el mensaje nombra: por número, por una palabra que solo está en ese renglón
# (el comercio o la persona), por el monto o por la fecha.

_RE_RENGLON = re.compile(r"^\s*(\d{1,3})\.\s+(.*)$")
_RE_MONTO_RENGLON = re.compile(r"\$([\d.]+(?:,\d+)?)")
_RE_MONTO_MENSAJE = re.compile(
    r"(\d+(?:[.,]\d+)*)\s*(mil|k|lucas?|palos?|millon(?:es)?)?(?![\w/])")
_MULTIPLICADOR = {"mil": 1_000, "k": 1_000, "luca": 1_000, "lucas": 1_000, "palo": 1_000_000,
                  "palos": 1_000_000, "millon": 1_000_000, "millones": 1_000_000}


def _monto(crudo: str, unidad: Optional[str] = None) -> Optional[float]:
    """"81.070" → 81070 · "2,4" + "palos" → 2.400.000 · "23.800,50" → 23800,5."""
    if re.fullmatch(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?", crudo) or "," in crudo:
        crudo = crudo.replace(".", "").replace(",", ".")
    try:
        valor = float(crudo)
    except ValueError:
        return None
    return valor * _MULTIPLICADOR.get(unidad or "", 1)


def _renglones(texto_propuesta: str) -> dict[int, str]:
    """{número: lo que dice el renglón, sin la categoría propuesta (lo de después de →)}."""
    salida = {}
    for linea in texto_propuesta.splitlines():
        if m := _RE_RENGLON.match(linea):
            salida[int(m.group(1))] = m.group(2).split("→")[0]
    return salida


def _nombrados(texto: str, texto_propuesta: str, categorias: list[str]) -> set[int]:
    """Los renglones de la propuesta que nombra el mensaje de Franco."""
    renglones = _renglones(texto_propuesta)
    mensaje = normalizar(texto)
    palabras_msj = {w for w in re.findall(r"[a-z]+", mensaje) if len(w) >= 4}
    # «1. Salidas» o «2) compras» también nombran al renglón (11/11/2026); «2.500» no.
    numeros_msj = {int(n) for n in re.findall(r"(?<![\d.,/])(\d{1,3})(?![\d,/]|[.]\d)",
                                              mensaje)}
    # «del 38 al 56»: nombra todos los renglones del medio (1/12/2026).
    for a, b in re.findall(r"(?<![\d.,/])(\d{1,3})\s*(?:-|a|al)\s*(\d{1,3})(?![\d,/]|[.]\d)",
                           mensaje):
        numeros_msj.update(range(int(a), int(b) + 1))
    # Un monto de menos de $100 es un número de renglón ("el 4"), no un monto.
    montos_msj = [v for c, u in _RE_MONTO_MENSAJE.findall(mensaje)
                  if (v := _monto(c, u)) and v >= 100]
    # En el tipo de movimiento (lo de antes de "·"), las palabras de las categorías no
    # distinguen renglones: "compras" no nombra al de "Compra Debito", ni "auto" al de
    # "Autoservicio". En el comercio o la persona sí ("FUNDACION …").
    de_categorias = {w for c in categorias for w in re.findall(r"[a-z]+", normalizar(c))}

    def del_tipo(w: str) -> bool:
        return not any(c.startswith(w) or w.startswith(c) for c in de_categorias if len(c) >= 4)

    def palabras_de(linea: str) -> set[str]:
        tipo, _, comercio = normalizar(linea).partition("·")
        return ({w for w in re.findall(r"[a-z]+", tipo) if len(w) >= 4 and del_tipo(w)}
                | {w for w in re.findall(r"[a-z]+", comercio) if len(w) >= 4})

    palabras = {n: palabras_de(t) for n, t in renglones.items()}
    # Solo las palabras que distinguen un renglón: "transferencia" está en varios.
    cuantas: dict[str, int] = {}
    for ws in palabras.values():
        for w in ws:
            cuantas[w] = cuantas.get(w, 0) + 1
    nombrados = set()
    for n, linea in renglones.items():
        propias = {w for w in palabras[n] if cuantas[w] == 1}
        por_palabra = any(p == m or (len(m) >= 5 and (p.startswith(m) or m.startswith(p)))
                          for p in propias for m in palabras_msj)
        montos = [v for c in _RE_MONTO_RENGLON.findall(linea) if (v := _monto(c))]
        por_monto = any(abs(a - b) <= a * 0.03 for a in montos for b in montos_msj)
        por_fecha = any(f in mensaje for f in re.findall(r"\b\d{2}/\d{2}\b", linea))
        if n in numeros_msj or por_palabra or por_monto or por_fecha:
            nombrados.add(n)
    return nombrados


def _solo_lo_nombrado(orden: str, texto: str, texto_propuesta: str, cantidad: int,
                      categorias: list[str]) -> Optional[str]:
    """La orden sin las correcciones a renglones que Franco no nombró (None si no queda nada)."""
    r = _leer_respuesta_lote(orden, cantidad) if cantidad else None
    if r is None or not r.correcciones:
        return orden
    nombrados = _nombrados(texto, texto_propuesta, categorias)
    # «sobrantes efectivo» y «ver sobrantes» no nombran un renglón: valen por sí mismas.
    quedan = [(n, que) for n, que in r.correcciones if n in nombrados or n <= 0]
    if len(quedan) == len(r.correcciones):
        return orden
    if not quedan and not r.aceptar:
        return None
    return ", ".join([orden_de(n, que) for n, que in quedan] + (["ok"] if r.aceptar else []))


def _signo_cruzado(conn: sqlite3.Connection, orden: str, *, hoy: date, wid: int,
                   motivos: list[str]) -> bool:
    """¿Algún gasto traducido tiene el signo al revés de su categoría?

    Tercera corrida en Fly (4/11/2026): «compré dólares por 1.200.000» →
    «+1200000, Compra Divisa». Un ingreso en una categoría que no es de ingresos
    (o un gasto en una que sí) se descarta: escrito a mano puede ser una
    devolución, pero traducido es un error de Gemini. "Inversiones" va en los dos
    sentidos (un ingreso es un rescate).
    """
    from places.finanzas.core.categorizer import MOTIVOS_DUAL_DESAHORRO
    from places.finanzas.core.comandos import resolver_categoria

    renglones = [r for r in orden.splitlines() if r.strip()]
    if not renglones or any("," not in r for r in renglones):
        return False
    for renglon in renglones:
        try:
            g = parsear_gasto(renglon, hoy)
        except EntradaInvalida:
            return False
        tipo, nombre = resolver_categoria(g.categoria, motivos)
        if tipo == "nueva" or nombre in MOTIVOS_DUAL_DESAHORRO:
            continue
        fila = conn.execute("SELECT grupo FROM categorias WHERE motivo = ? AND workspace_id = ?",
                            (nombre, wid)).fetchone()
        if fila and fila["grupo"] and g.es_ingreso != (fila["grupo"] == "Ingreso"):
            return True
    return False


#: Lo cargado que ve Gemini para corregirlo por chat (Franco, 6/11/2026: 60 días).
DIAS_CARGADOS = 60
TOPE_CARGADOS = 150


def _filas_cargadas(conn: sqlite3.Connection, wid: int, hoy: date) -> list:
    return conn.execute(
        "SELECT t.id, t.fecha, t.motivo, t.pasivos, t.ingresos, t.comentario, gc.cuenta "
        "FROM transacciones t LEFT JOIN gasto_cuentas gc ON gc.transaccion_id = t.id "
        "WHERE t.workspace_id = ? AND t.fecha >= ? ORDER BY t.fecha DESC, t.id DESC LIMIT ?",
        (wid, (hoy - timedelta(days=DIAS_CARGADOS)).isoformat(), TOPE_CARGADOS)).fetchall()


def _cargados(conn: sqlite3.Connection, wid: int, hoy: date) -> str:
    """Lo cargado en los últimos `DIAS_CARGADOS` días, con su número, para `#N fecha …`."""
    from places.finanzas.core.comandos import pesos

    lineas = []
    for f in _filas_cargadas(conn, wid, hoy):
        monto = f["ingresos"] or f["pasivos"]
        linea = (f"#{f['id']} {date.fromisoformat(f['fecha']):%d/%m} {f['motivo']} "
                 f"{'+' if (f['ingresos'] or 0) > 0 else ''}{pesos(monto)}")
        if f["cuenta"]:
            linea += f" (= {f['cuenta']})"
        if f["comentario"]:
            linea += f" · {f['comentario']}"
        lineas.append(linea)
    return "\n".join(lineas)


def contexto(conn: sqlite3.Connection, *, user_id: int, wid: int, hoy: date,
             ahora: datetime, charla: Optional[list] = None) -> str:
    """Lo que Gemini necesita para traducir: hoy, la gramática, las categorías, lo
    cargado (60 días), la propuesta abierta tal como la ve Franco y, en modo Gemini,
    la charla reciente (ADR-0012)."""
    partes = [
        f"Hoy: {_DIAS[hoy.weekday()]} {hoy:%d/%m/%Y} (Buenos Aires).",
        "GRAMÁTICA DEL BOT\n" + AYUDA + "\n" + _CORRECCIONES,
        "CATEGORÍAS EXISTENTES\n" + ", ".join(sorted(set(all_motivos(conn, user_id=user_id)))),
        "DÓNDE VA CADA COSA (así categoriza Franco)\n" + "\n".join(PISTAS),
    ]
    if cargados := _cargados(conn, wid, hoy):
        partes.append(f"LO CARGADO EN LOS ÚLTIMOS {DIAS_CARGADOS} DÍAS (para corregir algo, "
                      "nombralo con su #número)\n" + cargados)
    lote = lotes.vigente(conn, workspace_id=wid, ahora=ahora)
    if lote:
        partes.append("PROPUESTA ABIERTA (lo que Franco tiene en pantalla)\n"
                      + _texto_de_propuesta(lote.propuesta, hoy))
    if charla:
        partes.append("CHARLA RECIENTE (lo último que hablaron, del más viejo al más nuevo)\n"
                      + "\n".join(f"Franco: {c['franco']}\nSecretario: {c['secretario']}"
                                  for c in charla))
    return "\n\n".join(partes)


def _texto_de_propuesta(prop: dict, hoy: date) -> str:
    from places.finanzas.core import conciliacion, fotos, tarjetas  # diferido: usan comandos

    tipo = prop.get("tipo")
    if tipo == "extracto":
        return conciliacion.texto_propuesta(prop, nuevo_ancla=bool(prop.get("ancla")))
    if tipo == "resumen":
        return tarjetas.texto(prop)
    if tipo == "foto":
        return fotos.texto(prop)
    if tipo == "saldos":
        return saldos.texto(prop)
    return _texto_propuesta(prop["items"], hoy)


def clasificar(orden: str, *, hoy: date, cantidad: int) -> Optional[str]:
    """'consulta' (solo lee), 'escribe' (pide el *sí*), 'propone' (pide el *sí* y arma
    una propuesta nueva: varios gastos o saldos) o None si el bot no la entiende.

    `cantidad`: los renglones de la propuesta abierta (0 si no hay). Se valida
    con los mismos parsers que usa `procesar`, sin tocar la base.
    """
    clave = normalizar(orden).strip(" .!¡?¿")
    if not clave:
        return None
    if clave in CONSULTAS:
        return "consulta"
    if clave in {"deshacer", "borrar ultimo", "borra ultimo"}:
        return "escribe"
    if clave == "balances" or clave.startswith("balances "):
        return "escribe"
    if m := _RE_COMANDO_AGENDA.match(orden):
        comando = m.group(1).lower()
        try:
            if comando == "evento":
                ag.parsear_evento(m.group(2), hoy)
            else:
                ag.parsear_tarea(m.group(2), hoy)
        except ag.AgendaInvalida:
            return None
        return "escribe"
    if cantidad and _leer_respuesta_lote(orden, cantidad):
        return "escribe"
    from places.finanzas.core import ediciones  # diferido: ediciones usa comandos

    try:
        if ediciones.parsear(orden, hoy) is not None:     # #505 fecha 02/11 · partir #511 …
            return "escribe"
        if saldos.parsear(orden, hoy):
            return "propone"
    except EntradaInvalida:
        return None
    # Un gasto traducido va con coma ("5000, compras"). Sin coma, "9 salidas" es
    # una corrección a un renglón que no existe, no un gasto de $9.
    renglones = [r.strip() for r in orden.splitlines() if r.strip()]
    try:
        for renglon in renglones:
            if "," not in renglon:
                return None
            parsear_gasto(renglon, hoy)
    except EntradaInvalida:
        return None
    return "propone" if len(renglones) >= 2 else "escribe"


def lo_entiende_el_parser(conn: sqlite3.Connection, texto: str, *, user_id: int, wid: int,
                          hoy: date, ahora: datetime) -> bool:
    """¿El mensaje ya está en la gramática, con categorías que existen? Sin tocar la base.

    En modo Gemini, eso va directo al parser (ADR-0012 §3: si el parser entiende
    bien, no se llama a nadie): Gemini no contesta siempre igual, y un «5000,
    compras» correcto no tiene por qué depender de él.
    """
    from places.finanzas.core.comandos import resolver_categoria

    lote = lotes.vigente(conn, workspace_id=wid, ahora=ahora)
    if clasificar(texto, hoy=hoy, cantidad=_cantidad(lote.propuesta) if lote else 0) is None:
        return False
    motivos = all_motivos(conn, user_id=user_id)
    for renglon in (r for r in texto.splitlines() if r.strip()):
        try:
            g = parsear_gasto(renglon, hoy)
        except EntradaInvalida:
            continue                      # no es un gasto: un comando, una corrección, …
        if resolver_categoria(g.categoria, motivos)[0] != "exacta":
            return False
    return True


def _misma_carga(orden: str, texto: str, hoy: date) -> bool:
    """¿La orden es lo mismo que ya había leído el parser? Entonces Gemini no ayudó."""
    if normalizar(orden) == normalizar(texto):
        return True
    try:
        a, b = parsear_gasto(orden, hoy), parsear_gasto(texto, hoy)
    except EntradaInvalida:
        return False
    return (a.fecha, a.monto, a.es_ingreso, normalizar(a.categoria)) == \
        (b.fecha, b.monto, b.es_ingreso, normalizar(b.categoria))


# -- Preguntas libres (paso 4, parte 2; ADR-0012 §8 y §9): Gemini traduce la pregunta a
# una consulta cerrada y el código calcula y escribe la respuesta. Gemini nunca redacta
# una cifra de plata: si la pone en un texto, se tapa (salvo que esté tal cual en el
# contexto que vio, como un renglón de la propuesta abierta: «¿qué es el 2?»).

NO_PUDE_CONSULTA = ("🤖 No pude armar esa consulta (las cifras te las doy yo, calculadas). "
                    "Probá con la categoría y el período, por ejemplo: «¿cuánto gasté en "
                    "Compras en noviembre?».")

_RE_CIFRA = re.compile(
    r"\$\s*\d[\d.,]*"                                                   # $45.000
    r"|\b\d+(?:[.,]\d+)?\s*(?:mil|k|lucas?|palos?|millon(?:es)?)\b"     # 20 lucas
    r"|\b\d{1,3}(?:\.\d{3})+(?:,\d+)?\b"                                # 45.000
    r"|\b\d{4,}(?:,\d+)?\b",                                            # 45000 (no un año)
    re.IGNORECASE)
_RE_NUMERO = re.compile(r"\d[\d.,]*\d|\d")


def _valor_cifra(crudo: str) -> Optional[float]:
    t = normalizar(crudo).replace("$", "").strip()
    if m := re.fullmatch(r"([\d.,]+)\s*(mil|k|lucas?|palos?|millon(?:es)?)", t):
        return _monto(m.group(1), m.group(2))
    return _monto(t.replace(" ", ""))


def cifra_inventada(texto: str, ctx: str) -> bool:
    """¿El texto de Gemini trae un monto que no está en el contexto que vio?

    Un año («2026») no es un monto. Un monto del contexto (un renglón de la propuesta,
    algo cargado) sí vale: contestar «¿qué es el 2?» con «$10.000 de …» es leer, no
    calcular. Una suma que Gemini hizo no está en el contexto.
    """
    vistos = {round(v, 2) for c in _RE_NUMERO.findall(ctx) if (v := _monto(c)) is not None}
    for m in _RE_CIFRA.finditer(texto):
        crudo = m.group(0)
        if re.fullmatch(r"(19|20)\d\d", crudo):
            continue
        v = _valor_cifra(crudo)
        if v is None or round(v, 2) not in vistos:
            return True
    return False


def _contestar_consulta(conn: sqlite3.Connection, crudo: Optional[dict], texto: str, *,
                        user_id: int, wid: int, hoy: date,
                        charla: Optional[list]) -> Respuesta:
    from places.finanzas.core import consultas   # diferido: consultas usa comandos

    categorias = consultas.categorias_de(conn, wid)
    for motivo in all_motivos(conn, user_id=user_id):
        categorias.setdefault(motivo, (None, None))
    # En modo Gemini, «¿y en noviembre?» sigue lo hablado: lo que dijo Franco y lo que le
    # contestó el Secretario (decisión 4: las cifras viajan en la charla, sin recortar).
    hablado = "\n".join(f"{c['franco']}\n{c['secretario']}" for c in (charla or []))
    fila = conn.execute("SELECT MIN(fecha) FROM transacciones WHERE workspace_id = ?",
                        (wid,)).fetchone()
    primera = date.fromisoformat(fila[0]) if fila and fila[0] else None
    pistas = consultas.pistas_por_categoria(PISTAS)
    try:
        c = consultas.validar(crudo, mensaje=texto, hoy=hoy, categorias=categorias,
                              pistas=pistas, charla=hablado, primera=primera)
    except consultas.ConsultaInvalida as e:
        return Respuesta(f"🤖 {e}", "consulta")
    return Respuesta("🤖 " + consultas.responder(conn, c, user_id=user_id, hoy=hoy, pistas=pistas),
                     "consulta", consulta=c)


def entender(
    conn: sqlite3.Connection,
    texto: str,
    traductor: Any,
    *,
    respaldo: "Respuesta | Callable[[], Respuesta]",
    ejecutar: Callable[[str], Respuesta],
    user_id: int,
    wid: int,
    hoy: date,
    ahora: datetime,
    charla: Optional[list] = None,
) -> Respuesta:
    """Lo que se contesta con lo que entendió Gemini.

    `respaldo` es lo que contesta el parser: ya calculado (Gemini entra porque el
    parser no entendió) o una función que lo calcula (modo Gemini: el parser
    corre solo si Gemini no ayuda, así no carga nada antes de tiempo).
    `ejecutar(orden)` corre una orden con `procesar`, sin traductor (las
    consultas, que no piden *sí*). `charla`: lo último hablado, en modo Gemini.
    """
    calculado = respaldo if isinstance(respaldo, Respuesta) else None

    def de_siempre() -> Respuesta:
        nonlocal calculado
        if calculado is None:
            calculado = respaldo()
        return calculado

    def sin_pregunta_vieja() -> None:
        # Lo que el parser dejó pendiente («¿La creo?») ya no es la pregunta.
        if calculado is not None and calculado.resultado == "pendiente":
            _borrar_pendiente(conn)

    ctx = contexto(conn, user_id=user_id, wid=wid, hoy=hoy, ahora=ahora, charla=charla)
    try:
        t = traductor.traducir(texto, ctx)
    except GeminiNoDisponible as e:
        r = de_siempre()
        return Respuesta(r.texto + f"\n\n(Quise entenderlo con Gemini y no pude: {e}.)",
                         r.resultado, r.transaccion_id)

    if t.tipo in ("pregunta", "respuesta") and t.texto:
        sin_pregunta_vieja()
        if cifra_inventada(t.texto, ctx):
            return Respuesta(NO_PUDE_CONSULTA, "consulta")
        return Respuesta("🤖 " + t.texto, "consulta")
    if t.tipo == "consulta":
        # Una pregunta libre no escribe: se contesta sin *sí*, no deja pendiente y no
        # toca la propuesta abierta (sigue esperando su *ok*).
        sin_pregunta_vieja()
        return _contestar_consulta(conn, t.consulta, texto, user_id=user_id, wid=wid, hoy=hoy,
                                   charla=charla)
    if t.tipo != "orden" or not t.orden or _misma_carga(t.orden, texto, hoy):
        return de_siempre()

    lote = lotes.vigente(conn, workspace_id=wid, ahora=ahora)
    cantidad = _cantidad(lote.propuesta) if lote else 0
    orden = _sin_ok_no_pedido(t.orden, texto, cantidad)
    if orden is not None and lote:
        orden = _solo_lo_nombrado(orden, texto, _texto_de_propuesta(lote.propuesta, hoy),
                                  cantidad, all_motivos(conn, user_id=user_id))
    # Las correcciones a la propuesta no llevan fecha («5 Haberes UCEMA, 6 compras» también
    # se lee como un gasto): ahí no hay días de la semana que resolver.
    if orden is not None and not (cantidad and _leer_respuesta_lote(orden, cantidad)):
        orden = _corregida(orden, texto, hoy)
    if orden is None:
        return de_siempre()
    clase = clasificar(orden, hoy=hoy, cantidad=cantidad)
    if clase is None:
        return de_siempre()
    # El signo se mira solo en gastos: una corrección ("5 Haberes UCEMA, 6 …") también
    # se lee como un gasto de $5, y se descartaba (cuarta corrida en Fly, 4/11/2026).
    es_correccion = bool(cantidad) and _leer_respuesta_lote(orden, cantidad) is not None
    if not es_correccion and _signo_cruzado(conn, orden, hoy=hoy, wid=wid,
                                            motivos=all_motivos(conn, user_id=user_id)):
        return de_siempre()
    if clase == "propone" and lote:
        # Varios gastos o saldos arman una propuesta nueva y tirarían la abierta (la
        # conciliación que Franco está revisando). Eso no se hace por una traducción.
        sin_pregunta_vieja()
        return Respuesta(f"🤖 Entendí:\n{orden}\n\nPero eso reemplazaría la propuesta que "
                         "tenés abierta. Terminala (*ok*) o descartala (*cancelar*) y "
                         "mandalo de nuevo.", "rechazado")
    if clase == "consulta":
        sin_pregunta_vieja()
        r = ejecutar(orden)
        return Respuesta(f"🤖 Entendí: *{orden}*\n\n{r.texto}", r.resultado, r.transaccion_id)

    entendi = f"🤖 Entendí:\n{orden}"
    from places.finanzas.core import ediciones  # diferido: ediciones usa comandos

    if (edicion := ediciones.parsear(orden, hoy)) is not None:
        # Solo un número que Gemini vio en LO CARGADO: uno inventado tocaría otro gasto.
        if edicion.txn_id not in {f["id"] for f in _filas_cargadas(conn, wid, hoy)}:
            return de_siempre()
        try:
            # «#505» solo no dice qué es: el *sí* tiene que ver el gasto entero.
            entendi = f"🤖 Entendí: {ediciones.explicar(conn, edicion, wid=wid, hoy=hoy)}."
        except EntradaInvalida as e:
            sin_pregunta_vieja()
            return Respuesta(f"🤖 {e} No cambié nada.", "rechazado")

    guardar_estado(conn, "pendiente", json.dumps({
        "tipo": "traduccion", "orden": orden, "mensaje": texto,
        "creado_en": ahora.isoformat(),
    }), ahora)
    return Respuesta(f"{entendi}\n\n¿Va? Respondé *sí* o *no*.", "pendiente")
