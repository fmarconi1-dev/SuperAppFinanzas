# MEJORAS — backlog e ideas a futuro

Todo lo que **no** entra en la fase actual vive acá. Es el "estacionamiento" de ideas: se anota, se prioriza, y se saca cuando le toca. Sirve para no meter alcance de más en la fase en curso (ver premortem: riesgo de alcance infinito).

Prioridad: 🔴 alta · 🟡 media · 🟢 baja / oportunista
Estado: 💡 idea · 📋 planeada · 🔵 en curso · ✅ hecha

---

## Skills y agentes a integrar en el flujo

Estas capacidades ya existen como skills/agentes y deben usarse en las fases indicadas.

### `ui-ux-web-moderno` — 🔴 obligatoria en toda tarea de UI
Inteligencia de diseño UX/UI web moderno (tokens de color, tipografía, spacing, dashboards financieros, micro-interacciones, dark mode, accesibilidad, y aplicación en Streamlit vía CSS injection).
- **Cuándo:** siempre que se trabaje el tema (`core/theme`), dashboards, formularios, o se toque "cómo se ve/siente" la app.
- **Fases:** transversal, con foco en Fase 1 (unificar estética "Cosmic Slate"), Fase 3 (dashboard de cartera) y Fase 6 (mercado en vivo).

### `agente-tesis-inversion` — ⛔ sin lugar en la app (scoring e Inversiones retirados)
Genera tesis de inversión institucional sobre un ticker (múltiplos + DCF, deuda, comparables, 5 escenarios, técnicos).
- **Idea:** conectar la salida del **scoring** con este agente. Cuando el scoring marque un ticker como "atractivo" o "consagrado", ofrecer un botón/flujo que dispare una tesis profunda sobre ese papel como ayuda a la decisión.
- **Fases:** después de Fase 2 (scoring embebido). No es parte del MVP.
- **Nota:** es apoyo al análisis, no recomendación automática de inversión.

### `actualizar-valuaciones-solidum` — ⛔ ya no aplica (Cartera retirada, ADR-0007)
Actualiza las valuaciones de los Excel de renta fija (soberanos, CER, LECAPs, duales, provinciales, ONs) a una fecha dada (tasas BCRA, cierres IAMC, MEP, flujos de fondos).
- **Cuándo:** para mantener frescos los Excel que la cartera lee en modo Excel-in-the-loop (Fase 3).

---

### `gauss314/skills` — ⛔ ya no aplica (`core/market_data/` retirado, ADR-0007)
Colección pública de skills (estándar SKILL.md, MIT) para consumir datos de mercado. **Su sección Argentina resuelve el riesgo #4 del premortem** (fuente de datos local). Instalación: `npx skills add gauss314/skills --skill <nombre>`.
- **Argentina (gratis):** `bcra-macro` (MEP/CCL/CER/UVA/tasas, oficial), `data912` (mercado en vivo ~20s: acciones/CEDEARs/bonos/opciones/MEP/CCL), `byma` (panel + bonos + cronograma de amortización), `mae` (renta fija + flujos de fondos para TIR), `cafci` (FCI), `indec` (inflación/macro, oficial).
- **Globales:** `yahoo-finance` (ya en uso), `sec-data`, `morningstar` (CEDEARs), `tradingview`, `google-finance`, `fred-macro`.
- **Herramientas:** `option-pricing` (BS/binomial/MC/griegas/IV → reemplaza `opciones argy.xlsx`), `backtesting` (ratios de riesgo, Altman Z, Piotroski, DuPont, Markowitz → enriquece el scoring).
- **Cuándo:** `bcra-macro`/`byma`/`mae` en Fase 3 (cartera); `data912` en Fase 6 (mercado en vivo); `option-pricing` al portar opciones (Fase 7); `sec-data`/`morningstar`/`backtesting` como apoyo del scoring y del agente de tesis.
- **Cómo:** diseñar `core/market_data/` con capa de abstracción por proveedor + caché + **fallback a carga manual**. Priorizar las fuentes oficiales (`bcra-macro`, `indec`); tratar las comunitarias (`data912`/`byma`/`mae`) con caché y monitoreo. Detalle y caveats en `docs/DATOS-MERCADO-ARG.md`.

## Mejoras de producto — Lugar A (Finanzas Personales)

> **Backlog heredado de `Mis-Finanzas-App` y revisado el 4/8/2026.** Ya no hace falta ir al repo viejo: lo vigente está acá abajo. Dos ítems grandes de aquel backlog **ya estaban hechos** al revisarlo.

⚠️ **Una decisión cerrada de aquel repo está REVERTIDA:** *"NO reemplazar el Excel de Inviu para inversiones"* (premortem #2). El **ADR-0003** decidió lo contrario y las Fases 3a/3b construyeron la cartera nativa completa. Si alguien lee el `MEJORAS.md` viejo, que no la tome como vigente.

### Hecho
- 🔴 ✅ **Grupo familiar — D2 Cutover** (2026-07-17): queries por `workspace_id`, UI crear/unirse/salir, badge de modo, "firmar como". Era el ítem más grande del backlog viejo (estimado en 4-5 días).
- 🔴 ✅ **Módulo de inversiones** (Fases 3a/3b): superó ampliamente el alcance que planteaba la Sección 9 de aquel backlog.
- 🟡 ✅ **Respaldo externo + restore + RUNBOOK** (4/8/2026): ver `docs/RUNBOOK.md`.
- 🟡 ✅ **Workflow de CI** (4/8/2026).

### Pendiente
- 🟡 ↪️ **M4 · Importador inteligente de CSV con LLM — ABSORBIDO POR LA FASE 5** (27/8/2026, ADR-0006). No se descarta: se **reordena**. Era el primer paso y pasa a ser el último, porque construir el extractor genérico antes de tener la arquitectura de cuentas y fuentes era resolver el problema fácil primero. Ver ROADMAP Fase 5, Paso 6.
   Subir el CSV de cualquier banco y que una llamada offline infiera el mapeo de columnas y sugiera categorías, con **preview obligatorio** antes de tocar la base. **Esfuerzo:** 3-5 días. **Riesgo:** medio — el modo de fallo es silencioso (categoriza mal y no te enterás), por eso el preview no es opcional.
- 🟡 ↪️ **M5 · API sidecar — ABSORBIDO POR LA FASE 5** (27/8/2026, ADR-0006): deja de ser un fin en sí mismo y pasa a ser la **vía de captura del efectivo** (Paso 4), que es el 10-15% del gasto que ninguna fuente automática ve.
- 🟡 💡 **(detalle original de M5)** FastAPI en la misma máquina de Fly, misma SQLite, token bearer rotable + rate-limit por IP + validación Pydantic + log de auditoría. Endpoints `GET /summary` y `POST /transaction`. **Esfuerzo:** 1 semana. **Riesgo:** medio, hay que cuidar la superficie de ataque del endpoint público.
- 🟢 💡 **Chatbot de WhatsApp.** Tier gratis de WhatsApp Business Cloud API. **Pre-requisito: M5.**
- ✅ **Dictar varios gastos en un solo mensaje** — hecho por texto en la Fase D, paso 2 (19/10/2026): un gasto por renglón, propuesta y `ok`. Por audio, no. (Idea tomada de Kesef, 29/9/2026.) "Gasté 4.200 en el súper, 1.800 de café y 12.000 de nafta" → la app **propone** tres gastos y Franco confirma. Entra en el **Paso 4 de la Fase 5** (efectivo por WhatsApp), por texto o audio. Respeta la regla de la fase: el LLM extrae y propone, **nunca escribe ni decide montos**; la confirmación y el guardado son determinísticos.
- 🟡 💡 **Gastos recurrentes automáticos** (idea tomada de Kesef, 29/9/2026): expensas, servicios, suscripciones que se repiten cada mes se cargan solos (o se proponen para confirmar). **Ojo con la Fase 5:** cuando la caja de ahorro y las tarjetas entren por archivo, un recurrente cargado a mano **duplicaría** el mismo pago; o se hace antes de la Fase 5 y se integra al dedupe (Paso 5), o se hace como "esperado" que el import confirma en vez de como gasto.
- 🟡 🔵 **Controles de lo ya cargado** (idea tomada de Claude Personal Finance, 10/11/2026). Ese producto usa Plaid para traer los movimientos, y Plaid no cubre Argentina: los datos ya entran por la Fase D (extracto Galicia, resúmenes AMEX/VISA, FIMA, efectivo). Lo que se copia son los análisis. **Franco decidió (10/11/2026): sin la API de Claude**, por costo cero y porque la IA de la app es Gemini gratis. Son consultas **sin IA** sobre la base, solo para describir lo que pasó (no son recomendaciones de inversión). Llegan por `resumen` o en un mensaje aparte que Franco pida, **nunca dentro de los briefings**.
   1. **Cobros duplicados:** el mismo comercio y el mismo monto en pocos días. No es lo mismo que el dedupe de la conciliación (que evita cargar dos veces una fila): acá son dos cobros reales que quizás no debían existir.
   2. **Cargos del banco inesperados:** comisiones, intereses, punitorios o cargos que no estaban los meses anteriores, o que subieron. Los resúmenes de tarjeta ya los separan como `cargos` (`resumen_tarjeta.py`); falta mirar la caja.
   3. ✅ **Recurrentes que suben:** servicios y suscripciones que se repiten cada mes y aumentan (contra el mes anterior y contra hace tres meses). Comparte la detección de recurrentes con la idea de arriba.
   4. ✅ **Intereses y comisiones del año:** cuánto se pagó en total, por tarjeta, desde los `cargos` de los resúmenes.
   **Decidido por Franco (21/12/2026):** el aviso de aumento salta **a partir del 5 %**. **Decidido por Franco (22/12/2026):** duplicados = mismo comercio y mismo monto exacto, con hasta 3 días; va como palabra nueva, `controles`. **Paso 1 hecho (22/12):** puntos 1 y 2 (`places/finanzas/core/controles.py`). Se mira el banco y las tarjetas, no lo cargado a mano: ahí no hay comercio y los viajes iguales daban decenas de avisos falsos. **Falta el paso 2:** puntos 3 y 4. Las preguntas libres en lenguaje natural ya están en la Fase E, paso 4 (`docs/PLAN-LENGUAJE-NATURAL.md`). **Paso 2 hecho (22/12):** puntos 3 y 4, en la misma palabra.
- 🔵 💡 **Balances de la semana por WhatsApp** (idea de Franco, 19/10/2026; **en curso desde el 20/10: `docs/PLAN-BALANCES.md`, ADR-0011**. El 21/10 Franco decidió **solo la fecha** por ahora: sin ganancia ni ingresos contra lo esperado). El domingo a la noche el Secretario arma la lista de empresas que presentan balances esa semana y pregunta cuáles agendar. Las elegidas se cargan en Google Calendar.
   **Lo que ya decidió Franco:**
   - **Universo:** el S&P 500 y las argentinas que cotizan en EE.UU. (ADRs, MELI, GLOB, VIST). Alguna puntual del mercado local, como TGNO4, se ve caso por caso.
   - **Lista preseteada** (Franco, 19/10/2026; van primero en el mensaje y se miran aunque no estén en el S&P 500): GGAL, YPF, MELI, NU, VIST, VST, CEG, UNH, NVDA, GOOGL, TSM, UBER, NBIS, SATL, SPCX, MU, MSFT, META, MCD, KO, PEP, WMT, PAM.
     Sumadas el mismo día, a sugerencia de Claude, como termómetros de las anteriores:
     - **Argentinas:** BMA, BBAR, SUPV, TGS, CEPU, LOMA, EDN, TEO, IRS, GLOB.
     - **Chips y centros de datos:** ASML, AVGO, AMD, AMZN, ORCL.
     - **Energía:** NEE, TLN.
     - **Seguros de salud:** ELV, CVS.
     - **Consumo:** COST, PG.
     - **Bancos:** JPM.

     Notas sobre la lista:
     - **PAMPA:** en EE.UU. el ticker es **PAM** (el ADR de Pampa Energía). PAMP es el ticker local de BYMA.
     - **SPCX:** es la acción de SpaceX (confirmado por Franco, 19/10/2026). Ojo: el mismo ticker también aparece como un ETF de SPACs en algunas páginas. Al implementar, verificar que la fuente lo trate como SpaceX.
     - **Fuera del S&P 500:** GGAL, YPF, MELI, NU, VIST, TSM, NBIS, SATL, SPCX, PAM, ASML, las argentinas sumadas y TLN (a verificar). Igual están en el calendario, porque las fuentes cubren todo lo que cotiza en EE.UU.
   - **Cuándo:** el domingo a la noche. Va por la cola de salida (`encolar_saliente`), así que llega cuando Franco abre la ventana de 24 h. Costo cero, sin plantillas.
   - **Evento:** alcanza con el día y si presenta antes de la apertura o después del cierre. No hace falta la hora.
   - **Lo menos IA posible:** las fechas salen de una fuente de datos, nunca de Gemini ni de otro LLM.

   **Diseño propuesto:**
   - **Fuente:** una API gratis de calendario de balances: Finnhub o Alpha Vantage (con clave gratis), o el JSON de Nasdaq (sin clave). Hay que verificar que el plan gratis siga incluyendo el calendario. **No** Investing ni Yahoo: no tienen API, bloquean bots y sus términos prohíben leerlos con un programa. La lista del S&P 500 sale de la tabla de Wikipedia, refrescada una vez por mes.
   - **Volumen:** en temporada presentan entre 100 y 170 empresas del S&P por semana. El mensaje muestra la lista de Franco, las argentinas y las ~15 más grandes del S&P. El resto se ve con `balances todas`.
   - **Elección:** respuesta numerada como en los lotes (`_proponer_varios` / `_leer_respuesta_lote`): `1 3 7`, tickers (`AAPL MSFT`), `todas` o `ninguna`. `deshacer` borra lo agendado.
   - **Agendado:** vía `evento:` / `Codigo.gs`, con una clave estable por ticker y fecha para no duplicar. Las fechas estimadas (no confirmadas por la empresa) se marcan como tales.
   - **Regla de mercado:** es un calendario de fechas, no análisis. No choca con "la SuperApp no genera contenido de mercado", y el script de Gemini no se toca.

   **Agregado (Franco, 19/10/2026): resumen del balance en los briefings.** Cuando presenta una de las que seguimos, el briefing trae un resumen.
   - **Cuál briefing:** las que presentan antes de la apertura van en el **cierre** de ese día. Las que presentan después del cierre van en el **briefing de la mañana siguiente**, porque a las 18:30 los datos todavía pueden no estar.
   - **Cuáles empresas:** las que tienen el evento 📊 en el Calendar ese día. El Calendar es la fuente de verdad, así que entra lo que Franco eligió agendar.
   - **Decidido: lo arma la SuperApp, sin IA, en un mensaje aparte** (Franco, 19/10/2026). No va dentro del briefing de Gemini, que sigue llegando tal cual. Sale junto al cierre o al briefing de la mañana, por la misma cola de salida. Es una **excepción acordada** a la regla de que la SuperApp no genera contenido de mercado: solo cifras y una palabra para la reacción, nada de análisis.
   - **Formato:** una línea por empresa, como Franco se lo imaginaba.
     ```
     📊 Balances
     MSFT (post-cierre): ganancia 6% por encima de lo esperado, ingresos 2% por encima. Posmercado: positiva (+4,1%).
     KO (pre-apertura): ganancia 3% por debajo de lo esperado, ingresos en línea. Rueda: negativa (−2,3%).
     ```
     - **Contra lo esperado:** la ganancia por acción y los ingresos reales contra el promedio de los analistas, en %. Si la fuente no trae la estimación, va `s/d`. Nunca se calcula una estimación propia.
     - **Reacción:** las que presentan después del cierre se miden en el **posmercado**: último precio fuera de hora contra el cierre. Las que presentan antes de la apertura salen en el cierre de las 18:30, así que se mide la **rueda** del día. "Neutra" si se movió menos de ±1% (umbral a ajustar con el uso).
     - **Datos a verificar al implementar:** que la fuente gratis traiga las cifras reales a tiempo (a la mañana siguiente o a las 18:30) y de dónde sale el precio del posmercado. El endpoint `chart` de Yahoo con `includePrePost=true` es candidato. Ya figura como fuente probada en `docs/PEDIDO-GEMINI-CIERRE.md`.
- 🟡 💡 **Espacio compartido en el Secretario** (idea de Franco, 18/10/2026; **para pensar después de la Fase D**). Que más de una persona cargue gastos a un mismo espacio, como el grupo familiar D2 que ya existe en la app (`workspace_id`, código de invitación, "Firmar como").
   **Lo que ya decidió Franco:**
   - Se carga **desde la app y por WhatsApp**, como hoy.
   - El espacio compartido **convive** con el personal: no lo reemplaza.
   - Se quiere ver **el total gastado** entre todos, **no** quién le debe a quién (nada de Splitwise).

   **Lo que falta pensar:**
   - **WhatsApp atiende un solo número** (`WHATSAPP_NUMERO_AUTORIZADO`) y todo va al espacio personal. Hay que sumar números autorizados (verificar cuántos acepta gratis el número de prueba de Meta) y decidir a qué espacio va cada mensaje, por ejemplo con un prefijo o con un espacio por defecto para cada número.
   - **Conciliación:** la Fase D concilia la caja, el FIMA y el efectivo de Franco. En un espacio compartido los gastos salen de cuentas de distintas personas: hay que decidir qué extracto concilia cada uno y si se controla algún saldo del espacio.
   - **Doble conteo entre espacios:** un gasto que Franco paga y carga en el compartido aparece igual en su extracto personal. El emparejamiento de la Fase D tiene que reconocerlo como ya cargado (en el otro espacio) y no duplicarlo.
- 🟢 💡 Portar lo que quede del backlog de UX del repo original (`docs/MEJORAS-UX.md` allá).

### Descartado
- ⛔ **Voz consistente + hitos de celebración** (1ª transacción, 10ª, 50ª, 100ª, 365ª). Estaba estimado en 1 día con riesgo cero, pero **Franco lo evaluó el 4/8/2026 y decidió que no vale la pena**: es cosmético y no resuelve nada que le moleste usando la app. Anotado para que no se vuelva a proponer.
- ⛔ **Migrar el stack a React + Firestore + Gemini** (premortem #4, 26/6/2026). Costos de $0 a $25-60/mes, vendor lock-in, superficie 5x más grande, riesgo de pérdida de datos en la migración. **Trigger para reconsiderar:** 20+ usuarios activos pagando, o una feature concreta bloqueada por Streamlit.
- ⛔ **Publicidad como monetización.** Freemium o suscripción si algún día toca; diferido hasta 5-10 usuarios activos.
- ⛔ **Toggle claro/oscuro** — bajo impacto y choca con el dark de Cosmic Slate.

---

## Mejoras de producto — Lugar B (Inversiones / Mercado) — ⛔ RETIRADO el 14/10/2026 (ADR-0007)

> **Franco sacó la sección de Inversiones entera: no la usaba.** Todo lo de esta sección (Binance, amortizaciones del AE38, la fila del TTM26, mercado en vivo, alertas de cartera) queda como registro. **No volver a proponerlo** salvo que Franco decida traer Inversiones de vuelta.

### Cartera (B.1)
- 🟡 💡 **Traer la tenencia de cripto directo de Binance** (pedido de Franco, 23/7/2026). Hoy la cantidad de BTC se carga a mano en "Activos fuera del broker" y el precio se busca solo (yahoo). Con la API de Binance (read-only, sin permisos de trading — regla del repo: el agente no opera) la cantidad se actualizaría sola. Alternativa evaluada: `ccxt` (ya en `docs/HERRAMIENTAS-EVALUADAS.md`, 🟡 opcional) que unifica exchanges. Ojo: requiere API key del usuario → guardar en `.env`, nunca en el repo.
- 🟡 💡 **Amortizaciones parciales** de bonos vivos. **Actualizado 2026-07-30:** la convención argentina es **por precio, nunca por nominales** (dato de Franco) — el broker deja la cantidad quieta y el precio absorbe la devolución de capital. El modelo binario actual (`cant_amortizada` = 0 o todo) alcanza hasta que un bono amortice en cuotas. **Primera amortización real: 12/07/2027** (AE38, 22 cuotas del 4,545% = 100/22; verificado contra el cronograma de Docta el 5/8/2026 — se creía 9/7, pero **el 9 de julio es feriado** y el pago cae al hábil siguiente); AN29 es bullet a 2029. Cuando toque, falta resolver si el precio del broker viene por 100 de nominal **original** o **residual** — se decide con la foto de la tenencia del día que amortice, no antes. Queda fuera de la 3b por eso.
- 🟢 💡 **Exposición por moneda** (dólar vs pesos) como tercer corte de la composición. Sale de `categoria_activo` + `moneda_cotiz`, pero tiene juicio de por medio: un CEDEAR cotiza en pesos y es exposición en dólares. Requiere una regla explícita acordada con Franco.
- 🟡 ✅ **Workflow de CI** (hecho 4/8/2026): `tests.yml` corre la suite en Python 3.11 en cada push y PR, más un gate anti-datos del lado del servidor.
- 🔴 💡 **Análisis enriquecido** (en curso desde el 5/8/2026):
  - ✅ Exposición por **sector e industria** (Fase 3b).
  - ✅ **Vencimientos** de renta fija (M14 + cronograma). Al principio las fechas se leían solo de la descripción del instrumento y de la renta fija **viva** eso resolvía 1 de 3. **Resuelto el 27/8/2026**: cuando hay cronograma de Docta cacheado, el vencimiento sale de ahí (la última fecha de pago), así que el AE38 dejó de quedar en `s/d`. El pagaré sigue a mano: no tiene cronograma en ninguna fuente.
  - ✅ **TIR esperada y duration** — **HECHO (13-14/8/2026, `f1f892b`+`8f8ba73`).** Fuente `Docta Capital` (ver `docs/CRONOGRAMAS-RENTA-FIJA.md`); la cuenta ya está creada y las credenciales viven en `.env` (`DOCTA_CLIENT_ID`/`SECRET`). Cronogramas cacheados (M15): el plan gratuito de 15 req/día alcanza de sobra porque un cronograma es dato estático.
  - ✅ **Calendario de cobros** — **HECHO (13-14/8/2026)**, en el panel de renta fija. Sale del mismo cronograma. Para un bono amortizable importa más que el vencimiento: el AE38 no vence hasta 2038 pero empieza a devolver capital el **12/7/2027**.
  - 🟡 Correlación fija-vs-variable — necesita serie histórica del patrimonio.
- 🔴 ✅ **Comparación contra benchmarks (SPY, Merval)** — **HECHO el 27/8/2026.** Money-weighted como estaba planteado: los mismos aportes, en las mismas fechas, puestos en el índice. `core/market_data/indices.py` trae la serie (con `adjclose`, para no comparar contra un SPY sin dividendos) y `places/inversiones/cartera/benchmark.py` hace la simulación; el panel está en la pantalla de Cartera. Los aportes anteriores al inicio de la serie no se estiman: se informan.
- ✅ Alertas de vencimientos de bonos/ON — hecho el 5/8/2026 (M14). Ver arriba el caveat sobre su alcance real.
- 🟢 💡 Simulador "qué pasa si" (agregar/quitar posiciones y ver impacto en estructura).

### Scoring (B.2) — ⛔ retirado el 5/8/2026 (ADR-0002)
> Queda anotado por si algún día vuelve; hoy no es backlog vivo.

- 🟡 💡 Escalar el universo de tickers (hoy ~20).
- 🟡 💡 Métricas de solvencia propias para bancos/financieras (Tier 1) — hoy se excluye el D/E.
- 🟢 💡 Histórico de scores por ticker (evolución en el tiempo).

### Mercado en vivo (B.3)
- 🔴 💡 **Resolver la fuente de datos de mercado ARG** (bloqueante de esta sección). Investigación en `docs/DATOS-MERCADO-ARG.md`.
- 🟡 💡 Watchlist configurable con cotizaciones y variaciones intradía.

---

## Plataforma / infra

- 🟡 💡 **Pendientes de la auditoría del 22/9/2026** (no se hicieron por alcance; ver `/BITACORA.md`):
  - ✅ Tests de login y contraseñas — hecho el 27/9 (`tests/test_auth.py`).
  - ✅ Benchmark sin dividendos silencioso (trampa 27) — hecho el 27/9.
  - ✅ Tests de la **edición de categorías** — hecho el 3/11/2026 (`tests/test_categorias_edicion.py`, 100%). (El panel de importar era de la cartera: retirado, ADR-0007.)
  - ⛔ **Login sin distinguir mayúsculas — DESCARTADO por Franco el 27/9/2026** ("no me parece relevante"). El login distingue mayúsculas ("Franco" ≠ "franco"); queda así a propósito. No volver a proponerlo.
  - ⛔ `ajustes.listar` — ya no existe: era de la Cartera, retirada el 14/10/2026 (ADR-0007).
  - ✅ Ramas viejas borradas en `origin` (Franco, 23/9).
- 🟢 ✅ **`requirements.lock`** (27/8/2026): builds reproducibles, verificado corriendo la suite en Python 3.11 con los pines exactos. Ojo al regenerarlo con el tope de pandas — ver la cabecera del archivo.
- 🟢 ✅ **Ciclo core↔core/auth cortado** con `core/context.py` (27/8/2026, propuesta 4 del estudio del repo).
- 🟢 ✅ **Split de `view.py` de cartera en paneles** (27/8/2026, propuesta 3): de 1.990 líneas a un orquestador de 760 + diez paneles en `paneles/`. Verificado por AST contra la versión anterior: 23 funciones idénticas, 0 perdidas.
- 🟡 💡 Migrar de Fly.io a DonWeb VPS si se prioriza pago en ARS e infra local (evaluar costo operativo — ver premortem).
- 🟢 💡 Multiusuario / SaaS (**Fase 8**): tenancy, planes, aislamiento de datos, billing.
  - **Publicar en App Store / Play Store:** requisitos, costos y trampas anotados en `docs/PUBLICAR-EN-TIENDAS.md` (29/9/2026). Exige app nativa (p. ej. Expo) sobre una API, que es el M5.
  - **Importar pagos de Mercado Pago automáticamente** (idea tomada de Kesef, 29/9/2026: los pagos entran solos en 10–30 min; AR, BR, CL, CO, MX, PE, UY). **Franco no usa billeteras** —por eso quedó fuera de la Fase 5 (ADR-0006)—, pero para otros usuarios sería una fuente más del mismo modelo *source-first*: propone movimientos, el usuario confirma, el dedupe cruza contra la tarjeta/caja de ahorro que la fondeó.
- 🟢 💡 App móvil / PWA.
- 🟢 💡 Notificaciones (email/push) para alertas de cartera y vencimientos.

---

## Cómo usar este documento
1. Idea nueva fuera del alcance actual → se anota acá con prioridad y estado.
2. Al planificar una fase → se revisa este backlog y se suben los ítems que correspondan al ROADMAP.
3. Al completar un ítem → se marca ✅ (o se mueve a `BITACORA.md`).
