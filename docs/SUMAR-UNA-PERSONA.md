# Sumar una persona a su propio Secretario (ADR-0013)

Paso a paso para habilitar a alguien de la familia: ella carga sus gastos por WhatsApp en **su** espacio, con el mismo número del Secretario que usás vos. Lo tuyo no cambia.

**Lo que va a poder hacer:**

- cargar gastos e ingresos (uno o varios por mensaje);
- pedir el `resumen` del mes;
- `deshacer` lo último que cargó;
- ver sus números en la web (Inicio y Finanzas).

**Lo que no:** agenda, briefings, balances, conciliación, fotos ni Gemini.

---

## Una sola vez: publicar el cambio

1. Backup, como antes de cualquier deploy (`docs/RUNBOOK.md`).
2. Push de `main` y deploy (`fly deploy`). La migración M26 corre sola al arrancar y solo suma una tabla.

## Para cada persona

### 1. El código de invitación (vos)

Fijate si ya hay uno cargado:

```powershell
fly secrets list -a superapp-finanzas
```

Si en la lista no aparece `SIGNUP_CODE`, cargalo (la app se reinicia sola):

```powershell
fly secrets set SIGNUP_CODE=elegi-una-palabra -a superapp-finanzas
```

Pasale a ella tres cosas: la dirección de la web, ese código y el número del Secretario.

### 2. Ella crea su cuenta (ella)

1. Entra a la web → pestaña **Crear cuenta**.
2. Completa nombre, un usuario (sin espacios), una contraseña y el código de invitación.
3. Aparece la bienvenida: pide el saldo que tiene hoy en su cuenta (o 0) y, opcional, un fondo en dólares. Sus categorías arrancan vacías y las va creando a medida que carga.
4. Te dice **qué usuario eligió**.

### 3. Su número en el panel de Meta (vos)

El número de prueba solo le contesta a los números de su lista.

Es el mismo paso que hiciste con tu número el 15/10 (`docs/WHATSAPP-CANAL.md`, paso 4):

1. En [developers.facebook.com](https://developers.facebook.com), entrá a tu app → **WhatsApp → Configuración de la API** (*API Setup*).
2. En el campo **Para** (*To*), elegí **Administrar lista de números**.
3. Agregá el celular de ella **con el 9**: `+54 9 11 …`. Sin el 9, Meta lo acepta pero nunca le entrega nada (lo mismo que pasó con el tuyo el 15/10).
4. Meta le manda a ella un código por WhatsApp. Ella te lo pasa y vos lo escribís en el panel.

**No toques "Enviar mensaje"** en ese panel: manda una plantilla, que es lo único que Meta cobra.

### 4. Vincular su número a su cuenta (vos)

Primero confirmá el usuario exacto:

```powershell
fly ssh console -a superapp-finanzas -C "python /app/scripts/vincular_whatsapp.py usuarios"
```

Después vinculá. El número va con código de país; con o sin el 9 da igual. Reemplazá `ana` y el número por los de ella:

```powershell
fly ssh console -a superapp-finanzas -C "python /app/scripts/vincular_whatsapp.py vincular ana 5491122223333"
```

Tiene que decir «Listo: el WhatsApp … queda vinculado a ana». Si dice `ERROR`, el texto explica por qué y no cambió nada.

### 5. Ella le escribe al Secretario (ella)

1. Agenda el número del Secretario en su celular.
2. Le escribe **hola**: le llega la ayuda con los formatos.
3. Prueba un gasto, por ejemplo `2500, super`. Como la categoría no existe, el bot pregunta «¿La creo?» y ella contesta **sí**.
4. Con `resumen` ve el mes.

El Secretario **nunca le escribe primero**: solo le contesta (así sigue siendo gratis).

### 6. Cerrar el registro (vos, opcional)

Si no va a haber nadie más, sacá el código para que nadie más pueda crear cuentas:

```powershell
fly secrets unset SIGNUP_CODE -a superapp-finanzas
```

---

## Después

- **Ver quién está vinculado:** `vincular_whatsapp.py listar`.
- **Cambiarle el número:** volvé a correr `vincular` con el número nuevo (reemplaza el anterior). Acordate de sumar el número nuevo en el panel de Meta.
- **Sacarle el WhatsApp:** `vincular_whatsapp.py desvincular ana`. Su cuenta y sus datos en la web quedan.
- **Sus categorías:** las que crea por WhatsApp quedan como Gasto Variable (o Ingreso, si llevaban `+`). Las cambia en la web, en Finanzas → Configuración.
- **Privacidad:** sus gastos están en tu base, en su propio espacio. Vos no los ves en tu app, pero como administrador de la base podrías verlos.
- **Si el bot recibe pero no le contesta** (en `fly logs`, `131030 … not in allowed list`):
  - Primero mirá el panel. Si al elegirla como destinatario dice «Ingresa un número de teléfono del destinatario válido», la verificación con el código no terminó: volvé a hacerla.
  - Si el panel la da por buena y Meta igual rechaza, es el formato. El panel nuevo guarda los celulares argentinos con el 15 (`54 11 15 …`), y desde el 20/12/2026 el bot también prueba ese formato.
- **Tope de Meta:** el número de prueba acepta pocos números en su lista (el panel muestra el tope; suele ser 5). Vos ya ocupás uno.
