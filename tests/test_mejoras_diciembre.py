"""Mejoras de diciembre 2026: libro diario con devoluciones, "Sin meta", semáforo,
gasto por categoría sin inversiones y formato argentino."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd
import pytest

from core import db as core_db
from core.context import set_current_user_id
from core.db import connect, init_db
from places.finanzas.helpers import _semaforo as sem
from places.finanzas.helpers._format import fmt_mes_corto, fmt_pct, fmt_usd


# ---------- formato argentino ----------

def test_usd_y_porcentajes_en_formato_argentino():
    assert fmt_usd(505.4) == "USD 505,40"
    assert fmt_usd(1234567.891) == "USD 1.234.567,89"
    assert fmt_usd(None) == "—"
    assert fmt_pct(-9.2) == "-9,2%"
    assert fmt_pct(9.24, signo=True) == "+9,2%"
    assert fmt_pct(1234.5) == "1.234,5%"
    assert fmt_pct(-0.04) == "0,0%"          # sin "-0,0%"
    assert fmt_pct(float("nan")) == "—"


def test_meses_en_espanol():
    assert fmt_mes_corto(pd.Timestamp(2026, 1, 1)) == "Ene 2026"
    assert fmt_mes_corto(date(2026, 4, 9)) == "Abr 2026"
    assert fmt_mes_corto(pd.Timestamp(2026, 8, 1)) == "Ago 2026"


# ---------- semáforo ----------

def test_sin_previsto_no_divide_por_cero():
    assert sem.pct_consumido(500, 0) is None
    assert sem.desvio_pct(500, 0) is None
    assert sem.barra_texto(None) == ""
    assert sem.color_semaforo("Inversion", None) == sem.GRIS


def test_semaforo_de_gastos_es_rojo_si_te_pasas():
    assert sem.color_semaforo("Gasto Fijo", 80) == sem.VERDE
    assert sem.color_semaforo("Gasto Variable", 100) == sem.VERDE
    assert sem.color_semaforo("Gasto Variable", 105) == sem.AMBAR
    assert sem.color_semaforo("Gasto Variable", 130) == sem.ROJO


def test_semaforo_de_ingresos_e_inversion_es_inverso():
    for g in ("Ingreso", "Inversion"):
        assert sem.color_semaforo(g, 120) == sem.VERDE
        assert sem.color_semaforo(g, 90) == sem.AMBAR
        assert sem.color_semaforo(g, 50) == sem.ROJO


def test_barra_texto():
    assert sem.barra_texto(50) == "█████░░░░░ 50%"
    assert sem.barra_texto(250).startswith("██████████ 250%")


def test_tabla_mensual_dice_sin_meta_y_nunca_none_ni_gigantes():
    from places.finanzas.views.mensual import _build_display_df

    df = pd.DataFrame([
        {"motivo": "Venta divisa", "grupo": "Ingreso", "monto_previsto": 0.0,
         "monto_real": 300.0, "desvio_abs": 300.0, "desvio_pct": float("nan")},
        {"motivo": "Compras", "grupo": "Gasto Variable", "monto_previsto": 1000.0,
         "monto_real": 1500.0, "desvio_abs": 500.0, "desvio_pct": 0.5},
        {"motivo": "Inversiones", "grupo": "Inversion", "monto_previsto": 0.0,
         "monto_real": 0.0, "desvio_abs": 0.0, "desvio_pct": float("nan")},
    ])
    tabla, colores = _build_display_df(df, desahorro={"Venta divisa"})
    assert tabla.loc[0, "Desvío %"] == "Sin meta"
    assert tabla.loc[0, "Consumido"] == "Sin meta"
    assert tabla.loc[1, "Desvío %"] == "+50,0%"
    assert colores[1]["Desvío %"] == sem.ROJO                # gasto pasado de 100 %
    assert tabla.loc[2, "Desvío %"] == "Sin meta"
    assert "None" not in tabla.to_string() and "99999" not in tabla.to_string()
    assert len(tabla) == len(df) + 4 and len(colores) == len(tabla)


def test_totales_separan_el_desahorro_sin_tocar_el_ingreso():
    from places.finanzas.views.mensual import _totales

    df = pd.DataFrame([
        {"motivo": "Haberes", "grupo": "Ingreso", "monto_previsto": 100.0, "monto_real": 100.0},
        {"motivo": "Venta divisa", "grupo": "Ingreso", "monto_previsto": 0.0, "monto_real": 40.0},
    ])
    t = _totales(df, {"Venta divisa"})
    assert t["ing_real"] == 140.0                    # el criterio de siempre
    assert t["des_real"] == 40.0
    assert t["ing_gen_real"] == 100.0


# ---------- base sintética ----------

@pytest.fixture()
def base(tmp_path, monkeypatch):
    ruta = tmp_path / "finanzas.db"
    monkeypatch.setenv("DB_PATH", str(ruta))
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")
    init_db(ruta)
    from places.finanzas.core.ingest import init_categorias
    from places.finanzas.core.transactions import insertar_sin_backup
    set_current_user_id(1)
    with connect(ruta) as conn:
        init_categorias(conn, user_id=1)
        hoy = date.today()
        insertar_sin_backup(conn, hoy - timedelta(days=3), "Compras", pasivos=1_000, user_id=1)
        # Devolución: pasivos negativo (convención del proyecto).
        insertar_sin_backup(conn, hoy - timedelta(days=2), "Compras", pasivos=-222_400, user_id=1)
        insertar_sin_backup(conn, hoy - timedelta(days=1), "Inversiones", pasivos=5_000, user_id=1)
    return ruta


def test_libro_diario_la_devolucion_mueve_el_saldo_y_se_muestra(base):
    from places.finanzas.core.diario import libro_diario
    from places.finanzas.views.diario import _monto_firmado

    with connect(base) as conn:
        df = libro_diario(conn, dias=7, user_id=1)
    dev = df[df["pasivos"] < 0].iloc[0]
    assert dev["caja_despues"] == pytest.approx(-1_000 + 222_400)
    assert _monto_firmado(dev["pasivos"]) == "-$222.400,00"   # antes: ""
    assert _monto_firmado(0.0) == ""


def test_libro_diario_con_rango_de_fechas(base):
    from places.finanzas.core.diario import libro_diario

    hoy = date.today()
    with connect(base) as conn:
        df = libro_diario(conn, user_id=1, desde=hoy - timedelta(days=2),
                          hasta=hoy - timedelta(days=2))
    assert list(df["pasivos"]) == [-222_400]
    # El saldo sigue arrastrando la historia aunque el rango sea chico.
    assert df.loc[0, "caja_despues"] == pytest.approx(-1_000 + 222_400)


def test_gasto_por_categoria_sin_inversiones(base):
    from places.finanzas.core.metrics import (
        gasto_por_categoria, load_categorias_full, load_transactions)

    with connect(base) as conn:
        df, cats = load_transactions(conn, user_id=1), load_categorias_full(conn, user_id=1)
    con = gasto_por_categoria(df, cats)
    sin = gasto_por_categoria(df, cats, incluir_inversion=False)
    assert "Inversiones" in set(con["motivo"])
    assert "Inversiones" not in set(sin["motivo"])


# ---------- Inicio: agenda y tareas ----------

def test_la_ubicacion_no_repite_el_titulo():
    from places.inicio.core.semana import ubicacion_para_mostrar as u

    assert u("Oficina", "Oficina") == ""
    assert u("Casa", "Casa, Av. Santa Fe 1234") == ""
    assert u("Dentista", "Av. Santa Fe 1234") == "Av. Santa Fe 1234"
    assert u("Dentista", "") == ""


def test_urgencia_de_las_tareas():
    from places.inicio.core.semana import urgencia_de

    hoy = date(2026, 12, 15)
    assert urgencia_de(None, hoy) == ""
    assert urgencia_de(date(2026, 12, 13), hoy) == "vencida"
    assert urgencia_de(hoy, hoy) == "hoy"
    assert urgencia_de(date(2026, 12, 18), hoy) == "pronto"
    assert urgencia_de(date(2026, 12, 19), hoy) == "normal"


def test_ticks_de_meses_en_espanol():
    from places.finanzas.helpers._graficos import ticks_meses_es

    pos, rot = ticks_meses_es(pd.Timestamp(2023, 1, 5), pd.Timestamp(2026, 12, 9))
    assert rot[0] == "Ene 2023" and all(r[:3] in ("Ene", "Jul") or r[:3] for r in rot)
    assert len(pos) <= 9
    assert not any(m in " ".join(rot) for m in ("Jan", "Apr", "Aug", "Dec"))


# ---------- Transacciones ----------

def test_montos_frecuentes_sin_centavos_raros(base):
    from places.finanzas.core.transactions import (
        insertar_sin_backup, montos_frecuentes_por_motivo)

    with connect(base) as conn:
        for _ in range(3):
            insertar_sin_backup(conn, date.today(), "Compras", pasivos=95_280.12, user_id=1)
        insertar_sin_backup(conn, date.today(), "Compras", pasivos=5_000, user_id=1)
        montos = montos_frecuentes_por_motivo(conn, "Compras", user_id=1)
    assert montos == [5_000.0, 1_000.0]          # el 1.000 de la base; ningún 95.280,12


def test_buscador_de_movimientos(base):
    from places.finanzas.core.transactions import buscar_movimientos, insertar_sin_backup

    hoy = date.today()
    with connect(base) as conn:
        insertar_sin_backup(conn, hoy, "Compras", pasivos=10, comentario="Super Día", user_id=1)
        todos = buscar_movimientos(conn, user_id=1, limit=50)
        assert len(todos) == 4
        assert [t["comentario"] for t in buscar_movimientos(conn, user_id=1, texto="super")] == ["Super Día"]
        assert {t["motivo"] for t in buscar_movimientos(conn, user_id=1, motivos=["Inversiones"])} == {"Inversiones"}
        assert len(buscar_movimientos(conn, user_id=1, desde=hoy, hasta=hoy)) == 1


def test_buscador_trata_porcentaje_y_guion_bajo_como_texto_literal(base):
    from places.finanzas.core.transactions import buscar_movimientos, insertar_sin_backup

    hoy = date.today()
    with connect(base) as conn:
        insertar_sin_backup(conn, hoy, "Compras", pasivos=1, comentario="descuento 100% off", user_id=1)
        insertar_sin_backup(conn, hoy, "Compras", pasivos=1, comentario="descuento 1000 off", user_id=1)
        insertar_sin_backup(conn, hoy, "Compras", pasivos=1, comentario="a_b", user_id=1)
        insertar_sin_backup(conn, hoy, "Compras", pasivos=1, comentario="axb", user_id=1)
        insertar_sin_backup(conn, hoy, "Compras", pasivos=1, comentario=r"ruta\x", user_id=1)

        def buscar(t):
            return [m["comentario"] for m in buscar_movimientos(conn, user_id=1, texto=t)]

        assert buscar("100%") == ["descuento 100% off"]      # `%` no es comodín
        assert buscar("a_b") == ["a_b"]                      # `_` no es "cualquier letra"
        assert buscar("%") == ["descuento 100% off"]
        assert buscar(r"\x") == [r"ruta\x"]                  # la barra tampoco rompe


def test_fmt_pct_vive_en_core_y_se_reexporta():
    from core import formato
    from places.finanzas.helpers import _format

    assert _format.fmt_pct is formato.fmt_pct
    assert formato.fmt_pct(9.2, signo=True) == "+9,2%"


def test_resumen_de_inicio_no_importa_helpers_de_finanzas():
    from pathlib import Path
    import places.inicio.core.resumen as r

    assert "places.finanzas.helpers" not in Path(r.__file__).read_text(encoding="utf-8")


def test_total_de_gastos_usa_grupo_de_gasto_en_el_semaforo():
    assert sem.es_de_gasto(sem.GRUPO_TOTAL_GASTOS)
    assert sem.color_semaforo(sem.GRUPO_TOTAL_GASTOS, 120) == sem.ROJO
