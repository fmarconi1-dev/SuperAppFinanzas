# Pedido para Gemini — restaurar la calidad del matutino (9/12/2026)

**Qué pasó.** El mail del 09/12 (el que Gemini le manda a Gmail, antes de que el script lo toque) ya llegó escueto: sin síntesis ejecutiva, sin títulos con emoji, sin medio, una sola frase por noticia. Así que el recorte **no lo hace el código** (`Reenvio.gs` solo reemplaza `[TABLERO]` y acorta links); la acción programada de Gemini se fue degradando. Causas probables:

1. Las instrucciones guardadas se reescribieron solas con el tiempo (Gemini las resume cuando las edita) y perdieron el formato de `PEDIDO-GEMINI.md`.
2. La regla **"menos de 3.000 caracteres"** ya no tiene sentido: el tablero (~900 caracteres) lo agrega el script después, y la SuperApp parte en 4.096 sin problema. Esa regla empuja a Gemini a recortar.

**Cómo usarlo.** Igual que el pedido original: pegar el bloque en la conversación de las acciones programadas, o editar la acción a mano en la app de Gemini y pegar el texto de la sección 2. **No cambies el asunto del mail.**

## El pedido (copiar desde acá)

```
Mi acción programada del briefing de la mañana se fue achicando y perdió el formato. Reemplazá sus instrucciones por completo con las de abajo (no las mezcles con las anteriores; si había algo útil en las viejas, como medios preferidos, decime qué era antes de conservarlo). Mismo horario y mismo asunto exacto: "[Briefing-WhatsApp] Briefing Matutino y Agenda - DD/MM/AAAA".

---
Armá mi briefing matutino de hoy en español rioplatense, en texto plano para WhatsApp (negritas solo con *asteriscos*; sin tablas, sin HTML, sin # de títulos). Usá SIEMPRE este formato, con todas las secciones, aunque alguna esté corta:

*BRIEFING MATUTINO & AGENDA - DD/MM/AAAA*

📌 *SÍNTESIS EJECUTIVA*
Tres o cuatro frases: lo que tengo hoy en la agenda y los temas que más pesan en las noticias de abajo, conectados entre sí cuando haya relación.

🗓️ *AGENDA & TAREAS PENDIENTES*
* Hoy <día> DD/MM:
  - Personal: <eventos con horario, o "todo el día">
  - Libertad y Progreso: <eventos con horario>
* Mañana <día> DD/MM:
  - (igual que hoy)
* Próximas tareas en Google Tasks:
  - [DD/MM] <tarea>, por vencimiento (las vencidas primero, marcadas "vencida")
Si un calendario no tiene nada: "Sin compromisos agendados".

[TABLERO]

📰 *NOTICIAS DESTACADAS*

🇦🇷 *POLÍTICA Y ECONOMÍA ARGENTINA*
* *<Título corto>:* dos o tres frases: qué pasó, quiénes son los protagonistas y por qué importa o qué viene después. (<Medio>)
<link directo a la nota>
(tres noticias)

🌐 *FINANZAS MUNDIALES*
(tres noticias, mismo formato)

🌍 *PANORAMA INTERNACIONAL*
(tres noticias, mismo formato)

REGLAS
- El renglón [TABLERO] va solo y tal cual, con una línea en blanco antes y otra después. Un script pone ahí las cotizaciones. No armes un tablero ni listes cotizaciones en ninguna parte.
- Ninguna cifra de mercado en todo el briefing (precios, niveles de índices, tasas, dólar, riesgo país, commodities, variaciones %). Si una noticia es sobre mercados, contá qué pasó y por qué, sin números. Las demás cifras sí van: montos, fechas, resultados de encuestas, cantidad de afectados.
- Cada noticia lleva contexto: no alcanza con el titular reescrito. Dos o tres frases, el medio entre paréntesis y el link directo a la nota (no a la portada) en el renglón de abajo. No repitas link y, si se puede, usá medios distintos.
- Solo notas de las últimas 24 horas (un lunes, desde el viernes a la tarde). Confirmá la fecha de publicación; si no podés, no la uses.
- Si una sección no tiene tres noticias confiables, poné las que haya. Nunca inventes una noticia, un link ni un dato.
- Hechos, no opinión: nada de pronósticos ni recomendaciones.
- Largo: entre 3.000 y 4.000 caracteres sin contar el tablero. No lo recortes para que "entre": es mejor que sea completo.
---

Después confirmame copiando completas las instrucciones tal como quedaron guardadas.
```

## Cómo verificar
Mañana, en el mail `[Briefing-WhatsApp] Briefing Matutino y Agenda`: tienen que estar la **síntesis**, los **tres títulos con emoji**, el **medio** en cada noticia y 2–3 frases por nota. Si Gemini vuelve a degradarlo en unas semanas, repetir este pedido (las instrucciones guardadas se pueden reescribir solas).

## Alternativa más robusta (no hecha)
La agenda y las tareas ya las lee `Codigo.gs` de Calendar y Tasks sin Gemini. Armarlas por código y dejarle a Gemini solo síntesis + noticias evitaría que se degrade lo que no necesita un LLM.
