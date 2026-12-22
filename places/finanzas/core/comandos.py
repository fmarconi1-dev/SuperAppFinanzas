"""Comandos de WhatsApp: texto que manda Franco → respuesta (Fase A, ADR-0008).

**Puro y sin red.** Recibe el texto, una conexión y el usuario, y devuelve qué
contestar. Quién mandó el mensaje, la firma de Meta y el envío viven en
`core/api/`; acá no se sabe nada de WhatsApp, así que el día que el canal sea
otro (Telegram), este archivo no cambia.

Formato de una carga (separadores `,` `;` `|`, o espacio entre monto y
categoría):

    [fecha], monto, categoría[, comentario]

Ejemplos: ``2500, super`` · ``13/10; 18.000 | nafta | YPF`` · ``+350000 sueldo``.

Reglas que no se negocian:

* **Nunca se carga a ciegas.** Un monto ambiguo, una fecha imposible o una
  categoría dudosa se repregunta; no se adivina.
* **`user_id` explícito en todas las llamadas.** Esto corre en un hilo del
  servidor HTTP, donde los contextvars de usuario y workspace arrancan vacíos.
* **"Hoy" es hoy en Buenos Aires**, nunca en la zona del servidor (Fly corre
  en UTC: a las 22:00 de acá allá ya es mañana).
"""

from __future__ import annotations

import difflib
import json
import re
import sqlite3
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

from core.api.archivos import ArchivoRecibido
from core.api.google import AgendaNoDisponible, AgendaRechazo
from core.context import marcar_estado_del_canal, prefijo_estado_del_canal, soltar_estado_del_canal
from core.db import backup_db
from core.workspaces import resolve_workspace_id
from places.finanzas.core import agenda as ag
from places.finanzas.core import balances
from places.finanzas.core import lotes
from places.finanzas.core import saldos

from places.finanzas.core.transactions import (
    all_motivos,
    delete_transaction,
    get_transaction,
    insertar_sin_backup,
    list_recent,
)

ZONA = ZoneInfo("America/Argentina/Buenos_Aires")

#: Un gasto esperando "sí" o "no" deja de valer a los 10 minutos.
VIGENCIA_PENDIENTE = timedelta(minutes=10)
#: `deshacer` solo alcanza lo cargado por WhatsApp en las últimas 24 h.
VENTANA_DESHACER = timedelta(hours=24)
#: Una fecha sin año más adelante que esto se toma como del año pasado.
DIAS_SALTO_DE_ANIO = 180
#: Parecido mínimo (difflib) para proponer una categoría existente.
CORTE_PARECIDO = 0.75

AYUDA = (
    "*Cómo cargar*\n"
    "monto, categoría[, comentario]\n"
    "  • 2500, super\n"
    "  • 13/10, 18.000, nafta, YPF ruta 2\n"
    "  • ayer; 4500 | farmacia\n"
    "  • +350000, sueldo  (el + es ingreso)\n"
    "Montos: 25.000 · 2500,50 · $25.000 · 25k\n"
    "Cuentas: 100-50 · 3x2.500 · 12.000/3 · 1500+800\n"
    "Fechas: hoy · ayer · 13/10 · 13/10/2026\n"
    "Varios gastos: uno por renglón en el mismo mensaje; te los muestro\n"
    "  y los cargo todos juntos con tu *ok*\n\n"
    "*Agenda*\n"
    "  • evento: viernes, 15:00, 16:00, Dentista\n"
    "  • evento: 20/10, Cumple de Juan  (todo el día)\n"
    "  • tarea: 25/10, Pagar seguro  ·  tarea: Llamar al contador\n"
    "  • agenda — eventos de la semana y tareas pendientes\n"
    "  • balances — quiénes presentan balance esta semana (el domingo\n"
    "    a la noche te llega solo); contestás *1 3 7*, tickers o *todas*\n\n"
    "*Corregir lo cargado* (el número sale en la confirmación: #505)\n"
    "  • #505 fecha 02/11 — le cambia la fecha\n"
    "  • partir #511 19400 + 1000 propina — lo parte en gastos que suman lo mismo\n\n"
    "*Gemini*\n"
    "  • hola gemini — me escribís como te salga y me acuerdo de la charla\n"
    "  • chau gemini — vuelvo al formato de siempre (se apaga solo a los 30 min)\n"
    "  • preguntas: «¿cuánto gasté en salidas en noviembre?», «¿en qué gasto más?»,\n"
    "    «¿gasté más este mes que el pasado?» — te digo cómo lo entendí y la cifra\n\n"
    "*Comandos*\n"
    "  • resumen — gastos e ingresos del mes\n"
    "  • controles — cobros repetidos, servicios que aumentaron y cargos del banco\n"
    "  • fima 512.300 efectivo 98.000 — tus saldos, para el ajuste\n"
    "    (el extracto de la caja y el resumen de la tarjeta, mandalos como archivo)\n"
    "  • deshacer — borra lo último que cargaste por acá (si fueron\n"
    "    varios juntos, los borra a todos)\n"
    "  • ayuda — este mensaje"
)

#: "va" (Franco, 2/11/2026: contestó *va* a una propuesta y se rechazó).
SI = {"si", "sí", "s", "dale", "ok", "okay", "yes", "correcto", "listo", "va"}
NO = {"no", "n", "nop", "cancelar", "cancela"}
DESHACER = {"deshacer", "borrar ultimo", "borra ultimo"}


@dataclass
class Respuesta:
    """Lo que hay que contestar y qué pasó, para registrarlo."""

    texto: str
    #: cargado | lote (varios gastos aplicados juntos) | consulta | pendiente |
    #: deshecho | rechazado | error | agendado | archivo (llegó un archivo)
    resultado: str
    transaccion_id: Optional[int] = None
    #: El parser no lo entendió (o leyó una categoría nueva): con un traductor
    #: (Fase E, ADR-0012), `procesar` le pide a Gemini la orden.
    entender: bool = False
    #: La consulta cerrada que se contestó (`consultas.Consulta`), si fue una pregunta
    #: libre (Fase E, paso 4, parte 2): la mira `scripts/probar_lenguaje.py`.
    consulta: Optional[Any] = None


@dataclass
class Gasto:
    fecha: date
    monto: float
    es_ingreso: bool
    categoria: str
    comentario: Optional[str] = None
    #: La cuenta tal como la escribió Franco ("100-50"), si el monto era una.
    cuenta: Optional[str] = None

    @property
    def bruto(self) -> Optional[float]:
        """Lo que salió en el momento, si el monto era una cuenta (`bruto_de_cuenta`)."""
        return bruto_de_cuenta(self.cuenta) if self.cuenta else None


class EntradaInvalida(ValueError):
    """El mensaje no se puede cargar tal como está. El texto va a Franco."""


def ahora_ar() -> datetime:
    return datetime.now(ZONA)


# ---------------------------------------------------------------------------
# Montos
# ---------------------------------------------------------------------------

_RE_MILES = re.compile(r"^\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?$")
_RE_SIMPLE = re.compile(r"^\d+(?:,\d{1,2})?$")
_RE_K = re.compile(r"^(\d+(?:,\d{1,3})?)k$")
_RE_PUNTO_DECIMAL = re.compile(r"^\d+\.\d{1,2}$")


#: Signos de cuenta que se aceptan en el monto, con sus equivalentes del
#: teclado del celular (× ÷ − y la "x" de "3x2.500").
_OPERADORES = {"+": "+", "-": "-", "−": "-", "*": "*", "x": "*", "×": "*",
               "/": "/", "÷": "/"}
_RE_OPERADOR = re.compile(r"\s*([-+*/x×÷−])\s*", re.IGNORECASE)


def parsear_monto(crudo: str) -> float:
    """Monto tipeado en el celular: un número o una **cuenta** con + − × ÷.

    Cada número sigue las reglas de `_numero` (formato argentino, estricto).
    La cuenta respeta la precedencia de siempre (× y ÷ antes que + y −):
    ``100-50`` = 50 · ``3x2.500`` = 7.500 · ``1000+500*2`` = 2.000.
    Solo números y esos signos: no se evalúa texto libre. Un resultado de
    cero o negativo, o una división por cero, se rechazan.
    """
    partes = _RE_OPERADOR.split(crudo.strip())
    if len(partes) == 1:
        valor = _numero(partes[0])
    else:
        if len(partes) % 2 == 0 or any(not partes[i].strip() for i in range(0, len(partes), 2)):
            raise EntradaInvalida(f"No entendí la cuenta «{crudo.strip()}».")
        terminos = [_numero(partes[0])]
        sumas: list[str] = []
        for i in range(1, len(partes), 2):
            op, n = _OPERADORES[partes[i].lower()], _numero(partes[i + 1])
            if op == "*":
                terminos[-1] *= n
            elif op == "/":
                if n == 0:
                    raise EntradaInvalida(f"La cuenta «{crudo.strip()}» divide por cero.")
                terminos[-1] /= n
            else:
                sumas.append(op)
                terminos.append(n)
        valor = terminos[0]
        for op, n in zip(sumas, terminos[1:]):
            valor = valor + n if op == "+" else valor - n

    valor = round(valor, 2)
    if valor <= 0:
        if len(partes) > 1:
            raise EntradaInvalida(
                f"La cuenta «{crudo.strip()}» da {valor:g}: el monto tiene que ser mayor que cero.")
        raise EntradaInvalida("El monto tiene que ser mayor que cero.")
    return valor


def bruto_de_cuenta(cuenta: str) -> float:
    """Lo que Franco pagó en el momento, antes de que le devuelvan (ADR-0009 §4).

    Regla (aprobada por Franco el 19/10/2026): lo que está **antes del primer
    −**, con cada división reemplazada por su dividendo.

    * ``150000-25000*5`` → 150.000 (se carga 25.000: cinco le devolvieron)
    * ``100-50`` → 100 · ``12.000/3`` → 12.000 (pagó todo y lo dividen entre 3)
    * ``3x2.500`` → 7.500 · ``2500+1500`` → 4.000 (nadie devuelve nada)
    * ``1000+500*2-300`` → 2.000

    La conciliación lo usa para reconocer las devoluciones y para descontar
    del efectivo lo que salió de verdad. Es función pura de la cuenta
    guardada: sirve igual para un gasto de hoy que para releer un mensaje viejo.
    """
    partes = _RE_OPERADOR.split(cuenta.strip())
    terminos = [_numero(partes[0])]
    for i in range(1, len(partes), 2):
        op, n = _OPERADORES[partes[i].lower()], _numero(partes[i + 1])
        if op == "-":
            break
        if op == "*":
            terminos[-1] *= n
        elif op == "+":
            terminos.append(n)
        # "/": el dividendo es lo que se pagó; la división es el reparto.
    return round(sum(terminos), 2)


def _numero(crudo: str) -> float:
    """Un número tipeado en el celular, en formato argentino. Estricto a propósito.

    * Punto: solo miles, en grupos de 3 (``25.000``, ``1.250.000``).
    * Coma: decimal (``2500,50``).
    * ``$`` adelante y ``k`` atrás son opcionales (``25k`` = 25.000).
    * ``2500.50`` es **ambiguo** (¿2.500,50 o 250.050?): se repregunta.

    No se reusa `parsers.parse_currency_estricto`: borra todos los puntos,
    así que ``1.5`` daría 15. Sirve para el CSV, no para un mensaje.
    """
    s = crudo.strip().lower().replace(" ", "")
    s = s.removeprefix("ars").removeprefix("$")
    if not s:
        raise EntradaInvalida("Falta el monto.")

    if m := _RE_K.match(s):
        valor = float(m.group(1).replace(",", ".")) * 1000
    elif _RE_MILES.match(s):
        valor = float(s.replace(".", "").replace(",", "."))
    elif _RE_SIMPLE.match(s):
        valor = float(s.replace(",", "."))
    elif _RE_PUNTO_DECIMAL.match(s):
        entero, dec = s.split(".")
        raise EntradaInvalida(
            f"No sé si «{crudo.strip()}» es {entero},{dec} o {entero}{dec}. "
            f"Mandalo con coma para los centavos ({entero},{dec}) o sin separador."
        )
    else:
        raise EntradaInvalida(f"No entendí el monto «{crudo.strip()}».")
    return valor


# ---------------------------------------------------------------------------
# Fechas
# ---------------------------------------------------------------------------

_RE_FECHA_INICIO = re.compile(
    r"^\s*(hoy|ayer|\d{1,2}/\d{1,2}(?:/\d{2,4})?|\d{4}-\d{1,2}-\d{1,2})\s*(?:[,;|]\s*|\s+)",
    re.IGNORECASE,
)


def parsear_fecha(crudo: str, hoy: date) -> date:
    """``hoy``, ``ayer``, ``DD/MM``, ``DD/MM/AA``, ``DD/MM/AAAA`` o ``AAAA-MM-DD``.

    Sin año: el año actual, salvo que la fecha quede **lejos** en el futuro
    (más de `DIAS_SALTO_DE_ANIO`): un ``28/12`` cargado el 2 de enero es del
    año pasado. Una fecha apenas futura (``20/10`` cargado el 15/10) es un
    error de tipeo y se rechaza: pasarla al año anterior la escondería del
    `resumen` del mes sin que Franco se entere.
    """
    s = crudo.strip().lower()
    if s == "hoy":
        return hoy
    if s == "ayer":
        return hoy - timedelta(days=1)
    try:
        if "-" in s:
            a, m, d = (int(x) for x in s.split("-"))
            f = date(a, m, d)
        else:
            partes = [int(x) for x in s.split("/")]
            d, m = partes[0], partes[1]
            if len(partes) == 3:
                a = partes[2] + 2000 if partes[2] < 100 else partes[2]
                f = date(a, m, d)
            else:
                f = date(hoy.year, m, d)
                if (f - hoy).days > DIAS_SALTO_DE_ANIO:
                    f = date(hoy.year - 1, m, d)
    except ValueError:
        raise EntradaInvalida(f"La fecha «{crudo.strip()}» no existe.") from None
    if f > hoy:
        raise EntradaInvalida(f"La fecha {f:%d/%m/%Y} está en el futuro.")
    return f


# ---------------------------------------------------------------------------
# El mensaje completo
# ---------------------------------------------------------------------------

# Monto al principio: signo opcional, $ opcional, dígitos/puntos/comas y k.
# Tiene que **terminar en dígito** (o k): si no, en "2500, super" la coma
# separadora quedaba pegada al monto ("2500,"). Con eso, en "2500,50, super"
# el monto es "2500,50" y la coma siguiente es el separador.
# Puede ser una **cuenta**: números unidos por + − × ÷ (con o sin espacios).
# Sin esto, "100 - 50, compras" tomaba $100 y la categoría "- 50".
_NUM = r"(?:ars)?\s*\$?\s*\d(?:[\d.,]*\d)?k?"
_RE_MONTO_INICIO = re.compile(
    rf"^\s*(?P<signo>\+)?\s*(?P<monto>{_NUM}(?:\s*[-+*/x×÷−]\s*{_NUM})*)"
    r"\s*(?:[,;|]\s*|\s+)(?P<resto>.+)$",
    re.IGNORECASE | re.DOTALL,
)
#: Una categoría tiene que tener al menos una letra y no empezar con un signo.
_RE_TIENE_LETRA = re.compile(r"[^\W\d_]")
_RE_SEPARADOR = re.compile(r"\s*[,;|]\s*")


def parsear_gasto(texto: str, hoy: date) -> Gasto:
    """Texto de una carga → `Gasto`. `EntradaInvalida` con el motivo si no se puede."""
    resto = texto.strip()
    fecha = hoy
    # Un "12/3" al principio es fecha **solo si después viene un monto**
    # ("12/3, 500, super"). Si no ("12/3, super"), es la cuenta 12 ÷ 3.
    m = _RE_FECHA_INICIO.match(resto)
    if m and _RE_MONTO_INICIO.match(resto[m.end():]):
        fecha = parsear_fecha(m.group(1), hoy)
        resto = resto[m.end():]

    m = _RE_MONTO_INICIO.match(resto)
    if not m:
        raise EntradaInvalida("No encontré monto y categoría.")
    crudo = m.group("monto")
    monto = parsear_monto(crudo)
    partes = [p for p in _RE_SEPARADOR.split(m.group("resto").strip()) if p]
    if not partes:
        raise EntradaInvalida("Falta la categoría.")
    categoria = " ".join(partes[0].split())
    if not _RE_TIENE_LETRA.search(categoria) or categoria[0] in "+-*/×÷−=":
        raise EntradaInvalida(f"«{categoria}» no parece una categoría.")
    comentario = ", ".join(partes[1:]) or None
    cuenta = "".join(crudo.split()) if _RE_OPERADOR.search(crudo) else None
    return Gasto(fecha=fecha, monto=monto, es_ingreso=bool(m.group("signo")),
                 categoria=categoria, comentario=comentario, cuenta=cuenta)


# ---------------------------------------------------------------------------
# Categorías
# ---------------------------------------------------------------------------

def normalizar(s: str) -> str:
    """Minúsculas, sin acentos y con espacios simples: "Café  Martínez" → "cafe martinez"."""
    sin_acentos = "".join(
        c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)
    )
    return " ".join(sin_acentos.lower().split())


def resolver_categoria(tipeada: str, existentes: list[str]) -> tuple[str, Optional[str]]:
    """('exacta', nombre) · ('parecida', sugerencia) · ('nueva', None).

    Parecida = un único motivo que empieza con lo tipeado (``super`` →
    Supermercado) o el más parecido según difflib por encima del corte.
    """
    t = normalizar(tipeada)
    por_norma = {normalizar(e): e for e in existentes}
    if t in por_norma:
        return "exacta", por_norma[t]
    if len(t) >= 3:
        prefijos = [e for n, e in por_norma.items() if n.startswith(t)]
        if len(prefijos) == 1:
            return "parecida", prefijos[0]
    cercanas = difflib.get_close_matches(t, list(por_norma), n=1, cutoff=CORTE_PARECIDO)
    if cercanas:
        return "parecida", por_norma[cercanas[0]]
    return "nueva", None


# ---------------------------------------------------------------------------
# Estado del canal (pendiente)
# ---------------------------------------------------------------------------

def _clave_estado(clave: str) -> str:
    """La clave de `whatsapp_estado` de quien está escribiendo. Para Franco, la de
    siempre (`pendiente`, `modo_gemini`); para otra persona en modo básico, con
    su prefijo `u<user_id>:` (ADR-0013). Sin esto, el *sí* de uno confirmaría el
    gasto que el otro dejó esperando."""
    return prefijo_estado_del_canal() + clave


def _leer_estado(conn: sqlite3.Connection, clave: str) -> Optional[str]:
    row = conn.execute("SELECT valor FROM whatsapp_estado WHERE clave = ?",
                       (_clave_estado(clave),)).fetchone()
    return row["valor"] if row else None


def guardar_estado(conn: sqlite3.Connection, clave: str, valor: str, ahora: datetime) -> None:
    conn.execute(
        "INSERT INTO whatsapp_estado (clave, valor, actualizado_en) VALUES (?, ?, ?) "
        "ON CONFLICT(clave) DO UPDATE SET valor = excluded.valor, "
        "actualizado_en = excluded.actualizado_en",
        (_clave_estado(clave), valor, ahora.isoformat()),
    )


def _borrar_estado(conn: sqlite3.Connection, clave: str) -> None:
    conn.execute("DELETE FROM whatsapp_estado WHERE clave = ?", (_clave_estado(clave),))


def _borrar_pendiente(conn: sqlite3.Connection) -> None:
    _borrar_estado(conn, "pendiente")


def _leer_pendiente(conn: sqlite3.Connection, ahora: datetime) -> Optional[dict]:
    crudo = _leer_estado(conn, "pendiente")
    if not crudo:
        return None
    p = json.loads(crudo)
    if ahora - datetime.fromisoformat(p["creado_en"]) > VIGENCIA_PENDIENTE:
        _borrar_pendiente(conn)
        return None
    return p


# ---------------------------------------------------------------------------
# Formato
# ---------------------------------------------------------------------------

def pesos(valor: float) -> str:
    """$2.500 · $2.500,50 — sin ",00" cuando no hay centavos."""
    s = f"{abs(valor):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    s = s.removesuffix(",00")
    return f"-${s}" if valor < 0 else f"${s}"


def _fecha_corta(f: date, hoy: date) -> str:
    """13/10, o 28/12/2025 si no es de este año: el año nunca queda implícito."""
    return f"{f:%d/%m}" if f.year == hoy.year else f"{f:%d/%m/%Y}"


def _confirmacion(txn_id: int, g: Gasto, categoria: str, hoy: date) -> str:
    linea = (f"✅ Cargado #{txn_id}: {pesos(g.monto)} en {categoria} "
             f"({_fecha_corta(g.fecha, hoy)})")
    if g.cuenta:
        linea += f" · {g.cuenta}"
    if g.es_ingreso:
        linea += " — ingreso"
    if g.comentario:
        linea += f"\n📝 {g.comentario}"
    return linea


# ---------------------------------------------------------------------------
# Entrada principal
# ---------------------------------------------------------------------------

def procesar(
    conn: sqlite3.Connection,
    texto: str,
    *,
    user_id: int,
    ahora: Optional[datetime] = None,
    agenda: Optional[Any] = None,
    id_mensaje: Optional[str] = None,
    cotizador: Optional[Any] = None,
    fuentes_balances: Optional[Any] = None,
    traductor: Optional[Any] = None,
    basico: bool = False,
) -> Respuesta:
    """Interpreta un mensaje de Franco y, si corresponde, escribe en la base.

    `agenda` es el cliente del Apps Script (`core.api.google.ClienteAgenda`),
    o None si no está configurado. `id_mensaje` (el wamid) viaja a Google como
    `id_solicitud`, para que un reintento de Meta no cree dos eventos.
    `cotizador` trae el dólar oficial de una fecha (`core.api.cotizaciones`),
    para los consumos en dólares de las tarjetas; llega inyectado (sin red acá).
    `fuentes_balances` trae el calendario de balances y el S&P 500
    (`core.api.balances_fuentes`), para el comando `balances`.
    `traductor` es el cliente de Gemini (`core.api.gemini.ClienteGemini`), o
    None: lo que el parser no entiende se le pide traducido a la gramática
    (`lenguaje.py`, ADR-0012) y corre solo con el *sí* de Franco.
    `basico=True` es otra persona con su propio Secretario (ADR-0013): solo
    gastos, `resumen`, `deshacer` y `ayuda`, sin agenda, balances, saldos ni
    Gemini (`_procesar_basico`); lo demás que llegue inyectado se ignora.
    """
    ahora = ahora or ahora_ar()
    if basico:
        return _procesar_basico(conn, texto, user_id=user_id, ahora=ahora,
                                id_mensaje=id_mensaje)

    def ejecutar(orden: str) -> Respuesta:
        # Una orden ya traducida (o confirmada) corre sin traductor: nunca en bucle.
        return procesar(conn, orden, user_id=user_id, ahora=ahora, agenda=agenda,
                        id_mensaje=id_mensaje, cotizador=cotizador,
                        fuentes_balances=fuentes_balances)

    def interpretar() -> Respuesta:
        return _interpretar(conn, texto, user_id=user_id, ahora=ahora, agenda=agenda,
                            id_mensaje=id_mensaje, cotizador=cotizador,
                            fuentes_balances=fuentes_balances, ejecutar=ejecutar)

    clave = normalizar(texto or "").strip(" .!¡?¿")
    if clave in ACTIVAR_GEMINI or clave in APAGAR_GEMINI:
        return _modo_gemini(conn, prender=clave in ACTIVAR_GEMINI, disponible=traductor is not None,
                            ahora=ahora)
    modo = _leer_modo_gemini(conn, ahora) if traductor is not None else None
    from places.finanzas.core import lenguaje  # diferido: lenguaje usa este módulo

    def entender(respaldo: Any) -> Respuesta:
        return lenguaje.entender(conn, (texto or "").strip(), traductor, respaldo=respaldo,
                                 ejecutar=ejecutar, user_id=user_id,
                                 wid=resolve_workspace_id(conn, user_id),
                                 hoy=ahora.astimezone(ZONA).date(), ahora=ahora,
                                 charla=modo["charla"] if modo else None)

    hoy = ahora.astimezone(ZONA).date()
    if modo and clave not in SI and clave not in NO and not lenguaje.lo_entiende_el_parser(
            conn, (texto or "").strip(), user_id=user_id,
            wid=resolve_workspace_id(conn, user_id), hoy=hoy, ahora=ahora):
        # Modo Gemini prendido: primero Gemini; el parser, si Gemini no ayuda. Lo que
        # ya está en la gramática va directo al parser (Gemini no contesta siempre igual).
        r = entender(interpretar)
    else:
        r = interpretar()
        if r.entender and traductor is not None and clave not in SI and clave not in NO:
            r = entender(r)
    if modo:
        _recordar_charla(conn, modo, texto or "", r.texto, ahora)
    return r


# ---------------------------------------------------------------------------
# Modo Gemini (Fase E, paso 3): "hola gemini" lo prende, "chau gemini" lo apaga
# ---------------------------------------------------------------------------

ACTIVAR_GEMINI = {"hola gemini", "activa gemini", "activar gemini", "prende gemini",
                  "prender gemini", "gemini on", "modo gemini", "encende gemini"}
APAGAR_GEMINI = {"chau gemini", "apaga gemini", "apagar gemini", "gemini off",
                 "basta gemini", "listo gemini"}
#: Sin mensajes por este tiempo, el modo se apaga solo (Franco no tiene que acordarse).
VIGENCIA_MODO_GEMINI = timedelta(minutes=30)
#: Cuántos ida y vuelta recuerda Gemini mientras el modo está prendido.
MEMORIA_CHARLA = 6


def _leer_modo_gemini(conn: sqlite3.Connection, ahora: datetime) -> Optional[dict]:
    crudo = _leer_estado(conn, "modo_gemini")
    if not crudo:
        return None
    modo = json.loads(crudo)
    if ahora - datetime.fromisoformat(modo["ultimo"]) > VIGENCIA_MODO_GEMINI:
        _borrar_estado(conn, "modo_gemini")
        return None
    return modo


def _recordar_charla(conn: sqlite3.Connection, modo: dict, mensaje: str, respuesta: str,
                     ahora: datetime) -> None:
    charla = (modo.get("charla") or []) + [{"franco": mensaje[:500],
                                            "secretario": respuesta[:800]}]
    guardar_estado(conn, "modo_gemini", json.dumps({
        **modo, "ultimo": ahora.isoformat(), "charla": charla[-MEMORIA_CHARLA:]}), ahora)


def _modo_gemini(conn: sqlite3.Connection, *, prender: bool, disponible: bool,
                 ahora: datetime) -> Respuesta:
    if not prender:
        _borrar_estado(conn, "modo_gemini")
        return Respuesta("🤖 Listo, apagué Gemini. Sigo con el formato de siempre (y si no "
                         "entiendo algo, le pregunto solo).", "consulta")
    if not disponible:
        return Respuesta("No puedo prender Gemini: no está configurado en el servidor.",
                         "rechazado")
    guardar_estado(conn, "modo_gemini", json.dumps({
        "desde": ahora.isoformat(), "ultimo": ahora.isoformat(), "charla": []}), ahora)
    return Respuesta(
        "🤖 Gemini prendido: escribime como te salga y me acuerdo de la charla. Por ejemplo:\n"
        "  • «los haberes del cema ponelos el 2/11»\n"
        "  • «el café de 20.400 fueron 19.400 con tarjeta y 1.000 de propina»\n"
        "  • «el de la ferretería es compras»\n"
        "Todo lo que cambie algo te lo muestro antes y espero tu *sí*. "
        "*chau gemini* lo apaga (o solo, a los 30 minutos sin mensajes).", "consulta")


# ---------------------------------------------------------------------------
# Modo básico (ADR-0013): otra persona con su propio Secretario
# ---------------------------------------------------------------------------

AYUDA_BASICA = (
    "*Cómo cargar*\n"
    "monto, categoría[, comentario]\n"
    "  • 2500, super\n"
    "  • 13/10, 18.000, nafta, YPF ruta 2\n"
    "  • ayer; 4500 | farmacia\n"
    "  • +350000, sueldo  (el + es ingreso)\n"
    "Montos: 25.000 · 2500,50 · $25.000 · 25k\n"
    "Cuentas: 100-50 · 3x2.500 · 12.000/3 · 1500+800\n"
    "Fechas: hoy · ayer · 13/10 · 13/10/2026\n"
    "Varios gastos: uno por renglón en el mismo mensaje; te los muestro\n"
    "  y los cargo todos juntos con tu *ok*\n"
    "Una categoría nueva te la pregunto antes de crearla. Queda como gasto\n"
    "  variable (o como ingreso, si llevaba +); la cambiás en la web, en\n"
    "  Finanzas → Configuración.\n\n"
    "*Comandos*\n"
    "  • resumen — gastos e ingresos del mes\n"
    "  • deshacer — borra lo último que cargaste por acá (si fueron\n"
    "    varios juntos, los borra a todos)\n"
    "  • ayuda — este mensaje"
)
NO_HABILITADO = ("Eso todavía no está habilitado para vos: por ahora cargo gastos e "
                 "ingresos, te doy el *resumen* y puedo *deshacer*. Mandá *ayuda* para ver "
                 "cómo.")


def _procesar_basico(conn: sqlite3.Connection, texto: str, *, user_id: int, ahora: datetime,
                     id_mensaje: Optional[str]) -> Respuesta:
    """Modo básico: **lista de lo permitido**, no el parser de Franco con cosas apagadas.

    Lo que no está acá contesta `NO_HABILITADO` sin escribir nada. Su estado
    (`pendiente`) va con su propio prefijo, y lo nuevo que carga queda con
    categoría (`_categorizar_lo_nuevo`) para que su `resumen` no dé $0.
    """
    marca = marcar_estado_del_canal(f"u{user_id}:")
    try:
        r = _interpretar_basico(conn, texto, user_id=user_id, ahora=ahora, id_mensaje=id_mensaje)
    finally:
        soltar_estado_del_canal(marca)
    if r.resultado in ("cargado", "lote"):
        _categorizar_lo_nuevo(conn, user_id)
    return r


def _interpretar_basico(conn: sqlite3.Connection, texto: str, *, user_id: int,
                        ahora: datetime, id_mensaje: Optional[str]) -> Respuesta:
    hoy = ahora.astimezone(ZONA).date()
    limpio = (texto or "").strip()
    clave = normalizar(limpio).strip(" .!¡?¿")

    pendiente = _leer_pendiente(conn, ahora)
    if pendiente and pendiente.get("tipo") != "traduccion" and (clave in SI or clave in NO):
        return _responder_pendiente(conn, pendiente, clave in SI, user_id, hoy, ahora)
    if pendiente:
        _borrar_pendiente(conn)

    wid = resolve_workspace_id(conn, user_id)
    lote = lotes.vigente(conn, workspace_id=wid, ahora=ahora)
    # Solo la propuesta de varios gastos: las demás (extracto, resumen, foto,
    # saldos) no se le pueden armar en este modo.
    if lote and lote.propuesta.get("tipo") is None and (
            respuesta_lote := _leer_respuesta_lote(limpio, _cantidad(lote.propuesta))):
        return _responder_lote(conn, lote, respuesta_lote, user_id, ahora, hoy)

    if not limpio:
        return Respuesta("No recibí texto. Mandá *ayuda* para ver cómo cargar.", "rechazado")
    if clave in {"ayuda", "help", "comandos", "hola"}:
        return Respuesta(AYUDA_BASICA, "consulta")
    if clave in {"resumen", "saldo"}:
        return Respuesta(resumen_mes(conn, user_id=user_id, hoy=hoy, con_saldo=False),
                         "consulta")
    if clave in DESHACER:
        return deshacer(conn, user_id=user_id, ahora=ahora, id_mensaje=id_mensaje)
    if clave in SI or clave in NO:
        return Respuesta("No tengo nada pendiente de confirmar.", "rechazado")
    if _no_habilitado(limpio, clave, hoy):
        return Respuesta(NO_HABILITADO, "rechazado")

    renglones = [r.strip() for r in limpio.splitlines() if r.strip()]
    if len(renglones) >= 2 and _RE_EMPIEZA_COMO_GASTO.match(renglones[0]):
        return _proponer_varios(conn, renglones, user_id, wid, ahora, hoy)
    try:
        g = parsear_gasto(limpio, hoy)
    except EntradaInvalida as e:
        return Respuesta(f"⚠️ {e}\n\nMandá *ayuda* para ver los formatos.", "rechazado")
    return _cargar_gasto(conn, g, user_id, ahora, hoy)


def _no_habilitado(limpio: str, clave: str, hoy: date) -> bool:
    """¿Es una orden de Franco (agenda, balances, saldos, Gemini, correcciones)?

    Se mira **antes** de leerlo como gasto, en el mismo orden que el parser de
    Franco: si no, «fima 500 efectivo 20» se tomaría por un gasto raro.
    """
    if (_RE_COMANDO_AGENDA.match(limpio) or _RE_DOLAR.match(limpio)
            or clave in {"agenda", "semana", "balances", "controles"}
            or clave.startswith("balances ")
            or clave in ACTIVAR_GEMINI or clave in APAGAR_GEMINI):
        return True
    from places.finanzas.core import ediciones  # diferido: ediciones usa este módulo

    try:
        if ediciones.parsear(limpio, hoy) is not None or saldos.parsear(limpio, hoy):
            return True
    except EntradaInvalida:
        return True  # parecía una de esas órdenes, mal escrita
    return False


def _categorizar_lo_nuevo(conn: sqlite3.Connection, user_id: int) -> None:
    """Modo básico: lo que quedó «Sin categorizar» pasa a Gasto Variable o a Ingreso.

    Una categoría nueva entra «Sin categorizar» (`insertar_sin_backup`), y la
    fórmula de gastos la deja afuera: su `resumen` mostraba $0. Gasto Variable
    si alguna vez fue un gasto; Ingreso si solo entró como ingreso. Lo que ya
    tiene grupo (el que haya elegido en la web) no se toca.
    """
    wid = resolve_workspace_id(conn, user_id)
    filas = conn.execute(
        "SELECT t.motivo, MAX(COALESCE(t.pasivos, 0)) AS pasivos, "
        "       MAX(c.motivo IS NOT NULL) AS tiene_fila "
        "FROM transacciones t LEFT JOIN categorias c "
        "  ON c.workspace_id = t.workspace_id AND c.motivo = t.motivo "
        "WHERE t.workspace_id = ? AND t.motivo IS NOT NULL AND t.motivo != 'Caja' "
        "  AND (c.motivo IS NULL OR c.grupo = 'Sin categorizar') "
        "GROUP BY t.motivo",
        (wid,),
    ).fetchall()
    for f in filas:
        grupo = "Gasto Variable" if f["pasivos"] > 0 else "Ingreso"
        if f["tiene_fila"]:
            conn.execute("UPDATE categorias SET grupo = ? WHERE workspace_id = ? AND motivo = ?",
                         (grupo, wid, f["motivo"]))
        else:
            conn.execute(
                "INSERT INTO categorias (motivo, grupo, subcategoria, user_id, workspace_id) "
                "VALUES (?, ?, NULL, ?, ?)",
                (f["motivo"], grupo, user_id, wid),
            )


def _interpretar(
    conn: sqlite3.Connection,
    texto: str,
    *,
    user_id: int,
    ahora: datetime,
    agenda: Optional[Any],
    id_mensaje: Optional[str],
    cotizador: Optional[Any],
    fuentes_balances: Optional[Any],
    ejecutar: Any,
) -> Respuesta:
    """El parser de siempre. `ejecutar(orden)` corre la orden de una traducción confirmada."""
    hoy = ahora.astimezone(ZONA).date()
    limpio = (texto or "").strip()
    clave = normalizar(limpio).strip(" .!¡?¿")

    pendiente = _leer_pendiente(conn, ahora)
    if pendiente and pendiente.get("tipo") == "traduccion" and (clave in SI or clave in NO):
        _borrar_pendiente(conn)
        if clave in NO:
            return Respuesta("Listo, no hice nada. Escribilo de otra forma, o mirá los formatos "
                             "con *ayuda*.", "rechazado")
        return ejecutar(pendiente["orden"])
    if pendiente and (clave in SI or clave in NO):
        # La pregunta de un gasto suelto es la más nueva: su sí/no va primero.
        return _responder_pendiente(conn, pendiente, clave in SI, user_id, hoy, ahora)
    if pendiente:
        # Cualquier otra cosa descarta la pregunta y se procesa como nueva.
        _borrar_pendiente(conn)

    # Una propuesta de varios gastos (lote) **no** se descarta con cualquier
    # mensaje: solo la tocan `ok`, `no`/`cancelar` o "N algo" con N de la lista.
    wid = resolve_workspace_id(conn, user_id)
    lote = lotes.vigente(conn, workspace_id=wid, ahora=ahora)
    tipo_lote = lote.propuesta.get("tipo") if lote else None
    if clave == "balances" or clave.startswith("balances "):
        return _comando_balances(conn, limpio, clave, wid, fuentes_balances, agenda, ahora, hoy)
    if (prop := balances.vigente(conn, workspace_id=wid, ahora=ahora)) \
            and (eleccion := balances.leer_respuesta(limpio, prop)):
        if lote and _leer_respuesta_lote(limpio, _cantidad(lote.propuesta)):
            return Respuesta(_AMBIGUO_BALANCES.format(texto=limpio), "rechazado")
        return Respuesta(*balances.responder(conn, prop, eleccion, hoy, workspace_id=wid,
                                             ahora=ahora, agenda=agenda,
                                             fuentes=fuentes_balances))
    if tipo_lote == "resumen" and (m := _RE_DOLAR.match(limpio)):
        from places.finanzas.core import tarjetas  # diferido: tarjetas usa este módulo
        try:
            valor = _numero(m.group(1))
        except EntradaInvalida as e:
            return Respuesta(f"⚠️ {e}", "rechazado")
        r = tarjetas.responder(conn, lote, aceptar=False, cancelar=False, correcciones=(),
                               user_id=user_id, wid=wid, ahora=ahora, dolar=valor)
        return Respuesta(r.texto, r.resultado)
    if lote and (respuesta_lote := _leer_respuesta_lote(
            limpio, _cantidad(lote.propuesta), parcial=True,
            sobrantes=tipo_lote == "extracto")):
        r = _contestar_lote(conn, lote, tipo_lote, respuesta_lote, user_id, wid, ahora, hoy,
                            cotizador)
        if not respuesta_lote.no_entendidas:
            return r
        # Lo que sí entendió ya quedó anotado en la propuesta; lo demás se dice (y,
        # con Gemini prendido, se le pregunta: ve la propuesta ya corregida).
        faltan = "\n".join(f"  • «{p}»" for p in respuesta_lote.no_entendidas)
        hecho = ("Lo demás ya lo anoté." if respuesta_lote.correcciones
                 else "Lo demás queda como te lo propuse.")
        return Respuesta(f"⚠️ No entendí esto:\n{faltan}\n{hecho} Decime el número de renglón "
                         "y qué hacer: *8 salidas* (categoría), *8 no* (no se carga), "
                         "*5 y 7 no*, *del 38 al 56 efectivo*; y después *ok*.\n\n"
                         f"{r.texto}",
                         r.resultado, r.transaccion_id, entender=True)

    if not limpio:
        return Respuesta("No recibí texto. Mandá *ayuda* para ver cómo cargar.", "rechazado")
    if clave in {"ayuda", "help", "comandos"}:
        return Respuesta(AYUDA, "consulta")
    if clave in {"resumen", "saldo"}:
        return Respuesta(resumen_mes(conn, user_id=user_id, hoy=hoy), "consulta")
    if clave == "controles":
        from places.finanzas.core import controles  # diferido: controles usa este módulo
        return Respuesta(controles.texto(conn, wid=wid, hoy=hoy), "consulta")
    if clave in DESHACER:
        return deshacer(conn, user_id=user_id, ahora=ahora, agenda=agenda,
                        id_mensaje=id_mensaje)
    if clave in SI or clave in NO:
        return Respuesta("No tengo nada pendiente de confirmar.", "rechazado")
    if m := _RE_COMANDO_AGENDA.match(limpio):
        return _comando_agenda(m.group(1).lower(), m.group(2), agenda, id_mensaje, hoy)
    if clave in {"agenda", "semana"}:
        return _comando_agenda("agenda", "", agenda, id_mensaje, hoy)
    from places.finanzas.core import ediciones  # diferido: ediciones usa este módulo

    try:
        edicion = ediciones.parsear(limpio, hoy)
    except EntradaInvalida as e:
        return Respuesta(f"⚠️ {e}", "rechazado", entender=True)
    if edicion is not None:
        return ediciones.aplicar(conn, edicion, user_id=user_id,
                                 wid=resolve_workspace_id(conn, user_id), hoy=hoy, ahora=ahora)
    renglones = [r.strip() for r in limpio.splitlines() if r.strip()]
    if len(renglones) >= 2 and _RE_EMPIEZA_COMO_GASTO.match(renglones[0]):
        return _proponer_varios(conn, renglones, user_id, wid, ahora, hoy)
    try:
        declarados = saldos.parsear(limpio, hoy)
    except EntradaInvalida as e:
        return Respuesta(f"⚠️ {e}", "rechazado", entender=True)
    if declarados:
        return _proponer_saldos(conn, declarados, user_id, wid, ahora)

    try:
        g = parsear_gasto(limpio, hoy)
    except EntradaInvalida as e:
        return Respuesta(f"⚠️ {e}\n\nMandá *ayuda* para ver los formatos.", "rechazado",
                         entender=True)
    return _cargar_gasto(conn, g, user_id, ahora, hoy)


def _contestar_lote(conn: sqlite3.Connection, lote: "lotes.Lote", tipo_lote: Optional[str],
                    respuesta_lote: "RespuestaLote", user_id: int, wid: int, ahora: datetime,
                    hoy: date, cotizador: Optional[Any]) -> Respuesta:
    """La respuesta a la propuesta abierta, según de qué es (extracto, resumen, saldos, …)."""
    if tipo_lote in ("extracto", "resumen"):
        from places.finanzas.core import conciliacion, tarjetas  # diferido (ver arriba)
        modulo = conciliacion if tipo_lote == "extracto" else tarjetas
        r = modulo.responder(
            conn, lote, aceptar=respuesta_lote.aceptar, cancelar=respuesta_lote.cancelar,
            correcciones=respuesta_lote.correcciones, user_id=user_id, wid=wid, ahora=ahora)
        texto = r.texto
        if r.resultado == "lote":
            texto += "\n\n" + _lo_que_sigue(conn, user_id, wid, ahora, cotizador)
        return Respuesta(texto, r.resultado)
    if tipo_lote == "saldos":
        return _responder_saldos(conn, lote, respuesta_lote, user_id, wid, ahora)
    if tipo_lote == "foto":
        from places.finanzas.core import fotos  # diferido: fotos usa este módulo
        r = fotos.responder(
            conn, lote, aceptar=respuesta_lote.aceptar, cancelar=respuesta_lote.cancelar,
            correcciones=respuesta_lote.correcciones, user_id=user_id, wid=wid, ahora=ahora)
        return Respuesta(r.texto, r.resultado)
    return _responder_lote(conn, lote, respuesta_lote, user_id, ahora, hoy)


def _ya_vino_del_banco(conn: sqlite3.Connection, g: Gasto, user_id: int) -> Optional[str]:
    """«Auto $50.000 del 13/10» si ese gasto ya entró por una conciliación (ADR-0009 §4).

    Misma regla que al emparejar, al revés: el gasto que manda Franco puede ser
    de hasta 5 días antes de la fila del banco o 2 después, y hasta $1 de
    diferencia (contra el monto o contra el bruto de la cuenta).
    """
    wid = resolve_workspace_id(conn, user_id)
    columna = "ingresos" if g.es_ingreso else "pasivos"
    montos = [g.monto] + ([g.bruto] if g.bruto and not g.es_ingreso else [])
    filas = conn.execute(
        f"""
        SELECT t.motivo, t.fecha, t.{columna} AS importe FROM transacciones t
        JOIN emparejamientos e ON e.transaccion_id = t.id AND e.rol = 'origen'
        WHERE t.workspace_id = ? AND t.fecha BETWEEN ? AND ? AND t.{columna} > 0
        ORDER BY t.fecha
        """,
        (wid, (g.fecha - timedelta(days=2)).isoformat(),
         (g.fecha + timedelta(days=5)).isoformat()),
    ).fetchall()
    for f in filas:
        if any(abs(f["importe"] - m) <= 1 for m in montos):
            return f"{f['motivo']} {pesos(f['importe'])} del {date.fromisoformat(f['fecha']):%d/%m}"
    return None


def _guardar_pendiente(conn: sqlite3.Connection, g: Gasto, ahora: datetime, **extra) -> None:
    guardar_estado(conn, "pendiente", json.dumps({
        "fecha": g.fecha.isoformat(),
        "monto": g.monto,
        "es_ingreso": g.es_ingreso,
        "categoria": g.categoria,
        "comentario": g.comentario,
        "cuenta": g.cuenta,
        "creado_en": ahora.isoformat(),
        **extra,
    }), ahora)


def _cargar_gasto(conn: sqlite3.Connection, g: Gasto, user_id: int, ahora: datetime, hoy: date,
                  *, chequear_banco: bool = True) -> Respuesta:
    """Un gasto suelto: si ya vino del banco se pregunta; si la categoría es dudosa, también."""
    if chequear_banco and (ya := _ya_vino_del_banco(conn, g, user_id)):
        _guardar_pendiente(conn, g, ahora, tipo="duplicado")
        return Respuesta(
            f"Ya tengo {ya} que vino del banco. ¿Es el mismo?\n"
            "*sí* (no lo cargo de nuevo) · *no* (lo cargo igual)", "pendiente")

    tipo, nombre = resolver_categoria(g.categoria, all_motivos(conn, user_id=user_id))
    if tipo == "exacta":
        txn_id = _insertar(conn, g, nombre, user_id)
        return Respuesta(_confirmacion(txn_id, g, nombre, hoy), "cargado", txn_id)

    propuesta = nombre if tipo == "parecida" else _capitalizar(g.categoria)
    _guardar_pendiente(conn, g, ahora, categoria=propuesta)
    if tipo == "parecida":
        pregunta = f"¿Quisiste decir *{propuesta}*?"
    else:
        pregunta = f"La categoría *{propuesta}* no existe. ¿La creo?"
    return Respuesta(
        f"{pregunta} ({pesos(g.monto)}{' = ' + g.cuenta if g.cuenta else ''}, "
        f"{_fecha_corta(g.fecha, hoy)})\nRespondé *sí* o *no*.", "pendiente",
        # Una categoría nueva es la señal de que el parser leyó mal («5000 en el chino»).
        entender=tipo == "nueva",
    )


def procesar_archivo(
    conn: sqlite3.Connection,
    archivo: ArchivoRecibido,
    *,
    user_id: int,
    ahora: Optional[datetime] = None,
    cotizador: Optional[Any] = None,
    lector_fotos: Optional[Any] = None,
) -> Respuesta:
    """Un archivo que mandó Franco, ya bajado y reconocido (Fase D, pasos 3 a 6).

    `lector_fotos` es el cliente de Gemini (`core.api.gemini.ClienteGemini`), o
    None si no está configurado: entonces una foto no se lee y se pide el archivo.

    Un Excel es el extracto de la caja de Galicia: se lee y se arma la
    propuesta de conciliación (un lote, que no escribe nada hasta el `ok`).
    Un PDF es el resumen de una tarjeta: se guarda y, si su pago ya está en la
    caja, se propone el desarmado. Las fotos son el paso 6
    (`docs/PLAN-FASE-D.md`). El archivo vive en memoria y no se guarda.
    """
    ahora = ahora or ahora_ar()
    if archivo.tipo == "pdf":
        from places.finanzas.core import tarjetas  # diferido: tarjetas usa este módulo
        from places.finanzas.core.resumen_tarjeta import (
            ResumenInvalido, leer_resumen, palabras_del_pdf)

        try:
            resumen = leer_resumen(palabras_del_pdf(archivo.datos))
        except ResumenInvalido as e:
            return Respuesta(f"⚠️ No pude leer el resumen: {e}", "rechazado")
        wid = resolve_workspace_id(conn, user_id)
        texto, prop = tarjetas.recibir(conn, resumen, user_id=user_id, wid=wid, ahora=ahora,
                                       cotizador=cotizador)
        if prop is None:
            return Respuesta(texto, "archivo")
        _borrar_pendiente(conn)
        if lotes.proponer(conn, workspace_id=wid, user_id=user_id, origen="resumen",
                          propuesta=prop, ahora=ahora):
            texto = "(Descarté la propuesta anterior, que no habías confirmado.)\n\n" + texto
        return Respuesta(texto, "pendiente")
    if archivo.tipo == "xlsx":
        from places.finanzas.core import conciliacion  # diferido: conciliacion usa este módulo
        from places.finanzas.core.extracto_galicia import ExtractoInvalido, leer_extracto

        try:
            extracto = leer_extracto(archivo.datos)
        except ExtractoInvalido as e:
            return Respuesta(f"⚠️ No pude leer el extracto: {e}", "rechazado")
        wid = resolve_workspace_id(conn, user_id)
        try:
            propuesta = conciliacion.proponer_extracto(conn, extracto, user_id=user_id, wid=wid,
                                                       ahora=ahora)
        except conciliacion.ConciliacionInvalida as e:
            return Respuesta(f"⚠️ {e}", "rechazado")
        _borrar_pendiente(conn)
        habia_otra = lotes.proponer(conn, workspace_id=wid, user_id=user_id, origen="extracto",
                                    propuesta=propuesta, ahora=ahora)
        texto = conciliacion.texto_propuesta(propuesta, nuevo_ancla=bool(propuesta["ancla"]))
        if habia_otra:
            texto = "(Descarté la propuesta anterior, que no habías confirmado.)\n\n" + texto
        return Respuesta(texto, "pendiente")

    # Una foto o captura: Gemini solo extrae filas; lo demás es lo de siempre.
    if lector_fotos is None:
        return Respuesta(f"📷 Recibí {archivo.describir()}, pero no puedo leer fotos (falta "
                         "configurar Gemini). Mandame el extracto en Excel o el resumen en PDF, "
                         "o cargalo por mensaje.", "rechazado")
    from core.api.gemini import GeminiNoDisponible
    from places.finanzas.core import fotos

    try:
        crudas = lector_fotos.extraer_filas(archivo.datos, archivo.tipo)
    except GeminiNoDisponible as e:
        return Respuesta(f"⚠️ No pude leer la foto: {e}. Probá de nuevo en un rato, o mandá el "
                         "archivo.", "error")
    wid = resolve_workspace_id(conn, user_id)
    filas, descartadas = fotos.validar(crudas, ahora.astimezone(ZONA).date())
    prop = fotos.proponer(conn, filas, descartadas, wid=wid)
    if not prop["numerados"]:
        return Respuesta(fotos.texto(prop), "archivo")
    _borrar_pendiente(conn)
    texto = fotos.texto(prop)
    if lotes.proponer(conn, workspace_id=wid, user_id=user_id, origen="foto", propuesta=prop,
                      ahora=ahora):
        texto = "(Descarté la propuesta anterior, que no habías confirmado.)\n\n" + texto
    return Respuesta(texto, "pendiente")


#: ``dolar 1540`` / ``dólar 1.540,50``: la cotización para los consumos en dólares.
_RE_DOLAR = re.compile(r"^\s*d[oó]lar\s*:?\s*\$?\s*([\d.,]+)\s*$", re.IGNORECASE)


def _lo_que_sigue(conn: sqlite3.Connection, user_id: int, wid: int, ahora: datetime,
                  cotizador: Optional[Any]) -> str:
    """Después de un extracto o un desarmado: el próximo desarmado, o pedir los saldos.

    Hay una sola propuesta a la vez: si un resumen guardado ya tiene su pago en
    la caja, se propone su desarmado ahora, y los saldos recién después (un
    `fima …` reemplazaría la propuesta pendiente).
    """
    from places.finanzas.core import tarjetas

    for resumen_id in tarjetas.con_pago(conn, wid):
        prop = tarjetas.proponer(conn, resumen_id, user_id=user_id, wid=wid, ahora=ahora,
                                 cotizador=cotizador)
        if prop:
            lotes.proponer(conn, workspace_id=wid, user_id=user_id, origen="resumen",
                           propuesta=prop, ahora=ahora)
            return "Y ahora el resumen que esperaba este pago:\n\n" + tarjetas.texto(prop)
    return ("Ahora decime cuánto tenés en el FIMA y en efectivo, así cierro la cuenta: "
            "*fima 512.300 efectivo 98.000*")


_RE_COMANDO_AGENDA = re.compile(r"^\s*(evento|tarea|task)\s*:\s*(.*)$", re.IGNORECASE | re.DOTALL)


def _comando_agenda(
    comando: str, cuerpo: str, agenda: Optional[Any], id_mensaje: Optional[str], hoy: date
) -> Respuesta:
    """`evento:`, `tarea:` y `agenda`. Confirma **solo** si Google dijo `ok: true`."""
    if agenda is None:
        return Respuesta("La agenda todavía no está conectada (falta configurar el Apps Script).",
                         "rechazado")
    try:
        if comando == "evento":
            ev = ag.parsear_evento(cuerpo, hoy)
            agenda.crear_evento(**ev, id_solicitud=id_mensaje)
            return Respuesta(ag.confirmar_evento(ev, hoy), "agendado")
        if comando in {"tarea", "task"}:
            ta = ag.parsear_tarea(cuerpo, hoy)
            agenda.crear_tarea(**ta, id_solicitud=id_mensaje)
            return Respuesta(ag.confirmar_tarea(ta, hoy), "agendado")
        return Respuesta(ag.formatear_semana(agenda.resumen_semana(), hoy), "consulta")
    except ag.AgendaInvalida as e:
        return Respuesta(f"⚠️ {e}", "rechazado", entender=True)
    except AgendaRechazo as e:
        return Respuesta(f"⚠️ Google no lo aceptó ({e}). No se agendó nada.", "error")
    except AgendaNoDisponible as e:
        return Respuesta(f"⚠️ No pude hablar con Google ({e}). No se agendó nada; "
                         "probá de nuevo en un rato.", "error")


_AMBIGUO_BALANCES = (
    "«{texto}» puede ser para la lista de balances o para la propuesta que tenés abierta. "
    "Para los balances, empezá con *balances* (por ejemplo *balances 1 3 7*). Para la "
    "propuesta, escribí la corrección con la categoría (*2 transportes*).")
_SIN_LISTA_BALANCES = ("No tengo una lista de balances vigente. Mandá *balances* y te armo "
                       "la de esta semana.")


def _comando_balances(
    conn: sqlite3.Connection, limpio: str, clave: str, wid: int, fuentes: Optional[Any],
    agenda: Optional[Any], ahora: datetime, hoy: date,
) -> Respuesta:
    """`balances` (arma la semana), `balances todas` (el resto) y `balances 1 3 7`."""
    from core.api.balances_fuentes import CalendarioNoDisponible

    if clave == "balances":
        if fuentes is None:
            return Respuesta("Los balances no están conectados.", "rechazado")
        try:
            texto = balances.armar(conn, workspace_id=wid, lunes=balances.lunes_de(hoy),
                                   fuentes=fuentes, ahora=ahora)
        except CalendarioNoDisponible as e:
            return Respuesta(f"⚠️ No pude traer el calendario de balances ({e}). "
                             "Probá en un rato.", "rechazado")
        return Respuesta(texto, "consulta")
    prop = balances.vigente(conn, workspace_id=wid, ahora=ahora)
    if prop is None:
        return Respuesta(_SIN_LISTA_BALANCES, "rechazado")
    if clave in {"balances todas", "balances todos"}:
        return Respuesta(balances.texto_resto(prop), "consulta")
    eleccion = balances.leer_respuesta(limpio, prop)
    if eleccion is None:
        return Respuesta("No entendí cuáles elegís. Contestá con los números de la lista, los "
                         "tickers, *todas* o *ninguna*.", "rechazado")
    return Respuesta(*balances.responder(conn, prop, eleccion, hoy, workspace_id=wid, ahora=ahora,
                                         agenda=agenda, fuentes=fuentes))


def _capitalizar(s: str) -> str:
    s = " ".join(s.split())
    return s[:1].upper() + s[1:]


def _insertar(conn: sqlite3.Connection, g: Gasto, categoria: str, user_id: int) -> int:
    """Un gasto suelto: la fila y, si el monto era una cuenta, su bruto, juntos o nada."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        txn_id = insertar_sin_backup(
            conn,
            fecha=g.fecha,
            motivo=categoria,
            pasivos=0.0 if g.es_ingreso else g.monto,
            ingresos=g.monto if g.es_ingreso else 0.0,
            comentario=g.comentario,
            user_id=user_id,
        )
        if g.cuenta:
            _guardar_cuenta(conn, txn_id, g.cuenta)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    backup_db()
    return txn_id


def _guardar_cuenta(conn: sqlite3.Connection, txn_id: int, cuenta: str) -> None:
    conn.execute(
        "INSERT INTO gasto_cuentas (transaccion_id, workspace_id, cuenta, bruto) "
        "SELECT id, workspace_id, ?, ? FROM transacciones WHERE id = ?",
        (cuenta, bruto_de_cuenta(cuenta), txn_id),
    )


def _movimiento(item: dict) -> lotes.Movimiento:
    monto = float(item["monto"])
    return lotes.Movimiento(
        fecha=date.fromisoformat(item["fecha"]),
        motivo=item["categoria"],
        pasivos=0.0 if item["es_ingreso"] else monto,
        ingresos=monto if item["es_ingreso"] else 0.0,
        comentario=item.get("comentario"),
        cuenta=item.get("cuenta"),
        bruto=bruto_de_cuenta(item["cuenta"]) if item.get("cuenta") else None,
    )


# ---------------------------------------------------------------------------
# Varios gastos en un mensaje (Fase D, paso 2): una propuesta = un lote
# ---------------------------------------------------------------------------

#: El primer renglón de un mensaje de varios gastos empieza como una carga:
#: con fecha, monto o "+" de ingreso. Si no ("evento: …" en dos renglones,
#: un texto cualquiera), se procesa como siempre.
_RE_EMPIEZA_COMO_GASTO = re.compile(r"^(?:\+|\$|hoy\b|ayer\b|\d)", re.IGNORECASE)
#: "2 transportes", "3 no": número de renglón de la propuesta y qué hacer.
#: También numerado como lista ("2. transportes", "2) no", "2- ok"); el
#: signo tiene que ir seguido de texto, así "2.500 super" sigue siendo un gasto.
_RE_CORRECCION = re.compile(r"^(\d{1,3})(?:\s*[.):-]\s*(?=\D)|\s+)(\S.*)$")
#: Las correcciones van separadas por coma, punto y coma o renglón.
_RE_SEPARADOR_LOTE = re.compile(r"\s*[,;|\n]\s*")
#: Varios renglones de una vez (1/12/2026): «del 38 al 56 efectivo», «38-56 efectivo»,
#: «5 y 7 no», «sacá el 5 y el 7», «sobrantes efectivo», «ver sobrantes».
_RE_RANGO = re.compile(r"^(?:del\s+)?(\d{1,3})\s*(?:-|a|al)\s*(\d{1,3})\s+(\S.*)$", re.IGNORECASE)
_RE_LISTA = re.compile(r"^(\d{1,3}(?:\s*(?:y|e)\s*(?:el\s+|la\s+)?\d{1,3})+)\s+(\S.*)$",
                       re.IGNORECASE)
_RE_SACAR = re.compile(r"^(?:saca|sacar|sacalo|sacalos|borra|borrar|quita|quitar|descarta|"
                       r"descartar|no cargues|no cargar)\s+(?:el\s+|los\s+|la\s+|las\s+)?"
                       r"(\d{1,3}(?:\s*(?:y|e)\s*(?:el\s+|la\s+)?\d{1,3})*)$")
_RE_SOBRANTES = re.compile(
    r"^(?:(?:son|van|es|sale|salen)\s+)?(?:(?:los|todos|todo|las)\s+)*"
    r"(?:sobrantes?|que sobran)\s*(?:(?:son|van|es|sale|salen|a|como)\s+)?"
    r"(?:(?:en|de)\s+)?(efectivo|tarjeta|banco)$")
_RE_TODOS = re.compile(r"^(?:todos?|todas?)\s+(?:(?:son|van|es|en|de)\s+)?(efectivo|tarjeta|banco)$")
_RE_VER_SOBRANTES = re.compile(r"^(?:ver|mostra|mostrame|mostrar|dame|muestra|muestrame)\s+"
                               r"(?:todos\s+)?(?:los\s+)?sobrantes$")
#: Números de renglón con significado especial (ver `conciliacion`).
TODOS_LOS_SOBRANTES = 0
VER_SOBRANTES = -1


def orden_de(n: int, que: str) -> str:
    """La corrección `(n, que)` otra vez como texto (lo que Franco escribiría)."""
    if n == TODOS_LOS_SOBRANTES:
        return f"sobrantes {que}"
    if n == VER_SOBRANTES:
        return "ver sobrantes"
    return f"{n} {que}"


def _expandir(p: str, cantidad: int, sobrantes: bool) -> Optional[list[tuple[int, str]]]:
    """Las correcciones que dice un pedazo del mensaje, o None si no es una."""
    clave = normalizar(p).strip(" .!¡?¿")
    if sobrantes:
        if m := (_RE_SOBRANTES.match(clave) or _RE_TODOS.match(clave)):
            return [(TODOS_LOS_SOBRANTES, m.group(1))]
        if _RE_VER_SOBRANTES.match(clave):
            return [(VER_SOBRANTES, "ver")]
    if m := _RE_SACAR.match(clave):
        numeros = [int(n) for n in re.findall(r"\d+", m.group(1))]
        return [(n, "no") for n in numeros] if all(1 <= n <= cantidad for n in numeros) else None
    if m := _RE_RANGO.match(p):
        desde, hasta = int(m.group(1)), int(m.group(2))
        if not 1 <= desde <= hasta <= cantidad:
            return None
        return [(n, " ".join(m.group(3).split())) for n in range(desde, hasta + 1)]
    if m := _RE_LISTA.match(p):
        numeros = [int(n) for n in re.findall(r"\d+", m.group(1))]
        if not all(1 <= n <= cantidad for n in numeros):
            return None
        return [(n, " ".join(m.group(2).split())) for n in numeros]
    if m := _RE_CORRECCION.match(p):
        if 1 <= int(m.group(1)) <= cantidad:
            return [(int(m.group(1)), " ".join(m.group(2).split()))]
    return None


def _cantidad(propuesta: dict) -> int:
    """Cuántos renglones se pueden nombrar con su número en esta propuesta."""
    if "numerados" in propuesta:
        return propuesta["numerados"]
    return len(propuesta.get("items", []))   # los saldos no tienen renglones: solo ok/cancelar


@dataclass
class RespuestaLote:
    aceptar: bool = False
    cancelar: bool = False
    #: (número de renglón, texto): "no" lo saca; otra cosa es la categoría.
    correcciones: tuple[tuple[int, str], ...] = ()
    #: Con `parcial=True`: los pedazos del mensaje que no son correcciones.
    no_entendidas: tuple[str, ...] = ()


def _leer_respuesta_lote(texto: str, cantidad: int, *, parcial: bool = False,
                         sobrantes: bool = True) -> Optional[RespuestaLote]:
    """¿El mensaje contesta la propuesta? None si es otra cosa (un gasto, `agenda`).

    Contesta si es `ok`/sí, `no`/`cancelar`, o una lista separada por comas de
    "N algo" con N **entero y dentro de la propuesta**, con `ok` opcional al
    final: ``2 transportes, 3 no, ok``. Así ``2.500 super`` o ``$2 super``
    siguen siendo gastos. Un `no` a secas descarta la propuesta entera, igual
    que el `no` a un gasto suelto.

    También se contesta renglón por renglón, como lista (``1. Compras`` /
    ``2. ok``): "N ok" deja ese renglón como se propuso.

    `parcial=True` (solo para la respuesta de Franco, nunca para validar lo que
    traduce Gemini): si **alguna** parte es una corrección válida, las que no lo
    son van a `no_entendidas` en vez de tirar el mensaje entero. Caso real del
    11/11/2026: «1. Salidas / 2. Salidas / 3. Compras / El 8 se resta de Haberes
    SBT» → por el último renglón se leía como cuatro gastos nuevos y no se
    anotaba nada. Con algo sin entender, el `ok` no vale: Franco tiene que verlo.
    """
    clave = normalizar(texto).strip(" .!¡?¿")
    if clave in SI:
        return RespuestaLote(aceptar=True)
    if clave in NO:
        return RespuestaLote(cancelar=True)
    partes = [p.strip() for p in _RE_SEPARADOR_LOTE.split(texto.strip()) if p.strip()]
    if not partes:
        return None
    aceptar = normalizar(partes[-1]).strip(" .!¡?¿") in SI
    if aceptar:
        partes = partes[:-1]
    if not partes:
        return None
    correcciones, no_entendidas, validas = [], [], 0
    for i, p in enumerate(partes):
        hechas = _expandir(p, cantidad, sobrantes)
        if hechas is None:
            # Parcial, solo si **empieza** como respuesta: «evento: viernes, 3 cumpleaños»
            # es un evento, no el renglón 3 (la propuesta queda abierta 48 h).
            if not parcial or i == 0 or _RE_COMANDO_AGENDA.match(texto.strip()):
                return None
            no_entendidas.append(p)
            continue
        validas += 1
        for n, que in hechas:
            if normalizar(que).strip(" .!¡?¿") in SI:
                continue    # "2 ok": queda como se propuso
            correcciones.append((n, que))
    if not validas:
        return None
    return RespuestaLote(aceptar=aceptar and not no_entendidas,
                         correcciones=tuple(correcciones),
                         no_entendidas=tuple(no_entendidas))


def _item_de_gasto(g: Gasto, existentes: list[str]) -> dict:
    tipo, nombre = resolver_categoria(g.categoria, existentes)
    return {
        "fecha": g.fecha.isoformat(),
        "monto": g.monto,
        "es_ingreso": g.es_ingreso,
        "categoria": nombre if tipo != "nueva" else _capitalizar(g.categoria),
        "tipo": tipo,  # exacta | parecida | nueva
        "tipeada": g.categoria,
        "comentario": g.comentario,
        "cuenta": g.cuenta,
    }


def _proponer_varios(
    conn: sqlite3.Connection, renglones: list[str], user_id: int, wid: int,
    ahora: datetime, hoy: date,
) -> Respuesta:
    """Varios renglones → propuesta numerada. **No escribe nada** hasta el `ok`."""
    gastos, errores = [], []
    for i, renglon in enumerate(renglones, 1):
        try:
            gastos.append(parsear_gasto(renglon, hoy))
        except EntradaInvalida as e:
            errores.append(f"  {i}. «{renglon}»: {e}")
    if errores:
        return Respuesta(
            "⚠️ No entendí estos renglones:\n" + "\n".join(errores)
            + "\n\nNo cargué nada. Corregilos y mandá el mensaje de nuevo.", "rechazado",
            entender=True)

    existentes = all_motivos(conn, user_id=user_id)
    propuesta = {"items": [_item_de_gasto(g, existentes) for g in gastos]}
    habia_otra = lotes.proponer(conn, workspace_id=wid, user_id=user_id, origen="whatsapp",
                                propuesta=propuesta, ahora=ahora)
    texto = _texto_propuesta(propuesta["items"], hoy)
    if habia_otra:
        texto = "(Descarté la propuesta anterior, que no habías confirmado.)\n\n" + texto
    return Respuesta(texto, "pendiente")


def _texto_propuesta(items: list[dict], hoy: date) -> str:
    lineas = [f"Te cargo {len(items)}:"]
    for i, it in enumerate(items, 1):
        signo = "+" if it["es_ingreso"] else ""
        linea = (f"{i}. {it['categoria']} {signo}{pesos(it['monto'])} "
                 f"({_fecha_corta(date.fromisoformat(it['fecha']), hoy)})")
        if it.get("cuenta"):
            linea += f" = {it['cuenta']}"
        if it["es_ingreso"]:
            linea += " — ingreso"
        if it["tipo"] == "parecida":
            linea += f"  ← ¿quisiste decir? (escribiste «{it['tipeada']}»)"
        elif it["tipo"] == "nueva":
            linea += "  ← categoría nueva"
        if it.get("comentario"):
            linea += f" · {it['comentario']}"
        lineas.append(linea)
    lineas.append(_totales(items))
    lineas.append("\n¿Va? Contestá *ok*. Para corregir antes: *2 transportes* · "
                  "*2 no* (lo saco) · *cancelar*")
    return "\n".join(lineas)


def _totales(items: list[dict]) -> str:
    gastos = sum(it["monto"] for it in items if not it["es_ingreso"])
    ingresos = sum(it["monto"] for it in items if it["es_ingreso"])
    partes = []
    if gastos:
        partes.append(f"gastos {pesos(gastos)}")
    if ingresos:
        partes.append(f"ingresos {pesos(ingresos)}")
    return "Total: " + " · ".join(partes)


def _responder_lote(
    conn: sqlite3.Connection, lote: lotes.Lote, r: RespuestaLote, user_id: int,
    ahora: datetime, hoy: date,
) -> Respuesta:
    if r.cancelar:
        lotes.descartar(conn, lote.id)
        return Respuesta("Listo, descarté la propuesta: no cargué nada.", "rechazado")

    items = [dict(it) for it in lote.propuesta["items"]]
    sacar: set[int] = set()
    dudosa = False  # una corrección que no es exacta se muestra antes de cargar
    if r.correcciones:
        existentes = all_motivos(conn, user_id=user_id)
        for n, que in r.correcciones:
            if normalizar(que) in {"no", "sacar", "saca", "sacalo"}:
                sacar.add(n)
                continue
            tipo, nombre = resolver_categoria(que, existentes)
            items[n - 1].update(categoria=nombre if tipo != "nueva" else _capitalizar(que),
                                tipo=tipo, tipeada=que)
            dudosa = dudosa or tipo != "exacta"
    items = [it for i, it in enumerate(items, 1) if i not in sacar]
    if not items:
        lotes.descartar(conn, lote.id)
        return Respuesta("Sacaste todos: no cargué nada.", "rechazado")

    if r.correcciones:
        lotes.actualizar(conn, lote.id, {**lote.propuesta, "items": items})
    if not r.aceptar or dudosa:
        aviso = "Revisá las marcadas y contestá *ok*.\n\n" if (r.aceptar and dudosa) else ""
        return Respuesta(aviso + _texto_propuesta(items, hoy), "pendiente")

    lotes.aplicar(conn, lote.id, [_movimiento(it) for it in items], user_id=user_id, ahora=ahora)
    totales = _totales(items).removeprefix("Total: ")
    if len(items) == 1:
        return Respuesta(f"✅ Cargado 1 ({totales}).\n*deshacer* lo borra.", "lote")
    return Respuesta(f"✅ Cargados {len(items)} ({totales}).\n*deshacer* borra los "
                     f"{len(items)}.", "lote")


def _responder_pendiente(
    conn: sqlite3.Connection, p: dict, acepta: bool, user_id: int, hoy: date, ahora: datetime
) -> Respuesta:
    _borrar_pendiente(conn)
    g = Gasto(fecha=date.fromisoformat(p["fecha"]), monto=float(p["monto"]),
              es_ingreso=bool(p["es_ingreso"]), categoria=p["categoria"],
              comentario=p.get("comentario"), cuenta=p.get("cuenta"))
    if p.get("tipo") == "duplicado":
        # "sí" = es el mismo que vino del banco: no se carga. "no" = es otro.
        if acepta:
            return Respuesta("Listo, no lo cargué: ya estaba.", "rechazado")
        return _cargar_gasto(conn, g, user_id, ahora, hoy, chequear_banco=False)
    if not acepta:
        return Respuesta("Listo, no cargué nada. Mandalo de nuevo con la categoría que va.",
                         "rechazado")
    txn_id = _insertar(conn, g, g.categoria, user_id)
    return Respuesta(_confirmacion(txn_id, g, g.categoria, hoy), "cargado", txn_id)


def deshacer(conn: sqlite3.Connection, *, user_id: int, ahora: datetime,
             agenda: Optional[Any] = None, id_mensaje: Optional[str] = None) -> Respuesta:
    """Deshace **lo último** cargado por WhatsApp en las últimas 24 h.

    Lo último puede ser un gasto suelto, un lote (varios gastos confirmados
    juntos: se deshace entero) o una tanda de balances agendados en Google (se
    borran del Calendar; `agenda` es el cliente). Se comparan fechas, no textos.

    Un gasto suelto se busca **entre los mensajes de quien escribe** (el
    remitente del `id_mensaje`): con dos personas en el canal (ADR-0013), el
    *deshacer* de una no puede tocar lo de la otra. Los lotes y las tandas ya
    son por workspace.
    """
    desde = ahora - VENTANA_DESHACER
    remitente = None
    if id_mensaje:
        fila = conn.execute("SELECT remitente FROM whatsapp_mensajes WHERE wamid = ?",
                            (id_mensaje,)).fetchone()
        remitente = fila["remitente"] if fila else None
    row = conn.execute(
        "SELECT wamid, transaccion_id, recibido_en FROM whatsapp_mensajes "
        "WHERE transaccion_id IS NOT NULL AND resultado = 'cargado' AND recibido_en >= ? "
        "AND (? IS NULL OR remitente = ?) "
        "ORDER BY recibido_en DESC LIMIT 1",
        (desde.isoformat(), remitente, remitente),
    ).fetchone()
    wid = resolve_workspace_id(conn, user_id)
    ultimo_lote = lotes.ultimo_aplicado(conn, workspace_id=wid, desde=desde)
    tanda = balances.ultima_tanda(conn, workspace_id=wid, desde=desde)
    if tanda and (row is None or tanda[1] >= datetime.fromisoformat(row["recibido_en"])) \
            and (ultimo_lote is None or tanda[1] >= ultimo_lote[1]):
        return Respuesta(*balances.deshacer_tanda(conn, tanda[0], agenda=agenda, ahora=ahora))
    if ultimo_lote and (row is None
                        or ultimo_lote[1] >= datetime.fromisoformat(row["recibido_en"])):
        return _deshacer_lote(conn, ultimo_lote[0], ahora)
    if row is None:
        return Respuesta("No hay nada cargado por WhatsApp en las últimas 24 h para deshacer.",
                         "rechazado")
    txn = get_transaction(conn, row["transaccion_id"], user_id=user_id)
    if txn is None:
        conn.execute("UPDATE whatsapp_mensajes SET resultado = 'deshecho' WHERE wamid = ?",
                     (row["wamid"],))
        return Respuesta("Esa carga ya no existe (¿la borraste desde la app?).", "rechazado")
    delete_transaction(conn, txn["id"], user_id=user_id)
    conn.execute("UPDATE whatsapp_mensajes SET resultado = 'deshecho' WHERE wamid = ?",
                 (row["wamid"],))
    monto = txn["ingresos"] or txn["pasivos"]
    return Respuesta(
        f"↩️ Borré #{txn['id']}: {pesos(monto)} en {txn['motivo']} "
        f"({date.fromisoformat(txn['fecha']):%d/%m})",
        "deshecho",
    )


def _proponer_saldos(conn: sqlite3.Connection, declarados: tuple[date, dict[str, int]],
                     user_id: int, wid: int, ahora: datetime) -> Respuesta:
    """``fima 512.300 efectivo 98.000``: propone el ajuste (Fase D, paso 4b). No escribe."""
    from places.finanzas.core.conciliacion import ConciliacionInvalida

    fecha, partes = declarados
    try:
        prop = saldos.proponer(conn, user_id=user_id, wid=wid, fecha=fecha, partes=partes,
                               ahora=ahora)
    except ConciliacionInvalida as e:
        return Respuesta(f"⚠️ {e}", "rechazado")
    _borrar_pendiente(conn)
    habia_otra = lotes.proponer(conn, workspace_id=wid, user_id=user_id, origen="saldos",
                                propuesta=prop, ahora=ahora)
    texto = saldos.texto(prop)
    if habia_otra:
        texto = "(Descarté la propuesta anterior, que no habías confirmado.)\n\n" + texto
    return Respuesta(texto, "pendiente")


def _responder_saldos(conn: sqlite3.Connection, lote: lotes.Lote, r: "RespuestaLote",
                      user_id: int, wid: int, ahora: datetime) -> Respuesta:
    if r.cancelar or not r.aceptar:
        lotes.descartar(conn, lote.id)
        return Respuesta("Listo, no guardé los saldos ni cargué ningún ajuste.", "rechazado")
    saldos.aplicar(conn, lote.id, lote.propuesta, user_id=user_id, wid=wid, ahora=ahora)
    texto = "✅ Guardé los saldos" + (" y cargué el ajuste." if any(
        abs(p.get("diferencia") or 0) > 1 for p in lote.propuesta["partes"]) else ".")
    control = saldos.control_total(conn, user_id=user_id, wid=wid)
    if control:
        texto += "\n\n" + control
    return Respuesta(texto + "\n*deshacer* vuelve atrás.", "lote")


def _deshacer_lote(conn: sqlite3.Connection, lote_id: int, ahora: datetime) -> Respuesta:
    try:
        d = lotes.deshacer(conn, lote_id, ahora=ahora)
    except lotes.LoteNoDeshacible as e:
        return Respuesta(f"⚠️ No puedo deshacer los gastos que cargaste juntos: {e}. "
                         "No toqué nada; corregilo desde la app.", "rechazado")
    if d.origen == "edicion":
        # Un cambio pedido por chat (#N fecha, partir #N): se dice cómo quedó cada gasto,
        # no «borré el que cargaste» (Franco, 7/11/2026: confundía).
        lineas = ["↩️ Deshice el cambio:"]
        for txn_id in d.restauradas_ids:
            t = conn.execute("SELECT fecha, motivo, pasivos, ingresos FROM transacciones "
                             "WHERE id = ?", (txn_id,)).fetchone()
            if t:
                signo = "+" if (t["ingresos"] or 0) > 0 else ""
                lineas.append(f"  • #{txn_id} {t['motivo']} volvió a {signo}"
                              f"{pesos(t['ingresos'] or t['pasivos'])} del "
                              f"{date.fromisoformat(t['fecha']):%d/%m}")
        for b in d.borradas:
            lineas.append(f"  • borré la parte #{b['id']} de {pesos(b['ingresos'] or b['pasivos'])}"
                          + (f" · {b['comentario']}" if b.get("comentario") else ""))
        return Respuesta("\n".join(lineas), "deshecho")
    if not d.borradas and not d.restauradas:
        return Respuesta("↩️ Deshice lo último que confirmaste. No había cargado gastos: "
                         "solo lo que anoté del banco.", "deshecho")
    if len(d.borradas) > 1:
        lineas = [f"↩️ Borré los {len(d.borradas)} que cargaste juntos:"]
    elif d.borradas:
        lineas = ["↩️ Borré el que cargaste:"]
    else:
        lineas = ["↩️ Deshice lo último que confirmaste."]
    for b in d.borradas:
        monto = b["ingresos"] or b["pasivos"]
        lineas.append(f"  #{b['id']}: {pesos(monto)} en {b['motivo']} "
                      f"({date.fromisoformat(b['fecha']):%d/%m})")
    if d.restauradas:
        lineas.append(f"Y volví a como estaban {d.restauradas} gasto(s) que había cambiado "
                      "(con el monto del banco o una corrección tuya).")
    return Respuesta("\n".join(lineas), "deshecho")


@dataclass
class TotalesMes:
    gastos: float
    ingresos: float
    movimientos: int
    sin_categorizar: float


def totales_mes(
    conn: sqlite3.Connection, *, user_id: int, hoy: date, hasta_dia: Optional[int] = None
) -> Optional[TotalesMes]:
    """Totales del mes con la **misma fórmula que el dashboard**. None si no hay movimientos.

    `hasta_dia` corta el mes en ese día (inclusive): sirve para comparar el
    mes en curso contra **el mismo período** del anterior, no contra el mes
    entero (el 17/10, octubre lleva 17 días y septiembre 30).

    "Gastos" = Gasto Fijo + Gasto Variable (no cuenta la Compra Divisa, que es
    ahorro). Esa fórmula deja afuera "Sin categorizar", que es justo donde
    caen las categorías nuevas creadas desde WhatsApp: por eso va aparte, para
    que ningún peso desaparezca. Lo usan `resumen` y el briefing (Fase B).
    """
    # `metrics` trae pandas (~0,5 s): se importa recién acá para que la API no
    # lo pague en cada arranque en frío. Cargar un gasto no lo necesita
    # (frente 2 de rendimiento, 21/10/2026).
    from places.finanzas.core.metrics import (
        ingresos_vs_gastos_mensual,
        load_categorias_full,
        load_transactions,
    )

    df = load_transactions(conn, user_id=user_id)
    if df.empty:
        return None
    cats = load_categorias_full(conn, user_id=user_id)
    del_mes = df[(df["fecha"].dt.year == hoy.year) & (df["fecha"].dt.month == hoy.month)]
    if hasta_dia is not None:
        del_mes = del_mes[del_mes["fecha"].dt.day <= hasta_dia]
    if del_mes.empty:
        # Hay movimientos, pero no en este mes (el 1° antes de cargar nada, o
        # el período previo vacío). Sin esto, el filtro de "sin categorizar"
        # sobre una tabla vacía tiraba KeyError: 'pasivos' (17/10/2026).
        return TotalesMes(gastos=0.0, ingresos=0.0, movimientos=0, sin_categorizar=0.0)
    tabla = ingresos_vs_gastos_mensual(del_mes, cats)
    return TotalesMes(
        gastos=float(tabla["gastos"].sum()) if not tabla.empty else 0.0,
        ingresos=float(tabla["ingresos"].sum()) if not tabla.empty else 0.0,
        movimientos=len(del_mes),
        sin_categorizar=float(del_mes[
            del_mes["motivo"].map(lambda m: cats.get(m, ("Sin categorizar",))[0] == "Sin categorizar")
        ]["pasivos"].sum()),
    )


def _linea_saldo(conn: sqlite3.Connection, user_id: int) -> str:
    """«💰 Deberías tener $X entre caja, FIMA y efectivo» (Franco, 19/11/2026).

    No es el saldo grande del Inicio (el de la app): se corrige por las tarjetas,
    con la misma cuenta del control de saldos (`saldos.deberia_tener`).
    """
    d = saldos.deberia_tener(conn, user_id=user_id, wid=resolve_workspace_id(conn, user_id))
    linea = f"\n💰 Deberías tener {pesos(d['deberia'] / 100)} entre caja, FIMA y efectivo"
    if not d["declarado"]:
        return linea + " (todavía no me dijiste FIMA y efectivo: es lo que dice la app)"
    ajustes = []
    if d["esperando"]:
        ajustes.append(f"−{pesos(d['esperando'] / 100)} de tarjeta pagada que espera su resumen")
    if d["tarjeta"]:
        ajustes.append(f"+{pesos(d['tarjeta'] / 100)} de compras con tarjeta sin pagar")
    if ajustes:
        linea += f"\n   (la app dice {pesos(d['app'] / 100)}; " + "; ".join(ajustes) + ")"
    return linea


def resumen_mes(conn: sqlite3.Connection, *, user_id: int, hoy: date,
                con_saldo: bool = True) -> str:
    """Respuesta al comando `resumen`: totales del mes + últimos 5 movimientos.

    `con_saldo=False` (modo básico, ADR-0013): sin la línea de «caja, FIMA y
    efectivo», que es la cuenta de Franco.
    """
    titulo = f"*📊 {hoy:%m/%Y}*"
    t = totales_mes(conn, user_id=user_id, hoy=hoy)
    if t is None:
        return f"{titulo}\nTodavía no hay movimientos."

    lineas = [
        titulo,
        f"Gastos: {pesos(t.gastos)}",
        f"Ingresos: {pesos(t.ingresos)}",
        f"Movimientos: {t.movimientos}",
    ]
    if t.sin_categorizar:
        lineas.append(f"Sin categorizar: {pesos(t.sin_categorizar)} (asignales grupo en Configuración)")
    if con_saldo:
        lineas.append(_linea_saldo(conn, user_id))

    ultimas = list_recent(conn, 5, user_id=user_id)
    if ultimas:
        lineas.append("\n*Últimos movimientos*")
        for t in ultimas:
            signo = "+" if (t["ingresos"] or 0) > 0 else ""
            monto = t["ingresos"] or t["pasivos"]
            lineas.append(
                f"  {date.fromisoformat(t['fecha']):%d/%m} {signo}{pesos(monto)} {t['motivo']}"
            )
    return "\n".join(lineas)
