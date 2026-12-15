# ADR-0013 — Un Secretario para otra persona, dentro del sistema de Franco

**Fecha:** 2026-12-14 · **Estado:** ✅ aceptada (Franco, 14/12/2026) · **Fase:** fuera de la numeración (pedido puntual)
**Modifica:** ADR-0008 ("el número personal de Franco como único destinatario autorizado") y la regla de `CLAUDE.md` "Multiusuario/SaaS: recién en Fase 8". No es un SaaS: es una persona de la familia, habilitada a mano por Franco.

## Contexto

Franco pidió el 14/12/2026 que una familiar tenga su propio Secretario, sobre todo para los gastos personales, sin instalar nada.

Lo que ya había:

- La **base y la web ya eran multiusuario**. Había `usuarios`, `workspaces` y `workspace_members`, y cada transacción y categoría tiene su `workspace_id`. El alta en la web funciona con un código de invitación (`SIGNUP_CODE`), y la bienvenida arranca con las categorías vacías.
- El **bot era de una sola persona**. Atendía un único número (`WHATSAPP_NUMERO_AUTORIZADO`) y le cargaba todo a un único usuario (`SUPERAPP_DEFAULT_USER`). Además, varias cosas daban por hecho que quien escribe es Franco:
  - el estado del canal (`pendiente`, `modo_gemini`) era global;
  - `deshacer` buscaba "lo último" entre todos los mensajes;
  - cualquier mensaje abría la ventana de 24 h y destrababa la cola de briefings;
  - el workspace salía de la config, no del remitente.
- El **Inicio de la web** le mostraba a cualquiera la agenda de Google de Franco, y le dejaba tildar sus tareas.

## Decisión

1. **Vive en el sistema de Franco.** Mismo Fly, mismo número de prueba de Meta, misma base. Costo cero, como siempre (ADR-0008): el bot solo contesta, nunca le escribe primero.
2. **El número de Franco no cambia.** Sigue en los secretos, con el flujo completo. Cada **otra** persona es una fila de `whatsapp_vinculos` (M26): número canónico → usuario y espacio personal. Un número que no es ninguno de los dos se ignora sin guardar el texto, como hasta ahora.
3. **Vincular lo hace solo Franco**, con `scripts/vincular_whatsapp.py`, dentro de Fly. Ella crea su cuenta en la web y Franco ata su número. No hay forma de vincularse desde WhatsApp: el bot sigue sin procesar números desconocidos.
4. **Modo básico, como lista de lo permitido** (`comandos._procesar_basico`): un gasto o ingreso, varios en un mensaje con su *ok*, *sí*/*no*, `resumen` (sin la línea de caja, FIMA y efectivo), `deshacer` y `ayuda`. Todo lo demás contesta «no está habilitado» sin escribir nada: agenda, balances, saldos, Gemini, correcciones `#N` y `dólar`. Los archivos ni se bajan. `api._procesar_basico` no le pasa la agenda, Gemini, el cotizador ni los balances de Franco.
5. **Categorías: arranca vacío** (decisión de Franco). Una categoría nueva se pregunta antes de crearla, como siempre. En modo básico queda como **Gasto Variable**, o como **Ingreso** si solo entró como ingreso, para que su `resumen` no muestre $0 de gastos. Lo cambia en la web.
6. **Nunca se cruzan.**
   - El estado de cada persona va con su prefijo (`u<id>:pendiente`; el de Franco queda igual).
   - `deshacer` busca entre los mensajes de quien escribe.
   - El workspace sale del remitente.
   - Los mensajes de ella no abren la ventana de Franco ni le vacían la cola.
7. **La web:** la agenda y la línea de estado del Secretario del Inicio son solo del dueño (`vinculos.es_duenio`). Lo demás ya era por workspace.
8. **Privacidad:** sus datos quedan en la base de Franco, que como administrador puede verlos. Franco confirmó que ella lo acepta. La política de `/api/privacidad` dice ahora "uso personal y familiar".

## Lo que no se hizo (a propósito)

- **El espacio familiar compartido por WhatsApp.** Ya existe en la web (Configuración → Espacio compartido); Franco dijo que todavía no hace falta. La tabla guarda `workspace_id`, así que sumarlo después es cambiar a qué espacio apunta el vínculo.
- **Un instalador para que cada persona tenga su propio servidor.** Se descartó por ahora: es mucho más difícil para alguien no técnico.
- **Conciliación para ella.** Solo lee Galicia, AMEX y VISA con las reglas de Franco. Si algún día hace falta, se necesita un lector para su banco.

## Consecuencias

- Meta deja cargar pocos números en la lista del número de prueba (el panel muestra el tope; suele ser 5). Cada persona nueva ocupa uno.
- Si ella deja de ser miembro de su espacio, su número pasa a ignorarse solo (`vinculos.buscar` exige la membresía).
- El paso a paso para habilitarla está en `docs/SUMAR-UNA-PERSONA.md`.
