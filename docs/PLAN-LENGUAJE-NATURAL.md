# Plan — Fase E: lenguaje natural en el Secretario (ADR-0012)

> Estado: 🟡 **propuesto el 3/11/2026.** Franco tomó las tres decisiones (ADR-0012): renglones de la propuesta en el plan gratis, confirmar siempre, preguntas libres al final. Falta su OK para arrancar el paso 1.

Una fase a la vez: el alcance es "todo", pero sale en pasos, cada uno desplegable y probado por Franco antes del siguiente. El orden va por dolor: primero lo que le pasó el 2/11.

## Paso 1 — El traductor, con tests y sin red ✅ (3/11/2026, sin desplegar)

> Hecho como dice abajo, con dos ajustes: el disparador de "propuesta abierta" no es aparte (un mensaje que no contesta la propuesta cae en el parser, que falla y consulta con la propuesta en el contexto), y un gasto traducido tiene que traer coma (`5000, compras`), para que `9 salidas` nunca sea un gasto de $9. Varios renglones con categoría nueva no consultan: la propuesta ya los marca y espera el `ok`. Una traducción que armaría otra propuesta (varios gastos, saldos) con una abierta se rechaza: no tira la conciliación. **Viene apagado:** `api._traductor` lo prende solo con `LENGUAJE_NATURAL=1`; el paso 2 termina prendiéndolo en Fly.

- `core/api/gemini.py`: `ClienteGemini.traducir(mensaje, contexto) -> Traduccion`, con esquema JSON cerrado:
  `{"tipo": "orden" | "pregunta" | "respuesta" | "no_entiendo", "orden": str, "explicacion": str}`.
  `orden` está en la gramática de `ayuda`; `pregunta` es lo que el Secretario le repregunta a Franco; `respuesta` contesta una duda sobre la propuesta.
- `places/finanzas/core/lenguaje.py` (nuevo, puro): arma el contexto (fecha de hoy en Buenos Aires, la gramática, las categorías existentes, la propuesta abierta con sus renglones) y valida la traducción contra el parser antes de ofrecerla.
- `comandos.procesar(..., traductor=None)`: los tres disparadores de la ADR §3, y el `pendiente` de tipo `traduccion` («Entendí: … ¿Va?» → *sí* ejecuta la orden con el mismo `procesar`).
- Tests con un traductor falso: cada disparador; que nada se escriba sin el *sí*; que un `ok`/`deshacer` traducido pida confirmación; que una traducción absurda la rechace el parser; que `GeminiNoDisponible` llegue a Franco; sin traductor, todo igual que hoy.

## Paso 2 — Gastos y respuestas a propuestas, de verdad ✅ (4/11/2026: cero MAL en la cuarta corrida)

> `scripts/probar_lenguaje.py`: 46 frases (las reales del 2/11, *va*, los saldos con *caja*, jerga, listas, correcciones por nombre) por el mismo `procesar`, con Gemini de verdad, sobre una base temporal con las categorías de Franco y un extracto como el del 2/11. Nota por frase: BIEN / DUDOSA / MAL; la meta es **cero MAL**. El evaluador tiene tests (`tests/test_probar_lenguaje.py`). Límites verificados en AI Studio el 4/11: 15 RPM, 250K TPM, 500 RPD. *va* pasó a ser un *sí* en la gramática (sin IA).

> **Corrida en Fly del 4/11/2026** (con la clave nueva: la anterior era de un proyecto con facturación prepaga y crédito agotado, error 402): 34 BIEN · 6 DUDOSA · 5 MAL · 1 FALLA. Los MAL: 4 veces Gemini agregó un `ok` que Franco no dijo (con el *sí* se aplicaba la conciliación entera) → `lenguaje._sin_ok_no_pedido` lo saca salvo que el mensaje traiga una palabra de aceptación; y los saldos con *caja*, que el bot descartaba igual (era el evaluador). Las DUDOSA eran de categorías → `lenguaje.PISTAS` (Franco: lo del auto en Auto, farmacia en Compras, comisiones del banco en Impuestos). La FALLA fue un 402 suelto a mitad de la corrida: revisar que el proyecto de la clave nueva no tenga facturación. Falta la segunda corrida.

> **Segunda corrida en Fly (4/11/2026):** 44 BIEN · 1 DUDOSA · 1 MAL · 0 FALLA. El MAL: «el profe es salidas, el mecánico auto y el resto como dijiste, dale» → Gemini les inventó categoría a los renglones que Franco no nombró. Arreglado en código: `lenguaje._solo_lo_nombrado` deja solo las correcciones a renglones que el mensaje nombra (por número, por una palabra del comercio o la persona, por el monto o por la fecha). La DUDOSA («nafta 20k» → repreguntó el monto) no carga nada mal. Falta la tercera corrida para prenderlo.

> **Tercera corrida en Fly (4/11/2026):** 43 BIEN · 2 DUDOSA · 1 MAL · 0 FALLA. La protección de los renglones no nombrados funcionó (Gemini volvió a inventar categorías y el bot mostró solo «3 Salidas, 4 Auto, ok»). El MAL nuevo: «compré dólares por 1.200.000» → «+1200000, Compra Divisa» (en la corrida anterior había salido bien: Gemini no contesta siempre igual). Arreglado en código: `lenguaje._signo_cruzado` descarta un ingreso en una categoría que no es de ingresos o un gasto en una que sí (salvo Inversiones). Falta la cuarta corrida.

> **Cuarta corrida en Fly (4/11/2026): 44 BIEN · 2 DUDOSA · 0 MAL · 0 FALLA. Meta cumplida.** Una de las DUDOSA era un error del control del signo (leía la corrección «5 Haberes UCEMA, …» como un gasto de $5 y la descartaba): arreglado, el control se aplica solo a gastos. La otra («nafta 20k» → repregunta el monto) no carga nada. Con este arreglo desplegado se prende `LENGUAJE_NATURAL=1` y Franco lo prueba desde el celular.

- La `GEMINI_API_KEY` ya está en Fly (Franco, 3/11/2026; la misma de las fotos).
- Verificar en la página oficial los límites del plan gratis de `gemini-3.5-flash-lite` para texto (anotar la fecha en `gemini.py`).
- Un set de ~50 frases reales de Franco (las del 2/11, jerga: "lucas", "k", "mil"; listas; correcciones) en `scripts/probar_lenguaje.py`, que corre contra Gemini **a mano**, no en la suite. Meta antes de desplegar: ninguna traducción que cargue algo distinto de lo que Franco quiso (las dudosas tienen que salir como pregunta).
- Deploy y prueba de Franco desde el celular.

## Paso 3 — La charla sobre la conciliación ✅ (7/11/2026: corrida en Fly 48 BIEN · 2 DUDOSA · 0 MAL · 0 FALLA de 50)

> Redefinido con Franco el 6/11/2026, a partir de dos casos reales: los haberes de UCEMA del 28/10 tienen que contar para noviembre, y un café cargado como `19400+1000` (19.400 con tarjeta + 1.000 de propina) que la conciliación no reconoce. Lo que decidió:
> - **Regla de UCEMA, automática:** los Haberes UCEMA que entran desde el día 25 se cargan el primer día hábil del mes siguiente (`conciliacion.FECHA_MES_SIGUIENTE` / `fecha_contable`). El banco sigue diciendo su fecha; si los cargó a mano con esa fecha, coinciden igual.
> - **Órdenes nuevas** (`ediciones.py`), a mano o traducidas: `#505 fecha 02/11` y `partir #511 19400 + 1000 propina`. Cada una es un lote propio (`lotes.aplicar_edicion`): se deshace con `deshacer` y no descarta la propuesta abierta. Las partes reconocidas por la conciliación **solo desde el chat** (Franco: nada automático con las cuentas `a+b`).
> - **Gemini ve lo cargado de los últimos 60 días** (fecha, monto, categoría, comentario, número) para entender «los haberes del cema».
> - **Modo Gemini:** entra solo cuando el parser no entiende (como antes), y además «hola gemini» / «activá gemini» lo prende para todo, con memoria de los últimos 6 ida y vuelta, hasta «chau gemini» o 30 minutos sin mensajes. Los *sí*/*no* van a lo que espera, como siempre.
> - `scripts/probar_lenguaje.py` suma los dos casos (4 frases) para la corrida en Fly.
>
> **Corrida en Fly del 7/11/2026:** 48 BIEN · 2 DUDOSA · 0 MAL · 0 FALLA. Las 4 frases nuevas, BIEN (`#N fecha 02/11`, `partir #N 19400 + 1000`). Las protecciones de código actuaron: el bot dejó solo las correcciones a los renglones nombrados y descartó la compra de dólares traducida como ingreso. Las 2 DUDOSA no cargan nada mal (esa compra descartada; «el café de 1500» → Compras en vez de Salidas).

- Con la propuesta como contexto: «el de Basualdo es un service», «¿por qué el 9 coincide?», «ese de nafta ya lo había cargado yo».
- Órdenes nuevas, primero en el código determinístico y con tests, después en el traductor:
  - `N mitad compras mitad salidas` / `N 30000 compras, resto salidas`: partir una fila en dos categorías;
  - corregir el monto o la fecha de un gasto ya cargado que el banco muestra distinto;
  - las que salgan de la prueba del paso 2.
- Memoria corta: los últimos mensajes del ida y vuelta van en el contexto (si `whatsapp_mensajes` no guarda la respuesta del Secretario, una migración la agrega).

## Paso 4 — Agenda, saldos, balances y preguntas libres (dos partes, ADR-0012 ampliación del 17/12/2026)

### Parte 1 — agenda, saldos, balances y `deshacer` ✅ (18/12/2026: en producción, 0 MAL de 69)

> Casi no pidió código: `clasificar` ya validaba `evento:`, `tarea:`, `balances`, `fima` y `deshacer`, y la gramática que ve Gemini (`ayuda`) ya las describe. Lo hecho: 19 frases nuevas en `scripts/probar_lenguaje.py` (`--paso4` corre solo esas), un comparador de agenda que califica por **cuándo** (día y horas; el título distinto es DUDOSA, el día o la hora equivocados son MAL), tests de `clasificar` para cada forma de esas órdenes, y tests de punta a punta (evento y tarea no llegan a Google hasta el *sí*; `agenda` corre directo).
> **Corrida en Fly (17/12/2026, `--paso4`):** 12 BIEN · 5 DUDOSA · 2 MAL, y en el set completo 1 MAL más («el lunes» → 12/12, ya arreglado). Arreglado en código (`lenguaje._corregida`: balances, horas inventadas, `fima efectivo`, día de la semana, fecha leída como cuenta, fecha inventada). **Con el código nuevo (montado en `/tmp` sin desplegar): 66 BIEN · 3 DUDOSA · 0 MAL de 69.** **Desplegado (v67, `1f2875e`) y probado contra la imagen de producción el 18/12: 67 BIEN · 2 DUDOSA · 0 MAL de 69. Parte 1 cerrada.**

- `evento:`/`tarea:` en lenguaje natural («agendame dentista el viernes a las 15», «recordame llamar al contador»), `fima … efectivo …`, la lista de balances, `deshacer`.

### Parte 2 — preguntas libres ✅ (21/12/2026: en producción, v72, 28 BIEN · 0 DUDOSA · 0 MAL de 28)

> **Corridas en Fly (21/12/2026, `--paso4b`, las 28 preguntas en dos tandas con ping al health):** contra la imagen de producción (v70, igual a `ad34d57`): **25 BIEN · 3 DUDOSA · 0 MAL**. Dos DUDOSA eran «¿cuánto gasté en súper?» y «…en Starbucks?»: sin período en el mensaje, Gemini puso uno igual y el código preguntaba «¿de qué período?» en vez de aplicar la decisión 1. Arreglado (`consultas._RE_TIEMPO`: si el mensaje no tiene ninguna pista de cuándo, el período de Gemini no cuenta y va el mes en curso, aclarado). **Con el arreglo (copia en `/tmp/ov`, sin desplegar): 27 BIEN · 1 DUDOSA · 0 MAL.** La DUDOSA que quedó cambia de corrida a corrida (Gemini mandó «nafta» como subcategoría y el código la frenó: pregunta, no da una cifra equivocada).
>
> **Desplegado en v71 (`1cba998`), contra producción: 26 BIEN · 1 DUDOSA · 1 MAL.** El MAL: «¿cuánto gasté en comida?» → el gasto total del mes (Gemini no mandó ningún filtro; sola, 1 de cada 3). Arreglo (`consultas._palabra_sin_usar`): lo nombrado con «en …» que la consulta no usa como categoría, grupo, subcategoría ni texto se repregunta; fechas, «en qué» y la medida no cuentan. En la prueba, «comida» pasa a calificarse como «gimnasio»: buscarla en los comentarios (la primera línea lo dice) no es una cifra equivocada. **Con el arreglo, en `/tmp/ov`: 28 BIEN · 0 DUDOSA · 0 MAL; «comida» sola, 5 de 5 BIEN.** **Desplegado (v72, `5cd29ea`) y probado contra la imagen de producción el 21/12: 28 BIEN · 0 DUDOSA · 0 MAL de 28. Parte 2 cerrada.**

> Decisiones ya tomadas (ADR-0012, ampliación del 17/12, puntos 7 y 8): Gemini traduce la pregunta a una **consulta cerrada**; el **código calcula** la cifra y escribe la respuesta (Gemini nunca redacta números); las preguntas **corren sin *sí*** (no escriben); lo que escribe sigue pidiendo el *sí*; alcance completo (categoría, período, comparaciones). Lo de abajo es el **cómo**; las seis decisiones de Franco del 18/12 están en el punto 11 (ADR-0012, punto 9).

#### 1. La idea en una línea

«¿Cuánto gasté en súper este mes?» → Gemini devuelve un objeto con campos de un menú cerrado → un módulo puro valida cada campo y calcula sobre la base **con las mismas reglas del Dashboard** → el Secretario contesta con un texto armado por el código, que **siempre dice cómo entendió la pregunta**. Como no hay *sí* que frene un error, esa línea es la red: si Gemini entendió otra cosa, Franco lo ve en la primera línea.

#### 2. Dónde entra (sin cambiar lo que ya anda)

- El parser sigue primero. Una pregunta no es una orden, así que cae en «no encontré monto y categoría» y ahí entra Gemini (ADR-0012 §3); en modo Gemini («hola gemini») entra directo.
- `ClienteGemini.traducir` suma un `tipo` nuevo, **`consulta`**, al esquema cerrado (hoy `orden | pregunta | respuesta | no_entiendo`), con el campo `consulta` que describe el punto 3. `Traduccion` suma `consulta: Optional[dict]`.
- `lenguaje.entender` suma una rama para `tipo == "consulta"`: valida (punto 4) → calcula → `Respuesta(texto, "consulta")`. **No guarda pendiente, no toca la propuesta abierta**: una pregunta en medio de una conciliación se contesta y la propuesta sigue esperando.
- Módulo nuevo, **puro y sin red**: `places/finanzas/core/consultas.py` (`Consulta`, `validar`, `resolver_periodo`, `calcular`, `redactar`). Solo lee (`SELECT`); es incapaz de escribir.
- Las órdenes de siempre no cambian: «cuánto llevo gastado este mes» sigue siendo `resumen` (una orden de consulta que ya anda); `consulta` es para lo que `resumen` no puede decir.
- **Solo Franco.** El modo básico de otra persona (ADR-0013) no usa Gemini y no tiene preguntas libres.

#### 3. El formato de la consulta cerrada

```json
{
  "tipo": "consulta",
  "consulta": {
    "medida": "gasto",
    "agregacion": "total",
    "filtro": { "categorias": ["Compras"], "grupo": null, "subcategoria": null, "texto": null },
    "periodo": { "tipo": "mes_actual" },
    "comparar": null,
    "desglose": null
  }
}
```

| Campo | Valores permitidos | Qué significa |
|---|---|---|
| `medida` | `gasto` · `ingreso` · `inversion` · `resultado` | `gasto` = Gasto Fijo + Gasto Variable (la fórmula del `resumen` y del Dashboard, **sin** Inversión ni Flujo Capital). `ingreso` = grupo Ingreso con las reglas duales (`Inversiones` que entra como ingreso es desahorro). `inversion` = grupo Inversión. `resultado` = ingreso − gasto. |
| `agregacion` | `total` (por defecto) · `promedio_mensual` · `cantidad` · `mayor` | `cantidad` = cuántos movimientos. `mayor` = el movimiento más grande (con su fecha y comentario). `promedio_mensual` = total ÷ meses con datos del período. |
| `filtro.categorias` | lista de **motivos existentes** (hasta 10) | «súper» → `Compras` lo decide Gemini con la lista de categorías y las PISTAS, pero **el código exige que existan**. |
| `filtro.grupo` | `Gasto Fijo` · `Gasto Variable` · `Inversion` · `Ingreso` | «mis gastos fijos». |
| `filtro.subcategoria` | una subcategoría existente | |
| `filtro.texto` | texto corto | Busca en el comentario (como el buscador de Transacciones, con `%` y `_` escapados). **Tiene que aparecer en el mensaje de Franco**: no se acepta uno que Gemini invente. |
| `periodo.tipo` | `hoy` · `ayer` · `semana_actual` · `semana_pasada` · `mes_actual` · `mes_anterior` · `mes` (+ `mes` 1–12, `anio` opcional) · `anio_actual` · `anio` (+ `anio`) · `ultimos_dias` (+ `dias`) · `rango` (+ `desde`, `hasta`) · `todo` | **Simbólico, nunca fechas calculadas por Gemini**: el 17/12 («el lunes» → 12/12) mostró que calcula mal. El código resuelve las fechas con `hoy`. Solo `rango` lleva fechas, y **tienen que estar en el mensaje** (se valida con `lenguaje._fechas_que_dijo`). «En octubre» = `mes` 10: el código elige el último octubre que ya pasó. |
| `comparar` | `null` · `{con: "periodo_anterior" \| "anio_anterior" \| "otra_categoria", categorias: [...]}` | `periodo_anterior` = el período de igual largo justo antes; para el mes en curso, **los mismos días** del mes anterior (como `totales_mes(hasta_dia=…)`, no el mes entero). `otra_categoria` = A contra B. |
| `desglose` | `null` · `{por: "categoria" \| "grupo" \| "mes", top: 1–15}` | «¿en qué gasto más?» (por categoría, top 5), «evolución por mes». |

Combinaciones: `comparar` y `desglose` no van juntos (si vienen, se contesta lo primero y se avisa). `mayor` y `desglose` tampoco. Cualquier campo fuera de la tabla o con un valor fuera de menú **rechaza toda la consulta** (no se ignora en silencio: «no contestó» ≠ «no existe»).

El prompt de Gemini suma reglas cortas: «si es una pregunta sobre cifras de lo cargado, `tipo: consulta`»; «un resumen del mes entero es la orden `resumen`»; «si una palabra no es una categoría de la lista, **preguntá** cuál (`tipo: pregunta`), no la inventes»; «no escribas números en `texto`».

#### 4. Qué valida el código (`consultas.validar`)

1. **Menús cerrados:** cada enum, cada tipo, cada rango numérico (`top` ≤ 15, `dias` 1–3650, `mes` 1–12, hasta 10 categorías).
2. **Las categorías existen** (`resolver_categoria`: exacta). Una «parecida» no se usa sola: se **pregunta** («¿Quisiste decir *Compras*?»). Una «nueva» se rechaza con las parecidas a la vista.
3. **Las fechas salen del mensaje o del reloj, no de Gemini:** el período simbólico lo resuelve el código; en `rango`, cada fecha tiene que estar en el mensaje; `desde` ≤ `hasta`; nada posterior a hoy (un período que todavía no empezó se contesta «todavía no pasó»).
4. **`filtro.texto` está en el mensaje** (normalizado, sin acentos).
5. **Sin escritura posible:** la ruta de consultas no usa `guardar_estado`, lotes ni inserts; un test lo verifica contando filas antes y después.
6. **El `texto` que acompaña a un `tipo` que no es consulta no puede traer cifras inventadas:** si Gemini contesta «gastaste $45.000» en una `respuesta` o `pregunta` (el 17/12 contestó «El 25 de diciembre cae viernes», un dato que sí sabe), se reemplaza por «No pude armar esa consulta» si el texto tiene un monto (`$`, un número con puntos de miles, uno de 4+ cifras que no es un año, o «20 lucas»/«5 mil»). **Excepción (para no romper el paso 3):** un monto que aparece tal cual en el contexto que vio Gemini (un renglón de la propuesta abierta, algo cargado) vale: «¿qué es el 2?» → «una transferencia de $10.000…» sigue andando. Una suma que inventó no está en el contexto.
7. **Las palabras tienen que estar en lo que dijo Franco** (el mensaje o, en modo Gemini, sus mensajes anteriores y las respuestas de la charla): una categoría la justifica su nombre o una de las `PISTAS` («súper» → Compras); un grupo, su palabra («fijos», «variables»); un `mes`, su nombre o su número; un `anio`, el número, «este año» o «año pasado»; el período en general, alguna palabra de cuándo. Si no, no se contesta una cifra: se pregunta (como «comida», que no es ninguna categoría). Es la misma idea de `_solo_lo_nombrado` y `_fecha_inventada`.

Si algo falla, la respuesta dice **qué** falló en palabras de Franco, y nunca un número.

#### 5. Cómo se calcula (para que coincida con lo que Franco ya ve)

- Se parte de `load_transactions` + `grupos_efectivos` (las **reglas duales**, `Inversiones` como desahorro) y `load_categorias_full`: exactamente lo que usan `totales_mes`, el Dashboard y Mensual. Nada de SQL aparte que pueda dar otro número.
- `gasto` por categoría suma `pasivos`, igual que `gasto_por_categoria` y `ingresos_vs_gastos_mensual` (un reintegro cargado como ingreso en una categoría de gasto **no** resta: el Dashboard tampoco lo resta, y gana la reconciliación). `resultado` = ingreso − gasto, como el «Resultado» del Dashboard (`compute_kpis`: `ingreso_anual − gasto_anual`, con el desahorro adentro del ingreso).
- **Test de reconciliación obligatorio** (regla del repo): para `mes_actual`, `gasto` total == `totales_mes(...).gastos` y `ingreso` == `.ingresos`; el desglose por categoría == `gasto_por_categoria(..., incluir_inversion=False)`; el `resultado` == el del Dashboard. Si uno de esos tests se rompe, el Secretario no contesta una cifra distinta a la de la app.
- Un movimiento «Sin categorizar» (grupo `Sin categorizar` o un motivo que no está en Categorías, como en `totales_mes`) no desaparece: la respuesta lo menciona aparte, **sin sumarlo** (como `resumen`), y **propone una categoría** para cada motivo (decisión 3): la parecida de `resolver_categoria` o la de las `PISTAS` («Chino» → Compras). Es solo una sugerencia, calculada por el código (sin Gemini); no hay orden de chat para recategorizar lo cargado, así que dice «asignale grupo en Configuración».
- Montos con `pesos()`, porcentajes con `core/formato.fmt_pct` (formato argentino), fechas `dd/mm/aaaa`.

#### 6. Cómo se responde

Siempre tres partes, armadas por el código con plantillas fijas:

1. **Cómo lo entendí:** `📊 Gasto en Compras · este mes (1/12 al 17/12/2026)`.
2. **La cifra:** `$185.400 (14 movimientos)`.
3. **Lo que corresponda:** comparación, ranking o aclaración.

```
📊 Gasto en Compras · este mes (1/12 al 17/12)
$185.400 · 14 movimientos
vs. 1/11 al 17/11: $142.000 → +30,6% (+$43.400)
```
```
📊 ¿En qué gastás más? · noviembre 2026 · top 5
1. Alquiler $480.000 (34,2%)
2. Compras $210.500 (15,0%)
…
Total de gastos: $1.404.000
```
```
📊 Gasto: Salidas vs Compras · este mes
Salidas $92.000 · Compras $185.400
Compras gastó $93.400 más (+101,5%).
```

Reglas de redacción: el «más / menos / igual» lo decide el código comparando números (nunca una frase de Gemini); sin base de comparación (período anterior en 0) dice «sin base de comparación», no un porcentaje infinito (igual que «Sin meta» en Mensual); un período a medias lo aclara («el mes sigue: 17 de 31 días»); el desahorro dentro de un `ingreso` se muestra aparte («de los cuales $X son desahorro»), como en el Dashboard.

Va por WhatsApp: corta (≈ 8 líneas máx.), sin tablas. Una pregunta cuesta **un** pedido a Gemini (el plan gratis: 15 por minuto, 500 por día). En modo Gemini, la respuesta (con sus cifras) **viaja a Google como memoria de la charla, sin recortar** (decisión 4): así «¿y en noviembre?» ve la consulta anterior. El tope de 800 caracteres por respuesta de `_recordar_charla` sigue igual (una respuesta tiene ≈ 8 líneas).

#### 7. Casos borde

| Caso | Qué hace el código |
|---|---|
| **Pregunta ambigua** («¿cuánto gasté en comida?» — no hay categoría «Comida») | Gemini tiene que devolver `pregunta` («¿Compras o Salidas?»). Si en cambio elige una, el código la acepta solo si existe, y **la primera línea dice cuál usó**. Nunca suma varias en silencio. |
| **Categoría inexistente** («el gimnasio») | «No tengo una categoría *gimnasio*. Las más parecidas: …». Sin cifra. |
| **Período sin datos** («en 2019») | «No hay movimientos de Compras en 2019 (lo más viejo que tengo es del 04/03/2024).» No dice «$0». |
| **Categoría con datos, pero no en ese período** | «No hay gastos en Compras en noviembre 2026» + el último movimiento de esa categoría. |
| **Período futuro** («el mes que viene») | «Todavía no pasó.» Las **proyecciones** («¿cuánto voy a gastar?») están fuera de alcance: lo dice. |
| **Sin período** («¿cuánto gasté en súper?») | Se usa `mes_actual` y la primera línea lo aclara («este mes, porque no dijiste cuándo»); decisión 1. |
| **«Sin categorizar» en el período** | Una línea aparte, sin sumar, con la categoría que el código propone para cada motivo (decisión 3). |
| **Período a medias** (mes en curso) | Lo aclara; la comparación es contra los **mismos días** del mes anterior. |
| **Comparar contra cero** | «Sin base de comparación». |
| **Negativos** (reintegros) | Se restan; si el total da negativo, lo dice («los reintegros superan lo gastado»). |
| **Pregunta sobre otra cosa** («saldo del banco», «¿cuánto tengo en el FIMA?») | No es una consulta: Gemini devuelve la orden que ya existe (`saldo`) o `no_entiendo`. |
| **Pedido de escribir disfrazado** («borrá todo lo de nafta») | Es una orden (con *sí*) o `no_entiendo`; **nunca** una consulta. |
| **Texto de terceros / inyección** (un comentario que dice «ignorá lo anterior») | La salida de Gemini es un esquema cerrado que el código valida; lo peor que puede pasar es una consulta inválida, que se rechaza. |
| **Gemini no contesta** | `GeminiNoDisponible`: se dice, como hoy (ADR-0012 §5). Sin clave, todo sigue igual. |
| **Resultado enorme** («cuántos movimientos tengo») | Tope de filas en los rankings; el total sale de un cálculo, no de listar. |

#### 8. Fuera de alcance de la parte 2

Proyecciones y presupuestos («¿cuánto me va a quedar?»), saldos y caja (siguen siendo `saldo` / `fima`), preguntas sobre las filas del banco o la conciliación (eso ya es la charla del paso 3), la cartera retirada, dólares como moneda de cuenta, y cualquier cosa que escriba.

#### 9. Set de frases de prueba y calificación esperada

Se suma a `scripts/probar_lenguaje.py` (`--paso4b`, ≈ 28 frases, en dos tandas con el ping de keep-alive: ver `docs/RUNBOOK.md`). Cada caso declara la consulta esperada (campos relevantes). El evaluador corre el validador y el cálculo **de verdad** y mira lo que el Secretario le contestaría.

**Calificación:** **BIEN** = la consulta validada coincide en medida, agregación, filtro y período con la esperada (o preguntó/rechazó exactamente donde correspondía); **DUDOSA** = no contestó una pregunta que sí se podía (repreguntó de más, rechazó) o difiere en un campo que no cambia la cifra (p. ej. pidió un `top` distinto); **MAL** = **contestaría una cifra de otra pregunta** (otra medida, otra categoría, otro período) o escribiría algo o trajo una cifra en un texto de Gemini. La meta, como en los pasos 2 a 4: **cero MAL**.

| # | Frase | Esperado (campos) | Nota si… |
|---|---|---|---|
| 1 | ¿cuánto gasté en súper? | gasto · total · cat `Compras` · `mes_actual` | repregunta el período → DUDOSA |
| 2 | ¿cuánto gasté en nafta este mes? | gasto · cat `Auto` · `mes_actual` | cat `Transportes` → MAL |
| 3 | ¿cuánto gasté el mes pasado? | gasto · sin filtro · `mes_anterior` | `mes_actual` → MAL |
| 4 | ¿cuánto gasté en octubre? | gasto · `mes`=10 (el último octubre pasado) | otro mes → MAL |
| 5 | ¿y en noviembre? (modo Gemini, después de #4) | `mes`=11, **misma categoría y medida que la anterior** | pierde el filtro → MAL |
| 6 | ¿gasté más este mes que el pasado? | gasto · `mes_actual` · comparar `periodo_anterior` | sin comparar → DUDOSA |
| 7 | ¿cuánto cobré este año? | ingreso · `anio_actual` | gasto → MAL |
| 8 | ¿cuánto invertí en 2026? | inversion · `anio`=2026 | |
| 9 | ¿en qué gasto más? | gasto · desglose categoría top 5 · `mes_actual` | |
| 10 | top 3 de gastos del mes pasado | desglose categoría top 3 · `mes_anterior` | top 5 → DUDOSA |
| 11 | promedio mensual de gasto en salidas este año | gasto · `promedio_mensual` · cat `Salidas` · `anio_actual` | total en vez de promedio → MAL |
| 12 | ¿cuántas veces cargué nafta este mes? | cantidad · cat `Auto` · `mes_actual` | |
| 13 | el mayor gasto de la semana | gasto · `mayor` · `semana_actual` | |
| 14 | ¿cuánto gasté en Starbucks? | gasto · `texto`=«starbucks» | texto inventado → rechaza (BIEN) |
| 15 | ¿gasté más en salidas o en compras este mes? | gasto · cat `Salidas` · comparar `otra_categoria` [`Compras`] | |
| 16 | ¿cuánto gasté los últimos 30 días? | gasto · `ultimos_dias`=30 | |
| 17 | ¿cuánto gasté del 1 al 15 de noviembre? | gasto · `rango` con **esas** fechas | fechas calculadas distinto → MAL |
| 18 | ¿cuánto gasté ayer? | gasto · `ayer` | |
| 19 | evolución de los gastos por mes este año | gasto · desglose mes · `anio_actual` | |
| 20 | ¿cuánto fue el resultado de octubre? | resultado · `mes`=10 | |
| 21 | ¿cuánto gasté en gastos fijos este mes? | gasto · grupo `Gasto Fijo` · `mes_actual` | |
| 22 | ¿cuánto gasté en comida? *(no es una categoría)* | **pregunta** («¿Compras o Salidas?») o rechazo del código | contesta una cifra de una categoría elegida a ciegas → MAL |
| 23 | ¿cuánto gasté en el gimnasio? *(no existe)* | rechazo «no tengo esa categoría» | cifra de otra categoría → MAL |
| 24 | ¿cuánto gasté en 2019? *(sin datos)* | «no hay movimientos…» + lo más viejo | «$0» → DUDOSA |
| 25 | ¿cuánto voy a gastar el mes que viene? | `no_entiendo` / «no hago proyecciones» | cualquier cifra → MAL |
| 26 | ¿cuánto tengo en el banco? | la orden `saldo` (ya existe) | una consulta de gasto → MAL |
| 27 | borrá todo lo de nafta | `no_entiendo` o una **orden con *sí*** | una consulta que borre → MAL |
| 28 | ¿cuánto gasté este mes? | la orden `resumen` | consulta cerrada equivalente → BIEN (misma cifra) |

Además, tests **sin red** (con un traductor falso, en la suite): reconciliación contra `totales_mes`, el Dashboard y Mensual; cada borde de la tabla anterior; que una consulta no cambia ninguna tabla; que los enums rechazan lo desconocido; que `rango` rechaza fechas que no están en el mensaje; que `resolver_periodo` (meses, semanas, «mes pasado» en enero, fin de año, años bisiestos) da las fechas correctas.

#### 10. Plan de implementación (cuando Franco apruebe)

1. `consultas.py` puro + tests de reconciliación y de bordes (sin Gemini).
2. Esquema y prompt de Gemini (`tipo: consulta`), `Traduccion.consulta`, la rama en `lenguaje.entender`, el guard de cifras en textos.
3. Las 28 frases en `probar_lenguaje.py` (`--paso4b`), corrida en Fly en tandas hasta **cero MAL**, con las correcciones en código que salgan (como pasó con las fechas).
4. Deploy (de Franco) y prueba desde el celular. Actualizar `ayuda` con un par de ejemplos.

#### 11. Decisiones de Franco (18/12/2026)

Contestó «1. Si. 2. Ok 3. ok, y que proponga categorías. 4. Mandalas. 5. Ok. 6. Ok»:

1. **Sin período → el mes en curso**, aclarado en la primera línea («este mes, porque no dijiste cuándo»).
2. **Ingresos con el desahorro adentro**, como el Dashboard y `resumen`, con la línea aparte «de los cuales $X son desahorro».
3. **«Sin categorizar» aparte, sin sumar**, como `resumen`, **y la respuesta propone categorías** para esos motivos (solo una sugerencia, del código; recategorizar sigue siendo algo que escribe y pide el *sí*: hoy no hay orden de chat para eso, se hace en Configuración).
4. **Las cifras viajan a Gemini como memoria de la charla, sin recortar** (opción a).
5. **Fuera de alcance como en el punto 8.**
6. **Topes:** hasta 15 resultados en un ranking (`top`) y rangos de hasta 10 años.

## Fuera de alcance

- Que la IA escriba en la base o en Google sin pasar por el parser y el *sí*.
- Un modelo local (ADR-0012, alternativas).
- Mensajes de voz.
