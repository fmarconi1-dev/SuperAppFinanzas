# places/inicio/

<!-- huella: 4ddac17b61ef -->

Resumen: Lugar Inicio — la pantalla principal de Secretario (Fase C, ADR-0008): saludo, **saldo de la cuenta** en grande, gastos/ingresos/movimientos del mes contra el mismo período del anterior, la semana y las tareas de Google (con tilde para completarlas), últimos movimientos y estado del Secretario.

## Buscar acá si

- la pantalla de Inicio no abre, se ve mal o muestra un número raro → `home.py`
- un KPI del Inicio no coincide con `resumen` por WhatsApp → **no debería poder**: los dos usan `comandos.totales_mes`; ver `core/resumen.py` y el test `test_los_kpis_del_inicio_son_los_de_resumen`
- la semana o las tareas no aparecen, aparecen viejas o un tilde no completa → `home.py` (`_render_agenda`, caché `_semana` de 5 min, callback `_completar`) y `core/semana.py` (agrupar por día, ordenar tareas)
- la variación contra el mes anterior parece mal → `core/resumen.py` (`resumen_del_mes`: compara contra el **mismo período**, del 1 al día de hoy)

## Trampas

- **La agenda y la línea del Secretario son de Franco** (su Google, su cola de briefings): se muestran solo si `vinculos.es_duenio(current_username)` (ADR-0013). Sin `SUPERAPP_DEFAULT_USER` (la PC) todos son dueño.

- **Comparar contra el mismo período, no contra el mes entero:** el 17/10, octubre lleva 17 días y septiembre tuvo 30. Contra septiembre completo, siempre parecería que se gasta menos. `totales_mes(..., hasta_dia=)` corta el mes.
- **El delta de `st.metric` va con "-" ASCII**, no con el "−" tipográfico: Streamlit decide la flecha y el color por el primer carácter, y con "−" pintaba una baja como suba.
- Gastos usa `delta_color="inverse"`: gastar más es malo.
- **El saldo grande es el de la cuenta, no ingresos − gastos del mes** (Franco, 18/10/2026). Tiene que coincidir con "Saldo cuenta corriente" del Dashboard: test `test_el_saldo_es_el_de_la_cuenta_como_en_el_dashboard`.
- Sin categorías todavía (usuario nuevo), el Inicio muestra la bienvenida de Finanzas, igual que antes.
- **Los números del Inicio se guardan hasta que cambie la base** (21/10/2026, frente 3 de rendimiento): `_numeros_del_inicio`, con `core.db.version_datos()` y `hoy` en la clave. Un gasto que manda el bot aparece en el click siguiente, sin esperar (test `test_el_inicio_muestra_al_toque_lo_que_cargo_el_bot`). Algo nuevo que se muestre en el Inicio y dependa de otro dato (otro día, otro usuario) va en la clave.
- **La agenda se guarda 5 minutos** (`st.cache_data`): un evento recién creado por WhatsApp aparece al tocar **Actualizar agenda** o a los 5 minutos. Los errores no se cachean.
- **Una tarea se tacha solo si Google confirma.** El tilde llama a `completar_tarea` en el callback; si Google rechaza, el callback vuelve a poner el checkbox en `False` y deja el error para mostrarlo. En el callback no se usan contextvars (premortem #5): el cliente viaja en `args`.
- Un evento que empezó antes de hoy (varios días, o uno que cruzó la medianoche) se muestra **hoy**, con "En curso" en vez de su hora de inicio.
- Las tareas sin fecha quedan en **el orden de Google Tasks** (orden estable), no alfabético.
- `AppTest.from_function` corre la función como un script aparte: no ve variables de afuera. Los datos de prueba viajan por `session_state` (ver `tests/test_inicio.py`).

## Estado

- **14/12/2026 (ADR-0013, sin desplegar):** otra persona con cuenta ya no ve la agenda de Google de Franco ni puede tildar sus tareas; ve su saldo, su mes y sus movimientos.

- **21/10/2026 (rendimiento, frente 3):** caché por versión de la base para saldo, mes y últimos movimientos. Un click sin cambios: ~80 ms → ~17 ms (`docs/perf/FRENTE-3-CACHE.md`).
- **18/10/2026 (correcciones de Franco tras verlo publicado):** el número grande es el **saldo de la cuenta** (`rs.saldo_cuenta` = `metrics.saldo_cuenta_corriente`, el mismo del Dashboard), solo en su bloque; debajo, gastos, ingresos y movimientos del mes. Se fue "Ingresos − gastos". Sin marco doble (los contenedores no llevan borde; el acento violeta va en la tarjeta del saldo). Mirado en el navegador local (escritorio y 375 px) con una base de prueba.
- **17/10/2026 (Fase C, pasos 3–5, sin desplegar):** semana y tareas desde `resumen_semana` (caché 5 min, **Actualizar agenda**, estados de carga, vacío, error con **Reintentar** y sin configurar), tilde para completar en Google Tasks, y renglón de estado del Secretario (mensajes en cola + agenda conectada). Tests: `tests/test_inicio_agenda.py`.
- **17/10/2026 (Fase C, pasos 1–2, sin desplegar):** creado. Inicio es la página default de `app.py`. Tests: `tests/test_inicio.py` (lógica, igualdad con `resumen`, AppTest con y sin movimientos, la app abre en Inicio, marca "Secretario"). **No se miró en un navegador todavía.**
- **2026-12-15 (Claude, Sonnet 5.5):** `home.py`: accesos rápidos (Cargar movimiento, Nueva tarea con popover), urgencia en las tareas (🔴 vencida · 🟠 hoy · 🟡 ≤3 días), eventos de todo el día como etiquetas junto a la fecha, botón «Actualizar» en el encabezado de la semana (ya no tapa el último evento) y «Ver el detalle completo en Finanzas» como botón.


## Proximo paso

— (Fase C dada por buena por Franco el 18/10/2026; ajustes futuros, cuando los pida.)
