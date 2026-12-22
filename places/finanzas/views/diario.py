"""Vista Libro Diario: movimientos individuales de los últimos N días."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

import pandas as pd
import streamlit as st

from core.context import get_current_workspace_id, set_current_user_id, set_current_workspace_id
from core.db import connect, get_db_path, version_datos
from places.finanzas.core.diario import libro_diario
from places.finanzas.helpers._format import fmt_ars
from places.finanzas.helpers._tour import render_tour_panel


@st.cache_data(max_entries=16, show_spinner=False)
def _libro(ruta: str, user_id: int, workspace_id: Optional[int], version: tuple[int, int],
           desde: date, hasta: date, hoy: date) -> pd.DataFrame:
    """El libro del rango [desde, hasta], recalculado solo si la base cambió
    (`core.db.version_datos()`, frente 3 de rendimiento, 21/10/2026). `hoy` va
    en la clave por si el rango se define relativo al día."""
    set_current_user_id(user_id)
    set_current_workspace_id(workspace_id)
    with connect(ruta) as conn:
        return libro_diario(conn, desde=desde, hasta=hasta)


_PRESETS = ["7d", "15d", "30d", "Mes actual", "Rango"]


def _rango_elegido(hoy: date) -> tuple[date, date]:
    """Presets rápidos (7d, 15d, 30d, mes actual) o un rango a medida."""
    preset = st.segmented_control(
        "Período", _PRESETS, default="7d", key="diario_preset",
        label_visibility="collapsed",
        help="Qué movimientos mostrar. «Rango» abre un selector de fechas.",
    ) or "7d"
    if preset == "Mes actual":
        return hoy.replace(day=1), hoy
    if preset == "Rango":
        elegido = st.date_input(
            "Entre fechas", value=(hoy - timedelta(days=29), hoy),
            max_value=hoy, format="DD/MM/YYYY", key="diario_rango",
        )
        if isinstance(elegido, (tuple, list)) and len(elegido) == 2:
            return elegido[0], elegido[1]
        # Todavía eligió solo la primera fecha: hasta hoy.
        un_dia = elegido[0] if isinstance(elegido, (tuple, list)) and elegido else elegido
        return un_dia, hoy
    dias = int(preset.rstrip("d"))
    return hoy - timedelta(days=dias - 1), hoy


def _monto_firmado(v: float) -> str:
    """Egreso/Ingreso de una fila: vacío solo si es exactamente 0.

    Una devolución se guarda con `pasivos` negativo: se muestra como -$X en
    Egreso (resta del egreso) en vez de quedar en blanco, que era el bug del
    09/12/2026 (el saldo subía y las dos columnas salían vacías).
    """
    return fmt_ars(v) if v != 0 else ""


def render() -> None:
    render_tour_panel("diario")
    db_path = get_db_path()
    hoy = date.today()

    st.subheader("Libro Diario")
    st.caption(
        "Movimientos fila por fila, con el saldo de Caja después de cada uno. "
        "Para detectar cargas faltantes o duplicadas a primera vista. Una "
        "devolución aparece como egreso en negativo."
    )
    desde, hasta = _rango_elegido(hoy)
    if desde > hasta:
        st.warning("La fecha de inicio es posterior a la de fin.")
        return

    df = _libro(str(db_path), st.session_state["current_user_id"], get_current_workspace_id(),
                version_datos(db_path), desde, hasta, hoy)

    if df.empty:
        with st.container(border=True):
            st.markdown(f"### 🗓️ Nada entre el {desde:%d/%m/%Y} y el {hasta:%d/%m/%Y}")
            st.markdown(
                "Probá ampliar el período arriba, o si olvidaste cargar algo, "
                "andá a **Transacciones**."
            )
        return

    # ---------- Resumen del período ----------

    total_ing = float(df["ingresos"].sum())
    total_egr = float(df["pasivos"].sum())
    saldo_neto = total_ing - total_egr

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Movimientos", f"{len(df)}")
    c2.metric("Ingresos del período", fmt_ars(total_ing))
    c3.metric("Egresos del período", fmt_ars(total_egr))
    # Sin «% de los ingresos»: en una semana sin sueldo daba -444,8% (22/12/2026).
    c4.metric("Resultado neto", fmt_ars(saldo_neto))

    st.divider()

    # ---------- Tabla fila por fila ----------

    df_disp = pd.DataFrame({
        "Fecha": df["fecha"].dt.strftime("%d/%m/%Y"),
        "Motivo": df["motivo"],
        "Egreso": df["pasivos"].apply(_monto_firmado),
        "Ingreso": df["ingresos"].apply(_monto_firmado),
        "Saldo después": df["caja_despues"].apply(fmt_ars),
        "Comentario": df["comentario"].fillna(""),
        "Grupo": df["grupo"],
        "Subcategoría": df["subcategoria"].fillna("—"),
    })

    st.dataframe(
        df_disp, width="stretch", hide_index=True,
        height=min(700, 38 * (len(df_disp) + 1)),
        # Anchos en píxeles: con "medium" para todo, Egreso, Ingreso, Saldo y
        # Comentario quedaban fuera de la vista (el Comentario, recortado). En la
        # tablet entran ~790 px: Grupo y Subcategoría van al final (22/12/2026).
        column_config={
            "Fecha": st.column_config.TextColumn("Fecha", width=92),
            "Motivo": st.column_config.TextColumn("Motivo", width=150),
            "Egreso": st.column_config.TextColumn("Egreso", width=105),
            "Ingreso": st.column_config.TextColumn("Ingreso", width=105),
            "Saldo después": st.column_config.TextColumn("Saldo después", width=115),
            "Comentario": st.column_config.TextColumn("Comentario", width=215),
            "Grupo": st.column_config.TextColumn("Grupo", width=115),
            "Subcategoría": st.column_config.TextColumn("Subcategoría"),
        },
    )

    # ---------- Resumen por grupo ----------

    st.subheader("Resumen del período por grupo")
    resumen = (
        df.groupby("grupo", as_index=False)
        .agg(
            ingresos=("ingresos", "sum"),
            egresos=("pasivos", "sum"),
            movimientos=("id", "count"),
        )
        .sort_values("egresos", ascending=False)
    )
    resumen_disp = pd.DataFrame({
        "Grupo": resumen["grupo"],
        "Movimientos": resumen["movimientos"].astype(str),
        "Ingresos": resumen["ingresos"].apply(fmt_ars),
        "Egresos": resumen["egresos"].apply(fmt_ars),
        "Neto": (resumen["ingresos"] - resumen["egresos"]).apply(fmt_ars),
    })
    total = pd.DataFrame([{
        "Grupo": "TOTAL",
        "Movimientos": str(int(resumen["movimientos"].sum())),
        "Ingresos": fmt_ars(total_ing),
        "Egresos": fmt_ars(total_egr),
        "Neto": fmt_ars(saldo_neto),
    }])
    st.dataframe(pd.concat([resumen_disp, total], ignore_index=True),
                 width="stretch", hide_index=True)
