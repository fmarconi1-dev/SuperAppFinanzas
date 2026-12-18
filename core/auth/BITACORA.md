# core/auth/

<!-- huella: b57674c5b201 -->

Resumen: Autenticación compartida: usuarios con bcrypt, pantalla de login/signup y tokens de sesión firmados. (Los contextvars de usuario/workspace viven en `core/context.py`.)

## Buscar acá si

- login, signup, contraseñas, código de registro (`SIGNUP_CODE`)
- "me pide loguearme en cada refresh" → tokens firmados en la URL (`session_tokens.py`, `SESSION_SECRET`)
- necesitás saber quién es el usuario o workspace actual desde lógica sin Streamlit → **no es acá**: `core/context.py` (las fachadas `current_user.py`/`current_workspace.py` se borraron el 22/9/2026)
- el botón de logout

## Qué hay acá

- `auth.py` — bcrypt + helpers contra la tabla `usuarios`.
- `login.py` — pantalla de login/signup + botón de logout.
- `session_tokens.py` — HMAC-SHA256; el token viaja como query param.

## Trampas

- `login.py` importa `core.db`. Por eso `core.db` no puede importar nada de `core/auth` (el ciclo que cortó `core/context.py` el 27/8).
- **Tests desde el 27/9/2026:** `tests/test_auth.py` (hash, alta, cambio de clave, rate-limit y la pantalla de login/alta con `AppTest`). Incluye que el usuario `local` que crea M1 **sin contraseña** no pueda entrar con ninguna.
- **El usuario distingue mayúsculas:** "Franco" no entra si la cuenta es "franco", y el celular pone la primera en mayúscula solo. El rate-limit, en cambio, no distingue (no se esquiva cambiando mayúsculas). Queda así **a propósito**: Franco descartó cambiarlo el 27/9/2026 (`MEJORAS.md`).
- Sin `SESSION_SECRET` configurado no hay persistencia de sesión entre refreshes (opcional por diseño; ver `.env.example`).

## Estado

- **Funciona:** en producción desde Fase 1.
- **17/10/2026 (Fase C, rebranding):** la pantalla de login dice **Secretario** (antes "Radar Financiero") con la bajada "Tus finanzas, tu agenda y tus pendientes, en un solo lugar.", y el color de la bajada sale del token `--cs-text-mid` en vez de un hex fijo. El logo del moño, centrado, lo dibuja `core/theme/_logo.py`. Sin cambios en la autenticación.
- **2026-12-15 (Claude, Sonnet 5.5):** El login va en `st.container(key="login_card")` (CSS `.st-key-login_card`, 420 px, centrado) en vez de `st.columns([1, 2, 1])`: en 641–1024 px la regla responsive forzaba las columnas al 45 % y el bloque quedaba corrido a la derecha.


## Proximo paso

—
