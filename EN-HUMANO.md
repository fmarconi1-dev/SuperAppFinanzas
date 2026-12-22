# En humano 🧑‍💻→🙂

Este archivo cuenta, **en lenguaje llano y sin tecnicismos**, qué se fue haciendo en el proyecto y para qué sirve. Es para Franco (y para cualquiera que no quiera leer código ni bitácoras técnicas). Si algo acá suena a jerga, está mal escrito.

**Reglas de este archivo:**
- Lo actualiza el Claude que trabaja, **cada vez que completa un avance importante** (y como mínimo una vez por sesión).
- Cada entrada responde tres cosas: **qué se hizo**, **para qué te sirve a vos**, y **qué sigue**.
- Nada de nombres de archivos raros ni términos técnicos sin traducir. Si hay que nombrar algo técnico, se explica al lado con una analogía.

---

## 22 de diciembre de 2026 — El Secretario te avisa cuando un servicio aumenta

**Qué se hizo.** *controles* ahora también compara cada servicio con lo que pagabas hace uno y tres meses, y marca con ⚠️ los que subieron 5% o más. Al final suma los intereses y comisiones del año, con los impuestos aparte.

**Para qué te sirve.** Ves los aumentos que pasan de a poco. Con tus datos ya encontró uno: las expensas subieron 8,4% en tres meses.

**Qué sigue.** Subirlo al servidor y probarlo desde el celular.

---

## 22 de diciembre de 2026 — Retoques en la tablet

**Qué se hizo.** En Diario ya se ven el motivo completo y el comentario, y se fue el porcentaje raro. En Mensual entra la columna «Consumido». Los títulos largos de las tarjetas ya no se cortan. Saqué la previsión de $1 de Inversiones de diciembre.

**Para qué te sirve.** Ves lo importante sin arrastrar la tabla.

**Qué sigue.** Subirlo al servidor (deploy).

---

## 22 de diciembre de 2026 — El Secretario te avisa si algo se cobró dos veces

**Qué se hizo.** Una palabra nueva: *controles*. Revisa el extracto del banco y los resúmenes de las tarjetas, y te dice si un mismo comercio te cobró el mismo importe dos veces en pocos días, y qué te cobró el banco (comisiones, intereses, impuestos). Marca con ⚠️ lo que merece una mirada.

**Para qué te sirve.** Para reclamar a tiempo un cobro doble o una comisión nueva. Lo probé con tus datos de hoy: no hay nada raro. Solo mira y te cuenta: no cambia nada.

**Qué sigue.** Subirlo al servidor (deploy). Después, que avise cuando un servicio aumenta y cuánto pagaste de intereses y comisiones en el año.

---

## 22 de diciembre de 2026 — Dos movimientos iguales ya no traban el extracto

**Qué se hizo.** Si el mismo importe entraba y salía dos veces en un día, la carga del extracto fallaba. Ahora el Secretario guarda los dos.

**Para qué te sirve.** Podés mandar el extracto por WhatsApp sin que se trabe.

**Qué sigue.** Hacer un backup y subirlo al servidor (deploy): este cambio reacomoda una parte de la base.

---

## 22 de diciembre de 2026 — Arreglo en la conciliación

**Qué se hizo.** Cuando cargabas los haberes como una resta (750000-742000), el Secretario creía que era un gasto compartido y tomaba plata que te entraba como si te lo estuvieran devolviendo. Ya no.

**Para qué te sirve.** Los reintegros y las transferencias que recibís aparecen para que digas qué son, en vez de perderse.

**Qué sigue.** Falta que lo subas al servidor (deploy).

---

## 21 de diciembre de 2026 — Las preguntas libres pasaron la prueba

**Qué se hizo.** Se le hicieron al Secretario de verdad (con Gemini, en el servidor) las 28 preguntas de prueba: «¿cuánto gasté en octubre?», «top 3 de gastos del mes pasado», «¿gasté más en salidas o en compras?», etc. Ninguna dio una cifra equivocada. Había un detalle: si preguntabas «¿cuánto gasté en súper?» sin decir cuándo, a veces te preguntaba «¿de qué período?» en vez de tomar este mes, como decidiste. Eso quedó arreglado: ahora contesta el mes en curso y lo aclara en la primera línea.

**Para qué te sirve.** Podés preguntarle cosas de tus gastos con tus palabras y te contesta con las mismas cuentas del tablero. Si no entiende, pregunta; no inventa.

**Después del deploy** apareció un caso más: a «¿cuánto gasté en comida?» a veces te contestaba el gasto de todo el mes. Ahora, si nombrás algo que no es una categoría, te repregunta (o lo busca en los comentarios y te lo dice). En la prueba quedaron las 28 bien.

**Ya está en producción** (lo subiste el 21/12) y la prueba contra tu Secretario real dio las 28 bien.

**Qué sigue.** Probarlo vos desde el celular con tus propias preguntas.

---

## 20 de diciembre de 2026 — Agustina ya tiene su Secretario

**Qué se hizo.** Agustina creó su cuenta, se sumó su número en el panel de Meta y se vinculó a su cuenta. Al principio el Secretario recibía sus mensajes pero no le podía contestar: Meta había guardado su número con el 15 adelante (como se marca un celular desde un fijo) y no aceptaba las otras formas de escribirlo. Ahora el Secretario prueba también esa forma, y le contesta.

**Para qué te sirve.** Ella carga sus gastos por WhatsApp en su propio espacio; vos no los ves en tu app y ella no ve lo tuyo. Se revisó en la base: sus pruebas no tocaron nada tuyo.

**Además** quedó guardado el trabajo de las «preguntas libres» («¿cuánto gasté en salidas en noviembre?»), que estaba hecho desde el 18/12 pero sin guardar. Ojo: ya estaba funcionando en tu Secretario, porque el deploy sube la carpeta tal como está (guardado o no) y el lenguaje natural está prendido. Solo consulta, nunca carga nada; falta la prueba formal de las 28 preguntas.

**Qué sigue.** Que Agustina lo use unos días. Si alguien más de la familia quiere uno, los pasos están en `docs/SUMAR-UNA-PERSONA.md`.

---

## 15 de diciembre de 2026 — Veinte arreglos de uso, de cuentas y de estética

**Qué se hizo.** Una tanda grande de mejoras que pediste:
- **Libro Diario:** el movimiento que subía el saldo pero salía en blanco (una devolución) ahora se ve, como egreso en negativo. Además hay atajos de período (7d, 15d, 30d, mes actual, rango) y una fila de totales.
- **Mensual:** donde no hay previsión dice «Sin meta» (ya no «None» ni porcentajes gigantes). Cada fila tiene semáforo (verde, ámbar, rojo) con el criterio de cada grupo, y el gráfico se separó en Gastos e Ingresos/Inversiones para que se lea.
- **Dashboard:** el gráfico de gasto por categoría ahora son barras de mayor a menor, cada una de su color, con el monto y el porcentaje escritos; las inversiones quedan afuera salvo que las actives. Los meses salen en español y el mes en curso se ve rayado.
- **Desahorro:** el ingreso sigue calculándose igual que siempre, pero ahora se aclara cuánto de ese ingreso es venta de divisa o retiros (cambios de activo) y cuánto es ingreso genuino.
- **Inicio:** botones para cargar un movimiento o crear una tarea, las tareas muestran su urgencia, los eventos de todo el día (Casa, Oficina) son etiquetas junto a la fecha, y desapareció el botón que tapaba un evento.
- **Transacciones:** montos y motivos frecuentes en píldoras chicas, el motivo ya no arranca en «Ajuste Reconciliación», el botón dice «Agregar gasto» o «Agregar ingreso» según el motivo, y los últimos movimientos tienen colores y buscador.
- **Todo lo demás:** login centrado, textos secundarios más claros, botón violeta solo en la acción principal (los botones de los formularios no se pintaban de violeta: ahora sí), números en formato argentino, badge del espacio activo y botón para volver a Inicio.

**Para qué te sirve.** Menos errores de lectura (nada en blanco, nada inventado), menos scroll para cargar un gasto y un Inicio más útil de un vistazo.

**Qué sigue.** El push y el deploy son tuyos. Los \$1 de previsión en Inversiones ya no hacen falta: ponelos en 0 en el editor de Mensual. Si en algún navegador la app se queda en «CONNECTING», avisame con cuál: no pude reproducirlo desde acá.


---

## 14 de diciembre de 2026 — Un Secretario para alguien de la familia

**Qué se hizo.**
- **Otra persona puede tener su propio Secretario de gastos**, usando tu mismo número del Secretario y tu mismo servidor. Ella crea su cuenta en la web con el código de invitación. Vos le habilitás el WhatsApp con un comando, que es como darle una llave a su número.
- **Lo de ella y lo tuyo no se mezclan nunca.** Si ella deja un gasto esperando su *sí* y vos contestás *sí*, no pasa nada. Su *deshacer* no borra lo tuyo. Sus mensajes no te despiertan los briefings guardados.
- **Ella tiene la versión simple:** cargar gastos (uno o varios), *resumen* y *deshacer*. Agenda, balances, conciliación, fotos y Gemini le contestan que no están habilitados, y nada de tu Google ni de tu Gemini le llega.
- **Sus categorías arrancan vacías.** Cuando usa una nueva, el Secretario le pregunta antes de crearla. Queda como gasto variable (o ingreso, si llevaba +), así su *resumen* no le muestra $0.
- **En la web,** el Inicio ya no le muestra tu agenda ni tus tareas a nadie más que a vos.

**Para qué te sirve.** Le das a tu familiar lo mismo que usás vos para los gastos, sin que tenga que instalar nada y sin pagar un peso más.

**Qué sigue.** Publicar el cambio (backup, push y deploy) y seguir el paso a paso de `docs/SUMAR-UNA-PERSONA.md`. Tenés que cargar su número en el panel de Meta (con el 9) y correr el comando que la vincula. El espacio compartido de la familia ya existe en la web, por si algún día lo quieren usar.

---

## 4 de diciembre de 2026 — Conciliación lista para subir

**Qué se hizo.** A lo del 1/12 se le sumó una respuesta más: *N banco*, para un gasto tuyo que salió de la cuenta pero no coincide renglón a renglón. Con el extracto del 4/12 y los dos resúmenes de tarjeta se ensayó la carga completa sobre una copia de la base.

**Para qué te sirve.** Dejás el extracto y las tarjetas al día sin que se duplique lo que ya habías cargado a mano.

**Qué sigue.** Ya está desplegado y la carga subida a producción (de paso se arregló el script que sube la base, que fallaba por los espacios de la carpeta). En el próximo extracto, a la transferencia de $600.000 contestale *no*.

---

## 1 de diciembre de 2026 — El Secretario se explica mejor al conciliar

**Qué se hizo.**
- **Ya no inventa coincidencias raras.** El extracto del 30/11 mostraba «¿será Servicios $63.000?» para una compra de títulos. Ahora una compra de títulos o de dólares solo se compara con lo suyo.
- **Entiende cuando el banco parte una compra en dos.** Cargaste «Compra Divisa $78.369,52» y el banco puso dos filas de $62.865,01 y $15.504,51. Antes salía como dos faltantes y un sobrante «efectivo». Ahora te dice «suman justo» y lo une.
- **Ya no da por efectivo lo que claramente no lo es.** Dólares, inversiones e impuestos que no están en el banco quedan «sin decidir», y el *ok* te los pide antes de cargar nada.
- **Contestás por bloques.** *del 38 al 56 efectivo*, *5 y 7 no*, *sacá el 5*, *sobrantes efectivo*. Cuando hay muchos sobrantes los resume y *ver sobrantes* los muestra.
- **Los pagos de tarjeta que ya cargaste a mano** ahora tienen número: *1 ya cargado* y dejan de esperar un resumen.
- **Los ejemplos del final usan los números de esa propuesta.**

- **Lo que falta sale ordenado.** Compras con débito, otros pagos, transferencias recibidas y otros. Un mismo comercio queda junto: *del 2 al 4 salidas*.
- **Los comercios chicos se sugieren como Compras** y las transferencias que te mandan los amigos como devolución de esas compras. Lo grande (la UBA, los haberes de la Fundación) se pregunta. Nada de esto queda guardado como regla: te pregunta cada vez.
- **Servicios que no está en el banco ya no se da por efectivo.**

**Para qué te sirve.** Menos mensajes, menos riesgo de aceptar algo mal con un *ok* apurado.

**Qué sigue.** Que lo pruebes con el próximo extracto (después de pushear y desplegar). Lo de entender frases libres con Gemini necesita `LENGUAJE_NATURAL=1`, que sigue apagado.

---

## 19 de noviembre de 2026 — El Secretario ya no se traba con una línea que no entiende

**Qué se hizo.**
- **Contestar la conciliación como lista ya no se rompe por una línea.** El 11/11 mandaste «1. Salidas, 2. Salidas, 3. Compras» y una frase sobre el 8. Como la frase no la entendía, el Secretario tiraba el mensaje entero y encima lo leía como cuatro gastos nuevos. Ahora anota lo que sí entendió, te dice cuál línea no entendió y te muestra cómo quedó todo. Hasta que no aclares esa línea, un *ok* no carga nada.
- **«1 es salidas» ahora es «1 salidas».** Antes el «es» se tomaba como «es este gasto que ya cargaste» y daba error.
- **El resumen dice cuánta plata deberías tener** sumando la caja, FIMA y el efectivo. Ya tiene en cuenta los pagos de tarjeta que salieron del banco pero esperan el resumen, y las compras con tarjeta que todavía no pagaste.
- **Menos mails de error de Google.** Las dos fallas del 16/11 fueron de Google, que no pudo leer sus propios datos por un momento. No se perdió nada: el reloj vuelve a probar 10 minutos después. Ahora esas fallas se anotan sin mandarte un mail.

**Para qué te sirve.** Podés contestar como te sale más natural sin que se pierda lo que sí estaba bien, y con *resumen* ves de un vistazo si la plata te cierra.

- **«El 8 se resta de Haberes SBT» ahora hace eso:** un débito del banco que va a una categoría de ingreso le resta a ese ingreso, así el mes muestra lo que cobraste de verdad. Antes la plata cuadraba, pero los ingresos del mes quedaban inflados.

**Qué sigue.** Publicar los cambios (el reloj nuevo ya está en Google).

---

## 6 de noviembre de 2026 — Corregir lo cargado hablando, y Gemini cuando lo llamás

**Qué se hizo.**
- **Los haberes de UCEMA cuentan para el mes que corresponde.** Si entran desde el día 25, el Secretario los carga el primer día hábil del mes siguiente (los del 28/10 → 2/11), como hacías a mano. El banco sigue diciendo 28/10; lo que cambia es en qué mes cuentan.
- **Podés corregir lo que ya está cargado:** cambiarle la fecha a algo (*#505 fecha 02/11*) o partir un gasto (*partir #511 19400 + 1000 propina*: el café con tarjeta y la propina en efectivo). Así la conciliación encuentra los 19.400 de la tarjeta. Las dos cosas se deshacen con *deshacer*.
- **Gemini cuando lo llamás:** «hola gemini» lo prende: le escribís como te salga («los haberes del cema ponelos el 2/11», «el café fueron 19.400 con tarjeta y 1.000 de propina») y se acuerda de lo que vienen hablando. «chau gemini» lo apaga (o se apaga solo a la media hora). Igual que antes, todo lo que cambia algo te lo muestra y espera tu *sí*.

**Para qué te sirve.** Los ingresos y gastos quedan en el mes que corresponden, y lo que la conciliación no reconoce lo explicás en una frase.

**Qué sigue.** Publicarlo, corregir el ingreso de UCEMA del 28/10 que ya está cargado (*#505 fecha 02/11*) y correr la prueba con Gemini de verdad para ver cómo entiende estos pedidos nuevos.

---

## 3 de noviembre de 2026 (noche) — El Secretario empieza a entender cómo hablás

**Qué se hizo.** Primer paso del lenguaje natural. Cuando el Secretario no entiende un mensaje («ayer gasté 5 lucas en el chino», «la ferretería ponela en compras»), le pregunta a Gemini qué quisiste decir, en el formato de siempre. Antes de hacer nada, te lo muestra: «Entendí: ayer 5000, compras. ¿Va?». Solo con tu *sí* lo carga. También puede repreguntarte si le falta un dato, o contestarte una duda sobre la conciliación que tenés abierta.

**Para qué te sirve.** No tenés que acordarte del formato exacto. La IA nunca carga nada sola: si entendió mal, contestás *no* y no pasa nada.

**Qué sigue.** Aunque lo publiques, viene apagado. Primero lo pruebo con unas 50 frases tuyas contra Gemini de verdad (el paso 2); recién ahí lo prendemos y lo probás desde el celular. Tampoco te va a tirar una conciliación abierta: si lo que entendió armaría otra propuesta, te avisa y no hace nada.

---

## 3 de noviembre de 2026 (más tarde) — Los pendientes chicos, cerrados

**Qué se hizo.**
- **Una prueba que fallaba los primeros días de cada mes.** No era un problema de la app: la prueba armaba gastos de "hace 10 días", que a principio de mes caen en el mes anterior, y el Dashboard abre en "Este mes" vacío. Ahora la prueba usa gastos del mes en curso.
- **El editor de categorías ahora tiene pruebas** (crear, editar, borrar, lo protegido, lo que está en uso, y que cada espacio toque solo lo suyo). Antes estaba probado en un tercio.
- **El aviso del backup ya no culpa al token cuando el problema es otro.** En octubre el programa de Fly se había roto y el aviso decía "token vencido"; ahora primero se fija si el programa arranca y, si no, te dice que lo reinstales.

**Para qué te sirve.** Menos falsas alarmas, y si el backup falla, el aviso del Escritorio te dice la causa verdadera.

**Qué sigue.** Nada tuyo por estos arreglos; entran con el próximo deploy.

---

## 3 de noviembre de 2026 — El Secretario ahora entiende tu respuesta como lista

**Qué se hizo.** El 2/11 le contestaste la conciliación del extracto como una lista, un número por renglón ("1. Compras", "2. Ok"…), y te rechazó los 21 renglones. Solo entendía "1 compras, 2 ok" en una línea, con comas. Ahora entiende las dos formas: renglón por renglón, con o sin punto después del número, y "N ok" quiere decir "ese dejalo como me lo propusiste".

**Para qué te sirve.** Podés contestar como te sale natural. Como en tu lista no había un "ok" suelto al final, el Secretario te va a mostrar cómo quedó todo y espera tu "ok" para cargar. Si mandás la lista con un "ok" en el último renglón, carga directo.

**Qué sigue.** Publicarlo (eso lo hacés vos). Después, volvé a mandar la misma lista que mandaste el 2/11: la propuesta del extracto sigue abierta hasta el 4/11 a las 12:45 (dura 48 horas). Si ya venció, mandá el extracto de nuevo.

---

## 26 de octubre de 2026 — El antes y el después, medidos lado a lado

**Qué se hizo.** Se volvieron a correr las mismas pruebas del principio, con la versión vieja de la app y la nueva **una al lado de la otra, el mismo día**, para que nada más que los cambios explique la diferencia.

**Lo que ganaste** (en tu PC, con datos inventados del tamaño de los tuyos):
- **Cada click en Finanzas**: de unos 2 segundos de trabajo de la app a entre 3 y 7 centésimas cuando no cambió nada, y a una décima y media en el Dashboard justo después de cargar algo. En el celular se suma el cuarto de segundo de internet, que no cambia: lo vas a notar varias veces más rápido, no cien.
- **El Secretario se despierta 4 veces más rápido** después de un rato sin uso: el primer gasto por WhatsApp se procesa en un tercio de segundo en vez de más de uno.
- **La primera vez que abrís Finanzas** baja 1,6 MB menos y termina de dibujarse un 29 % antes.
- Todos los números de la app dan **exactamente igual** que antes.

**Lo que no cambió.** La primera vez que abrís el Inicio desde un celular con poca señal tarda lo mismo: lo que pesa ahí es el programa de Streamlit, que no es nuestro. Y los gráficos siguen siendo los de siempre, como elegiste.

**Qué sigue.** Que esto llegue a la app de verdad: guardar los cambios (commit), publicarla (eso lo hacés vos) y medir allá un par de cosas para confirmar.

---

## 22 de octubre de 2026 (mañana) — Fuentes, imágenes y archivos: nada que cambiar

**Qué se hizo.** Se revisó todo lo que baja el navegador además del programa en sí: el logo y el ícono ya son livianos, y no hay archivos propios que demoren la carga. Las letras se probaron cargar de otra manera: llegaban dos segundos antes, pero los títulos y los textos chicos cambiaban de tipo de letra, y preferiste dejarlos como están. Así que esta vez no se tocó la app.

**Algo que apareció de paso.** Hoy los títulos se ven con la letra de Streamlit, no con la que eligió el diseño de la app (Space Grotesk). No es un problema de velocidad; queda anotado por si algún día querés cambiarlo.

**Qué sigue.** La medición final: volver a correr las mismas pruebas del principio y comparar el antes y el después de todo junto.

---

## 22 de octubre de 2026 (madrugada) — Las cuentas salen mucho más rápido

**Qué se hizo.** Para saber a qué grupo pertenece cada movimiento (gasto fijo, variable, ingreso…), la app los revisaba de a uno, con una herramienta lenta para eso, y **todos** los de tu historia, incluso para mostrar solo la última semana en el Diario. Ahora usa la misma regla pero de una manera mucho más rápida, y el Diario revisa solo lo que muestra. Además se agregó un índice a la base (como el índice de un libro) para que encuentre tus movimientos ya ordenados por fecha.

**Para qué te sirve.** Cuando la app tiene que rehacer las cuentas (justo después de que cargás algo), el Diario tarda un 80 % menos y el Dashboard un 30 % menos. Los números son **exactamente los mismos**: lo comparé con la versión anterior, cuenta por cuenta.

**Qué sigue.** El último arreglo, el frente 5 (fuentes y archivos que baja el navegador), y después la medición final de todo junto.

---

## 21 de octubre de 2026 (casi medianoche) — La app recuerda lo que ya calculó

**Qué se hizo.** Antes, cada click en el Inicio, el Dashboard o el Diario volvía a leer todos tus movimientos y a hacer todas las cuentas de nuevo, aunque no hubiera cambiado nada. Ahora la app guarda el resultado y lo reusa hasta que cambie algo en la base. Y "cambie algo" incluye lo que cargás por WhatsApp: la app se da cuenta sola.

**Para qué te sirve.** Volver a una pestaña, recargar la página o tocar un filtro y volverlo atrás ahora es casi instantáneo: la app tarda dos centésimas en el Inicio y en el Diario, y cinco en el Dashboard (a eso el celular le suma el cuarto de segundo de ida y vuelta por internet, que no cambia). Y un gasto que mandás por WhatsApp aparece en el siguiente click, sin esperar ni recargar dos veces (lo probé con la app abierta). Lo único que no mejora es el primer click después de cargar algo, porque ahí sí tiene que rehacer las cuentas.

**Qué sigue.** El frente 4: que esas cuentas, cuando hay que rehacerlas, salgan más rápido.

---

## 21 de octubre de 2026 (más tarde a la noche) — El Secretario se despierta más rápido

**Qué se hizo.** El servidor se apaga solo cuando nadie lo usa, y al despertarse cargaba herramientas que no siempre hacen falta: la que lee Excel (solo sirve cuando mandás un extracto) y la de tablas de números (solo para el `resumen`). Ahora cada una se carga recién cuando la necesita. Lo mismo con las pantallas de Finanzas: si entrás al Inicio, ya no se preparan.

**Para qué te sirve.** Después de un rato sin usarlo, el primer gasto que mandás por WhatsApp se procesa en un cuarto de segundo en vez de más de uno, y el Inicio abre un 20 % más rápido. El primer `resumen` después de despertarse mejora menos, porque ese sí necesita la herramienta de tablas.

**Lo que no se hizo, a propósito.** Cambiar los gráficos por otros más livianos achicaba bastante lo que baja el navegador, pero decidiste dejar los de ahora.

**Qué sigue.** El frente 3: pedirle menos veces lo mismo a la base de datos.

---

## 21 de octubre de 2026 (noche) — Finanzas responde mucho más rápido a cada click

**Qué se hizo.** Tres arreglos para que la app deje de trabajar en lo que no estás mirando:
- **Solo se arma la pestaña que tenés abierta.** Antes, cada click en Finanzas rehacía las cinco pestañas enteras.
- **El Excel de exportación se arma recién cuando tocás "Descargar".** Antes se armaba completo en cada click, aunque no lo bajaras.
- En el Dashboard, **cambiar las medias móviles o el "Agrupar por" redibuja solo ese gráfico**, no la pantalla entera.

**Para qué te sirve.** El trabajo de la app en cada click de Finanzas bajó unas diez veces: en el Dashboard, de más de un segundo a dos décimas; en Transacciones y Configuración, a unas centésimas (medido con la versión vieja y la nueva lado a lado). En el celular lo vas a notar como unas tres o cuatro veces más rápido, porque el viaje de ida y vuelta por internet sigue sumando un cuarto de segundo por click. Lo único que cambia al usarla: pasar de una pestaña a otra ahora tarda un instante (antes era inmediato, pero todo lo demás era lento), y si dejás un gasto escrito a medias en Transacciones sin guardar y te vas a otra pestaña, se borra. Los filtros del Dashboard (el período, las medias móviles) sí quedan como los dejaste.

**Qué sigue.** Publicar la app cuando quieras. El próximo arreglo es que la primera vez que abrís Finanzas baje menos cosas.

---

## 21 de octubre de 2026 (tarde) — Cuánto tarda la app hoy, medido antes de tocar nada

**Qué se hizo.** Se midió con cronómetro cuánto tarda la app en abrir y en responder a cada click, con datos inventados del mismo tamaño que los tuyos (4 años de gastos) y sin cambiar una línea de la app. Lo más importante que apareció:
- **El Inicio anda rápido**: cada click cuesta menos de una décima de segundo.
- **Finanzas es lenta**: cada click cuesta más de un segundo, porque arma las cinco pestañas enteras aunque mires una sola. Y la pestaña Configuración **arma el Excel completo de exportación en cada click**, aunque no lo descargues: eso solo se lleva tres cuartos del tiempo.
- En un celular con señal mediana, Finanzas tarda casi un minuto en terminar de dibujarse.

**Para qué te sirve.** Es la foto del "antes". Cuando se hagan las mejoras, se vuelve a medir exactamente igual y se ve cuánto se ganó, con números y no a ojo.

**Qué sigue.** Elegir por qué mejora empezar (la más rendidora es dejar de armar lo que no estás mirando).

---

## 21 de octubre de 2026 (más tarde a la noche) — Dos arreglos en los balances

**Qué se hizo.**
- **Si borrás un 📊 a mano en el Calendar** y después volvés a elegir esa empresa, el Secretario lo crea de nuevo. Antes te decía "Ya las tenías" porque se fijaba en su propia anotación y no en tu Calendar. Ahora le pregunta al Calendar. Y *deshacer* borra solo lo que agendó esa vez, nunca algo que ya tenías de antes.
- **Si agendás para hoy una que presenta antes de la apertura** y ya pasaron las 18:30, el resumen te llega igual, unos minutos después, en un mensaje aparte. Antes se perdía, porque el reloj daba el día por terminado a las 18:30.

**Qué sigue.** Publicar la app y pegar en Google el `Balances.gs` nuevo. Nada más.

---

## 21 de octubre de 2026 (noche) — El día del balance, cómo reaccionó el precio

**Qué se hizo.** El día que presenta una de las empresas que tenés en el Calendar, te llega un mensaje aparte, sin IA, con una línea por empresa:

```
📊 Balances del mié 28/10
MSFT (post-cierre): posmercado positiva (+4,1%).
KO (pre-apertura): rueda negativa (−2,3%).
```

- **Las que presentan antes de que abra el mercado** te llegan a partir de las 18:30, con cómo cerró ese día contra el anterior.
- **Las que presentan después del cierre** te llegan a la mañana siguiente, desde las 9:30, con cuánto se movió después del cierre. Se toma solo ese tramo, no lo que se movió a la mañana siguiente.
- **"Neutra"** si se movió menos de 1% para cualquier lado.
- **Si Yahoo no da el precio**, dice "s/d" y por qué. Nunca un número viejo.
- **Tiene su propio reloj:** no depende de que llegue el informe de la mañana de Gemini.

Lo probé con los precios reales del 20/10: Netflix presentó después del cierre y en el posmercado cayó 5,8%.

**Para qué te sirve.** Te enterás de cómo le fue a cada balance que te interesa, sin buscarlo.

**Qué sigue.** Publicar la app y pegar en Google tres archivos del Apps Script, con un paso extra: instalar el reloj nuevo (un clic en el editor). Con eso, los balances de la semana quedan completos.

---

## 21 de octubre de 2026 (más tarde) — Los balances elegidos van a tu Google Calendar

**Qué se hizo.** Cuando contestás la lista (*1 3 7*, tickers o *todas*), el Secretario pone cada empresa en tu Google Calendar como un evento de todo el día: "📊 MSFT balance (post-cierre)". Antes de agendar, mira en Nasdaq si la fecha la anunció la empresa o es una estimación, y si es estimada lo dice en el título. *deshacer* saca del Calendar lo último que agendó.

- **No duplica:** cada evento lleva una etiqueta con la empresa y el día. Si algo se reintenta, o elegís dos veces la misma, no aparece repetido.
- **Si Google no contesta, no anota nada** y te pide que lo mandes de nuevo.
- **Si Nasdaq cambió la fecha** desde el domingo, agenda la nueva y te avisa.
- **Lo que elegiste ayer**, cuando todavía no agendaba, no quedó en el Calendar: elegilo de nuevo.

**Para qué te sirve.** Los balances que te interesan quedan en tu agenda, junto con todo lo demás.

**Qué sigue.** Publicar la app y pegar la versión nueva del código de agenda en Google (con "versión nueva" en la implementación). Después, el último paso: el día del balance te llega cómo reaccionó el precio ("MSFT: posmercado positiva").

---

## 21 de octubre de 2026 — Los balances de la semana: la lista del domingo

**Qué se hizo.** El domingo a la noche el Secretario te va a mandar quiénes presentan balance esa semana. Primero las de tu lista (con las argentinas), después las 15 más grandes del S&P 500, cada una con el día y si presenta antes de que abra el mercado o después de que cierre. Le contestás como a los gastos: los números (*1 3 7*), los tickers (*KO MSFT*), *todas* o *ninguna*. *balances todas* te muestra el resto, y *balances* a secas te arma la semana cuando quieras.

- **Las fechas salen de Nasdaq**, no de una IA: es la misma tabla que se ve en su página.
- **Si una empresa tiene dos tipos de acciones** (Alphabet con GOOGL y GOOG), aparece una sola vez.
- **Si la lista te llega tarde** (el WhatsApp gratis solo deja mandarte algo si le escribiste en las últimas 24 horas), lo de un día que ya pasó no se toma.
- **No pisa nada:** si tenías abierta una propuesta de gastos o del extracto, sigue ahí. Si un mensaje como *1 2* puede ser de las dos, te pregunta en vez de adivinar.

Lo probé con los datos reales de la semana que viene (26 al 30/10): de tu lista salen KO, GOOGL, MSFT, VIST y AMZN.

**Para qué te sirve.** Te enterás el domingo de quién presenta y elegís a cuáles seguir, sin buscar en ninguna página.

**Qué sigue.** Por ahora lo que elegís queda **anotado**. El próximo paso lo pone en tu Google Calendar (📊), sin duplicar, y *deshacer* lo saca. Para que la lista te llegue sola el domingo, hay que publicar la app y pegar en Google dos archivos del Apps Script.

---

## 20 de octubre de 2026 — La conciliación, terminada (falta probarla con tus archivos)

**Qué se hizo.** El Secretario ya sabe hacer todo lo que acordamos para la conciliación:

- **El extracto del banco.** Lo lee entero y lo compara con lo que cargaste: qué coincide, qué falta, qué sobra y qué conviene revisar. Reconoce un gasto aunque el banco lo asiente unos días después, con unos centavos de diferencia o cargado neto de lo que te devolvieron. No duplica nada si le mandás el mismo extracto dos veces.
- **El resumen de la tarjeta.** Lee el PDF y verifica que su propia cuenta cierre. Después reemplaza el pago de la tarjeta por los gastos de verdad, con la fecha del pago. La percepción del 30% va a una línea aparte que no cuenta como gasto. Los gastos en dólares los carga con el dólar del día: el de la caja si compraste ese día, si no el oficial.
- **Tus saldos.** Le decís cuánto tenés en el FIMA y en efectivo. Te dice cuánto esperaba y, si no coincide, propone el ajuste.
- **Las fotos.** Una captura o un comprobante los lee Gemini (gratis). Lo que se carga lo decide el mismo código de siempre, con tu *ok*.
- **"¿Es el mismo?"** Si mandás por WhatsApp algo que ya entró por el banco, te pregunta antes de cargarlo dos veces.

Nada se carga sin tu *ok*, y *deshacer* vuelve atrás lo último entero.

**Cómo sé que anda.** Lo probé con copias de tus archivos reales sin tocar nada tuyo. Los tres ejemplos que me diste dan exacto al centavo, y los 4 pagos de tarjeta de agosto y octubre se desarman sin duplicar nada.

**Qué sigue (lo tuyo, a fin de mes).** Publicarlo y seguir el orden que está en ESTADO. Primero el extracto viejo, después los saldos del 18/10, después los resúmenes. Pasado el 11/11, el extracto nuevo. Y dejar de cargar a mano el "Pago tarjeta", la "Venta divisa" y los gastos con tarjeta.

---

## 19 de octubre de 2026 (noche) — Los números de mercado ya no los inventa Gemini

**Qué pasó.** El informe de hoy estaba mal: el de la mañana traía los números del jueves, el de la tarde los del viernes, y los dos decían que eran de hoy. La tasa a 10 años figuraba en 4% en uno y en 5% en el otro: la verdadera era 5,15%. Gemini busca las cotizaciones en internet, encuentra notas de días anteriores y las da por nuevas. Decirle "no inventes" no alcanzó.

**Qué se hizo.** Los números los saca ahora un programa, directo de las fuentes: Yahoo, el Tesoro de EE.UU., BYMA y los sitios del dólar y de bonos. Es como pasar de preguntarle a alguien "¿a cuánto cerró el dólar?" a leer el cartel de la casa de cambio. Gemini se queda con lo que hace bien: tu agenda, tus tareas y las noticias.

- **El de la mañana** lo sigue escribiendo Gemini, pero el cuadro de cotizaciones lo pone el programa.
- **El cierre de la tarde** lo arma entero el programa y te llega a partir de las 18:30, de lunes a viernes.
- **Si un dato no es de hoy**, lleva la fecha al lado entre corchetes. Por ejemplo, el riesgo país se publica con un día de atraso.
- **Si una fuente no contesta**, dice "s/d". Nunca un número viejo disfrazado de nuevo.

**Un dato que apareció.** Hoy debutó el **MSCI MERVAL**, que reemplaza al S&P Merval y arrancó desde 100.000 puntos (cerró en 98.214,66, −1,79%). Los dos informes de Gemini mostraban el índice viejo del viernes.

**Para la app no cambia nada:** todo vive en el programita de Google que ya reenviaba los briefings.

**Qué sigue (lo tuyo):**
1. Pegar los dos archivos en el Apps Script.
2. Correr la prueba `probarMercado`, que muestra el informe sin mandarlo.
3. Pasarle a Gemini el pedido que está en `docs/PEDIDO-GEMINI.md`. Ese pedido da de baja su cierre y le prohíbe poner cifras en las noticias.

---

## 19 de octubre de 2026 (noche) — El Secretario lee el extracto del banco

**Qué se hizo.** Cuando le mandás el extracto de la caja de ahorro, el Secretario lo lee entero y lo compara con lo que ya cargaste. Te contesta cuántos movimientos coinciden, cuáles faltan (con la categoría que propone, o preguntándote), cuáles conviene que revises (un monto que corrige, una devolución, un gasto que ya estaba en el ajuste inicial) y qué cargaste vos que no aparece en el banco (lo da por efectivo, salvo que digas tarjeta). No carga nada hasta tu *ok*, y *deshacer* vuelve todo atrás.

**Lo más importante.** Cada gasto queda una sola vez: si ya lo habías mandado por WhatsApp, lo reconoce aunque el banco lo haya pasado unos días después o con unos centavos de diferencia. Si mandás el mismo extracto dos veces, no duplica nada. Y si entre dos extractos falta un pedazo, te avisa en vez de seguir.

**Aprende.** La categoría que le decís para un comercio o una persona a la que le transferís, la recuerda para la próxima.

**Qué sigue.** Que lo publiques y le mandes primero el extracto que ya tenés (el que termina el 16/10: solo marca el punto de partida) y después uno bajado hoy. Después: que te pida el FIMA y el efectivo y proponga el ajuste.

---

## 19 de octubre de 2026 (más tarde) — El Secretario ya recibe archivos

**Qué se hizo.** Le podés mandar al Secretario el extracto del banco en Excel, el resumen de la tarjeta en PDF o una foto, y te contesta qué recibió ("Recibí un Excel, 45 KB"). Todavía no los lee: eso es lo que sigue. Reconoce el archivo por lo que tiene adentro, no por el nombre; si le mandás otra cosa, te dice qué tipos entiende.

**Un detalle de cuidado.** El archivo nunca se guarda en ningún lado: se baja a la memoria, se mira y se suelta. No queda una copia en el servidor.

**Qué sigue.** Que lo publiques y le mandes los tres tipos para probar. Después, el paso grande: que lea el extracto de Galicia y te diga qué falta y qué sobra.

---

## 19 de octubre de 2026 — Varios gastos en un solo mensaje

**Qué se hizo.** Ahora le podés mandar al Secretario varios gastos juntos, uno por renglón. No carga nada todavía: te los muestra numerados y espera tu *ok*. Antes de confirmar podés corregir ("2 transportes"), sacar uno ("2 no") o cancelar todo. Con el *ok* los carga todos juntos, o ninguno si algo falla, y *deshacer* los borra a todos de una.

Además, cuando cargás un gasto con una cuenta (como `150000-25000*5`), la app ahora se guarda también lo que pagaste en el momento ($150.000), no solo lo que gastaste de verdad ($25.000). Lo va a necesitar la conciliación para reconocer las devoluciones.

**Para qué te sirve.** Cargar el día entero en un mensaje, y es la base de lo que viene: el extracto del banco y el resumen de la tarjeta van a funcionar igual (te muestro, confirmás, se carga todo junto).

**Qué sigue.** Que lo publiques y lo pruebes desde el celular. Después: que el Secretario pueda recibir archivos.

---

## 18 de octubre de 2026 (noche) — El plan de la conciliación, escrito

**Qué se hizo.** Pasé a limpio lo que acordamos para la Fase D en dos documentos: la decisión (por qué se hace así) y el plan (cómo, en qué orden y cómo se va a ver en WhatsApp). Todavía no se programó nada.

**Para qué te sirve.** Es el contrato antes de construir: le mandás al Secretario el extracto del banco o el resumen de la tarjeta, te dice qué falta, qué sobra y qué no coincide, y no carga nada hasta tu "ok". Si algo sale mal, "deshacer" vuelve todo atrás de una.

**Algo que apareció.** Un gasto que ya habías cargado pero que el banco asienta después del 16/10 quedó metido en el ajuste inicial del 18/10. Cuando aparezca en el extracto, el plan propone descontarlo del ajuste para que no cuente dos veces. Tus $150.000 del 16/10 no tienen ese problema: fueron en efectivo, así que ya cierran.

**Qué sigue.** El 19/10 contestaste las 8 preguntas y aprobaste el plan. Arranca el paso 2: mandar varios gastos en un solo mensaje. Con eso arranco el paso 2: mandar varios gastos en un solo mensaje.

---

## 18 de octubre de 2026 — Ajustes después de verlo publicado

**Qué cambió.** Arriba del Inicio ahora está tu **saldo**, grande y solo en su bloque: es el mismo saldo del Dashboard de Finanzas, lo que tenés hoy en la cuenta. Debajo, los gastos, los ingresos y la cantidad de movimientos del mes. El logo ahora es **un moño de secretario**, y aparece centrado en la pantalla de entrada. Lo miré en la compu y en tamaño celular antes de dártelo.

**Qué sigue.** Publicarlo y seguir con los ajustes que veas.

---

## 17 de octubre de 2026 (más tarde) — Tu semana y tus pendientes, en el Inicio

**Qué se hizo.** El Inicio ahora también te muestra **los eventos de la semana**, agrupados por día y con hoy destacado, y **tus tareas pendientes** de Google, con las vencidas arriba y marcadas. Tildás una y queda hecha en Google Tasks; si Google no la acepta, el tilde vuelve atrás y te dice por qué. Abajo, una línea te cuenta si hay algún briefing esperando a que le escribas al Secretario.

**Un detalle.** La agenda se guarda 5 minutos para que la pantalla no tarde: si recién agendaste algo por WhatsApp, tocá **Actualizar agenda**.

**Qué sigue.** Publicarlo y mirarlo juntos en la compu y en el celular, para pulir lo que haga falta.

---

## 17 de octubre de 2026 (noche) — La app pasa a llamarse Secretario

**Qué se hizo.** La app ahora se llama **Secretario**, con un logo nuevo (un globo de chat con un tilde) y los mismos colores de siempre. Arriba hay dos lugares: **Inicio** y **Finanzas**. Inicio es lo primero que ves al entrar: te saluda, te muestra cómo vas en el mes (ingresos menos gastos, gastos, ingresos y cantidad de movimientos) y tus últimos movimientos. La comparación con el mes anterior es justa: contra los mismos días del mes pasado, no contra el mes entero. Finanzas es lo de siempre, con íconos más prolijos en las pestañas.

**De paso.** Encontré y arreglé un error: el primer día de cada mes, antes de cargar nada, pedirle *resumen* al Secretario hacía fallar la respuesta.

**Qué sigue.** Publicarlo y mirarlo en el navegador. Después, sumar al Inicio los eventos de la semana y las tareas pendientes, con tilde para completarlas.

---

## 17 de octubre de 2026 (tarde) — Etapa B terminada

**Qué quedó funcionando.** El Secretario ya hace todo lo de esta etapa, y lo probaste vos de punta a punta: te trae el briefing de la mañana y el cierre de mercado tal cual los arma Gemini, anota eventos en tu Calendario y tareas en tus Tareas de Google, y te pasa la agenda de la semana cuando se la pedís. Todo por el mismo chat, sin CallMeBot y sin pagar nada.

**Qué sigue.** La etapa C: el tablero nuevo que junte tus finanzas con los eventos de la semana y las tareas pendientes, y el cambio de imagen de la app.

---

## 17 de octubre de 2026 — El Secretario aprende a agendar

**Qué se hizo.** Ya está programado que le puedas escribir `evento: viernes, 15:00, 16:00, Dentista` y lo anote en tu Google Calendar, `tarea: 25/10, Pagar seguro` y lo anote en tus Tareas de Google, o `agenda` y te pase los eventos de la semana y lo que tenés pendiente. Entiende `mañana`, `pasado mañana`, días de la semana, fechas y horas escritas de varias formas, y siempre te confirma con el día de la semana para que veas que entendió bien. Si Google no lo acepta, te lo dice: nunca te confirma algo que no se agendó.

**Qué sigue.** Publicarlo e instalar la segunda parte del programita de Google (la que habla con el Calendario y las Tareas). Son unos pasos en tu Apps Script y dos claves en Fly.

---

## 16 de octubre de 2026 (tarde) — Mudanza hecha

**Qué pasó.** El cierre de mercado de hoy te llegó por el chat del Secretario, tal cual lo armó Gemini. CallMeBot ya no se usa. De paso, el Secretario aprendió a hacer cuentas: podés mandarle `100-50, compras` o `3x2.500, super` y te muestra la cuenta en la confirmación.

**Qué sigue.** Poder agendar eventos y tareas escribiéndole `evento:` o `tarea:`, y pedirle `agenda`.

---

## 16 de octubre de 2026 — Tus briefings se mudan al Secretario

**Qué se hizo.** Tus dos resúmenes diarios, el de la mañana y el cierre de mercado, los sigue armando Gemini y te los manda por mail, como siempre. Lo que cambia es el cartero: en vez de CallMeBot, ahora los va a traer el Secretario. Dejé listo el programita que va en tu Google (reemplaza al de CallMeBot) y la parte de la app que los recibe. Te llegan **tal cual** los arma Gemini: tus finanzas no se mezclan, para eso le pedís *resumen* cuando quieras.

**El detalle de las 24 horas.** WhatsApp solo deja que el bot te escriba gratis si vos le escribiste en las últimas 24 horas. Si un día no le escribiste, el briefing no se pierde ni se paga: queda guardado y te llega apenas le mandes cualquier cosa, con un aviso de que te lo tenía guardado.

**Para qué te sirve.** Todo por el mismo chat, sin depender de CallMeBot.

**Qué sigue.** Publicar la app, cargar una clave nueva en Fly y en tu Google, y recién ahí cambiar el programita de CallMeBot por el nuevo. En ese orden, para no quedarte un día sin briefings.

---

## 15 de octubre de 2026 (noche) — El Secretario ya funciona en tu celular

**Qué se hizo.** Publicamos la app nueva y conectamos WhatsApp. Le escribiste *resumen* y te contestó con los gastos e ingresos de octubre, sacados de tu base real. Le cargaste un gasto, te lo confirmó, y con *deshacer* lo borró. Todo sin pagar nada.

**Lo que costó.** Tres trabas, ya resueltas y anotadas para que no vuelvan: el programa de Fly en tu PC se había roto (y de paso tenía frenado tu backup diario desde el 13); faltaba "enchufar" la app a tu cuenta de WhatsApp Business (Meta tenía enchufada una app de prueba suya); y los números argentinos usan el 9 de una forma rara: va en la lista de Meta, pero no al mandarte la respuesta.

**Para qué te sirve.** Cargar un gasto en el momento, desde WhatsApp, y consultar cómo vas en el mes sin abrir la app.

**Qué sigue.** La etapa B: que el resumen de la mañana te llegue por WhatsApp con tus gastos del mes, y poder agendar eventos y tareas escribiendo *evento:* o *tarea:*.

---

## 15 de octubre de 2026 — Ya existe el "Secretario" que carga gastos por WhatsApp

**Qué se hizo.** Primero probamos con Meta de verdad el plan gratis, y **funciona**: sin cargar ninguna tarjeta, el mensaje de prueba te llegó al WhatsApp. Costó un poco: la primera vez Meta dijo "listo" pero el mensaje nunca llegó, porque tu número estaba anotado sin el 9. En Argentina, los celulares llevan el 9 en WhatsApp; con el 9, llegó. El programa ahora responde siempre a la dirección exacta que manda Meta, así que ese error no se puede repetir sin que avise.

Después armé el Secretario completo. Le mandás por WhatsApp algo como `2500, super` y lo anota en tus gastos, igual que si lo cargaras desde la app. Entiende fechas (`ayer`, `13/10`), ingresos (con un `+` adelante) y montos escritos de muchas formas (`25.000`, `25k`, `$2500,50`). Si escribís mal una categoría, te pregunta *"¿quisiste decir Supermercado?"* y espera tu sí. Si es una categoría nueva, te pregunta si la crea. `resumen` te da los gastos e ingresos del mes, con las mismas cuentas que el tablero. `deshacer` borra lo último que cargaste por WhatsApp.

**Cuidados que tiene.** Solo te hace caso a vos: los mensajes de cualquier otro número se ignoran. Si Meta le manda el mismo mensaje dos veces (pasa cuando la app tarda en despertarse), no lo carga dos veces. Y si un monto se puede leer de dos maneras (`2500.50`: ¿dos mil quinientos con cincuenta, o doscientos cincuenta mil?), te pregunta en vez de adivinar.

**Para qué te sirve.** Anotar un gasto en el momento, desde el celular, sin abrir la app.

**Qué sigue.** Todavía no está publicado. Faltan tres cosas, en este orden: que lo publiques (la app online cambia por dentro y conviene revisar que siga abriendo bien), que crees la llave permanente de Meta y cargues las claves en Fly, y la prueba real: mandarle `2500, prueba` y después `deshacer`.

---

## 14 de octubre de 2026 — La app empieza a convertirse en tu secretario

**Qué se hizo.** Cambiamos el rumbo: además de tus finanzas, la app va a anotar tus eventos y tus tareas, y vas a poder cargar gastos mandando un WhatsApp. Hoy hice dos cosas preparatorias, sin tocar la app que está online:
- **Averigüé si podés usar el WhatsApp oficial de Meta sin ser empresa.** Sí se puede. Tu WhatsApp personal no se toca: el "secretario" tiene su propio número (al principio, uno de prueba que Meta regala) y vos le escribís como a cualquier contacto. Y va a ser **gratis del todo**: Meta solo cobra cuando el bot te escribe "por su cuenta" con un tipo de mensaje especial, y armamos todo para que eso no pueda pasar nunca. No le vamos a cargar ninguna tarjeta a Meta, y el programa directamente no sabe mandar ese tipo de mensaje. El precio de eso es que el bot solo puede escribirte si vos le escribiste en las últimas 24 horas. Para cargar gastos da igual, porque siempre empezás vos. Para el resumen de la mañana: si ayer le escribiste, te llega solo; si no, te llega apenas le mandes cualquier cosa. El paso a paso quedó en `docs/WHATSAPP-CANAL.md`.
- **Reescribí el programita de Google** (el que vive en tu cuenta de Google y hace de puente con el Calendario y las Tareas). Ahora las claves no van escritas en el código, cada pedido tiene que traer una contraseña, si algo falla no te confirma "✅" en falso, los links del briefing se siguen acortando, y además **sabe leer**: te puede pasar los eventos de la semana y las tareas pendientes para mostrarlos en el nuevo tablero.

**Para qué te sirve.** Dejar la base firme antes de construir: sabés qué canal de WhatsApp usar y cuánto cuesta, y el puente con Google ya está listo para cuando lo instalemos.

**Qué sigue.** Ir por etapas: primero cargar gastos por WhatsApp (el plan detallado ya está escrito), después el briefing y la agenda, después el tablero nuevo con el cambio de imagen, y al final el control contra los resúmenes del banco. El programa de Google todavía no está instalado ni probado: eso va en la segunda etapa. Lo que podés hacer vos ya mismo: crear la cuenta de desarrollador de Meta y el número de prueba (unos 20 minutos, sin tarjeta).

---

## 14 de octubre de 2026 — Chau, Inversiones

**Qué se hizo.** Saqué de la app toda la sección de Inversiones: la cartera (tus posiciones, rendimientos, bonos, vencimientos, la comparación contra el mercado) y el lugar reservado para "Mercado en vivo". Ahora la app es solo Finanzas Personales: entrás y estás directo en tus gastos e ingresos, sin la barra para cambiar de sección.

**Lo que NO borré.** Tus movimientos de la cartera siguen guardados en la base de datos, quietos, como cajas en un depósito: nadie las abre, pero están. Y el programa que los mostraba queda en el historial del proyecto, así que si algún día cambiás de idea, se puede volver a armar. Borrar esos datos de verdad es otra decisión, y es tuya: no tiene vuelta atrás.

**Para qué te sirve.** Menos cosas que mantener: la app ya no depende de tres servicios de afuera (cotizaciones, dólar MEP, cronogramas de bonos) que a veces se caían, y las pruebas automáticas pasaron de 909 a 359, todas las que quedan son de lo que sí usás. Todas en verde.

**Qué sigue.** Revisarlo, guardarlo y publicarlo cuando quieras (hasta que lo publiques, la app online sigue mostrando Inversiones). Después, la etapa grande: que los gastos salgan solos de los resúmenes del banco.

---

## 27 de septiembre de 2026 — Tu backup llevaba un mes apagado

**Lo importante primero.** La última copia de tus datos en tu PC era del **26 de agosto**. La tarea que tenía que hacerla todas las mañanas **no existía** en tu computadora, y aunque hubiera existido habría fallado: dependía de que tu sesión de Fly estuviera abierta, y esa sesión vence sola. Es como un portero que necesita que le abras la puerta para salir a trabajar: a las 9 de la mañana no hay nadie para abrirle. Y nada te avisaba.

**Qué hice.** Saqué una copia en el momento: tus 406 transacciones están a salvo y verificadas. Esa misma copia me confirmó que la publicación del 23/9 quedó bien. Y arreglé el backup para que no vuelva a pasar:
- ahora puede usar una **llave propia**, que solo sirve para esta app y dura un año, en vez de tu sesión;
- si algo falla, **te deja un archivo en el Escritorio** que dice qué pasó y qué hacer, y se borra solo cuando vuelve a andar;
- el comando que revisa el estado ahora también te dice si la tarea existe y si la llave está por vencer.

Lo probé haciéndolo fallar a propósito: se da cuenta en 2 segundos y te deja el aviso.

**Lo que te toca a vos** (la llave es una credencial y la tarea queda instalada en tu PC, así que no las hago yo). Son dos comandos, una sola vez, desde la carpeta de la app:
1. `powershell -ExecutionPolicy Bypass -File scripts\guardar_token_fly.ps1` — crea y guarda la llave (yo nunca la veo).
2. `powershell -ExecutionPolicy Bypass -File scripts\programar_backup.ps1` — deja el backup programado todos los días a las 9.

**Tres mejoras chicas más:**
- El "error" que viste en los registros al abrir Transacciones no era un error: era un aviso de la herramienta por una combinación que hacemos a propósito, la que hace que después de cargar un gasto el motivo quede elegido. Lo silencié sin tocar ese comportamiento.
- El login ahora tiene 30 pruebas automáticas, incluida una que asegura que nadie pueda entrar por la cuenta interna sin contraseña. **Encontré algo para decidir:** si escribís "Franco" con mayúscula, que es lo que hace el celular solo, no te deja entrar. Se puede arreglar, pero toca la seguridad del login, así que prefiero que lo decidas vos.
- La comparación "contra el mercado" ya no puede usar sin avisarte un índice sin dividendos (lo que haría que tu cartera pareciera mejor de lo que es). Hoy no pasaba: lo dejé cubierto por si pasa.

**Ningún número tuyo cambió.** Lo comparé antes y después sobre la copia de hoy.

**Qué sigue.** Los dos comandos de arriba. Después, cuando quieras: decidir lo de las mayúsculas del login, o arrancar la etapa grande (que los gastos salgan de los resúmenes del banco).

---

## 22 de septiembre de 2026 — Una revisión a fondo antes de arrancar lo nuevo

Hoy no agregamos nada: revisamos la app entera buscando problemas escondidos, arreglamos los que aparecieron y ordenamos la casa. **Ninguno de tus números cambió**: comparé tu cartera y tus gastos (sobre una copia de la base de producción) antes y después de todos los arreglos, y dieron idénticos, peso por peso.

**Lo más serio que encontramos.** Si alguna vez apretabas el botón para que un pagaré "rinda una tasa", **la pantalla de Cartera se caía entera y ya no volvía**: no había forma de deshacerlo desde la app. Estuvo escondido dos meses porque nunca lo usaste. Ya está arreglado, hay un botón para quitar la tasa y, como decidiste, **el precio que informa el broker manda sobre la tasa**.

**Otro que te habría confundido.** Cuando Docta (la fuente de los cupones de tus bonos) o Yahoo (la de los sectores) no contestaban —porque se caían o porque se te acababan las 15 consultas del día—, la app anotaba el bono como "no existe en la fuente" **para siempre**, y encima te decía que era normal. Es como si el cajero de un banco estuviera en el almuerzo y concluyeras que no tenés cuenta. Ahora distingue "no contestó" (lo vuelve a intentar) de "no lo tiene" (lo anota).

**Tres cosas más que no se veían:**
- Cada vez que la app se reiniciaba —y en Fly eso pasa seguido— volvía a aplicar unos arreglos viejos a tus categorías. Si alguna vez cambiabas "Compra Divisa" de grupo, se te iba a volver a cambiar sola. Ahora esos arreglos corren una sola vez.
- Si en tus CSV había un importe mal escrito (una letra O en vez de un cero, por ejemplo), entraba como un gasto de $0 sin avisar. Ahora te avisa cuál fila fue. Revisé tus CSV reales: no tienen ninguno.
- El comando para reimportar tus CSV desde la consola estaba roto, y nadie se había enterado.

**Para qué te sirve lo demás.** Saqué código que no usaba nadie, sincronicé los documentos que contaban historias distintas (esta vez los revisé todos, para que no se repita lo de la tarea descartada que seguía apareciendo como "próximo paso") y agregué una red nueva: **tests que abren las pantallas de verdad**, como lo harías vos. Hasta ahora los tests revisaban las cuentas pero ninguno abría una pantalla, y por eso los errores los encontrabas vos. Comprobé que el test nuevo habría cazado el problema del pagaré.

**Qué sigue.** Te toca a vos: revisar y subir el cambio (GitHub Desktop) y publicarlo en internet. Después, cuando vos digas, arrancamos la etapa grande que ya aprobaste: que Finanzas Personales se alimente de los resúmenes del banco en vez de tu memoria.

---

## 27 de agosto de 2026 (tercera parte) — Por qué las apps de gastos se abandonan, y qué vamos a hacer distinto

Hoy no tocamos código: tomamos una decisión que cambia hacia dónde va la app.

**Tu pregunta.** Todas las apps de finanzas personales fallan igual: dejás de cargar unos días, después ponerte al día es un garrón, y abandonás.

**Lo que encontramos.** El diagnóstico de siempre es "el usuario se olvida", y por eso todo el mundo propone recordatorios y felicitaciones. Está mal. El problema es que **la app solo es exacta si vos sos disciplinado**, y eso no se sostiene. Hay un número que lo explica: **pasadas 72 horas ya no te acordás, así que cargar los gastos se convierte en copiarlos del resumen del banco.** Y si vas a terminar mirando el resumen igual, el resumen tendría que haber sido la fuente desde el principio.

**Lo mejor: esto ya lo resolviste una vez.** Tu Cartera nunca tuvo este problema, porque la foto del broker es un ancla que no se olvida. Si vos no cargás nada, tu patrimonio sigue siendo correcto. Finanzas Personales no tiene ancla: su verdad es la suma de lo que tipeaste. Vamos a darle la misma ancla.

**Cómo queda.** Tres fuentes que no dependen de tu memoria: los movimientos de la caja de ahorro (donde está todo tu débito), los resúmenes de tus dos tarjetas, y WhatsApp solo para el efectivo. Son **3 descargas por mes** en lugar de unos 90 actos de acordarte. Y lo lindo: hasta el efectivo tiene ancla, porque **las extracciones figuran en tu cuenta** — la app va a saber cuánta plata en efectivo pasó por tus manos aunque no sepa en qué se fue, y te va a decir cuánto le falta en vez de mentirte.

**Lo que de verdad cambia:** con esto, **atrasarte deja de costarte datos**. Si no abrís la app en tres semanas, los archivos siguen ahí, exactos. Hoy atrasarte te cuesta la información para siempre.

**Dos cosas que frené a tiempo.** Vos propusiste borrar la categoría "Pago tarjeta": no se puede, porque hoy es el único rastro de tu consumo con tarjeta en todos los meses cerrados, y borrarla te derrumba el gasto de 2025 y 2026. Y yo había propuesto una fecha de corte fija, que también estaba mal: como el pago de la tarjeta corresponde a compras del mes anterior, el primer mes se habría perdido entero. La regla quedó mejor: **el pago se descuenta solo si el resumen que lo explica fue cargado.** Si te olvidás de cargar un resumen, no perdés la plata, perdés el detalle.

**Qué sigue.** Reescribimos el plan: son 7 pasos, unas dos semanas y media. Empezamos por lo más aburrido y más importante — darle a la app la noción de "cuentas" — con una condición: **ningún número de tu historia se puede mover un peso.** Para el segundo paso voy a necesitar que me pases un export real de los movimientos de tu cuenta.

---

## 27 de agosto de 2026 (segunda parte) — Cuatro cosas chicas, y una que casi te rompe el próximo deploy

Pediste algo más corto que el importador de CSV y terminamos haciendo las cuatro opciones. Te las cuento de la más útil a la más invisible.

### 1. El AE38 ya te muestra cuándo vence

Te acordás que en agosto te avisé que la app te decía el vencimiento de **uno solo** de tus tres bonos vivos. El AE38 se llama *"Bono USD 2038"*, y ese 2038 es parte del nombre, no una fecha de vencimiento — la app hacía bien en no adivinarla.

Resulta que **el dato ya lo tenías**. En agosto conectamos Docta, que baja el calendario de pagos de cada bono y lo guarda. Y la última fecha de ese calendario **es** el vencimiento. Estaban las dos cosas en tu base de datos y no se hablaban entre ellas. Ahora sí.

Le puse una condición que me parece importante: si el calendario del bono y la descripción de tu Excel dicen fechas **distintas**, la app no elige una y tira la otra en silencio. Te muestra las dos y te avisa, porque si difieren es que una está mal y conviene que la mires vos.

### 2. Ahora sabés si le ganaste al mercado

Panel nuevo en Cartera: **"Contra el mercado"**. Elegís S&P 500 o Merval y te dice cuánto tendrías hoy **si hubieras puesto la misma plata, en las mismas fechas, en el índice** en lugar de en tus papeles.

Ojo con por qué está planteado así, porque es la única forma honesta. La cuenta fácil sería "vos hiciste +36%, el S&P hizo +52%, perdiste". Eso es tramposo: vos fuiste metiendo plata de a poco, en 24 momentos distintos a lo largo de casi dos años. El índice, en esa comparación, es como si hubiera puesto todo el primer día. Son dos preguntas distintas. La comparación buena simula **tus** aportes, en **tus** fechas.

Un detalle que suma varios puntos: uso el índice **con dividendos reinvertidos**. Tus dividendos la app ya te los cuenta; si te comparaba contra un S&P sin dividendos te estaba regalando como un punto y medio por año.

### 3. La que casi te rompe el próximo deploy

Esta era la tarea más aburrida de las cuatro —"congelar las versiones de las librerías para que la app se arme siempre igual"— y fue donde apareció el problema.

Cuando fui a mirar qué versiones instalar, me encontré con que **la librería que hace todas las cuentas de tablas (pandas) sacó una versión nueva mayor**, la 3.0, con cambios que rompen cosas. Si yo congelaba "lo último que hay hoy", tu próximo deploy habría sido **la primera vez en la historia que tu app corre con esa versión** — y te ibas a enterar en producción.

Así que congelé la versión anterior, la que tus pruebas vienen usando. Y después lo verifiqué de verdad: armé un entorno limpio con esas versiones exactas y corrí las 679 pruebas encima. Todas pasaron.

Actualizar a pandas 3 en algún momento se puede, pero es una tarea con su propio día: hay que correr todo y mirar que los números de la cartera no se muevan. No algo que pase de casualidad un martes.

### 4. Plomería (no vas a ver nada)

Ordené un enredo interno: había dos partes del código que se necesitaban mutuamente, y por ese enredo los módulos que hacen las cuentas de tus gastos cargaban una librería de encriptación de contraseñas **para leer un número**. Ya no. Dejé pruebas que hacen que el enredo no pueda volver.

---

### 5. Y sobre el final, partimos la pantalla de Cartera

Me diste el OK y lo hice. El archivo de la pantalla de Cartera tenía **1.990 líneas** y era, por lejos, el que más se toca del proyecto: **27 de los 97 commits de la historia** pasaron por ahí. El problema no era que fuera grande, era que para cambiar *una* cosa había que abrirlo entero — y así fue como una vez se coló una función usada sin importar, que reventaba recién al apretar el botón.

Ahora hay **un archivo por panel**: la composición, el benchmark nuevo, los vencimientos, cuándo cobrás, las operaciones cerradas, la plata quieta, los ajustes, la subida de archivos. El archivo principal quedó en 760 líneas y ya no hace de todo: decide quién puede entrar, arma los números de arriba y llama a cada panel en orden.

**Lo importante: no cambié nada de lo que hace.** Fue mudar código de un archivo a otro. Y no te lo digo de palabra — comparé una por una las funciones contra la versión anterior: **23 idénticas, ninguna perdida, ninguna duplicada**. Las dos que difieren son las que había tocado a propósito esta misma tarde.

Se rompieron 5 pruebas y estuvo bien que se rompieran: eran pruebas que iban a buscar funciones *por nombre dentro del archivo viejo*. Las apunté al lugar nuevo.

---

**Cómo quedó todo.** Las pruebas pasaron de 664 a **740**, todas en verde. No se tocó ni la estructura de la base ni tus datos.

**Qué sigue.** Vos: subir esto. Ya no queda nada esperando tu OK — las dos propuestas que venían del 18 de agosto están hechas. Lo próximo grande es el importador de CSV cuando quieras encararlo.

---

## 27 de agosto de 2026 — El cuaderno de "qué sigue" te estaba mandando a hacer algo que ya habías decidido no hacer

**Qué se hizo.** Repasé la app entera para arrancar la jornada y me encontré con algo que conviene contarte tal cual: **el archivo que dice "próximo paso" te apuntaba a una tarea que vos mismo descartaste el 4 de agosto.**

Era la de "voz consistente y celebrar hitos" (que la app te felicite por la transacción número 10, la 100, el primer año). La miraste ese día y dijiste que no valía la pena, que era cosmética y no te resolvía nada. Eso quedó bien anotado en el archivo de ideas… **pero nadie lo borró del archivo de "qué sigue"**. Y como la regla del proyecto es "si dos papeles se contradicen, gana el de qué sigue", la próxima sesión habría arrancado justo por ahí.

Ya está corregido, y con el motivo escrito al lado para que no vuelva a pasar. **El próximo paso real de la fase actual es el importador inteligente de CSV**: subir el resumen de cualquier banco y que la app sola entienda qué columna es qué y te sugiera las categorías. Con una condición que no es negociable: **te muestra una vista previa antes de tocar nada**, porque si se equivoca categorizando no hay forma de que te enteres solo.

**Las otras dos cosas que no cerraban.** El mapa de fases decía que la Cartera seguía "en curso" cuando la cerraste hace un mes, y el archivo de ideas daba por pendientes tres cosas que ya están hechas (la TIR, la duration y el calendario de cobros de tus bonos). Todo sincronizado.

**Una pregunta para vos.** La última vez que hay constancia de que subiste la app a internet fue el **5 de agosto**. Pero el 13 y el 14 se hizo el panel de renta fija (el calendario de cuándo cobrás cada bono). Si nunca lo subiste, ese panel existe en tu computadora y en GitHub, **pero no en la app que abrís desde el celular**. Vale la pena que lo chequees.

**Y una limpieza.** La carpeta `Borrar` tenía **355 archivos basura** acumulados desde principios de agosto — casi 6 MB de restos que deja git cuando trabaja sobre OneDrive. Vaciada. Dejé adentro a propósito el código viejo del scoring y dos copias de respaldo, porque esos los decidís vos.

**Para qué te sirve.** Esto no agrega nada a la app, pero evita que la próxima sesión (conmigo o con quien sea) arranque construyendo algo que ya habías dicho que no.

**Qué sigue.** Vos: subir estos cambios (es todo texto, riesgo cero) y chequear las dos cosas de arriba — el respaldo diario programado y si el panel de bonos llegó a internet. Después arrancamos con el importador de CSV, si te parece bien. Y siguen esperando tu OK las dos propuestas del 18 de agosto: partir la pantalla de Cartera en pedazos más chicos y un arreglo de plomería interna.

---

## 18 de agosto de 2026 — El proyecto ahora tiene mapa (y el archivo de estado dejó de ser una novela)

**Qué se hizo.** Dos cosas de orden, ninguna toca la app que usás:

1. **Le puse un mapa al proyecto.** Un archivo nuevo (`MAPA.md`) que funciona como el índice de un libro: dice qué hay en cada carpeta y, sobre todo, tiene una tabla de "si buscás tal cosa, andá acá" — dólar MEP, backups, el formulario de gastos, lo que sea. Además, cada carpeta tiene ahora una ficha corta con sus trampas conocidas (esas cosas que costaron caro descubrir, como "el orden de importación importa" o "los bonos vienen multiplicados por 100"). El mapa se regenera solo cada vez que se hace un commit.

2. **Adelgacé `ESTADO.md`.** Tenía 285 líneas donde el 80% era historia de fases ya cerradas; cada Claude nuevo tenía que leerse todo eso antes de arrancar. Ahora son 58 líneas con la foto de hoy y el próximo paso. **No se borró nada:** la historia completa está guardada tal cual en `docs/archivo/`.

**Para qué te sirve.** Cada sesión conmigo (o con quien sea) arranca más rápido y más barata: en vez de releer medio proyecto para ubicarse, se lee un índice de dos páginas. Y las lecciones aprendidas ya no viven solo en la memoria de las bitácoras largas — están en la ficha de la carpeta donde muerden.

**Qué sigue.** Vos: commitear y pushear esta sesión (todo es documentación, no hay riesgo). Después seguimos con la Fase 4, y quedan dos propuestas mías esperando tu OK: partir la pantalla de Cartera en pedazos más chicos y un arreglo menor de plomería interna.

## 5 de agosto de 2026 — Vencimientos, y las correcciones que pediste

**Lo nuevo: la app te dice qué se te vence.** Y lo mejor es que **no hubo que cargar nada**: las fechas ya estaban escritas en tu Excel, adentro del nombre de cada bono ("Bono Tesoro Nacional Vto. 30/11/2029"). La app ahora las lee sola.

Ojo con una cosa, para que no te ilusiones de más: de tu renta fija **viva** solo resuelve el AN29. El AE38 y el pagaré no traen fecha en ningún lado y los tenés que poner a mano si los querés. Y para el AE38 la pregunta está mal planteada igual: **ese bono no vence hasta 2038, pero te empieza a devolver plata en julio de 2027**. Lo que te sirve saber no es cuándo termina sino cuándo cobrás — y eso es lo que sigue.

**Investigué de dónde sacar eso** (el calendario de cobros de cada bono, que además destraba la TIR esperada y la duration). Encontré una fuente que sirve: **Docta Capital**. Necesito que crees una cuenta gratuita en `app.docta.com.ar` cuando quieras seguir por ahí. El plan gratis da 15 consultas por día, que parece poquísimo pero alcanza de sobra: el calendario de un bono no cambia, se baja una vez y se guarda.

**Las cinco correcciones que pediste:**

1. **Editar transacciones.** Era peor de lo que pensabas: una transacción con el gasto cargado **en negativo** quedaba **imposible de editar**, ni siquiera para cambiarle la categoría. Arreglado.
2. **Scoring eliminado.** Los sectores de tu cartera ahora los resuelve Yahoo solo, que ya los cubría todos. Tu tablero público de scoring sigue funcionando aparte: nunca fue parte de esta app.
3. **Números con puntos de miles**, en las tablas igual que en las tarjetas de arriba.
4. **"El número que importa"** sacado.
5. **"Cómo está repartida" rehecha.** Los cuadros van ahora **uno debajo del otro y a lo ancho**, con gráficos de barras. Además de que ya no se cortan, es más honesto: son cortes sobre cosas distintas (toda la cartera, tus acciones, tus bonos), y ponerlos al lado daba a entender que se comparaban entre sí. Y para los bonos agregué un corte nuevo: **quién te debe la plata** (el Estado, una provincia o una empresa), que es lo que de verdad define el riesgo de un bono — preguntarle el "sector" a un bono no significa nada.

**Lo que más me importa contarte de todo esto.** Al hacer el cambio de los números **rompí la pantalla Mensual**: quedó con un error que impedía que cargara. Y la batería de pruebas dijo *"532 correctas"* igual, porque tenía la información y la trató como si faltara una librería en vez de como código roto.

Lo encontraste vos, mirando que aparecían **2 pruebas salteadas donde tenían que ser 0**. Esa convención la habíamos escrito hace unos días justamente para eso. Ahora hay una prueba nueva que revisa que **todos** los archivos del proyecto se puedan leer, y falla diciendo el archivo y la línea. La probé al revés: con el error puesto, la caza.

---

## 4 de agosto de 2026 (arreglo) — La app se moría al cargar el ajuste de TXAR

**Qué viste:** cargaste el ajuste y la app se cayó entera con `database is locked`.

**Qué pasaba, con una analogía.** La base de datos es un cuaderno donde solo puede escribir una persona a la vez. Al guardar el ajuste pasaban tres cosas casi simultáneas: se sacaba una copia de seguridad, se escribía el dato, y la app se recargaba sola para mostrarte el resultado. Y **cada vez que la app se recarga volvía a revisar la estructura del cuaderno entero** — algo que solo hace falta una vez, cuando arranca. Las tres cosas quisieron el lápiz al mismo tiempo y la app, en vez de esperar su turno, se murió.

**Cuatro cosas arregladas**, y la tercera es la que me costó encontrar:

1. La revisión de la estructura ahora corre **una sola vez** cuando la app arranca, no en cada click. De paso, cada interacción tuya es más liviana.
2. Cuando el cuaderno está ocupado, ahora se **espera hasta 30 segundos** en vez de fallar.
3. **El punto 2 no alcanzaba solo.** La revisión de estructura pedía el lápiz de una forma en la que la espera *no se aplica*: SQLite se niega a esperar si la operación ya empezó leyendo, porque los dos podrían quedar trabados para siempre. Había que pedir el lápiz **desde el principio**, no a mitad de camino. Un renglón de diferencia.
4. La copia de seguridad ahora se saca **antes** de tomar el lápiz, no con el lápiz en la mano.

**Lo que más me importa:** dejé cinco tests que levantan dos procesos de verdad peleando por la base. Y lo probé al revés — volví a poner el renglón viejo y el test falló, lo saqué y pasó. Este error no vuelve sin que nos enteremos.

**Para qué te sirve:** más allá de que ahora podés cargar el ajuste, la app dejó de tener un punto donde dos operaciones normales podían matarla. Iba a volver a pasar en cualquier momento.

---

## 4 de agosto de 2026 — Los papeles que el broker "no te contó"

**El problema, en criollo:**
La app te avisaba de cinco operaciones raras. Tres decían lo mismo: *"vendiste 18 unidades pero solo tengo 9 registradas"*. Cuando eso pasa, la app cierra las unidades que le sobran **sin costo**, o sea como si te las hubieran regalado — y entonces el rendimiento sale disparatado.

**Por qué faltaban unidades.** Tres motivos distintos, todos legítimos:

- **BYMA** hizo un *split*: te dieron el doble de papeles y cada uno pasó a valer la mitad. No pusiste plata, pero ahora tenés 18 donde tenías 9. **El broker no informa eso como movimiento**, así que la app no se enteró.
- **TXAR**: esas 300 las tenías desde antes de que arrancara tu historial. Nunca hubo una compra que registrar.
- **GGALX**: eran cupones que te dieron gratis por tener acciones de Galicia. Los vendiste por $1.494 y esa plata es ganancia entera, pero la app no tenía de dónde sacar las unidades.

**Lo que se construyó:** un panel nuevo, **"Ajustar unidades que el broker no informa"**, donde cargás estos cuatro casos —split, papel que ya tenías, canje o cupón, y cambio de ratio de CEDEAR— y la app rehace las cuentas. Los ajustes viven aparte de los movimientos del broker, así que si algún día borrás todo y reimportás el Excel, **no se pierden**.

**El detalle que casi rompe todo (y es el que más me importa contarte).** Cuando cargás un papel que ya tenías, hay que decirle cuánto te costó. Pero esa plata **nunca apareció como depósito en tu cuenta**, porque entró antes de que empezara el registro. Si solo cargaba el costo, la app iba a contar los $186.751 que cobraste por las TXAR como **ganancia pura** — plata inventada.

La solución: cada vez que declarás el costo de algo que ya tenías, la app registra automáticamente ese mismo monto como capital que aportaste. Lo verifiqué con tus números reales y cierra al centavo: la ganancia total baja exactamente $233.439, que es exactamente el capital que se agregó. Un split no genera nada de esto, porque ahí no entró plata.

**Sobre TXAR y el "más o menos".** No te acordabas del precio de compra, pero sí de que la vendiste alrededor de **−20%**. Con eso la app despeja el costo hacia atrás: $233.439. Ahora bien, **un número recordado no es lo mismo que uno del resumen del broker**, y en seis meses no hay forma de distinguirlos si no se anota. Así que los ajustes se guardan con una marca de *aproximado* y la app te los muestra señalados. Si algún día conseguís el dato real, lo reemplazás.

**Otra cosa que salió de acá.** Mientras armaba el panel me olvidé de importar una función y el botón "Agregar ajuste" habría reventado en tu cara — el mismo tipo de error que el de "Agregar gasto" de la semana pasada. Así que dejé un test que **lee todos los módulos del proyecto y verifica que no usen nada que no exista**. Lo probé al revés: puse el error a propósito y el test lo cazó por nombre. Ese error ya no llega a producción.

**Para qué te sirve:** las tres operaciones ahora tienen resultado de verdad —BYMA empata en −$7,92, TXAR pierde $46.688, GGALX gana $1.494— y tu ganancia total deja de estar inflada en $233.439.

**Qué sigue:** cargar el ajuste de **GGALX**, que quedó pendiente.

> ⚠️ **Corrección (mismo día).** Acá decía que faltaba el costo real de las 100 acciones de GGAL y que eso inflaba una venta en ~$500.000. **Era un error mío, no un problema tuyo.** Esa fila está anotada **en dólares** (US$449 por 100 acciones, o sea US$4,49 cada una — que es el precio correcto que tenía GGAL en diciembre de 2024). Yo la verifiqué con una herramienta que **no conoce el tipo de cambio** de cada fecha, así que leyó "449" como si fueran 449 pesos en vez de 449 dólares. Tu app siempre lo tuvo bien: esa venta da **+$339.257**, no lo que yo dije. No tenés que buscar ningún dato.

---

## 4 de agosto de 2026 (arreglo) — El botón "Agregar gasto" rompía la app

**Qué pasó (en criollo):**
Tocaste **💸 Agregar gasto** desde el celular y la app se cayó entera con un error rojo. No era un mensaje amable: era la app muriéndose.

**Por qué:** el formulario tiene dos modos. El **rápido** (solo importe y motivo, el que usás del teléfono) y el **detallado**, con fecha, tipo y — si estás en el espacio familiar — el "Firmar como". Los dos modos terminan guardando por el mismo camino, pero el dato de *quién firma* solo se creaba en el modo detallado. Al guardar desde el rápido, la app buscaba algo que nunca había existido y explotaba.

Nunca se había notado porque el error solo aparece **al enviar** el formulario, no al abrirlo, y desde la computadora solés usar el modo detallado.

**Cómo quedó:** en modo rápido ya no se pregunta quién firma — esa es justamente la gracia del modo — y se asume que sos vos, el miembro activo del espacio. Si no estás en un espacio familiar, no cambia nada.

**Lo que me parece más valioso:** el test que dejé no revisa ese dato puntual. Revisa **la forma del error**: lee el código y verifica que ninguna variable que use el guardado esté definida en un solo modo. Si mañana agregamos un campo nuevo al formulario detallado y nos olvidamos del rápido, salta antes de llegar a tu celular. Lo probé al revés: volví a poner el bug a propósito y el test falló; lo saqué y pasó.

**Para qué te sirve:**
Que puedas cargar un gasto desde el celular sin que se caiga. Y que este tipo de error —el más tonto y el más molesto— tenga red.

**Qué sigue:**
Desplegar. Este arreglo va en el mismo lote que todo lo demás.


---

## 4 de agosto de 2026 — Un robot que revisa tu código cada vez que subís algo

**Qué se hizo (en criollo):**
Hasta hoy tus 352 pruebas corrían **solo si vos escribías el comando**. Ahora corren solas: cada vez que subas código a GitHub, un robot arranca una computadora limpia, instala todo desde cero y las ejecuta. Si algo se rompió, te avisa ahí mismo con una cruz roja.

Lo de **"computadora limpia"** es lo importante. Hoy pasó justo eso: tu Python local se había quedado sin las librerías del proyecto y las pruebas ni siquiera arrancaban. Nadie se había enterado. Y al revés también sirve: si algo funciona en tu PC porque tenés algo instalado a mano, en la máquina del robot va a fallar — que es exactamente cuando querés enterarte.

**Y de yapa, un segundo guardián.** Revisa que no se te haya colado ningún archivo con tus datos (Excel, base de datos, CSV, contraseñas) en el repositorio. Ya tenías un candado para eso, pero vive en tu máquina y se puede saltear con un comando. Este no: corre en GitHub y no hay forma de puentearlo.

**Para qué te sirve:**
Para no ser vos el único control de calidad. Y porque el repositorio es privado pero tiene tus finanzas adentro: que algo revise siempre que no se filtre nada vale más que el minuto que tarda.

**Qué sigue:**
La **voz consistente**: que la app te hable siempre igual y te celebre los hitos (la transacción número 10, la 100, el primer año). Un día de trabajo, riesgo cero.


---

## 30 de julio de 2026 (Fase 4) — Tus datos ahora tienen una copia de verdad

**Qué se hizo (en criollo):**
Antes de tocar ninguna mejora, fui a mirar cómo estaban los respaldos. No estaban bien.

- Las copias automáticas de tu base **viven en el mismo disco que la base**. Si ese disco se pierde, se pierden las dos juntas.
- **Importar la cartera no generaba ninguna copia.** Cargabas 585 movimientos y no quedaba punto de retorno.
- El script que bajaba la base a tu PC existía en la app vieja, pero **nunca se copió a la superapp**.
- El manual de operación eran cinco líneas que decían "placeholder".
- **Nunca probaste un restore.** Estaba en tu propia lista desde julio, sin tildar.

Lo importante: tu **cartera se puede reconstruir** del Excel si pasa algo. Tus **gastos personales no**. Esos 230 y pico de registros no existen en ningún otro lado.

**Qué hay ahora:**

| | |
|---|---|
| `backup_remoto.ps1` | Baja la base a tu PC y **la verifica**: si viene vacía o rota, falla y te avisa |
| `restaurar_backup.ps1` | El que faltaba. Por defecto hace un **simulacro** y no toca nada |
| Copias en la cartera | Importar, corregir un movimiento o subir una tenencia ahora deja punto de retorno |
| `RUNBOOK.md` | El manual de verdad: qué se pierde, cómo volver, y qué hacer si la app no responde |
| Ensayo automático | El ciclo completo (copiar → perder → volver) corre con los tests |

**Dos detalles que importan más de lo que parecen:** el script de restore **primero guarda lo que hay en producción** antes de pisarlo — si el restore sale mal, podés volver. Y borra dos archivos auxiliares que SQLite usa para las escrituras recientes: si no se borran, la base restaurada se mezcla con la vieja y queda corrupta. Eso es exactamente el tipo de detalle que uno descubre el peor día.

**Para qué te sirve:**
Para que un problema de disco, un borrado sin querer o un import equivocado sean un mal rato de veinte minutos y no la pérdida de dos años de datos.

**Qué sigue — dos cosas que tenés que hacer vos**, porque no las puedo hacer desde acá:

1. **Ensayar el restore una vez.** Corré el backup, después el restore en modo simulacro, y comprobá que los números coinciden con lo que ves en la app. No toca producción.
2. **Programar el backup diario** en el Programador de tareas de Windows. Los pasos están en el RUNBOOK.


---

## 30 de julio de 2026 — La app ya reconoce sola el sector de cada empresa

**Qué se hizo (en criollo):**
Tenías razón en las tres: TGNO4 faltaba, los ETF merecían su propia categoría, y la app tenía que poder averiguar los sectores sola en vez de depender de una lista.

Ahora los busca sola en Yahoo. **Cobertura: 18 de 18 papeles. Cero "Sin dato".**

Los ETF quedaron como pediste: **ETF · Oro**, **ETF · Uranio**, **ETF · Cobre**, **ETF · S&P 500**. La app los reconoce sola (Yahoo los marca como ETF y les deja el sector vacío, justamente porque un ETF es una canasta) y les arma la etiqueta con el subyacente.

**Cómo te queda la renta variable:**

| Sector | peso |
|---|---:|
| ETF · S&P 500 | 22,1% |
| Technology | 21,5% |
| Energy | 12,3% |
| Financial Services | 11,3% |
| Consumer Cyclical | 10,7% |
| Communication Services | 9,3% |
| ETF · Uranio, Oro y Cobre | 7,5% |
| Healthcare, Utilities e Industrials | 5,3% |

**Sobre TGNO4:** Yahoo lo clasifica como **Energy · Oil & Gas Midstream**, no Utilities. Las dos son defendibles — el estándar internacional GICS mete el transporte de gas dentro de Energía, aunque en Argentina TGN sea una utility regulada. Elegiste que mande Yahoo, así tu cartera queda comparable contra cualquier referencia. Igual dejé un panel para fijarle el sector a mano a cualquier papel: **tu valor gana siempre**.

**Y algo que apareció al sumar el nivel de industria:** tu 21,5% de "Technology" es en realidad **16% en semiconductores** (NVIDIA, TSMC y ASML juntos). El corte por sector lo escondía; el de industria lo muestra.

**Para qué te sirve:**
Para ver concentraciones que antes no se veían. Un 16% en un solo tipo de negocio es una apuesta, no una diversificación — y ahora la ves antes de la próxima compra.

**Qué sigue:**
Desplegar todo esto junto y usarlo unos días.


---

## 30 de julio de 2026 (cierre) — Cómo está repartida tu plata, y fin de la Fase 3b

**Qué se hizo (en criollo):**
La última pieza: una sección que te dice **dónde está parada tu plata**.

| | peso | qué es |
|---|---:|---|
| Renta fija | **60,1%** | el AE38, el AN29 y el pagaré |
| Renta variable | **38,3%** | tus 18 acciones y CEDEARs |
| Cripto | 1,3% | el bitcoin |
| Efectivo | 0,3% | lo que tenés en la cuenta |

Ahí hay una foto que quizás no tenías clara: **seis de cada diez pesos tuyos están en renta fija**, y de eso, más de la mitad es un solo pagaré.

Y dentro de tu renta variable, por sector: **Tecnología 21,5%**, Bancos 11,3%, Consumo 10,7%, Comunicaciones 9,3%, Energía 7,6%, y más chico Salud, Servicios públicos e Industria. Un **34,3%** queda como "Sin dato": son TGNO4 y tus cuatro ETFs (SPY, URA, GLD, COPX). A un ETF no le puedo poner un sector sin mentirte — el SPY es el mercado entero y el GLD es oro.

**Dos cosas que estaban mal en el primer intento y arreglé mirando tus números:**

La primera: **tu pagaré, que es el 34% de todo, aparecía como "Sin dato"**. Como nunca estuvo en la hoja Config de tu Excel, la app no sabía qué era. Ahora lo reconoce por el código (`#`) y lo cuenta como renta fija, que es lo que es.

La segunda: el cuadro por sector daba un "Sin dato" del **75%** y no servía para nada, porque metía adentro los bonos, el pagaré, el bitcoin y el efectivo. A esos no les *falta* el sector: **no tienen**. Ahora el cuadro mira solo tu renta variable, y ahí la cobertura real es del **66%**.

**Para qué te sirve:**
Para ver de un vistazo si estás donde querés estar. Si te parece mucho 60% en renta fija, o mucho 21% en tecnología, ahora lo ves antes de decidir la próxima compra.

**Con esto se cierra la Fase 3b.** La cartera ahora te dice: cuánto tenés, cuánto ganaste, en cuánto tiempo, **en qué acertaste operación por operación**, cuánto te rindió la plata quieta, y **dónde está parada**.

**Qué sigue:**
Desplegar esto y usarlo unos días. Después arranca la Fase 4, con las Finanzas Personales.


---

## 30 de julio de 2026 — Cuánto te rindió la plata quieta

**Qué se hizo (en criollo):**
Hasta ahora la app te mostraba cómo venían tus acciones y bonos, pero no decía nada de la plata que tenés parada. Y vos la hacés trabajar: colocaste **101 cauciones** desde diciembre de 2024, casi una por día hábil.

Ahora hay una sección nueva, **"La plata quieta"**, con tres números:

| | |
|---|---:|
| Interés de cauciones | **$33.365** — al **25,6% anual** |
| Dividendos cobrados (netos) | **$83.896** |
| Cuenta remunerada | **$3.301** |
| **Total** | **$120.562** |

**Importante: esto no es plata nueva.** Ya estaba adentro de tu patrimonio — el interés de las cauciones engordó tu efectivo y los dividendos ya contaban en cada papel. Lo que cambia es que ahora **sabés de dónde viene**.

**Sobre la tasa del 25,6%:** es la tasa de verdad, ponderada por cuánta plata pusiste y por cuántos días. No es el promedio de las 101 tasas, que sería tramposo: una caución de $20.000 por un día no puede pesar lo mismo que una de $2,7 millones por cinco. Por año te fue así: **24,5% en 2024, 29,3% en 2025 y 21,4% en 2026** — las tasas bajaron.

**Un detalle lindo:** las tasas más altas de toda tu serie, algunas arriba del 100% anual, son todas de **octubre de 2025** — el mes de las elecciones. El apretón de plata pre-electoral quedó grabado en tus propios movimientos sin que nadie lo anotara.

**Y algo que no se veía:** de tus dividendos te retuvieron **$5.190**. La retención cambia mucho según el papel: a GGAL le sacaron el **10,9%**, a TGNO4 y BMA el **7,1%**, y a los CEDEARs que pagan en dólares, **nada**.

**Para qué te sirve:**
Para saber si te conviene tener plata en caución o moverla a otra cosa: ahora tenés la tasa real para comparar contra un plazo fijo o una letra. Y para ver cuánto te comen las retenciones.

**Qué sigue:**
El último punto de esta fase: ver la cartera **por sector y por tipo de renta** (cuánto tenés en renta fija, cuánto en variable, cuánto en dólares).


---

## 30 de julio de 2026 (arreglo) — El ASML quedó limpio, y ahora podés corregir errores del broker

**Qué se hizo (en criollo):**
Tenías razón: el broker le sacó dos ceros. Las compraste a **$6.010** y el archivo decía **$60,10**. Ya está corregido en los dos lados — en la app y en tu Excel (con respaldo, por las dudas: *"Inversiones - respaldo pre-fix-ASML 2026-07-30.xlsx"*).

Con el precio real, esa venta del 21 de enero pasa de un imposible +22.754% a **+$69.803, o sea +128,5% en pesos y +80,2% en dólares, en 250 días**. Es, de verdad, **la mejor operación de tu cartera**.

**Y quedó una herramienta para la próxima.** En la pestaña Cartera hay ahora un panel para **corregir un movimiento mal informado por el broker**: buscás el ticker, elegís la operación y le arreglás el monto y el precio. Lo importante es que la app le recalcula la "huella" al movimiento, así que cuando después arregles la fila en tu Excel y vuelvas a importar, la app la reconoce en vez de cargarla dos veces. Sin eso, arreglar solo el Excel te dejaba **18 ASML donde tenés 9**.

**De paso revisé todos tus movimientos** buscando el mismo tipo de error: comparé cada precio contra lo normal de ese papel. Saltaron 12 filas y 11 son perfectamente correctas (son las compras en dólares, donde el precio está en dólares y por eso parece 1.000 veces más chico).

**Queda una para que preguntes vos:** el **TTM26** del 4 de febrero. Figura que compraste 17.395 láminas por **$17,78** — y ese mismo día compraste otras a $1,458 cada una. Si el precio bueno fuera ~$1,40, ese bono habría rendido **+9,1% en vez de +13,3%**. No lo toqué porque el +13,3% es el número que vos verificaste a mano en julio. Preguntale al broker qué es esa fila.

**Para qué te sirve:**
Que un error de carga del broker no te deforme los números sin que te enteres — y que cuando aparezca, lo puedas arreglar vos en dos clics sin romper nada.

**Qué sigue:**
El punto 3 de la fase: cauciones y dividendos como rendimiento propio.


---

## 30 de julio de 2026 (Fase 3b, paso 2) — Ya podés ver cómo salió cada venta, una por una

**Qué se hizo (en criollo):**
La línea de tiempo que armé antes ahora está enchufada a la app, y apareció una sección nueva: **Operaciones cerradas**. Es una fila por cada venta que hiciste, con lo que realmente te había costado ese papel **ese día**, a qué precio lo vendiste, cuánto ganaste o perdiste en pesos y en dólares, y **cuántos días** lo tuviste.

De tus 45 ventas, **38 fueron ganadoras**. La mejor: el **AE38, +97,7% en 578 días**. La peor: **AGRO, −31,8% en 130 días**.

**Encontré un movimiento tuyo que está mal.** El ASML de la venta del 21/1/2026 daba **+22.754%**, que obviamente no existe. Fui a la fila: tu broker anotó la compra del 16/5/2025 como **9 unidades a $60,10** — cuando las vendiste a $13.840. Ese precio de $60 no puede ser real. Lo importante es que ese dato **ya te estaba ensuciando la app de hoy**: hace que ASML figure con un costo promedio de $11.677 cuando las 15 unidades que tenés te costaron **$18.647**. **Convendría que le preguntes a inviu qué es esa fila.** Mientras tanto, la app ahora la marca como "revisar" en vez de mostrarla como si fuera el mejor trade de tu vida.

**Qué cambia en los números:**

| | Antes | Ahora |
|---|---:|---:|
| Valor de la cartera | $23.900.213 | **igual** |
| Lo que te costó lo que tenés | $21.070.343 | $20.640.875 |
| Ganancia todavía no realizada | $2.829.869 | **$3.259.338** |
| Ganancia ya realizada en ventas | $6.063.678 | $5.630.023 |
| Rendimiento sobre el costo | 13,4% | **15,8%** |

**Tu patrimonio, tu capital aportado, tu resultado total y tu tasa anual (TIR) no se mueven ni un peso.** Eso se calcula comparando lo que tenés hoy contra lo que pusiste, sin sumar operación por operación, así que nada de esto lo toca. Lo que mejora es la foto de **dónde** viene cada peso.

**Para qué te sirve:**
Para saber en qué acertaste y en qué no, y en cuánto tiempo. Un +30% en tres meses y un +30% en tres años no son lo mismo, y hasta ahora la app no te dejaba distinguirlos.

**Qué sigue:**
El punto 3 de esta fase: **cauciones y dividendos como rendimiento propio**. Tenés 101 cauciones hechas (unos $33.365 de interés) y $53.701 de dividendos cobrados, de los cuales te retuvieron $5.191 — hoy nada de eso se muestra por separado.


---

## 30 de julio de 2026 (Fase 3b) — Ahora la app va a mirar el orden en que pasaron las cosas

**Qué se hizo (en criollo):**
Arrancamos la Fase 3b y encontré algo que explica los cuatro pendientes de una sola vez: **la app hoy suma todo junto sin fijarse en qué orden ocurrió**. Junta todas tus compras de un papel, saca un promedio, y con ese promedio mide las ventas — incluso las ventas que hiciste **antes** de comprarlo de nuevo.

El caso más chico y más fácil de ver es **TGNO4**. Compraste 30 en septiembre a $3.132 y las vendiste en octubre a $3.183: ganaste $1.540. Pero en diciembre volviste a comprar, esta vez a $4.870. Esa compra de diciembre le sube el promedio a toda la historia, y la app termina diciéndote que en aquella venta de octubre **perdiste $37.700**. No es cierto: esa plata la ganaste.

Y el más grande es el **SPY**, que es el mismo problema pero al revés y por otro motivo. Acordate del ajuste de ratio: el broker te dio 70 unidades más sin cobrarte nada, y eso quedó anotado con fecha **23 de julio de 2026**. Pero vos habías vendido 35 SPY el **20 de abril**, tres meses antes. Como la app promedia todo junto, esas 70 unidades gratis de julio le abaratan el costo a una venta de abril que ya había pasado, y te informa una ganancia de **$1.122.268** cuando lo que realmente ganaste ese día fueron **$433.757** (que igual es un +31,5% en 143 días, un muy buen trade). Algo que pasó después no puede cambiar lo que ganaste antes.

Construí entonces la **línea de tiempo**: un motor que recorre tus movimientos en orden de fecha y va llevando la cuenta del costo real que tenías en cada momento. Cada venta queda registrada como una operación propia, con su fecha, su costo verdadero, su resultado y cuántos días tuviste el papel.

**Cuánto cambia:** en pesos, el resultado de tus ventas pasa de $3.297.014 a $3.145.965. Nueve papeles cambian; el resto queda igual. **Tu patrimonio, tu rendimiento total y tu tasa anual no se mueven ni un peso** — eso se calcula por otro camino que ya era correcto.

*(Estos números salieron de correr el motor sobre tu Excel, que no tiene el dólar de cada día congelado; contra la base de la app los montos exactos se van a mover un poco. Lo que no cambia es el mecanismo ni para qué lado va cada corrección.)*

**De paso, dos cosas sobre el AE38:**
Me dijiste que ya había amortizado el 9/7/2026, y fui a mirar tus movimientos: lo que cobraste ese día fue **solo el cupón** (US$89,65), a la misma tasa por lámina que venías cobrando desde enero de 2025. Si hubiera amortizado, habrías cobrado dos cosas y el cupón habría sido más chico. **La primera amortización del AE38 es el 9 de julio de 2027**, en 22 cuotas semestrales. El AN29 devuelve todo el capital junto al final, en 2029. O sea: tenés casi un año antes de que esto importe de verdad.
En cambio, tu dato de que **la amortización va por precio y nunca por cantidad de láminas** sí es la clave del diseño, y quedó escrito en el código y protegido con un test.

**Para qué te sirve:**
Vas a poder ver, operación por operación, cuánto ganaste o perdiste de verdad en cada venta y en cuántos días — en vez de un número global que mezcla todo. Y es la base sobre la que se apoyan los otros tres pendientes de esta fase.

**Qué sigue:**
Enchufar este motor a la pantalla de Cartera (hoy está construido y probado, pero todavía no cambia nada de lo que ves). Antes te muestro la tabla de los 8 papeles que cambian, para que lo confirmes.


---

## 30 de julio de 2026 (arreglo) — La tabla mostraba posiciones que no existen

**Qué pasó (en criollo):**
Me mostraste la pantalla y tenías razón: mostraba **37 posiciones cuando deberían ser 22**, con tickers raros (`SPYD`, `GOGLD`, `NVDAD`) y cantidades **negativas**. Eran **dos errores míos**, no tuyos.

**El primero.** En tu primera importación se colgó el archivo equivocado, así que los movimientos entraron **sin el mapa de instrumentos**. Sin ese mapa, la app no sabe que `SPYD` es la versión en dólares de `SPY`, y las anotó como dos cosas distintas. Lo peor: cuando volviste a importar con el Excel correcto, la app **salteó esas filas** (porque ya existían, para no duplicar) y el error quedó grabado. Ahora, al cargar el Excel, la app **repara lo que ya estaba mal**: en tus datos corrigió 65 filas.

**El segundo.** Las letras vencidas y GGALX aparecían como "abiertas" porque la app no estaba leyendo la marca de "vencido" de tu Excel. Una línea faltante.

**Cómo queda:**

| | Antes | Ahora |
|---|---|---|
| Posiciones | 37 | **22** |
| Sin precio | 9 | **0** |
| Patrimonio | US$14.794 | **US$15.742** |
| Resultado | +28,3% | **+36,5%** |
| Tasa anual | 19,2% | **24,4%** |

**Para que se aplique:** hay que hacer un deploy nuevo. Después entrás, importás los tres archivos otra vez (con `Inversiones.xlsx`, no el "Cartera - Resumen") y se repara solo.

**Lo que aprendí:** guardar un dato *calculado* (a qué activo pertenece cada movimiento) es riesgoso si la importación puede correr sin toda la información. Quedó anotado, y ahora hay una reparación automática.

---

## 30 de julio de 2026 — Arrastrás los tres archivos y listo

**Qué se hizo (en criollo):**
Me pediste no tener que cargar cuatro cosas a mano. No puedo hacerlo yo por vos —la base de datos de la app vive en el servidor, al que no llego desde acá, y tus archivos no pueden guardarse en el repositorio del proyecto— pero **sí pude convertir los cuatro pasos en uno**.

Ahora hay **un solo lugar donde arrastrás los tres archivos juntos** (tu Excel, los movimientos y la tenencia) y apretás "Importar todo". La app **reconoce cada archivo por su contenido**, no por el nombre, y los procesa **en el orden correcto**.

Ese último detalle es el que importa: el orden **tiene** que ser tu Excel primero (es el único que trae tus tenencias iniciales). Si se hace al revés, tu capital aportado aparece como US$4.941 en vez de US$11.534. Ahora eso lo decide la app, así que no te podés equivocar. Lo probé subiendo los archivos en orden salteado a propósito y salió bien.

La cantidad de Bitcoin queda **precargada** con tu número, así solo confirmás.

**Y encontré un problema que habría aparecido recién en el servidor:** el campo para cargar el mapa de instrumentos pedía una **ruta de tu computadora**. En el servidor esa carpeta no existe, así que esa función no habría funcionado online. Ya es un uploader como los demás.

**Cuando entres a la app después del deploy:** Inversiones → Cartera → arrastrás los tres archivos → "Importar todo". Eso es todo.

---

## 30 de julio de 2026 — Ya podés bajarte la cartera en Excel

**Qué se hizo (en criollo):**
Botón **"Descargar Excel"** en la pantalla de Cartera. Te baja una planilla con el mismo estilo que la tuya (los encabezados azules de siempre), pero mejorada:

- **Arriba, el resumen:** cuánto tenés, cuánto pusiste, cuánto ganaste y la tasa anual — en pesos y en dólares, con verde o rojo según corresponda.
- **La tabla agrupada por tipo** (Acciones, Bonos, Cedears, Cripto, Pagarés y Efectivo), cada grupo con su subtotal, su peso en la cartera y su rendimiento.
- **Una barrita** en la columna "% cartera" para ver de un vistazo qué pesa más. (Hoy: los pagarés 34%, los Cedears 34%, los bonos 26%.)
- **Los números formateados** como corresponde: tu planilla actual los muestra crudos porque están todos en formato "General".
- Al pie, una nota que explica cómo se calculó cada cosa.

**Dos detalles que te van a gustar:**
1. **La planilla queda viva.** Los totales y rendimientos son fórmulas de Excel, no números pegados. El **dólar MEP está en una celda amarilla**: lo cambiás y toda la planilla se recalcula sola.
2. **El total cierra con el patrimonio.** Sumé el efectivo como dos filas más (pesos y dólares en cuenta), así el TOTAL da exactamente lo mismo que el resumen de arriba — sin eso, la suma daba menos y parecía un error.

Te dejé una copia generada con tus datos de hoy en la carpeta Cartera personal para que la veas.

---

## 30 de julio de 2026 (cierre) — La cartera pasó el examen final contra tu Excel

**Qué se hizo (en criollo):**
Cerramos la última pieza: la prueba que compara **los costos en dólares** de la app contra tu planilla, usando el mismo criterio que usás vos (un solo dólar MEP para todo). Resultado: **coinciden los 49 activos comparables**.

Con eso la app quedó examinada por los dos lados: **cuántas unidades** tenés de cada cosa y **cuánto te costó cada una**. Los dos coinciden con tu Excel.

**Un detalle que me gusta de cómo quedó:** hay tres activos (AE38, GGAL y el Bitcoin) donde la app **a propósito no coincide** con tu planilla — son las tenencias iniciales que el Excel cuenta en pesos cuando en realidad son dólares. En vez de esconder esa diferencia, dejé una prueba que la vigila: si algún día corregís el Excel, esa prueba falla y avisa. Así nadie se olvida de por qué difieren.

**Con esto la etapa está terminada.** La cartera: lee los dos archivos de tu broker, entiende tu Bitcoin de Binance, valúa con precios de mercado, congela el dólar de cada operación, calcula cuánto rendiste en pesos y en dólares con su tasa anual, y se autoexamina contra tu planilla.

**Qué sigue:**
Subirla al servidor para que la uses desde el celular. Y después, las mejoras finas: resultado de cada operación cerrada, rendimiento de las cauciones, y análisis por sector.

---

## 30 de julio de 2026 — Se consolidó la semana y el pagaré ya rinde lo que rinde

**Qué se hizo (en criollo):**
Subiste los movimientos y la tenencia nuevos, y la app los consolidó sola: de los 586 movimientos del archivo, **reconoció que 580 ya los tenía y sumó solo los 6 nuevos** (tu ingreso de $300.000, las compras de NVDA y GOOGL, y una caución). Eso es exactamente lo que tenía que pasar: podés subir el archivo completo siempre, sin miedo a duplicar.

**Lo del pagaré, que era importante.** Tu pagaré es el 35% de la cartera y estaba mal medido por dos motivos:

1. **No tenía costo.** El broker registra su compra con un formato distinto al resto ("Compra cheque", sin cantidad), así que la app no lo asociaba y su rendimiento no aparecía. Arreglado: ahora sabe que invertiste US$5.032.
2. **Me equivoqué queriendo "corregir" su precio.** Pensé que el valor que informa el broker estaba inflado y armé una valuación alternativa. Vos me explicaste la mecánica: los pagarés **se compran a descuento**. Pagaste US$5.032 por algo que al vencimiento paga **US$5.500** — esos **US$468 de diferencia son la ganancia**, y a un año es justo tu 10% anual. El precio del broker es el valor de hoy, que se va acercando al nominal a medida que llega el vencimiento. Estaba bien desde el principio.

**Tu foto al 30 de julio:**

| | Pesos | Dólares |
|---|---|---|
| Aportaste | $13.462.628 | US$11.534 |
| Tenés hoy | $23.961.034 | **US$15.741** |
| **Resultado** | **+$10.498.406 (+78,0%)** | **+US$4.206 (+36,5%)** |
| **Tasa anual (TIR)** | **51,4%** | **24,4%** |

En 602 días (19,8 meses). Del pagaré ya tenés US$387 de esos US$468 ganados.

**Un detalle técnico que anoté para no olvidar:** si algún día se carga la cartera **solo** desde el archivo del broker, se pierden las tenencias iniciales (las que tenías antes de empezar a registrar, que viven en tu Excel). El orden correcto es Excel primero y los archivos del broker encima.

---

## 23 de julio de 2026 — ¿En cuánto tiempo? 19,6 meses, y la tasa anual real

**Qué se hizo (en criollo):**
Preguntaste en cuánto tiempo lograste ese rendimiento. Va con un detalle importante: como fuiste poniendo plata **en 24 momentos distintos** entre diciembre de 2024 y julio de 2026, no sirve dividir el acumulado por los años. La plata que pusiste el mes pasado no estuvo trabajando lo mismo que la de hace un año y medio.

La medida que corresponde se llama **TIR**: pondera cuánto tiempo estuvo invertido cada aporte.

**Tu foto temporal:**

- **Período:** del 5/12/2024 al 24/7/2026 → **596 días (19,6 meses, 1,63 años)**
- **Acumulado:** +39,2% en dólares · +82,2% en pesos
- **Tasa anual (TIR):** **26,0% anual en dólares** · **53,6% anual en pesos**

Para que se entienda por qué importa: si dividiéramos el acumulado por los años daría 22,4% anual, subestimando tu resultado — porque ignora que buena parte del capital entró hace poco y aun así rindió.

**Para qué te sirve:**
26% anual en dólares es un número comparable: podés medirlo contra un plazo fijo, contra el S&P 500 o contra cualquier alternativa. El "+39% acumulado" solo, no.

---

## 23 de julio de 2026 (cierre) — El Bitcoin: no era el precio, era la cantidad

**Qué pasó (en criollo):**
Me marcaste que tu Bitcoin vale US$203,04 y la app mostraba US$192. Yo sospechaba del precio… y era la **cantidad**: tu Excel tenía 0,003 BTC (el saldo inicial de cuando arrancaste), pero en realidad tenés **0,00316847**. Un 5% más. Con la cantidad real: **US$202,91**, o sea 13 centavos de tu número — pura variación del precio en el rato que pasó.

Ahora la app tiene un lugar para **activos que están fuera del broker** (tu BTC en Binance): cargás la cantidad una vez y el precio lo busca sola. Y no se borra cuando subís una tenencia nueva.

También ajusté algo importante: cuando subís la tenencia, la app usa **los precios de tu broker** en vez de los del mercado en vivo. Así los totales coinciden con lo que ves en tu cuenta, en lugar de diferir por unos pesos según el momento.

**Y resolví el misterio de los US$86** que no cerraban: el archivo de tenencias del broker tiene, adentro, una fórmula mal armada — calcula los montos con una columna que viene vacía. O sea que el "Total" del archivo daría cero. Tus 15.489 salen de la **pantalla** del broker (precios de ese instante), y yo sumo los precios que quedaron congelados en el archivo. Son dos fotos de momentos distintos: 0,55% de diferencia.

**Tu foto final:**

| | Pesos | Dólares |
|---|---|---|
| Aportaste | $13.162.628 | US$11.338 |
| Tenés hoy | — | **US$15.778** |
| **Resultado** | **+$10.815.664 (+82,2%)** | **+US$4.440 (+39,2%)** |

**Qué anoté para más adelante:** traer tu tenencia de Binance automáticamente (solo lectura — la app nunca opera por vos), así no tenés que cargar la cantidad a mano.

---

## 23 de julio de 2026 (corrección 2) — Faltaba el 35% de tu cartera: el pagaré

**Qué pasó (en criollo):**
Me dijiste "en dólares hay 15.489, como dice en las tenencias" y tenías razón: yo mostraba US$10.047. **Faltaba tu pagaré** (`#UMV060770008`): 5.500 unidades que valen **US$5.359** — más de un tercio de tu cartera.

¿Por qué faltaba? Porque el archivo de **movimientos** del broker registra la compra del pagaré con el monto que pagaste, pero **sin decir cuántas unidades compraste**. Sin ese dato es imposible saber cuánto tenés. Lo mismo pasó con el ajuste de SPY: el broker cambió la relación del CEDEAR sin generar ningún movimiento.

**La conclusión importante:** el archivo de movimientos **solo no alcanza** para armar tu cartera. Ahora la app usa **dos archivos**: el de movimientos (que aporta la historia: qué pagaste, cuánto depositaste, cuánto rendiste) y el de **tenencias** (que aporta la foto de hoy: qué tenés exactamente). Y compara ambos: esa comparación es el control de que nada se escape.

También marcaste bien lo del **Bitcoin**: como está fuera del broker, no aparece en el archivo de tenencias. La app lo contempla — si algo no está en la tenencia pero sí en tus movimientos, lo conserva.

**Los números, ahora completos:**

| | Pesos | Dólares |
|---|---|---|
| Pusiste | $13.162.628 | US$11.338 |
| Tenés hoy | $23.946.439 | US$15.757 |
| **Resultado** | **+$10.783.811 (+81,9%)** | **+US$4.419 (+39,0%)** |

(Incluye el Bitcoin, US$192, que el broker no ve.)

**De regalo, la comparación encontró un error en tu Excel:** tenés **ASML** marcado como "Activo en cartera = NO", pero el broker dice que tenés 15. Conviene corregirlo en la planilla.

---

## 23 de julio de 2026 (corrección) — Me equivoqué en el rendimiento, vos lo cazaste

**Qué pasó (en criollo):**
Te di un número mal. Dije que habías invertido US$25.219 y ganado 16,9% en dólares. Vos dijiste "no hay 25 mil, hay unos 10/11 mil, revisá los ingresos de dinero". Tenías razón, y al revisar aparecieron **tres errores**:

1. **Estaba sumando la misma plata muchas veces.** Contaba "invertido" como la suma de todas tus compras. Pero si comprás algo, lo vendés y con esa misma plata comprás otra cosa, eso son dos compras… con el mismo dinero. Lo que realmente pusiste es lo que **depositaste**: **US$11.338** (justo lo que dijiste).
2. **Tus tenencias iniciales estaban contadas en pesos y son dólares.** El AE38, el Bitcoin y las GGAL con las que arrancaste figuran a "$4,49" y similares — eso son dólares, no pesos. Al tomarlos como pesos, tu capital inicial valía casi nada en el cálculo.
3. **El más grave:** estaba sumando el resultado de cada instrumento para sacar el total. Eso no funciona en una cartera con pesos y dólares: al pasar los dólares a pesos con el cambio de cada fecha, la devaluación aparece como "ganancia" cuando no lo es. Lo verifiqué **en pesos**, donde el dólar no influye: mi suma daba $9,9 millones y el cálculo correcto da $2,3 millones. Estaba inflado cuatro veces.

**Cómo lo arreglé:**
Ahora se mide como se debe: **lo que hoy vale todo** (inversiones + efectivo) **menos lo que pusiste**. Simple y a prueba de errores, porque no depende de sumar operación por operación. Además verifiqué el efectivo calculado contra lo que dice tu broker y coincide.

**Los números correctos:**

| | Pesos | Dólares |
|---|---|---|
| Pusiste | $13.162.628 | US$11.338 |
| Tenés hoy | $15.544.931 | US$10.137 |
| **Resultado** | **+$2.382.303 (+18,1%)** | **−US$1.201 (−10,6%)** |

O sea: **en pesos subiste 18%, pero medido en dólares estás 10,6% abajo**. Es la foto honesta, y es exactamente la razón por la que pediste ver el MEP de cada fecha.

**Qué aprendí (y quedó anotado):**
Antes de mostrarte cualquier total, hay que contrastarlo contra una cuenta independiente. Sumar operación por operación *parecía* razonable y daba un número muy equivocado. Gracias por no comerte el número.

---

## 23 de julio de 2026 (cierre del día) — Cuánto ganaste de verdad, en pesos y en dólares

**Qué se hizo (en criollo):**
Vos marcaste algo que faltaba: **las amortizaciones de las letras son ganancia** y no se estaban contando. Tenías razón — había **$6.345.528** cobrados (vencimientos de letras, rentas de bonos y dividendos) que la app ignoraba. Ahora se cuentan, y las letras vencidas dejaron de figurar como si todavía las tuvieras (uso la marca "Activo en cartera = NO" de tu propio Excel para saber cuáles vencieron).

Y como pediste, el rendimiento ahora se calcula **también en dólares**, convirtiendo cada compra y cada cobro al MEP **del día en que ocurrió**. Ahí aparece lo interesante:

- **En pesos: +$10.398.493 (+31,3%)**
- **En dólares: +US$4.273 (+16,9%)**

Sobre $33,2 millones invertidos (US$25.219) desde que arrancaste.

El caso que mejor muestra por qué importa: la letra **S15G5 ganó 3,8% en pesos… pero perdió 3,6% en dólares**. Sin mirar el dólar de cada fecha, eso no se ve.

**Un error que encontré y corregí:** al principio las letras mostraban 100% y 113% de rendimiento. El motivo: cuando una letra vence te devuelve **el capital más el interés**, y yo estaba contando todo como ganancia. Corregido: ahora se descuenta el capital que pusiste. Verifiqué cada letra contra un cálculo hecho aparte y dan idénticas.

**Para qué te sirve:**
Es la diferencia entre creer que ganaste 31% y saber que, medido en dólares, ganaste 17%. En Argentina esa distinción es todo.

**Qué sigue:**
La verificación final contra el Excel y subirla al servidor.

---

## 23 de julio de 2026 (final) — Tu cartera ya se ve en la app

**Qué se hizo (en criollo):**
- Construimos la **pantalla de Cartera**. Entrás a Inversiones → Cartera, **subís el archivo del broker** y ves: cuánto vale tu cartera en pesos y en dólares, cuánto ganaste o perdiste, y la tabla de posiciones con cantidad, precio promedio de compra, precio de hoy y rendimiento de cada una.
- Podés volver a subir el mismo archivo cuantas veces quieras: los movimientos repetidos se ignoran solos.
- **Probado con tus datos reales de punta a punta:** valor **$15.490.098** (unos **US$10.101**), **+19,8%** sobre lo invertido, 23 posiciones valuadas con precios en vivo. Tu Bitcoin también entra (se cotiza aparte, porque no cotiza en el mercado local).
- Detalle que vale la pena que sepas: hay **6 letras y bonos en pesos que ya vencieron** y quedan figurando con cantidad, porque el sistema registra el vencimiento como "amortización" y no como venta. Tu Excel arrastra exactamente lo mismo. No afectan los totales (no tienen precio), y lo vamos a limpiar en la próxima etapa.

**Para qué te sirve:**
Es el objetivo de todo esto: dejar de abrir la planilla para saber cómo viene tu cartera.

**Qué sigue:**
Una última verificación de los dólares contra el Excel, y después subirla al servidor para que la puedas usar desde cualquier lado.

---

## 23 de julio de 2026 (cierre) — La app ya sabe buscar precios y el dólar de cada fecha

**Qué se hizo (en criollo):**
- Conectamos la app al mercado: ya trae sola los **precios** de tus acciones, CEDEARs y bonos, y el de Bitcoin. Con tres redes de seguridad: guarda una copia de lo último que vio (si la fuente se cae, sigue funcionando), y podés **corregir cualquier precio a mano** — tu valor siempre gana.
- Y lo más importante: le pusimos a **cada una de tus 585 operaciones el dólar MEP del día en que la hiciste**. Quedó grabado a fuego: aunque mañana cambie la fuente de datos, tus operaciones viejas no se tocan. Probado de punta a punta con tus datos reales: las 585, sin una sola fecha sin cotización.
- **Apareció un problema y lo resolvimos con vos:** habíamos anotado que el dólar MEP histórico lo daba el Banco Central... y resulta que **el Banco Central no publica el MEP** (publica el mayorista, que va un 3% abajo y te subvaluaría las compras). Te lo planteé, elegiste otra fuente, y quedó documentado.

**Para qué te sirve:**
Es la diferencia entre "tengo 45 CEDEARs de Google" y "valen tanto, y me rindieron tanto". Además, valuar con el dólar de cada fecha es más fiel que lo que hace hoy tu Excel (que usa el dólar de hoy para todo, incluso para compras de 2024).

**Qué sigue:**
La pantalla de Cartera: ver todo esto en la app, con el botón para subir el archivo del broker.

---

## 23 de julio de 2026 (noche) — La app ya carga tu cartera y se autoexamina contra el Excel

**Qué se hizo (en criollo):**
Enseñamos a la app a **cargar tus movimientos en su memoria** (leyendo el archivo del broker) sin duplicar nada si subís el mismo archivo dos veces, y a **calcular cuántas unidades tenés de cada cosa**. Lo más importante: dejamos una prueba automática que agarra los movimientos, calcula las tenencias por su cuenta, y **las compara contra tu planilla** — y dan idénticas. Es la "regla de oro" del proyecto funcionando: la app no vale hasta que sus números coinciden con el Excel.

**Para qué te sirve:**
Es la garantía de que, cuando la cartera esté en pantalla, los números van a ser los de siempre — verificados, no inventados.

**Qué sigue:**
Conectar los precios de mercado: el dólar MEP de cada fecha (para valuar con el cambio correcto) y las cotizaciones de acciones/CEDEARs/bonos.

---

## 23 de julio de 2026 (tarde) — Tu Excel al día, cuadrado con el broker, y la "memoria" de la app lista

**Qué se hizo (en criollo):**
- Actualizamos tu `Inversiones.xlsx` con el resumen completo de movimientos que bajaste de inviu y lo dejamos **cuadrado con lo que el broker dice que tenés hoy**: las 20 posiciones coinciden exactas. (Guardé tu Excel viejo como respaldo por las dudas.) De paso salieron a la luz y se arreglaron dos cositas de la planilla: una columna de moneda que estaba corrida y un ticker (NBIS) que no aparecía. El único ajuste "a mano" fue SPY, por el cambio de conversión del CEDEAR que vos confirmaste. Le puse el dólar MEP del día y el Bitcoin al cierre de ayer.
- Lo más importante: el "lector" que hicimos ayer procesó tus movimientos REALES y reprodujo solo él 19 de 20 posiciones — la prueba más fuerte de que calcula bien.
- Y arrancamos la app: construimos la **"memoria"** donde va a vivir tu cartera (las tablas de la base de datos), separada y privada, con una traba para que no se dupliquen movimientos si volvés a subir el mismo archivo.

**Para qué te sirve:**
Ya tenés un punto de partida confiable y actualizado, y la app tiene dónde guardar tu cartera. A partir de acá, actualizarla va a ser subir el archivo del broker y listo.

**Qué sigue:**
Cargar de verdad tus movimientos en esa memoria (con una prueba que compara contra el Excel), y después conectar los precios de mercado para poner el dólar de cada fecha.

---

## 23 de julio de 2026 — El lector de tu cartera ya está hecho y probado

**Qué se hizo (en criollo):**
- Construimos la **primera pieza** de la cartera nueva: el "lector" que entiende el archivo que te da el broker. Sabe leer los **dos formatos** que usa tu broker (el viejo y el nuevo que apareció en mayo), reconoce cada tipo de movimiento (compra, venta, dividendo, caución, renta…), saca el ticker, y descifra si algo está en pesos o en dólares **sin fiarse de la etiqueta del archivo** (que a veces miente).
- Le pusimos **43 pruebas automáticas** que verifican que todo eso salga bien, con ejemplos calcados de tu propia planilla. Todo el proyecto quedó en verde (157 pruebas).
- Un detalle fino: encontré que en tu Excel la columna que dice la **moneda** está corrida ~30 filas (lee el dato de otra operación) — por eso algunos dividendos en dólares figuran como pesos. La app nueva no usa esa columna, la deduce sola, así que queda más precisa que la planilla. Y confirmé que la **fila 32 que tenías que borrar ya la borraste**: las dos celdas rotas quedaron sanas.

**Para qué te sirve:**
Es el cimiento para que, más adelante, actualizar la cartera sea subir un archivo y listo. Esta pieza es la que garantiza que ni un movimiento se lea mal.

**Qué sigue:**
La próxima pieza es la **memoria**: dónde y cómo la app guarda esos movimientos (con el dólar de cada fecha congelado), para después calcular posiciones y rendimientos.

---

## 19 de julio de 2026 — La cartera de inversiones ya tiene plano de obra

**Qué se hizo (en criollo):**
- Estudiamos tu Excel de inversiones a fondo y definimos juntos cómo va a vivir la cartera en la app: **igual que tus gastos** — la app guarda cada movimiento, vos cargás lo nuevo subiendo el archivo que te da el broker (o a mano), y ella calcula posiciones, rendimientos y ganancias. Los precios los va a buscar sola al mercado, con la opción de corregirlos a mano si hace falta.
- Antes de confiar en ningún número, la app se va a **examinar contra tu planilla**: sus cuentas tienen que dar exactamente lo mismo que tu Excel. Recién ahí se avanza.
- De paso, el estudio encontró dos cosas en tu Excel: **desde el 20 de mayo tu planilla no está sumando los movimientos nuevos** (el broker cambió el formato del archivo y las fórmulas no lo reconocen — 31 movimientos afuera, incluidas compras de junio), y dos celdas rotas con arreglo de 10 segundos ya indicado. La app nueva va a entender ambos formatos, así que va a estar más al día que la planilla.

**Para qué te sirve:**
Cuando esté construida, actualizar tu cartera será subir un archivo — sin fórmulas, sin pegar paneles — y vas a ver de verdad cuánto rindió cada cosa (con el dólar de cada fecha, no el de hoy).

**Qué sigue:**
La próxima sesión construye la primera pieza: el lector de movimientos del broker, con sus pruebas. Todo el plano quedó escrito para retomar sin perder nada.

---

## 17 de julio de 2026 (cierre) — Un susto, la lección, y todo funcionando

**Qué pasó (en criollo):**
Al publicar los espacios compartidos, la app pareció "olvidar" tus datos: te trató como usuario nuevo. El motivo: una regla vieja del sistema de actualización de la base chocó con la nueva y desenchufó tus datos de su lugar (sin borrarlos — siempre estuvieron ahí, más los backups diarios). Se encontró la causa, se arregló, y se agregó un mecanismo que repara solo ese enganche si algo parecido volviera a pasar. También quedaron dos pruebas automáticas que simulan exactamente este accidente para que no se repita jamás. Verificaste que está todo de vuelta y andando.

**Para qué te sirve:**
Además del arreglo, el sistema quedó más robusto que antes del susto: 114 pruebas en verde y una lección registrada para los próximos cambios de base de datos.

**Qué sigue:**
La Fase 3: tu cartera de inversiones dentro de la app, leyendo tus Excel, con la regla de oro de que cada número tiene que coincidir exactamente con la planilla.

---

## 17 de julio de 2026 — Los gastos compartidos con Agustina, listos

**Qué se hizo (en criollo):**
- La app ahora tiene **espacios**: tu espacio personal de siempre, y espacios compartidos que podés crear para manejar una caja en común (la casa, un viaje). Cada espacio tiene sus propios gastos, categorías y presupuesto — nada se mezcla.
- Para invitar a alguien generás un **código** (se muestra una sola vez, como una llave) y la otra persona lo usa para unirse desde su propia cuenta.
- Un **cartel de color** te dice siempre dónde estás parado: violeta = personal, verde = compartido. Así no cargás un gasto en el lugar equivocado — el error más probable según el ensayo de fracaso que hicimos.
- Al cargar un gasto en un espacio compartido podés **firmar** quién lo hizo.
- Todo respaldado por pruebas automáticas: 112 en verde, incluyendo una que verifica que tu espacio personal y el compartido nunca se contaminan entre sí.
- Yapa: las correcciones que pediste del tablero de acciones (categorías más claras, filtros que no se resetean, el botón "?" con la metodología, y NU/SATL bien clasificadas).

**Para qué te sirve:**
Vos y Agus pueden anotar los gastos de la casa en un solo lugar, viendo quién cargó qué, sin renunciar cada uno a sus finanzas personales privadas.

**Qué sigue:**
Publicar todo esto en internet (tu comando de deploy), probarlo entre los dos, y después la Fase 3: tu cartera de inversiones en la app.

---

## 15 de julio de 2026 — Una sola puerta de entrada, y el tablero de acciones adentro

**Qué se hizo (en criollo):**
- Ahora la app tiene **una sola puerta**: te logueás una vez y arriba aparecen dos secciones — tus gastos de siempre y una nueva sección de Inversiones.
- Adentro de Inversiones ya vive tu **tablero de scoring de acciones**: las 100 empresas con sus puntajes, filtros y las "triple corona". La app no calcula nada: le pide los datos ya cocinados al robot que corre solo todas las noches en GitHub. Si un día ese servicio no responde, la app muestra la última copia guardada y avisa — no se rompe.
- Las secciones de Cartera y Mercado en vivo ya tienen su lugar reservado, con un cartel claro de "llega en Fase 3/5" (sin promesas vacías).
- Todo pasó por las pruebas automáticas: 101 en verde.

**Para qué te sirve:**
Es la primera vez que la "superapp" se siente superapp: un login, dos mundos. Y el tablero de acciones que antes vivía en una página aparte ahora está integrado con tu día a día financiero.

**Qué sigue:**
Publicar esta versión en internet (un comando tuyo) y elegir el próximo paso: la cartera de inversiones (Fase 3) o terminar el espacio familiar de gastos compartidos.

---

## 10 de julio de 2026 (tarde) — Tu app de gastos ya vive en la casa nueva, con todas tus cosas

**Qué se hizo (en criollo):**
La mudanza completa, en un solo día:
- Todo el código de tu app de gastos de siempre se mudó adentro del proyecto nuevo. No se reescribió nada: se movió con cuidado y se volvió a conectar cada pieza.
- Antes de dar nada por bueno, corrimos las 97 pruebas automáticas que verifican que las cuentas den igual que siempre. Pasaron todas.
- La app quedó publicada en internet en su nueva dirección (superapp-finanzas.fly.dev), y le mudamos también **tus datos reales** desde la app vieja. Entraste, te logueaste y comprobaste que está todo.
- La app vieja sigue encendida como red de seguridad; en unos días, si todo anda bien, se apaga.

**Para qué te sirve:**
Ya no tenés dos mundos separados: tu app de gastos vive dentro de la futura superapp, funcionando igual que siempre y con tus datos al día. Sobre esta base se van a ir sumando las secciones de inversiones.

**Qué sigue:**
La Fase 2: armar la "entrada única" — un solo login que te lleve a Finanzas o a Inversiones — y traer el tablero de scoring de acciones que ya generás automáticamente.

---

## 10 de julio de 2026 — Los cimientos quedaron terminados

**Qué se hizo (en criollo):**
Se cerró todo lo que faltaba de la etapa de preparación:
- Todo el proyecto quedó guardado en tu GitHub (tu "caja fuerte" de código en internet, visible solo para vos).
- Se instaló y **se puso a prueba** el candado anti-accidentes: intentamos a propósito subir una planilla de Excel y el sistema la rechazó, como debía. Ese candado funciona tanto desde acá como desde el programa que usás vos en Windows.
- Se publicó una página de prueba en internet (un simple "hola mundo") para confirmar que el "terreno" donde va a vivir la app funciona. Vos mismo verificaste que se ve bien. Cuando nadie la mira, no gasta prácticamente nada.
- Hubo un par de sustos técnicos porque la carpeta vive en OneDrive (que a veces sincroniza a medias), pero se detectaron y arreglaron sin perder nada, y quedó anotado cómo evitarlos.

**Para qué te sirve:**
Ya no hay riesgo de que tus datos de plata se suban por error, y ya existe el lugar en internet donde va a vivir la app. La obra puede empezar.

**Qué sigue:**
La Fase 1: mudar tu app actual de finanzas personales adentro de este proyecto nuevo, sin cambiarle nada, y verificar que todos sus números sigan dando igual.

---

## 9 de julio de 2026 — Armamos los cimientos del proyecto

**Qué se hizo (en criollo):**
Todavía no se programó nada de la app. Lo que hicimos fue *planificar bien antes de construir*, como cuando antes de levantar una casa se hacen los planos, se elige el terreno y se ponen las reglas de la obra. En concreto:
- Pensamos qué podría salir mal y cómo evitarlo (una especie de "ensayo de fracaso" para no tropezar después).
- Escribimos el plan maestro: qué va a tener la app, en qué orden se construye, y dónde va a "vivir" en internet.
- Dejamos armada la estructura de carpetas vacías y una serie de "cuadernos de obra" para que distintos asistentes puedan seguir el trabajo sin pisarse.
- Revisamos herramientas ya hechas por otros (gráficos, fuentes de datos del mercado argentino, etc.) para no reinventar la rueda.

**Para qué te sirve:**
Que cuando empiece la construcción, sea ordenada, barata y difícil de romper. Y que puedas seguir el proyecto en varias conversaciones distintas sin perder el hilo.

**Qué sigue:**
La "Fase 0": subir todo a tu GitHub como repositorio privado, poner un candado que impida que se suban por error tus datos de plata, y publicar una página de prueba vacía en internet para confirmar que el "terreno" funciona.

---

<!-- Plantilla para la próxima entrada:
## FECHA — Título simple de lo que se logró
**Qué se hizo (en criollo):** …
**Para qué te sirve:** …
**Qué sigue:** …
-->
