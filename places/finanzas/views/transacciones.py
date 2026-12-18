"""Vista Transacciones: alta rápida + edición + borrado.

Modo rápido (default en alta nueva): form mínimo (sólo Importe + Motivo).
Chips arriba con motivos frecuentes y montos recurrentes precargan el form
con un toque, así una carga típica se resuelve en 2 clics.

Modo detallado: form completo con Fecha, Tipo (Gasto/Ingreso) y Comentario.
Útil para casos no típicos (Ingreso manual, fecha pasada, motivo poco común,
comentario largo).

Edición: siempre en modo detallado (la edición pide todos los campos).
"""

from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st

from places.finanzas.core.categorizer import efective_grupo
from core.workspaces import list_members
from core.db import connect
from places.finanzas.core.metrics import load_categorias_full
from places.finanzas.core.parsers import parse_expression
from places.finanzas.core.transactions import (
    all_motivos,
    buscar_movimientos,
    delete_transaction,
    get_transaction,
    insert_transaction,
    montos_frecuentes_por_motivo,
    motivos_recientes,
    update_transaction,
)
from places.finanzas.helpers._format import fmt_ars
from places.finanzas.helpers._tour import render_tour_panel


_NUEVA_CAT = "➕ Nueva categoría..."

#: Motivos técnicos que no deben ser el default de una carga a mano.
_MOTIVOS_NO_DEFAULT = ("Ajuste Reconciliación",)


def _fmt_importe_for_input(value: float) -> str:
    """Float → string para precargar el text_input (formato argentino)."""
    if value is None or value == 0:
        return ""
    if value == int(value):
        return str(int(value))
    return f"{value:.2f}".replace(".", ",")


def _clear_form_state(conservar_motivo: bool = False) -> None:
    """Limpia el estado del form para volver al estado inicial."""
    for k in (
        "form_motivo", "form_importe_text", "form_motivo_nuevo",
        "form_comentario", "form_fecha", "form_tipo",
        "editing_loaded_for",
    ):
        if conservar_motivo and k == "form_motivo":
            continue
        st.session_state.pop(k, None)


def _start_editing(txn_id: int) -> None:
    _clear_form_state()
    st.session_state.editing_id = int(txn_id)


def _cancel_editing() -> None:
    _clear_form_state()
    st.session_state.editing_id = None


def _load_editing_txn() -> dict | None:
    txn_id = st.session_state.get("editing_id")
    if not txn_id:
        return None
    with connect() as conn:
        return get_transaction(conn, int(txn_id))


def _elegir_motivo_pill() -> None:
    """Callback de la píldora de motivo: precarga el motivo y suelta la píldora."""
    motivo = st.session_state.get("pill_motivo")
    if motivo:
        st.session_state["form_motivo"] = motivo
    st.session_state["pill_motivo"] = None


def _elegir_monto_pill(montos: dict[str, float]) -> None:
    """Callback de la píldora de monto: precarga el importe y suelta la píldora."""
    etiqueta = st.session_state.get("pill_monto")
    if etiqueta in montos:
        st.session_state["form_importe_text"] = _fmt_importe_for_input(montos[etiqueta])
    st.session_state["pill_monto"] = None


def _render_chips_rapidos(motivos: list[str]) -> None:
    """Píldoras compactas de motivos frecuentes y montos recurrentes: una sola
    fila cada una, para que el formulario quede arriba sin hacer scroll."""
    with connect() as conn:
        recientes = motivos_recientes(conn, n=6, dias=60)

    if recientes:
        st.pills(
            "Motivos frecuentes", recientes, key="pill_motivo",
            on_change=_elegir_motivo_pill,
            help="Tocá uno para precargarlo en el formulario.",
        )

    # Montos: si ya hay motivo elegido, filtra por él; sino, global.
    motivo_actual = st.session_state.get("form_motivo")
    if motivo_actual == _NUEVA_CAT:
        motivo_actual = None
    with connect() as conn:
        montos = montos_frecuentes_por_motivo(
            conn, motivo_actual, n=4, dias=90,
        )

    if montos:
        por_etiqueta = {fmt_ars(m).replace(",00", ""): m for m in montos}
        st.pills(
            f"Montos frecuentes en «{motivo_actual}»" if motivo_actual
            else "Montos frecuentes",
            list(por_etiqueta), key="pill_monto",
            on_change=_elegir_monto_pill, args=(por_etiqueta,),
            help="Tocá uno para precargar el importe.",
        )


def _es_ingreso(motivo: str, cats_full: dict) -> bool:
    """¿Cargar este motivo es un ingreso? Lo dice su grupo en Categorías."""
    return cats_full.get(motivo, ("", None))[0] == "Ingreso"


def _form_alta_edicion(motivos: list[str]) -> None:
    """Renderiza el form en modo rápido o detallado según session_state."""
    txn = _load_editing_txn()
    editing = txn is not None
    modo_rapido = st.session_state.get("modo_rapido", True) and not editing

    if editing:
        st.info(f"Editando transacción #{txn['id']} del {txn['fecha']}")
        if st.button("Cancelar edición", key="cancel_edit"):
            _cancel_editing()
            st.rerun()

    # Defaults para el form.
    if editing:
        fecha_default = date.fromisoformat(txn["fecha"])
        pasivos_default = float(txn["pasivos"])
        ingresos_default = float(txn["ingresos"])
        # ⚠️ `!= 0` y `abs()`, no `> 0`. Una transacción con `pasivos`
        # **negativo** (una devolución cargada como gasto en negativo) se leía
        # como "Ingreso", y entonces el importe salía de `ingresos` — que vale
        # 0. El campo precargaba **vacío** y al guardar cortaba con "Importe
        # inválido": esa transacción no se podía editar de ninguna manera, ni
        # siquiera para corregirle la categoría. Lo reportó Franco el 5/8/2026.
        tipo_default = "Gasto" if pasivos_default != 0 else "Ingreso"
        importe_default = abs(
            pasivos_default if tipo_default == "Gasto" else ingresos_default
        )
        motivo_default = txn["motivo"]
        comentario_default = txn["comentario"] or ""
        # Pre-cargar session_state UNA vez al entrar en edición (sentinel
        # evita que se pise lo tipeado en cada rerun).
        if st.session_state.get("editing_loaded_for") != txn["id"]:
            st.session_state["form_motivo"] = motivo_default
            st.session_state["form_importe_text"] = _fmt_importe_for_input(importe_default)
            st.session_state["form_comentario"] = comentario_default
            st.session_state["editing_loaded_for"] = txn["id"]
    else:
        fecha_default = date.today()
        tipo_default = "Gasto"
        importe_default = 0.0
        motivo_default = st.session_state.get("form_motivo") or (
            motivos[0] if motivos else _NUEVA_CAT
        )
        comentario_default = ""

    # El motivo "default" ya no es el primero alfabético (arrancaba en «Ajuste
    # Reconciliación»): es el más usado en los últimos 60 días.
    if not editing and not st.session_state.get("form_motivo"):
        with connect() as conn:
            habituales = [m for m in motivos_recientes(conn, n=3, dias=60)
                          if m in motivos and m not in _MOTIVOS_NO_DEFAULT]
        if habituales:
            motivo_default = habituales[0]

    opciones_motivo = motivos + [_NUEVA_CAT]
    try:
        motivo_idx = opciones_motivo.index(motivo_default)
    except ValueError:
        motivo_idx = 0

    # ⚠️ Definir ANTES del if: las dos ramas del formulario comparten el código
    # de guardado, así que toda variable que se lea después tiene que existir en
    # las dos. Bug real en producción (4/8/2026): `firma_val` se definía solo en
    # el modo detallado y "Agregar gasto" desde el celular reventaba con
    # `UnboundLocalError`. En modo rápido no se pregunta la firma —esa es la
    # gracia del modo— así que se asume el miembro activo del espacio.
    firma_val = (
        st.session_state.get("active_member_label")
        if st.session_state.get("active_workspace_kind") == "familiar"
        else None
    )

    # En modo rápido el Motivo va FUERA del formulario: un formulario no se
    # redibuja al elegir, y así el botón puede decir «Agregar gasto» o «Agregar
    # ingreso» según el grupo del motivo, y los montos frecuentes seguirlo.
    tipo_rapido = "Gasto"
    if modo_rapido:
        motivo_sel = st.selectbox(
            "Motivo", opciones_motivo, index=motivo_idx, key="form_motivo",
        )
        motivo_nuevo = ""
        if motivo_sel == _NUEVA_CAT:
            motivo_nuevo = st.text_input(
                "Nombre de la nueva categoría",
                value="", key="form_motivo_nuevo",
                placeholder="Ej: Suscripciones, Regalos…",
            )
        with connect() as conn:
            if _es_ingreso(motivo_sel, load_categorias_full(conn)):
                tipo_rapido = "Ingreso"

    with st.form("txn_form", clear_on_submit=not editing):
        if modo_rapido:
            # ----- MODO RÁPIDO: sólo el Importe (el Motivo está arriba) -----
            importe_str = st.text_input(
                "Importe (ARS)",
                key="form_importe_text",
                placeholder="Ej: 5000  o  10000 + 5000 - 200",
                help="Aceptamos expresiones: + − × ÷ ( ). "
                     "Formato argentino: '.' miles, ',' decimales.",
            )
            # Valores fijos del modo rápido.
            fecha_val = date.today()
            tipo_val = tipo_rapido
            comentario_val = ""
            btn_label = ("💰 Agregar ingreso" if tipo_rapido == "Ingreso"
                         else "💸 Agregar gasto")
        else:
            # ----- MODO DETALLADO: form completo -----
            c1, c2 = st.columns(2)
            fecha_val = c1.date_input(
                "Fecha", value=fecha_default, format="DD/MM/YYYY",
                key="form_fecha",
            )
            tipo_val = c2.radio(
                "Tipo", ["Gasto", "Ingreso"], horizontal=True,
                index=0 if tipo_default == "Gasto" else 1, key="form_tipo",
            )
            c1, c2 = st.columns(2)
            importe_str = c1.text_input(
                "Importe (ARS)",
                key="form_importe_text",
                placeholder="Ej: 5000  o  10000 + 5000 - 200",
                help="Aceptamos expresiones: + − × ÷ ( ).",
            )
            motivo_sel = c2.selectbox(
                "Motivo", opciones_motivo, index=motivo_idx, key="form_motivo",
            )
            motivo_nuevo = ""
            if motivo_sel == _NUEVA_CAT:
                motivo_nuevo = st.text_input(
                    "Nombre de la nueva categoría",
                    value="", key="form_motivo_nuevo",
                    placeholder="Ej: Suscripciones, Regalos…",
                )
            if st.session_state.get("active_workspace_kind") == "familiar":
                with connect() as conn:
                    etiquetas = [
                        m["member_label"]
                        for m in list_members(
                            conn, st.session_state["active_workspace_id"]
                        )
                    ]
                propia = st.session_state.get("active_member_label")
                idx_firma = etiquetas.index(propia) if propia in etiquetas else 0
                firma_val = st.selectbox(
                    "Firmar como", etiquetas, index=idx_firma, key="form_firmar_como",
                    help="Quién cargó este movimiento (etiqueta informativa).",
                )
            comentario_val = st.text_input(
                "Comentario (opcional)",
                value=comentario_default if not st.session_state.get("form_comentario") else st.session_state.get("form_comentario"),
                key="form_comentario",
            )
            btn_label = "Actualizar transacción" if editing else "Agregar transacción"

        submitted = st.form_submit_button(
            btn_label, type="primary", width="stretch",
        )

    if not submitted:
        return

    # Validación.
    motivo_final = motivo_nuevo.strip() if motivo_sel == _NUEVA_CAT else motivo_sel
    if not motivo_final:
        st.error("Seleccioná un motivo o escribí una categoría nueva.")
        return

    try:
        importe_val = parse_expression(importe_str)
    except ValueError as e:
        st.error(f"Importe inválido: {e}. Usá números o expresiones tipo '10000 + 500'.")
        return
    if importe_val <= 0:
        st.error(
            f"El cálculo da {fmt_ars(importe_val)}. El importe se escribe "
            "**siempre en positivo**: lo que define el signo es el **Tipo** "
            "(Gasto o Ingreso), no el número. Para registrar una devolución, "
            "poné el monto en positivo y elegí *Tipo = Ingreso*."
        )
        return

    pasivos = importe_val if tipo_val == "Gasto" else 0.0
    ingresos = importe_val if tipo_val == "Ingreso" else 0.0
    expr_evaluada = ""
    if importe_str.strip() != _fmt_importe_for_input(importe_val):
        expr_evaluada = f" (calculado de `{importe_str.strip()}`)"

    with connect() as conn:
        if editing:
            update_transaction(
                conn, int(txn["id"]), fecha_val, motivo_final,
                pasivos=pasivos, ingresos=ingresos,
                comentario=comentario_val or None,
            )
            msg = f"✏️ Transacción #{txn['id']} actualizada: {fmt_ars(importe_val)}{expr_evaluada}"
        else:
            new_id = insert_transaction(
                conn, fecha_val, motivo_final,
                pasivos=pasivos, ingresos=ingresos,
                comentario=comentario_val or None,
                member_label=firma_val,
            )
            msg = (f"✅ {tipo_val} de {fmt_ars(importe_val)} en «{motivo_final}»"
                   f"{expr_evaluada}")
            if motivo_sel == _NUEVA_CAT:
                msg += " · categoría nueva (asignale grupo en Configuración)"

    # Cargar varios gastos seguidos del mismo motivo: el motivo sigue elegido
    # (no se puede reasignar un widget ya dibujado en esta corrida: se conserva).
    _clear_form_state(conservar_motivo=not editing and motivo_sel != _NUEVA_CAT)
    st.session_state.editing_id = None
    st.toast(msg, icon="💸")
    st.rerun()


def _color_importe(valor: str) -> str:
    """Verde para ingresos (con +), rojo para egresos (con −): igual que en Inicio."""
    if valor.startswith("+"):
        return "color: #10B981; font-weight: 600"
    if valor.startswith("-"):
        return "color: #F43F5E; font-weight: 600"
    return ""


def _tabla_recientes() -> None:
    with connect() as conn:
        motivos_todos = all_motivos(conn)
        cats_full = load_categorias_full(conn)

    # Buscador y filtros (categoría, fechas, comentario).
    with st.expander("🔎 Buscar y filtrar", expanded=False):
        f1, f2 = st.columns([2, 2])
        texto = f1.text_input("Buscar en el comentario o el motivo", key="rec_texto",
                              placeholder="Ej: super, alquiler…")
        motivos_sel = f2.multiselect("Categoría", motivos_todos, key="rec_motivos",
                                     placeholder="Todas")
        usar_fechas = st.checkbox("Filtrar por fechas", key="rec_usar_fechas")
        desde = hasta = None
        if usar_fechas:
            hoy = date.today()
            rango = st.date_input("Entre", value=(hoy.replace(day=1), hoy),
                                  format="DD/MM/YYYY", key="rec_rango")
            if isinstance(rango, (tuple, list)) and len(rango) == 2:
                desde, hasta = rango
    filtrando = bool(texto.strip() or motivos_sel or (desde and hasta))

    with connect() as conn:
        recent = buscar_movimientos(
            conn, texto=texto, motivos=motivos_sel, desde=desde, hasta=hasta,
            limit=100 if filtrando else 20,
        )

    if not recent:
        if filtrando:
            st.info("Ningún movimiento coincide con esos filtros.")
        else:
            st.info("No hay transacciones todavía. Agregá la primera arriba ↑")
        return
    if filtrando:
        st.caption(f"{len(recent)} movimiento(s) que coinciden (máx. 100).")

    df = pd.DataFrame(recent)

    # Enriquecer con grupo + subcategoría aplicando la regla dual fila a fila
    # (misma lógica que usa el libro Diario y el Dashboard).
    grupos, subs = [], []
    for _, row in df.iterrows():
        g, s = efective_grupo(
            row["motivo"], float(row["pasivos"]), float(row["ingresos"]), cats_full,
        )
        grupos.append(g)
        subs.append(s or "—")
    df["grupo"] = grupos
    df["subcategoria"] = subs

    def _importe(r) -> str:
        monto = r["ingresos"] if r["ingresos"] != 0 else -r["pasivos"]
        return ("+" if monto > 0 else "") + fmt_ars(monto)

    df_disp = pd.DataFrame({
        "Fecha": pd.to_datetime(df["fecha"]).dt.strftime("%d/%m/%Y"),
        "Motivo": df["motivo"],
        "Subcategoría": df["subcategoria"],
        "Importe": [_importe(r) for _, r in df.iterrows()],
        "Comentario": df["comentario"].fillna(""),
    })

    event = st.dataframe(
        df_disp.style.map(_color_importe, subset=["Importe"]),
        width="stretch", hide_index=True,
        on_select="rerun", selection_mode="single-row", key="recent_table",
        column_config={
            "Fecha": st.column_config.TextColumn("Fecha", width="small"),
            "Importe": st.column_config.TextColumn("Importe", width=130),
            "Comentario": st.column_config.TextColumn("Comentario", width="large"),
        },
    )

    selected = event.selection.rows if hasattr(event, "selection") else []
    if not selected:
        st.caption("Seleccioná una fila para editarla o borrarla.")
        return

    sel_idx = selected[0]
    sel_id = int(df.iloc[sel_idx]["id"])
    sel_label = f"#{sel_id} · {df_disp.iloc[sel_idx]['Fecha']} · {df_disp.iloc[sel_idx]['Motivo']}"

    c1, c2 = st.columns(2)
    if c1.button(f"✏️ Editar {sel_label}", type="secondary",
                 width="stretch", key="btn_edit"):
        _start_editing(sel_id)
        st.rerun()

    confirmar_key = f"confirm_delete_{sel_id}"
    if c2.button(f"🗑️ Borrar {sel_label}", type="secondary",
                 width="stretch", key="btn_delete"):
        st.session_state[confirmar_key] = True

    if st.session_state.get(confirmar_key):
        st.warning(f"¿Borrar definitivamente {sel_label}? Se hace backup antes.")
        c1, c2, _ = st.columns([1, 1, 3])
        if c1.button("Sí, borrar", type="primary", key="confirm_yes"):
            with connect() as conn:
                delete_transaction(conn, sel_id)
            st.session_state.pop(confirmar_key, None)
            st.toast(f"🗑️ Transacción {sel_label} borrada.", icon="🗑️")
            st.rerun()
        if c2.button("Cancelar", key="confirm_no"):
            st.session_state.pop(confirmar_key, None)
            st.rerun()


def render() -> None:
    render_tour_panel("transacciones")
    # Estado por defecto.
    if "editing_id" not in st.session_state:
        st.session_state.editing_id = None
    if "modo_rapido" not in st.session_state:
        st.session_state.modo_rapido = True

    with connect() as conn:
        motivos = all_motivos(conn)

    editing = st.session_state.editing_id is not None

    # Header con título y toggle Modo rápido (sólo en alta).
    c_title, c_toggle = st.columns([3, 1])
    c_title.subheader("Editar transacción" if editing else "Nueva transacción")
    if not editing:
        c_toggle.toggle(
            "⚡ Modo rápido",
            key="modo_rapido",
            help="Form minimalista: sólo Importe + Motivo (asume Gasto / hoy / "
                 "sin comentario). Apagalo para ver el form completo.",
        )

    # Chips de motivos + montos frecuentes (sólo en alta).
    if not editing:
        _render_chips_rapidos(motivos)

    _form_alta_edicion(motivos)

    st.divider()
    st.subheader("Últimos movimientos")
    _tabla_recientes()
