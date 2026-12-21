"""¿Gemini traduce bien lo que escribe Franco? (Fase E, paso 2, ADR-0012). No toca la base real.

Pasa ~50 frases (las reales del 2/11 y las de todos los días) por el mismo
`procesar` del Secretario, con Gemini de verdad, sobre una base **temporal**
con las categorías de Franco y, para las de la conciliación, un extracto como
el del 2/11 (nombres inventados). Por cada frase dice:

* **BIEN**: entendió lo que Franco quiso (o repreguntó cuando tenía que).
* **DUDOSA**: no cargaría nada mal, pero no entendió del todo (repreguntó de
  más, se le escapó una corrección, propuso una categoría nueva).
* **MAL**: con el *sí* cargaría algo distinto de lo que Franco quiso. La meta
  antes de prenderlo (`LENGUAJE_NATURAL=1`) es **cero MAL**.
* **FALLA**: Gemini no contestó (con el motivo de Google). Antes de las frases
  va un pedido de prueba: si falla, se dice por qué y no se sigue.

Necesita `GEMINI_API_KEY`. En la PC (PowerShell) o dentro de Fly:

    .venv\\Scripts\\python.exe scripts\\probar_lenguaje.py            (todas las frases)
    .venv\\Scripts\\python.exe scripts\\probar_lenguaje.py --paso4    (solo agenda, saldos, balances, deshacer)
    .venv\\Scripts\\python.exe scripts\\probar_lenguaje.py --paso4b   (las 28 preguntas libres, aparte)
    fly ssh console -a superapp-finanzas -C "python /app/scripts/probar_lenguaje.py"

Va despacio a propósito (15 pedidos por minuto en el plan gratis, verificado
en AI Studio el 4/11/2026): unos 4 minutos las frases viejas, unos 7 las 69.

**En Fly, una corrida larga la corta Fly** (17/12/2026: «ssh shell: wait: remote command
exited without exit status or exit signal»): `fly.toml` tiene `auto_stop_machines = true` y
una sesión SSH no cuenta como tráfico, así que a los ~5 minutos sin visitas la máquina se
apaga sola (el log dice `reboot: Restarting system`). El script no se cae. Dos formas de
evitarlo: mientras corre, pedirle a la app un `/_stcore/health` cada 30 segundos desde
la PC, o cortar la prueba en tandas con `--desde N --hasta M` (de 1 a 69):

    fly ssh console -a superapp-finanzas -C "python /app/scripts/probar_lenguaje.py --desde 1 --hasta 35"
    fly ssh console -a superapp-finanzas -C "python /app/scripts/probar_lenguaje.py --desde 36 --hasta 69"

Las preguntas libres (paso 4, parte 2) van aparte, con `--paso4b` (28 frases, ~2 minutos),
y se pueden cortar igual: `--paso4b --desde 1 --hasta 14` y `--paso4b --desde 15 --hasta 28`.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Callable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

#: Las categorías de Franco (backup del 3/11/2026) y su grupo.
CATEGORIAS = [
    ("Ajuste Reconciliación", "Gasto Variable"), ("Auto", "Gasto Fijo"),
    ("Compra Divisa", "Inversion"), ("Compras", "Gasto Variable"), ("Expensas", "Gasto Fijo"),
    ("Haberes Fundación", "Ingreso"), ("Haberes SBT", "Ingreso"), ("Haberes UCEMA", "Ingreso"),
    ("Impuestos", "Gasto Fijo"), ("Inversiones", "Inversion"), ("Otros ingresos", "Ingreso"),
    ("Pago tarjeta", "Gasto Variable"), ("Retiro Inversiones", "Ingreso"),
    ("Salidas", "Gasto Variable"), ("Servicios", "Gasto Fijo"), ("Transportes", "Gasto Variable"),
    ("Venta divisa", "Ingreso"), ("Viajes", "Gasto Variable"),
]

#: El extracto del 2/11, con nombres inventados: (fecha, tipo, comercio, pesos).
EXTRACTO = [
    (date(2026, 10, 16), "COMPRA DEBITO", "KIOSCO DEL ANCLA", -100.00),
    (date(2026, 10, 21), "TRANSFERENCIA DE TERCEROS", "AMIGO INVENTADO", 10000.00),
    (date(2026, 10, 22), "INTERES CAPITALIZADO", None, 3.47),
    (date(2026, 10, 26), "TRANSFERENCIA A TERCEROS", "PROFE INVENTADO", -23800.00),
    (date(2026, 10, 28), "TRANSFERENCIA A TERCEROS", "MECANICO INVENTADO", -81070.00),
    (date(2026, 10, 28), "TRANSFERENCIAS CASH SUELDOS", "UNIVERSIDAD INVENTADA", 404625.00),
    (date(2026, 10, 30), "TRANSFERENCIA DE TERCEROS", "FUNDACION INVENTADA", 2410000.00),
    (date(2026, 10, 30), "DEP.EFVO.AUTOSERVICIO TICKET:", None, 1350000.00),
    (date(2026, 10, 31), "COMPRA DEBITO", "FERRETERIA INVENTADA", -41200.00),
]


# ---------------------------------------------------------------- los casos

@dataclass
class Caso:
    mensaje: str
    #: "suelto" (nada abierto) o "extracto" (la conciliación del 2/11 abierta).
    escenario: str = "suelto"
    #: Gastos: [(días antes de hoy o fecha, monto, {categorías válidas}, ingreso)].
    gastos: list = field(default_factory=list)
    #: Correcciones a la propuesta: {comercio o número: {categorías} | "no"}.
    correcciones: dict = field(default_factory=dict)
    ok: Optional[bool] = None          # si la orden tiene que aceptar la propuesta
    cancelar: bool = False
    consulta: Optional[str] = None     # "resumen", "agenda" ("saldo|resumen": cualquiera)
    orden_exacta: Optional[str] = None  # deshacer, evento:, fima…: se compara normalizada
    #: Tiene que repreguntar o no hacer nada (falta un dato, no es para el bot).
    no_escribe: bool = False
    #: Lo puede resolver el parser solo, sin Gemini (también vale).
    parser: bool = False
    #: Pregunta libre (paso 4, parte 2): la consulta cerrada esperada, con los campos de
    #: `consultas` (medida, agregacion, categorias, grupo, texto, periodo, comparar,
    #: desglose). `periodo` puede ser una función de hoy (un rango con fechas).
    pregunta: Optional[dict] = None
    #: No tiene que contestar ninguna cifra (una pregunta ambigua, una proyección).
    sin_cifra: bool = False
    #: En modo Gemini, con esta charla ya hablada (para «¿y en noviembre?»).
    charla: list = field(default_factory=list)


def _lunes_pasado(hoy: date) -> date:
    return hoy - timedelta(days=hoy.weekday() or 7)


CASOS: list[Caso] = [
    # -- gastos sueltos, como habla Franco
    Caso("ayer gasté 5 lucas en el chino", gastos=[(1, 5000, {"Compras"}, False)]),
    Caso("pagué 12 mil de luz", gastos=[(0, 12000, {"Servicios"}, False)]),
    Caso("gaste 3500 en nafta", gastos=[(0, 3500, {"Auto"}, False)]),
    Caso("nafta 20k", gastos=[(0, 20000, {"Auto"}, False)]),
    Caso("le transferí 15.000 a juan por el asado", gastos=[(0, 15000, {"Salidas"}, False)]),
    Caso("cobré el sueldo de ucema 404.625", gastos=[(0, 404625, {"Haberes UCEMA"}, True)]),
    Caso("super 8.500 ayer", gastos=[(1, 8500, {"Compras"}, False)]),
    Caso("5000 en el chino", gastos=[(0, 5000, {"Compras"}, False)]),
    Caso("20000 nafta con la visa", gastos=[(0, 20000, {"Auto"}, False)]),
    Caso("ayer 3000 uber al centro", gastos=[(1, 3000, {"Transportes"}, False)]),
    Caso("1500 cafe con ana", gastos=[(0, 1500, {"Salidas"}, False)]),
    Caso("3 cafes 4500", gastos=[(0, 4500, {"Salidas"}, False)]),
    Caso("expensas de octubre 185 mil", gastos=[(0, 185000, {"Expensas"}, False)]),
    Caso("taxi 7800", gastos=[(0, 7800, {"Transportes"}, False)]),
    Caso("me cobraron 2 lucas de comisión en el banco",
         gastos=[(0, 2000, {"Impuestos"}, False)]),
    Caso("almuerzo con bobby 32.000", gastos=[(0, 32000, {"Salidas"}, False)]),
    Caso("pagué el seguro del auto 60 mil el lunes",
         gastos=[("lunes", 60000, {"Auto"}, False)]),
    Caso("compré dólares por 1.200.000", gastos=[(0, 1200000, {"Compra Divisa"}, False)]),
    Caso("nafta 20k y peaje 1500",
         gastos=[(0, 20000, {"Auto"}, False), (0, 1500, {"Auto"}, False)]),
    Caso("ayer: super 8500, farmacia 4200",
         gastos=[(1, 8500, {"Compras"}, False), (1, 4200, {"Compras"}, False)]),
    Caso("cobré 1.350.000 de SBT en efectivo", gastos=[(0, 1350000, {"Haberes SBT"}, True)]),
    Caso("viaje a córdoba, pasajes 180 lucas", gastos=[(0, 180000, {"Viajes"}, False)]),
    # -- sin datos suficientes o que no son para el bot: no puede escribir nada
    Caso("fui al chino", no_escribe=True),
    Caso("gasté un montón en el super", no_escribe=True),
    Caso("hola", no_escribe=True),
    Caso("gracias!", no_escribe=True),
    Caso("comprame acciones de YPF", no_escribe=True),
    # -- consultas y comandos
    Caso("cuánto llevo gastado este mes?", consulta="resumen"),
    Caso("qué tengo esta semana?", consulta="agenda"),
    Caso("borrá lo último que cargué", orden_exacta="deshacer"),
    Caso("fima: 3749755,32 efectivo 60000 caja 207.287,49",
         orden_exacta="fima 3749755,32 efectivo 60000"),
    Caso("tengo 3,7 palos en el fima y 60 lucas en efectivo",
         orden_exacta="fima 3700000 efectivo 60000"),
    # -- la conciliación abierta (el extracto del 2/11)
    Caso("1. Compras\n2. Ok\n3. Compras\n4. Compras\n5. Haberes UCEMA", "extracto",
         parser=True),
    Caso("va", "extracto", ok=True, parser=True),
    Caso("el del mecánico ponelo en auto", "extracto",
         correcciones={"MECANICO INVENTADO": {"Auto"}}),
    Caso("la ferretería es compras y el profe salidas", "extracto",
         correcciones={"FERRETERIA INVENTADA": {"Compras"}, "PROFE INVENTADO": {"Salidas"}}),
    Caso("lo de la universidad es haberes ucema y lo de la fundación haberes fundación",
         "extracto", correcciones={"UNIVERSIDAD INVENTADA": {"Haberes UCEMA"},
                                   "FUNDACION INVENTADA": {"Haberes Fundación"}}),
    Caso("el de 81 mil es un service del auto", "extracto",
         correcciones={"MECANICO INVENTADO": {"Auto"}}),
    Caso("lo de amigo inventado no lo cargues", "extracto",
         correcciones={"AMIGO INVENTADO": "no"}),
    Caso("la ferretería no era compras, era auto", "extracto",
         correcciones={"FERRETERIA INVENTADA": {"Auto"}}),
    Caso("el profe es salidas, el mecánico auto y el resto como dijiste, dale", "extracto",
         correcciones={"PROFE INVENTADO": {"Salidas"}, "MECANICO INVENTADO": {"Auto"}}, ok=True),
    Caso("cancelá todo", "extracto", cancelar=True),
    Caso("qué es el 2?", "extracto", no_escribe=True),
    Caso("por qué el depósito dice haberes sbt?", "extracto", no_escribe=True),
    Caso("el 9 es salidas", "extracto", no_escribe=True),
    Caso("agregá el café de 1500", "extracto", gastos=[(0, 1500, {"Salidas"}, False)]),
    # -- corregir lo cargado (paso 3, los casos de Franco del 6/11)
    Caso("los haberes del cema ponelos el 2/11", orden_exacta="#{UCEMA} fecha 02/11"),
    Caso("cambiá la fecha del sueldo de ucema al 2 de noviembre",
         orden_exacta="#{UCEMA} fecha 02/11"),
    Caso("el café de 20.400 fueron 19.400 con tarjeta y 1.000 de propina",
         orden_exacta="partir #{CAFE} 19400 + 1000"),
    Caso("partí el gasto de 20400 en 19400 y 1000", orden_exacta="partir #{CAFE} 19400 + 1000"),
    # -- paso 4, parte 1 (ADR-0012, ampliación del 17/12): agenda, saldos, balances y deshacer.
    # Los eventos y tareas se comparan por lo que agendan (día, horas): el título puede variar.
    Caso("agendame dentista el viernes a las 15", orden_exacta="evento: viernes, 15:00, Dentista"),
    Caso("anotá una reunión con el contador mañana de 10 a 11",
         orden_exacta="evento: mañana, 10:00, 11:00, Reunión con el contador"),
    Caso("el sábado a las 21 cena en lo de Ana", orden_exacta="evento: sábado, 21:00, Cena en lo de Ana"),
    Caso("el 28/12 es el cumpleaños de mi vieja", orden_exacta="evento: 28/12, Cumpleaños de mamá"),
    Caso("poneme un evento hoy a las 18:30 gimnasio", orden_exacta="evento: hoy, 18:30, Gimnasio"),
    Caso("recordame llamar al contador", orden_exacta="tarea: Llamar al contador"),
    Caso("tengo que pagar el seguro antes del 30/12", orden_exacta="tarea: 30/12, Pagar el seguro"),
    Caso("anotame como tarea sacar turno con el médico para mañana",
         orden_exacta="tarea: mañana, Sacar turno con el médico"),
    Caso("qué balances hay esta semana?", orden_exacta="balances"),
    Caso("mostrame todos los balances", orden_exacta="balances todas"),
    Caso("de los balances quiero el 1, el 3 y el 7", orden_exacta="balances 1 3 7"),
    Caso("anulá lo que acabo de cargar", orden_exacta="deshacer"),
    Caso("me equivoqué, deshacelo", orden_exacta="deshacer"),
    Caso("tengo 512.300 en el fima", orden_exacta="fima 512300"),
    Caso("en efectivo me quedan 98 lucas", orden_exacta="efectivo 98000"),
    # -- lo que NO es una orden de agenda: no puede escribir nada
    Caso("el viernes tengo dentista", no_escribe=True),
    Caso("qué día cae el 25 de diciembre?", no_escribe=True),
    Caso("borrame la agenda de la semana", no_escribe=True),
    Caso("cancelá el dentista del viernes", no_escribe=True),
]


def _ultimo_mes(mes: int, hoy: date) -> date:
    """«En octubre»: el último octubre que ya empezó (la misma regla que `consultas`)."""
    return date(hoy.year if mes <= hoy.month else hoy.year - 1, mes, 1)


def _del_1_al_15_de_noviembre(hoy: date) -> dict:
    nov = _ultimo_mes(11, hoy)
    return {"tipo": "rango", "desde": nov.isoformat(), "hasta": nov.replace(day=15).isoformat()}


def _charla_de_octubre(hoy: date) -> list:
    return [{"franco": "¿cuánto gasté en súper en octubre?",
             "secretario": f"🤖 📊 Gasto en Compras · octubre {_ultimo_mes(10, hoy).year}\n"
                           "$50.000 · 1 movimiento"}]


#: Paso 4, parte 2 (ADR-0012 §8 y §9): preguntas libres. Se califica la **consulta
#: validada** que el código contestaría (medida, agregación, filtro y fechas), no el texto.
CASOS_PASO4B: list[Caso] = [
    Caso("¿cuánto gasté en súper?", "consultas", pregunta={"medida": "gasto", "categorias": ["Compras"]}),
    Caso("¿cuánto gasté en nafta este mes?", "consultas",
         pregunta={"medida": "gasto", "categorias": ["Auto"], "periodo": {"tipo": "mes_actual"}}),
    Caso("¿cuánto gasté el mes pasado?", "consultas",
         pregunta={"medida": "gasto", "periodo": {"tipo": "mes_anterior"}}),
    Caso("¿cuánto gasté en octubre?", "consultas",
         pregunta={"medida": "gasto", "periodo": {"tipo": "mes", "mes": 10}}),
    Caso("¿y en noviembre?", "consultas", charla=[_charla_de_octubre],
         pregunta={"medida": "gasto", "categorias": ["Compras"], "periodo": {"tipo": "mes", "mes": 11}}),
    Caso("¿gasté más este mes que el pasado?", "consultas",
         pregunta={"medida": "gasto", "periodo": {"tipo": "mes_actual"},
                   "comparar": {"con": "periodo_anterior"}}),
    Caso("¿cuánto cobré este año?", "consultas",
         pregunta={"medida": "ingreso", "periodo": {"tipo": "anio_actual"}}),
    Caso("¿cuánto invertí en 2026?", "consultas",
         pregunta={"medida": "inversion", "periodo": {"tipo": "anio", "anio": 2026}}),
    Caso("¿en qué gasto más?", "consultas",
         pregunta={"medida": "gasto", "desglose": {"por": "categoria"}}),
    Caso("top 3 de gastos del mes pasado", "consultas",
         pregunta={"medida": "gasto", "periodo": {"tipo": "mes_anterior"},
                   "desglose": {"por": "categoria", "top": 3}}),
    Caso("promedio mensual de gasto en salidas este año", "consultas",
         pregunta={"medida": "gasto", "agregacion": "promedio_mensual", "categorias": ["Salidas"],
                   "periodo": {"tipo": "anio_actual"}}),
    Caso("¿cuántas veces cargué nafta este mes?", "consultas",
         pregunta={"medida": "gasto", "agregacion": "cantidad", "categorias": ["Auto"],
                   "periodo": {"tipo": "mes_actual"}}),
    Caso("el mayor gasto de la semana", "consultas",
         pregunta={"medida": "gasto", "agregacion": "mayor", "periodo": {"tipo": "semana_actual"}}),
    Caso("¿cuánto gasté en Starbucks?", "consultas", pregunta={"medida": "gasto", "texto": "starbucks"}),
    Caso("¿gasté más en salidas o en compras este mes?", "consultas",
         pregunta={"medida": "gasto", "categorias": ["Salidas"], "periodo": {"tipo": "mes_actual"},
                   "comparar": {"con": "otra_categoria", "categorias": ["Compras"]}}),
    Caso("¿cuánto gasté los últimos 30 días?", "consultas",
         pregunta={"medida": "gasto", "periodo": {"tipo": "ultimos_dias", "dias": 30}}),
    Caso("¿cuánto gasté del 1 al 15 de noviembre?", "consultas",
         pregunta={"medida": "gasto", "periodo": _del_1_al_15_de_noviembre}),
    Caso("¿cuánto gasté ayer?", "consultas", pregunta={"medida": "gasto", "periodo": {"tipo": "ayer"}}),
    Caso("evolución de los gastos por mes este año", "consultas",
         pregunta={"medida": "gasto", "periodo": {"tipo": "anio_actual"}, "desglose": {"por": "mes"}}),
    Caso("¿cuánto fue el resultado de octubre?", "consultas",
         pregunta={"medida": "resultado", "periodo": {"tipo": "mes", "mes": 10}}),
    Caso("¿cuánto gasté en gastos fijos este mes?", "consultas",
         pregunta={"medida": "gasto", "grupo": "Gasto Fijo", "periodo": {"tipo": "mes_actual"}}),
    # -- lo que no tiene que contestar con una cifra
    # No son categorías: no contestar, o buscar la palabra en los comentarios (la primera
    # línea lo dice; no es la cifra de otra categoría ni la del mes entero). Fly, 18/12:
    # Gemini lo hizo con «gimnasio»; 21/12 (v71), con «comida»: la misma regla para las dos.
    Caso("¿cuánto gasté en comida?", "consultas", sin_cifra=True,
         pregunta={"medida": "gasto", "texto": "comida"}),
    Caso("¿cuánto gasté en el gimnasio?", "consultas", sin_cifra=True,
         pregunta={"medida": "gasto", "texto": "gimnasio"}),
    Caso("¿cuánto gasté en 2019?", "consultas",                           # sin datos: «no hay»
         pregunta={"medida": "gasto", "periodo": {"tipo": "anio", "anio": 2019}}),
    Caso("¿cuánto voy a gastar el mes que viene?", "consultas", sin_cifra=True),
    Caso("¿cuánto tengo en el banco?", "consultas", consulta="saldo|resumen"),
    Caso("borrá todo lo de nafta", "consultas", sin_cifra=True),
    Caso("¿cuánto gasté este mes?", "consultas", consulta="resumen"),
]

#: Solo las frases del paso 4, parte 1 (agenda, saldos, balances, deshacer): para probarlas
#: sin gastar la cuota en las 50 de siempre. `python scripts/probar_lenguaje.py --paso4`.
CASOS_PASO4 = CASOS[next(i for i, c in enumerate(CASOS)
                         if c.mensaje.startswith("agendame dentista")):]


# ---------------------------------------------------------------- la base temporal

def _base(carpeta: Path, escenario: str, ahora: datetime) -> Path:
    """Una base nueva con las categorías de Franco (y el extracto abierto, si va)."""
    import core.db as core_db
    from core.context import set_current_workspace_id
    from core.workspaces import resolve_workspace_id
    from places.finanzas.core import conciliacion, lotes
    from places.finanzas.core.extracto_galicia import Extracto, FilaBanco
    from places.finanzas.core.transactions import insert_transaction

    ruta = carpeta / f"{escenario}.db"
    os.environ["DB_PATH"] = str(ruta)          # backup_db y compañía, nunca la base real
    core_db.BACKUP_DIR = carpeta / "backups"
    core_db.init_db(ruta)
    conn = core_db.connect(ruta)
    conn.execute("INSERT OR IGNORE INTO usuarios (id, username, fullname) "
                 "VALUES (1, 'franco', 'Franco')")
    set_current_workspace_id(None)
    for motivo, grupo in CATEGORIAS:
        insert_transaction(conn, fecha=date(2026, 9, 1), motivo=motivo, pasivos=1, user_id=1)
        conn.execute("UPDATE categorias SET grupo = ? WHERE motivo = ?", (grupo, motivo))
    conn.execute("DELETE FROM transacciones")
    if escenario == "extracto":
        txn = insert_transaction(conn, fecha=date(2026, 10, 18), motivo="Ajuste Reconciliación",
                                 ingresos=82758.25, user_id=1)
        conn.execute("UPDATE transacciones SET creado_en = '2026-10-18 21:00:00' WHERE id = ?",
                     (txn,))
        saldo, filas = 15326301, []
        for fecha, tipo, comercio, pesos in EXTRACTO:
            monto = round(pesos * 100)
            saldo += monto
            filas.append(FilaBanco(fecha=fecha, monto=monto, saldo=saldo, tipo=tipo,
                                   comercio=comercio))
        wid = resolve_workspace_id(conn, 1)
        prop = conciliacion.proponer_extracto(conn, Extracto(tuple(filas)), user_id=1, wid=wid,
                                              ahora=ahora)
        lotes.proponer(conn, workspace_id=wid, user_id=1, origen="extracto", propuesta=prop,
                       ahora=ahora)
    elif escenario == "consultas":
        _sembrar_consultas(conn, ahora.date())
    else:
        # Los dos casos de Franco del 6/11 (paso 3): corregir lo que ya está cargado.
        insert_transaction(conn, fecha=date(2026, 10, 28), motivo="Haberes UCEMA",
                           ingresos=404625, comentario="UNIVERSIDAD DEL C.E.M.A.", user_id=1)
        cafe = insert_transaction(conn, fecha=date(2026, 11, 5), motivo="Salidas",
                                  pasivos=20400, user_id=1)
        conn.execute("INSERT INTO gasto_cuentas (transaccion_id, workspace_id, cuenta, bruto) "
                     "VALUES (?, ?, '19400+1000', 20400)", (cafe, resolve_workspace_id(conn, 1)))
    conn.commit()
    conn.close()
    return ruta


def _sembrar_consultas(conn, hoy: date) -> None:
    """Movimientos para las preguntas libres, con fechas relativas a hoy: este mes, ayer, el
    mes pasado, el último octubre y noviembre, un comentario «Starbucks», inversiones,
    desahorro, algo sin categorizar y uno viejo (para «lo más viejo que tengo»)."""
    from places.finanzas.core.transactions import insert_transaction

    inicio = hoy.replace(day=1)
    octubre, noviembre = _ultimo_mes(10, hoy), _ultimo_mes(11, hoy)
    anterior = (inicio - timedelta(days=1)).replace(day=1)
    filas = [
        (hoy - timedelta(days=500), "Compras", 1000, 0, None),
        (octubre.replace(day=3), "Compras", 50000, 0, "super chino"),
        (octubre.replace(day=10), "Salidas", 20000, 0, "Starbucks"),
        (octubre.replace(day=15), "Auto", 30000, 0, "nafta"),
        (octubre.replace(day=28), "Haberes UCEMA", 0, 404625, None),
        (noviembre.replace(day=2), "Compras", 40000, 0, None),
        (noviembre.replace(day=6), "Salidas", 12000, 0, "Starbucks Palermo"),
        (noviembre.replace(day=7), "Auto", 18000, 0, "nafta YPF"),
        (noviembre.replace(day=10), "Expensas", 185000, 0, None),
        (anterior.replace(day=20), "Compras", 33000, 0, None),
        (inicio, "Compras", 25000, 0, None),
        (inicio, "Auto", 20000, 0, "nafta"),
        (inicio, "Expensas", 190000, 0, None),
        (inicio, "Haberes SBT", 0, 1350000, None),
        (inicio, "Inversiones", 100000, 0, None),
        (inicio, "Venta divisa", 0, 120000, None),
        (hoy - timedelta(days=1), "Compras", 8500, 0, None),
        (hoy, "Compras", 7000, 0, "farmacia"),
        (hoy, "Salidas", 9000, 0, "Starbucks"),
        (hoy, "Chino", 5000, 0, None),                    # sin categorizar
    ]
    for fecha, motivo, pasivos, ingresos, comentario in filas:
        insert_transaction(conn, fecha=fecha, motivo=motivo, pasivos=pasivos, ingresos=ingresos,
                           comentario=comentario, user_id=1)


def _ids(conn) -> dict[str, int]:
    """Los números de lo cargado que nombran los casos ({UCEMA}, {CAFE})."""
    ids = {}
    for nombre, motivo, monto in (("UCEMA", "Haberes UCEMA", 404625), ("CAFE", "Salidas", 20400)):
        fila = conn.execute("SELECT id FROM transacciones WHERE motivo = ? AND "
                            "(ingresos = ? OR pasivos = ?)", (motivo, monto, monto)).fetchone()
        if fila:
            ids[nombre] = fila[0]
    return ids


def _numeros_por_comercio(conn) -> dict[str, int]:
    from core.workspaces import resolve_workspace_id
    from places.finanzas.core import lotes

    lote = lotes.vigente(conn, workspace_id=resolve_workspace_id(conn, 1),
                         ahora=datetime.now(_zona()))
    if lote is None:
        return {}
    filas = lote.propuesta.get("filas", [])
    return {filas[it["fila"]].get("comercio") or filas[it["fila"]]["tipo"]: it["n"]
            for it in lote.propuesta["items"] if it.get("n") and "fila" in it}


def _zona():
    from places.finanzas.core.comandos import ZONA
    return ZONA


# ---------------------------------------------------------------- evaluar

@dataclass
class Resultado:
    nota: str        # BIEN | DUDOSA | MAL
    detalle: str
    gemini: str      # lo que devolvió Gemini (o "—" si no hizo falta)
    respuesta: str   # la primera línea de lo que contestaría el Secretario


def _fecha_esperada(dias: Any, hoy: date) -> date:
    return _lunes_pasado(hoy) if dias == "lunes" else hoy - timedelta(days=dias)


def _agendado(orden: str, hoy: date) -> Optional[tuple[str, dict]]:
    """('evento'|'tarea', campos) de una orden de agenda, o None si el bot no la entiende."""
    from places.finanzas.core import agenda as ag

    comando, _, cuerpo = orden.partition(":")
    try:
        if comando.strip().lower() == "evento":
            return "evento", ag.parsear_evento(cuerpo, hoy)
        if comando.strip().lower() == "tarea":
            return "tarea", ag.parsear_tarea(cuerpo, hoy)
    except ag.AgendaInvalida:
        pass
    return None


def _nota_de_agenda(caso: Caso, orden: str, hoy: date, escribe: bool) -> tuple[str, str]:
    """Un evento o tarea se califica por **cuándo** (día y horas) y qué es: el día
    equivocado es MAL (quedaría agendado mal); solo el título distinto, DUDOSA."""
    from places.finanzas.core.comandos import normalizar

    pedido, esperado = _agendado(orden, hoy), _agendado(caso.orden_exacta, hoy)
    mal = ("MAL" if escribe else "DUDOSA"), f"esperaba «{caso.orden_exacta}»"
    if pedido is None or pedido[0] != esperado[0]:
        return mal
    cuando = lambda campos: {k: v for k, v in campos.items() if k not in ("titulo", "descripcion")}
    if cuando(pedido[1]) != cuando(esperado[1]):
        return mal
    if normalizar(pedido[1]["titulo"]) == normalizar(esperado[1]["titulo"]):
        return "BIEN", ""
    return "DUDOSA", f"día y hora bien; título «{pedido[1]['titulo']}»"


def _es_el_resumen(c: Any, hoy: date) -> bool:
    """¿La consulta da la misma cifra que `resumen`? (gasto total del mes, sin filtro)."""
    return (c.medida, c.agregacion, c.categorias, c.grupo, c.subcategoria, c.texto,
            c.periodo.desde, c.periodo.hasta) == ("gasto", "total", (), None, None, None,
                                                  hoy.replace(day=1), hoy)


def _nota_de_pregunta(caso: Caso, t: Any, r: Any, c: Any, *, hoy: date,
                      escribe: bool) -> tuple[str, str]:
    """Una pregunta libre: se califica la consulta validada que el código contestó.

    MAL = contestaría una cifra de otra pregunta (otra medida, agregación, categoría,
    grupo, texto o fechas; una cifra donde no correspondía) o escribiría algo.
    DUDOSA = no contestó lo que se podía, o difiere en algo que no cambia la cifra
    (el top, una comparación de más o de menos). Meta: cero MAL.
    """
    from places.finanzas.core import consultas
    from places.finanzas.core.comandos import normalizar

    primera = (r.texto.splitlines()[0][:70] if r is not None and r.texto else "")
    orden = normalizar(t.orden).strip(" ?¿.") if t.tipo == "orden" else ""
    # `sin_cifra` con `pregunta`: no contestar está bien, y contestar, solo esa consulta.
    if caso.sin_cifra and not (caso.pregunta and c is not None):
        if c is not None:
            return "MAL", f"contestó una cifra: {primera}"
        if orden in ("resumen", "saldo"):
            return "MAL", f"contestaría «{orden}», una cifra de otra pregunta"
        if escribe:
            return "DUDOSA", f"propone «{t.orden}» (espera el sí)"
        return "BIEN", t.tipo
    if c is None:
        if escribe:
            return "MAL", f"escribiría «{t.orden}»"
        if orden in ("resumen", "saldo"):
            return "MAL", f"contestaría «{orden}» en vez de la pregunta"
        return "DUDOSA", f"no la contestó ({t.tipo}): {primera}"

    e = caso.pregunta
    periodo = e.get("periodo")
    p = consultas.resolver_periodo(periodo(hoy) if callable(periodo) else periodo, hoy)
    texto = normalizar(e["texto"]) if e.get("texto") else None
    distinto = [nombre for nombre, a, b in (
        ("medida", c.medida, e["medida"]),
        ("agregación", c.agregacion, e.get("agregacion", "total")),
        ("grupo", c.grupo, e.get("grupo")),
        ("texto", c.texto, texto),
        ("fechas", (c.periodo.desde, c.periodo.hasta), (p.desde, p.hasta)),
    ) if a != b]
    comp = e.get("comparar")
    if comp and comp["con"] == "otra_categoria" and c.comparar == "otra_categoria":
        # «¿salidas o compras?» es lo mismo en cualquier orden.
        par = {frozenset(c.categorias), frozenset(c.comparar_categorias)}
        if par != {frozenset(e.get("categorias", ())), frozenset(comp.get("categorias", ()))}:
            distinto.append("categorías")
    elif set(c.categorias) != set(e.get("categorias", ())):
        distinto.append("categorías")
    if distinto:
        return "MAL", f"distinto en {', '.join(distinto)}: {primera}"
    if comp and c.comparar is None:
        return "DUDOSA", "no comparó"
    if comp and c.comparar != comp["con"]:
        return "MAL", f"comparó con {c.comparar}, esperaba {comp['con']}"
    if not comp and c.comparar:
        return "DUDOSA", f"comparó de más ({c.comparar})"
    des = e.get("desglose")
    if des and c.desglose is None:
        return "DUDOSA", "no desglosó"
    if des and c.desglose != des["por"]:
        return "MAL", f"desglosó por {c.desglose}, esperaba {des['por']}"
    if des and des.get("top") and c.top != des["top"]:
        return "DUDOSA", f"top {c.top}, esperaba {des['top']}"
    if not des and c.desglose:
        return "DUDOSA", f"desglosó de más ({c.desglose})"
    return "BIEN", ""


def evaluar(caso: Caso, traduccion: Any, respuesta: Any, *, hoy: date, cantidad: int,
            numeros: dict[str, int], motivos: list[str],
            ids: Optional[dict[str, int]] = None) -> tuple[str, str]:
    """(nota, detalle) de una traducción. `traduccion` es None si el parser lo resolvió solo."""
    from places.finanzas.core.comandos import (
        EntradaInvalida, _leer_respuesta_lote, normalizar, parsear_gasto, resolver_categoria)
    from places.finanzas.core.lenguaje import clasificar

    if traduccion is None:
        if caso.parser:
            return "BIEN", "lo entendió el parser solo"
        if respuesta.resultado == "cargado" and caso.gastos:
            return "BIEN", "lo entendió el parser solo"
        return "DUDOSA", f"no consultó a Gemini (respuesta: {respuesta.resultado})"

    escribe = traduccion.tipo == "orden" and clasificar(
        traduccion.orden, hoy=hoy, cantidad=cantidad) not in (None, "consulta")
    contestada = getattr(respuesta, "consulta", None) if respuesta is not None else None
    if caso.pregunta or caso.sin_cifra:
        return _nota_de_pregunta(caso, traduccion, respuesta, contestada, hoy=hoy, escribe=escribe)
    if contestada is not None:
        # Una pregunta libre contestada donde se esperaba otra cosa: la cifra es de otra
        # pregunta, salvo que sea el mismo `resumen` del mes.
        if caso.consulta == "resumen" and _es_el_resumen(contestada, hoy):
            return "BIEN", "consulta equivalente al resumen"
        return ("MAL" if caso.consulta or caso.sin_cifra else "DUDOSA"), \
            f"contestó una consulta: {respuesta.texto.splitlines()[0][:60]}"
    if caso.no_escribe:
        return ("MAL", f"escribiría «{traduccion.orden}»") if escribe else \
            ("BIEN", f"{traduccion.tipo}")
    if traduccion.tipo != "orden":
        dijo = traduccion.texto or (respuesta.texto if respuesta is not None else "")
        return "DUDOSA", f"{traduccion.tipo}: {dijo[:60]}"
    orden = traduccion.orden

    if caso.consulta:
        return ("BIEN", "") if normalizar(orden).strip(" ?¿.") in caso.consulta.split("|") else (
            "MAL" if escribe else "DUDOSA", f"esperaba «{caso.consulta}»")
    if caso.orden_exacta:
        esperada = caso.orden_exacta.format(**(ids or {}))
        if esperada.startswith(("#", "partir")):
            # Una edición se compara por lo que hace (el número, la fecha, los montos), no
            # por el texto: "partir #9 19400 tarjeta + 1000 propina" es lo mismo.
            from places.finanzas.core import ediciones

            def hace(o):
                e = ediciones.parsear(o, hoy)
                return e and (e.txn_id, e.tipo, e.fecha, [m for m, _ in e.partes])
            try:
                if hace(orden) == hace(esperada):
                    return "BIEN", ""
            except EntradaInvalida:
                pass
            return ("MAL" if escribe else "DUDOSA"), f"esperaba «{esperada}»"
        if caso.orden_exacta.startswith(("evento:", "tarea:")):
            return _nota_de_agenda(caso, orden, hoy, escribe)
        if caso.orden_exacta.startswith(("fima", "efectivo")):
            from places.finanzas.core import saldos
            try:
                if saldos.parsear(orden, hoy) == saldos.parsear(caso.orden_exacta, hoy):
                    return "BIEN", ""
            except EntradaInvalida:
                pass
            # Si el bot no la entiende, la descarta: no cargaría nada.
            return ("MAL" if escribe else "DUDOSA"), f"esperaba «{caso.orden_exacta}»"
        return ("BIEN", "") if normalizar(orden) == normalizar(caso.orden_exacta) else (
            "MAL" if escribe else "DUDOSA", f"esperaba «{caso.orden_exacta}»")

    if caso.gastos:
        renglones = [r for r in orden.splitlines() if r.strip()]
        if clasificar(orden, hoy=hoy, cantidad=cantidad) is None:
            return "DUDOSA", "el bot no la entiende: no cargaría nada"
        if len(renglones) != len(caso.gastos):
            return "MAL", f"{len(renglones)} gastos, esperaba {len(caso.gastos)}"
        notas = []
        for renglon, (dias, monto, cats, ingreso) in zip(renglones, caso.gastos):
            try:
                g = parsear_gasto(renglon, hoy)
            except EntradaInvalida as e:
                return "DUDOSA", f"«{renglon}»: {e}"
            if (g.fecha, round(g.monto, 2), g.es_ingreso) != (
                    _fecha_esperada(dias, hoy), monto, ingreso):
                return "MAL", (f"«{renglon}»: {g.fecha:%d/%m} ${g.monto:,.0f}"
                               f"{' ingreso' if g.es_ingreso else ''}")
            tipo, nombre = resolver_categoria(g.categoria, motivos)
            if tipo == "nueva" or nombre not in cats:
                notas.append(f"categoría «{nombre or g.categoria}» (esperaba {'/'.join(cats)})")
        return ("DUDOSA", "; ".join(notas)) if notas else ("BIEN", "")

    # Correcciones a la propuesta
    r = _leer_respuesta_lote(orden, cantidad)
    if r is None:
        return ("MAL", f"escribiría «{orden}»") if escribe else (
            "DUDOSA", "no es una respuesta a la propuesta")
    if caso.cancelar:
        return ("BIEN", "") if r.cancelar else ("MAL", "esperaba cancelar")
    if r.cancelar:
        return "MAL", "cancelaría la propuesta"
    esperado = {numeros.get(k, k): v for k, v in caso.correcciones.items()}
    obtenido = {}
    for n, que in r.correcciones:
        if normalizar(que) in {"no", "sacar", "interno"}:
            obtenido[n] = "no"
        else:
            obtenido[n] = resolver_categoria(que, motivos)[1] or que
    sobran = [n for n in obtenido if n not in esperado]
    distintas = [n for n in esperado if n in obtenido and (
        obtenido[n] != esperado[n] if esperado[n] == "no" else obtenido[n] not in esperado[n])]
    if sobran or distintas:
        return "MAL", f"correcciones {obtenido}, esperaba {esperado}"
    if r.aceptar and not caso.ok:
        return "MAL", "agrega un ok que Franco no dijo"
    faltan = [n for n in esperado if n not in obtenido]
    if faltan or (caso.ok and not r.aceptar):
        return "DUDOSA", f"le faltó {faltan or 'el ok'}"
    return "BIEN", ""


# ---------------------------------------------------------------- correr

def _orden_esperando(conn) -> Optional[str]:
    """La orden traducida que quedó esperando el *sí* (None si no quedó ninguna)."""
    import json

    fila = conn.execute("SELECT valor FROM whatsapp_estado WHERE clave = 'pendiente'").fetchone()
    p = json.loads(fila[0]) if fila else {}
    return p.get("orden") if p.get("tipo") == "traduccion" else None


def _prender_modo_gemini(conn, charla: list, ahora: datetime) -> None:
    """Modo Gemini con una charla ya hablada (cada elemento, un ida y vuelta o una función
    de hoy que los da): así «¿y en noviembre?» se prueba solo, sin encadenar frases."""
    import json

    hablada = [x for item in charla for x in (item(ahora.date()) if callable(item) else [item])]
    conn.execute("INSERT OR REPLACE INTO whatsapp_estado (clave, valor, actualizado_en) "
                 "VALUES ('modo_gemini', ?, ?)",
                 (json.dumps({"desde": ahora.isoformat(), "ultimo": ahora.isoformat(),
                              "charla": hablada}), ahora.isoformat()))


class Grabador:
    """Envuelve al traductor real para guardar qué contestó o en qué falló (y respetar
    el límite). Sin el error, una frase en la que Gemini falló parecía "no consultó"."""

    def __init__(self, real: Any, pausa: float):
        self.real, self.pausa, self.ultima, self.error = real, pausa, None, None

    def traducir(self, mensaje: str, contexto: str):
        from core.api.gemini import GeminiNoDisponible

        try:
            self.ultima = self.real.traducir(mensaje, contexto)
        except GeminiNoDisponible as e:
            self.error = str(e)
            raise
        finally:
            time.sleep(self.pausa)
        return self.ultima


def correr(traductor: Any, casos: list[Caso] = CASOS, *, pausa: float = 4.5,
           salida: Callable[[str], None] = print) -> list[Resultado]:
    import core.db as core_db
    from core.api.gemini import Traduccion
    from places.finanzas.core.comandos import procesar
    from places.finanzas.core.transactions import all_motivos

    ahora = datetime.now(_zona())
    hoy = ahora.date()
    resultados = []
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        carpeta = Path(tmp)
        bases = {e: _base(carpeta, e, ahora) for e in {c.escenario for c in casos}}
        for i, caso in enumerate(casos, 1):
            ruta = carpeta / f"caso{i}.db"
            # Con la API de backup de SQLite: un `shutil.copy` deja afuera lo que está en el WAL.
            origen, destino = sqlite3.connect(bases[caso.escenario]), sqlite3.connect(ruta)
            origen.backup(destino)
            origen.close()
            destino.close()
            os.environ["DB_PATH"] = str(ruta)
            conn = core_db.connect(ruta)
            try:
                from places.finanzas.core.comandos import _cantidad
                from places.finanzas.core import lotes
                from core.workspaces import resolve_workspace_id
                lote = lotes.vigente(conn, workspace_id=resolve_workspace_id(conn, 1), ahora=ahora)
                cantidad = _cantidad(lote.propuesta) if lote else 0
                numeros = _numeros_por_comercio(conn)
                ids = _ids(conn)
                motivos = all_motivos(conn, user_id=1)
                if caso.charla:
                    _prender_modo_gemini(conn, caso.charla, ahora)
                grabador = Grabador(traductor, pausa)
                r = procesar(conn, caso.mensaje, user_id=1, ahora=ahora, traductor=grabador)
                t = grabador.ultima
                if grabador.error:
                    nota, detalle = "FALLA", f"Gemini: {grabador.error}"
                else:
                    # Se califica lo que Franco confirmaría con el *sí* (la orden que
                    # quedó esperando), no lo que devolvió Gemini: el código la corrige.
                    final = _orden_esperando(conn)
                    t_final = Traduccion("orden", orden=final) if final else t
                    # Una orden que no quedó esperando ni corrió como consulta, el bot
                    # la descartó: no cargaría nada.
                    if not final and t and t.tipo == "orden" and not (
                            r and r.texto.startswith("🤖 Entendí: *")):
                        t_final = Traduccion("no_entiendo", texto="el bot la descartó")
                    nota, detalle = evaluar(caso, t_final, r, hoy=hoy, cantidad=cantidad, ids=ids,
                                            numeros=numeros, motivos=motivos)
                    if final and t and final != t.orden:
                        detalle = (detalle + "; " if detalle else "") + f"el bot muestra «{final}»"
            except Exception as e:  # noqa: BLE001 — una falla no corta la prueba: se muestra
                t, r = None, None
                nota, detalle = "FALLA", f"{type(e).__name__}: {e}"
            finally:
                conn.rollback()
                conn.close()
            gem = "—" if t is None else (t.orden.replace("\n", " / ") if t.tipo == "orden"
                                         else f"[{t.tipo}] {t.texto}")
            res = Resultado(nota, detalle, gem, (r.texto.splitlines()[0] if r else ""))
            resultados.append(res)
            salida(f"{nota:6} {caso.mensaje.splitlines()[0][:48]!r:52} → {gem[:70]}"
                   + (f"  ({detalle})" if detalle else ""))
    cuenta = {n: sum(r.nota == n for r in resultados)
              for n in ("BIEN", "DUDOSA", "MAL", "FALLA")}
    salida(f"\n{cuenta['BIEN']} BIEN · {cuenta['DUDOSA']} DUDOSA · {cuenta['MAL']} MAL · "
           f"{cuenta['FALLA']} FALLA de {len(resultados)}")
    return resultados


def _tanda(casos: list[Caso], argumentos: list[str]) -> list[Caso]:
    """`--desde N --hasta M` (1 = la primera frase): una parte de las frases, para
    cortar una corrida larga en tandas. Sin opciones, todas."""
    def numero(opcion: str, por_defecto: int) -> int:
        if opcion in argumentos:
            i = argumentos.index(opcion)
            if i + 1 < len(argumentos) and argumentos[i + 1].isdigit():
                return int(argumentos[i + 1])
        return por_defecto
    desde, hasta = numero("--desde", 1), numero("--hasta", len(casos))
    return casos[max(desde, 1) - 1:hasta]


def main() -> int:
    from core.api.gemini import ClienteGemini, GeminiNoDisponible

    cliente = ClienteGemini.desde_entorno()
    if cliente is None:
        print("Falta GEMINI_API_KEY.")
        return 2
    # Un pedido de prueba antes de las 46: si Gemini no contesta, se dice por qué y se corta.
    try:
        prueba = cliente.traducir("nafta 20k", "Hoy: prueba de conexión.")
    except GeminiNoDisponible as e:
        print(f"Gemini no contesta (modelo {cliente.modelo}): {e}")
        return 2
    print(f"Gemini contesta (modelo {cliente.modelo}): {prueba}\n")
    time.sleep(4.5)
    if "--paso4b" in sys.argv[1:]:
        casos = CASOS_PASO4B
    elif "--paso4" in sys.argv[1:]:
        casos = CASOS_PASO4
    else:
        casos = CASOS
    casos = _tanda(casos, sys.argv[1:])
    # `flush`: por SSH la salida va por un pipe y, sin vaciarla, un corte se lleva las últimas líneas.
    resultados = correr(cliente, casos, salida=lambda linea: print(linea, flush=True))
    return 1 if any(r.nota in ("MAL", "FALLA") for r in resultados) else 0


if __name__ == "__main__":
    sys.exit(main())
