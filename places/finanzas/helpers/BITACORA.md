# places/finanzas/helpers/

<!-- huella: bb4cd1e31a84 -->

Resumen: Utilidades de las vistas: formateo es-AR de montos, inyección de HTML y el tour guiado de bienvenida.

## Buscar acá si

- "$ mal formateado", separador de miles, un NaN visible en pantalla → `_format.py`
- HTML que se muestra como texto crudo → `_html.render_html`
- el tour guiado para usuarios nuevos → `_tour.py`

## Trampas

- `fmt_ars`/`fmt_usd` toleran NaN a propósito (`_is_nan`): no reemplazar por f-strings directos.
- `fmt_pct`/`fmt_pct_signed` se borraron el 22/9/2026 (no las usaba nadie). Para un porcentaje nuevo, agregalo acá con la misma tolerancia a NaN.

## Estado

- **Funciona:** en producción.
- **17/10/2026 (Fase C, rebranding):** los avisos del tour (`_tour.py`) nombran las pestañas sin emojis (**Transacciones**, **Diario**, **Mensual**, **Configuración**), igual que las pestañas, que ahora usan íconos Material. Sin cambios de lógica.
- **2026-12-15 (Claude, Sonnet 5.5):** `_format`: `fmt_usd` (USD 1.505,40), `fmt_pct` (coma decimal, menos ASCII), `fmt_mes_corto` y `MESES_CORTOS_ES`. `_semaforo.py` (nuevo, puro): criterio verde/ámbar/rojo por grupo y «Sin meta». `_graficos.py` (nuevo): `eje_fechas_en_espanol` para ejes de fecha de Plotly.


## Proximo paso

—

- `fmt_pct`/`_es_ar` viven ahora en `core/formato.py` y `_format.py` los re-exporta; `_semaforo.GRUPO_TOTAL_GASTOS` nombra el grupo de la fila TOTAL GASTOS (17/12/2026).
