"""Preguntas libres en el Secretario (Fase E, paso 4, parte 2; ADR-0012 §8 y §9).

«¿Cuánto gasté en súper este mes?» → Gemini devuelve una **consulta cerrada** (un
objeto con campos de un menú fijo: qué medir, con qué filtro, en qué período
simbólico, con qué comparación o desglose) → este módulo:

* **valida** cada campo (`validar`): menús cerrados, categorías que existen, y que
  las palabras (la categoría, el mes, el año, las fechas de un rango) estén en lo
  que dijo Franco; si algo falla, `ConsultaInvalida` con el porqué en sus palabras
  y **nunca una cifra**;
* **resuelve las fechas con el reloj**, nunca con Gemini (`resolver_periodo`: el
  17/12, «el lunes» salió 12/12, un sábado);
* **calcula** con las mismas reglas del Dashboard (`responder`: `load_transactions`
  + `grupos_efectivos`, Gastos = Fijo + Variable, Ingresos con el desahorro
  adentro, Resultado = ingresos − gastos) y **redacta** la respuesta con plantillas
  fijas, que siempre empiezan por cómo entendió la pregunta.

Decisiones de Franco del 18/12 (ADR-0012 §9): sin período, el mes en curso
(aclarado); el desahorro, en una línea aparte; lo «Sin categorizar», aparte y sin
sumar, con una categoría propuesta para cada motivo; hasta 15 en un ranking y
rangos de hasta 10 años.

**Solo lee.** Ninguna función de acá escribe en la base (un test lo verifica).
Puro y sin red: la consulta llega ya traducida.
"""

from __future__ import annotations

import calendar
import difflib
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Any, Optional

from places.finanzas.core.comandos import normalizar, pesos, resolver_categoria

MEDIDAS = ("gasto", "ingreso", "inversion", "resultado")
AGREGACIONES = ("total", "promedio_mensual", "cantidad", "mayor")
GRUPOS = ("Gasto Fijo", "Gasto Variable", "Inversion", "Ingreso")
TIPOS_PERIODO = ("hoy", "ayer", "semana_actual", "semana_pasada", "mes_actual", "mes_anterior",
                 "mes", "anio_actual", "anio", "ultimos_dias", "rango", "todo")
COMPARACIONES = ("periodo_anterior", "anio_anterior", "otra_categoria")
DESGLOSES = ("categoria", "grupo", "mes")

#: Topes (Franco, 18/12/2026): hasta 15 en un ranking, rangos de hasta 10 años.
TOPE_TOP = 15
TOP_POR_DEFECTO = 5
TOPE_CATEGORIAS = 10
TOPE_DIAS = 3650
TOPE_TEXTO = 40

#: Los grupos que cuentan para cada medida (las fórmulas del Dashboard).
GRUPOS_DE = {"gasto": ("Gasto Fijo", "Gasto Variable"), "ingreso": ("Ingreso",),
             "inversion": ("Inversion",)}
SIN_CATEGORIZAR = "Sin categorizar"

_MESES = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
          "septiembre", "octubre", "noviembre", "diciembre")
_PALABRAS_GRUPO = {"Gasto Fijo": r"\bfij[oa]s?\b", "Gasto Variable": r"\bvariables?\b",
                   "Inversion": r"\binver(?:si|ti|tid)", "Ingreso": r"\b(?:ingres|cobr)"}
_CLAVES = {"medida", "agregacion", "filtro", "periodo", "comparar", "desglose"}


class ConsultaInvalida(ValueError):
    """La consulta no se puede contestar tal como vino. El texto va a Franco, sin cifras."""


@dataclass(frozen=True)
class Periodo:
    desde: date
    hasta: date
    etiqueta: str           # «este mes (01/12 al 18/12/2026)», «noviembre 2026»
    unidad: str             # dia | semana | mes | anio | dias
    completo: bool = True   # False: el período sigue (el mes en curso)
    dicho: bool = True      # False: Franco no dijo cuándo (decisión 1: el mes en curso)


@dataclass(frozen=True)
class Consulta:
    medida: str
    agregacion: str
    periodo: Periodo
    categorias: tuple[str, ...] = ()
    grupo: Optional[str] = None
    subcategoria: Optional[str] = None
    texto: Optional[str] = None
    comparar: Optional[str] = None
    comparar_categorias: tuple[str, ...] = ()
    desglose: Optional[str] = None
    top: int = TOP_POR_DEFECTO
    avisos: tuple[str, ...] = field(default=())


# ---------------------------------------------------------------- categorías

def categorias_de(conn: sqlite3.Connection, wid: int) -> dict[str, tuple[Optional[str], Optional[str]]]:
    """{motivo: (grupo, subcategoría)} del workspace, sin pandas (sirve para validar)."""
    filas = conn.execute("SELECT motivo, grupo, subcategoria FROM categorias WHERE workspace_id = ?",
                         (wid,)).fetchall()
    return {f["motivo"]: (f["grupo"], f["subcategoria"]) for f in filas}


def _sin_grupo(grupo: Any) -> bool:
    return not isinstance(grupo, str) or not grupo or grupo == SIN_CATEGORIZAR


def pistas_por_categoria(pistas: tuple[str, ...]) -> dict[str, set[str]]:
    """«Auto: nafta, peaje, …» → {"Auto": {"nafta", "peaje", …}} (palabras normalizadas)."""
    salida: dict[str, set[str]] = {}
    for linea in pistas:
        cat, _, resto = linea.partition(":")
        palabras = {normalizar(p).strip(" .") for p in resto.split(",")}
        salida[cat.strip()] = {p for p in palabras if p}
    return salida


def _palabras(t: str) -> list[str]:
    return re.findall(r"[a-z]+", t)


def _parecen(a: str, b: str) -> bool:
    """«salida» y «salidas», «compra» y «compras»: la misma palabra con otra terminación."""
    if len(a) < 4 or len(b) < 4:
        return a == b
    return a.startswith(b) or b.startswith(a) or (
        len(a) >= 5 and len(b) >= 5 and a[:-2] == b[:-2])


def _nombrada(categoria: str, dicho: str, pistas: dict[str, set[str]]) -> bool:
    """¿Franco nombró la categoría? Por su nombre («salidas») o por una pista («súper»)."""
    palabras = _palabras(dicho)
    if any(_parecen(c, w) for c in _palabras(normalizar(categoria)) if len(c) >= 4
           for w in palabras):
        return True
    return any(re.search(rf"\b{re.escape(p)}", dicho) for p in pistas.get(categoria, ()))


def sugerir_categoria(motivo: str, categorizadas: list[str],
                      pistas: dict[str, set[str]]) -> Optional[str]:
    """La categoría que el código propone para un motivo sin categorizar (decisión 3).
    Solo una sugerencia: no se aplica nada."""
    tipo, nombre = resolver_categoria(motivo, categorizadas)
    if tipo in ("exacta", "parecida"):
        return nombre
    t = normalizar(motivo)
    for cat, palabras in pistas.items():
        if cat in categorizadas and any(re.search(rf"\b{re.escape(p)}", t) for p in palabras):
            return cat
    return None


# ---------------------------------------------------------------- períodos

def _fin_de_mes(anio: int, mes: int) -> date:
    return date(anio, mes, calendar.monthrange(anio, mes)[1])


def _mes_antes(d: date) -> date:
    """El primer día del mes anterior al de `d`."""
    return date(d.year - 1, 12, 1) if d.month == 1 else date(d.year, d.month - 1, 1)


def _un_anio_antes(d: date) -> date:
    try:
        return d.replace(year=d.year - 1)
    except ValueError:                       # 29/02 → 28/02
        return d.replace(year=d.year - 1, day=28)


def _rango_txt(desde: date, hasta: date) -> str:
    if desde == hasta:
        return f"{desde:%d/%m/%Y}"
    inicio = f"{desde:%d/%m}" if desde.year == hasta.year else f"{desde:%d/%m/%Y}"
    return f"{inicio} al {hasta:%d/%m/%Y}"


def _nombre_mes(d: date) -> str:
    return f"{_MESES[d.month - 1]} {d.year}"


def _etiqueta(desde: date, hasta: date, unidad: str, completo: bool) -> str:
    """El nombre de un período derivado (el anterior, el del año pasado)."""
    if completo and unidad == "mes":
        return _nombre_mes(desde)
    if completo and unidad == "anio":
        return str(desde.year)
    return _rango_txt(desde, hasta)


def ultimo_mes(mes: int, hoy: date) -> date:
    """«En octubre»: el último octubre que ya empezó (el de este año si ya llegó)."""
    anio = hoy.year if mes <= hoy.month else hoy.year - 1
    return date(anio, mes, 1)


def resolver_periodo(crudo: Optional[dict], hoy: date, *, primera: Optional[date] = None) -> Periodo:
    """El período simbólico → fechas, con el reloj de Buenos Aires (nunca con Gemini).

    Sin período (o vacío), el mes en curso, marcado como no dicho (decisión 1). Un
    período que todavía no empezó es `ConsultaInvalida` («todavía no pasó»); uno que
    sigue (el mes en curso) se corta en hoy y queda `completo=False`.
    """
    crudo = crudo or {}
    tipo = crudo.get("tipo") or None
    dicho = tipo is not None
    tipo = tipo or "mes_actual"
    if tipo not in TIPOS_PERIODO:
        raise ConsultaInvalida(f"No conozco el período «{tipo}».")

    def entero(nombre: str, minimo: int, maximo: int) -> int:
        v = crudo.get(nombre)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or int(v) != v \
                or not minimo <= int(v) <= maximo:
            raise ConsultaInvalida(f"El período vino con «{nombre}» = {v!r}, que no sirve.")
        return int(v)

    lunes = hoy - timedelta(days=hoy.weekday())
    if tipo == "hoy":
        desde = hasta = hoy
        etiqueta, unidad = f"hoy ({hoy:%d/%m/%Y})", "dia"
    elif tipo == "ayer":
        desde = hasta = hoy - timedelta(days=1)
        etiqueta, unidad = f"ayer ({desde:%d/%m/%Y})", "dia"
    elif tipo == "semana_actual":
        desde, hasta, unidad = lunes, lunes + timedelta(days=6), "semana"
        etiqueta = f"esta semana ({_rango_txt(desde, min(hasta, hoy))})"
    elif tipo == "semana_pasada":
        desde, hasta, unidad = lunes - timedelta(days=7), lunes - timedelta(days=1), "semana"
        etiqueta = f"la semana pasada ({_rango_txt(desde, hasta)})"
    elif tipo in ("mes_actual", "mes_anterior", "mes"):
        if tipo == "mes_actual":
            desde = date(hoy.year, hoy.month, 1)
        elif tipo == "mes_anterior":
            desde = _mes_antes(hoy)
        else:
            mes = entero("mes", 1, 12)
            desde = ultimo_mes(mes, hoy) if crudo.get("anio") in (None, 0) else \
                date(entero("anio", 1900, 2200), mes, 1)
        hasta, unidad = _fin_de_mes(desde.year, desde.month), "mes"
        if desde.year == hoy.year and desde.month == hoy.month:
            etiqueta = f"este mes ({_rango_txt(desde, hoy)})"
        else:
            etiqueta = _nombre_mes(desde)
    elif tipo in ("anio_actual", "anio"):
        anio = hoy.year if tipo == "anio_actual" else entero("anio", 1900, 2200)
        desde, hasta, unidad = date(anio, 1, 1), date(anio, 12, 31), "anio"
        etiqueta = f"este año ({_rango_txt(desde, hoy)})" if anio == hoy.year else str(anio)
    elif tipo == "ultimos_dias":
        dias = entero("dias", 1, TOPE_DIAS)
        desde, hasta, unidad = hoy - timedelta(days=dias - 1), hoy, "dias"
        etiqueta = f"los últimos {dias} días ({_rango_txt(desde, hasta)})"
    elif tipo == "rango":
        try:
            desde = date.fromisoformat(str(crudo.get("desde") or ""))
            hasta = date.fromisoformat(str(crudo.get("hasta") or ""))
        except ValueError:
            raise ConsultaInvalida("El rango vino con una fecha que no entiendo.") from None
        if desde > hasta:
            raise ConsultaInvalida("El rango empieza después de terminar.")
        if (hasta - desde).days >= TOPE_DIAS + 3:          # 10 años, con los bisiestos
            raise ConsultaInvalida("Ese rango es de más de 10 años: acortalo un poco.")
        unidad, etiqueta = "dias", f"del {_rango_txt(desde, min(hasta, hoy))}"
    else:                                                  # todo
        desde, hasta, unidad = primera or hoy, hoy, "dias"
        etiqueta = f"desde el principio ({_rango_txt(desde, hasta)})"

    if desde > hoy:
        raise ConsultaInvalida("Ese período todavía no pasó, y proyecciones no hago.")
    completo = hasta <= hoy
    if not dicho:
        etiqueta = f"este mes, porque no dijiste cuándo ({_rango_txt(desde, hoy)})"
    return Periodo(desde, min(hasta, hoy), etiqueta, unidad, completo, dicho)


def periodo_anterior(p: Periodo) -> Periodo:
    """El período con el que se compara «contra el anterior».

    El mes en curso, contra **los mismos días** del mes anterior (como
    `totales_mes(hasta_dia=…)`); un mes entero, contra el mes anterior entero; un
    año, contra el año anterior (o los mismos días, si sigue); una semana, contra la
    anterior; lo demás, contra el mismo largo justo antes.
    """
    if p.unidad == "mes":
        desde = _mes_antes(p.desde)
        fin = _fin_de_mes(desde.year, desde.month)
        hasta = fin if p.completo else min(desde + (p.hasta - p.desde), fin)
    elif p.unidad == "anio":
        desde, hasta = _un_anio_antes(p.desde), _un_anio_antes(p.hasta)
    elif p.unidad == "semana":
        desde, hasta = p.desde - timedelta(days=7), p.hasta - timedelta(days=7)
    else:
        largo = p.hasta - p.desde
        hasta = p.desde - timedelta(days=1)
        desde = hasta - largo
    return Periodo(desde, hasta, _etiqueta(desde, hasta, p.unidad, p.completo), p.unidad,
                   p.completo)


def mismo_periodo_anio_anterior(p: Periodo) -> Periodo:
    desde, hasta = _un_anio_antes(p.desde), _un_anio_antes(p.hasta)
    if p.unidad == "mes" and p.completo:
        hasta = _fin_de_mes(desde.year, desde.month)
    return Periodo(desde, hasta, _etiqueta(desde, hasta, p.unidad, p.completo), p.unidad,
                   p.completo)


# ---------------------------------------------------------------- ¿lo dijo Franco?

def _fecha_dicha(f: date, dicho: str, hoy: date, *, es_hasta: bool) -> bool:
    """¿La fecha de un rango sale del mensaje? (el día y el mes, o el principio o el fin
    de un mes que nombró; «hoy»/«ayer»; hasta hoy siempre vale como final)."""
    if (f == hoy and (es_hasta or re.search(r"\bhoy\b", dicho))) or (
            f == hoy - timedelta(days=1) and re.search(r"\bayer\b", dicho)):
        return True
    anios = {int(a) for a in re.findall(r"\b(19\d\d|20\d\d)\b", dicho)}
    if anios and f.year not in anios:
        return False
    if re.search(rf"(?<!\d)0?{f.day}/0?{f.month}(?!\d)", dicho):
        return True
    meses_dichos = {i + 1 for i, m in enumerate(_MESES) if re.search(rf"\b{m}\b", dicho)}
    if "setiembre" in dicho:
        meses_dichos.add(9)
    # Sin año en el mensaje, el del último de ese mes que ya empezó (como «en octubre»).
    if not anios and f.year != ultimo_mes(f.month, hoy).year:
        return False
    dia_dicho = re.search(rf"(?<![\d/]){f.day}(?![\d/])", dicho) is not None
    if f.month in meses_dichos:
        borde = f.day == 1 if not es_hasta else f == _fin_de_mes(f.year, f.month)
        return dia_dicho or borde
    # «del 1 al 15»: sin mes, el mes en curso.
    return not meses_dichos and dia_dicho and (f.year, f.month) == (hoy.year, hoy.month)


def _periodo_dicho(crudo: dict, dicho: str, hoy: date) -> bool:
    """¿El período simbólico sale de lo que dijo Franco? (el mes en curso no hace falta)."""
    tipo = crudo.get("tipo")
    pasado = re.search(r"\b(pasad[oa]|anterior|ultim[oa])\b", dicho)
    if tipo in (None, "", "mes_actual"):
        return True
    if tipo == "hoy":
        return bool(re.search(r"\bhoy\b", dicho))
    if tipo == "ayer":
        return bool(re.search(r"\b(ayer|anoche)\b", dicho))
    if tipo == "semana_actual":
        return "semana" in dicho
    if tipo == "semana_pasada":
        return "semana" in dicho and bool(pasado)
    if tipo == "mes_anterior":
        previo = _mes_antes(hoy).month
        return ("mes" in dicho and bool(pasado)) or bool(re.search(rf"\b{_MESES[previo - 1]}\b", dicho))
    if tipo == "mes":
        mes = crudo.get("mes")
        if not isinstance(mes, int) or not 1 <= mes <= 12:
            return False
        nombres = [_MESES[mes - 1]] + (["setiembre"] if mes == 9 else [])
        ok = any(re.search(rf"\b{n}\b", dicho) for n in nombres)
        anio = crudo.get("anio")
        return ok and (anio in (None, 0) or str(anio) in dicho
                       or (anio == hoy.year - 1 and "pasado" in dicho)
                       or anio == ultimo_mes(mes, hoy).year)
    if tipo == "anio_actual":
        return bool(re.search(r"\b(ano|anio)\b", dicho)) or str(hoy.year) in dicho
    if tipo == "anio":
        anio = crudo.get("anio")
        return (str(anio) in dicho
                or (anio == hoy.year and bool(re.search(r"\beste (ano|anio)\b", dicho)))
                or (anio == hoy.year - 1 and bool(re.search(r"\b(ano|anio) pasado\b", dicho))))
    if tipo == "ultimos_dias":
        dias = crudo.get("dias")
        return (re.search(rf"(?<!\d){dias}(?!\d)", dicho) is not None
                or (dias == 7 and "semana" in dicho) or (dias in (30, 31) and "mes" in dicho)
                or (dias == 15 and "quincena" in dicho)
                or (dias in (365, 366) and bool(re.search(r"\b(ano|anio)\b", dicho))))
    if tipo == "todo":
        return bool(re.search(r"\b(siempre|historia|nunca|todo el tiempo|desde el principio|"
                              r"en total|desde que)\b", dicho))
    return tipo == "rango"                     # las fechas se miran aparte, una por una


# ---------------------------------------------------------------- validar

def _lista(v: Any, que: str) -> list:
    if v in (None, ""):
        return []
    if not isinstance(v, list) or not all(isinstance(x, str) for x in v):
        raise ConsultaInvalida(f"«{que}» vino en un formato que no entiendo.")
    return [x.strip() for x in v if x.strip()]


def _objeto(v: Any, que: str) -> dict:
    if v in (None, ""):
        return {}
    if not isinstance(v, dict):
        raise ConsultaInvalida(f"«{que}» vino en un formato que no entiendo.")
    return v


def _resolver_categorias(nombres: list[str], existentes: list[str], dicho: str,
                         pistas: dict[str, set[str]]) -> tuple[str, ...]:
    if len(nombres) > TOPE_CATEGORIAS:
        raise ConsultaInvalida(f"Son muchas categorías juntas: hasta {TOPE_CATEGORIAS}.")
    salida = []
    for nombre in nombres:
        tipo, exacta = resolver_categoria(nombre, existentes)
        if tipo == "parecida":
            raise ConsultaInvalida(f"¿Quisiste decir *{exacta}*? Preguntame con ese nombre.")
        if tipo == "nueva":
            cercanas = difflib.get_close_matches(normalizar(nombre),
                                                 [normalizar(e) for e in existentes], n=3, cutoff=0.5)
            por_norma = {normalizar(e): e for e in existentes}
            mas = (" Las más parecidas: " + ", ".join(por_norma[c] for c in cercanas) + ".") \
                if cercanas else ""
            raise ConsultaInvalida(f"No tengo una categoría *{nombre}*.{mas}")
        if not _nombrada(exacta, dicho, pistas):
            # Fly, 17/12 en otro paso: Gemini elige a ciegas. «Comida» no es ninguna.
            raise ConsultaInvalida(
                f"No sé si con eso te referís a *{exacta}*. Decime la categoría con su nombre "
                f"(por ejemplo: «¿cuánto gasté en {exacta}?»).")
        if exacta not in salida:
            salida.append(exacta)
    return tuple(salida)


# -- Lo que Gemini no arma bien solo (Fly, 18/12/2026, primera corrida de --paso4b). Cada
# arreglo es determinístico y sale de lo que dijo Franco, como `lenguaje._corregida`.

_RE_MAYOR = re.compile(r"\b(mayor|mas grande|mas cara?|mas caro|grande|caro|cara)\b")
_RE_TOP = re.compile(r"\btop\s*(\d{1,2})\b")


def _categoria_de_palabra(texto: str, existentes: list[str],
                          pistas: dict[str, set[str]]) -> Optional[str]:
    """«super» → Compras (una pista), «salidas» → Salidas: la categoría que la palabra
    nombra sin dudas, o None. Gemini la ponía en `filtro.texto` («Gasto con «super» en el
    comentario»), que busca otra cosa."""
    tipo, nombre = resolver_categoria(texto, existentes)
    if tipo == "exacta":
        return nombre
    candidatas = {cat for cat, ws in pistas.items() if cat in existentes
                  for w in texto.split() if w in ws}
    candidatas |= {e for e in existentes for w in texto.split()
                   if any(_parecen(c, w) for c in _palabras(normalizar(e)) if len(c) >= 4)}
    return next(iter(candidatas)) if len(candidatas) == 1 else None


def _ajustada(crudo: dict, mensaje: str, existentes: list[str],
              pistas: dict[str, set[str]]) -> dict:
    """La consulta con los arreglos de código (una copia: no toca lo que mandó Gemini)."""
    crudo = {k: (dict(v) if isinstance(v, dict) else v) for k, v in crudo.items()}
    filtro = crudo.get("filtro") if isinstance(crudo.get("filtro"), dict) else None
    t = normalizar(mensaje)
    # «¿cuánto gasté en súper?» → texto «super»: es la categoría Compras, no un comentario.
    if filtro and isinstance(filtro.get("texto"), str) and filtro["texto"].strip():
        cat = _categoria_de_palabra(normalizar(filtro["texto"]).strip(" «»\"'"), existentes, pistas)
        actuales = filtro.get("categorias") if isinstance(filtro.get("categorias"), list) else []
        if cat is not None and (not actuales or cat in actuales):
            filtro["categorias"] = actuales or [cat]
            filtro["texto"] = None
    # «¿en qué gasto más?» → «el más grande»: «mayor» es un solo movimiento y pide la palabra.
    if crudo.get("agregacion") == "mayor" and not _RE_MAYOR.search(t):
        if re.search(r"\ben que\b", t):
            crudo["agregacion"] = "total"
            crudo["desglose"] = crudo.get("desglose") or {"por": "categoria"}
        else:
            raise ConsultaInvalida("¿Querés el gasto más grande (un solo movimiento) o en qué "
                                   "categoría gastás más? Decímelo así.")
    # «top 3 de gastos» → un ranking de 3, aunque Gemini no lo arme o ponga otro número.
    if (m := _RE_TOP.search(t)) and 1 <= int(m.group(1)) <= TOPE_TOP:
        desglose = crudo.get("desglose") if isinstance(crudo.get("desglose"), dict) else None
        if desglose:
            desglose["top"] = int(m.group(1))
        elif (crudo.get("agregacion") or "total") in ("total", "cantidad") and \
                crudo.get("medida") != "resultado" and not crudo.get("comparar"):
            crudo["desglose"] = {"por": "categoria", "top": int(m.group(1))}
    # «¿salidas o compras?» con las dos en el mismo lado (el filtro o la comparación): A contra B.
    comparar = crudo.get("comparar") if isinstance(crudo.get("comparar"), dict) else None
    if comparar and comparar.get("con") == "otra_categoria":
        en_filtro = filtro.get("categorias") if filtro and isinstance(filtro.get("categorias"), list) else []
        en_comparar = comparar.get("categorias") if isinstance(comparar.get("categorias"), list) else []
        if not en_comparar and len(en_filtro) >= 2:
            comparar["categorias"], filtro["categorias"] = en_filtro[1:], en_filtro[:1]
        elif not en_filtro and len(en_comparar) >= 2:
            filtro = crudo["filtro"] = {**(filtro or {}), "categorias": en_comparar[:1]}
            comparar["categorias"] = en_comparar[1:]
    return crudo


#: La medida que no es el gasto tiene que estar dicha (Fly, 18/12: «¿cuánto tengo en el
#: banco?» → ingresos del mes). El gasto es lo que se pregunta casi siempre.
_PALABRAS_MEDIDA = {
    "ingreso": r"\b(cobr|ingres|entr[oóaé]|sueld|haber|gan[eé]|percib)",
    "inversion": r"\b(invert|inversi)",
    "resultado": r"\b(resultado|ahorr|me qued|me sobr|balance del|me fue)",
}
_RE_SALDOS = re.compile(r"\b(saldo|banco|caja|fima|efectivo|tengo)\b")
_RE_GASTO = re.compile(r"\b(gast|pag[uoée]|compr|carg|consum)")
#: Alguna pista de cuándo en el mensaje: si la hay y el período de Gemini no sale de ella,
#: se pregunta; si no hay ninguna, va el mes en curso (decisión 1).
_RE_TIEMPO = re.compile(
    r"\d|\b(hoy|ayer|anoche|manana|semanas?|mes|meses|mensual\w*|ano|anos|anio|anios|anual\w*|"
    r"dias?|diari\w*|pasad[oa]s?|anterior\w*|ultim[oa]s?|desde|hasta|siempre|historic\w*|"
    r"nunca|todo|toda|total|fin de semana|feriado|vacaciones|navidad|fiestas|verano|invierno|"
    r"otono|primavera|trimestre|semestre|quincena|setiembre|" + "|".join(_MESES) + r")\b")


#: «en comida», «en el gimnasio»: lo que Franco nombró después de «en». Fly, 21/12/2026
#: (v71): a «¿cuánto gasté en comida?» Gemini a veces no mandó ningún filtro y salió el
#: gasto total del mes. Una palabra nombrada que la consulta no usa se repregunta.
_RE_EN = re.compile(r"\ben (?:el |la |los |las |lo de |mi |mis )?([a-z]+)")
_NO_SON_NOMBRES = {"que", "cual", "cuales", "total", "general", "promedio", "este", "esta",
                   "estos", "estas", "ese", "esa", "esos", "esas", "cada", "otro", "otra"}


def _palabra_sin_usar(t_mensaje: str, cats: tuple[str, ...], grupo: Optional[str],
                      sub: Optional[str], texto: Optional[str],
                      pistas: dict[str, set[str]]) -> Optional[str]:
    """La primera palabra que Franco nombró con «en …» y la consulta no usa (ni como
    categoría, ni grupo, ni subcategoría, ni texto a buscar), o None. Las fechas
    («en octubre», «en 2026»), «en qué» y la medida («en gastos fijos») no cuentan."""
    for w in _RE_EN.findall(t_mensaje):
        if (w in _NO_SON_NOMBRES or _RE_TIEMPO.search(w) or _RE_GASTO.match(w)
                or any(re.search(p, w) for p in _PALABRAS_GRUPO.values())
                or any(re.search(p, w) for p in _PALABRAS_MEDIDA.values())):
            continue
        if texto is not None and (w in texto or texto in w):
            continue
        if sub is not None and any(_parecen(s, w) for s in _palabras(normalizar(sub))):
            continue
        if any(_nombrada(c, w, pistas) for c in cats):
            continue
        return w
    return None


def validar(crudo: Any, *, mensaje: str, hoy: date,
            categorias: dict[str, tuple[Optional[str], Optional[str]]],
            pistas: Optional[dict[str, set[str]]] = None, charla: str = "",
            primera: Optional[date] = None) -> Consulta:
    """La consulta que mandó Gemini → `Consulta`, o `ConsultaInvalida`.

    `categorias`: {motivo: (grupo, subcategoría)} (los motivos sin fila valen como
    «Sin categorizar»). `charla`: en modo Gemini, lo hablado antes (lo que Franco
    dijo y lo que le contestó el Secretario): «¿y en noviembre?» sigue la anterior.
    `primera`: la fecha del movimiento más viejo (para el período `todo`).
    """
    if not isinstance(crudo, dict) or not crudo:
        raise ConsultaInvalida("No pude armar esa consulta.")
    if sobran := set(crudo) - _CLAVES:
        raise ConsultaInvalida(f"La consulta vino con campos que no conozco ({', '.join(sorted(sobran))}).")
    pistas = pistas or {}
    dicho = normalizar(mensaje + "\n" + charla)
    crudo = _ajustada(crudo, mensaje, sorted(categorias), pistas)
    medida = crudo.get("medida")
    if medida not in MEDIDAS:
        raise ConsultaInvalida("No entendí qué querés medir (gastos, ingresos, inversiones o "
                               "el resultado).")
    t_mensaje = normalizar(mensaje)
    dicha = medida == "gasto" or re.search(_PALABRAS_MEDIDA[medida], dicho)
    if _RE_SALDOS.search(t_mensaje) and not _RE_GASTO.search(t_mensaje) and not (
            medida != "gasto" and re.search(_PALABRAS_MEDIDA[medida], t_mensaje)):
        raise ConsultaInvalida("Lo que tenés (caja, FIMA y efectivo) no es una cuenta de lo "
                               "cargado: mandame *saldo*.")
    if not dicha:
        raise ConsultaInvalida(f"No me quedó claro si preguntás por {_MEDIDA_NOMBRE[medida][3:] if medida != 'resultado' else 'el resultado'}. "
                               "Decime si son gastos, ingresos, inversiones o el resultado.")
    agregacion = crudo.get("agregacion") or "total"
    if agregacion not in AGREGACIONES:
        raise ConsultaInvalida(f"No sé calcular «{agregacion}».")

    filtro = _objeto(crudo.get("filtro"), "filtro")
    if sobran := set(filtro) - {"categorias", "grupo", "subcategoria", "texto"}:
        raise ConsultaInvalida(f"El filtro vino con campos que no conozco ({', '.join(sorted(sobran))}).")
    existentes = sorted(categorias)
    cats = _resolver_categorias(_lista(filtro.get("categorias"), "categorías"), existentes,
                                dicho, pistas)
    grupo = filtro.get("grupo") or None
    if grupo is not None:
        if grupo not in GRUPOS:
            raise ConsultaInvalida(f"No conozco el grupo «{grupo}».")
        if not re.search(_PALABRAS_GRUPO[grupo], dicho):
            raise ConsultaInvalida(f"No me quedó claro si preguntás por *{grupo}*. Decímelo con "
                                   "la palabra (gastos fijos, variables…).")
    sub = (filtro.get("subcategoria") or "").strip() or None
    if sub is not None:
        subs = {normalizar(s): s for _, s in categorias.values() if s}
        if normalizar(sub) not in subs:
            raise ConsultaInvalida(f"No tengo una subcategoría *{sub}*.")
        sub = subs[normalizar(sub)]
        if normalizar(sub) not in dicho:
            raise ConsultaInvalida(f"No me quedó claro si preguntás por *{sub}*.")
    texto = normalizar(str(filtro.get("texto") or "")).strip(" «»\"'") or None
    if texto is not None:
        if len(texto) > TOPE_TEXTO:
            raise ConsultaInvalida("El texto a buscar es muy largo.")
        if texto not in dicho:
            # Lo inventó Gemini: buscar algo que Franco no dijo da otra cifra.
            raise ConsultaInvalida(f"Iba a buscar «{texto}» en los comentarios, pero no lo "
                                   "dijiste así. Decime qué busco.")

    def grupo_de(m: str) -> Optional[str]:
        g = (categorias.get(m) or (None, None))[0]
        return SIN_CATEGORIZAR if _sin_grupo(g) else g

    if medida == "resultado" and (cats or grupo or sub or texto):
        raise ConsultaInvalida("El resultado (ingresos − gastos) es de todo: no lo puedo filtrar "
                               "por categoría. Preguntame por el gasto o el ingreso de esa categoría.")
    if medida != "resultado":
        validos = set(GRUPOS_DE[medida]) | ({SIN_CATEGORIZAR} if medida == "gasto" else set())
        for m in cats:
            g = grupo_de(m)
            dual = m == "Inversiones" and medida in ("ingreso", "inversion")
            if g not in validos and not dual:
                raise ConsultaInvalida(f"*{m}* es {g}, no {_MEDIDA_NOMBRE[medida]}: preguntame por "
                                       f"{_MEDIDA_NOMBRE[_MEDIDA_DE_GRUPO.get(g, 'gasto')]}.")
        if grupo is not None and grupo not in GRUPOS_DE[medida]:
            raise ConsultaInvalida(f"*{grupo}* no es {_MEDIDA_NOMBRE[medida]}.")

    periodo_crudo = {k: (int(v) if isinstance(v, float) and v.is_integer() else v)
                     for k, v in _objeto(crudo.get("periodo"), "período").items()}
    if sobran := set(periodo_crudo) - {"tipo", "mes", "anio", "dias", "desde", "hasta"}:
        raise ConsultaInvalida(f"El período vino con campos que no conozco ({', '.join(sorted(sobran))}).")
    if not _periodo_dicho(periodo_crudo, dicho, hoy) and not _RE_TIEMPO.search(t_mensaje):
        # Franco no dijo cuándo y Gemini puso un período igual («¿cuánto gasté en súper?»
        # salió con un período inventado): decisión 1, el mes en curso, aclarado.
        periodo_crudo = {}
    if not _periodo_dicho(periodo_crudo, dicho, hoy):
        raise ConsultaInvalida("No me quedó claro de qué período. Decime cuándo: este mes, el "
                               "pasado, un mes («en octubre»), un año, los últimos días…")
    periodo = resolver_periodo(periodo_crudo, hoy, primera=primera)
    if periodo_crudo.get("tipo") == "rango":
        d, h = (date.fromisoformat(periodo_crudo[k]) for k in ("desde", "hasta"))
        if not (_fecha_dicha(d, dicho, hoy, es_hasta=False) and _fecha_dicha(h, dicho, hoy, es_hasta=True)):
            raise ConsultaInvalida(f"Iba a tomar del {_rango_txt(d, h)}, pero esas fechas no "
                                   "las dijiste así. Decímelas (por ejemplo: «del 1/11 al 15/11»).")

    avisos: list[str] = []
    comparar = _objeto(crudo.get("comparar"), "comparar")
    con = comparar.get("con") or None
    otras: tuple[str, ...] = ()
    if con is not None:
        if con not in COMPARACIONES:
            raise ConsultaInvalida(f"No sé comparar «{con}».")
        if con == "otra_categoria":
            if medida == "resultado" or not cats:
                raise ConsultaInvalida("Para comparar categorías decime cuáles (por ejemplo: "
                                       "«¿gasté más en Salidas o en Compras?»).")
            otras = tuple(c for c in _resolver_categorias(
                _lista(comparar.get("categorias"), "categorías a comparar"), existentes, dicho,
                pistas) if c not in cats)
            if not otras:
                raise ConsultaInvalida("Para comparar categorías decime contra cuál.")
        elif periodo_crudo.get("tipo") == "todo":
            raise ConsultaInvalida("Desde el principio no tiene período anterior con el que comparar.")
        if agregacion == "mayor":
            avisos.append("La comparación no va con «el más grande»: te paso solo eso.")
            con, otras = None, ()

    desglose = _objeto(crudo.get("desglose"), "desglose")
    por = desglose.get("por") or None
    top = TOP_POR_DEFECTO
    if por is not None:
        if por not in DESGLOSES:
            raise ConsultaInvalida(f"No sé desglosar por «{por}».")
        top_crudo = desglose.get("top")
        if top_crudo not in (None, 0):
            if isinstance(top_crudo, bool) or not isinstance(top_crudo, (int, float)) \
                    or int(top_crudo) != top_crudo or not 1 <= top_crudo <= TOPE_TOP:
                raise ConsultaInvalida(f"Un ranking va de 1 a {TOPE_TOP}.")
            top = int(top_crudo)
        elif por == "mes":
            top = TOPE_TOP
        if medida == "resultado" and por != "mes":
            raise ConsultaInvalida("El resultado lo puedo abrir por mes, no por categoría.")
        if con is not None:
            avisos.append("Comparar y desglosar juntos no: te paso la comparación.")
            por = None
        elif agregacion == "mayor":
            avisos.append("El desglose no va con «el más grande»: te paso solo eso.")
            por = None
    if medida == "resultado" and agregacion not in ("total", "promedio_mensual"):
        raise ConsultaInvalida("Del resultado te puedo dar el total o el promedio por mes.")

    if (suelta := _palabra_sin_usar(t_mensaje, cats + otras, grupo, sub, texto, pistas)) is not None:
        raise ConsultaInvalida(f"No sé qué es «{suelta}»: no tengo una categoría con ese nombre. "
                               "Decime la categoría con su nombre (por ejemplo: «¿cuánto gasté "
                               "en Salidas?»).")

    return Consulta(medida=medida, agregacion=agregacion, periodo=periodo, categorias=cats,
                    grupo=grupo, subcategoria=sub, texto=texto, comparar=con,
                    comparar_categorias=otras, desglose=por, top=top, avisos=tuple(avisos))


_MEDIDA_NOMBRE = {"gasto": "un gasto", "ingreso": "un ingreso", "inversion": "una inversión",
                  "resultado": "el resultado"}
_MEDIDA_DE_GRUPO = {"Ingreso": "ingreso", "Inversion": "inversion", "Gasto Fijo": "gasto",
                    "Gasto Variable": "gasto"}


# ---------------------------------------------------------------- calcular

def _datos(conn: sqlite3.Connection, user_id: int):
    """Lo cargado con su grupo efectivo (las reglas duales): lo mismo que usa el Dashboard."""
    from places.finanzas.core.categorizer import grupos_efectivos   # diferido: pandas
    from places.finanzas.core.metrics import load_categorias_full, load_transactions

    df = load_transactions(conn, user_id=user_id)
    cats = load_categorias_full(conn, user_id=user_id)
    if df.empty:
        return df, cats
    df = df.copy()
    df["grupo"], df["subcategoria"] = grupos_efectivos(df["motivo"], df["pasivos"],
                                                       df["ingresos"], cats)
    df["sin_grupo"] = df["grupo"].map(_sin_grupo)
    df["dia"] = df["fecha"].dt.date
    return df, cats


def _en(df, p: Periodo):
    return df[(df["dia"] >= p.desde) & (df["dia"] <= p.hasta)]


def _con_filtro(df, c: Consulta, categorias: tuple[str, ...]):
    if categorias:
        df = df[df["motivo"].isin(categorias)]
    if c.grupo:
        df = df[df["grupo"] == c.grupo]
    if c.subcategoria:
        df = df[df["subcategoria"] == c.subcategoria]
    if c.texto:
        df = df[df["comentario"].fillna("").map(normalizar).str.contains(c.texto, regex=False)]
    return df


def _de_la_medida(df, medida: str):
    """Las filas que cuentan para la medida, con su `valor` (como el Dashboard)."""
    columna = "ingresos" if medida == "ingreso" else "pasivos"
    filas = df[df["grupo"].isin(GRUPOS_DE[medida])].copy()
    filas["valor"] = filas[columna]
    return filas[filas["valor"] != 0]


@dataclass
class Cifras:
    total: float
    cantidad: int
    filas: Any                 # el DataFrame de lo que cuenta
    meses: int = 1             # meses con movimientos en el período (para el promedio)
    desahorro: float = 0.0
    ingresos: float = 0.0      # para el resultado
    gastos: float = 0.0


def cifras(df, c: Consulta, p: Periodo, categorias: Optional[tuple[str, ...]] = None) -> Cifras:
    """Lo que vale la consulta en el período `p` (con otras categorías, si se compara)."""
    en = _en(df, p)
    meses = max(1, int(en["fecha"].dt.to_period("M").nunique())) if not en.empty else 1
    if c.medida == "resultado":
        ing, gas = _de_la_medida(en, "ingreso"), _de_la_medida(en, "gasto")
        i, g = float(ing["valor"].sum()), float(gas["valor"].sum())
        return Cifras(i - g, len(ing) + len(gas), en, meses, ingresos=i, gastos=g)
    filas = _de_la_medida(_con_filtro(en, c, c.categorias if categorias is None else categorias),
                          c.medida)
    desahorro = float(filas.loc[filas["subcategoria"] == "Desahorro", "valor"].sum()) \
        if c.medida == "ingreso" else 0.0
    return Cifras(float(filas["valor"].sum()), len(filas), filas, meses, desahorro)


def _valor(c: Consulta, x: Cifras) -> float:
    if c.agregacion == "cantidad":
        return float(x.cantidad)
    if c.agregacion == "promedio_mensual":
        return x.total / x.meses
    return x.total


# ---------------------------------------------------------------- redactar

_TITULO = {"gasto": "Gasto", "ingreso": "Ingresos", "inversion": "Inversión",
           "resultado": "Resultado (ingresos − gastos)"}
_PLURAL = {"gasto": "gastos", "ingreso": "ingresos", "inversion": "inversiones"}


def _que(c: Consulta) -> str:
    """«Gasto en Compras», «Cantidad de gastos en Auto», «El gasto más grande»…"""
    base = {"total": _TITULO[c.medida],
            "promedio_mensual": f"{_TITULO[c.medida]} promedio por mes",
            "cantidad": f"Cantidad de {_PLURAL.get(c.medida, 'movimientos')}",
            "mayor": f"{'El gasto' if c.medida == 'gasto' else 'El ingreso' if c.medida == 'ingreso' else 'La inversión'} más grande"}[c.agregacion]
    if c.comparar == "otra_categoria":
        return f"{base}: {' y '.join(c.categorias)} vs {' y '.join(c.comparar_categorias)}"
    if c.desglose == "categoria":
        base += " por categoría"
    elif c.desglose == "grupo":
        base += " por grupo"
    elif c.desglose == "mes":
        base += " por mes"
    if c.categorias:
        base += " en " + " y ".join(c.categorias)
    if c.grupo:
        base += f" en {c.grupo}"
    if c.subcategoria:
        base += f" en {c.subcategoria}"
    if c.texto:
        base += f" con «{c.texto}» en el comentario"
    return base


def _cuantos(n: int) -> str:
    return "1 movimiento" if n == 1 else f"{n} movimientos"


def _num(c: Consulta, v: float) -> str:
    return _cuantos(int(v)) if c.agregacion == "cantidad" else pesos(v)


def _versus(c: Consulta, actual: float, anterior: float, etiqueta: str) -> str:
    """«vs. 01/11 al 18/11/2026: $142.000 — más (+30,6%, +$43.400)». Lo decide el código."""
    from core.formato import fmt_pct

    diff = actual - anterior
    palabra = "más" if diff > 0 else "menos" if diff < 0 else "igual"
    if anterior == 0:
        cola = "sin base de comparación" if actual else "igual"
    else:
        signo = "+" if diff > 0 else "-" if diff < 0 else ""
        dif = f"{signo}{_cuantos(abs(int(diff)))}" if c.agregacion == "cantidad" else \
            f"{signo}{pesos(abs(diff))}"
        cola = f"{palabra} ({fmt_pct(diff / abs(anterior) * 100, signo=True)}, {dif})"
    return f"vs. {etiqueta}: {_num(c, anterior)} — {cola}"


def _en_periodo(etiqueta: str) -> str:
    """«en noviembre 2026», pero «ayer (…)», «este mes (…)», «del 01/11 al …» sin el «en»."""
    if etiqueta.startswith(("hoy", "ayer", "este", "esta", "la ", "los ", "desde", "del ")):
        return etiqueta
    return f"en {etiqueta}"


def _a_medias(p: Periodo) -> Optional[str]:
    if p.completo:
        return None
    if p.unidad == "mes":
        return f"(el mes sigue: {p.hasta.day} de {calendar.monthrange(p.desde.year, p.desde.month)[1]} días)"
    if p.unidad == "anio":
        dias = 366 if calendar.isleap(p.desde.year) else 365
        return f"(el año sigue: día {p.hasta.timetuple().tm_yday} de {dias})"
    if p.unidad == "semana":
        return "(la semana sigue)"
    return None


def _sin_categorizar(df, c: Consulta, p: Periodo, categorias: list[str],
                     pistas: dict[str, set[str]]) -> list[str]:
    """Lo «Sin categorizar» del período, aparte y sin sumar, con una categoría
    propuesta para cada motivo (decisiones 3 de Franco, 18/12/2026)."""
    if c.medida != "gasto" or c.grupo or c.subcategoria:
        return []
    filas = _en(df, p)
    filas = filas[filas["sin_grupo"] & (filas["pasivos"] != 0)]
    if c.categorias:
        filas = filas[filas["motivo"].isin(c.categorias)]
    if c.texto:
        filas = filas[filas["comentario"].fillna("").map(normalizar).str.contains(c.texto, regex=False)]
    if filas.empty:
        return []
    por_motivo = filas.groupby("motivo")["pasivos"].sum().sort_values(ascending=False)
    detalle = ", ".join(f"{m} {pesos(v)}" for m, v in list(por_motivo.items())[:3])
    if len(por_motivo) > 3:
        detalle += f" y {len(por_motivo) - 3} más"
    lineas = [f"Aparte, sin sumar: {pesos(float(filas['pasivos'].sum()))} sin categorizar ({detalle})."]
    propuestas = [f"«{m}» → {s}" for m in por_motivo.index
                  if (s := sugerir_categoria(m, categorias, pistas))]
    if propuestas:
        lineas.append("Te propongo: " + ", ".join(propuestas[:3])
                      + ". Lo cambiás desde la app (Transacciones o Configuración).")
    else:
        lineas.append("Asignales grupo en Configuración.")
    return lineas


def responder(conn: sqlite3.Connection, c: Consulta, *, user_id: int, hoy: date,
              pistas: Optional[dict[str, set[str]]] = None) -> str:
    """La respuesta entera, armada por el código: cómo lo entendió, la cifra y lo que
    corresponda (comparación, ranking, aclaración). Solo lee."""
    pistas = pistas or {}
    p = c.periodo
    titulo = f"📊 {_que(c)} · {p.etiqueta}"
    if c.desglose in ("categoria", "grupo"):
        titulo += f" · top {c.top}"
    lineas = [titulo, *c.avisos]
    df, cats = _datos(conn, user_id)
    if df.empty:
        return "\n".join(lineas + ["Todavía no hay movimientos cargados."])
    primera = min(df["dia"])
    categorizadas = sorted(m for m, (g, _) in cats.items() if not _sin_grupo(g))
    aparte = _sin_categorizar(df, c, p, categorizadas, pistas)
    if p.hasta < primera:
        return "\n".join(lineas + [f"No hay movimientos {_en_periodo(p.etiqueta)} (lo más viejo que tengo "
                                   f"es del {primera:%d/%m/%Y})."])
    x = cifras(df, c, p)

    if c.comparar == "otra_categoria":
        y = cifras(df, c, p, c.comparar_categorias)
        a, b = _valor(c, x), _valor(c, y)
        nombre_a, nombre_b = " y ".join(c.categorias), " y ".join(c.comparar_categorias)
        lineas.append(f"{nombre_a} {_num(c, a)} · {nombre_b} {_num(c, b)}")
        if a == b == 0:
            lineas.append(f"Ninguna tiene {_PLURAL.get(c.medida, 'movimientos')} en ese período.")
        elif a == b:
            lineas.append("Las dos dan lo mismo.")
        else:
            mas, menos, va, vb = (nombre_a, nombre_b, a, b) if a > b else (nombre_b, nombre_a, b, a)
            from core.formato import fmt_pct
            pct = f" ({fmt_pct((va - vb) / vb * 100, signo=True)})" if vb else ""
            lineas.append(f"{mas}: {_num(c, va - vb)} más que {menos}{pct}.")
        return "\n".join(lineas + aparte)

    if x.cantidad == 0 and c.comparar is None:
        que = _PLURAL.get(c.medida, "movimientos")
        donde = f" en {' y '.join(c.categorias)}" if c.categorias else ""
        linea = f"No hay {que}{' con grupo' if aparte else ''}{donde} {_en_periodo(p.etiqueta)}."
        if c.categorias and not aparte:
            previas = df[df["motivo"].isin(c.categorias) & (df["dia"] <= hoy)]
            if not previas.empty:
                u = previas.iloc[-1]
                monto = u["ingresos"] or u["pasivos"]
                linea += f" El último de {u['motivo']} fue el {u['dia']:%d/%m/%Y}: {pesos(monto)}."
        return "\n".join(lineas + [linea] + aparte)

    if c.agregacion == "mayor":
        u = x.filas.sort_values(["valor", "id"], ascending=[False, True]).iloc[0]
        linea = f"{pesos(u['valor'])} el {u['dia']:%d/%m/%Y} en {u['motivo']}"
        if isinstance(u["comentario"], str) and u["comentario"].strip():   # NULL llega como NaN
            linea += f" · {u['comentario']}"
        lineas.append(linea)
        return "\n".join(lineas + aparte)

    if c.desglose == "mes":
        if c.medida == "resultado":
            ing, gas = _de_la_medida(_en(df, p), "ingreso"), _de_la_medida(_en(df, p), "gasto")
            por_mes = (ing.groupby(ing["fecha"].dt.to_period("M"))["valor"].sum()
                       .sub(gas.groupby(gas["fecha"].dt.to_period("M"))["valor"].sum(), fill_value=0))
        elif c.agregacion == "cantidad":
            por_mes = x.filas.groupby(x.filas["fecha"].dt.to_period("M"))["valor"].count()
        else:
            por_mes = x.filas.groupby(x.filas["fecha"].dt.to_period("M"))["valor"].sum()
        por_mes = por_mes.sort_index()
        if len(por_mes) > c.top:
            lineas.append(f"(los últimos {c.top} meses con movimientos)")
            por_mes = por_mes.iloc[-c.top:]
        lineas += [f"{periodo.month:02d}/{periodo.year} {_num(c, float(v))}"
                   for periodo, v in por_mes.items()]
        lineas.append(f"Total: {_num(c, x.cantidad if c.agregacion == 'cantidad' else x.total)}")
        return "\n".join(lineas + aparte)

    if c.desglose in ("categoria", "grupo"):
        from core.formato import fmt_pct

        columna = "motivo" if c.desglose == "categoria" else "grupo"
        if c.agregacion == "cantidad":
            ranking = x.filas.groupby(columna)["valor"].count()
        else:
            ranking = x.filas.groupby(columna)["valor"].sum()
        ranking = ranking.sort_values(ascending=False)
        base = float(ranking.sum())
        for i, (nombre, v) in enumerate(list(ranking.items())[:c.top], 1):
            pct = f" ({fmt_pct(v / base * 100)})" if base > 0 else ""
            lineas.append(f"{i}. {nombre} {_num(c, float(v))}{pct}")
        if len(ranking) > c.top:
            lineas.append(f"(y {len(ranking) - c.top} más)")
        lineas.append(f"Total de {_PLURAL.get(c.medida, 'movimientos')}: {_num(c, base)}")
        return "\n".join(lineas + aparte)

    valor = _valor(c, x)
    if c.agregacion == "promedio_mensual":
        linea = f"{pesos(valor)} por mes ({pesos(x.total)} en {x.meses} " \
                f"{'mes' if x.meses == 1 else 'meses'} con movimientos)"
    elif c.agregacion == "cantidad":
        linea = f"{_cuantos(x.cantidad)} ({pesos(x.total)})"
    elif c.medida == "resultado":
        linea = f"{pesos(valor)}: ingresos {pesos(x.ingresos)} − gastos {pesos(x.gastos)}"
    else:
        linea = f"{pesos(valor)} · {_cuantos(x.cantidad)}"
    lineas.append(linea)
    if c.medida == "ingreso" and x.desahorro:
        lineas.append(f"de los cuales {pesos(x.desahorro)} son desahorro (venta de divisa, "
                      "retiros de inversiones)")
    if c.medida == "resultado" and valor < 0:
        lineas.append("Gastaste más de lo que entró.")
    elif c.medida != "resultado" and x.total < 0:
        lineas.append("(los reintegros superan lo gastado)")
    if c.comparar in ("periodo_anterior", "anio_anterior"):
        q = periodo_anterior(p) if c.comparar == "periodo_anterior" else mismo_periodo_anio_anterior(p)
        lineas.append(_versus(c, valor, _valor(c, cifras(df, c, q)), q.etiqueta))
    if m := _a_medias(p):
        lineas.append(m)
    return "\n".join(lineas + aparte)
