# Decisiones de arquitectura (ADR)

Registro liviano de decisiones importantes. Una decisión = un archivo `ADR-NNNN-titulo.md`.
Formato: Contexto · Decisión · Alternativas · Consecuencias · Estado.

> **Numeración de fases.** Las ADR se escriben en su fecha y no se reescriben. Cuando la ADR-0003 o la ADR-0004 dicen "Fase 5" para el stack de datos de mercado, hoy eso es la **Fase 6** (Mercado en vivo): el 27/8/2026 la ADR-0006 insertó una Fase 5 nueva. La numeración vigente está en `ROADMAP.md`.

- `ADR-0001-monorepo-y-lugares.md` — Monorepo con núcleo compartido + lugares. ✅ Aceptada.
- `ADR-0002-scoring-snapshot-remoto.md` — El scoring se calcula en batch y la app lee el snapshot. ⛔ **Retirada (5/8/2026)**: el scoring se sacó de la app; el código quedó en `Borrar/`.
- `ADR-0003-cartera-nativa.md` — Cartera con DB propia; el Excel pasa a oráculo de reconciliación. ✅ Aceptada.
- `ADR-0004-fuente-mep-historico.md` — MEP histórico desde `argentinadatos` (el BCRA no publica MEP). ✅ Aceptada.
- `ADR-0005-realizado-ppc-movil.md` — El resultado realizado se mide con el PPC vigente al vender. ✅ Aceptada.
- `ADR-0006-captura-source-first.md` — Finanzas Personales pasa de transaction-first a source-first: cuentas y perímetro, tres fuentes que proponen, y el agente que dedupea. ✅ Aceptada.
- `ADR-0007-retiro-de-inversiones.md` — Se retira el lugar Inversiones entero (Cartera + Mercado en vivo); el código sale, las tablas `cartera_*` quedan quietas en la base. ✅ Aceptada (14/10/2026). **Deja como históricas las ADR-0003, 0004 y 0005.**
- `ADR-0008-enfoque-secretario.md` — La app pasa a ser un secretario personal: WhatsApp (Meta Cloud API, costo cero) + Google Calendar/Tasks vía Apps Script + dashboard nuevo, en fases A–D. ✅ Aceptada (14/10/2026). **Pone en pausa la Fase 5 (ADR-0006).**
- `ADR-0009-conciliacion-desde-el-secretario.md` — Conciliación por WhatsApp: saldo real = caja + FIMA + efectivo, la caja de ahorro manda, el pago de tarjeta se desarma con su resumen, emparejar sin duplicar, lotes con `deshacer`, fotos con Gemini solo para extraer filas. ✅ Aceptada (19/10/2026). **Reemplaza ADR-0006 §1 y fusiona la Fase D con la Fase 5.**
- `ADR-0010-numeros-de-mercado-por-codigo.md` — Los números de mercado del matutino y el cierre los arma `Mercado.gs` (Apps Script) desde fuentes con fecha; Gemini queda para agenda y noticias, y su cierre se da de baja. ✅ Aceptada (19/10/2026). **Modifica la decisión de la Fase B de que Gemini generara los dos briefings.**
- `ADR-0011-balances-en-la-superapp.md` — Balances de la semana por WhatsApp: el Apps Script pone el reloj y el Calendar; la SuperApp trae el calendario (Nasdaq), arma la lista, interpreta la respuesta y el resumen, con tests. Por ahora solo la fecha, sin ganancia ni ingresos. ✅ Aceptada (21/10/2026). **Modifica la ADR-0010 solo para los balances.**
- `ADR-0012-lenguaje-natural-en-el-secretario.md` — Lenguaje natural: Gemini traduce el mensaje a la gramática de siempre y el código decide; todo lo traducido se confirma con un *sí*. Entra cuando el parser no entiende, cuando lee una categoría nueva o cuando hay una propuesta abierta. ✅ Aceptada (3/11/2026): renglones de la propuesta en el plan gratis, confirmar siempre, preguntas libres al final. **Modifica ADR-0009 §8.**
- `ADR-0013-secretario-para-otra-persona.md` — Otra persona (una familiar de Franco) con su propio Secretario de gastos dentro del sistema de Franco: crea su cuenta en la web, Franco vincula su número (`scripts/vincular_whatsapp.py`), modo básico como lista de lo permitido, nunca se cruza con lo de Franco. ✅ Aceptada (14/12/2026). **Modifica ADR-0008 (único destinatario) y la regla "multiusuario en Fase 8".**
