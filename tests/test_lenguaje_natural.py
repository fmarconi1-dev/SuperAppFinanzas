"""Lenguaje natural (Fase E, paso 1, ADR-0012): Gemini traduce, el código decide.

Gemini se reemplaza por un traductor falso que devuelve lo que el test le
dice; lo que importa es lo que hace el Secretario con eso: **nada se escribe
sin el *sí* de Franco**, una traducción que el parser no entiende se descarta,
y si Gemini no contesta se dice. El cliente real se prueba contra el Gemini de
mentira de `test_fotos.py`. Nombres inventados.
"""

from __future__ import annotations

import json
from datetime import date, timedelta

import pytest

from core.api.gemini import ClienteGemini, GeminiNoDisponible, Traduccion
from places.finanzas.core.comandos import procesar
from places.finanzas.core.lenguaje import clasificar
from tests.test_conciliacion import (  # noqa: F401
    AHORA, COMPRA, _cargar, _extracto, _mandar, _q, _txns, db)
from tests.test_fotos import gemini_falso  # noqa: F401 — el fixture del Gemini de mentira

UID = 1
HOY = AHORA.date()


class TraductorFalso:
    def __init__(self, traduccion=None, error=None):
        self.traduccion, self.error, self.pedidos = traduccion, error, []

    def traducir(self, mensaje, contexto):
        self.pedidos.append((mensaje, contexto))
        if self.error:
            raise GeminiNoDisponible(self.error)
        return self.traduccion


def _orden(orden):
    return TraductorFalso(Traduccion("orden", orden=orden))


def _p(db, texto, traductor=None, cuando=AHORA):
    return procesar(db, texto, user_id=UID, ahora=cuando, traductor=traductor)


# ---------------------------------------------------------------- gastos

def test_sin_traductor_todo_sigue_igual(db):
    r = _p(db, "ayer gasté 5 lucas en el chino")
    assert r.resultado == "rechazado" and "No encontré monto y categoría" in r.texto


def test_lo_que_el_parser_entiende_no_llama_a_gemini(db):
    t = _orden("no debería usarse")
    assert _p(db, "5000, compras", t).resultado == "cargado"
    assert t.pedidos == []


def test_una_traduccion_no_carga_nada_hasta_el_si(db):
    t = _orden("ayer 5000, compras")
    r = _p(db, "ayer gasté 5 lucas en el chino", t)
    assert r.resultado == "pendiente"
    assert "Entendí:\nayer 5000, compras" in r.texto and "*sí*" in r.texto
    assert _txns(db) == []
    r = _p(db, "sí")
    assert r.resultado == "cargado" and r.transaccion_id
    assert [(x["fecha"], x["motivo"], x["pasivos"]) for x in _txns(db)] == [
        ((HOY - timedelta(days=1)).isoformat(), "Compras", 5000.0)]


def test_con_un_no_no_se_hace_nada(db):
    _p(db, "ayer gasté 5 lucas en el chino", _orden("ayer 5000, compras"))
    r = _p(db, "no")
    assert r.resultado == "rechazado" and "no hice nada" in r.texto
    assert _txns(db) == []


def test_la_traduccion_vence_como_cualquier_pregunta(db):
    _p(db, "ayer gasté 5 lucas en el chino", _orden("ayer 5000, compras"))
    r = _p(db, "sí", cuando=AHORA + timedelta(minutes=11))
    assert r.resultado == "rechazado" and _txns(db) == []


def test_una_categoria_nueva_le_pregunta_a_gemini(db):
    """«5000 en el chino»: el parser leía la categoría «En el chino»."""
    t = _orden("5000, compras")
    r = _p(db, "5000 en el chino", t)
    assert t.pedidos and "Entendí:\n5000, compras" in r.texto
    assert _p(db, "sí").resultado == "cargado"
    assert [x["motivo"] for x in _txns(db)] == ["Compras"]


def test_si_gemini_no_ayuda_con_la_categoria_queda_la_pregunta_de_siempre(db):
    r = _p(db, "5000 chino", _orden("5000, chino"))
    assert "La categoría *Chino* no existe" in r.texto
    assert _p(db, "sí").resultado == "cargado"
    assert [x["motivo"] for x in _txns(db)] == ["Chino"]


@pytest.mark.parametrize("mensaje,orden,se_ofrece", [
    # Tercera corrida en Fly, 4/11: Gemini puso la compra de dólares como ingreso.
    ("compré dólares por 1.200.000", "+1200000, compra divisa", False),
    ("compré dólares por 1.200.000", "1200000, compra divisa", True),
    ("cobré 300 lucas de sbt", "300000, haberes sbt", False),       # un sueldo no es gasto
    ("cobré 300 lucas de sbt", "+300000, haberes sbt", True),
    ("rescaté 50 lucas de inversiones", "+50000, inversiones", True),  # va en los dos sentidos
    ("gasté 5 lucas en algo nuevo", "+5000, algo nuevo", True),    # categoría nueva: se pregunta
])
def test_el_signo_tiene_que_coincidir_con_la_categoria(db, mensaje, orden, se_ofrece):
    r = _p(db, mensaje, _orden(orden))
    assert ("Entendí" in r.texto) == se_ofrece
    if not se_ofrece:
        assert _p(db, "sí").texto == "No tengo nada pendiente de confirmar."


def test_una_correccion_a_una_categoria_de_ingresos_no_es_un_gasto(db):
    """Cuarta corrida en Fly, 4/11: «5 Haberes UCEMA, 6 …» se leía como un gasto de $5
    en una categoría de ingresos, y el control del signo la descartaba."""
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -41200),
                           ("21/10/2026", "TRANSFERENCIA DE TERCEROS\nUNIVERSIDAD INVENTADA\n1\nV",
                            404625)]))
    r = _p(db, "lo de la universidad es haberes sbt", _orden("2 Haberes SBT"))
    assert "Entendí:\n2 Haberes SBT\n" in r.texto


def test_varios_renglones_traducidos_pasan_por_la_propuesta(db):
    _p(db, "gasté 5 lucas en el chino y 20k de nafta", _orden("5000, compras\n20000, auto"))
    r = _p(db, "sí")
    assert r.resultado == "pendiente" and "Te cargo 2" in r.texto      # la propuesta de siempre
    assert _txns(db) == []


# ---------------------------------------------------------------- lo que no se acepta

def test_una_traduccion_que_el_parser_no_entiende_se_descarta(db):
    r = _p(db, "comprame acciones de YPF", _orden("comprar YPF"))
    assert r.resultado == "rechazado" and "No encontré monto y categoría" in r.texto
    assert _p(db, "sí").texto == "No tengo nada pendiente de confirmar."


def test_si_gemini_no_contesta_se_dice(db):
    r = _p(db, "ayer gasté 5 lucas", TraductorFalso(error="Gemini respondió 429"))
    assert "No encontré monto y categoría" in r.texto and "429" in r.texto


def test_no_entiendo_devuelve_la_respuesta_de_siempre(db):
    r = _p(db, "hola qué tal", TraductorFalso(Traduccion("no_entiendo")))
    assert r.resultado == "rechazado" and "No encontré monto y categoría" in r.texto


def test_una_pregunta_de_gemini_llega_a_franco(db):
    t = TraductorFalso(Traduccion("pregunta", texto="¿Cuánto gastaste en el chino?"))
    r = _p(db, "fui al chino", t)
    assert r.texto == "🤖 ¿Cuánto gastaste en el chino?" and _txns(db) == []


def test_una_pregunta_reemplaza_al_creo_la_categoria(db):
    t = TraductorFalso(Traduccion("pregunta", texto="¿En qué categoría va?"))
    _p(db, "5000 en el chino", t)
    assert _p(db, "sí").texto == "No tengo nada pendiente de confirmar."
    assert _txns(db) == []


# ---------------------------------------------------------------- consultas y órdenes delicadas

def test_una_consulta_corre_sin_pedir_el_si(db):
    r = _p(db, "cuánto llevo gastado este mes?", _orden("resumen"))
    assert r.resultado == "consulta" and r.texto.startswith("🤖 Entendí: *resumen*")


def test_deshacer_traducido_pide_confirmacion(db):
    r = _p(db, "borrá lo último que cargué", _orden("deshacer"))
    assert r.resultado == "pendiente" and "Entendí:\ndeshacer" in r.texto
    # Con el sí corre el `deshacer` de siempre (acá no hay mensajes de WhatsApp que deshacer).
    assert "No hay nada cargado por WhatsApp" in _p(db, "sí").texto


# ---------------------------------------------------------------- la conciliación

def _con_extracto(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -41200),
                           ("21/10/2026", COMPRA.format("KIOSCO INVENTADO"), -1500)]))


def test_gemini_ve_la_propuesta_abierta_y_las_categorias(db):
    _con_extracto(db)
    t = _orden("1 compras")
    _p(db, "la ferretería ponela en compras", t)
    _, contexto = t.pedidos[0]
    assert "PROPUESTA ABIERTA" in contexto and "FERRETERIA INVENTADA" in contexto
    assert "Compras" in contexto and "Salidas" in contexto
    assert "Hoy: miércoles 18/11/2026" in contexto


def test_un_ok_traducido_no_aplica_la_conciliacion_sin_el_si(db):
    _con_extracto(db)
    r = _p(db, "la ferretería es compras, el kiosco salidas y dale", _orden("1 compras, 2 salidas, ok"))
    assert r.resultado == "pendiente" and _txns(db) == []
    r = _p(db, "sí")
    assert r.resultado == "lote"
    assert sorted(x["motivo"] for x in _txns(db)) == ["Compras", "Salidas"]


def test_un_ok_que_franco_no_dijo_se_saca(db):
    """Prueba en Fly del 4/11: «el del mecánico ponelo en auto» → «4 auto, ok». Con el
    sí se aplicaba la conciliación entera; corregir un renglón no es aceptar."""
    _con_extracto(db)
    r = _p(db, "la ferretería es compras", _orden("1 compras, ok"))
    assert "Entendí:\n1 compras\n" in r.texto
    r = _p(db, "sí")
    assert r.resultado == "pendiente" and _txns(db) == []     # corrigió y sigue abierta
    assert "FERRETERIA INVENTADA $41.200 → Compras" in r.texto


def test_un_ok_solo_sin_aceptar_no_es_nada(db):
    _con_extracto(db)
    r = _p(db, "mirá la ferretería", _orden("ok"))
    assert "Entendí" not in r.texto
    assert _p(db, "sí").texto.startswith("Me falta la categoría")      # el sí es para la propuesta


def test_no_se_corrigen_renglones_que_franco_no_nombro(db):
    """Segunda corrida en Fly, 4/11: «el profe es salidas, el mecánico auto y el resto
    como dijiste, dale» → Gemini les inventó categoría a los renglones que no nombró."""
    _con_extracto(db)
    r = _p(db, "la ferretería es compras y el resto como dijiste, dale",
           _orden("1 compras, 2 salidas, ok"))
    assert "Entendí:\n1 compras, ok\n" in r.texto


def test_si_no_nombro_ninguno_no_queda_orden(db):
    _con_extracto(db)
    r = _p(db, "poné todo en salidas", _orden("1 salidas, 2 salidas"))
    assert "Entendí" not in r.texto


PROPUESTA_FLY = """*Faltan* (te propongo):
1. 21/10 Transferencia De Terceros · AMIGO INVENTADO +$10.000 → ¿categoría?
2. 22/10 Interes Capitalizado +$3,47 → Otros ingresos
3. 26/10 Transferencia A Terceros · PROFE INVENTADO $23.800 → ¿categoría?
4. 28/10 Transferencia A Terceros · MECANICO INVENTADO $81.070 → ¿categoría?
5. 28/10 Transferencias Cash Sueldos · UNIVERSIDAD INVENTADA +$404.625 → ¿categoría?
6. 30/10 Transferencia De Terceros · FUNDACION INVENTADA +$2.410.000 → ¿categoría?
7. 30/10 Dep.Efvo.Autoservicio Ticket: +$1.350.000 → Haberes SBT
8. 31/10 Compra Debito · FERRETERIA INVENTADA $41.200 → ¿categoría?
"""
CATEGORIAS_FRANCO = ["Auto", "Compras", "Haberes Fundación", "Haberes SBT", "Haberes UCEMA",
                     "Impuestos", "Otros ingresos", "Salidas", "Servicios", "Transportes"]


@pytest.mark.parametrize("mensaje,renglones", [
    ("el profe es salidas, el mecánico auto y el resto como dijiste, dale", {3, 4}),
    ("el del mecánico ponelo en auto", {4}),                 # "auto" no es "Autoservicio"
    ("la ferretería es compras y el profe salidas", {3, 8}),
    ("lo de la universidad es haberes ucema y lo de la fundación haberes fundación", {5, 6}),
    ("el de 81 mil es un service del auto", {4}),            # por el monto
    ("lo de amigo inventado no lo cargues", {1}),
    ("la ferretería no era compras, era auto", {8}),         # "compras" no es "Compra Debito"
    ("el 4 compras", {4}),                                   # "4" no es un monto de $4
    ("lo del 30/10 es haberes sbt", {6, 7}),                 # por la fecha
    ("el de 1.350.000 es haberes sbt", {7}),
    # Como lista numerada (11/11/2026): «1.» nombra al 1; «2.500» no es el 2.
    ("1. Salidas\n2. Salidas\n3. Compras\nEl 8 se resta de Haberes SBT", {1, 2, 3, 8}),
    ("2) salidas", {2}),
    ("gasté 2.500 en eso", set()),
])
def test_que_renglones_nombra_el_mensaje(mensaje, renglones):
    from places.finanzas.core.lenguaje import _nombrados
    assert _nombrados(mensaje, PROPUESTA_FLY, CATEGORIAS_FRANCO) == renglones


def test_gemini_recibe_las_pistas_de_franco(db):
    t = _orden("20000, auto")
    _p(db, "nafta 20k", t)
    assert "Auto: nafta, peaje" in t.pedidos[0][1] and "farmacia" in t.pedidos[0][1]


def test_una_duda_sobre_la_propuesta_se_contesta(db):
    _con_extracto(db)
    t = TraductorFalso(Traduccion("respuesta", texto="El 1 es la ferretería del 20/10."))
    r = _p(db, "qué es el 1?", t)
    assert r.texto == "🤖 El 1 es la ferretería del 20/10." and _txns(db) == []


@pytest.mark.parametrize("orden", ["1500, compras\n3000, transportes",
                                   "fima 512.300 efectivo 98.000"])
def test_una_traduccion_no_tira_la_conciliacion_abierta(db, orden):
    """«Agregá el café y el uber» en medio de la conciliación: varios gastos (o los
    saldos) armarían otra propuesta y descartarían el extracto."""
    _con_extracto(db)
    r = _p(db, "agregá el café de 1500 y el uber de 3000", _orden(orden))
    assert r.resultado == "rechazado" and "reemplazaría la propuesta" in r.texto
    # El extracto sigue ahí: el sí es para él, como siempre.
    assert "Me falta la categoría de: 1, 2" in _p(db, "sí").texto


def test_un_gasto_suelto_traducido_no_toca_la_conciliacion(db):
    _con_extracto(db)
    _p(db, "agregá el café de 1500", _orden("1500, compras"))
    assert _p(db, "sí").resultado == "cargado"
    assert "Me falta la categoría de: 1, 2" in _p(db, "ok").texto       # sigue abierta


def test_el_lenguaje_natural_viene_apagado(monkeypatch):
    """Paso 1 sin probar contra Gemini de verdad: el deploy no lo prende solo."""
    import api

    monkeypatch.setenv("GEMINI_API_KEY", "k")
    monkeypatch.delenv("LENGUAJE_NATURAL", raising=False)
    assert api._traductor() is None
    monkeypatch.setenv("LENGUAJE_NATURAL", "1")
    assert api._traductor() == ClienteGemini("k")


def test_el_arranque_dice_si_el_lenguaje_natural_esta_prendido(monkeypatch):
    """`fly logs` muestra el estado tras `fly secrets set`; sin filtrar la clave."""
    import api

    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("LENGUAJE_NATURAL", raising=False)
    assert "APAGADO (falta LENGUAJE_NATURAL=1)" in api._estado_lenguaje()
    monkeypatch.setenv("LENGUAJE_NATURAL", "1")
    assert "falta GEMINI_API_KEY" in api._estado_lenguaje()
    monkeypatch.setenv("GEMINI_API_KEY", "clave-secreta")
    estado = api._estado_lenguaje()
    assert "ENCENDIDO" in estado and "gemini" in estado and "clave-secreta" not in estado


def test_un_renglon_que_no_existe_no_es_una_orden(db):
    _con_extracto(db)
    r = _p(db, "el 9 es salidas", _orden("9 salidas"))
    assert r.resultado == "rechazado" and "Entendí" not in r.texto
    # Nada quedó esperando el sí: el próximo sí es para la propuesta, como siempre.
    assert "Me falta la categoría de: 1, 2" in _p(db, "sí").texto and _txns(db) == []


# ---------------------------------------------------------------- modo Gemini (paso 3)

def test_hola_gemini_sin_traductor_lo_dice(db):
    assert "no está configurado" in _p(db, "hola gemini").texto


def test_en_modo_gemini_todo_pasa_primero_por_gemini(db):
    t = _orden("5000, compras")
    assert "Gemini prendido" in _p(db, "Hola Gemini!", t).texto
    r = _p(db, "5000 compras", t)                   # el parser lo cargaba: igual pregunta
    assert t.pedidos and r.resultado == "cargado"   # Gemini dijo lo mismo: carga el parser


def test_en_modo_gemini_lo_que_ya_esta_en_la_gramatica_va_directo(db):
    """Gemini no contesta siempre igual: un «5000, compras» correcto no depende de él."""
    t = TraductorFalso(Traduccion("pregunta", texto="¿Cuánto?"))
    _p(db, "hola gemini", t)
    assert _p(db, "5000, compras", t).resultado == "cargado" and t.pedidos == []
    assert _p(db, "resumen", t).resultado == "consulta" and t.pedidos == []
    _p(db, "5000, chino", t)                        # categoría nueva: ahí sí pregunta
    assert t.pedidos


def test_en_modo_gemini_se_corrige_lo_cargado_hablando(db):
    """El caso de Franco del 6/11: los haberes de UCEMA del 28/10 van el 2/11."""
    txn = _cargar(db, date(2026, 10, 28), "Haberes SBT", ingresos=404625)
    t = _orden(f"#{txn} fecha 02/11")
    _p(db, "activá gemini", t)
    r = _p(db, "los haberes del 28/10 ponelos el 2/11", t)
    # El sí ve el gasto entero, no solo «#505».
    assert f"Entendí: cambiar #{txn} Haberes SBT +$404.625 (28/10) al 02/11." in r.texto
    assert f"#{txn} 28/10 Haberes SBT +$404.625" in t.pedidos[-1][1]     # LO CARGADO
    assert _p(db, "sí", t).resultado == "lote"
    assert _q(db, "SELECT fecha FROM transacciones WHERE id = ?", txn) == [("2026-11-02",)]


def test_gemini_se_acuerda_de_la_charla(db):
    t = TraductorFalso(Traduccion("pregunta", texto="¿Cuál de los dos?"))
    _p(db, "hola gemini", t)
    _p(db, "cambiá el café", t)
    _p(db, "el de ayer", t)
    _, contexto = t.pedidos[-1]
    assert "CHARLA RECIENTE" in contexto
    assert "Franco: cambiá el café\nSecretario: 🤖 ¿Cuál de los dos?" in contexto


def test_chau_gemini_y_se_apaga_solo(db):
    t = _orden("5000, compras")
    _p(db, "hola gemini", t)
    assert "apagué Gemini" in _p(db, "chau gemini", t).texto
    _p(db, "5000 compras", t)
    assert t.pedidos == []                          # apagado: el parser solo
    _p(db, "hola gemini", t)
    _p(db, "5000 compras", t, cuando=AHORA + timedelta(minutes=31))
    assert t.pedidos == []                          # 30 minutos sin mensajes: se apagó


def test_una_edicion_traducida_solo_con_un_numero_que_gemini_vio(db):
    """Un número inventado (o de hace más de 60 días) tocaría otro gasto: se descarta."""
    viejo = _cargar(db, date(2026, 8, 1), "Salidas", pasivos=5000)
    r = _p(db, "el gasto de agosto ponelo el 2/11", _orden(f"#{viejo} fecha 02/11"))
    assert "Entendí" not in r.texto
    assert _p(db, "sí").texto == "No tengo nada pendiente de confirmar."


def test_partir_algo_conciliado_no_se_ofrece(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("CAFE INVENTADO"), -20400)]))
    _p(db, "1 salidas, ok")
    txn = _txns(db)[0]["id"]
    r = _p(db, "el café fueron 19.400 y 1.000 de propina",
           _orden(f"partir #{txn} 19400 + 1000 propina"))
    assert "ya está conciliado con el banco" in r.texto and "¿Va?" not in r.texto


def test_en_modo_gemini_el_si_va_a_lo_que_espera(db):
    t = _orden("ayer 5000, compras")
    _p(db, "hola gemini", t)
    _p(db, "ayer gasté 5 lucas en el chino", t)
    pedidos = len(t.pedidos)
    assert _p(db, "sí", t).resultado == "cargado" and len(t.pedidos) == pedidos


# ---------------------------------------------------------------- agenda (paso 4, parte 1)

def _pa(db, texto, agenda, traductor=None):
    return procesar(db, texto, user_id=UID, ahora=AHORA, agenda=agenda, traductor=traductor)


def test_un_evento_en_lenguaje_natural_no_se_agenda_hasta_el_si(db):
    from tests.test_agenda_whatsapp import AgendaFalsa

    falsa = AgendaFalsa()
    t = _orden("evento: lunes, 15:00, Dentista")
    r = _pa(db, "agendame dentista el lunes a las 15", falsa, t)
    assert r.resultado == "pendiente" and "Entendí:\nevento: lunes, 15:00, Dentista" in r.texto
    assert falsa.llamados == []                      # Google no se enteró todavía
    r = _pa(db, "sí", falsa)
    assert r.resultado == "agendado" and "Dentista" in r.texto
    assert [(a, c["titulo"], c["hora_inicio"]) for a, c in falsa.llamados] == [
        ("crear_evento", "Dentista", "15:00")]


def test_una_tarea_en_lenguaje_natural_espera_el_si_y_con_no_no_se_crea(db):
    from tests.test_agenda_whatsapp import AgendaFalsa

    falsa = AgendaFalsa()
    _pa(db, "recordame llamar al contador", falsa, _orden("tarea: Llamar al contador"))
    assert _pa(db, "no", falsa).resultado == "rechazado" and falsa.llamados == []
    falsa2 = AgendaFalsa()
    _pa(db, "recordame llamar al contador", falsa2, _orden("tarea: Llamar al contador"))
    assert _pa(db, "sí", falsa2).resultado == "agendado"
    assert [a for a, _ in falsa2.llamados] == ["crear_tarea"]


def test_un_evento_con_fecha_imposible_se_descarta_sin_preguntar(db):
    from tests.test_agenda_whatsapp import AgendaFalsa

    falsa = AgendaFalsa()
    r = _pa(db, "agendame algo el 31 de febrero", falsa, _orden("evento: 31/02, algo"))
    assert r.resultado == "rechazado" and "Entendí" not in r.texto
    assert _pa(db, "sí", falsa).resultado != "agendado" and falsa.llamados == []


def test_la_agenda_traducida_corre_sin_el_si_porque_solo_lee(db):
    from tests.test_agenda_whatsapp import AgendaFalsa

    falsa = AgendaFalsa()
    r = _pa(db, "qué tengo esta semana?", falsa, _orden("agenda"))
    assert r.resultado == "consulta" and "Agenda de la semana" in r.texto
    assert [a for a, _ in falsa.llamados] == ["resumen_semana"]


def test_un_deshacer_traducido_pide_el_si(db):
    _p(db, "5000, compras")
    r = _p(db, "anulá lo que acabo de cargar", _orden("deshacer"))
    assert r.resultado == "pendiente" and "Entendí:\ndeshacer" in r.texto
    assert len(_txns(db)) == 1                      # nada se borró antes del sí
    assert _p(db, "no").resultado == "rechazado" and len(_txns(db)) == 1


# ---------------------------------------------------------------- días de la semana

JUEVES = date(2026, 12, 17)        # la fecha de la prueba en Fly del 17/12/2026


def test_el_dia_de_la_semana_lo_calcula_el_codigo():
    from places.finanzas.core.lenguaje import fecha_del_dia

    # Un gasto mira para atrás: el último lunes, el último jueves (nunca hoy).
    assert fecha_del_dia(0, JUEVES, futuro=False) == date(2026, 12, 14)
    assert fecha_del_dia(5, JUEVES, futuro=False) == date(2026, 12, 12)
    assert fecha_del_dia(3, JUEVES, futuro=False) == date(2026, 12, 10)
    # Un evento mira para adelante, hoy incluido.
    assert fecha_del_dia(4, JUEVES, futuro=True) == date(2026, 12, 18)
    assert fecha_del_dia(3, JUEVES, futuro=True) == JUEVES
    assert fecha_del_dia(0, JUEVES, futuro=True) == date(2026, 12, 21)


@pytest.mark.parametrize("orden,mensaje,esperado", [
    # El caso de Fly (17/12): «el lunes» salió 12/12, que es sábado.
    ("12/12, 60000, auto", "pagué el seguro del auto 60 mil el lunes", "14/12/2026, 60000, auto"),
    ("60000, auto", "pagué el seguro del auto 60 mil el lunes", "14/12/2026, 60000, auto"),   # se le pasó el día
    ("ayer 60000, auto", "pagué el seguro del auto 60 mil el lunes", "14/12/2026, 60000, auto"),
    ("+404625, haberes ucema", "cobré el sueldo el viernes", "11/12/2026, +404625, haberes ucema"),
    ("14/12, 60000, auto", "pagué el seguro del auto 60 mil el lunes", "14/12, 60000, auto"),  # bien: no se toca
    ("12/12, 60000, auto", "pagué el seguro 60 mil el lunes pasado", "14/12/2026, 60000, auto"),
    # Lo que el mensaje dice explícito gana al día de la semana.
    ("ayer 60000, auto", "ayer pagué el seguro 60 mil, el lunes era feriado", "ayer 60000, auto"),
    ("12/12, 60000, auto", "el seguro 60 mil, el 12/12 y no el lunes", "12/12, 60000, auto"),
    # Sin día de la semana, o hacia adelante, no hay nada que controlar.
    ("12/12, 60000, auto", "pagué el seguro 60 mil el 12", "12/12, 60000, auto"),
    ("12/12, 60000, auto", "pagué el seguro 60 mil el lunes que viene", "12/12, 60000, auto"),
    # Un día con una fecha que no se explica y varios días nombrados: no se sabe → se descarta.
    ("10/12, 5000, super\n11/12, 3000, nafta", "super 5000 el lunes y nafta 3000 el martes", None),
    ("14/12, 5000, super\n15/12, 3000, nafta", "super 5000 el lunes y nafta 3000 el martes",
     "14/12, 5000, super\n15/12, 3000, nafta"),
    # Agenda: «el viernes» es el próximo viernes (18/12), hoy incluido.
    ("evento: 25/12, 15:00, Dentista", "agendame dentista el viernes a las 15",
     "evento: 2026-12-18, 15:00, Dentista"),
    ("evento: viernes, 15:00, Dentista", "agendame dentista el viernes a las 15",
     "evento: viernes, 15:00, Dentista"),
    ("evento: 18/12, 15:00, Dentista", "agendame dentista el viernes a las 15",
     "evento: 18/12, 15:00, Dentista"),
    ("tarea: Llamar al contador", "recordame llamar al contador el viernes",
     "tarea: 2026-12-18, Llamar al contador"),
    ("tarea: 30/12, Pagar seguro", "pagar el seguro antes del 30/12, el miércoles", "tarea: 30/12, Pagar seguro"),
    ("tarea: Llamar al contador", "recordame llamar al contador", "tarea: Llamar al contador"),
    # Corregir la fecha de lo cargado.
    ("#505 fecha 12/12", "poné el sueldo del lunes", "#505 fecha 14/12/2026"),
    # Fly 17/12: Gemini le puso «ayer» a un gasto sin fecha. Sin un porqué en el mensaje, es de hoy.
    ("ayer 2000, Impuestos", "me cobraron 2 lucas de comisión en el banco", "2000, Impuestos"),
    ("10/12, 5000, super", "super 5000", "5000, super"),
    ("ayer 5000, compras", "ayer gasté 5 lucas en el chino", "ayer 5000, compras"),
    ("ayer 5000, compras", "gasté 5 lucas anoche en el chino", "ayer 5000, compras"),
    ("12/12, 60000, auto", "pagué el seguro 60 mil el 12", "12/12, 60000, auto"),         # «el 12»
    ("10/12, 5000, super", "super 5000 hace unos días", "10/12, 5000, super"),
    ("10/12, 5000, super", "super 5000 la semana pasada", "10/12, 5000, super"),
    ("1/12, 5000, super", "super 5000 de diciembre", "1/12, 5000, super"),
    ("5000, super", "super 5000", "5000, super"),
    ("ayer 5000, compras\n3000, nafta", "super 5000 y nafta 3000", "5000, compras\n3000, nafta"),
    # Lo que no lleva fecha no se toca.
    ("deshacer", "anulá lo del lunes", "deshacer"),
    ("agenda", "qué tengo el viernes", "agenda"),
])
def test_los_dias_de_la_semana_los_resuelve_el_codigo(orden, mensaje, esperado):
    from places.finanzas.core.lenguaje import _con_dias_de_la_semana

    assert _con_dias_de_la_semana(orden, mensaje, JUEVES) == esperado


def test_el_dia_que_calculo_mal_gemini_se_corrige_antes_del_si(db):
    """De punta a punta: Gemini devuelve una fecha que no es el lunes; el Secretario
    le muestra a Franco el lunes de verdad y es ese el que se carga con el *sí*."""
    from places.finanzas.core.lenguaje import fecha_del_dia

    lunes = fecha_del_dia(0, HOY, futuro=False)
    mal = lunes - timedelta(days=2)
    t = _orden(f"{mal:%d/%m}, 60000, compras")
    r = _p(db, "pagué el seguro 60 mil el lunes", t)
    assert r.resultado == "pendiente" and f"{lunes:%d/%m/%Y}, 60000, compras" in r.texto
    assert _txns(db) == []
    assert _p(db, "sí").resultado == "cargado"
    assert [(x["fecha"], x["pasivos"]) for x in _txns(db)] == [(lunes.isoformat(), 60000.0)]


def test_un_evento_en_otro_dia_que_el_pedido_se_agenda_el_dia_pedido(db):
    from tests.test_agenda_whatsapp import AgendaFalsa
    from places.finanzas.core.lenguaje import fecha_del_dia

    viernes = fecha_del_dia(4, HOY, futuro=True)
    falsa = AgendaFalsa()
    r = _pa(db, "agendame dentista el viernes a las 15", falsa,
            _orden(f"evento: {viernes + timedelta(days=3):%d/%m}, 15:00, Dentista"))
    assert r.resultado == "pendiente" and f"evento: {viernes.isoformat()}, 15:00, Dentista" in r.texto
    _pa(db, "sí", falsa)
    assert falsa.llamados[0][1]["fecha"] == viernes.isoformat()


# ---------------------------------------------------------------- pruebas del paso 4 en Fly (17/12)

@pytest.mark.parametrize("orden,mensaje,esperado", [
    # «mostrame todos los balances» → la lista de balances de «todas», no la de la semana.
    ("balances", "mostrame todos los balances", "balances todas"),
    ("balances", "qué balances hay esta semana?", "balances"),
    ("balances todas", "mostrame todos los balances", "balances todas"),
    ("balances todas", "qué balances hay esta semana?", "balances"),     # Fly 17/12: empujado por el prompt
    ("balances todos", "dame el resto de los balances", "balances todos"),
    # «el 1, el 3 y el 7» sin la palabra balances: el bot no sabe a qué lista se refiere.
    ("1 3 7", "de los balances quiero el 1, el 3 y el 7", "balances 1 3 7"),
    ("1, 3, 7", "de los balances quiero el 1, el 3 y el 7", "balances 1 3 7"),
    ("todas", "dame todas las de balances", "balances todas"),
    ("balances 1 3 7", "de los balances quiero el 1, el 3 y el 7", "balances 1 3 7"),
    ("1 3 7", "el 1 el 3 y el 7", "1 3 7"),                       # sin hablar de balances, no se toca
    # «en efectivo me quedan 98 lucas»: el fima sobra.
    ("fima efectivo 98000", "en efectivo me quedan 98 lucas", "efectivo 98000"),
    ("fima 512300 efectivo 98000", "tengo 512.300 en el fima y 98 lucas en efectivo",
     "fima 512300 efectivo 98000"),
    ("fima 512300", "tengo 512.300 en el fima", "fima 512300"),
    # Un evento solo lleva las horas que el mensaje dijo.
    ("evento: viernes, 15:00-16:00, Dentista", "el viernes tengo dentista", None),
    ("evento: viernes, 15:00, 16:00, Dentista", "agendame dentista el viernes a las 15",
     "evento: 2026-12-18, 15:00, Dentista"),                      # la de fin era inventada: se saca
    ("evento: viernes, 16:00, Dentista", "agendame dentista el viernes a las 15", None),   # otra hora
    ("evento: mañana, 10:00, 11:00, Reunión", "anotá una reunión mañana de 10 a 11",
     "evento: mañana, 10:00, 11:00, Reunión"),
    ("evento: hoy, 18:30, Gimnasio", "poneme un evento hoy a las 18:30 gimnasio",
     "evento: hoy, 18:30, Gimnasio"),
    ("evento: hoy, 15:00, Misa", "hoy a las 3 de la tarde misa", "evento: hoy, 15:00, Misa"),
    ("evento: hoy, 15:00, Misa", "hoy a las tres misa", "evento: hoy, 15:00, Misa"),
    ("evento: hoy, 12:00, Almuerzo", "hoy al mediodía almuerzo", "evento: hoy, 12:00, Almuerzo"),
    ("evento: 20/12, 21:00, Cena", "el 20/12 cena", None),         # el 20/12 no es una hora
    ("evento: viernes, Dentista", "el viernes dentista", "evento: viernes, Dentista"),   # todo el día
    # «el sábado a las 21» salió 17/10/2026 (ya pasada) y el bot la descartaba.
    ("evento: 17/10/2026, 21:00, Cena en lo de Ana", "el sábado a las 21 cena en lo de Ana",
     "evento: 2026-12-19, 21:00, Cena en lo de Ana"),
    # Una fecha leída como cuenta: «25/12, Pagar seguro» es un gasto de $2,08.
    ("25/12, Pagar seguro", "tengo que pagar el seguro antes del 30/12", None),
    ("12000/3, super", "pagué 12.000 en 3 cuotas en el super", "12000/3, super"),   # una cuenta de verdad
    ("12/3, 500, super", "ayer 12/3 super 500", "12/3, 500, super"),              # fecha seguida de monto
])
def test_correcciones_de_codigo_a_lo_que_traduce_gemini(orden, mensaje, esperado):
    from places.finanzas.core.lenguaje import _corregida

    assert _corregida(orden, mensaje, JUEVES) == esperado


def test_todos_los_balances_corre_sin_pedir_el_si_porque_solo_lee(db):
    from tests.test_agenda_whatsapp import AgendaFalsa

    r = _pa(db, "mostrame todos los balances", AgendaFalsa(), _orden("balances"))
    assert "Entendí: *balances todas*" in r.texto or "Entendí:\nbalances todas" in r.texto


def test_una_pregunta_de_hecho_no_agenda_un_evento_con_hora_inventada(db):
    from tests.test_agenda_whatsapp import AgendaFalsa

    falsa = AgendaFalsa()
    r = _pa(db, "el viernes tengo dentista", falsa, _orden("evento: viernes, 15:00-16:00, Dentista"))
    assert r.resultado == "rechazado" and "Entendí" not in r.texto
    assert falsa.llamados == [] and _pa(db, "sí", falsa).resultado != "agendado"


def test_un_efectivo_con_fima_de_mas_arma_la_propuesta_de_saldos(db):
    r = _p(db, "en efectivo me quedan 98 lucas", _orden("fima efectivo 98000"))
    assert r.resultado == "pendiente" and "efectivo 98000" in r.texto and "fima efectivo" not in r.texto


# ---------------------------------------------------------------- clasificar

@pytest.mark.parametrize("orden,cantidad,esperado", [
    ("resumen", 0, "consulta"),
    ("agenda", 0, "consulta"),
    ("deshacer", 0, "escribe"),
    ("ayer 5000, compras", 0, "escribe"),
    ("+404625, haberes ucema", 0, "escribe"),
    ("evento: viernes, 15:00, Dentista", 0, "escribe"),
    ("evento: el 31/02, algo", 0, None),
    # Paso 4, parte 1 (ADR-0012, ampliación del 17/12): agenda, saldos, balances, deshacer.
    ("evento: viernes, 15:00, 16:00, Dentista", 0, "escribe"),
    ("evento: viernes, 15:00-16:00, Dentista", 0, "escribe"),
    ("evento: mañana, 9:30, Reunión", 0, "escribe"),
    ("evento: 20/12, Cumple de Juan", 0, "escribe"),               # todo el día
    ("Evento: viernes, 15, Dentista", 0, "escribe"),
    ("evento: viernes, 17:00, 16:00, Dentista", 0, None),          # termina antes de empezar
    ("evento: el viernes, 15:00, Dentista", 0, None),              # «el viernes» no es una fecha
    ("evento: viernes", 0, None),                                  # sin título
    ("tarea: Llamar al contador", 0, "escribe"),
    ("tarea: 25/12, Pagar seguro", 0, "escribe"),
    ("TAREA: pagar la luz", 0, "escribe"),
    ("tarea:", 0, None),
    ("tarea: 31/02, algo", 0, None),
    ("balances", 0, "escribe"),                                    # arma la lista: queda esperando
    ("balances 1 3 7", 0, "escribe"),                              # agenda los elegidos
    ("balances AAPL MSFT", 0, "escribe"),
    ("balances todas", 0, "consulta"),
    ("balances todos", 0, "consulta"),
    ("deshacer", 0, "escribe"),
    ("Deshacer!", 0, "escribe"),
    ("borrar ultimo", 0, "escribe"),
    ("deshacé", 0, None),                                          # fuera de la gramática: Gemini lo traduce
    ("fima 3700000 efectivo 60000", 0, "propone"),
    ("fima 512300", 0, "propone"),
    ("efectivo 98000", 0, "propone"),
    ("semana", 0, "consulta"),
    ("saldo", 0, "consulta"),
    ("fima 512.300 efectivo 98.000", 0, "propone"),
    ("1500, compras\n3000, transportes", 0, "propone"),
    ("1 compras, 2 no, ok", 3, "escribe"),
    ("1 compras", 0, None),                 # sin coma no es un gasto de $1: es un renglón
    ("9 salidas", 3, None),                 # un renglón que la propuesta no tiene
    ("comprar YPF", 0, None),
    ("", 0, None),
])
def test_clasificar(orden, cantidad, esperado):
    assert clasificar(orden, hoy=HOY, cantidad=cantidad) == esperado


# ---------------------------------------------------------------- el cliente real

def test_el_cliente_traduce_con_el_esquema(gemini_falso):  # noqa: F811
    gemini_falso["respuesta"] = {"candidates": [{"content": {"parts": [
        {"text": json.dumps({"tipo": "orden", "orden": " ayer 5000, compras "})}]}}]}
    t = ClienteGemini("k").traducir("ayer 5 lucas en el chino", "Hoy: martes")
    assert t == Traduccion("orden", orden="ayer 5000, compras")
    _, _, cuerpo = gemini_falso["pedidos"][0]
    assert cuerpo["generationConfig"]["responseSchema"]["properties"]["tipo"]["enum"] == [
        "orden", "consulta", "pregunta", "respuesta", "no_entiendo"]
    textos = [p["text"] for p in cuerpo["contents"][0]["parts"]]
    assert textos[1] == "CONTEXTO\nHoy: martes" and textos[2].endswith("ayer 5 lucas en el chino")


def test_el_error_trae_el_motivo_de_google(gemini_falso):  # noqa: F811
    """Sin el motivo, "Gemini respondió 400" no se puede diagnosticar."""
    gemini_falso["codigo"] = 400
    gemini_falso["respuesta"] = {"error": {"code": 400, "message": "Invalid JSON payload:\n x"}}
    with pytest.raises(GeminiNoDisponible, match="400: Invalid JSON payload: x"):
        ClienteGemini("k").traducir("x", "y")
    gemini_falso["respuesta"] = "no es el json de siempre"
    with pytest.raises(GeminiNoDisponible, match=r"^Gemini respondió 400$"):
        ClienteGemini("k").traducir("x", "y")


def test_un_tipo_inventado_es_un_error(gemini_falso):  # noqa: F811
    gemini_falso["respuesta"] = {"candidates": [{"content": {"parts": [
        {"text": json.dumps({"tipo": "ejecutar"})}]}}]}
    with pytest.raises(GeminiNoDisponible, match="tipo"):
        ClienteGemini("k").traducir("x", "y")


@pytest.fixture(autouse=True)
def _sin_sugerencias_de_compras(monkeypatch):
    """Estas pruebas no son de la sugerencia «Compras» de la conciliación (1/12/2026):
    la apagan para seguir viendo «¿categoría?» en el comercio de prueba."""
    from places.finanzas.core import conciliacion
    monkeypatch.setattr(conciliacion, "SUGERIR_COMPRAS_HASTA", 0)
