"""`controles`: cobros repetidos, aumentos y cargos del banco. Solo lee. Nombres inventados."""

from __future__ import annotations

from datetime import date, datetime

import pytest

import core.db as core_db
from core.context import set_current_workspace_id
from core.db import connect, init_db
from places.finanzas.core import controles, lenguaje, lotes, tarjetas
from places.finanzas.core.comandos import AYUDA, ZONA, procesar
from places.finanzas.core.controles import (Cobro, Servicio, agrupar_repetidos, concepto,
                                            revisar_cargos, revisar_servicio)
from places.finanzas.core.resumen_tarjeta import Consumo, Linea
from tests.test_tarjetas import _resumen

UID = 1
AHORA = datetime(2026, 12, 22, 12, tzinfo=ZONA)
HOY = AHORA.date()


@pytest.fixture()
def db(tmp_path, monkeypatch):
    ruta = tmp_path / "finanzas.db"
    monkeypatch.setenv("DB_PATH", str(ruta))
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")
    init_db(ruta)
    conn = connect(ruta)
    conn.execute("INSERT OR IGNORE INTO usuarios (id, username, fullname) "
                 "VALUES (1, 'franco', 'Franco')")
    set_current_workspace_id(None)
    yield conn
    set_current_workspace_id(None)
    conn.close()


def _wid(conn):
    from core.workspaces import resolve_workspace_id
    return resolve_workspace_id(conn, UID)


def _fila(conn, fecha, monto, comercio=None, tipo="COMPRA DEBITO", tratamiento="gasto", wid=None):
    n = conn.execute("SELECT COUNT(*) FROM banco_filas").fetchone()[0] + 1
    conn.execute(
        "INSERT INTO banco_filas (workspace_id, orden, fecha, monto, saldo, tipo, comercio, "
        "tratamiento, estado) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'cargada')",
        (wid or _wid(conn), n, fecha, monto, 1000 + n, tipo, comercio, tratamiento))


def _guardar(conn, resumen):
    conn.execute(
        "INSERT INTO resumenes (workspace_id, tarjeta, cierre, vencimiento, total_pesos, "
        "total_dolares, detalle, estado, guardado_en) VALUES (?, ?, ?, ?, 0, 0, ?, 'desarmado', '')",
        (_wid(conn), resumen.tarjeta, resumen.cierre.isoformat(),
         resumen.vencimiento.isoformat(), tarjetas._a_json(resumen)))


def _controles(conn):
    r = procesar(conn, "controles", user_id=UID, ahora=AHORA)
    assert r.resultado == "consulta"
    return r.texto


def _repetidos(texto):
    return [r for r in texto.split("*Servicios y suscripciones*")[0].splitlines() if "⚠️" in r]


# ------------------------------------------------------------------ cobros repetidos

def _cobro(dia, pesos=1000, comercio="Bar"):
    return Cobro(date(2026, 12, dia), comercio, pesos, 0, "débito")


def test_hasta_tres_dias_si_cuatro_no():
    assert len(agrupar_repetidos([_cobro(1), _cobro(4)])) == 1
    assert agrupar_repetidos([_cobro(1), _cobro(5)]) == []


def test_tres_iguales_son_un_solo_aviso():
    [grupo] = agrupar_repetidos([_cobro(3), _cobro(1), _cobro(2)])
    assert [c.fecha.day for c in grupo] == [1, 2, 3]


def test_otro_monto_u_otro_comercio_no():
    assert agrupar_repetidos([_cobro(1), _cobro(1, 1001), _cobro(1, comercio="Kiosco")]) == []


def test_el_cobro_repetido_de_la_caja(db):
    _fila(db, "2026-12-10", -2800000, "BAR INVENTADO")
    _fila(db, "2026-12-12", -2800000, "BAR INVENTADO")
    assert _repetidos(_controles(db)) == [
        "  ⚠️ BAR INVENTADO: 2 veces $28.000 (débito, 10/12 y 12/12)"]


def test_los_viajes_no_se_avisan(db):
    for _ in range(2):
        _fila(db, "2026-12-10", -130000, "SUBTE", tipo="PAGO EN TRANSPORTE")
    assert _repetidos(_controles(db)) == []


def test_lo_que_el_comercio_devolvio_no_se_avisa(db):
    _fila(db, "2026-12-10", -2800000, "BAR INVENTADO")
    _fila(db, "2026-12-10", -2800000, "BAR INVENTADO")
    _fila(db, "2026-12-14", 2800000, "BAR INVENTADO", tipo="DEVOLUCION",
          tratamiento="desconocido")
    assert _repetidos(_controles(db)) == []


def test_una_transferencia_que_entra_no_salda_un_cobro(db):
    _fila(db, "2026-12-10", -2800000, "ANA")
    _fila(db, "2026-12-10", -2800000, "ANA")
    _fila(db, "2026-12-11", 2800000, "ANA", tipo="TRANSFERENCIA DE TERCEROS",
          tratamiento="terceros")
    assert len(_repetidos(_controles(db))) == 1


def test_lo_viejo_no_se_repite_en_cada_consulta(db):
    _fila(db, "2026-10-19", -2800000, "BAR INVENTADO")
    _fila(db, "2026-10-19", -2800000, "BAR INVENTADO")
    assert _repetidos(_controles(db)) == []


def test_las_cuotas_de_una_compra_no_son_cobros_repetidos(db):
    compra = date(2026, 12, 1)
    for cierre, cuota in ((date(2026, 11, 26), "01/03"), (date(2026, 12, 20), "02/03")):
        _guardar(db, _resumen(cierre=cierre, consumos=[
            Consumo(compra, "TIENDA", 500000, 0, cuota, "3017")]))
    assert _repetidos(_controles(db)) == []


def test_la_misma_cuota_dos_veces_en_el_resumen_si(db):
    c = Consumo(date(2026, 12, 1), "TIENDA", 500000, 0, "01/03", "3017")
    _guardar(db, _resumen(cierre=date(2026, 12, 20), consumos=[c, c]))
    assert _repetidos(_controles(db)) == ["  ⚠️ TIENDA: 2 veces $5.000 (VISA, 01/12 y 01/12)"]


def test_los_dolares_se_comparan_en_dolares(db):
    dia = date(2026, 12, 1)
    _guardar(db, _resumen(cierre=date(2026, 12, 20), consumos=[
        Consumo(dia, "NUBE A1 USD", 0, 1999), Consumo(dia, "NUBE B2 USD", 0, 1999),
        Consumo(dia, "NUBE C3 USD", 0, 500)]))
    assert _repetidos(_controles(db)) == ["  ⚠️ NUBE: 2 veces USD 19,99 (VISA, 01/12 y 01/12)"]


# ------------------------------------------------------------------ cargos del banco

def test_el_concepto_no_lleva_la_base():
    assert concepto("IVA RG 4240 21%( 30824,58)") == concepto("IVA RG 4240 21%( 40083,96)") \
        == "IVA RG 4240 21%"


def test_aumento_desde_el_cinco_por_ciento():
    assert "⚠️" in revisar_cargos({"COMISION CUENTA": 10500}, {"COMISION CUENTA": 10000})[0]
    assert "⚠️" not in revisar_cargos({"COMISION CUENTA": 10499}, {"COMISION CUENTA": 10000})[0]


def test_nuevo_solo_si_hay_con_que_comparar():
    assert "no estaba" in revisar_cargos({"COMISION CUENTA": 1}, {})[0]
    assert "⚠️" not in revisar_cargos({"COMISION CUENTA": 1}, None)[0]


def test_los_impuestos_del_consumo_no_se_avisan_y_los_intereses_siempre():
    actual = {"IVA RG 4240 21%": 900, "COMISION Y DERECHOS DE MERCADO COMPRA": 800,
              "INTERESES PUNITORIOS": 700}
    avisos = revisar_cargos(actual, {"INTERESES PUNITORIOS": 700})
    assert [("⚠️" in r) for r in avisos] == [False, False, True]


def test_la_caja_compara_con_el_mes_anterior(db):
    _fila(db, "2026-10-19", -100, "BAR")
    _fila(db, "2026-11-10", -100000, tipo="COMISION MANTENIMIENTO")
    _fila(db, "2026-12-10", -120000, tipo="COMISION MANTENIMIENTO")
    _fila(db, "2026-12-10", 500, tipo="INTERES CAPITALIZADO", tratamiento="ingreso")
    texto = _controles(db)
    assert "⚠️ COMISION MANTENIMIENTO: $1.200 (subió, antes $1.000)" in texto
    assert "INTERES CAPITALIZADO" not in texto


def test_un_primer_mes_por_la_mitad_no_sirve_de_vara(db):
    _fila(db, "2026-11-19", -100, "BAR")
    _fila(db, "2026-12-10", -120000, tipo="COMISION MANTENIMIENTO")
    texto = _controles(db)
    assert "sin período anterior para comparar" in texto and "⚠️" not in texto


def test_la_tarjeta_compara_con_el_resumen_anterior(db):
    _guardar(db, _resumen())
    _guardar(db, _resumen(cierre=date(2026, 11, 26), cargos=[
        Linea(date(2026, 11, 26), "IVA RG 4240 21%( 9000,00)", 900000, 0),
        Linea(date(2026, 11, 26), "COMISION RENOVACION", 100000, 0)]))
    texto = _controles(db)
    assert "• IVA RG 4240 21%: $9.000" in texto
    assert "⚠️ COMISION RENOVACION: $1.000 (no estaba el período anterior)" in texto
    assert "VISA hasta el cierre del 26/11" in texto


# ------------------------------------------------------------------ servicios que aumentan

def _servicio(*pagos):
    return revisar_servicio(Servicio("LUZ", [(date(2026, m, d), c) for m, d, c in pagos], HOY))


def _servicios(texto):
    return texto.split("*Servicios y suscripciones*")[1].split("*Cargos del banco*")[0]


@pytest.mark.parametrize("mes", [11, 9])
def test_aviso_desde_el_cinco_justo_contra_un_mes_y_contra_tres(mes):
    assert _servicio((mes, 10, 10000), (12, 10, 10500))[0]
    assert not _servicio((mes, 10, 10000), (12, 10, 10499))[0]


def test_de_a_poco_tambien_se_ve():
    aviso, renglon = _servicio((9, 7, 9170000), (10, 6, 9530000), (11, 6, 9530000),
                               (12, 9, 9940000))
    assert aviso and "+4,3% en un mes, +8,4% en tres meses" in renglon


def test_dos_pagos_en_el_mismo_mes_calendario_se_comparan():
    assert _servicio((11, 1, 10000), (11, 30, 11000))[0]


def test_dos_pagos_seguidos_no_se_comparan():
    aviso, renglon = _servicio((11, 10, 10000), (12, 1, 20000), (12, 10, 90000))
    assert not aviso and "no lo comparo" in renglon


def test_sin_pago_anterior_lo_dice():
    assert "sin un pago anterior" in _servicio((12, 10, 10000))[1]


def test_los_servicios_de_la_caja_y_no_debin_ni_transferencias(db):
    for tipo, comercio in (("PAGO DE SERVICIOS", "TELEFONO"), ("DEBITO DEBIN RECURRENTE", None),
                           ("TRANSFERENCIA A TERCEROS", "LINK")):
        _fila(db, "2026-11-10", -100000, comercio, tipo=tipo)
        _fila(db, "2026-12-10", -200000, comercio, tipo=tipo)
    renglones = [r for r in _servicios(_controles(db)).splitlines() if r.startswith("  ")]
    assert renglones == ["  ⚠️ TELEFONO: $2.000 (+100,0% en un mes)"]


def test_un_servicio_que_se_dejo_de_pagar_no_se_avisa(db):
    _fila(db, "2026-09-10", -100000, "GIMNASIO", tipo="DEB. AUTOM. DE SERV.")
    _fila(db, "2026-10-10", -200000, "GIMNASIO", tipo="DEB. AUTOM. DE SERV.")
    _fila(db, "2026-12-20", -100, "BAR")
    assert "GIMNASIO" not in _controles(db)


def _regla(conn, comercio, motivo="Servicios"):
    conn.execute("INSERT INTO reglas_comercio (workspace_id, tipo, comercio, motivo) "
                 "VALUES (?, 'TARJETA VISA', ?, ?)", (_wid(conn), comercio, motivo))


def _dos_resumenes(conn, antes, despues):
    _guardar(conn, _resumen(cierre=date(2026, 10, 29), consumos=[antes]))
    _guardar(conn, _resumen(cierre=date(2026, 11, 26), consumos=[despues]))


def test_la_suba_del_dolar_no_es_un_aumento_y_el_nombre_puede_variar(db):
    _regla(db, "NUBE*UNO")
    _dos_resumenes(db, Consumo(date(2026, 10, 15), "NUBE UNO", 2000000, 1999),
                   Consumo(date(2026, 11, 15), "NUBE*UNO", 3000000, 1999))
    texto = _servicios(_controles(db))
    assert "NUBE*UNO: USD 19,99 (igual que hace un mes)" in texto and "⚠️" not in texto


def test_las_cuotas_y_lo_que_no_es_servicio_no_entran(db):
    _regla(db, "SEGURO")
    _regla(db, "NAFTA", "Auto")
    _dos_resumenes(db, Consumo(date(2026, 10, 15), "SEGURO", 100, 0, "01/12"),
                   Consumo(date(2026, 11, 15), "NAFTA", 900, 0))
    assert "No encontré ninguno" in _servicios(_controles(db))


def _pagos_cargados(conn, motivo, *pagos):
    if not conn.execute("SELECT 1 FROM categorias WHERE workspace_id = ? AND motivo = ?",
                        (_wid(conn), motivo)).fetchone():
        conn.execute("INSERT INTO categorias (motivo, grupo, subcategoria, user_id, workspace_id) "
                     "VALUES (?, 'Gasto Fijo', 'Hogar', 1, ?)", (motivo, _wid(conn)))
    for fecha, pesos in pagos:
        conn.execute("INSERT INTO transacciones (fecha, pasivos, motivo, user_id, workspace_id) "
                     "VALUES (?, ?, ?, 1, ?)", (fecha, pesos, motivo, _wid(conn)))


def test_un_gasto_fijo_de_un_pago_por_mes_sale_de_lo_cargado(db):
    _fila(db, "2026-12-20", -100, "BAR")
    _pagos_cargados(db, "Cochera", ("2026-09-07", 91700), ("2026-11-06", 95300),
                    ("2026-12-09", 99400))
    _pagos_cargados(db, "Varios fijos", ("2026-11-06", 10), ("2026-12-01", 20),
                    ("2026-12-09", 99))
    texto = _servicios(_controles(db))
    assert "⚠️ Cochera: $99.400 (+4,3% en un mes, +8,4% en tres meses)" in texto
    assert "Varios fijos" not in texto


# ------------------------------------------------------------------ lo pagado en el año

def test_el_anio_separa_impuestos_y_no_cuenta_lo_que_se_devuelve(db):
    _fila(db, "2026-10-19", -50000, tipo="COMISION Y DERECHOS DE MERCADO")
    _fila(db, "2026-11-10", -7000, tipo="IVA COMISION")
    _fila(db, "2026-11-11", -900000, tipo="PERCEPCION RG 5617", tratamiento="percepcion")
    _guardar(db, _resumen(cierre=date(2026, 11, 26), cargos=[
        Linea(date(2026, 11, 26), "IVA RG 4240 21%( 9000,00)", 900000, 0),
        Linea(date(2026, 11, 26), "INTERESES FINANCIACION", 100000, 0)]))
    texto = _controles(db)
    assert "*Intereses y comisiones de 2026*" in texto
    assert "Caja (desde el 19/10): $500 · impuestos $70" in texto
    assert "VISA (desde el 26/11): $1.000 · impuestos $9.000" in texto


def test_en_enero_sin_datos_nuevos_muestra_el_anio_anterior(db):
    _fila(db, "2026-12-10", -50000, tipo="COMISION CUENTA")
    enero = datetime(2027, 1, 3, 12, tzinfo=ZONA)
    texto = procesar(db, "controles", user_id=UID, ahora=enero).texto
    assert "*Intereses y comisiones de 2026*" in texto and "$500" in texto
    _fila(db, "2027-01-02", -30000, tipo="COMISION CUENTA")
    texto = procesar(db, "controles", user_id=UID, ahora=enero).texto
    assert "*Intereses y comisiones de 2027*" in texto and "Caja (desde el 02/01): $300" in texto


# ------------------------------------------------------------------ el comando

def test_sin_extracto_ni_resumenes_lo_dice(db):
    assert "Todavía no tengo qué controlar" in _controles(db)


def test_no_mira_el_espacio_de_otro(db):
    db.execute("INSERT INTO workspaces (id, kind, nombre) VALUES (99, 'personal', 'Otra')")
    for _ in range(2):
        _fila(db, "2026-12-10", -2800000, "BAR INVENTADO", wid=99)
    assert "Todavía no tengo qué controlar" in _controles(db)


def test_no_escribe_ni_descarta_la_propuesta_abierta(db):
    procesar(db, "2500, super\n1800, cafe", user_id=UID, ahora=AHORA)
    antes = db.total_changes
    _controles(db)
    assert db.total_changes == antes
    assert lotes.vigente(db, workspace_id=_wid(db), ahora=AHORA) is not None
    assert procesar(db, "ok", user_id=UID, ahora=AHORA).resultado == "lote"


def test_es_una_consulta_del_parser_y_esta_en_la_ayuda():
    assert lenguaje.clasificar("Controles", hoy=HOY, cantidad=0) == "consulta"
    assert "controles" in AYUDA
    assert controles.DIAS_REPETIDO == 3
