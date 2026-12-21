"""Preguntas libres (Fase E, paso 4, parte 2; ADR-0012 §8 y §9): la consulta cerrada.

Gemini se reemplaza por un traductor falso que devuelve la consulta que el test le
dice; lo que importa es lo que hace el código con eso: **las cifras coinciden con
las del Dashboard** (test de reconciliación, regla del repo), las fechas las pone el
reloj, una consulta con algo que Franco no dijo se rechaza **sin cifra**, y una
pregunta no escribe nada. Nombres inventados.
"""

from __future__ import annotations

from datetime import date, timedelta

import pytest

from core.api.gemini import Traduccion
from core.workspaces import resolve_workspace_id
from places.finanzas.core import consultas as cq
from places.finanzas.core.comandos import procesar, totales_mes
from places.finanzas.core.lenguaje import NO_PUDE_CONSULTA, PISTAS, cifra_inventada
from places.finanzas.core.metrics import (compute_kpis, filtrar_anio, gasto_por_categoria,
                                          load_categorias_full, load_transactions)
from places.finanzas.core.transactions import insert_transaction
from tests.test_conciliacion import AHORA, COMPRA, _extracto, _mandar, db  # noqa: F401
from tests.test_lenguaje_natural import TraductorFalso

UID = 1
HOY = AHORA.date()                     # miércoles 18/11/2026
PISTAS_CQ = cq.pistas_por_categoria(PISTAS)


def _c(conn, fecha, motivo, *, pasivos=0.0, ingresos=0.0, comentario=None):
    return insert_transaction(conn, fecha=fecha, motivo=motivo, pasivos=pasivos,
                              ingresos=ingresos, comentario=comentario, user_id=UID)


@pytest.fixture()
def datos(db):  # noqa: F811
    """Movimientos de octubre y noviembre de 2026 y uno viejo (marzo de 2025)."""
    for fecha, motivo, pas, ing, com in [
        (date(2025, 3, 4), "Compras", 1000, 0, None),
        (date(2026, 10, 3), "Compras", 50000, 0, "super chino"),
        (date(2026, 10, 10), "Salidas", 20000, 0, "Starbucks"),
        (date(2026, 10, 15), "Auto", 30000, 0, "nafta"),
        (date(2026, 10, 28), "Haberes SBT", 0, 900000, None),
        (date(2026, 11, 2), "Compras", 40000, 0, None),
        (date(2026, 11, 5), "Compras", 25000, 0, None),
        (date(2026, 11, 6), "Salidas", 12000, 0, "Starbucks Palermo"),
        (date(2026, 11, 7), "Auto", 18000, 0, "nafta YPF"),
        (date(2026, 11, 9), "Auto", 6000, 0, "peaje"),
        (date(2026, 11, 10), "Servicios", 15000, 0, None),
        (date(2026, 11, 12), "Inversiones", 100000, 0, None),          # inversión
        (date(2026, 11, 13), "Inversiones", 0, 50000, None),           # rescate: desahorro
        (date(2026, 11, 14), "Venta divisa", 0, 120000, None),         # desahorro
        (date(2026, 11, 15), "Compra Divisa", 200000, 0, None),
        (date(2026, 11, 16), "Haberes SBT", 0, 1000000, None),
        (date(2026, 11, 17), "Chino", 5000, 0, None),                   # sin categorizar
        (date(2026, 11, 18), "Compras", 7000, 0, "farmacia"),
    ]:
        _c(db, fecha, motivo, pasivos=pas, ingresos=ing, comentario=com)
    db.execute("UPDATE categorias SET subcategoria = 'Desahorro' WHERE motivo = 'Venta divisa'")
    return db


def _validar(crudo, mensaje, conn, *, charla="", hoy=HOY):
    wid = resolve_workspace_id(conn, UID)
    cats = cq.categorias_de(conn, wid)
    return cq.validar(crudo, mensaje=mensaje, hoy=hoy, categorias=cats, pistas=PISTAS_CQ,
                      charla=charla, primera=date(2025, 3, 4))


def _responder(conn, crudo, mensaje):
    return cq.responder(conn, _validar(crudo, mensaje, conn), user_id=UID, hoy=HOY,
                        pistas=PISTAS_CQ)


def _x(conn, crudo, mensaje):
    c = _validar(crudo, mensaje, conn)
    df, _ = cq._datos(conn, UID)
    return cq.cifras(df, c, c.periodo)


# ---------------------------------------------------------------- reconciliación

def test_el_gasto_y_el_ingreso_del_mes_son_los_del_resumen(datos):
    t = totales_mes(datos, user_id=UID, hoy=HOY)
    gasto = _x(datos, {"medida": "gasto"}, "cuánto gasté este mes")
    ingreso = _x(datos, {"medida": "ingreso"}, "cuánto cobré este mes")
    assert gasto.total == pytest.approx(t.gastos) == 123000      # sin inversión ni divisa
    assert ingreso.total == pytest.approx(t.ingresos) == 1170000  # con el desahorro adentro
    assert ingreso.desahorro == 170000


def test_el_resultado_es_el_del_dashboard(datos):
    df = load_transactions(datos, user_id=UID)
    cats = load_categorias_full(datos, user_id=UID)
    del_mes = df[(df["fecha"].dt.year == 2026) & (df["fecha"].dt.month == 11)]
    k = compute_kpis(del_mes, cats)
    x = _x(datos, {"medida": "resultado"}, "cómo me fue este mes")
    assert x.total == pytest.approx(k["ingreso_anual"] - k["gasto_anual"])
    anio = compute_kpis(filtrar_anio(df, 2026), cats)
    x = _x(datos, {"medida": "resultado", "periodo": {"tipo": "anio_actual"}},
           "el resultado de este año")
    assert x.total == pytest.approx(anio["ingreso_anual"] - anio["gasto_anual"])


def test_la_inversion_es_la_del_dashboard(datos):
    df = load_transactions(datos, user_id=UID)
    del_mes = df[df["fecha"].dt.month == 11]
    k = compute_kpis(del_mes, load_categorias_full(datos, user_id=UID))
    x = _x(datos, {"medida": "inversion"}, "cuánto invertí este mes")
    assert x.total == pytest.approx(k["inversion_anual"]) == 300000


def test_el_desglose_por_categoria_es_el_del_grafico(datos):
    df = load_transactions(datos, user_id=UID)
    cats = load_categorias_full(datos, user_id=UID)
    grafico = gasto_por_categoria(df, cats, anio=2026, mes=11, incluir_inversion=False)
    grafico = grafico[grafico["grupo"].isin(["Gasto Fijo", "Gasto Variable"])]
    x = _x(datos, {"medida": "gasto", "desglose": {"por": "categoria"}}, "en qué gasto más")
    nuestro = x.filas.groupby("motivo")["valor"].sum().to_dict()
    assert nuestro == pytest.approx(dict(zip(grafico["motivo"], grafico["gasto"])))


def test_comparar_el_mes_en_curso_es_contra_los_mismos_dias(datos):
    c = _validar({"medida": "gasto", "comparar": {"con": "periodo_anterior"}},
                 "gasté más este mes que el pasado", datos)
    q = cq.periodo_anterior(c.periodo)
    assert (q.desde, q.hasta) == (date(2026, 10, 1), date(2026, 10, 18))
    df, _ = cq._datos(datos, UID)
    t = totales_mes(datos, user_id=UID, hoy=date(2026, 10, 1), hasta_dia=18)
    assert cq.cifras(df, c, q).total == pytest.approx(t.gastos) == 100000


# ---------------------------------------------------------------- períodos

@pytest.mark.parametrize("crudo,hoy,desde,hasta,completo", [
    ({"tipo": "mes_actual"}, date(2026, 12, 18), date(2026, 12, 1), date(2026, 12, 18), False),
    ({"tipo": "mes_anterior"}, date(2027, 1, 10), date(2026, 12, 1), date(2026, 12, 31), True),
    ({"tipo": "mes", "mes": 10}, date(2026, 12, 18), date(2026, 10, 1), date(2026, 10, 31), True),
    ({"tipo": "mes", "mes": 12}, date(2027, 1, 10), date(2026, 12, 1), date(2026, 12, 31), True),
    ({"tipo": "mes", "mes": 1}, date(2027, 1, 10), date(2027, 1, 1), date(2027, 1, 10), False),
    ({"tipo": "mes", "mes": 2, "anio": 2024}, date(2026, 12, 18), date(2024, 2, 1),
     date(2024, 2, 29), True),
    ({"tipo": "semana_actual"}, date(2026, 12, 17), date(2026, 12, 14), date(2026, 12, 17), False),
    ({"tipo": "semana_pasada"}, date(2026, 12, 17), date(2026, 12, 7), date(2026, 12, 13), True),
    ({"tipo": "ayer"}, date(2027, 1, 1), date(2026, 12, 31), date(2026, 12, 31), True),
    ({"tipo": "anio", "anio": 2025}, date(2026, 12, 18), date(2025, 1, 1), date(2025, 12, 31), True),
    ({"tipo": "anio_actual"}, date(2026, 12, 18), date(2026, 1, 1), date(2026, 12, 18), False),
    ({"tipo": "ultimos_dias", "dias": 30}, date(2026, 12, 18), date(2026, 11, 19),
     date(2026, 12, 18), True),
    ({"tipo": "rango", "desde": "2026-11-01", "hasta": "2026-11-15"}, date(2026, 12, 18),
     date(2026, 11, 1), date(2026, 11, 15), True),
    (None, date(2026, 12, 18), date(2026, 12, 1), date(2026, 12, 18), False),
])
def test_resolver_periodo(crudo, hoy, desde, hasta, completo):
    p = cq.resolver_periodo(crudo, hoy)
    assert (p.desde, p.hasta, p.completo) == (desde, hasta, completo)


def test_sin_periodo_es_el_mes_en_curso_y_lo_dice():
    p = cq.resolver_periodo(None, date(2026, 12, 18))
    assert not p.dicho and "porque no dijiste cuándo" in p.etiqueta


@pytest.mark.parametrize("crudo", [
    {"tipo": "anio", "anio": 2027}, {"tipo": "mes", "mes": 13}, {"tipo": "ultimos_dias", "dias": 0},
    {"tipo": "ultimos_dias", "dias": 4000}, {"tipo": "rango", "desde": "2010-01-01", "hasta": "2026-01-01"},
    {"tipo": "rango", "desde": "2026-11-15", "hasta": "2026-11-01"}, {"tipo": "la_semana_que_viene"},
])
def test_periodos_que_no_sirven(crudo):
    with pytest.raises(cq.ConsultaInvalida):
        cq.resolver_periodo(crudo, date(2026, 12, 18))


@pytest.mark.parametrize("hoy,desde,hasta", [
    (date(2026, 3, 31), date(2026, 2, 1), date(2026, 2, 28)),      # marzo a medias → febrero
    (date(2026, 1, 15), date(2025, 12, 1), date(2025, 12, 15)),    # enero → diciembre pasado
])
def test_el_anterior_del_mes_en_curso(hoy, desde, hasta):
    q = cq.periodo_anterior(cq.resolver_periodo({"tipo": "mes_actual"}, hoy))
    assert (q.desde, q.hasta) == (desde, hasta)


def test_el_anterior_de_un_mes_entero_es_el_mes_entero():
    q = cq.periodo_anterior(cq.resolver_periodo({"tipo": "mes", "mes": 3}, date(2026, 12, 18)))
    assert (q.desde, q.hasta, q.etiqueta) == (date(2026, 2, 1), date(2026, 2, 28), "febrero 2026")


def test_el_mismo_periodo_del_anio_anterior_con_bisiesto():
    p = cq.resolver_periodo({"tipo": "rango", "desde": "2024-02-01", "hasta": "2024-02-29"},
                            date(2026, 12, 18))
    q = cq.mismo_periodo_anio_anterior(p)
    assert (q.desde, q.hasta) == (date(2023, 2, 1), date(2023, 2, 28))


# ---------------------------------------------------------------- validar

@pytest.mark.parametrize("crudo,mensaje,dice", [
    ({"medida": "deuda"}, "cuánto debo", "qué querés medir"),
    ({"medida": "gasto", "agregacion": "mediana"}, "la mediana", "No sé calcular"),
    ({"medida": "gasto", "ejecutar": "borrar"}, "cuánto gasté", "campos que no conozco"),
    ({"medida": "gasto", "filtro": {"categorias": ["Compra"]}}, "cuánto en compra", "¿Quisiste decir *Compras*?"),
    ({"medida": "gasto", "filtro": {"categorias": ["Gimnasio"]}}, "cuánto en el gimnasio", "No tengo una categoría *Gimnasio*"),
    ({"medida": "gasto", "filtro": {"categorias": ["Compras"]}}, "cuánto gasté en comida", "No sé si con eso te referís a *Compras*"),
    ({"medida": "gasto", "filtro": {"texto": "mcdonalds"}}, "cuánto gasté en comida rápida", "no lo dijiste así"),
    ({"medida": "gasto", "filtro": {"grupo": "Gasto Fijo"}}, "cuánto gasté", "gastos fijos"),
    ({"medida": "gasto", "filtro": {"categorias": ["Haberes SBT"]}}, "cuánto gasté en haberes sbt", "es Ingreso"),
    ({"medida": "resultado", "filtro": {"categorias": ["Compras"]}}, "resultado de compras", "no lo puedo filtrar"),
    ({"medida": "gasto", "periodo": {"tipo": "anio_actual"}}, "cuánto gasté la semana pasada", "de qué período"),
    ({"medida": "gasto", "periodo": {"tipo": "mes", "mes": 9}}, "cuánto gasté en octubre", "de qué período"),
    ({"medida": "gasto", "periodo": {"tipo": "rango", "desde": "2026-11-02", "hasta": "2026-11-16"}},
     "cuánto gasté del 1 al 15 de noviembre", "no las dijiste así"),
    ({"medida": "gasto", "desglose": {"por": "categoria", "top": 16}}, "top 16", "de 1 a 15"),
    ({"medida": "gasto", "comparar": {"con": "otra_categoria"}}, "comparalo", "decime cuáles"),
    ({"medida": "gasto", "periodo": {"tipo": "todo"}, "comparar": {"con": "periodo_anterior"}},
     "desde siempre contra antes", "no tiene período anterior"),
])
def test_lo_que_no_se_contesta_se_dice_sin_cifras(db, crudo, mensaje, dice):  # noqa: F811
    with pytest.raises(cq.ConsultaInvalida, match=None) as e:
        _validar(crudo, mensaje, db)
    assert dice in str(e.value)
    assert "$" not in str(e.value)


@pytest.mark.parametrize("periodo", [{"tipo": "anio_actual"}, {"tipo": "todo"},
                                     {"tipo": "mes_anterior"}, {"tipo": "ultimos_dias", "dias": 30}])
def test_sin_periodo_dicho_el_de_gemini_no_cuenta(db, periodo):  # noqa: F811
    """«¿cuánto gasté en súper?» llegó de Gemini con un período: Franco no dijo cuándo,
    así que va el mes en curso, aclarado (decisión 1), en vez de preguntar (paso4b, 21/12)."""
    for mensaje, crudo in (("cuánto gasté en súper", {"filtro": {"categorias": ["Compras"]}}),
                           ("cuánto gasté en starbucks", {"filtro": {"texto": "starbucks"}})):
        c = _validar({"medida": "gasto", "periodo": periodo, **crudo}, mensaje, db)
        assert not c.periodo.dicho
        assert (c.periodo.desde, c.periodo.hasta) == (HOY.replace(day=1), HOY)


@pytest.mark.parametrize("crudo,mensaje", [
    ({"medida": "gasto"}, "cuánto gasté en comida"),                    # Fly v71, 21/12
    ({"medida": "gasto", "periodo": {"tipo": "mes_actual"}}, "cuánto gasté en el gimnasio este mes"),
    ({"medida": "gasto", "filtro": {"categorias": ["Salidas"]}}, "cuánto gasté en salidas y en comida"),
])
def test_lo_nombrado_que_la_consulta_no_usa_se_repregunta(db, crudo, mensaje):  # noqa: F811
    with pytest.raises(cq.ConsultaInvalida) as e:
        _validar(crudo, mensaje, db)
    assert "No sé qué es" in str(e.value) and "$" not in str(e.value)


@pytest.mark.parametrize("crudo,mensaje", [
    ({"medida": "gasto", "periodo": {"tipo": "mes", "mes": 10}}, "cuánto gasté en octubre"),
    ({"medida": "inversion", "periodo": {"tipo": "anio", "anio": 2026}}, "cuánto invertí en 2026"),
    ({"medida": "gasto", "desglose": {"por": "categoria"}}, "en qué gasto más"),
    ({"medida": "gasto", "filtro": {"grupo": "Gasto Fijo"}}, "cuánto gasté en gastos fijos este mes"),
    ({"medida": "gasto", "filtro": {"texto": "gimnasio"}}, "cuánto gasté en el gimnasio"),
    ({"medida": "gasto", "filtro": {"categorias": ["Compras"]}}, "cuánto gasté en el súper este mes"),
    ({"medida": "gasto", "filtro": {"categorias": ["Salidas"]},
      "comparar": {"con": "otra_categoria", "categorias": ["Compras"]}},
     "gasté más en salidas o en compras este mes"),
])
def test_lo_nombrado_que_la_consulta_usa_pasa(db, crudo, mensaje):  # noqa: F811
    _validar(crudo, mensaje, db)


def test_lo_que_dijo_franco_valida(db):  # noqa: F811
    c = _validar({"medida": "gasto", "filtro": {"categorias": ["Compras"]}}, "cuánto gasté en súper", db)
    assert c.categorias == ("Compras",) and not c.periodo.dicho
    c = _validar({"medida": "gasto", "agregacion": "cantidad", "filtro": {"categorias": ["Auto"]}},
                 "cuántas veces cargué nafta este mes", db)
    assert c.categorias == ("Auto",) and c.agregacion == "cantidad"
    c = _validar({"medida": "gasto", "periodo": {"tipo": "rango", "desde": "2026-11-01",
                                                 "hasta": "2026-11-15"}},
                 "cuánto gasté del 1 al 15 de noviembre", db)
    assert (c.periodo.desde, c.periodo.hasta) == (date(2026, 11, 1), date(2026, 11, 15))
    c = _validar({"medida": "gasto", "filtro": {"grupo": "Gasto Fijo"}}, "mis gastos fijos", db)
    assert c.grupo == "Gasto Fijo"
    c = _validar({"medida": "gasto", "filtro": {"texto": "Starbucks"}}, "cuánto gasté en starbucks", db)
    assert c.texto == "starbucks"


def test_la_charla_sirve_para_seguir_la_pregunta(db):  # noqa: F811
    charla = "cuánto gasté en súper en octubre\n📊 Gasto en Compras · octubre 2026"
    crudo = {"medida": "gasto", "filtro": {"categorias": ["Compras"]},
             "periodo": {"tipo": "mes", "mes": 11}}
    with pytest.raises(cq.ConsultaInvalida):
        _validar(crudo, "¿y en noviembre?", db)
    assert _validar(crudo, "¿y en noviembre?", db, charla=charla).categorias == ("Compras",)


# -- Fly, 18/12/2026, primera corrida de --paso4b: lo que Gemini no arma bien y arregla el código.

def test_la_palabra_de_la_categoria_no_es_un_texto_a_buscar(db):  # noqa: F811
    """«¿cuánto gasté en súper?» → texto «super» («Gasto con «super» en el comentario»)."""
    c = _validar({"medida": "gasto", "filtro": {"texto": "super"}}, "¿cuánto gasté en súper?", db)
    assert (c.categorias, c.texto) == (("Compras",), None)
    c = _validar({"medida": "gasto", "filtro": {"categorias": ["Auto"], "texto": "nafta"}},
                 "¿cuánto gasté en nafta este mes?", db)
    assert (c.categorias, c.texto) == (("Auto",), None)
    c = _validar({"medida": "gasto", "filtro": {"texto": "gimnasio"}}, "¿cuánto gasté en el gimnasio?", db)
    assert (c.categorias, c.texto) == ((), "gimnasio")           # esa sí es una búsqueda


def test_en_que_gasto_mas_es_un_ranking_y_no_el_mas_grande(db):  # noqa: F811
    c = _validar({"medida": "gasto", "agregacion": "mayor"}, "¿en qué gasto más?", db)
    assert (c.agregacion, c.desglose) == ("total", "categoria")
    # Segunda corrida: «mayor» con el desglose ya puesto (el desglose se perdía).
    c = _validar({"medida": "gasto", "agregacion": "mayor", "desglose": {"por": "categoria"}},
                 "¿en qué gasto más?", db)
    assert (c.agregacion, c.desglose) == ("total", "categoria")
    with pytest.raises(cq.ConsultaInvalida, match="más grande"):
        _validar({"medida": "gasto", "agregacion": "mayor"}, "¿cuánto gasté?", db)
    assert _validar({"medida": "gasto", "agregacion": "mayor"}, "el mayor gasto de la semana",
                    db).agregacion == "mayor"


def test_top_n_es_un_ranking_de_n(db):  # noqa: F811
    c = _validar({"medida": "gasto", "periodo": {"tipo": "mes_anterior"}},
                 "top 3 de gastos del mes pasado", db)
    assert (c.desglose, c.top) == ("categoria", 3)
    c = _validar({"medida": "gasto", "desglose": {"por": "categoria", "top": 5}}, "top 3 del mes", db)
    assert c.top == 3


def test_salidas_o_compras_en_una_lista_se_parten(db):  # noqa: F811
    c = _validar({"medida": "gasto", "filtro": {"categorias": ["Salidas", "Compras"]},
                  "comparar": {"con": "otra_categoria"}},
                 "¿gasté más en salidas o en compras este mes?", db)
    assert (c.categorias, c.comparar_categorias) == (("Salidas",), ("Compras",))


def test_comparar_y_desglosar_juntos_se_avisa(db):  # noqa: F811
    c = _validar({"medida": "gasto", "comparar": {"con": "periodo_anterior"},
                  "desglose": {"por": "categoria"}}, "este mes contra el pasado por categoría", db)
    assert c.comparar == "periodo_anterior" and c.desglose is None and c.avisos


# ---------------------------------------------------------------- respuestas

def test_la_respuesta_dice_como_lo_entendio(datos):
    r = _responder(datos, {"medida": "gasto", "filtro": {"categorias": ["Compras"]},
                           "periodo": {"tipo": "mes_actual"}}, "cuánto gasté en súper este mes")
    lineas = r.splitlines()
    assert lineas[0] == "📊 Gasto en Compras · este mes (01/11 al 18/11/2026)"
    assert lineas[1] == "$72.000 · 3 movimientos"
    assert "el mes sigue: 18 de 30 días" in r


def test_sin_periodo_lo_aclara(datos):
    r = _responder(datos, {"medida": "gasto", "filtro": {"categorias": ["Compras"]}},
                   "cuánto gasté en súper")
    assert "este mes, porque no dijiste cuándo" in r.splitlines()[0]


def test_el_ingreso_muestra_el_desahorro_aparte(datos):
    r = _responder(datos, {"medida": "ingreso"}, "cuánto cobré este mes")
    assert "$1.170.000" in r and "de los cuales $170.000 son desahorro" in r


def test_lo_sin_categorizar_va_aparte_y_con_una_propuesta(datos):
    r = _responder(datos, {"medida": "gasto"}, "cuánto gasté este mes")
    assert "$123.000" in r                                        # el Chino no está sumado
    assert "Aparte, sin sumar: $5.000 sin categorizar (Chino $5.000)" in r
    assert "«Chino» → Compras" in r                               # por las PISTAS


def test_sugerir_categoria():
    assert cq.sugerir_categoria("Chino", ["Compras", "Auto"], PISTAS_CQ) == "Compras"
    assert cq.sugerir_categoria("Compra", ["Compras", "Auto"], PISTAS_CQ) == "Compras"
    assert cq.sugerir_categoria("Peaje ruta 2", ["Compras", "Auto"], PISTAS_CQ) == "Auto"
    assert cq.sugerir_categoria("Regalo", ["Compras", "Auto"], PISTAS_CQ) is None


def test_comparar_contra_el_mes_pasado(datos):
    r = _responder(datos, {"medida": "gasto", "comparar": {"con": "periodo_anterior"}},
                   "gasté más este mes que el pasado")
    assert "vs. 01/10 al 18/10/2026: $100.000 — más (+23,0%, +$23.000)" in r


def test_sin_base_de_comparacion(datos):
    r = _responder(datos, {"medida": "gasto", "filtro": {"categorias": ["Servicios"]},
                           "comparar": {"con": "periodo_anterior"}}, "servicios este mes contra el pasado")
    assert "sin base de comparación" in r and "%" not in r.splitlines()[-2]


def test_otra_categoria(datos):
    r = _responder(datos, {"medida": "gasto", "filtro": {"categorias": ["Salidas"]},
                           "comparar": {"con": "otra_categoria", "categorias": ["Compras"]}},
                   "gasté más en salidas o en compras este mes")
    assert r.splitlines()[1] == "Salidas $12.000 · Compras $72.000"
    assert r.splitlines()[2] == "Compras: $60.000 más que Salidas (+500,0%)."


def test_ranking(datos):
    r = _responder(datos, {"medida": "gasto", "desglose": {"por": "categoria", "top": 2}},
                   "top 2 de gastos del mes")
    lineas = r.splitlines()
    assert lineas[0].endswith("· top 2")
    assert lineas[1] == "1. Compras $72.000 (58,5%)" and lineas[2] == "2. Auto $24.000 (19,5%)"
    assert "(y 2 más)" in r and "Total de gastos: $123.000" in r


def test_por_mes_y_promedio(datos):
    r = _responder(datos, {"medida": "gasto", "desglose": {"por": "mes"},
                           "periodo": {"tipo": "anio_actual"}}, "evolución por mes este año")
    assert "10/2026 $100.000" in r and "11/2026 $123.000" in r
    r = _responder(datos, {"medida": "gasto", "agregacion": "promedio_mensual",
                           "periodo": {"tipo": "anio_actual"}}, "promedio mensual este año")
    assert "$111.500 por mes ($223.000 en 2 meses con movimientos)" in r


def test_el_mayor_y_la_cantidad(datos):
    r = _responder(datos, {"medida": "gasto", "agregacion": "mayor"}, "el mayor gasto del mes")
    assert r.splitlines()[1] == "$40.000 el 02/11/2026 en Compras"
    r = _responder(datos, {"medida": "gasto", "agregacion": "cantidad", "filtro": {"categorias": ["Auto"]}},
                   "cuántas veces nafta este mes")
    assert r.splitlines()[1] == "2 movimientos ($24.000)"


def test_el_texto_busca_en_el_comentario(datos):
    r = _responder(datos, {"medida": "gasto", "filtro": {"texto": "starbucks"},
                           "periodo": {"tipo": "todo"}}, "cuánto gasté en starbucks desde siempre")
    assert "$32.000 · 2 movimientos" in r


def test_sin_datos_no_dice_cero(datos):
    r = _responder(datos, {"medida": "gasto", "periodo": {"tipo": "anio", "anio": 2019}},
                   "cuánto gasté en 2019")
    assert "No hay movimientos en 2019 (lo más viejo que tengo es del 04/03/2025)" in r
    assert "$0" not in r
    r = _responder(datos, {"medida": "gasto", "filtro": {"categorias": ["Salidas"]},
                           "periodo": {"tipo": "ayer"}}, "cuánto gasté en salidas ayer")
    assert "No hay gastos en Salidas ayer (17/11/2026)." in r and "El último de Salidas fue el 06/11/2026" in r


def test_el_resultado_muestra_la_cuenta(datos):
    r = _responder(datos, {"medida": "resultado", "periodo": {"tipo": "mes", "mes": 10}},
                   "el resultado de octubre")
    assert "$800.000: ingresos $900.000 − gastos $100.000" in r
    assert "Gastaste más" not in r
    _c(datos, date(2026, 10, 20), "Salidas", pasivos=1000000)
    r = _responder(datos, {"medida": "resultado", "periodo": {"tipo": "mes", "mes": 10}},
                   "el resultado de octubre")
    assert "-$200.000" in r and "Gastaste más de lo que entró." in r


# ---------------------------------------------------------------- de punta a punta

def _consulta(crudo):
    return TraductorFalso(Traduccion("consulta", consulta=crudo))


def test_una_pregunta_se_contesta_sin_si_y_no_escribe_nada(datos):
    antes = datos.total_changes
    r = procesar(datos, "¿cuánto gasté en súper este mes?", user_id=UID, ahora=AHORA,
                 traductor=_consulta({"medida": "gasto", "filtro": {"categorias": ["Compras"]},
                                      "periodo": {"tipo": "mes_actual"}}))
    assert r.resultado == "consulta" and r.consulta is not None
    assert r.texto.startswith("🤖 📊 Gasto en Compras · este mes") and "$72.000" in r.texto
    assert datos.total_changes == antes                          # ni pendiente ni nada
    assert procesar(datos, "sí", user_id=UID, ahora=AHORA).texto == \
        "No tengo nada pendiente de confirmar."


def test_una_consulta_rechazada_no_trae_cifras(datos):
    r = procesar(datos, "¿cuánto gasté en comida?", user_id=UID, ahora=AHORA,
                 traductor=_consulta({"medida": "gasto", "filtro": {"categorias": ["Compras"]}}))
    assert r.consulta is None and "Compras" in r.texto and "$" not in r.texto


def test_una_consulta_vacia_no_rompe(datos):
    r = procesar(datos, "¿cuánto gasté?", user_id=UID, ahora=AHORA, traductor=_consulta(None))
    assert r.resultado == "consulta" and r.consulta is None and "No pude armar" in r.texto


def test_una_pregunta_no_toca_la_propuesta_abierta(db):  # noqa: F811
    from places.finanzas.core import lotes

    _mandar(db, _extracto([("20/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -41200)]))
    wid = resolve_workspace_id(db, UID)
    antes = lotes.vigente(db, workspace_id=wid, ahora=AHORA)
    assert antes is not None
    r = procesar(db, "¿cuánto gasté este mes?", user_id=UID, ahora=AHORA,
                 traductor=_consulta({"medida": "gasto", "periodo": {"tipo": "mes_actual"}}))
    assert r.consulta is not None
    despues = lotes.vigente(db, workspace_id=wid, ahora=AHORA)
    assert despues is not None and despues.propuesta == antes.propuesta


def test_en_modo_gemini_sigue_la_charla(datos):
    procesar(datos, "hola gemini", user_id=UID, ahora=AHORA, traductor=_consulta(None))
    procesar(datos, "cuánto gasté en súper en octubre", user_id=UID, ahora=AHORA,
             traductor=_consulta({"medida": "gasto", "filtro": {"categorias": ["Compras"]},
                                  "periodo": {"tipo": "mes", "mes": 10}}))
    t = _consulta({"medida": "gasto", "filtro": {"categorias": ["Compras"]},
                   "periodo": {"tipo": "mes", "mes": 11}})
    r = procesar(datos, "¿y en noviembre?", user_id=UID, ahora=AHORA + timedelta(minutes=1),
                 traductor=t)
    assert r.consulta is not None and r.texto.splitlines()[0].startswith("🤖 📊 Gasto en Compras")
    # Decisión 4: la respuesta anterior, con su cifra, viajó como memoria de la charla.
    assert "$50.000" in t.pedidos[0][1]


# ---------------------------------------------------------------- cifras en textos de Gemini

def test_un_texto_de_gemini_con_una_cifra_inventada_se_tapa(datos):
    t = TraductorFalso(Traduccion("respuesta", texto="Este mes gastaste $45.000 en súper."))
    r = procesar(datos, "¿cuánto gasté en súper?", user_id=UID, ahora=AHORA, traductor=t)
    assert r.texto == NO_PUDE_CONSULTA


def test_una_cifra_del_contexto_si_vale():
    ctx = "PROPUESTA ABIERTA\n2. 21/10 TRANSFERENCIA DE TERCEROS · AMIGO $10.000 → Otros ingresos"
    assert not cifra_inventada("El 2 es una transferencia de $10.000 de AMIGO.", ctx)
    assert not cifra_inventada("El 25 de diciembre de 2026 cae viernes.", ctx)
    assert cifra_inventada("En total son $10.500.", ctx)
    assert cifra_inventada("Gastaste 20 lucas.", ctx)
