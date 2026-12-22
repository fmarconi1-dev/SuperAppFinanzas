"""Conciliación con el extracto de la caja (Fase D, paso 4, ADR-0009).

De punta a punta por `comandos`: el Excel llega como archivo, se arma la
propuesta, Franco contesta y con el `ok` se aplica el lote. Lo que más
importa: **cada gasto queda una sola vez**. Excel sintéticos, nombres
inventados; el corte es el 17/10/2026, como en producción.
"""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

import core.db as core_db
from core.api.archivos import ArchivoRecibido
from core.context import set_current_workspace_id
from core.db import connect, init_db
from places.finanzas.core.comandos import ZONA, procesar, procesar_archivo, totales_mes
from places.finanzas.core.transactions import insert_transaction
from tests.test_extracto_galicia import armar_extracto

UID = 1
AHORA = datetime(2026, 11, 18, 12, 0, tzinfo=ZONA)
SALDO = "153263,01"

CATEGORIAS = [
    ("Compras", "Gasto Variable"), ("Salidas", "Gasto Variable"), ("Auto", "Gasto Fijo"),
    ("Transportes", "Gasto Variable"), ("Servicios", "Gasto Fijo"), ("Impuestos", "Gasto Fijo"),
    ("Haberes SBT", "Ingreso"), ("Otros ingresos", "Ingreso"), ("Compra Divisa", "Inversion"),
    ("Venta divisa", "Ingreso"), ("Inversiones", "Inversion"),
    ("Ajuste Reconciliación", "Gasto Variable"),
]

COMPRA = "COMPRA DEBITO\n{}\n4517XXXXXXXXXX12\nA123"
FIMA = "SUSCRIPCION FIMA\nFIMA PREMIUM CLASE A\nNro Operacion: 1"
PROPIA = "TRANSF. CTAS PROPIAS\nFRANCO INVENTADO\n20999999990\nVARIOS"
TERCEROS = "TRANSFERENCIA DE TERCEROS\nAMIGA INVENTADA\n27111111110\nVARIOS"
A_TERCEROS = "TRANSFERENCIA A TERCEROS\nPLOMERO INVENTADO\n20222222220\nVARIOS\nBANCO X"


@pytest.fixture()
def db(tmp_path, monkeypatch):
    db_path = tmp_path / "finanzas.db"
    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")
    init_db(db_path)
    conn = connect(db_path)
    conn.execute(
        "INSERT OR IGNORE INTO usuarios (id, username, fullname) VALUES (1, 'franco', 'Franco')"
    )
    set_current_workspace_id(None)
    for motivo, grupo in CATEGORIAS:
        insert_transaction(conn, fecha=date(2026, 9, 1), motivo=motivo, pasivos=1, user_id=UID)
        conn.execute("UPDATE categorias SET grupo = ? WHERE motivo = ?", (grupo, motivo))
    conn.execute("DELETE FROM transacciones")
    # El ajuste inicial que cargó Franco el 18/10/2026 (la hora es la de la base: UTC).
    _cargar(conn, date(2026, 10, 18), "Ajuste Reconciliación", ingresos=82758.25,
            creado_en="2026-10-18 21:00:00")
    yield conn
    set_current_workspace_id(None)
    conn.close()


def _cargar(conn, fecha, motivo, *, pasivos=0.0, ingresos=0.0, creado_en=None):
    txn = insert_transaction(conn, fecha=fecha, motivo=motivo, pasivos=pasivos,
                             ingresos=ingresos, user_id=UID)
    if creado_en:
        conn.execute("UPDATE transacciones SET creado_en = ? WHERE id = ?", (creado_en, txn))
    return txn


def _mandar(conn, datos, cuando=AHORA):
    return procesar_archivo(conn, ArchivoRecibido(tipo="xlsx", datos=datos,
                                                  nombre="galicia.xlsx"),
                            user_id=UID, ahora=cuando)


def _p(conn, texto, cuando=AHORA):
    return procesar(conn, texto, user_id=UID, ahora=cuando)


def _q(conn, sql, *params) -> list[tuple]:
    """Las filas como tuplas (sqlite3.Row no se compara con una tupla)."""
    return [tuple(r) for r in conn.execute(sql, params)]


def _saldo_app(conn) -> float:
    r = conn.execute("SELECT COALESCE(SUM(ingresos - pasivos), 0) FROM transacciones").fetchone()
    return round(r[0], 2)


def _txns(conn):
    return [dict(r) for r in conn.execute(
        "SELECT id, fecha, pasivos, ingresos, motivo, comentario FROM transacciones "
        "WHERE motivo != 'Ajuste Reconciliación' OR fecha != '2026-10-18' ORDER BY id")]


def _extracto(movimientos):
    """Siempre con un movimiento del 16/10 adelante: el ancla, antes del corte."""
    return armar_extracto([("16/10/2026", COMPRA.format("KIOSCO INVENTADO"), -100)]
                          + movimientos, saldo_inicial=SALDO)


# ---------------------------------------------------------------- el punto de partida

def test_un_extracto_anterior_al_corte_es_el_punto_de_partida(db):
    r = _mandar(db, armar_extracto([("15/10/2026", COMPRA.format("X"), -1000),
                                    ("16/10/2026", COMPRA.format("Y"), -2000)],
                                   saldo_inicial=SALDO))
    assert r.resultado == "pendiente" and "Punto de partida" in r.texto
    assert "$150.263,01 el 16/10/2026" in r.texto
    assert _p(db, "ok").resultado == "lote"
    assert _q(db, "SELECT parte, fecha, monto FROM saldos_declarados") == [
        ("caja", "2026-10-16", 15026301)]
    assert _txns(db) == []                       # nada anterior al corte se carga


def test_sin_ancla_y_sin_nada_antes_del_corte_no_arranca(db):
    r = _mandar(db, armar_extracto([("20/10/2026", COMPRA.format("X"), -1000)]))
    assert r.resultado == "rechazado" and "antes del 17/10/2026" in r.texto


@pytest.mark.skipif(not sorted((Path(__file__).resolve().parents[1] / "data" / "extractos")
                               .glob("galicia-caja-ahorro-*.xlsx")) if (
        Path(__file__).resolve().parents[1] / "data" / "extractos").is_dir() else True,
    reason="sin el extracto de Franco (data/extractos)")
def test_el_extracto_real_es_el_punto_de_partida(db):
    """El de Franco termina el 16/10: todo es anterior al corte y solo deja el ancla."""
    real = sorted((Path(__file__).resolve().parents[1] / "data" / "extractos")
                  .glob("galicia-caja-ahorro-*.xlsx"))[0]
    r = _mandar(db, real.read_bytes())
    assert "la caja tenía $153.263,01 el 16/10/2026" in r.texto
    _p(db, "ok")
    assert _txns(db) == []


# ---------------------------------------------------------------- lo que falta

def test_lo_que_falta_se_propone_con_su_categoria(db):
    r = _mandar(db, _extracto([
        ("20/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -141200),
        ("21/10/2026", "PAGO EN TRANSPORTE\nSUBTE INVENTADO\n4517XXXX\nA1", -1100),
        ("22/10/2026", "IVA", -150),
        ("23/10/2026", "DEP.EFVO.AUTOSERVICIO TICKET:  12345", 300000),
        ("24/10/2026", FIMA, -50000),
        ("25/10/2026", "PAGO TARJETA VISA\nOPERACION 1", -80000),
    ]))
    t = r.texto
    assert "Faltan" in t
    assert "1. 20/10 Compra Debito · FERRETERIA INVENTADA $141.200 → ¿categoría?" in t
    assert "Pago En Transporte · SUBTE INVENTADO $1.100 → Transportes" in t
    assert "Iva $150 → Impuestos" in t
    assert "+$300.000 → Haberes SBT" in t
    assert "Internos 1 (FIMA y cajero)" in t
    assert "Esperando el resumen: 25/10 Pago Tarjeta Visa $80.000" in t
    # Sin la categoría de la 1, el ok no aplica.
    r = _p(db, "ok")
    assert r.resultado == "pendiente" and "Me falta la categoría de: 1" in r.texto
    r = _p(db, "1 compras, ok")
    assert r.resultado == "lote" and "cargué 4" in r.texto
    assert [(t["motivo"], t["pasivos"], t["ingresos"]) for t in _txns(db)] == [
        ("Compras", 141200.0, 0.0), ("Impuestos", 150.0, 0.0), ("Transportes", 1100.0, 0.0),
        ("Haberes SBT", 0.0, 300000.0)]
    # El FIMA no se carga y el pago de la tarjeta espera su resumen.
    estados = dict(_q(db, "SELECT tipo, estado FROM banco_filas"))
    assert estados["SUSCRIPCION FIMA"] == "interna"
    assert estados["PAGO TARJETA VISA"] == "esperando_resumen"


def test_aprende_la_categoria_del_comercio(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -41200)]))
    _p(db, "1 compras, ok")
    r = _mandar(db, _extracto([
        ("20/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -41200),
        ("02/11/2026", COMPRA.format("FERRETERIA INVENTADA"), -9000),
    ]))
    assert "FERRETERIA INVENTADA $9.000 → Compras" in r.texto


def test_transferencias_a_terceros_aprenden_por_destinatario(db):
    _mandar(db, _extracto([("20/10/2026", A_TERCEROS, -30000)]))
    r = _p(db, "1 servicios, ok")
    assert r.resultado == "lote"
    r = _mandar(db, _extracto([("20/10/2026", A_TERCEROS, -30000),
                               ("05/11/2026", A_TERCEROS, -32000)]))
    assert "PLOMERO INVENTADO $32.000 → Servicios" in r.texto


def test_un_tipo_desconocido_se_pregunta_y_se_recuerda(db):
    _mandar(db, _extracto([("20/10/2026", "MOVIMIENTO NUNCA VISTO", -5000)]))
    _p(db, "1 salidas, ok")
    assert _q(db, "SELECT tipo, tratamiento FROM reglas_tipo") == [
        ("MOVIMIENTO NUNCA VISTO", "movimiento")]


def test_la_percepcion_del_30_va_a_la_linea_neutra(db):
    _mandar(db, _extracto([("20/10/2026", "PERCEPCION RG 5617/24", -30000)]))
    assert _p(db, "ok").resultado == "lote"
    assert _q(db, "SELECT grupo FROM categorias WHERE motivo = ?",
              "Percepción 30% (se devuelve)") == [("Flujo Capital",)]
    t = totales_mes(db, user_id=UID, hoy=date(2026, 10, 31))
    assert t.gastos == 0 and t.sin_categorizar == 0       # no es gasto


def test_un_credito_de_terceros_en_una_categoria_de_gasto_es_devolucion(db):
    _mandar(db, _extracto([("20/10/2026", TERCEROS, 12000)]))
    _p(db, "1 salidas, ok")
    assert [(t["motivo"], t["pasivos"], t["ingresos"]) for t in _txns(db)] == [
        ("Salidas", -12000.0, 0.0)]


def test_n_no_no_carga_esa_fila(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000),
                           ("21/10/2026", COMPRA.format("Y"), -2000)]))
    r = _p(db, "1 no, 2 compras, ok")
    assert r.resultado == "lote" and [t["pasivos"] for t in _txns(db)] == [2000.0]


def test_se_contesta_como_lista_numerada_renglon_por_renglon(db):
    """El caso real del 2/11/2026: "1. Compras", "2. Ok"… uno por renglón."""
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000),
                           ("21/10/2026", "IVA", -150),
                           ("22/10/2026", COMPRA.format("Y"), -2000)]))
    r = _p(db, "1. Compras\n2) salidas\n3. Ok")      # X, Y (los comercios juntos) e IVA
    assert r.resultado == "pendiente"           # sin el ok final, muestra cómo quedó
    assert "X $1.000 → Compras" in r.texto and "Iva $150 → Impuestos" in r.texto
    assert "Y $2.000 → Salidas" in r.texto
    assert _txns(db) == []
    assert _p(db, "ok").resultado == "lote"
    assert [(t["motivo"], t["pasivos"]) for t in _txns(db)] == [
        ("Compras", 1000.0), ("Salidas", 2000.0), ("Impuestos", 150.0)]


def test_la_lista_numerada_con_ok_al_final_aplica(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000),
                           ("21/10/2026", COMPRA.format("Y"), -2000)]))
    r = _p(db, "1. compras\n2. no\nok")
    assert r.resultado == "lote" and [t["pasivos"] for t in _txns(db)] == [1000.0]



def test_un_renglon_que_no_entiende_no_tira_los_demas(db):
    """El caso real del 11/11/2026: tres correcciones y una frase. Antes se leía como
    cuatro gastos nuevos («No encontré monto y categoría») y no se anotaba nada."""
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000),
                           ("21/10/2026", COMPRA.format("Y"), -2000),
                           ("22/10/2026", COMPRA.format("Z"), -3000)]))
    r = _p(db, "1. Salidas\n2. Salidas\n3. Compras\nEl 8 se resta de Haberes SBT")
    assert r.resultado == "pendiente" and r.entender
    assert "No entendí esto:\n  • «El 8 se resta de Haberes SBT»" in r.texto
    assert "Lo demás ya lo anoté" in r.texto
    assert "X $1.000 → Salidas" in r.texto and "Z $3.000 → Compras" in r.texto
    assert "No encontré monto y categoría" not in r.texto
    assert _txns(db) == []
    assert _p(db, "ok").resultado == "lote"
    assert [(t["motivo"], t["pasivos"]) for t in _txns(db)] == [
        ("Salidas", 1000.0), ("Salidas", 2000.0), ("Compras", 3000.0)]


def test_con_algo_sin_entender_el_ok_no_aplica(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000),
                           ("21/10/2026", COMPRA.format("Y"), -2000)]))
    r = _p(db, "1 salidas, el otro no se, ok")
    assert r.resultado == "pendiente" and "«el otro no se»" in r.texto
    assert _txns(db) == []


def test_un_debito_con_categoria_de_ingreso_resta_de_ese_ingreso(db):
    """Franco, 19/11/2026: «el 8 se resta de Haberes SBT». Antes quedaba en `pasivos`:
    el saldo daba bien, pero no bajaba los ingresos del mes ni sumaba a los gastos."""
    from places.finanzas.core.comandos import resumen_mes

    _cargar(db, date(2026, 10, 20), "Haberes SBT", ingresos=500000)
    _mandar(db, _extracto([("21/10/2026", A_TERCEROS, -46000)]))
    assert _p(db, "1 haberes sbt, ok").resultado == "lote"
    fila = [t for t in _txns(db) if t["pasivos"] == 0 and t["ingresos"] < 0]
    assert [(t["motivo"], t["ingresos"]) for t in fila] == [("Haberes SBT", -46000.0)]
    t = totales_mes(db, user_id=UID, hoy=date(2026, 10, 31))
    assert t.ingresos == 500000 - 46000 and t.gastos == 0
    texto = resumen_mes(db, user_id=UID, hoy=date(2026, 10, 31))
    assert "-$46.000 Haberes SBT" in texto and "+-" not in texto


def test_montos_para_un_debito_en_inversiones_sigue_siendo_pasivo():
    from places.finanzas.core.conciliacion import montos_para
    assert montos_para(-100000, "Inversiones", "Inversion") == (1000.0, 0.0)
    assert montos_para(-100000, "Haberes SBT", "Ingreso") == (0.0, -1000.0)
    assert montos_para(-100000, "Compras", "Gasto Variable") == (1000.0, 0.0)
    assert montos_para(100000, "Compras", "Gasto Variable") == (-1000.0, 0.0)


def test_un_evento_con_numero_no_es_una_correccion(db):
    """Con la conciliación abierta (48 h), «evento: viernes, 3 cumpleaños» es un evento."""
    from places.finanzas.core import lotes
    from tests.test_agenda_whatsapp import AgendaFalsa

    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000),
                           ("21/10/2026", COMPRA.format("Y"), -2000),
                           ("22/10/2026", COMPRA.format("Z"), -3000)]))
    antes = lotes.vigente(db, workspace_id=1, ahora=AHORA).propuesta
    falsa = AgendaFalsa()
    r = procesar(db, "evento: viernes, 3 cumpleaños de Ana", user_id=UID, ahora=AHORA,
                 agenda=falsa)
    assert r.resultado == "agendado" and falsa.llamados[0][0] == "crear_evento"
    assert lotes.vigente(db, workspace_id=1, ahora=AHORA).propuesta == antes


def test_n_es_categoria_es_la_categoria(db):
    """«1 es salidas» no es elegir un candidato: es la categoría (11/11/2026)."""
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000)]))
    r = _p(db, "1 es salidas, ok")
    assert r.resultado == "lote", r.texto
    assert [(t["motivo"], t["pasivos"]) for t in _txns(db)] == [("Salidas", 1000.0)]


# ---------------------------------------------------------------- emparejar sin duplicar

def test_un_gasto_ya_cargado_no_se_vuelve_a_cargar_y_manda_el_banco(db):
    """El caso real: Auto $50.000,01 el sábado, el banco lo asienta el martes."""
    _cargar(db, date(2026, 10, 24), "Auto", pasivos=50000.01)
    r = _mandar(db, _extracto([("27/10/2026", PROPIA, -50000)]))
    assert "Coinciden 1" in r.texto
    assert "= Auto $50.000,01 (24/10) → lo corrijo a $50.000" in r.texto
    _p(db, "ok")
    assert [(t["motivo"], t["pasivos"]) for t in _txns(db)] == [("Auto", 50000.0)]


def test_fuera_de_la_ventana_no_se_empareja(db):
    _cargar(db, date(2026, 10, 20), "Auto", pasivos=50000)    # 7 días antes: no
    r = _mandar(db, _extracto([("27/10/2026", PROPIA, -50000)]))
    assert "Coinciden" not in r.texto and "¿categoría?" in r.texto


def test_gana_la_fecha_mas_cercana(db):
    lejos = _cargar(db, date(2026, 10, 22), "Salidas", pasivos=8000)
    cerca = _cargar(db, date(2026, 10, 25), "Salidas", pasivos=8000)
    _mandar(db, _extracto([("26/10/2026", COMPRA.format("BAR INVENTADO"), -8000)]))
    _p(db, "ok")
    emp = _q(db, "SELECT transaccion_id FROM emparejamientos WHERE rol = 'mismo'")
    assert emp == [(cerca,)] and lejos != cerca


def test_un_empate_se_pregunta(db):
    a = _cargar(db, date(2026, 10, 24), "Salidas", pasivos=8000)
    b = _cargar(db, date(2026, 10, 28), "Compras", pasivos=8000)
    r = _mandar(db, _extracto([("26/10/2026", COMPRA.format("BAR INVENTADO"), -8000)]))
    assert f"puede ser #{a} Salidas $8.000 (24/10) o #{b} Compras $8.000 (28/10)" in r.texto
    r = _p(db, f"1 es {b}, ok")
    assert r.resultado == "lote"
    assert _q(db, "SELECT transaccion_id FROM emparejamientos WHERE rol = 'mismo'") == [(b,)]
    assert len(_txns(db)) == 2                   # no cargó otro


def test_dos_gastos_iguales_no_son_un_empate(db):
    """Dos pasajes iguales el mismo día contra dos filas iguales: da lo mismo cuál va
    con cuál, así que no se pregunta (en el ensayo con datos reales eran 8 de 31)."""
    a = _cargar(db, date(2026, 10, 21), "Transportes", pasivos=13000)
    b = _cargar(db, date(2026, 10, 21), "Transportes", pasivos=13000)
    r = _mandar(db, _extracto([("21/10/2026", A_TERCEROS, -13000),
                               ("21/10/2026", A_TERCEROS, -13000)]))
    assert "Coinciden 2" in r.texto and "puede ser" not in r.texto
    _p(db, "ok")
    assert sorted(x for (x,) in _q(db, "SELECT transaccion_id FROM emparejamientos "
                                       "WHERE rol = 'mismo'")) == [a, b]


def test_un_gasto_cargado_neto_se_reconoce(db):
    """Pagó $60.000 con débito, le devolvieron 2 × $22.500 y cargó $15.000 sin la cuenta."""
    salidas = _cargar(db, date(2026, 10, 20), "Salidas", pasivos=15000)
    r = _mandar(db, _extracto([("20/10/2026", COMPRA.format("PARRILLA INVENTADA"), -60000),
                               ("21/10/2026", TERCEROS, 22500), ("22/10/2026", TERCEROS, 22500)]))
    assert "= Salidas $15.000 (20/10) (lo cargaste neto" in r.texto
    assert r.texto.count("devolución de Salidas $15.000 (20/10): no se carga") == 2
    assert "Sobran" not in r.texto and "Faltan" not in r.texto
    _p(db, "ok")
    assert [(t["id"], t["pasivos"]) for t in _txns(db)] == [(salidas, 15000.0)]


def test_si_no_era_neto_todo_pasa_a_faltar(db):
    _cargar(db, date(2026, 10, 20), "Salidas", pasivos=15000)
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("PARRILLA INVENTADA"), -60000),
                           ("21/10/2026", TERCEROS, 22500), ("22/10/2026", TERCEROS, 22500)]))
    r = _p(db, "1 no")
    assert r.texto.count("¿categoría?") == 3


def test_un_monto_parecido_se_sugiere(db):
    compras = _cargar(db, date(2026, 10, 16 + 4), "Compras", pasivos=29000)
    r = _mandar(db, _extracto([("21/10/2026", COMPRA.format("SUPER INVENTADO"), -29025)]))
    assert f"¿será #{compras} Compras $29.000 (20/10)?" in r.texto
    r = _p(db, f"1 es {compras}, ok")
    assert r.resultado == "lote"
    assert [(t["id"], t["pasivos"]) for t in _txns(db)] == [(compras, 29025.0)]
    assert _q(db, "SELECT rol FROM emparejamientos WHERE transaccion_id = ?", compras) == [
        ("mismo",)]


def test_un_deposito_de_haberes_sugiere_el_ingreso_cargado_a_mano(db):
    """Cobró en efectivo el 20/10 (lo cargó) y lo depositó el 6/11: no son dos ingresos."""
    haberes = _cargar(db, date(2026, 10, 20), "Haberes SBT", ingresos=300000)
    r = _mandar(db, _extracto([("06/11/2026", "DEP.EFVO.AUTOSERVICIO TICKET:  12345", 300000)]))
    assert f"¿será #{haberes} Haberes SBT $300.000 (20/10)?" in r.texto
    r = _p(db, f"1 es {haberes}, ok")
    assert r.resultado == "lote"
    assert [(t["motivo"], t["ingresos"]) for t in _txns(db)] == [("Haberes SBT", 300000.0)]


def test_rechazar_un_emparejamiento_lo_pasa_a_faltar(db):
    _cargar(db, date(2026, 10, 24), "Auto", pasivos=50000.01)
    _mandar(db, _extracto([("27/10/2026", PROPIA, -50000)]))
    r = _p(db, "1 no")                          # el corregido es el 1 de "Revisá"
    assert "→ ¿categoría?" in r.texto


def test_reimportar_no_duplica(db):
    _cargar(db, date(2026, 10, 24), "Auto", pasivos=50000)
    datos = _extracto([("20/10/2026", COMPRA.format("X"), -1000), ("27/10/2026", PROPIA, -50000)])
    _mandar(db, datos)
    _p(db, "1 compras, ok")
    antes = _txns(db)
    r = _mandar(db, datos)
    assert r.resultado == "rechazado" and "Ya tenía todo este extracto" in r.texto
    assert _txns(db) == antes


def test_un_extracto_que_no_empalma_se_rechaza(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000)]))
    _p(db, "1 compras, ok")
    salteado = armar_extracto([("05/11/2026", COMPRA.format("Y"), -2000)], saldo_inicial="1,00")
    r = _mandar(db, salteado)
    assert r.resultado == "rechazado" and "no empalma" in r.texto and "desde el 21/10" in r.texto


def test_el_extracto_siguiente_empalma(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000)]))
    _p(db, "1 compras, ok")
    # El siguiente arranca donde terminó el anterior (con una fila repetida, como pasa).
    siguiente = armar_extracto([("20/10/2026", COMPRA.format("X"), -1000),
                                ("03/11/2026", COMPRA.format("Y"), -2000)],
                               saldo_inicial="153163,01")
    r = _mandar(db, siguiente)
    assert "empalma con lo que ya tenía" in r.texto and "1 movimientos nuevos" in r.texto


# ---------------------------------------------------------------- la regla del corte

def test_la_regla_del_corte(db):
    """Un gasto cargado antes del ajuste que el banco asienta después del corte:
    ya estaba en el ajuste, así que se descuenta de él."""
    _cargar(db, date(2026, 10, 16), "Compras", pasivos=40000, creado_en="2026-10-16 20:00:00")
    saldo_antes = _saldo_app(db)
    r = _mandar(db, _extracto([("19/10/2026", COMPRA.format("SUPER INVENTADO"), -40000)]))
    assert "ya estaba en el ajuste inicial: lo descuento del ajuste" in r.texto
    _p(db, "ok")
    reversion = _q(db, "SELECT motivo, fecha, ingresos FROM transacciones "
                       "WHERE comentario LIKE 'Regla del corte%'")
    assert reversion == [("Ajuste Reconciliación", "2026-10-19", -40000.0)]
    assert _saldo_app(db) == round(saldo_antes - 40000, 2)       # bajó con el banco
    t = totales_mes(db, user_id=UID, hoy=date(2026, 10, 31))
    assert t.gastos == 40000.0                                    # el gasto, una sola vez


def test_un_gasto_cargado_despues_del_ajuste_no_tiene_regla_del_corte(db):
    _cargar(db, date(2026, 10, 18), "Compras", pasivos=40000, creado_en="2026-10-18 22:00:00")
    r = _mandar(db, _extracto([("19/10/2026", COMPRA.format("SUPER INVENTADO"), -40000)]))
    assert "ajuste inicial" not in r.texto


SUBTE = "PAGO EN TRANSPORTE\nSUBTE INVENTADO\n4517XXXX\nA1"


def test_un_gasto_de_antes_del_corte_con_su_fila_no_se_confunde(db):
    """Un pasaje de $1.100 el 15/10 (con su fila del 15/10) y otro el 18/10: el
    del 18 es nuevo, no una regla del corte falsa contra el del 15."""
    _cargar(db, date(2026, 10, 15), "Transportes", pasivos=1100, creado_en="2026-10-15 12:00:00")
    r = _mandar(db, armar_extracto([("15/10/2026", SUBTE, -1100), ("16/10/2026", SUBTE, -500),
                                    ("18/10/2026", SUBTE, -1100)], saldo_inicial=SALDO))
    assert "ajuste inicial" not in r.texto
    assert "Subte Inventado" not in r.texto or "→ Transportes" in r.texto
    _p(db, "ok")
    assert [t["pasivos"] for t in _txns(db) if t["motivo"] == "Transportes"] == [1100.0, 1100.0]


def test_la_guarda_queda_para_el_extracto_siguiente(db):
    """Primero el extracto viejo (solo el ancla); después uno que arranca el 17/10."""
    _cargar(db, date(2026, 10, 15), "Transportes", pasivos=1100, creado_en="2026-10-15 12:00:00")
    _mandar(db, armar_extracto([("15/10/2026", SUBTE, -1100)], saldo_inicial=SALDO))
    _p(db, "ok")
    assert _q(db, "SELECT rol FROM emparejamientos") == [("anterior",)]
    siguiente = armar_extracto([("18/10/2026", SUBTE, -1100)], saldo_inicial="152163,01")
    r = _mandar(db, siguiente)
    assert "ajuste inicial" not in r.texto and "→ Transportes" in r.texto


def test_sin_ajuste_inicial_no_adivina(db):
    db.execute("DELETE FROM transacciones WHERE motivo = 'Ajuste Reconciliación'")
    _cargar(db, date(2026, 10, 16), "Compras", pasivos=40000)
    r = _mandar(db, _extracto([("19/10/2026", COMPRA.format("SUPER INVENTADO"), -40000)]))
    assert r.resultado == "rechazado" and "no encuentro el ajuste inicial" in r.texto


# ---------------------------------------------------------------- devoluciones y bruto

def test_las_devoluciones_de_un_gasto_con_cuenta_no_se_cargan(db):
    """150000-25000*5: se cargan $25.000 y las cinco transferencias son devoluciones."""
    r = _p(db, "20/10, 150000-25000*5, compras", cuando=datetime(2026, 10, 20, 12, tzinfo=ZONA))
    assert r.resultado == "cargado"
    r = _mandar(db, _extracto([("21/10/2026", TERCEROS, 25000)] * 5))
    assert r.texto.count("devolución de Compras $25.000 (20/10): no se carga") == 5
    _p(db, "ok")
    assert [(t["motivo"], t["pasivos"]) for t in _txns(db)] == [("Compras", 25000.0)]


def test_una_sexta_transferencia_ya_no_es_devolucion(db):
    _p(db, "20/10, 150000-25000*5, compras", cuando=datetime(2026, 10, 20, 12, tzinfo=ZONA))
    r = _mandar(db, _extracto([("21/10/2026", TERCEROS, 25000)] * 6))
    assert r.texto.count("devolución de Compras") == 5 and "¿categoría?" in r.texto


def test_un_ingreso_con_cuenta_no_recibe_devoluciones(db):
    """«750000-742000» en Haberes SBT es un ingreso neto, no un gasto compartido (22/12/2026)."""
    r = _p(db, "20/10, +750000-742000, haberes sbt", cuando=datetime(2026, 10, 20, 12, tzinfo=ZONA))
    assert r.resultado == "cargado"
    r = _mandar(db, _extracto([("21/10/2026", TERCEROS, 83332)]))
    assert "devolución de Haberes SBT" not in r.texto
    assert "*Faltan*" in r.texto


def test_el_bruto_se_empareja_con_la_fila_del_banco(db):
    _p(db, "20/10, 60000/3, salidas", cuando=datetime(2026, 10, 20, 12, tzinfo=ZONA))
    r = _mandar(db, _extracto([("21/10/2026", COMPRA.format("PARRILLA INVENTADA"), -60000)]))
    assert "(por lo que pagaste en el momento)" in r.texto
    _p(db, "ok")
    assert [(t["motivo"], t["pasivos"]) for t in _txns(db)] == [("Salidas", 20000.0)]


# ---------------------------------------------------------------- lo que sobra

def test_lo_que_sobra_es_efectivo_salvo_que_digas_tarjeta(db):
    efectivo = _cargar(db, date(2026, 10, 25), "Salidas", pasivos=8000)
    tarjeta = _cargar(db, date(2026, 10, 26), "Compras", pasivos=9000)
    cola = _cargar(db, date(2026, 11, 14), "Salidas", pasivos=500)       # últimos 5 días
    r = _mandar(db, _extracto([("15/11/2026", COMPRA.format("X"), -1000)]))
    assert "Sobran" in r.texto
    assert "Salidas $8.000 (25/10) → efectivo" in r.texto
    assert "1 gasto(s) de los últimos días esperan al próximo extracto" in r.texto
    n_tarjeta = next(l for l in r.texto.splitlines() if "Compras $9.000" in l).split(".")[0]
    _p(db, f"1 compras, {n_tarjeta} tarjeta, ok")
    roles = dict(_q(db, "SELECT transaccion_id, rol FROM emparejamientos "
                        "WHERE banco_fila_id IS NULL"))
    assert roles == {efectivo: "efectivo", tarjeta: "tarjeta"} and cola not in roles


def test_un_pago_tarjeta_cargado_a_mano_no_es_efectivo(db):
    _cargar(db, date(2026, 10, 25), "Pago tarjeta", pasivos=80000)
    r = _mandar(db, _extracto([("15/11/2026", COMPRA.format("X"), -1000)]))
    assert "Pago tarjeta $80.000 (25/10) → sin decidir" in r.texto


def test_venta_divisa_y_su_gasto_no_sobran(db):
    _cargar(db, date(2026, 10, 25), "Venta divisa", ingresos=56600)
    _cargar(db, date(2026, 10, 25), "Viajes", pasivos=56600)
    r = _mandar(db, _extracto([("15/11/2026", COMPRA.format("X"), -1000)]))
    assert "Sobran" not in r.texto


def test_un_efectivo_que_aparece_en_el_banco_deja_de_ser_efectivo(db):
    gasto = _cargar(db, date(2026, 10, 25), "Salidas", pasivos=8000)
    _mandar(db, _extracto([("15/11/2026", COMPRA.format("X"), -1000)]))
    _p(db, "1 compras, ok")                         # el de Salidas quedó como efectivo
    siguiente = armar_extracto([("15/11/2026", COMPRA.format("X"), -1000),
                                ("16/11/2026", COMPRA.format("BAR"), -8000)],
                               saldo_inicial="153163,01")
    # Fuera de la ventana (25/10 vs 16/11) no se empareja: queda como efectivo.
    assert "Coinciden" not in _mandar(db, siguiente).texto
    _p(db, "cancelar")
    db.execute("UPDATE transacciones SET fecha = '2026-11-14' WHERE id = ?", (gasto,))
    r = _mandar(db, siguiente)
    assert "Coinciden 1" in r.texto
    _p(db, "ok")
    assert _q(db, "SELECT rol, era_efectivo FROM emparejamientos WHERE transaccion_id = ?",
              gasto) == [("mismo", 1)]


# ---------------------------------------------------------------- cada gasto una sola vez

def test_cada_gasto_una_sola_vez(db):
    """El escenario mezclado: gasto por WhatsApp y su fila, devoluciones contra el
    bruto, la regla del corte y un reimporte. Ningún gasto queda dos veces."""
    _cargar(db, date(2026, 10, 16), "Compras", pasivos=40000, creado_en="2026-10-16 20:00:00")
    _cargar(db, date(2026, 10, 24), "Auto", pasivos=50000)
    _p(db, "25/10, 150000-25000*5, salidas", cuando=datetime(2026, 10, 25, 12, tzinfo=ZONA))
    datos = _extracto([
        ("19/10/2026", COMPRA.format("SUPER INVENTADO"), -40000),     # regla del corte
        ("26/10/2026", COMPRA.format("PARRILLA INVENTADA"), -150000),  # el bruto
        ("26/10/2026", PROPIA, -50000),                                # el Auto
        ("27/10/2026", TERCEROS, 25000), ("27/10/2026", TERCEROS, 25000),
        ("28/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -7000),  # nuevo
    ])
    _mandar(db, datos)
    assert _p(db, "1 compras, ok").resultado == "lote"
    assert _mandar(db, datos).resultado == "rechazado"                # reimporte: nada
    gastos = sorted((t["motivo"], t["pasivos"]) for t in _txns(db) if t["pasivos"] > 0)
    assert gastos == [("Auto", 50000.0), ("Compras", 7000.0), ("Compras", 40000.0),
                      ("Salidas", 25000.0)]


# ---------------------------------------------------------------- deshacer

def test_deshacer_un_extracto_vuelve_todo_atras(db):
    auto = _cargar(db, date(2026, 10, 24), "Auto", pasivos=50000.01)
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000),
                           ("27/10/2026", PROPIA, -50000)]))
    _p(db, "1 compras, ok")
    r = _p(db, "deshacer", cuando=AHORA + timedelta(minutes=5))
    assert r.resultado == "deshecho" and "volví a como estaban 1" in r.texto
    assert [(t["id"], t["pasivos"]) for t in _txns(db)] == [(auto, 50000.01)]
    for tabla in ("banco_filas", "emparejamientos", "reglas_comercio", "saldos_declarados"):
        assert db.execute(f"SELECT COUNT(*) FROM {tabla}").fetchone()[0] == 0, tabla
    # Y se puede volver a importar.
    assert _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000)])).resultado == \
        "pendiente"


# ---------------------------------------------------------------- 1/12/2026: respuestas más amables
# El caso real: «Compra Divisa $78.369,52» cargado como uno, y el banco lo trajo en
# dos «Comp. Titulos» ($62.865,01 + $15.504,51). Salía como dos faltantes y un sobrante
# «efectivo» a ciegas.

TITULOS = "COMP. TITULOS / VAL.\nMEP INVENTADO"


def _divisa_partida(db):
    _cargar(db, date(2026, 11, 11), "Compra Divisa", pasivos=78369.52)
    return _mandar(db, _extracto([
        ("11/11/2026", TITULOS, -62865.01), ("11/11/2026", TITULOS, -15504.51)]))


def test_un_gasto_que_el_banco_partio_en_dos_filas_se_reconoce(db):
    r = _divisa_partida(db)
    assert "suman justo" in r.texto and "es parte de lo que cargaste" in r.texto
    assert "Faltan" not in r.texto and "Sobran" not in r.texto
    r = _p(db, "ok")
    assert r.resultado == "lote" and "emparejé 1" in r.texto
    assert [(t["motivo"], t["pasivos"]) for t in _txns(db)] == [("Compra Divisa", 78369.52)]
    assert sorted(x[0] for x in _q(db, "SELECT rol FROM emparejamientos")) == ["mismo", "suma"]
    # La próxima vez ya no es candidato a nada.
    assert _q(db, "SELECT COUNT(*) FROM emparejamientos WHERE rol = 'suma'") == [(1,)]


def test_rechazar_la_suma_devuelve_las_dos_filas_a_faltantes(db):
    _divisa_partida(db)
    r = _p(db, "1 no")
    assert r.resultado == "pendiente" and r.texto.count("¿categoría?") == 2
    assert "Faltan" in r.texto and "Comp. Titulos" in r.texto


def test_un_parecido_de_otra_categoria_no_se_sugiere(db):
    """«¿será #N Servicios $63.000?» para una compra de títulos: no."""
    _cargar(db, date(2026, 11, 11), "Servicios", pasivos=63000)
    r = _mandar(db, _extracto([("11/11/2026", TITULOS, -62865.01)]))
    assert "¿será" not in r.texto and "→ Inversiones" in r.texto


def test_un_sobrante_que_nunca_es_efectivo_se_pregunta_y_el_ok_espera(db):
    _cargar(db, date(2026, 10, 20), "Compra Divisa", pasivos=5000)
    _cargar(db, date(2026, 10, 20), "Compras", pasivos=3000)
    r = _mandar(db, _extracto([("30/10/2026", COMPRA.format("OTRO"), -100)]))
    assert "Compra Divisa $5.000 (20/10) → sin decidir" in r.texto
    assert "Compras $3.000 (20/10) → efectivo" in r.texto
    assert "👉 1 sin decidir" in r.texto and "*sobrantes efectivo*" in r.texto
    r = _p(db, "1 compras, ok")
    assert r.resultado == "pendiente" and "Antes del ok" in r.texto
    assert "Compra Divisa $5.000" in r.texto
    r = _p(db, "sobrantes efectivo, ok")
    assert r.resultado == "lote"
    assert sorted(x[0] for x in _q(db, "SELECT rol FROM emparejamientos")) == [
        "efectivo", "efectivo", "origen"]


def test_muchos_sobrantes_se_resumen_y_ver_sobrantes_los_muestra(db):
    for dia in range(1, 9):
        _cargar(db, date(2026, 10, 18 + dia % 5), "Compras", pasivos=1000 + dia)
    r = _mandar(db, _extracto([("31/10/2026", COMPRA.format("OTRO"), -100)]))
    assert "Y otros 8 que doy por efectivo" in r.texto and "1001" not in r.texto
    r = _p(db, "ver sobrantes")
    assert r.resultado == "pendiente" and "Compras $1.001" in r.texto
    assert "Y otros" not in r.texto


def test_el_pago_de_tarjeta_que_ya_cargaste_a_mano_no_espera_resumen(db):
    r = _mandar(db, _extracto([("25/10/2026", "PAGO TARJETA VISA\nOPERACION 1", -80000)]))
    assert "1. ⏳ Esperando el resumen" in r.texto and "*1 ya cargado*" in r.texto
    r = _p(db, "1 ya cargado, ok")
    assert r.resultado == "lote"
    assert _q(db, "SELECT estado FROM banco_filas WHERE tipo = 'PAGO TARJETA VISA'") == [
        ("cargada_a_mano",)]
    from places.finanzas.core import saldos
    assert saldos.deberia_tener(db, user_id=UID, wid=1)["esperando"] == 0


def test_un_numero_que_no_existe_se_dice_con_claridad(db):
    _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000)]))
    r = _p(db, "1 compras, 9 no")
    # 9 está fuera de la propuesta: no es respuesta válida si empieza así, y 1 sí.
    assert r.resultado == "pendiente"


def test_el_pie_usa_los_numeros_de_esta_propuesta(db):
    r = _mandar(db, _extracto([("20/10/2026", COMPRA.format("X"), -1000)]))
    assert "*1 salidas* (esa categoría) · *1 no* (no se carga)" in r.texto


# Cómo se leen las respuestas por bloques (1/12/2026).

@pytest.mark.parametrize("texto, esperado", [
    ("del 38 al 40 efectivo", ((38, "efectivo"), (39, "efectivo"), (40, "efectivo"))),
    ("38-39 tarjeta", ((38, "tarjeta"), (39, "tarjeta"))),
    ("5 y 7 no", ((5, "no"), (7, "no"))),
    ("sacá el 5 y el 7", ((5, "no"), (7, "no"))),
    ("sobrantes efectivo", ((0, "efectivo"),)),
    ("los sobrantes son efectivo", ((0, "efectivo"),)),
    ("todos efectivo", ((0, "efectivo"),)),
    ("ver sobrantes", ((-1, "ver"),)),
    ("3 salidas, 5 y 6 no", ((3, "salidas"), (5, "no"), (6, "no"))),
])
def test_respuestas_por_bloques(texto, esperado):
    from places.finanzas.core.comandos import _leer_respuesta_lote
    r = _leer_respuesta_lote(texto, 56)
    assert r is not None and r.correcciones == esperado


def test_lo_que_no_es_una_respuesta_sigue_siendo_otra_cosa():
    from places.finanzas.core.comandos import _leer_respuesta_lote
    assert _leer_respuesta_lote("2.500 super", 56) is None
    assert _leer_respuesta_lote("del 3 al 90 efectivo", 56) is None         # se pasa de la lista
    assert _leer_respuesta_lote("sobrantes efectivo", 56, sobrantes=False) is None
    assert _leer_respuesta_lote("evento: viernes, 3 cumpleaños", 56, parcial=True) is None


# ---------------------------------------------------------------- agrupar lo que falta (1/12/2026)

CMORRES = COMPRA.format("MERPAGO*CMORRES")


def test_un_comercio_chico_se_sugiere_como_compras_y_no_aprende(db):
    r = _mandar(db, _extracto([("20/10/2026", COMPRA.format("KIOSCO DE LA UBA"), -17600)]))
    assert "→ Compras  ← sugerido" in r.texto
    assert _p(db, "ok").resultado == "lote"
    assert [t["motivo"] for t in _txns(db)] == ["Compras"]
    # Se pregunta cada vez: lo sugerido no queda como regla (Franco, 1/12/2026).
    assert _q(db, "SELECT COUNT(*) FROM reglas_comercio") == [(0,)]


def test_un_comercio_grande_se_pregunta(db):
    r = _mandar(db, _extracto([("20/10/2026", COMPRA.format("UNIVERSIDAD INVENTADA"), -741061)]))
    assert "→ ¿categoría?" in r.texto and "sugerido" not in r.texto
    # La UBA se descuenta de Haberes SBT: un débito en categoría de ingreso la resta.
    assert _p(db, "1 haberes sbt, ok").resultado == "lote"
    assert [(t["motivo"], t["pasivos"], t["ingresos"]) for t in _txns(db)] == [
        ("Haberes SBT", 0.0, -741061.0)]


def test_lo_que_falta_sale_agrupado_y_el_mismo_comercio_queda_junto(db):
    r = _mandar(db, _extracto([
        ("20/10/2026", CMORRES, -90000), ("21/10/2026", COMPRA.format("BAR INVENTADO"), -5000),
        ("22/10/2026", CMORRES, -60000), ("23/10/2026", A_TERCEROS, -30000)]))
    t = r.texto
    assert t.index("— Compras con débito —") < t.index("— Otros pagos")
    # BAR primero (orden alfabético), y los dos de CMORRES seguidos.
    assert t.index("BAR INVENTADO") < t.index("MERPAGO*CMORRES $90.000") < t.index(
        "MERPAGO*CMORRES $60.000") < t.index("PLOMERO INVENTADO")
    # Se contestan de una vez, y MERPAGO tampoco aprende.
    assert _p(db, "del 2 al 3 salidas, 4 auto, ok").resultado == "lote"
    assert _q(db, "SELECT COUNT(*) FROM reglas_comercio WHERE comercio LIKE 'MERPAGO%'") == [(0,)]


def test_las_transferencias_que_entran_se_sugieren_como_devolucion_de_las_compras(db):
    r = _mandar(db, _extracto([
        ("24/10/2026", CMORRES, -250000),
        ("24/10/2026", TERCEROS, 30000), ("24/10/2026", TERCEROS, 30000),
        ("27/10/2026", TERCEROS, 2410000)]))                 # los haberes: no es devolución
    t = r.texto
    assert t.count("← sugerido: devolución de las compras") == 2
    assert "$2.410.000 → ¿categoría?" in t
    assert _p(db, "4 haberes sbt, ok").resultado == "lote"
    montos = sorted((x["motivo"], x["pasivos"], x["ingresos"]) for x in _txns(db))
    assert montos == [("Haberes SBT", 0.0, 2410000.0), ("Salidas", -30000.0, 0.0),
                      ("Salidas", -30000.0, 0.0), ("Salidas", 250000.0, 0.0)]


def test_los_merpago_son_compras_y_los_cmorres_grandes_son_salidas(db):
    r = _mandar(db, _extracto([
        ("20/10/2026", COMPRA.format("MERPAGO*RAFFAELE"), -50000),
        ("21/10/2026", COMPRA.format("MERPAGO*OTRO"), -180000),        # grande, pero MERPAGO
        ("22/10/2026", COMPRA.format("MERPAGO*CMORRES"), -72330.6),
        ("23/10/2026", COMPRA.format("MERPAGO*CMORRES"), -253105.1)]))
    t = r.texto
    assert "RAFFAELE $50.000 → Compras" in t and "MERPAGO*OTRO $180.000 → Compras" in t
    assert "CMORRES $72.330,60 → Compras" in t and "CMORRES $253.105,10 → Salidas" in t


def test_la_devolucion_resta_de_la_categoria_de_la_compra_que_reparte(db):
    _mandar(db, _extracto([
        ("24/10/2026", COMPRA.format("MERPAGO*CMORRES"), -253105.1),
        ("24/10/2026", TERCEROS, 30000), ("24/10/2026", TERCEROS, 30000)]))
    r = _p(db, "ok")
    assert r.resultado == "lote"
    assert sorted((t["motivo"], t["pasivos"]) for t in _txns(db)) == [
        ("Salidas", -30000.0), ("Salidas", -30000.0), ("Salidas", 253105.1)]


def test_el_saldo_se_mueve_exactamente_lo_que_se_movio_la_caja(db):
    """Franco (1/12/2026): ninguna de estas ayudas puede cambiar el saldo real.

    Cada fila que se carga mueve la app lo mismo que movió la caja (UBA descontada de
    Haberes SBT, devoluciones, comercios sugeridos), lo que ya estaba cargado no se
    mueve (la suma de dos filas, el pago de la tarjeta ya cargado a mano) y lo interno
    ni se toca."""
    from places.finanzas.core.metrics import saldo_cuenta_corriente
    _cargar(db, date(2026, 11, 11), "Compra Divisa", pasivos=78369.52)
    antes = saldo_cuenta_corriente(db, user_id=UID)
    _mandar(db, _extracto([
        ("11/11/2026", TITULOS, -62865.01), ("11/11/2026", TITULOS, -15504.51),   # = la divisa
        ("11/11/2026", COMPRA.format("UNIVERSIDAD INVENTADA"), -741061),
        ("12/11/2026", COMPRA.format("MERPAGO*CMORRES"), -253105.1),
        ("12/11/2026", COMPRA.format("MERPAGO*RAFFAELE"), -50000),
        ("13/11/2026", TERCEROS, 30000), ("13/11/2026", TERCEROS, 30000),
        ("14/11/2026", FIMA, -50000),
        ("15/11/2026", "PAGO TARJETA VISA\nOPERACION 1", -447209.07)]))
    assert _p(db, "ok").resultado == "pendiente"                       # falta la UBA
    r = _p(db, "3 haberes sbt, 8 ya cargado")
    assert r.resultado == "pendiente" and "💰 Saldo de la app" in r.texto
    from places.finanzas.core import conciliacion, lotes
    prometido = conciliacion.efecto_en_saldo(
        lotes.vigente(db, workspace_id=1, ahora=AHORA).propuesta)
    r = _p(db, "ok")
    assert r.resultado == "lote", r.texto
    cargado = sum(m for (m,) in _q(db, "SELECT monto FROM banco_filas WHERE estado = 'cargada'"))
    despues = saldo_cuenta_corriente(db, user_id=UID)
    assert round(despues - antes, 2) == round(cargado / 100, 2)
    # Y lo que la propuesta le avisó a Franco es justo lo que pasó.
    assert round((despues - antes) * 100) == prometido
    # Y cada una de esas filas movió la app exactamente lo que movió la caja.
    for monto, ingresos, pasivos in _q(
            db, "SELECT b.monto, t.ingresos, t.pasivos FROM emparejamientos e "
                "JOIN banco_filas b ON b.id = e.banco_fila_id "
                "JOIN transacciones t ON t.id = e.transaccion_id WHERE e.rol = 'origen'"):
        assert round(ingresos - pasivos, 2) == round(monto / 100, 2)
    assert _q(db, "SELECT estado FROM banco_filas WHERE tipo = 'PAGO TARJETA VISA'") == [
        ("cargada_a_mano",)]


def test_lo_que_ya_cargaste_a_mano_se_marca_y_el_saldo_no_cambia(db):
    """Franco (1/12/2026): el saldo de la app es el real; lo que ya cargó no se duplica."""
    from places.finanzas.core.metrics import saldo_cuenta_corriente
    antes = saldo_cuenta_corriente(db, user_id=UID)
    r = _mandar(db, _extracto([("20/10/2026", A_TERCEROS, -30000),
                               ("21/10/2026", A_TERCEROS, -5000)]))
    assert "💰 Saldo de la app" in r.texto and "-$35.000" in r.texto
    r = _p(db, "del 1 al 2 ya cargado")
    assert "ya lo cargaste a mano: no se carga" in r.texto and "Esto no lo cambia ✔" in r.texto
    assert _p(db, "ok").resultado == "lote"
    assert saldo_cuenta_corriente(db, user_id=UID) == antes
    assert sorted(x[0] for x in _q(db, "SELECT estado FROM banco_filas WHERE tipo LIKE 'TRANSF%'")
                  ) == ["cargada_a_mano", "cargada_a_mano"]


def test_los_haberes_de_la_fundacion_cargados_el_mes_siguiente_son_el_mismo(db):
    """El depósito del 27/10 lo cargó Franco el 2/11 (cuenta para el mes siguiente)."""
    db.execute("INSERT INTO categorias (motivo, grupo, user_id, workspace_id) "
               "SELECT 'Haberes Fundación', 'Ingreso', 1, workspace_id FROM categorias LIMIT 1")
    _cargar(db, date(2026, 11, 2), "Haberes Fundación", ingresos=2410000)
    r = _mandar(db, _extracto([("27/10/2026", TERCEROS, 2410000)]))
    assert "Coinciden 1" in r.texto and "Faltan" not in r.texto


def test_un_sobrante_que_es_un_pago_del_banco_ya_cargado_no_cuenta_como_efectivo(db):
    from places.finanzas.core import saldos
    cargado = _cargar(db, date(2026, 10, 20), "Compras", pasivos=7000)
    _mandar(db, _extracto([("20/10/2026", A_TERCEROS, -7100), ("30/10/2026", COMPRA.format("X"), -100)]))
    assert _p(db, "1 ya cargado, 3 banco, sobrantes banco, 2 ya cargado").resultado == "pendiente"
    assert _p(db, "ok").resultado == "lote"
    assert _q(db, "SELECT rol FROM emparejamientos WHERE transaccion_id = ?", cargado) == [("banco",)]
    contar, marcar, _ = saldos._efectivo_a_contar(db, 1, date(2026, 10, 17), None, date(2026, 11, 1))
    assert cargado not in marcar and all(c["id"] != cargado for c in contar)


# ---------------------------------------------------------------- filas repetidas (M27)

#: Una ida y vuelta doble en el día: las filas 1 y 3 (y la 2 y 4) comparten fecha,
#: monto y saldo. Caso real del 14/12/2026 (transferencia, FIMA, FIMA, extracción).
IDA_Y_VUELTA = [("21/10/2026", TERCEROS, 1000), ("21/10/2026", FIMA, -1000),
                ("21/10/2026", "RESCATE FIMA\nFIMA PREMIUM CLASE A", 1000),
                ("21/10/2026", COMPRA.format("FERRETERIA INVENTADA"), -1000)]


def _cargar_extracto(db, movimientos):
    r = _mandar(db, _extracto(movimientos))
    assert r.resultado == "pendiente", r.texto
    faltan = [it["n"] for it in _propuesta(db)["items"] if it["clase"] == "falta"]
    r = _p(db, ", ".join(f"{n} compras" for n in faltan) + ", ok" if faltan else "ok")
    assert r.resultado == "lote", r.texto


def _propuesta(db):
    return json.loads(db.execute(
        "SELECT propuesta FROM lotes WHERE estado = 'propuesto'").fetchone()[0])


def _filas_banco(db):
    return _q(db, "SELECT monto, saldo, repeticion FROM banco_filas ORDER BY orden")


def test_dos_filas_iguales_en_el_dia_se_cargan_y_no_se_duplican(db):
    _cargar_extracto(db, IDA_Y_VUELTA)
    assert [f[2] for f in _filas_banco(db)] == [0, 0, 1, 1]
    assert "Ya tenía todo" in _mandar(db, _extracto(IDA_Y_VUELTA)).texto


def test_sin_las_gemelas_guardadas_un_dia_posterior_solo_propone_lo_nuevo(db):
    """Producción el 22/12: las dos primeras del 14/12 no se guardaron."""
    despues = [("22/10/2026", COMPRA.format("VERDULERIA INVENTADA"), -500)]
    _cargar_extracto(db, IDA_Y_VUELTA + despues)
    db.execute("DELETE FROM banco_filas WHERE fecha = '2026-10-21' "
               "AND tratamiento != 'fima'")
    assert "Ya tenía todo" in _mandar(db, _extracto(IDA_Y_VUELTA + despues)).texto
    nuevo = [("23/10/2026", COMPRA.format("PANADERIA INVENTADA"), -300)]
    r = _mandar(db, _extracto(IDA_Y_VUELTA + despues + nuevo))
    assert [f["monto"] for f in _propuesta(db)["filas"]] == [-30000], r.texto


def test_un_extracto_cortado_a_mitad_del_dia_suma_la_repetida(db):
    _cargar_extracto(db, IDA_Y_VUELTA[:2])
    _cargar_extracto(db, IDA_Y_VUELTA)
    assert [f[2] for f in _filas_banco(db)] == [0, 0, 1, 1]


def test_deshacer_un_extracto_con_filas_repetidas(db):
    _cargar_extracto(db, IDA_Y_VUELTA)
    _p(db, "deshacer")
    assert _filas_banco(db) == []
