# Archivo histórico de ESTADO.md

> Narrativa completa de las Fases 3a, 3b y el arranque de la Fase 4, movida acá el
> **2026-08-18** para que `ESTADO.md` vuelva a ser una foto y no una crónica.
> **Nada se borró:** esto es el texto original tal cual estaba. La crónica por
> módulo sigue en cada `bitacora_de_trabajo.md`; el changelog global en `/BITACORA.md`.

---

## ⏭️ Próximo paso concreto

**Fase 3a — Cartera NATIVA (construir; diseño cerrado en ADR-0003).** Orden de construcción (5 pasos):

> **Paso 1 ✅ HECHO (2026-07-23).** Parser del broker construido y testeado: `places/inversiones/cartera/parser.py` (rescatado del borrador untracked, 3 arreglos) + `places/inversiones/cartera/__init__.py` + `tests/test_cartera_parser.py` (43 tests).
>
> **Excel-oráculo actualizado y reconciliado (2026-07-23).** Franco pasó el export completo de inviu + la Tenencia del broker al 24/7. Se reconstruyó `Inversiones.xlsx` (respaldo del original en "Inversiones - respaldo pre-2026-07-23.xlsx"): crudo = export + saldos sintéticos + ajuste de ratio SPY (+70, confirmado); Procesado con fórmulas 1:1 y **columna Moneda alineada**; Config con SATL/UNH/CEG; Resumen corregido (salteaba NBIS, duplicaba GGALX); MEP=1519,725, BTC=65877. **Recalculado con LibreOffice: 20/20 posiciones EXACTAS vs broker.** El parser reprodujo 19/20 solo con movimientos+seeds (la brecha SPY es el ajuste de ratio externo) → validación fuerte del motor.
>
> **Paso 2 ✅ HECHO (2026-07-23).** Modelo de datos **M9** (aditivo, `core/db.py`): `cartera_instrumentos`, `cartera_movimientos` (con `tc_mep` NULL hasta paso 3, `UNIQUE(user_id, hash_dedupe)`), `cartera_precios_cache` — **scope por user_id** (la cartera es personal). `tests/test_cartera_db.py` (8 tests).
>
> **Ingest + reconciliación ✅ HECHO (2026-07-23).** `places/inversiones/cartera/ingest.py` (instrumentos desde Config + `importar_movimientos` con dedupe) y `posiciones.py` (portan `Resumen Cartera`). Gate `tests/test_cartera_recon.py`: parte del crudo del Excel → parser → posiciones y **reconcilia exacto contra `Resumen Cartera`** (verificado con el Excel recalculado; se saltea sin romper CI si no hay Excel/caché — corre local con `CARTERA_XLSX`). `tests/test_cartera_ingest.py` (5). Suite **170 passed, 1 skipped**.
>
> **Paso 3 ✅ HECHO (2026-07-23).** `core/market_data/` con `fetch` inyectable (tests sin red): `mep.py` (serie histórica, último hábil anterior, caché, fallback, override) y `precios.py` (data912 ARG + yahoo BTC, caché, override, **bonos /100**), más `ingest.congelar_tc_mep` (idempotente). **⚠️ El BCRA NO publica MEP** (sirve el mayorista A3500: 1.480,86 vs MEP 1.521,9 al 22/7) → supuesto del ADR-0003 corregido en **ADR-0004**: fuente `argentinadatos` (elegida por Franco; cubre 419/419 días hábiles del historial). **Humo real: 585 movimientos del Excel importados con TC congelado en las 585 filas, cero fechas sin dato.** `tests/test_market_data.py` (18). Suite **188 passed, 1 skipped**.
>
> **Paso 4 ✅ HECHO (2026-07-23) — la Cartera ya vive en la app.** `posiciones.py` con costo promedio ponderado + costo USD a TC histórico; `kpis.py` (valuación con precio inyectable; el costo de lo que no tiene precio no entra a los totales); **`view.py`** cableada en la pestaña Cartera: KPI cards con tokens Cosmic Slate (tabular-nums, signo+flecha+color), tabla es-AR, **upload del export del broker** (dedupe + congelado de TC en el mismo flujo), carga de instrumentos desde Config, caché de 5 min y estados empty/error. Scope por usuario (`CARTERA_USER_IDS`, default solo Franco). `tests/test_cartera_kpis.py` (12). **Verificado end-to-end con datos reales: $15.490.098 / US$10.101 · +19,8% · 23 posiciones.** Suite **200 passed, 1 skipped**.
>
> **Rendimiento completo ✅ HECHO (2026-07-23, a pedido de Franco — adelanta parte de 3b).** Las amortizaciones son rendimiento y no se computaban ($6.345.528 en flujos afuera), y las 6 letras vencidas figuraban con cantidad residual. Ahora: **cierre de vencidos** usando la señal del propio Excel (`Config!L = NO`, sin heurísticas) y **rendimiento completo** (realizado en ventas + no realizado + amortizaciones/rentas/dividendos) **en ARS y en USD al MEP del día de cada operación**. ⚠️ Bug corregido en el camino: la amortización devuelve **capital + interés** — sin descontar el capital, las letras daban ~100-113%; se agregó `costo_amortizado_*`. Tras el fix, cada letra reproduce exactamente el cálculo manual (S15G5 +3,8% ARS / **−3,6% USD**).
>
> ⚠️ **CORREGIDO (mismo día, lo detectó Franco).** Los primeros números (+31,3% / +16,9% sobre US$25.219 "invertidos") **eran incorrectos**. Tres errores: (1) el denominador era la suma de todas las compras — capital *rotado*, que cuenta la misma plata cada vez que se reinvierte — en vez del **capital aportado** (depósitos − retiros); (2) los **saldos iniciales sintéticos están en USD** (las 3 compras suman exacto el depósito que las cubre) y se tomaban como ARS, subvaluando el capital inicial ~1.000×; (3) **la suma por instrumento no sirve como total de cartera**: al pasar importes USD a pesos con el TC de cada fecha, la devaluación infla el resultado — verificado en pesos (sin efecto FX): $9,92M por componentes contra $2,27M por patrimonio.
>
> **Método adoptado: patrimonio** (el único verificable; es el que define el panel `General` del Excel): `resultado = (tenencia + efectivo) − (depósitos − retiros)`, cada aporte al MEP de su fecha. `saldos_efectivo()` reconstruye el cash y se contrastó contra el broker (ARS $27.530 vs $26.069; USD 72 vs 54,5).
>
> **Números correctos:** capital aportado $13.162.628 (**US$11.338**) · patrimonio hoy $15.544.931 (US$10.137) → **+$2.382.303 (+18,1%) en pesos, −US$1.201 (−10,6%) en dólares**. Suite **209 passed, 1 skipped** + **recon verde**.
>
> 🧭 **Lección para quien siga:** todo agregado de una cartera bimonetaria debe contrastarse contra una identidad contable independiente (patrimonio vs aportes) **antes** de mostrarse. Sumar operación por operación parece razonable y da resultados muy equivocados.
>
> ⚠️ **HALLAZGO ESTRUCTURAL (M10): el export de movimientos NO alcanza para reconstruir la cartera.** Franco detectó que faltaba el 35% del total. Dos casos probados: (1) el **pagaré `#UMV060770008`** — su movimiento (`Compra cheque`) trae el monto pero **no la cantidad**, y la posición real vale **US$5.359**; (2) los **ajustes de ratio de CEDEAR** (SPY) no generan movimiento. **Solución: dos fuentes complementarias** — movimientos = histórico (costos, aportes, rendimiento); **tenencia del broker = foto actual** (cantidades y precios). Su diferencia **es** la reconciliación contra el custodio. Implementado en `tenencias.py` + **M10** (`cartera_tenencia`, `cartera_tenencia_meta`) + `Posicion.cant_broker` (manda sobre lo derivado; si el ticker **no** está en la tenencia se conserva lo derivado, porque hay tenencias fuera del broker: **el Bitcoin**).
>
> **Números con las dos fuentes:** patrimonio **US$15.757** (posiciones US$15.685 incl. BTC + efectivo US$72) vs tenencia del broker US$15.575 (sin BTC). Aportado US$11.338 → **+US$4.419 (+39,0%) en dólares · +$10.783.811 (+81,9%) en pesos**. Suite **218 passed, 1 skipped** + recon verde.
>
> 📌 **Para Franco:** la reconciliación detectó que **ASML** está marcado `Activo en cartera = NO` en `Config` del Excel pero el broker informa 15 unidades — conviene corregirlo en la planilla.
>
> ✅ **Bitcoin cerrado (3ª objeción de Franco, también correcta):** su posición vale US$203,04 y la app mostraba US$192. **La causa era la CANTIDAD, no el precio**: el Excel solo tenía el saldo inicial (0,003) y la tenencia real es **0,00316847** (Binance). Con la cantidad correcta: US$202,91 (13 centavos de diferencia por el movimiento del precio). Se agregaron **tenencias manuales** (`set_tenencia_manual`, fecha reservada `"manual"`) para activos fuera del custodio: mandan sobre los movimientos y no se pisan al reimportar la foto del broker.
>
> **Precios: precedencia override → broker → cripto/yahoo → mercado vivo/caché.** Con tenencia importada se usan los precios del broker, así los totales coinciden con lo que Franco ve.
>
> 🔍 **Los US$86 de diferencia — explicados:** las fórmulas del export de tenencias calculan con la columna **C (Cantidad)**, que viene **vacía**, no con la **E (Disponibles)**. El "Total" del propio archivo daría 0 → los 15.489 que ve Franco vienen de la **pantalla del broker** (precios en vivo), no del archivo. Nuestra suma es correcta para los precios congelados del export. Decisión de Franco: ruido de precios aceptable (0,55%).
>
> **Números finales del día:** patrimonio **US$15.778** (broker US$15.575 + BTC US$203) · aportado US$11.338 → **+US$4.440 (+39,2%) en dólares · +$10.815.664 (+82,2%) en pesos**. Suite **221 passed, 1 skipped** + recon verde.
>
> 💡 **En MEJORAS:** traer la tenencia de cripto directo de **Binance** (read-only — el agente no opera) y las **amortizaciones parciales** de bonos vivos (hoy suman como flujo sin reducir tenencia; con vencimiento total ya funciona).
>
> 🔄 **Consolidación al 30/7/2026 + pagaré con su tasa.** Franco subió movimientos al 30/7 y tenencia al 29/7. **Dedupe verificado en producción real: de 586 movimientos, 580 ya estaban y entraron solo los 6 nuevos.**
>
> ⚠️ **ORDEN DE IMPORT (fácil de romper):** importar **solo** del export del broker **pierde los saldos iniciales sintéticos**, que existen únicamente en el Excel → el aportado caía de US$11.534 a US$4.941 y las posiciones daban negativas. **Siempre: Excel primero (base histórica), exports del broker encima** (el dedupe se encarga).
>
> 💵 **El pagaré, resuelto** (era el 35% de la cartera y no computaba costo): `"Compra cheque"` ahora mapea a COMPRA, `_extraer_ticker` reconoce el formato `"Boleto / … / #UMV060770008 / U$S"`, `_es_instrumento` acepta tickers con `#` (no están en Config) y `_base_ppc` toma la cantidad de la tenencia cuando el movimiento no la trae. Ahora computa costo: **invertido US$5.032,12**.
>
> ⚠️ **Corrección de Franco sobre la valuación del pagaré (importante para quien siga).** Se había implementado valuación **devengada** asumiendo que el precio del broker inflaba el valor (daba ~200% anualizado desde la compra). **Franco explicó la mecánica real: los pagarés se compran a DESCUENTO sobre el nominal.** VN US$5.500 comprado en US$5.032,12 → ganancia total US$467,88 = **9,3%, que a un año es el 10% anual**. El precio del broker es el valor presente, que **converge al nominal** al acercarse el vencimiento: no está inflado, y los ~US$400 de hoy son ganancia real devengada. **El precio del broker es el default correcto.** M11 (`tasa_anual_usd` + `precio_devengado()`) queda disponible solo para instrumentos sin mercado **cuyo precio el broker no informe**; no se aplica salvo carga explícita de tasa. Precedencia: override → devengado (si hay tasa) → **broker** → cripto/yahoo → vivo/caché.
>
> **Números definitivos al 30/7:** patrimonio $23.961.034 / **US$15.741,21** · aportado $13.462.628 / US$11.534,26 → **+$10.498.406 (+78,0%) / +US$4.206,96 (+36,5%)** · **TIR 51,4% anual en pesos, 24,4% en dólares** (602 días). Suite **229 passed, 1 skipped** + recon verde.
>
> 🧭 **Lección:** antes de "corregir" un dato del custodio, entender la mecánica del instrumento. Un pagaré comprado a descuento no devenga linealmente desde el costo.
>
> ⏱️ **Horizonte temporal + TIR (2026-07-23).** El acumulado no dice nada sin el tiempo, y anualizarlo dividiendo por los años sería incorrecto: hubo **24 aportes** entre 12/2024 y 07/2026, cada uno invertido un plazo distinto. Se implementó `flujos_de_capital()` + `tir()` (XIRR por **bisección** — Newton diverge con flujos irregulares), validada contra casos conocidos. **Período: 05/12/2024 → 24/07/2026 = 596 días (19,6 meses).** Acumulado +39,2% USD → **TIR 26,0% anual en dólares · 53,6% anual en pesos** (el CAGR simple daría 22,4%, subestimando). Suite **225 passed, 1 skipped**.
>
> 📌 **Nota para el gate:** `tests/test_cartera_recon.py` llama a `posiciones()` **sin** instrumentos a propósito — compara el plano que calcula el Excel (cantidades brutas). El cierre de vencidos es una capa deliberada por encima de la planilla; pasar instrumentos ahí haría fallar el recon por la mejora, no por un error.
>
> **Paso 5 ✅ HECHO (2026-07-30) — FASE 3a COMPLETA.** El gate ya validaba cantidades; ahora también los **costos en USD** con la metodología del Excel (**MEP único**, replicando su col K sumada en col H): **reconcilian los 49 tickers comparables**. La vista sigue usando el TC histórico por operación (más fiel); el modo MEP único existe solo para reconciliar. La divergencia de **AE38/GGAL/BITCOIN** (saldo inicial en USD que el Excel toma como ARS) quedó **congelada en un test propio** que falla si algún día la planilla se corrige — así no se puede olvidar. `tests/test_cartera_recon.py` (3 tests, los 3 verdes).
>
> **Próximo: merge a `main` + `fly deploy`** (hoy el trabajo vive en `fase-3a/cartera-nativa`, que Fly no despliega). Después **3b**: realized PnL por trade, cauciones/dividendos como rendimientos, análisis por sector y tipo de renta, y **amortizaciones parciales** de bonos vivos (hoy suman como flujo sin reducir tenencia).

1. **Parser del broker** (`places/inversiones/cartera/parser.py`) + tests. ✅ HECHO. Spec relevada del Excel:
   - **Formato viejo** (8 cols): Operación | Concertación | Liquidación | Descripción | Monto | Cantidad | Precio | Moneda. ⚠️ la col Moneda es poco confiable (hay compras ARS marcadas USD); inferir de la descripción/ticker (sufijo D = USD) y magnitudes.
   - **Formato nuevo** (desde ~mayo 2026, filas 2-32 del crudo): SIN columna Operación — arranca en Concertación; el tipo se infiere (monto<0+cantidad>0=compra; monto>0+cantidad<0=venta; "CC |"=caución; sin cantidad y monto chico=dividendo/retención según signo).
   - **12 categorías** (según `Movimientos Procesado`): COMPRA, VENTA, DIVIDENDO, RETENCION, RENTA, AMORTIZACION, CAUCION_COL, CAUCION_VTO, REMUNERACION, DEPOSITO, RETIRO, OTROS.
   - **Reglas del LEEME**: dividendos solo línea USD (la espejo ARS negativa se ignora); bonos ARS y USD dividen precio por 100; saldos iniciales sintéticos en crudo filas 525-528 (NO descartar); ticker se extrae de "TICKER | Descripción".
   - Dedupe por hash (fecha+operación+descripción+monto) para la carga recurrente.
2. **Modelo de datos**: tabla `mov_cartera` (migración M9; scope por usuario — solo Franco ve Cartera, configurable) con TC MEP histórico congelado por fila; tabla de mapping tipo hoja Config; caché de precios.
3. **`core/market_data/`**: MEP histórico y actual (BCRA oficial), precios ARG (data912/byma), CEDEARs/BTC (yahoo). Capa por proveedor + caché + override manual. Referencia: `gauss314/skills`.
4. **Posiciones + KPIs + vista** (promedio ponderado, como el Excel) en pestaña Cartera.
5. **Gate `tests/test_cartera_recon.py`**: correr el motor SOLO sobre las filas que el Excel procesó (hasta 19/5/2026) → cantidades y costos ARS deben calzar EXACTOS contra `Resumen Cartera`; USD se reconcilia en modo "MEP actual" (metodología del Excel). Después importar el resto.

⚠️ **Hallazgo clave (avisado a Franco):** el broker cambió el formato del export y el Excel NO procesa los movimientos desde el 20/5/2026 — hay 31 filas (compras NBIS/ASML, cauciones, dividendos) fuera del Total Cartera de la planilla. Nuestro parser debe manejar ambos formatos; la app quedará más al día que el Excel.
✅ Los 2 `#REF!` (Resumen Cartera L4/P4) están **resueltos**: Franco ya borró la fila 32 de `Movimientos Procesado` (verificado 2026-07-23 — no queda ningún `#REF!` en el libro; las fórmulas saltan de `Crudo!B62` a `B64`).

⚠️ **Hallazgo nuevo (2026-07-23): la columna Moneda de `Movimientos Procesado` (col F) está desalineada ~30 filas** — lee la moneda de otra operación (p. ej. un dividendo JPM real `USD.C` queda etiquetado `ARS`). Explica en parte la "columna Moneda poco confiable". **No afecta las cantidades** del recon (Resumen usa Δ Cantidad, col N); toca costos de compras solo donde la moneda mal leída se voltea (raro: las compras son casi todas ARS; los USD son dividendos/cauciones, que no son compras). El parser **infiere** la moneda, así que la app es inmune y más correcta que el Excel. En el paso 5 se reconcilia contra la moneda **corregida** (releída de la fila alineada) y se documenta la divergencia. Franco puede querer arreglar la col F de su Excel aparte (no se toca sin permiso).
### 🐛 Cierre del 30/7: dos bugs que Franco encontró usando la app en producción

Los detectó él, no los tests — la única forma de encontrarlos era **reimportar en el orden en que se usa la app de verdad**.

1. **`ticker_base` se guardaba al importar y quedaba mal grabado.** Franco importó los movimientos **sin** el mapa de instrumentos: las variantes en dólares no se plegaron (`SPYD` como posición aparte de `SPY`). Lo grave es que **reimportar con el Excel NO lo corregía**: el dedupe salta las filas ya existentes, así que el error se volvía permanente — 37 posiciones en vez de 22, variantes D sueltas, cantidades negativas en los tickers base y costo inflado. → **`ingest.remapear_tickers_base()`**: al cargar el Excel repara las filas ya importadas (65 en la cartera de Franco), idempotente.
2. **`view._instrumentos_de_db` no leía la columna `activo`.** Todo quedaba como vigente, así que las letras vencidas y GGALX seguían figurando "abierta" con su cantidad residual (el vencimiento entra como AMORTIZACION y no descuenta unidades). → una línea.

**Antes → después:** 37 → **22** posiciones · 9 → **0** sin precio · patrimonio US$14.794 → **US$15.742** · resultado +28,3% → **+36,5%** · TIR 19,2% → **24,4%**. 4 tests de regresión en `test_cartera_ingest.py`.

🧭 **Lección:** guardar un valor **derivado** en el momento del import es una trampa si el import puede correr sin todo el contexto — el dedupe después impide que se autocorrija. O se deriva al leer, o hay una reparación explícita.

⚠️ **Falso positivo de deploy (anotado para no perder tiempo de nuevo):** `fly deploy` avisó *"The app is not listening on the expected address"* y solo mostró `/.fly/hallpass` escuchando. **La app estaba perfecta** (`fly status` → `started`, check passing; `/_stcore/health` → `ok`). Es una carrera de tiempos: Fly mira el puerto durante el arranque y `grace_period` está en `"30s"`. Antes de tocar código: `fly status` + `fly releases` + el health endpoint. Si molesta, subir `grace_period` a `"60s"` en `fly.toml` (1 línea, sin efecto en runtime).

### ⏭️ Fase 3b — Rendimientos finos (EN CURSO desde 2026-07-30)

> **Decisión de arranque (Franco, 30/7):** los cuatro puntos comparten una misma limitación estructural — `_acumular()` de `posiciones.py` **agrega sin orden temporal**, así que el realizado de una venta se mide contra el PPC de **toda** la historia, incluidas las compras posteriores a esa venta. Se construye **la línea de tiempo una sola vez** y los cuatro puntos se apoyan ahí. *"Empezá a crear esa línea de tiempo y vamos paso a paso."*
>
> **Paso 1 ✅ HECHO (2026-07-30) — `places/inversiones/cartera/ledger.py`, módulo puro, aditivo, NO cableado.** Recorre los eventos por fecha con **PPC móvil** y emite una `Realizacion` por cierre (fecha, unidades, costo liberado al PPC vigente, resultado ARS/USD, %, días de tenencia sobre la fecha de compra promedio ponderada). Guarda las **retenciones aparte** de los dividendos (insumo del punto 3). Reglas: ante misma fecha primero la COMPRA (el export no trae hora); vender más de lo registrado **no inventa costo** (marca `descubierta`); compra sin cantidad (pagaré) acumula costo y avisa. `tests/test_cartera_ledger.py` (17 tests).
>
> **Impacto medido sobre el crudo real (585 movimientos, 46 ventas):** el realizado en pesos cambia en **9 tickers**; total $3.297.014 → **$3.145.965 (−$151.050, −4,6%)**. **Patrimonio, TIR y el gate de recon son inmunes** (el método del patrimonio no suma operación por operación). Dos mecanismos:
> 1. **`SPY` (−$688.510, el mayor):** el ajuste de ratio está en el crudo como **compra de 70 unidades a costo cero fechada el 23/7/2026**, tres meses **después** de la venta del 20/4/2026. Con PPC global esas unidades gratis diluyen el promedio de toda la historia y se aplican **hacia atrás**: $1.122.268 informados contra **$433.757** reales (+31,5% en 143 días). Un evento retroactivo no puede cambiar el resultado de una venta ya hecha.
> 2. **`TGNO4` (+$39.239) y 7 más:** comprar, vender y recomprar más caro. Vendió 30 el 27/10/2025 a $3.183 compradas a $3.132 → **+$1.540 real**, pero hoy la app informa **−$37.700** porque la compra de diciembre a $4.870 sube el promedio histórico.
>
> ⚠️ **Caveat de la medición:** se corrió sobre el crudo con objetos del parser, **sin TC congelado** (las compras en USD aportan ~0 al costo en pesos) → los **absolutos** se moverán al correrlo contra la DB; la diferencia entre métodos usa los mismos insumos y no cambia. **Repetir contra la base antes de cablear.**
>
> ⚠️ **Convención de amortización (dato de dominio de Franco, adoptada):** en Argentina la amortización va **por precio, nunca por nominales** — el broker deja la cantidad quieta. Por eso `AMORTIZACION` no toca cantidad ni costo en el ledger. Cubierto por test.
>
> ⚠️ **Supuesto corregido con datos reales — AE38 NO amortizó todavía.** El 9/7/2026 se cobró **solo cupón**: US$89,65 sobre 3.604 VN = **2,4875 por cada 100**, exactamente la misma tasa por nominal que los cupones de 9/1/2025 (US$237,50 sobre 9.500), 10/7/2025 y 9/1/2026 (US$236,31). Con una amortización del 4,545% ese cupón habría sido US$85,56. Los 3.604 VN actuales salen de la **venta** de 5.896 el 6/7/2026, no de una amortización. **Primera amortización de AE38: 9/7/2027** (22 cuotas semestrales del 4,545% hasta el 9/1/2038). **AN29 es bullet** (100% al 30/11/2029, cupón 6,5% semestral). → **Ningún instrumento de la cartera amortiza parcialmente antes de julio de 2027.**
>
> **Paso 2 ✅ HECHO (2026-07-30) — el realizado por operación ya está en la app.** **`ADR-0005`** registra la decisión (PPC vigente al vender; se mantiene costo promedio ponderado, FIFO sigue en MEJORAS; el realizado por ticker deja de coincidir con el Excel a propósito). `kpis.valuar(cronologico=...)` y la sección **"Operaciones cerradas"** en la vista: 3 KPI cards + una fila por venta con PPC del día, precio, resultado ARS/USD y **días de tenencia**. Sin ledger, `valuar()` conserva el comportamiento anterior → el gate de recon no se toca.
>
> ⚠️ **Consistencia obligatoria (casi me lo como):** el realizado y el costo del remanente **van juntos**. Enchufar solo el realizado dejaba cada ticker medido mitad con un método y mitad con el otro, y rompía la identidad `costo liberado + costo remanente = total comprado` (en ASML, por $104.552). `Ledger.plano_por_ticker()` devuelve las cuatro cifras juntas y hay **test de la identidad**.
>
> **Verificación end-to-end con datos reales** (585 movimientos con MEP congelado + foto del 30/7): **valor de cartera idéntico** ($23.900.213) → **patrimonio, aportado, resultado total y TIR intactos**. Costo de la tenencia $21.070.343 → $20.640.875; no realizado $2.829.869 → **$3.259.338**; realizado $6.063.678 → $5.630.023; rendimiento sobre costo 13,4% → **15,8%**. Cambian 8 PPC (ASML 11.677→18.647, SPY 23.519→15.679, GGAL, TGNO4, VIST, NU, NVDA, MELI). **45 operaciones, 38 ganadoras**; mejor **AE38 +97,7% en 578 días**, peor **AGRO −31,8% en 130 días**.
>
> ✅ **ASML — RESUELTO el mismo día.** La compra del 16/5/2025 figuraba como 9 unidades a **$60,10** ($543,05): **el broker le sacó dos ceros**, fueron a **$6.010**. Lo detectó sola la guarda nueva `Realizacion.sospechosa` (>1.000%). Corregido **en la app y en el Excel**: la venta del 21/1/2026 pasa de un absurdo +22.754% a **+$69.802,85 (+128,5% ARS / +80,2% USD en 250 días)** — es, legítimamente, la mejor operación de la cartera. Realizado total $5.630.023 → **$5.576.261**; operaciones a revisar 4 → **3**.
>
> **Cómo se corrige un movimiento (importa para la próxima vez).** `parser.clave_dedupe()`/`hash_dedupe()` centralizan la regla de identidad, e `ingest.corregir_movimiento()` **recalcula el hash** al corregir → después de corregir en la app y poner los mismos valores en el Excel, reimportar **dedupea**. Si se corrigiera **solo** el Excel, la compra entraría de nuevo y quedarían **18 unidades de ASML donde hay 9**: las dos rutas están congeladas en tests (`..._deja_el_hash_que_produciria_el_excel_corregido` y `..._el_excel_arreglado_DUPLICA`). En la vista: expander "Corregir un movimiento mal informado por el broker".
>
> **Excel de Franco:** `Inversiones.xlsx` → `Movimientos Crudo` E460/G460 corregidos, con respaldo en *"Inversiones - respaldo pre-fix-ASML 2026-07-30.xlsx"*. **Edición quirúrgica sobre el XML del .xlsx** — un round-trip de openpyxl le borra formato condicional y extensiones a un libro de 16 hojas. Verificado: 16 hojas, 586 filas, resto intacto.
>
> 📌 **PARA FRANCO — segundo candidato, NO tocado: `TTM26`.** Un barrido de precios anómalos (cada precio contra la mediana de su ticker) marcó 12 filas; 11 son legítimas (compras en USD, donde el precio está en dólares). La que queda: la compra del **4/2/2026 de 17.395 nominales por $17,78** (precio 0,00102) cuando ese mismo día compraste a 1,458. Si el precio correcto fuera ~1,40, el costo del bono pasa de $633.940 a $658.275 y su resultado de **+13,3% a +9,1%**. **Chequealo con el broker**: no lo toqué porque el +13,3% es el número que validaste a mano el 23/7.
>
> ✅ **DESPLEGADO (2026-07-30).** Merge del PR #3 a `main` (`8f020b9`) y `fly deploy`. Verificación previa hecha por Franco en su venv de Python 3.11: **284 passed, 0 skipped**, con el gate de recon en **3/3 contra el Excel ya corregido** — el `Resumen Cartera` de la planilla computa ASML en **$334.016,68** (= 54.305 + 279.711,68), el mismo número que la app. La corrección quedó validada por el oráculo, no solo por los tests propios.
>
> **Punto 3 ✅ HECHO (2026-07-30) — `rendimientos.py` + sección "La plata quieta".** Las cauciones **no son instrumentos** (pseudo-ticker `CC`), así que su rendimiento estaba dentro del efectivo pero sin nombre. Relevado sobre los datos reales (no supuesto): **colocación y vencimiento comparten la fecha de concertación** y el plazo sale de la diferencia entre las **liquidaciones**. **101 pares, cero huérfanas.** Dividendos netos de retención por instrumento + cuenta remunerada.
>
> ⚠️ **La tasa va ponderada por capital y tiempo**, no es el promedio de las TNA: promediarlas le da el mismo peso a una caución de $20.000 por un día que a una de $2,7M por cinco. Test sintético donde el promedio simple da **48%** y la tasa real **5,3%**.
>
> **Identidad independiente (lección de 3a), en test y con datos reales:** el interés apareado es idéntico al **neto de todos los movimientos de caución** — cálculo que no depende del apareo. Da **$33.365,31** por las dos vías.
>
> **Números (dic-2024 → jul-2026):** 101 cauciones · interés **$33.365,31** · **TNA ponderada 25,60%** (2024: 24,48% · 2025: 29,31% · 2026: 21,38%) · dividendos 62 cobros, **$89.086,78** brutos − **$5.190,66** de retención = **$83.896,12** netos · remunerada **$3.300,98** · **total caja $120.562,41**. Retenciones muy distintas por papel: GGAL 10,9%, TGNO4/BMA 7,1%, CEDEARs en dólares 0%. Las TNA más altas de la serie (hasta 105%) son todas de **octubre 2025** — el apretón pre-electoral quedó registrado solo.
>
> **⚠️ Es atribución, no plata nueva:** ya estaba todo dentro del patrimonio. La vista lo dice explícitamente.
>
> **Punto 4 ✅ HECHO (2026-07-30) — `analisis.py` + sección "Cómo está repartida". FASE 3b COMPLETA.** Decisión de Franco: tipo de renta como corte principal (cobertura total) y sector como capa secundaria solo donde el dato exista. El snapshot del scoring ya trae **100 empresas**, no las ~20 que decía este archivo.
>
> **Dos decisiones para no repetir errores viejos:** el porcentaje se mide **contra el patrimonio con el efectivo adentro** (si no, la caja desaparece del cuadro), y se agrega **solo el resultado no realizado** — sumar el total por grupo repetiría la trampa de 3a.
>
> ⚠️ **Dos cosas que no cerraban en la primera corrida, encontradas mirando los números reales:** (1) el **pagaré, el 34% de la cartera**, caía en "Sin dato" porque su ticker empieza con `#` y nunca estuvo en `Config` → se reconoce por el ticker y es **renta fija** (se compra a descuento); (2) el corte por sector se diluía a un **"Sin dato" del 74,6%** porque entraban bonos, pagaré, cripto y efectivo — a esos **no les falta el sector: no tienen** → `por_sector` mira **solo la renta variable** y la cobertura pasó de un 25% engañoso a un **65,7% real**.
>
> **Foto de la cartera al 30/7 (patrimonio $23.962.038):** renta fija **60,1%** ($14.406.991, 3 posiciones) · renta variable **38,3%** ($9.183.750, 18) · cripto 1,3% · efectivo 0,3%.
>
> ✅ **SECTOR E INDUSTRIA AUTOMÁTICOS (2026-07-30, pedido de Franco).** `core/market_data/sectores.py` + **M12** (`cartera_sectores`): cascada **override → scoring → Yahoo `v1/finance/search`** (sin autenticación; ⚠️ `quoteSummary` exige un *crumb* con cookie y devuelve `Unauthorized` — probado). `fetch` inyectable, caché en DB, **caché negativa** (si no, un ticker desconocido dispara una búsqueda en cada carga), coincidencia **exacta** de símbolo (buscando `URA` aparece `UROY`), sufijo **`.BA`** para las argentinas, y los pagarés no se consultan. **Cobertura 100% de la renta variable, cero "Sin dato"** (antes 65,7%). `tests/test_market_data_sectores.py` (18 tests, sin red). Suite **342 passed, 3 skipped**.
>
> **Los ETF no tienen sector porque son una canasta** → etiqueta desde el nombre del fondo: **ETF · Oro / Uranio / Cobre / S&P 500**.
>
> 📌 **Decisión de Franco:** Yahoo clasifica **TGNO4** como **Energy · Oil & Gas Midstream** (GICS mete el transporte de gas en Energía), no Utilities. Eligió que **mande Yahoo** para quedar comparable contra el estándar; el **override manual gana siempre** y tiene UI.
>
> **Sector (sobre renta variable):** ETF · S&P 500 22,1% · Technology 21,5% · Energy 12,3% · Financial Services 11,3% · Consumer Cyclical 10,7% · Communication Services 9,3% · ETF Uranio/Oro/Cobre 7,5% · Healthcare+Utilities+Industrials 5,3%. **Con el nivel de industria aparece que el 21,5% de Technology es 16% en semiconductores** (NVDA + TSM + ASML).
>
> **Próximo paso concreto:** **desplegar los puntos 3 y 4** (merge del PR + `fly deploy`) y arrancar la **Fase 4** con `docs/PROMPT-INICIO-FASE-4.md`. El punto 1 de la 3b (amortizaciones parciales) queda en `MEJORAS.md` con motivo: la primera amortización real del AE38 es el **9/7/2027** y todavía no se puede saber si el precio del broker vendrá por 100 de nominal original o residual.

**Los cuatro puntos, en orden:**

- ✅ **Realizado por operación** (punto 2) — hecho: motor cronológico + ADR-0005 + sección "Operaciones cerradas".
- **Amortizaciones parciales** de bonos vivos: un evento más de la misma línea de tiempo. Importante pero **no urgente** (primer evento real: 9/7/2027). Falta resolver, cuando llegue, si el precio del broker viene por 100 de nominal **original** o **residual** — se decide con la foto de la tenencia del día que amortice, no antes.
- ✅ **Cauciones y dividendos como rendimientos** con su propia tasa — hecho: `rendimientos.py` + sección "La plata quieta". **Falta desplegarlo.**
- 🔵 **Análisis por sector** (reusar el sector del snapshot de scoring) y por **tipo de renta** — **el que sigue**. Ojo con la cobertura: la cartera es casi toda CEDEARs y el scoring cubre ~20 tickers; el corte por tipo de renta sale de `categoria_activo` y está disponible hoy.
- Renta fija (`Renta fija ARG.xlsx`) NO va en cartera: futura sección de análisis de mercado (está en MEJORAS).
- Pendiente de Franco (opcional): feedback sobre el formato del **export a Excel** de la cartera.

**Pendientes menores:**
- Retirar `radar-financiero` cuando la superapp esté validada unos días (`fly apps destroy radar-financiero`).
- Generar `requirements.lock` para builds reproducibles (ver `docs/DEPLOY.md`).
- Dominio personalizado (FreeDomain o propio): decisión de Franco, queda para el final — es estético. Pasos en `docs/DEPLOY.md`.

### 🔴 Fase 4 — arrancó por el RESPALDO (2026-07-30)

**Backlog del Lugar A relevado** (traído de `Mis-Finanzas-App`). Dos ítems ya estaban hechos: **D2 Grupo familiar** (el más grande, 4-5 días) desde el 17/7, y la **Sección 9 (módulo de inversiones)**, superada por las Fases 3a/3b. ⚠️ **Su decisión cerrada *"NO reemplazar el Excel de Inviu"* está REVERTIDA por ADR-0003** — anotarlo al traer el backlog, o el próximo que lo lea la toma como vigente.

**Orden propuesto y aceptado por Franco:** (1) respaldo ✅ · (2) CI · (3) voz consistente + hitos · (4) importador CSV con LLM · (5) API sidecar → WhatsApp.

⚠️ **El agujero que se encontró (no era una mejora, era un riesgo):** los backups automáticos viven **en el mismo volumen de Fly que la base**; solo los disparaba el Lugar A —**importar 585 movimientos de cartera no dejaba ninguna copia**—; el `backup_remoto.ps1` de la app vieja **no existía en la superapp**; el `RUNBOOK.md` eran 5 líneas de placeholder; y **nunca se ensayó un restore** (estaba en el backlog desde julio, sin tildar). **Lo irreemplazable son las transacciones personales:** la cartera se reconstruye del Excel, los gastos no existen en ningún otro lado.

**Hecho:**
- **`scripts/backup_remoto.ps1`** — copia externa que verifica antes de darla por buena (`integrity_check` + transacciones + movimientos) y falla si baja vacía. La purga conserva siempre las 3 más recientes aunque sean viejas.
- **`scripts/restaurar_backup.ps1`** — no existía en ningún lado. Simulacro por defecto; respalda producción **antes** de pisarla; para la app, sube, **borra `-wal` y `-shm`** (sin eso SQLite mezcla la base restaurada con el diario de la vieja y queda corrupta) y verifica el health.
- **Backup disparado por la cartera:** `importar_movimientos`, `corregir_movimiento`, `guardar_foto`, `set_tenencia_manual`. La copia se saca **antes** de escribir, así sirve para deshacer.
- **`tests/test_backup_restore.py`** (5 tests): ciclo completo respaldar → perder → restaurar → verificar, y que la purga nunca se lleve la última copia buena.
- **`docs/RUNBOOK.md`** de verdad, con la tabla de qué se puede reconstruir y qué no.

✅ **Ensayo de restore hecho por Franco (2026-08-04).** El backup remoto y el verificador funcionan contra producción. ⚠️ Se encontraron **dos bugs de PowerShell** en el camino, los dos del mismo tipo — código escrito para un shell corriendo en otro: (1) el restore usaba el here-string `<<<` de bash, que no existe en PowerShell; (2) la verificación pasaba el script Python inline con `python -c` y **PowerShell se come las comillas**, así que Python recibía `ok = c.execute(PRAGMA` y moría con `SyntaxError`. La verificación pasó a **`scripts/verificar_backup.py`**, un archivo de verdad con código de salida y **cubierto por tests** (base válida, sin transacciones, inexistente, corrupta y truncada).

✅ **CI (2026-08-04) — `.github/workflows/tests.yml`.** Corre `pytest` en **Python 3.11** (la del `Dockerfile`) en cada push y PR, **en una máquina limpia**: es la única forma de detectar lo que funciona en la PC de Franco de casualidad. Segundo job **`sin-datos`**: busca `.xlsx`/`.db`/`.csv`/`.env` y claves privadas en el **árbol completo**; el pre-commit hook se puede saltear con `--no-verify`, este no. La suite **no necesita red** (todo `fetch` es inyectable), y el gate de recon aparece como `skipped` porque necesita el Excel, que nunca se versiona.

🐛 **BUG EN PRODUCCIÓN ARREGLADO (2026-08-04) — lo encontró Franco usando la app desde el celular.** `UnboundLocalError: firma_val` al tocar **💸 Agregar gasto**: la app moría entera. `_form_alta_edicion` se bifurca en **modo rápido** / **detallado** y las dos ramas caen al **mismo** guardado, pero `firma_val` se definía solo en la detallada. Desde el teléfono se usa la rápida, y el error aparece **al enviar**, no al mostrar — por eso nunca se había visto. **Fix:** la variable se define antes de la bifurcación; en modo rápido se asume el **miembro activo** del espacio (no se pregunta: esa es la gracia del modo). **`tests/test_transacciones_formulario.py` (10 tests) por AST**: verifica que ninguna variable leída después de la bifurcación esté definida en una sola rama, así atrapa la **clase** de error y no solo este caso. **Verificado reintroduciendo el bug: fallan 3 tests.**

🧭 **Patrón que ya es innegable:** es el **tercer** bug que encuentra Franco usando la app y no la suite. Los tests prueban el camino limpio; él usa el camino real (el celular, el modo rápido, el orden equivocado). Cualquier feature nueva necesita que él la use antes de darla por buena.

⚠️ **El primer CI rojo (2026-08-04) — y por qué NO se arregló como sugería el análisis automático.** `test_kpis.py` y `test_reconciliacion.py` leen `Diario.csv`/`Mensual.csv` de la raíz, que **nunca se versionan**. Las tres opciones que propuso una herramienta externa eran: crear CSV falsos en el workflow, `--ignore` del módulo, o saltear. **Las dos primeras son malas:** `test_kpis.py` compara contra **importes exactos** ($15.014.431 de ingreso anual, entre otros), así que con datos inventados o falla o hay que reescribir los valores esperados —y ahí deja de proteger—; y `--ignore` los borra de la salida. **Se aplicó la convención que el repo ya tenía** desde el gate de recon de 3a: `pytest.skip` con motivo explícito, centralizado en **`tests/_oraculos.py`** (respeta `DIARIO_CSV`/`MENSUAL_CSV`, igual que `ingest.py`). **Verificado en los dos escenarios:** sin los CSV → **23 skipped, cero errores**; con los CSV → **23 passed**.

🧭 **Consecuencia a no olvidar:** los tres tests-oráculo (`test_kpis`, `test_reconciliacion`, `test_cartera_recon`) **solo corren en la máquina de Franco**. Antes de cada deploy hay que correr la suite local, donde el conteo debe dar **0 skipped**. CI protege el resto.

🧩 **AJUSTES DE TENENCIA — M13 (2026-08-04).** Los cinco avisos de *Operaciones a revisar* tenían **tres causas distintas y ninguna era un bug**: un **split** (BYMA 9→18, que el export no informa), un papel **anterior al registro** (TXAR, 300 sin compra) y un **cupón gratis por tenencia** (GGALX, 100). Se construyó `ajustes.py` + tabla `cartera_ajustes`, **separada de `cartera_movimientos` a propósito**: esa tabla es lo que dice el broker, ésta lo que el broker no informa — mezclarlas rompería el sentido de la reconciliación y los ajustes se perderían al reimportar de cero.

⚠️ **La trampa del módulo, y la razón de su regla central.** `capital_aportado()` leía solo `DEPOSITO`/`RETIRO`. Declarar el costo de las TXAR sin más habría hecho que el método del patrimonio contara **$186.751 de ganancia inventada**, porque esa plata entró antes del registro. **Regla implementada: `aporte sintético = costo del ajuste`**, automática y sin decisión del usuario; costo 0 (split, cupón) no genera aporte porque no entró plata. Va también a `flujos_de_capital()` **con su fecha**, o la TIR se calcularía sobre menos capital. **Verificado sobre el Excel real: el realizado baja de $3.092.202,73 a $2.858.763,59, exactamente los $233.439,14 que declaran los ajustes. La identidad cierra al centavo.**

🔎 **ASML: no había duplicado.** El aviso reportaba PPC **$60,34** y `543,05 / 9 = 60,34` exacto — en producción quedó **solo la fila vieja**. El Excel ya está corregido pero la corrección nunca se aplicó a la base. **Se arregla desde el panel de corrección, nunca reimportando** (el hash cambió: un reimport sí crearía el duplicado).

🧪 **`tests/test_nombres_definidos.py` (nuevo).** Salió de un error propio: `backup_db` usado en `view.py` sin importar. Lee el **bytecode** de cada módulo, junta los `LOAD_GLOBAL` y verifica que existan — bytecode y no AST para evitar falsos positivos de atributos y locales. **Verificado al revés:** se reintrodujo el error y el test lo nombró. Cubre la misma familia que el `firma_val`. Suite **434 passed, 3 skipped**.

❌ **RETRACTADO (4/8/2026): el "problema de las 100 GGAL a $4,49" NO existe.** Se afirmó acá y en la bitácora que el saldo inicial de GGAL tenía un costo irrisorio que inflaba la venta de octubre en ~$500.000. **Era un artefacto de la verificación, no un dato malo.**

⚠️ **La causa, que vale como trampa nueva.** La fila del saldo inicial está **denominada en USD** (US$449 por 100 acciones ≈ US$4,49 c/u, que es el precio correcto de GGAL en diciembre de 2024). La simulación se corrió sobre los objetos del **parser**, y el parser **no lleva el TC MEP**: se congela recién al importar (ADR-0004, y está documentado en `posiciones()`). Con `tc_mep=None`, `Evento.importes` devuelve **0 pesos** para todo lo denominado en dólares — así que el costo de esas 100 acciones se computó como **$449 en vez de $476.748**.

**Producción está bien:** PPC de GGAL **$5.188,63** y la venta del 27/10/2025 da **+$339.256,70**. El despeje lo confirma: $476.748 / US$449 = **TC $1.061,80**, un MEP plausible de diciembre de 2024.

🧭 **Lección operativa:** **nunca validar totales en pesos corriendo el ledger sobre objetos del parser.** Sirve para instrumentos en pesos (así se verificaron bien BYMA, TXAR y GGALX) y **miente en todo lo que esté en dólares**. Para totales, la fuente es la DB —con el TC ya congelado— o la app.

✅ **CERRADO Y VERIFICADO EN PRODUCCIÓN (4/8/2026).** Los tres ajustes cargados. Pantalla final: **Operaciones a revisar 5 → 1** (queda solo el pagaré, esperado), **aciertos 38 de 46** sin ninguna "a revisar", **reconciliación 4 → 3 diferencias**, capital aportado **$13.696.067** con el aporte sintético adentro, realizado **$5.432.244**, patrimonio **$24.524.772 / US$16.040**, TIR **26,1% USD**.

🧭 **Detalle que confirma que el mecanismo es correcto:** cargar GGALX **no movió el realizado total**. Esos cupones fueron gratis, así que ya cerraban a costo cero; lo único que cambió es que la app ahora *sabe por qué* en vez de marcarlo como anomalía. Un ajuste bien hecho no debe mover un número que ya estaba bien.

⏭️ **El aviso del pagaré `#UMV060770008` es estructural** (trampa #4: el export trae el monto pero no los nominales) y la valuación ya es correcta porque la cantidad sale de la tenencia del broker. **Pero conviene cerrarlo antes del vencimiento:** cuando el pagaré venza, el movimiento de cobro sí va a traer nominales y el ledger los verá como una venta descubierta. Se resuelve con un ajuste tipo CANJE, cantidad = nominales del broker, **costo 0** (la plata ya entró por la compra).

📌 **Estado real de los ajustes:** BYMA y TXAR cargados y verificados. **Falta GGALX** (el aviso sigue apareciendo). El costo de TXAR quedó marcado como **estimado** ($233.439,14, despejado del −20% recordado) y el aporte sintético se ve en producción: capital aportado pasó de $13.462.628 a **$13.696.067**, exactamente +$233.439.

📌 **PENDIENTE DE FRANCO:** **desplegar** (10 commits esperando, incluido este fix) y **programar el backup diario** en el Programador de tareas. Pasos en el RUNBOOK. El test cubre el mecanismo; lo que no puede cubrir es que `flyctl` esté logueado y que la tarea corra. Si el deploy corta con `cpu_overcommit_exceeded`, la salida está en el RUNBOOK (`--strategy immediate`).

✅ **SESIÓN DEL 5/8/2026 — vencimientos + tanda de correcciones (desplegado).**

* **Vencimientos de renta fija (M14).** Las fechas se leen de la descripción del instrumento; no hubo que cargar nada. ⚠️ **De la renta fija viva de Franco resuelve 1 de 3**: AE38 y el pagaré no traen fecha. Y para el AE38 la pregunta está mal planteada — no vence hasta 2038 pero **amortiza desde el 9/7/2027**.
* **Fuente de cronogramas: encontrada.** `Docta Capital` cubre soberanos, sub-soberanos y ONs, con cashflows, TIR y duration. **Pendiente de Franco: crear la cuenta gratuita.** El límite de 15 req/día alcanza porque un cronograma es dato estático. Detalle en `docs/CRONOGRAMAS-RENTA-FIJA.md`.
* **Scoring eliminado** (pedido de Franco). ADR-0002 marcada como **RETIRADA**. Sectores 100% Yahoo.
* **Bug de edición de transacciones**: una fila con `pasivos` negativo era **imposible de editar**. Arreglado.
* **Composición rehecha**: cortes a ancho completo, gráficos de barras, y corte nuevo de renta fija **por emisor** (soberano/subsoberano/corporativo) y país.

⚠️ **EL INCIDENTE DE LA SESIÓN, y la lección.** El reemplazo masivo de formatos numéricos dejó `mensual.py` con un `SyntaxError`: **esa pantalla estaba caída** y la suite decía *"532 passed"*. `test_nombres_definidos` lo había detectado pero lo trataba como **`skip`** — su regla era "si no importa, salteá", pensada para dependencias faltantes en CI. **Un `SyntaxError` no es una dependencia faltante.**

**Lo encontró Franco mirando que había 2 skipped donde el RUNBOOK dice que tiene que haber 0.** Esa convención se escribió el 4/8 y se ganó el sueldo al día siguiente. Ahora `test_el_archivo_compila` compila todos los `.py` de `core/` y `places/` y **falla** con archivo y línea; compilar no necesita importar, así que corre en CI aunque falten las dependencias. Verificado al revés.

🧭 **Regla que queda:** cuando un número de la suite no da lo esperado, mirarlo **aunque todo esté en verde**. Un `skip` puede estar tapando un `fail`.



---

## Volcado del 17/12/2026 — ESTADO.md antes de la limpieza

> Se mudó tal cual (sin editar) lo que ya cerró o se contradecía con lo vigente: los handoffs anteriores, la tabla «Tarea en curso» y los «Próximos pasos» numerados del -7 al 4. Lo vigente quedó en `ESTADO.md`.

### Handoffs anteriores (comentarios del encabezado)

```
<!-- anterior: 2026-12-14 · autor: Claude (Opus 5.5) · handoff: Secretario para otra persona (ADR-0013) en código y en `main`, sin desplegar; paso a paso para Franco en `docs/SUMAR-UNA-PERSONA.md`. Suite: 1200 passed, 0 failed (también se actualizó `test_scripts_backup`, rojo desde el arreglo del 4/12). Lo de Franco: backup, push, deploy y los pasos del documento. -->
<!-- anterior: 2026-11-19 · autor: Claude (Opus 5.5) · handoff: arreglos del 19/11 (respuesta parcial a la propuesta, «N es categoría», saldo en `resumen`, `Balances.gs`) en código y en verde, commiteado en `main` (`e0b884b`); `Balances.gs` pegado en Google por Franco el 19/11. Lo de Franco: push y deploy. -->
<!-- anterior: 2026-11-07 · autor: Claude (Opus 5.5) · handoff: Fase E, paso 3 en main (ff68f1a) y probado en Fly: 48 BIEN · 2 DUDOSA · 0 MAL · 0 FALLA de 50. Lo de Franco: deploy si falta, `#505 fecha 02/11` para el UCEMA del 28/10 ya cargado, y probar «hola gemini» desde el celular. Lo próximo: paso 4 (agenda, saldos y preguntas libres en lenguaje natural). -->
<!-- anterior: 2026-11-04 · paso 2 cumplido (cero MAL en la cuarta corrida). -->
<!-- anterior: 2026-11-03 · paso 1 de la Fase E en main (7a638c4), apagado. -->
<!-- anterior: 2026-10-26 · autor: Claude (Opus 5.5) · handoff: auditoría de rendimiento terminada (línea base, frentes 1–5, medición final en docs/perf/REPORTE-IMPACTO.md). Frentes 1–4 commiteados en main (7b02f7c), SIN DESPLEGAR (incluye M25, solo un índice). 999 passed, 0 skipped. Revisado el 26/10 antes del deploy (suite + app local con base sintética): en orden. Lo próximo: push y deploy de Franco, y medir en Fly. -->
<!-- anterior: 2026-10-20 · autor: Claude (Opus 5.5) · handoff: Fase D completa y en producción (v39, región iad tras la caída de Fly del mediodía). Falta la prueba real de Franco a fin de mes y cargar GEMINI_API_KEY para las fotos. Lo próximo: balances de la semana por WhatsApp, con docs/PROMPT-INICIO-BALANCES.md en una sesión nueva. -->
<!-- anterior: 2026-10-17 · autor: Claude (Opus 5.5) · handoff: Fase B (briefings de Gemini por el Secretario + evento:/tarea:/agenda) CERRADA en producción, probada punta a punta por Franco. Siguiente: Fase C (dashboard "secretario" + rebranding). -->
<!-- anterior: 2026-10-14 · autor: Claude (Opus 5.5) · handoff: Franco pidió retirar Inversiones entera (ADR-0007). Código, tests y página fuera; tablas cartera_* intactas en la base. Suite 359 passed, 0 skipped. -->
<!-- anterior: 2026-09-27 · autor: Claude (Opus 5.5), autónomo · handoff: el backup externo llevaba un mes sin correr (la tarea no existía y dependía de la sesión de fly, que vence). Copia sacada y scripts arreglados (token de la app, sin cuelgues, aviso en el Escritorio); falta que Franco guarde el token y registre la tarea. Además: aviso de form_motivo silenciado, tests de login, trampa 27 cerrada. Suite 909 passed, 0 skipped. Franco guardó el token, registró la tarea, pusheó y desplegó (v27) el mismo 27/9; verificado. -->
```

### «Dónde estamos» (versión anterior)

- **Fase D — conciliación desde el Secretario (ADR-0009): ✅ CERRADA el 3/11/2026.** Franco confirmó la prueba real de punta a punta (extracto, respuesta, aplicado, saldos y resúmenes de tarjeta). Fotos (paso 6): Franco cargó la `GEMINI_API_KEY` en Fly el 3/11; falta la primera foto real.
- **Fase siguiente: Fase E — lenguaje natural (ADR-0012, aceptada el 3/11/2026).** Plan: `docs/PLAN-LENGUAJE-NATURAL.md`. La clave de Gemini ya está en Fly (3/11), así que el paso 2 puede probar contra Gemini de verdad.
- **Fases A, B y C — cerradas en producción** (15, 17 y 18/10/2026). Ver la tabla de abajo.
- **Fase 4 — cerrada** (27/8/2026) en lo que hizo: respaldo + CI. Su punto 3 (voz + hitos) lo **descartó Franco el 4/8**; sus puntos 4 y 5 (M4 importador con LLM, M5 API sidecar) **no son de la Fase 4**: quedaron absorbidos por la Fase 5 (M4 es su último paso, M5 su vía de captura del efectivo). No hay ítems vivos de la Fase 4.
- **Inversiones (Lugar B): RETIRADA el 14/10/2026 (ADR-0007)** a pedido de Franco: no la usaba. Salieron `places/inversiones/`, `core/market_data/`, `scripts/verificar_docta.py`, la página de la navegación y sus tests. **Las tablas `cartera_*` siguen en la base de producción, quietas** (borrarlas es una decisión aparte de Franco). Fases 6 y 7 del ROADMAP descartadas.
- **Mantenimiento del 22/9 y del 27/9/2026:** auditoría + limpieza (22/9) y backup + tres mejoras chicas (27/9), sin features. Detalle en `/BITACORA.md`.
- **Suite:** **862 passed, 0 skipped** en local (20/10/2026; 781 el 19/10, 618 el 18/10, 359 tras retirar Inversiones el 14/10). En CI salen `skipped` los tests-oráculo (necesitan los CSV de Franco). **Regla del RUNBOOK: antes de un deploy, local tiene que dar 0 skipped.** Cobertura: 78% (`--cov`, `coverage` instalado en el venv fuera del lock).
- **Hosting:** Fly.io, app `superapp-finanzas`. **Último deploy: 27/9/2026, release v27** (commit `2b544ab`): health `ok`, sin tracebacks ni el aviso de `form_motivo` en los logs (verificado).
- **Backup externo:** 🟢 token de la app guardado (**vence el 27/9/2027**; `estado_backup.ps1` avisa 30 días antes) y tarea "Backup Superapp Finanzas" registrada, diaria 09:00. Última copia: 27/9 con `auth=token`. **Pendiente:** confirmar el 28/9 que la tarea corrió sola (`scripts\estado_backup.ps1` en verde).
- **Repo git (15/10/2026):** se trabaja **siempre en `main`** (pedido de Franco). El retiro de Inversiones y la Fase A se mergearon a `main` (fast-forward, `bb53c39`); falta el push de `main` y el deploy. La rama `retiro-inversiones` quedó igual a `main` y ya no se usa.

### «Tarea en curso» (versión anterior)

| Tarea | Estado | Autor | Desde |
|---|---|---|---|
| Auditoría + limpieza entre fases (bugs B1–B7, excepts, código muerto, docs, smoke tests) | ✅ HECHA, pusheada y desplegada (23/9) | Claude (Opus 5.5) | 2026-09-22 |
| Backup que corra solo (token de la app, sin cuelgues, aviso en el Escritorio) + aviso `form_motivo` + tests de login + trampa 27 | ✅ HECHA, pusheada y desplegada (v27); token y tarea hechos por Franco | Claude (Opus 5.5) | 2026-09-27 |
| Retirar el lugar Inversiones entero (ADR-0007) | ✅ HECHA, en `main` (`e1adc13`, `7a0c139`); **sin desplegar** | Claude (Opus 5.5) | 2026-10-14 |
| **Enfoque "secretario" (ADR-0008)**: canal decidido (Meta Cloud API, costo cero: `docs/WHATSAPP-CANAL.md`), Apps Script reescrito (`integraciones/google-apps-script/`, **sin instalar ni probar**), plan de la Fase A (`docs/PLAN-FASE-A.md`) | ✅ preparación hecha, **sin commitear** | Claude (Opus 5.5) | 2026-10-14 |
| **Fase A — gastos por WhatsApp** (`docs/PLAN-FASE-A.md`) | ✅ **CERRADA en producción (15/10/2026)**: `resumen`, carga y `deshacer` probados desde el celular de Franco; costo cero | Claude (Opus 5.5) | 2026-10-15 |
| **Fase B — briefing + cierre de mercado + agenda** (ADR-0008). Plan: `docs/PLAN-FASE-B.md` | ✅ **CERRADA en producción (17/10/2026)**: los dos briefings de Gemini llegan por el Secretario (CallMeBot apagado) y `evento:` / `tarea:` / `agenda` funcionan punta a punta (probado por Franco) | Claude (Opus 5.5) | 2026-10-17 |
| **Fase C — tablero "secretario" + rebranding** (ADR-0008). Plan: `docs/PLAN-FASE-C.md` | ✅ **Dada por buena por Franco (18/10/2026)**: marca **Secretario**, logo del moño, Inicio con el saldo de la cuenta, semana y tareas con tilde. Los dos últimos commits (saldo/logo y favicon) **faltan pushear y desplegar** | Claude (Opus 5.5) | 2026-10-17 |
| **Fase D — conciliación desde el Secretario** (fusiona la D original y la Fase 5; diseño saldado con Franco el 18/10/2026) | ✅ **CERRADA (3/11/2026):** pasos 1 a 6 en producción desde el 20/10 (v39); prueba real de Franco completa de punta a punta. Clave de Gemini cargada el 3/11; falta la primera foto real | Claude (Opus 5.5) | 2026-10-18 |
| **Números de mercado por código (ADR-0010)**: el 19/10 Gemini mandó cierres de otros días como de hoy. `Mercado.gs` (nuevo) arma el tablero del matutino y el cierre entero; `Reenvio.gs` pone el tablero y descarta el cierre de Gemini. La SuperApp no cambia | 🟡 **Hecho en código, probado con QuickJS contra las fuentes reales, sin commitear.** Falta lo de Franco: pegar `Mercado.gs` y `Reenvio.gs` en el Apps Script, correr `probarMercado` y pasarle a Gemini `docs/PEDIDO-GEMINI.md` | Claude (Opus 5.5) | 2026-10-19 |
| **Balances de la semana por WhatsApp** (`MEJORAS.md`; plan `docs/PLAN-BALANCES.md`) | ✅ **CERRADA (3/11/2026):** el resumen del día llegó en producción (AAPL y PAM del 2/11) después de pegar los `.gs` al día. Historia: Paso 1 ✅ (ADR-0011 + plan, aprobados por Franco el 21/10: el Apps Script pone el reloj y el Calendar, la SuperApp todo lo demás; Nasdaq como fuente; **solo la fecha**, sin ganancia ni ingresos). **Paso 2 ✅ en producción** (21/10, probado por Franco). **Paso 3 ✅ en producción** (21/10: Franco agendó 7 desde WhatsApp; el primer intento dio `accion_invalida` porque faltaba publicar la versión nueva de `Codigo.gs`). **Paso 4 desplegado, esperando su primera corrida real** (27/10 a las 18:30). 974 passed, 0 skipped | Claude (Opus 5.5) | 2026-10-20 |
| **Auditoría de rendimiento — Fase 1 (línea base)** | ✅ **Medida, sin tocar código de la app** (21/10). Resultados y condiciones en `docs/perf/LINEA-BASE.md`; herramientas en `scripts/perf/` (base sintética, AppTest, Chrome por CDP). **Fase 2 · frente 1 (renders) ✅ hecho en código** (21/10): solo corre la pestaña abierta, el Excel se arma al descargar, dos fragmentos en el Dashboard. Un click en Finanzas −86 a −98 % (A/B, `docs/perf/FRENTE-1-RENDERS.md`). **Frente 2 (carga diferida) ✅ hecho en código** (21/10): Plotly se queda (decisión de Franco); openpyxl, pandas del bot y las vistas de Finanzas se importan cuando hacen falta. En frío: la API arranca −79 %, primer gasto −76 %, primer Inicio −20 % (`docs/perf/FRENTE-2-CARGA-DIFERIDA.md`). **Frente 3 (caché) ✅ hecho en código** (21/10): Inicio, Dashboard y Diario cachean por versión de la base (`core.db.version_datos()`, ve lo que escribe el bot). Click sin cambios −67 a −90 %; después de una escritura, igual (`docs/perf/FRENTE-3-CACHE.md`). **Frente 4 (queries y cálculo) ✅ hecho en código** (21/10): `grupos_efectivos` en vez de `iterrows`, M25 (índice por fecha). `compute_kpis` −92 %, Diario −80 %, Dashboard −29 % al recalcular; resultados idénticos (`docs/perf/FRENTE-4-QUERIES.md`). 999 passed, 0 skipped. **Commiteado en `main` (`7b02f7c`), sin desplegar** (M25 corre sola al arrancar). **Frente 5 (assets) ✅ cerrado sin cambios en la app** (22/10): imágenes y scripts sin nada que ganar; las fuentes en la config de Streamlit adelantaban ~2 s la letra correcta pero cambiaban cómo se ven títulos y captions, y Franco decidió dejarlas como están (`docs/perf/FRENTE-5-ASSETS.md`). **Fase 3 (medición final) ✅** (26/10): `docs/perf/REPORTE-IMPACTO.md`. Próximo: push, deploy y medir en Fly (paso -6) | Claude (Opus 5.5) | 2026-10-21 |
| **Fase E — lenguaje natural en el Secretario** (ADR-0012, plan `docs/PLAN-LENGUAJE-NATURAL.md`) | 🔵 **EN CURSO.** Diseño aceptado el 3/11. **Paso 1 ✅ en código, sin desplegar** (3/11): el traductor (`ClienteGemini.traducir`), `lenguaje.py` y la confirmación con *sí*; apagado hasta `LENGUAJE_NATURAL=1`. **Paso 2 ✅** (4/11): cuatro corridas en Fly con `scripts/probar_lenguaje.py` hasta cero MAL (tres protecciones en código: el ok no pedido, los renglones no nombrados, el signo cruzado). Próximo: prender `LENGUAJE_NATURAL=1` y la prueba de Franco | Claude (Opus 5.5) | 2026-11-03 |
| **Arreglos del 19/11:** la respuesta a la conciliación del 11/11 que no sirvió (un renglón sin entender tiraba los demás; «N es categoría»; «1.» para Gemini), el saldo «💰 Deberías tener» en `resumen` y las fallas pasajeras de Google en `relojDeBalances` | 🟡 **En `main` (`e0b884b`), tests en verde; push y deploy de Franco.** `Balances.gs` pegado en Google (19/11). Un débito con categoría de ingreso ahora resta de ese ingreso (decisión de Franco del 19/11) | Claude (Opus 5.5) | 2026-11-19 |
| **Conciliación más amable (1/12/2026):** sumas de filas del banco, sobrantes sin decidir, respuestas por bloques, `N ya cargado` | ✅ **Desplegado (v58) y cargado en producción el 4/12** (1163 passed): extracto hasta el 4/12 y los resúmenes VISA y AMEX, subidos con `restaurar_backup.ps1`. El 7/12 se cargó además el extracto hasta el 9/12 (la transferencia de $600.000 ya salió). Falta probar la parte de Gemini (`LENGUAJE_NATURAL=1` sigue sin prender). Ojo: desde la PC, ArgentinaDatos respondió 403 al pedir el dólar | Claude (Sonnet 5.5) | 2026-12-04 |
| **Secretario para otra persona (ADR-0013, 14/12/2026):** una familiar de Franco con su propio Secretario de gastos, dentro del sistema de Franco (mismo Fly, mismo número de prueba). Ella crea su cuenta en la web; Franco vincula su número con `scripts/vincular_whatsapp.py`. Modo básico: gastos, varios gastos, `resumen`, `deshacer`, `ayuda`; nada de conciliación, agenda, balances ni Gemini. El Inicio ya no le muestra a otra persona la agenda de Franco | 🟡 **En código y en `main`, sin desplegar.** 33 tests nuevos (`tests/test_secretario_basico.py`), 1200 passed. Falta lo de Franco: backup, push, deploy y `docs/SUMAR-UNA-PERSONA.md` | Claude (Opus 5.5) | 2026-12-14 |
| ~~Fase 5 · Paso 0 — Cuentas y perímetro (M16)~~ | Reemplazada: el modelo de cuentas de ADR-0006 §1 se cambió por "filas del banco que se desarman" (Fase D) | — | — |

### «Hecho hasta ahora» (versión anterior)

- **Fase 0** cimientos · **Fase 1** Lugar A migrado · **Fase 2** shell unificado (el scoring se retiró el 5/8) — cerradas 07/2026.
- **Fase 3a/3b** cartera nativa y rendimientos finos — cerradas 07/2026, desplegadas.
- **Fase 4** respaldo remoto + restore ensayado + CI — 07–08/2026.
- **Renta fija, benchmark, lock, `core/context.py`, split de `view.py`** — 08/2026.
- **27/9/2026:** backup sacado (406 transacciones) y scripts arreglados para que corra solo sin tu sesión y avise si falla; el aviso de `form_motivo` en `fly logs` silenciado (no era error); 30 tests de login y contraseñas; el benchmark ya no usa en silencio un índice sin dividendos.
- **22/9/2026:** la pantalla de Cartera ya no se cae con una tasa devengada (y se puede quitar); precio del broker antes que el devengado; Docta/Yahoo ya no confunden "no contestó" con "no existe"; el mapa no lee carpetas ignoradas; las reparaciones de datos de las migraciones corren una vez; los importes ilegibles se avisan; el CLI del import de Finanzas anda; smoke tests que abren las pantallas.

### «Próximo paso concreto» (versión anterior)

-7. **Secretario para la familiar (ADR-0013):** backup, push y deploy; después, los pasos de `docs/SUMAR-UNA-PERSONA.md` (código de invitación, ella crea su cuenta, su número en el panel de Meta con el 9, `vincular_whatsapp.py vincular <usuario> <número>`, ella escribe *hola*).

-6. ✅ **Rendimiento desplegado** (verificado el 3/11/2026: el índice de M25 está en la base de producción). Queda, sin apuro, medir en Fly un arranque en frío y un click (`scripts/perf/`).

-5. ✅ **Apps Script al día (3/11/2026, por Claude con Chrome, con el OK de Franco).** En Google estaban las versiones viejas de `Balances.gs` (la del paso 2, sin `relojDeBalances` ni el resumen del día), `Reenvio.gs` (llamaba a la lista desde el reenvío) y `Mercado.gs` (sin las mejoras del 20/10). **Por eso el resumen diario de balances nunca llegó** (27–30/10). Se pegaron los tres del repo (hashes iguales a `main`), y el activador que sobraba (`instalarDisparadores` cada 10 min) pasó a ser `relojDeBalances` cada 10 min. `Codigo.gs` ya estaba igual. Al instalar se corrió por error `pedirBalancesAhora`: le llegó a Franco la lista de la semana del 9/11 (pedida a mano) y queda como la lista vigente.

-4. ✅ **Balances: el resumen del día anda en producción** (3/11/2026, ~23:35, primera corrida de `relojDeBalances`): le llegó a Franco «📊 Balances del lun 02/11» con AAPL (posmercado −2,7%) y PAM (posmercado +4,1%). Desde ahí: 9:30 el posmercado del día anterior, 18:30 la rueda de las de antes de la apertura.

-3. ✅ **Números de mercado (ADR-0010) en producción:** el matutino trae el tablero de `Mercado.gs` y el cierre lo arma el código (verificado en la cola de salida del 30/10 y el 2/11).

-2. ✅ **Backup externo: vuelve a andar (15/10/2026, 13:55, 456 transacciones, `auth=token`).** Estuvo caído del 13/10 al 15/10 porque `fly.exe` quedó en 0 bytes tras una actualización a medias; Franco reinstaló flyctl. El token estaba bien: el aviso del Escritorio culpaba al token por error (arreglado el 3/11/2026: `_fly_comun.Test-FlyctlEjecuta` mira primero si flyctl arranca).

-1. ✅ **Fase A (ADR-0008) — CERRADA el 15/10/2026.** El Secretario carga gastos, responde `resumen` y `deshace`, desde WhatsApp y sin costo. Cómo quedó armado (y las trampas: el 9 de los números argentinos, la suscripción de la app a la cuenta de WhatsApp Business): `core/api/BITACORA.md` y `docs/WHATSAPP-CANAL.md`.
   1. ✅ **Costo cero confirmado (15/10):** el texto libre llegó al teléfono sin tarjeta. El primer intento no llegaba porque el número estaba en el panel sin el 9; cargado con el 9, llegó.
   2. ✅ **Desplegado el 15/10/2026** desde `main`, con backup previo. Verificado desde afuera: `/_stcore/health` ok, `/api/health` ok, `/api/privacidad` publicada, `/api/whatsapp` → 503 `sin_configurar` (esperado hasta cargar los secretos). Inversiones ya no está en producción.
   3. ✅ **15/10:** token permanente, secretos en Fly, webhook verificado, `messages` suscripto y **app suscripta a la cuenta de WhatsApp Business** (faltaba: solo estaba la app de prueba de Meta). El primer mensaje real **llegó** a la app (20:50, `from` = `549…`); la respuesta rebotó con 131030 porque se mandaba con el 9 → **corregido en código, falta desplegar**.
   4. ✅ **Prueba real (15/10, 20:58–20:59):** `resumen` (los números de octubre de la base de producción), carga y `deshacer`, todos respondidos.
   ✅ **Fase B cerrada (17/10/2026):** briefings de Gemini (mañana y cierre de las 18:30) por el Secretario, tal cual y respetando la ventana de 24 h; `evento:` / `tarea:` / `agenda` vía `Codigo.gs` (aplicación web); cuentas en el monto. **Siguiente: Fase C** (dashboard que junte finanzas + eventos de la semana + tareas, con `resumen_semana` del Apps Script; rebranding; skill `ui-ux-web-moderno`). Después D (conciliación).
0. ✅ **Retiro de Inversiones mergeado a `main` y desplegado el 15/10/2026** (junto con la Fase A). Sigue abierto, de Franco: si las tablas `cartera_*` se borran de la base (irreversible; hoy quedan quietas).
1. ✅ **Backup diario:** corre solo (última copia buena el 3/11/2026, 488 transacciones, `auth=token`).
2. **Franco:** vaciar la Papelera cuando quieras (los dos `.tar.gz` del 18/8).
3. ~~Login sin distinguir mayúsculas~~ — descartado por Franco el 27/9 (ver `MEJORAS.md`).
4. ✅ **Fase D cerrada (3/11/2026):** Franco hizo la prueba real de punta a punta. Desde ahora no se cargan a mano "Pago tarjeta", "Venta divisa" ni los gastos con tarjeta en dólares, y los pagos de tarjeta los desarma el Secretario con el resumen. **Fotos (paso 6):** la `GEMINI_API_KEY` está en Fly desde el 3/11; probar con una foto o captura de un comprobante. El paso 7 (panel o endpoints) es opcional, solo si Franco lo pide.
