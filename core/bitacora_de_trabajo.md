# Bitácora — core/ (núcleo compartido)

> Registro cronológico del trabajo de este módulo. **Una entrada por sesión.**
> Formato de cada entrada: `fecha · autor (Claude+modelo / Franco) · qué se hizo · por qué · estado`.
> Regla: no cerrar una sesión sin dejar la entrada acá y actualizar `/ESTADO.md` en la raíz.

<!-- ultima_actualizacion: 2026-10-19 -->

## Estado del módulo
**Fase de implementación:** en producción desde Fase 1
**Situación:** ✅ en producción

## Registro

## 2026-07-10 — Núcleo compartido poblado (Fase 1)
- **Autor:** Claude (Fable 5), con Franco.
- **Qué:** `core/auth/` (auth, session_tokens, current_user, login UI — ex Mis-Finanzas), `core/db.py` (módulo plano, no paquete: los tests monkeypatchean sus atributos, p. ej. BACKUP_DIR), `core/theme/` (_styles, _theme, _responsive, _logo — "Cosmic Slate").
- **Por qué:** el `core/` compartido es la clave anti-refactor: auth/db/theme viven una sola vez y cada lugar los importa.
- **Estado:** ✅ en producción. Nota: `core/db` DEBE seguir siendo módulo plano.

## 2026-09-22 — Reparaciones únicas, tolerancia acotada y fin de las fachadas
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** `db.py`: M3, M7 y M8.5 pasan a correr **una sola vez** (`_NIVEL_REPARACIONES` en `PRAGMA user_version`, dentro de la transacción de `_migrate`); M5 recibe el guard post-D2; nuevo `es_tabla_faltante()`; docstrings al día; imports muertos fuera. `market_data/`: `_errores.py` (`FuenteNoDisponible`, `ERRORES_DE_RED`), caché negativa solo con respuesta válida en Docta y Yahoo, `except` acotados en precios/mep/indices. `auth/`: fachadas `current_user.py`/`current_workspace.py` borradas. `theme/`: `inline_logo`/`try_set_logo` borradas.
- **Por qué:** auditoría del 22/9 — las reparaciones pisaban decisiones del usuario en cada reinicio de Fly; la caché negativa convertía "Docta/Yahoo no contestó" en "no existe" para siempre; los `except Exception` escondían bugs (trampas 16, 19, 36).
- **Estado:** ✅ suite 865 passed, 0 skipped; huella de números de producción idéntica antes/después.

## 2026-10-15 — API HTTP y M17 (Fase A, ADR-0008)
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** `core/api/` nuevo: `servidor.py` (ThreadingHTTPServer en 127.0.0.1:8000, firma HMAC de Meta, dedupe por wamid, cola con un solo hilo trabajador, 503 sin configuración) y `whatsapp_meta.py` (único módulo que habla con Meta: verificación, eventos, envío de texto partido en 4096, números canónicos sin el 9). `db.py`: M17 (`whatsapp_mensajes`, `whatsapp_estado`), aditiva.
- **Por qué:** cargar gastos desde el celular con costo cero (sin plantillas, sin tarjeta).
- **Estado:** ✅ tests en verde y smoke test del proceso real; sin desplegar.

## 2026-10-19 — M19 y M20 (Fase D, paso 2)
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** `db.py` suma **M19** (`lotes`, `lote_operaciones`) y **M20** (`gasto_cuentas`), las dos aditivas (`CREATE TABLE IF NOT EXISTS`). La M16 queda liberada (ADR-0009 reemplazó las cuentas de ADR-0006).
- **Por qué:** los lotes de la conciliación y el bruto de los gastos con cuenta (`docs/PLAN-FASE-D.md`).
- **Estado:** ✅ suite 677 passed, 0 skipped. Sin desplegar.

## 2026-10-19 (más tarde) — Recibir archivos por WhatsApp (Fase D, paso 3)
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** `core/api/archivos.py` (nuevo: qué es un archivo, por su contenido), `whatsapp_meta.descargar_archivo` (Graph API: id → URL → contenido, a memoria, tope 10 MB) y el hilo trabajador que lo baja primero y se lo pasa a `procesar_archivo`.
- **Por qué:** el extracto, los resúmenes y las fotos llegan por acá (`docs/PLAN-FASE-D.md`).
- **Estado:** ✅ suite 711 passed, 0 skipped. Sin desplegar.

## 2026-10-19 (noche) — M21: conciliación (Fase D, paso 4a)
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** M21 en `db.py`: filas del banco, emparejamientos, reglas aprendidas y saldos declarados. Aditiva.
- **Estado:** ✅ suite 781 passed, 0 skipped. Sin desplegar. (El índice único de `emparejamientos` incluye el rol `anterior`, de la guarda del corte.)

## 2026-10-20 — M22 y el dólar oficial (Fase D, paso 5)
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** M22 (`resumenes`) en `db.py` y `core/api/cotizaciones.py` (ArgentinaDatos).
- **Estado:** ✅ suite 837 passed, 0 skipped. Sin desplegar.

## 2026-10-20 (noche) — Cliente de Gemini (Fase D, paso 6)
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** `core/api/gemini.py` (solo extrae filas en JSON) y `GEMINI_API_KEY` / `GEMINI_MODELO` en `.env.example`.
- **Estado:** ✅ suite 859 passed, 0 skipped. Sin desplegar.

## 2026-10-21 (noche) — Rendimiento, frente 3: `version_datos()` para cachear sin números viejos
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** `core.db.version_datos()` (`PRAGMA data_version` sobre una conexión vigía). Las pantallas lo usan de clave de caché.
- **Por qué:** cada click recalculaba lo mismo; una caché por tiempo mostraría tarde lo que carga el bot desde otro proceso.
- **Estado:** ✅ 994 passed, 0 skipped. Sin commitear ni desplegar.

## 2026-10-21 (más tarde) — Rendimiento, frente 4: M25
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** M25, índice `(workspace_id, fecha, id)` en `transacciones`.
- **Por qué:** cada lectura ordenada por fecha armaba un B-tree temporal.
- **Estado:** ✅ 999 passed, 0 skipped. Sin commitear ni desplegar.

## 2026-12-14 — Otros números de WhatsApp en modo básico (ADR-0013)
- **Autor:** Claude (Opus 5.5), con Franco.
- **Qué:** M26 `whatsapp_vinculos`; `core/api/vinculos.py`; el servidor decide por remitente (Franco, vinculado o desconocido) y cada trabajo lleva su workspace; el prefijo del estado del canal vive en `context.py`; `scripts/vincular_whatsapp.py`.
- **Por qué:** una familiar de Franco va a tener su propio Secretario de gastos dentro del sistema de Franco, sin cruzarse con lo de él.
- **Estado:** 🟡 en `main`, sin desplegar. Suite: 1200 passed.

## 22/12/2026 — M27, `banco_filas` con `repeticion`

Rehace la tabla (cambia el `UNIQUE`), así que corre en `_migrar_banco_filas`, fuera de `_migrate` y con las claves foráneas apagadas: si no, el `DROP` borra los `emparejamientos`. Test: `tests/test_migracion_banco_filas.py`.

## 17/12/2026 — `core/formato.py`
`fmt_pct` y `_es_ar` (formato numérico argentino) se movieron de `places/finanzas/helpers/_format.py` a `core/formato.py`, para que Inicio no importe helpers de Finanzas. `_format.py` los re-exporta. En el mismo ajuste: `buscar_movimientos` escapa `%`, `_` y `\` del texto buscado (`LIKE … ESCAPE`), y `_semaforo.GRUPO_TOTAL_GASTOS` nombra el grupo representante de la fila TOTAL GASTOS.

## 20/12/2026 — El 15 de los celulares argentinos
El panel nuevo de Meta guarda un celular argentino recién agregado con el 15 (`54 11 15 …`) y a esa lista no le sirven `54…` ni `549…`. `whatsapp_meta.formatos_envio` prueba también con el 15 (característica de 2, 3 o 4 cifras) y recuerda el formato que anduvo. Verificado en producción con el número de Agustina.
