"""Vista Mensual: Previsión vs Realidad con totales y filtros."""

from __future__ import annotations

import pandas as pd
import streamlit as st
import plotly.graph_objects as go

from places.finanzas.core.budget import (
    comparativa_mes,
    copiar_previsto_a_anio,
    delete_presupuesto,
    meses_con_datos,
    previsiones_editor,
    upsert_presupuesto,
)
from core.db import connect, get_db_path
from places.finanzas.core.metrics import load_categorias_full, load_categorias_map
from places.finanzas.core.categorizer import MOTIVOS_DUAL_DESAHORRO
from places.finanzas.helpers._format import fmt_ars, fmt_pct
from places.finanzas.helpers import _semaforo as sem
from core.theme._theme import COLOR_DESAHORRO, COLOR_INGRESO
from places.finanzas.helpers._tour import render_tour_panel


_MESES_ES = [
    "", "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


_GRUPOS_GASTO = ("Gasto Fijo", "Gasto Variable")
_GRUPOS_INVERSION = ("Inversion",)


def _motivos_desahorro(cats_full: dict) -> set[str]:
    """Motivos que son cambio de activo (venta de divisa, retiro de inversiones),
    no ingreso genuino: los de subcategoría «Desahorro» y los duales."""
    motivos = {m for m, (_g, sub) in cats_full.items() if (sub or "") == "Desahorro"}
    return motivos | set(MOTIVOS_DUAL_DESAHORRO)


def _totales(df: pd.DataFrame, desahorro: set[str] | None = None) -> dict:
    """Calcula totales agrupados con la taxonomía de Fase 2b (disjuntos).

    `ing_*` conserva el criterio de siempre (todo el grupo Ingreso). Aparte,
    `des_*` es la parte que es desahorro (cambio de activo) e `ing_gen_*` el
    ingreso genuino (sin desahorro), para mostrarlos diferenciados.
    """
    es_ing = df["grupo"] == "Ingreso"
    ing_prev = df.loc[es_ing, "monto_previsto"].sum()
    ing_real = df.loc[es_ing, "monto_real"].sum()
    es_des = es_ing & df["motivo"].isin(desahorro or set())
    des_prev = df.loc[es_des, "monto_previsto"].sum()
    des_real = df.loc[es_des, "monto_real"].sum()
    gas_prev = df.loc[df["grupo"].isin(_GRUPOS_GASTO), "monto_previsto"].sum()
    gas_real = df.loc[df["grupo"].isin(_GRUPOS_GASTO), "monto_real"].sum()
    inv_prev = df.loc[df["grupo"].isin(_GRUPOS_INVERSION), "monto_previsto"].sum()
    inv_real = df.loc[df["grupo"].isin(_GRUPOS_INVERSION), "monto_real"].sum()
    return {
        "ing_prev": float(ing_prev), "ing_real": float(ing_real),
        "des_prev": float(des_prev), "des_real": float(des_real),
        "ing_gen_prev": float(ing_prev - des_prev),
        "ing_gen_real": float(ing_real - des_real),
        "gas_prev": float(gas_prev), "gas_real": float(gas_real),
        "inv_prev": float(inv_prev), "inv_real": float(inv_real),
        # Saldo mensual = entrada de cash - salida de cash (gasto + inversion).
        "saldo_prev": float(ing_prev - gas_prev - inv_prev),
        "saldo_real": float(ing_real - gas_real - inv_real),
    }


def _fila_tabla(motivo: str, sub: str, grupo: str, prev: float, real: float,
                grupo_semaforo: str | None) -> tuple[dict, dict]:
    """Una fila de la tabla (textos) + los colores de su semáforo.

    Sin previsión (previsto 0) el desvío % y el consumo dicen «Sin meta»: no se
    divide por cero ni se muestra un `None`.
    """
    pct = sem.pct_consumido(real, prev)
    dv = sem.desvio_pct(real, prev)
    fila = {
        "Motivo": motivo,
        "Previsión": fmt_ars(prev), "Realidad": fmt_ars(real),
        "Desvío": fmt_ars(real - prev),
        "Desvío %": fmt_pct(dv, signo=True) if dv is not None else sem.SIN_META,
        "Consumido": sem.barra_texto(pct) if pct is not None else sem.SIN_META,
        # Al final: en la tablet (~790 px) tapaban «Consumido» (22/12/2026).
        "Grupo": grupo, "Subcategoría": sub,
    }
    if grupo_semaforo is None:
        color_pct = sem.GRIS
        color_dv = sem.color_por_signo(real - prev)
    else:
        color_pct = sem.color_semaforo(grupo_semaforo, pct)
        # Sin meta no hay contra qué juzgar: gris, no un rojo por gastar.
        color_dv = color_pct
    return fila, {"Desvío": color_dv, "Desvío %": color_pct, "Consumido": color_pct}


def _build_display_df(
    df: pd.DataFrame, subcats_por_motivo: dict[str, str] | None = None,
    desahorro: set[str] | None = None,
) -> tuple[pd.DataFrame, list[dict]]:
    """Tabla de Previsión vs Realidad (todo texto) y los colores del semáforo por fila."""
    subs_map = subcats_por_motivo or {}
    filas, colores = [], []
    for r in df.itertuples(index=False):
        f, c = _fila_tabla(r.motivo, subs_map.get(r.motivo, "") or "—", r.grupo,
                           r.monto_previsto, r.monto_real, r.grupo)
        filas.append(f)
        colores.append(c)

    t = _totales(df, desahorro)
    for nombre, grupo_sem, prev, real in (
        ("TOTAL INGRESOS", "Ingreso", t["ing_prev"], t["ing_real"]),
        ("TOTAL GASTOS (consumo)", sem.GRUPO_TOTAL_GASTOS, t["gas_prev"], t["gas_real"]),
        ("TOTAL INVERSIÓN / AHORRO", "Inversion", t["inv_prev"], t["inv_real"]),
    ):
        f, c = _fila_tabla(nombre, "", "", prev, real, grupo_sem)
        filas.append(f)
        colores.append(c)
    # Saldo mensual: sin % (no es una meta de gasto), solo el signo del desvío.
    f, c = _fila_tabla("SALDO MENSUAL", "", "", t["saldo_prev"], t["saldo_real"], None)
    f["Desvío %"] = ""
    f["Consumido"] = ""
    filas.append(f)
    colores.append({"Desvío": c["Desvío"], "Desvío %": sem.GRIS, "Consumido": sem.GRIS})
    return pd.DataFrame(filas), colores


def _estilo_semaforo(tabla: pd.DataFrame, colores: list[dict]):
    """Styler que pinta Desvío, Desvío % y Consumido con el color de cada fila."""
    def _pintar(col: pd.Series) -> list[str]:
        return [f"color: {colores[i][col.name]}; font-weight: 600" for i in range(len(col))]
    return tabla.style.apply(_pintar, subset=["Desvío", "Desvío %", "Consumido"])


def _grafico_comparativa(d: pd.DataFrame, titulo_vacio: str) -> None:
    """Barras Previsión vs Realidad de un subconjunto de categorías."""
    if d.empty:
        st.caption(titulo_vacio)
        return
    fig = go.Figure()
    fig.add_trace(go.Bar(x=d["motivo"], y=d["monto_previsto"],
                         name="Previsión", marker_color=COLOR_INGRESO))
    fig.add_trace(go.Bar(x=d["motivo"], y=d["monto_real"],
                         name="Realidad", marker_color=COLOR_DESAHORRO))
    fig.update_layout(
        barmode="group", height=380,
        margin=dict(l=20, r=40, t=10, b=20),
        yaxis_title="ARS", xaxis_tickangle=-30,
        legend=dict(orientation="h", y=1.1),
    )
    fig.update_xaxes(automargin=True)
    st.plotly_chart(fig, width="stretch")


def render() -> None:
    render_tour_panel("mensual")
    db_path = get_db_path()

    with connect(db_path) as conn:
        meses_disponibles = meses_con_datos(conn)

    if not meses_disponibles:
        st.info("No hay transacciones cargadas. Corré la ingesta primero.")
        return

    # ---------- Filtros ----------

    anios = sorted({a for (a, _) in meses_disponibles})
    col1, col2 = st.columns([1, 1])
    anio = col1.selectbox("Año", anios, index=len(anios) - 1)
    meses = sorted({m for (a, m) in meses_disponibles if a == anio})
    mes = col2.selectbox(
        "Mes", meses,
        index=len(meses) - 1,
        format_func=lambda m: _MESES_ES[m],
    )

    with connect(db_path) as conn:
        cats = load_categorias_map(conn)
        cats_full = load_categorias_full(conn)
        df = comparativa_mes(conn, anio, mes, categorias=cats)

    # Mapping motivo → subcategoria para enriquecer la tabla de display.
    subcats_por_motivo = {m: (s or "—") for m, (_, s) in cats_full.items()}

    if df.empty:
        with st.container(border=True):
            st.markdown(f"### 📭 Sin movimientos en {_MESES_ES[mes]} {anio}")
            st.markdown(
                "No hay ni transacciones cargadas ni presupuesto definido para "
                "este mes. Probá:"
            )
            st.markdown(
                "- Elegir otro mes en el selector de arriba.\n"
                "- Ir a **Transacciones** y cargar la primera del mes."
            )
        return

    # ---------- Tabla con totales y barras de progreso ----------

    st.subheader(f"Previsión vs Realidad — {_MESES_ES[mes]} {anio}")
    desahorro = _motivos_desahorro(cats_full)
    df_disp, colores = _build_display_df(
        df, subcats_por_motivo=subcats_por_motivo, desahorro=desahorro)
    st.dataframe(
        _estilo_semaforo(df_disp, colores), width="stretch", hide_index=True,
        height=min(600, 38 * (len(df_disp) + 1)),
        column_config={
            "Motivo": st.column_config.TextColumn("Motivo", width=190),
            "Previsión": st.column_config.TextColumn("Previsión", width=110),
            "Realidad": st.column_config.TextColumn("Realidad", width=110),
            "Desvío": st.column_config.TextColumn("Desvío", width=110),
            "Desvío %": st.column_config.TextColumn(
                "Desvío %", width=90,
                help="Diferencia % entre realidad y previsión. Sin previsión "
                     "dice «Sin meta». Verde = bien, ámbar = atención, rojo = mal "
                     "(en gastos, pasarse es malo; en ingresos e inversión, "
                     "quedarse corto)."),
            "Consumido": st.column_config.TextColumn(
                "Consumido", width=160,
                help="Realidad como % de la previsión. Mismo semáforo que Desvío %."),
            "Grupo": st.column_config.TextColumn("Grupo", width=115),
            "Subcategoría": st.column_config.TextColumn("Subcategoría"),
        },
    )

    # ---------- Gráfico barras agrupadas ----------
    # Ingresos grandes y gastos chicos en el mismo eje aplastaban las barras de
    # gastos contra el cero: dos vistas, cada una con su escala.

    st.subheader("Comparativa por categoría")
    tab_gastos, tab_ingresos = st.tabs(["Gastos", "Ingresos e Inversiones"])
    with tab_gastos:
        _grafico_comparativa(
            df[df["grupo"].map(sem.es_de_gasto)], "Sin gastos este mes.")
    with tab_ingresos:
        _grafico_comparativa(
            df[~df["grupo"].map(sem.es_de_gasto)], "Sin ingresos ni inversiones este mes.")

    # ---------- Resumen del mes ----------

    t = _totales(df, desahorro)

    # Cada métrica en una tarjeta compacta (Real, Previsto y Desvío juntos) y
    # siempre en grilla de 2 columnas: no se apilan a ancho completo.
    st.subheader("Resumen del mes")

    def _tarjeta(col, titulo, real, prev, inverso=False, ayuda=None):
        with col.container(border=True):
            st.metric(titulo, fmt_ars(real), delta=fmt_ars(real - prev),
                      delta_color="inverse" if inverso else "normal", help=ayuda)
            st.caption(f"Previsto: {fmt_ars(prev)}")

    g1, g2 = st.columns(2)
    _tarjeta(g1, "Ingresos", t["ing_real"], t["ing_prev"])
    # delta inverso: gastar más es malo → rojo.
    _tarjeta(g2, "Gastos (consumo)", t["gas_real"], t["gas_prev"], inverso=True)
    g3, g4 = st.columns(2)
    # delta normal: invertir más que lo previsto es bueno → verde.
    _tarjeta(g3, "Inversión / Ahorro", t["inv_real"], t["inv_prev"])
    _tarjeta(g4, "Saldo mensual", t["saldo_real"], t["saldo_prev"],
             ayuda="Ingresos − Gastos − Inversión. Cuánto cash neto te queda al final del mes.")

    if t["des_real"] or t["des_prev"]:
        # Desahorro = cambio de activo (venta de divisa, retiro de inversiones):
        # entra plata, pero no es un ingreso genuino.
        with st.container(border=True):
            d1, d2 = st.columns(2)
            d1.metric("De los ingresos, desahorro", fmt_ars(t["des_real"]),
                      help="Venta de divisa / retiro de inversiones: cambios de "
                           "activo, no ingresos genuinos.")
            d2.metric("Ingreso genuino (sin desahorro)", fmt_ars(t["ing_gen_real"]),
                      delta=fmt_ars(t["ing_gen_real"] - t["ing_gen_prev"]))

    # ---------- Editor de previsiones ----------

    st.divider()
    _render_editor_previsiones(db_path, anio, mes)


def _render_editor_previsiones(db_path, anio: int, mes: int) -> None:
    """Editor inline de la tabla `presupuesto` para el mes seleccionado.

    Permite cambiar el monto previsto por motivo (incluso de motivos sin
    previsión hasta ahora), borrar previsiones (poniendo 0), y aplicar un
    monto a los 12 meses del año de un solo gesto.
    """
    with st.expander(f"✏️ Editar previsiones de {_MESES_ES[mes]} {anio}", expanded=False):
        with connect(db_path) as conn:
            datos = previsiones_editor(conn, anio, mes)
            cats_full = load_categorias_full(conn)

        if not datos:
            st.info(
                "Todavía no tenés categorías cargadas. Andá a **Configuración** "
                "para crear las primeras."
            )
            return

        df_edit = pd.DataFrame(datos)
        # Agregar columna subcategoría (read-only) para desambiguar el motivo.
        df_edit["subcategoria"] = df_edit["motivo"].map(
            lambda m: (cats_full.get(m, ("", None))[1]) or "—"
        )
        df_edit = df_edit.rename(columns={
            "motivo": "Motivo", "grupo": "Grupo",
            "subcategoria": "Subcategoría", "previsto": "Previsto",
        })

        st.caption(
            "Modificá el **Previsto** por fila. Cambios con `Guardar` los persiste "
            "(con backup automático). Para borrar una previsión existente, ponela en 0."
        )

        edited = st.data_editor(
            df_edit,
            width="stretch",
            hide_index=True,
            num_rows="fixed",
            height=min(500, 38 * (len(df_edit) + 1)),
            column_config={
                "Motivo": st.column_config.TextColumn("Motivo", disabled=True),
                "Subcategoría": st.column_config.TextColumn("Subcategoría", disabled=True),
                "Grupo": st.column_config.TextColumn("Grupo", disabled=True),
                "Previsto": st.column_config.NumberColumn(
                    "Previsto (ARS)",
                    min_value=0.0,
                    # `step` acá manda dos cosas a la vez: el salto del input
                    # al editar (de a $1.000) y, con `format="localized"`, la
                    # precisión mostrada. $1.000 de salto y sin decimales es
                    # lo que corresponde a un presupuesto.
                    step=1000.0,
                    format="localized",
                    help="0 = sin previsión (se borra la fila si existía).",
                ),
            },
            key=f"presup_editor_{anio}_{mes}",
        )

        # Diff vs original.
        cambios = []
        for i in range(len(df_edit)):
            old_val = float(df_edit.iloc[i]["Previsto"] or 0)
            new_val = float(edited.iloc[i]["Previsto"] or 0)
            if abs(old_val - new_val) > 0.01:
                cambios.append((edited.iloc[i]["Motivo"], new_val))

        if cambios:
            c1, c2 = st.columns([1, 4])
            if c1.button(f"💾 Guardar {len(cambios)} cambio(s)",
                         type="primary", key=f"save_presup_{anio}_{mes}"):
                with connect(db_path) as conn:
                    for motivo, nuevo in cambios:
                        if nuevo <= 0:
                            delete_presupuesto(conn, motivo, anio, mes)
                        else:
                            upsert_presupuesto(conn, motivo, anio, mes, nuevo)
                st.toast(f"✅ {len(cambios)} previsión(es) actualizadas",
                         icon="💾")
                st.rerun()
            c2.info(
                f"Tenés **{len(cambios)} cambio(s) pendiente(s)**. "
                "Hacé clic en Guardar para persistir."
            )

        # ---------- Bulk: copiar al año entero ----------

        st.divider()
        st.markdown(f"**Copiar previsión a los 12 meses de {anio}**")
        st.caption(
            "Útil para gastos fijos que son iguales todo el año (ej. Expensas, "
            "Servicios). Sobrescribe las previsiones existentes para ese motivo."
        )
        cb1, cb2, cb3 = st.columns([2, 2, 1])
        motivos_disponibles = [d["motivo"] for d in datos]
        bulk_motivo = cb1.selectbox(
            "Motivo", motivos_disponibles, key=f"bulk_motivo_{anio}",
        )
        bulk_monto = cb2.number_input(
            "Monto mensual",
            min_value=0.0, step=1000.0, format="%.2f",
            key=f"bulk_monto_{anio}",
        )
        if cb3.button("Aplicar al año", width="stretch",
                      key=f"bulk_apply_{anio}"):
            if bulk_monto <= 0:
                st.error("El monto debe ser mayor a 0.")
            else:
                with connect(db_path) as conn:
                    copiar_previsto_a_anio(conn, bulk_motivo, anio, bulk_monto)
                st.toast(
                    f"📅 «{bulk_motivo}» seteado a {fmt_ars(bulk_monto)}/mes "
                    f"durante todo {anio}", icon="📅",
                )
                st.rerun()
