# ESTADO — foto actual del proyecto

> **Este es el archivo más importante para retomar el trabajo.** Se lee primero y se actualiza último, cada sesión.
> Antes de editar código, actualizá la tabla "Tarea en curso". Al cerrar, dejá el "Próximo paso concreto".
> Este archivo es una **foto, no una crónica**: la narrativa de cada sesión va a la `bitacora_de_trabajo.md` del módulo y a `/BITACORA.md`; lo que ya cerró se muda a `docs/archivo/ESTADO-historial.md`. Para ubicar código sin releer el repo: **`/MAPA.md`**.
> **Verificá antes de confiar:** `git log --oneline -15` + `git status`. Si lo que ves no coincide con esto, gana lo que ves — y corregí este archivo.

<!-- ultima_actualizacion: 2026-12-22 · autor: Claude (Opus 5.6) · 22/12: v74 desplegada y verificada (`controles` paso 1 y arreglos visuales); `controles` paso 2 commiteado, sin desplegar; suite de 1484 tests en verde. 21/12: Fase E, paso 4, parte 2 (preguntas libres) CERRADA: v72 (`5cd29ea`) contra producción, 28 BIEN · 0 DUDOSA · 0 MAL; suite 1438 passed. 20/12: Agustina habilitada y andando (arreglo del 15, `b316cec`, desplegado); preguntas libres commiteadas (sin probar contra Gemini). Handoff anterior (17/12): `main` pusheado por Franco (`8895d32`) con ADR-0013, las 20 mejoras del 17/12 y los arreglos `e4f72f5`; el deploy lo está haciendo Franco (versión por confirmar: la última verificada es v58 del 4/12). ESTADO limpiado (lo viejo está en `docs/archivo/ESTADO-historial.md`). Fase E lista para prender: falta `LENGUAJE_NATURAL=1` en Fly, que es de Franco. Suite 1338 passed (18/12). -->

## 🧭 Dónde estamos

- **Producto:** Secretario (WhatsApp) + Inicio + Finanzas Personales, en producción en Fly.io (`superapp-finanzas`). Se trabaja **siempre en `main`**. Inversiones se retiró el 14/10 (ADR-0007; las tablas `cartera_*` siguen quietas en la base).
- **Cerradas y en producción:** Fases A, B, C y D (gastos, briefings, tablero, conciliación), balances por WhatsApp, auditoría de rendimiento, backup diario. Detalle en `/BITACORA.md` y en el historial.
- **En `main`, pusheado el 17/12, deploy de Franco en curso:** (1) **ADR-0013**, Secretario en modo básico para una familiar (14/12); (2) las **20 mejoras** de bugs, lógica, gráficos y usabilidad (17/12); (3) los arreglos `e4f72f5` (`fmt_pct` en `core/formato.py`, `LIKE` escapado en el buscador, `GRUPO_TOTAL_GASTOS`). Antes del deploy, backup de la base.
- **Último deploy confirmado:** **v74 (22/12/2026)**, con `f080d12` (hashes de `controles.py` y `diario.py` verificados, health ok). Antes, **v73 (22/12/2026)**, con `7928c51` (hashes de `db.py` y `conciliacion.py` verificados; en el backup de las 15:26, `banco_filas` tiene `repeticion`, 212 filas, integridad ok). Antes, **v72 (21/12)**, con `5cd29ea`. Antes, v70/v71 (21/12) y **v69 (20/12/2026)**, con ADR-0013, las 20 mejoras, el paso 4 entero (partes 1 y 2) y el arreglo del 15 (`b316cec`). **`LENGUAJE_NATURAL=1` está puesto en Fly (verificado el 20/12): el lenguaje natural está PRENDIDO en producción.** Para ver la versión actual: `fly releases -a superapp-finanzas`.
- **Fase E — lenguaje natural (ADR-0012): pasos 1, 2 y 3 hechos y probados en Fly; **PRENDIDA en producción** (`LENGUAJE_NATURAL=1`, visto el 20/12).** Paso 3 con 48 BIEN · 2 DUDOSA · 0 MAL de 50 frases (7/11). Falta prenderla (`LENGUAJE_NATURAL=1`) y la prueba de Franco. El paso 4 va en dos partes (ADR-0012, ampliación del 17/12): las dos partes están cerradas y en producción: la parte 1 (agenda, saldos, balances, `deshacer`) el 18/12 y la parte 2 (preguntas libres) el 21/12. Plan: `docs/PLAN-LENGUAJE-NATURAL.md`.
- **Backup externo:** corre solo, diario 09:00 (última copia verificada el 3/11; token de la app vigente hasta el **27/9/2027**, `estado_backup.ps1` avisa 30 días antes).
- **Suite:** 1471 passed en local (22/12). **Regla del RUNBOOK: antes de un deploy, local tiene que dar 0 skipped.**

- **22/12, commiteado y desplegado (v73):** arreglo en la conciliación (un ingreso con cuenta ya no recibe devoluciones, `conciliacion._devoluciones`) y la carga con filas iguales (M27). **Cargado en producción el 22/12** el extracto hasta el 22/12 (21 cargados, caja $147.857,87). **Saldos cerrados el 22/12** con OK de Franco: FIMA $776.133,72 (+$38.150,09), efectivo $15.300 y ajuste de $73.255,25; la app queda en $939.291,59.

## 🔵 Tarea en curso

| Tarea | Estado | Autor | Desde |
|---|---|---|---|
| **Controles de lo cargado** (`MEJORAS.md`) | 🔵 EN CURSO. Paso 1 desplegado (v74). Paso 2 (servicios que aumentan y total del año) hecho, probado con el backup del 22/12 y commiteado; falta el deploy de Franco | Claude / Franco | 2026-12-22 |
| **Fase E — lenguaje natural** | ✅ Cerrada: en producción y probada por Franco desde el celular (22/12) | Claude / Franco | 2026-11-03 |

## ⏭️ Próximo paso concreto

0. **Controles (22/12):** push y deploy (Franco) del paso 2, y que Franco mande `controles` desde el celular. **Pregunta abierta para Franco:** qué es el «DEBITO DEBIN RECURRENTE» que está en Compras (el extracto no dice de quién es, por eso no se compara).
1. **Deploy:** ✅ v69 (20/12/2026). **Ojo:** `fly deploy` sube la carpeta local, con lo que no está commiteado: las preguntas libres (`consultas.py`, del 18/12) ya estaban en producción antes de commitearse el 20/12. Commitear antes de desplegar.
2. **Pasada visual:** ✅ capturas de Franco del 22/12 (tablet). Arreglado y desplegado (v74): títulos de tarjetas cortados, «% de los ingresos» de Diario, y columnas de Diario y Mensual que quedaban fuera. Previsión de $1 de Inversiones quitada en producción **solo en diciembre** (enero a noviembre siguen con $1). Los gráficos vacíos del PDF eran la carga: en la app local se dibujan.
3. **Secretario para la familiar (ADR-0013):** ✅ **hecho el 20/12/2026.** Agustina (usuario `Gugui`, espacio 4) vinculada y verificada en producción. El panel nuevo de Meta guardó su celular **con el 15** y rechazaba `54…`/`549…` (131030): `whatsapp_meta.formatos_envio` prueba también ese formato (`b316cec`, desplegado). Para sumar a alguien más: `docs/SUMAR-UNA-PERSONA.md`.
4. **Fase E — el lenguaje natural (ya prendido el 20/12; estos pasos quedan de referencia):**
   1. *(Recomendado)* Re-correr `scripts/probar_lenguaje.py` en Fly con el código desplegado: la última corrida limpia fue el **7/11** y desde entonces cambió la conciliación (arreglos del 19/11 y del 4/12). Meta: cero MAL.
   2. `fly secrets set LENGUAJE_NATURAL=1 -a superapp-finanzas` (reinicia la app).
   3. Confirmar en `fly logs -a superapp-finanzas`: debe decir **«Lenguaje natural: ENCENDIDO (modelo gemini-3.5-flash-lite)»**. Si dice APAGADO, el motivo está en la misma línea.
   4. Probar desde el celular: «gasté 5 lucas en el super» → el Secretario contesta «Entendí: … ¿Va?» y **no carga nada hasta el *sí***; probar también «hola gemini» / «chau gemini» y una corrección con propuesta abierta.
   5. Para apagarlo: `fly secrets unset LENGUAJE_NATURAL -a superapp-finanzas`.
   - Límites del plan gratis (verificados el 4/11): 15 pedidos por minuto, 500 por día; pasado eso Gemini responde 429 y el Secretario lo dice.
5. **Fix de «el lunes» (17/12):** la prueba en Fly del set viejo dio 49 BIEN · 1 MAL («el lunes» → 12/12, sábado). Corregido en código: el código resuelve los días de la semana, no Gemini (gastos, eventos, tareas, `#N fecha`). Se verifica en la próxima corrida, con el deploy.
6. **Fase E, paso 4, parte 1 (agenda, saldos, balances, `deshacer`):** ✅ **CERRADA el 18/12/2026, en producción** (release v67, `1f2875e`, hashes de los archivos verificados contra la máquina). Prueba contra la imagen de producción, sin copias, en dos tandas: **67 BIEN · 2 DUDOSA · 0 MAL · 0 FALLA de 69** (tanda 1: 34/1/0; tanda 2: 33/1/0). Las DUDOSA no cargan nada mal: el título «Cumpleaños de mi vieja» y la compra de dólares que el control del signo descarta. Para repetir la prueba: `--desde 1 --hasta 35` y `--desde 36 --hasta 69` con un ping a `/_stcore/health` cada 25 s (una corrida larga la corta Fly: `docs/RUNBOOK.md`).
7. **Fase E, paso 4, parte 2 (preguntas libres):** ✅ **CERRADA el 21/12/2026, en producción** (release v72, `5cd29ea`, hashes de `consultas.py` y `probar_lenguaje.py` verificados contra la máquina). Prueba contra la imagen de producción, sin copias, en dos tandas: **28 BIEN · 0 DUDOSA · 0 MAL · 0 FALLA de 28** (14/0/0 y 14/0/0). Camino: v70 25/3/0 → `1cba998` (sin período dicho, mes en curso: decisión 1) → v71 26/1/1 («¿cuánto gasté en comida?» → el total del mes) → `5cd29ea` (lo nombrado con «en …» que la consulta no usa se repregunta; en la prueba, «comida» se califica como «gimnasio»). Para repetir: `--paso4b --desde 1 --hasta 14` y `--desde 15 --hasta 28`, con ping al health cada 25 s. Decisiones de Franco del 18/12: `docs/PLAN-LENGUAJE-NATURAL.md`, punto 11. A Agustina no le llega (su modo básico no usa Gemini).

**Pendientes menores** (sin apuro; detalle en `MEJORAS.md`): retirar `radar-financiero` de Fly (Franco) · vaciar la Papelera (los dos `.tar.gz` del 18/8) · dominio propio (estético) · bajar la memoria de Fly ahora que no hay cartera (`test_scripts_backup` la fija en 1 GB) · migrar a pandas 3 (tarea deliberada) · medir en Fly un arranque en frío y un click (`scripts/perf/`) · desde la PC, ArgentinaDatos respondió 403 al pedir el dólar (el 4/12).

## 🚩 Bloqueos / decisiones abiertas

- ✅ **20/10/2026: caída de Fly resuelta.** El host de `gru` se quedó sin memoria y la máquina no arrancaba; Franco copió el volumen a `iad` y clonó la máquina (`85762eea559328`), destruyó la vieja y desplegó la **v39** (Fase D, pasos 4 a 6). Verificado: health de la app y de la API en 200. **Queda, sin apuro:** borrar los volúmenes viejos de `gru` (`vol_vwnoex5lqmnz5p9v`, `vol_vdekqoeo9k5dgz14`) cuando la app lleve unos días andando bien; están de respaldo. Pasos en `docs/RUNBOOK.md`.
- El ajuste inicial quedó cargado por **$82.758,28** (el diseño decía $82.758,25), en "Ajuste Reconciliación" el 18/10 (verificado en el backup del 20/10).

- **¿Borrar las tablas `cartera_*` de la base?** Abierta, de Franco. Irreversible; si sí, va como migración nueva detrás de `_NIVEL_REPARACIONES` y con backup antes.
- **Fase 5, Paso 1** contaba con reusar el parser de la Cartera: ahora está solo en el historial de git (ver ADR-0007).
- Nombre de la app Fly: `superapp-finanzas`. **Fly no permite renombrar apps**; si se quiere otro nombre, resolverlo con dominio propio (FreeDomain).

## ⚠️ Nota post-incidente: migraciones (17/7/2026, ampliada el 22/9/2026)

M4 (PK con user_id) se re-disparó tras M8 (PK con workspace_id) porque su guard solo miraba la PK: reconstruyó las tablas descartando `workspace_id` y desvinculó los datos en producción. Resuelto: guard de M4 exige tabla no-post-D2, y M8.5 reparó las filas huérfanas. **Lecciones:** (1) los guards de migraciones viejas deben seguir siendo correctos frente a esquemas **y datos** futuros; (2) los tests de idempotencia corren CON datos y verifican vínculos. **El 22/9** apareció la otra mitad de la lección: M3, M7 y M8.5 (reparaciones de filas) corrían en **cada arranque** y pisaban decisiones del usuario. Ahora son únicas (`PRAGMA user_version`, ver `_NIVEL_REPARACIONES` en `core/db.py`) y M5 tiene el guard post-D2. **Una migración nueva que haga `UPDATE`/`DELETE` de filas va detrás de esa marca.** Tests: `tests/test_workspaces_d2.py`, `tests/test_db_reparaciones_unicas.py`.

## ⚠️ Nota operativa: git + OneDrive

La carpeta del repo vive en OneDrive y dio problemas reales: locks huérfanos (`HEAD.lock`, `index.lock`), archivos commiteados truncados por sync parcial y un índice corrupto (recuperado sin pérdida). **Protocolo:** tras cada commit verificar `git status` limpio + `git fsck` + conteo de líneas de los archivos tocados en HEAD. Si git no ve un cambio: `git update-index --really-refresh`. La suite puede pasar de ~20 s a ~100 s por el sync: si algo parece colgado, probablemente sea eso.

- **Cómo correr la suite:** `.venv\Scripts\python.exe -m pytest -q` (Python 3.11 del venv). `python` a secas agarra la 3.14 del sistema y la suite ni colecta.
- **`Borrar/`** (gitignoreada) guarda a propósito solo el código del scoring retirado (`scoring-retirado-*/` + `test_scoring_snapshot.py`, referenciados desde `MAPA.md`). Barrerla al cerrar cada sesión: nada más debería acumularse ahí.

## 📌 Recordatorios permanentes

- No commitear datos (`data/`, `*.xlsx`, `*.db`, `.env`, y desde el 22/9 también `*.db-shm`/`*.db-wal` por nombre).
- Una fase a la vez, cerrada y desplegable.
- Cerrar sesión = bitácora del módulo + `EN-HUMANO.md` + este archivo, sellar la `BITACORA.md` de cada carpeta tocada (el hook reindexa al commitear).
