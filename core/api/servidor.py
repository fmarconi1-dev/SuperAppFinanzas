"""Servidor HTTP de la API (stdlib): rutas, autenticación y la cola de trabajo.

Escucha en ``127.0.0.1:8000``; nginx le pasa todo lo que empieza con
``/api/``. Rutas:

    GET  /api/health      → 200 {"ok": true}
    GET  /api/whatsapp    → verificación de la suscripción de Meta (hub.challenge)
    POST /api/whatsapp    → mensajes entrantes, firmados por Meta
    GET  /api/privacidad  → política de privacidad (Meta la pide para el modo Live)
    POST /api/briefing    → briefings de Gemini (Fase B), con Bearer SUPERAPP_API_TOKEN
    POST /api/balances    → balances (ADR-0011): la lista del domingo y el resumen del día, mismo Bearer

**Flujo de un mensaje** (el orden importa):

1. Se verifica la firma sobre el cuerpo crudo. Si no coincide → 401.
2. Remitente: el número de Franco (`WHATSAPP_NUMERO_AUTORIZADO`) va con el
   flujo completo; un número vinculado a otra persona (`whatsapp_vinculos`,
   ADR-0013) va en modo básico, con **su** usuario y **su** workspace;
   cualquier otro se ignora (se loguea enmascarado, sin guardar el texto).
3. Dedupe: ``INSERT OR IGNORE`` del wamid. Meta reintenta hasta 7 días si no
   recibe 200 a tiempo, y un arranque en frío de Fly alcanza para eso.
4. Se responde 200 **enseguida** y el mensaje va a una cola con **un solo**
   hilo trabajador: los mensajes se procesan en orden (un "sí" nunca se
   adelanta al gasto que confirma) y sin dos escrituras compitiendo.
5. Si el procesamiento falla, la fila queda en ``resultado='error'`` y se le
   avisa a Franco por WhatsApp. El dedupe no puede convertir un fallo en
   silencio.

**Cola de salida (Fase B):** lo que el bot manda por su cuenta (los
briefings) solo es gratis dentro de la ventana de 24 h desde el último mensaje
de Franco. Si la ventana está abierta sale en el momento; si no, queda en
``whatsapp_salientes`` y sale apenas Franco escribe, antes de contestarle.
No hay un camino pago (ADR-0008). **Solo los mensajes de Franco** abren su
ventana y destraban la cola: los de otra persona no la tocan (ADR-0013).

**Archivos (Fase D, paso 3):** un documento o una foto se baja de Meta
**primero** (la URL vence en minutos), a memoria y nunca a disco; se reconoce
por el contenido (`archivos.tipo_de_contenido`) y se le pasa a
`procesar_archivo`. Lo que no es Excel, PDF ni foto se contesta sin leerlo.

`core/` no importa `places/`: la lógica de los comandos, de los archivos y
del briefing llega inyectada (`procesar`, `procesar_archivo`, `componer`), y
quien la conecta es `api.py`.
"""

from __future__ import annotations

import hmac
import json
import logging
import os
import queue
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable, Optional
from urllib.parse import parse_qsl, urlsplit
from zoneinfo import ZoneInfo

from core.api import vinculos
from core.api import whatsapp_meta as wa
from core.api.archivos import ArchivoRecibido, tipo_de_contenido
from core.api.balances_fuentes import CalendarioNoDisponible
from core.context import set_current_workspace_id
from core.db import connect

log = logging.getLogger("superapp.api")

ZONA = ZoneInfo("America/Argentina/Buenos_Aires")
#: Un webhook de Meta pesa unos pocos KB; esto corta cualquier abuso.
MAX_CUERPO = 1_000_000

PRIVACIDAD_HTML = """<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Política de privacidad — SuperApp</title></head>
<body style="font-family:sans-serif;max-width:40rem;margin:2rem auto;padding:0 1rem;line-height:1.5">
<h1>Política de privacidad</h1>
<p>Esta aplicación es de uso personal y familiar. La usan su dueño y las
personas a las que él habilita.</p>
<p>Los mensajes de WhatsApp que recibe vienen solo de números habilitados por el
dueño. Se usan para registrar los gastos, ingresos y consultas de cada persona
en su propio espacio de la base de datos, y no se comparten con terceros.</p>
<p>Los mensajes de cualquier otro número se descartan sin guardar su contenido.</p>
</body></html>
"""

#: (conexión, texto, user_id, wamid) → Respuesta. El wamid viaja a Google como id_solicitud.
Procesar = Callable[[sqlite3.Connection, str, int, str], Any]
#: (conexión, archivo ya bajado, user_id, wamid) → Respuesta (Fase D, paso 3).
ProcesarArchivo = Callable[[sqlite3.Connection, ArchivoRecibido, int, str], Any]
Enviar = Callable[[wa.ConfigWhatsApp, str, str], list]
#: (config, id del archivo en Meta) → bytes. `wa.ArchivoNoDisponible` si no se pudo.
Descargar = Callable[[wa.ConfigWhatsApp, str], bytes]

#: Una persona en modo básico (ADR-0013) manda un archivo: no se baja ni se lee.
SOLO_TEXTO_BASICO = ("Por ahora te entiendo solo texto: mandame el gasto escrito, por "
                     "ejemplo *2500, super*. Mandá *ayuda* para ver cómo cargar.")
NO_ENTIENDO_ESTE_TIPO = ("Por ahora entiendo texto, archivos (el extracto en Excel o el "
                         "resumen en PDF) y fotos. Mandá *ayuda* para ver cómo cargar.")
#: (conexión, texto de Gemini, tipo, user_id) → texto final. `ValueError` si no sirve.
Componer = Callable[[sqlite3.Connection, str, str, int], str]
#: (conexión, cuerpo del POST, user_id) → texto de la lista de balances o del resumen (ADR-0011).
#: `ValueError` si el pedido no sirve; `CalendarioNoDisponible` si Nasdaq no contestó.
ArmarBalances = Callable[[sqlite3.Connection, dict, int], str]

#: Meta deja mandar texto gratis hasta 24 h después del último mensaje de
#: Franco. Se deja un margen para no mandar justo en el borde.
VENTANA = timedelta(hours=23, minutes=50)
AVISO_PENDIENTES = "📬 Te guardé esto mientras no hablábamos:"


def token_api_desde_entorno() -> Optional[str]:
    """`SUPERAPP_API_TOKEN`, o None si no está: sin default, la ruta responde 503."""
    return os.environ.get("SUPERAPP_API_TOKEN", "").strip() or None


@dataclass
class _Trabajo:
    mensaje: wa.MensajeEntrante
    cfg: wa.ConfigWhatsApp
    user_id: int
    #: El workspace del remitente: el de la config para Franco, el del vínculo
    #: para otra persona. Nunca se mezclan (ADR-0013).
    workspace_id: Optional[int] = None
    #: True = Franco (flujo completo). False = otra persona, en modo básico.
    duenio: bool = True


def ahora_ar() -> datetime:
    return datetime.now(ZONA)


#: Lo que Meta llama a los tipos que se leen (su `mime_type`).
_MIMES_QUE_LEO = ("application/pdf", "image/jpeg", "image/png", "image/webp",
                  "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _es_de_los_que_leo(mime: Optional[str]) -> bool:
    return (mime or "").split(";")[0].strip().lower() in _MIMES_QUE_LEO


def _texto_para_registrar(m: wa.MensajeEntrante) -> Optional[str]:
    """Lo que queda en `whatsapp_mensajes.texto`. De un archivo, solo qué era
    (el contenido nunca se guarda): «[document] extracto.xlsx · texto al pie»."""
    if m.archivo is None:
        return m.texto
    detalle = " · ".join(p for p in (m.archivo.nombre, m.archivo.pie) if p)
    return f"[{m.tipo}] {detalle}".strip()


def _enmascarar(numero: str) -> str:
    d = wa.digitos(numero)
    return d[:4] + "…" + d[-2:] if len(d) > 6 else "…"


class ServidorAPI(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(
        self,
        direccion: tuple[str, int],
        *,
        procesar: Procesar,
        enviar: Enviar = wa.enviar_texto,
        cargar_config: Callable[[], wa.ConfigWhatsApp] = wa.ConfigWhatsApp.desde_entorno,
        componer: Optional[Componer] = None,
        cargar_token_api: Callable[[], Optional[str]] = token_api_desde_entorno,
        db_path: Optional[Path] = None,
        procesar_archivo: Optional[ProcesarArchivo] = None,
        descargar: Descargar = wa.descargar_archivo,
        balances: Optional[ArmarBalances] = None,
        procesar_basico: Optional[Procesar] = None,
    ):
        super().__init__(direccion, _Manejador)
        self.procesar = procesar
        # Modo básico (ADR-0013): sin él, los números vinculados se ignoran.
        self.procesar_basico = procesar_basico
        self.procesar_archivo = procesar_archivo
        self.descargar = descargar
        self.enviar = enviar
        self.cargar_config = cargar_config
        self.componer = componer
        self.balances = balances
        self.cargar_token_api = cargar_token_api
        self.db_path = db_path
        # Un solo envío de la cola a la vez: si el hilo trabajador entrega
        # pendientes mientras llega un briefing nuevo, ninguno sale dos veces.
        self._lock_salida = threading.Lock()
        self.cola: "queue.Queue[_Trabajo]" = queue.Queue()
        self._trabajador = threading.Thread(target=self._trabajar, name="whatsapp", daemon=True)
        self._trabajador.start()

    # -- cola --------------------------------------------------------------

    def _trabajar(self) -> None:
        while True:
            trabajo = self.cola.get()
            try:
                self._procesar_uno(trabajo)
            except Exception:  # noqa: BLE001 — el hilo no puede morir; queda en el log
                log.exception("Error inesperado en el hilo de WhatsApp")
            finally:
                self.cola.task_done()

    def _procesar_uno(self, t: _Trabajo) -> None:
        m, cfg = t.mensaje, t.cfg
        # Se le pasa al canal el `from` tal como vino; el formato con que Meta
        # acepta el envío (en AR, sin el 9) lo resuelve `wa.enviar_texto`.
        destino = wa.digitos(m.remitente)
        if not t.duenio and m.archivo is not None:
            # Modo básico: un archivo ni se baja (nada de extractos ni de fotos a Gemini).
            self._marcar(m.wamid, "rechazado")
            self._avisar(cfg, destino, SOLO_TEXTO_BASICO)
            return
        # Un archivo se baja **antes que nada**: la URL de Meta vence en minutos.
        archivo, problema = self._bajar(m, cfg) if m.archivo is not None else (None, None)
        if t.duenio:
            # Franco acaba de escribir: la ventana de 24 h está abierta. Primero
            # sale lo que estaba guardado, después la respuesta a su mensaje.
            self.entregar_pendientes(cfg)
        if problema is not None:
            resultado, texto = problema
            self._marcar(m.wamid, resultado)
            self._avisar(cfg, destino, texto)
            return
        if archivo is None and (m.tipo != "text" or not m.texto):
            self._marcar(m.wamid, "ignorado")
            # A otra persona no se la invita a mandar archivos que no se le leen.
            self._avisar(cfg, destino, NO_ENTIENDO_ESTE_TIPO if t.duenio else SOLO_TEXTO_BASICO)
            return
        if archivo is not None and self.procesar_archivo is None:
            self._marcar(m.wamid, "rechazado")
            self._avisar(cfg, destino, f"Recibí {archivo.describir()}, pero todavía no sé "
                                       "leer archivos.")
            return

        # Los contextvars arrancan vacíos en cada hilo: el workspace se fija acá,
        # el **del remitente** (ADR-0013).
        set_current_workspace_id(t.workspace_id)
        conn = connect(self.db_path)
        try:
            if archivo is not None:
                respuesta = self.procesar_archivo(conn, archivo, t.user_id, m.wamid)
            elif t.duenio:
                respuesta = self.procesar(conn, m.texto, t.user_id, m.wamid)
            else:
                respuesta = self.procesar_basico(conn, m.texto, t.user_id, m.wamid)
            conn.execute(
                "UPDATE whatsapp_mensajes SET resultado = ?, transaccion_id = ? WHERE wamid = ?",
                (respuesta.resultado, respuesta.transaccion_id, m.wamid),
            )
        except Exception:
            log.exception("Falló el procesamiento del mensaje %s", m.wamid)
            conn.execute("UPDATE whatsapp_mensajes SET resultado = 'error' WHERE wamid = ?",
                         (m.wamid,))
            self._avisar(cfg, destino, "⚠️ Algo falló procesando tu mensaje. Antes de "
                                       "reenviarlo, mirá con *resumen* si quedó cargado.")
            return
        finally:
            conn.close()
            set_current_workspace_id(None)
        self._avisar(cfg, destino, respuesta.texto)

    def _bajar(
        self, m: wa.MensajeEntrante, cfg: wa.ConfigWhatsApp
    ) -> tuple[Optional[ArchivoRecibido], Optional[tuple[str, str]]]:
        """(archivo, None) si se bajó y se reconoció; (None, (resultado, aviso)) si no.

        Queda **en memoria**: nunca se escribe en disco, así que después de
        leerlo no hay nada que borrar.
        """
        try:
            datos = self.descargar(cfg, m.archivo.media_id)
        except wa.ArchivoNoDisponible as e:
            log.error("No se pudo bajar el archivo de %s: %s", m.wamid, e)
            return None, ("error", f"⚠️ No pude bajar el archivo: {e}. Mandalo de nuevo.")
        tipo = tipo_de_contenido(datos)
        if tipo is None and _es_de_los_que_leo(m.archivo.mime):
            # Meta dice que es un Excel, un PDF o una foto y no llegó como tal:
            # la descarga salió mal, no es un archivo que no sé leer.
            log.error("Archivo %s: Meta dice %s pero llegaron %s bytes que no lo son",
                      m.wamid, m.archivo.mime, len(datos))
            return None, ("error", "⚠️ No pude bajar bien el archivo (no llegó entero). "
                                   "Mandalo de nuevo.")
        if tipo is None:
            log.info("Archivo %s de tipo desconocido (Meta dice %s)", m.wamid, m.archivo.mime)
            return None, ("rechazado", "No sé leer ese archivo. Mandame el extracto en Excel "
                                       "(.xlsx), el resumen de la tarjeta en PDF o una foto.")
        log.info("Archivo %s: %s, %s bytes", m.wamid, tipo, len(datos))
        archivo = ArchivoRecibido(tipo=tipo, datos=datos, nombre=m.archivo.nombre,
                                  pie=m.archivo.pie)
        return archivo, None

    def _avisar(self, cfg: wa.ConfigWhatsApp, destino: str, texto: str) -> None:
        try:
            self.enviar(cfg, destino, texto)
        except wa.CanalNoDisponible as e:
            # La carga ya está hecha (o no correspondía): lo que falló es la
            # respuesta. Queda en el log con el código de Meta.
            log.error("No se pudo responder por WhatsApp (código %s): %s", e.codigo, e)

    def _marcar(self, wamid: str, resultado: str) -> None:
        conn = connect(self.db_path)
        try:
            conn.execute("UPDATE whatsapp_mensajes SET resultado = ? WHERE wamid = ?",
                         (resultado, wamid))
        finally:
            conn.close()

    # -- cola de salida (Fase B) -------------------------------------------

    def ventana_abierta(self, conn: sqlite3.Connection, ahora: Optional[datetime] = None) -> bool:
        """¿Franco escribió hace menos de `VENTANA`? Sin ningún mensaje previo, no."""
        row = conn.execute(
            "SELECT valor FROM whatsapp_estado WHERE clave = 'ultimo_entrante'").fetchone()
        if row is None:
            return False
        ahora = ahora or ahora_ar()
        return ahora - datetime.fromisoformat(row["valor"]) < VENTANA

    def encolar_saliente(
        self, cfg: wa.ConfigWhatsApp, tipo: str, texto: str, id_origen: Optional[str]
    ) -> dict:
        """Guarda el mensaje y lo manda si la ventana está abierta.

        Devuelve `{"estado": "enviado" | "en_cola", "id": …}` y, si el mismo
        `id_origen` ya había llegado, `"repetido": True` sin mandar nada.
        """
        with self._lock_salida:
            conn = connect(self.db_path)
            try:
                cur = conn.execute(
                    "INSERT OR IGNORE INTO whatsapp_salientes (tipo, texto, id_origen, creado_en) "
                    "VALUES (?, ?, ?, ?)",
                    (tipo, texto, id_origen, ahora_ar().isoformat()),
                )
                if cur.rowcount == 0:
                    row = conn.execute(
                        "SELECT id, enviado_en FROM whatsapp_salientes WHERE id_origen = ?",
                        (id_origen,)).fetchone()
                    log.info("Briefing repetido (%s): ya estaba, no se manda de nuevo", id_origen)
                    return {"estado": "enviado" if row["enviado_en"] else "en_cola",
                            "id": row["id"], "repetido": True}
                fila = cur.lastrowid
                if not self.ventana_abierta(conn):
                    log.info("Ventana de 24 h cerrada: %s #%s queda en cola", tipo, fila)
                    return {"estado": "en_cola", "id": fila}
                enviado = self._mandar_saliente(conn, cfg, fila, texto)
                return {"estado": "enviado" if enviado else "en_cola", "id": fila}
            finally:
                conn.close()

    def entregar_pendientes(self, cfg: wa.ConfigWhatsApp) -> int:
        """Manda en orden lo que quedó en cola. Devuelve cuántos salieron."""
        with self._lock_salida:
            conn = connect(self.db_path)
            try:
                filas = conn.execute(
                    "SELECT id, texto FROM whatsapp_salientes WHERE enviado_en IS NULL "
                    "ORDER BY id").fetchall()
                salieron = 0
                for i, f in enumerate(filas):
                    texto = f"{AVISO_PENDIENTES}\n\n{f['texto']}" if i == 0 else f["texto"]
                    if not self._mandar_saliente(conn, cfg, f["id"], texto):
                        break  # el resto espera al próximo mensaje, sin perder el orden
                    salieron += 1
                return salieron
            finally:
                conn.close()

    def _mandar_saliente(
        self, conn: sqlite3.Connection, cfg: wa.ConfigWhatsApp, fila: int, texto: str
    ) -> bool:
        try:
            self.enviar(cfg, cfg.numero_autorizado, texto)
        except wa.CanalNoDisponible as e:
            log.error("Saliente #%s no salió (código %s): %s — queda en cola", fila, e.codigo, e)
            conn.execute("UPDATE whatsapp_salientes SET error = ? WHERE id = ?",
                         (f"{e.codigo}: {e}", fila))
            return False
        conn.execute("UPDATE whatsapp_salientes SET enviado_en = ?, error = NULL WHERE id = ?",
                     (ahora_ar().isoformat(), fila))
        return True

    # -- recepción ---------------------------------------------------------

    def recibir(self, payload: dict, cfg: wa.ConfigWhatsApp, user_id: int) -> int:
        """Registra y encola los mensajes válidos. Devuelve cuántos encoló."""
        mensajes, fallidos = wa.extraer_eventos(payload)
        for s in fallidos:
            for err in s.get("errors") or [{}]:
                log.error("Meta informó un envío fallido (código %s): %s",
                          err.get("code"), err.get("title") or err.get("message"))

        autorizado = wa.canonico(cfg.numero_autorizado)
        encolados = 0
        conn = connect(self.db_path)
        try:
            for m in mensajes:
                duenio = wa.canonico(m.remitente) == autorizado
                vinculo = None
                if not duenio and self.procesar_basico is not None:
                    vinculo = vinculos.buscar(conn, m.remitente)
                if not duenio and vinculo is None:
                    log.warning("Mensaje ignorado de un número no autorizado (%s)",
                                _enmascarar(m.remitente))
                    continue
                ahora = ahora_ar().isoformat()
                cur = conn.execute(
                    "INSERT OR IGNORE INTO whatsapp_mensajes "
                    "(wamid, recibido_en, remitente, texto) VALUES (?, ?, ?, ?)",
                    (m.wamid, ahora, m.remitente, _texto_para_registrar(m)),
                )
                if cur.rowcount == 0:
                    log.info("Mensaje repetido %s: Meta reintentó, se ignora", m.wamid)
                    continue
                if vinculo is not None:
                    # Otra persona (ADR-0013): no abre la ventana de Franco.
                    log.info("Mensaje %s de %s (tipo %s, vinculado a %s)", m.wamid,
                             _enmascarar(m.remitente), m.tipo, vinculo.username)
                    self.cola.put(_Trabajo(m, cfg, vinculo.user_id,
                                           workspace_id=vinculo.workspace_id, duenio=False))
                    encolados += 1
                    continue
                # El formato real del `from` todavía no se vio (ADR-0008): queda en el log.
                log.info("Mensaje %s de %s (tipo %s)", m.wamid, m.remitente, m.tipo)
                conn.execute(
                    "INSERT INTO whatsapp_estado (clave, valor, actualizado_en) "
                    "VALUES ('ultimo_entrante', ?, ?) ON CONFLICT(clave) DO UPDATE SET "
                    "valor = excluded.valor, actualizado_en = excluded.actualizado_en",
                    (ahora, ahora),
                )
                self.cola.put(_Trabajo(m, cfg, user_id, workspace_id=cfg.workspace_id))
                encolados += 1
        finally:
            conn.close()
        return encolados

    def resolver_usuario(self, cfg: wa.ConfigWhatsApp) -> int:
        """id del usuario configurado. `LookupError` si no existe o el workspace no es suyo."""
        conn = connect(self.db_path)
        try:
            row = conn.execute("SELECT id FROM usuarios WHERE username = ?",
                               (cfg.usuario,)).fetchone()
            if row is None:
                raise LookupError(f"SUPERAPP_DEFAULT_USER={cfg.usuario!r} no existe en usuarios")
            if cfg.workspace_id is not None:
                es_miembro = conn.execute(
                    "SELECT 1 FROM workspace_members WHERE workspace_id = ? AND user_id = ?",
                    (cfg.workspace_id, row["id"]),
                ).fetchone()
                if not es_miembro:
                    raise LookupError(
                        f"SUPERAPP_DEFAULT_WORKSPACE={cfg.workspace_id} no es de {cfg.usuario!r}")
            return int(row["id"])
        finally:
            conn.close()


class _Manejador(BaseHTTPRequestHandler):
    server: ServidorAPI
    server_version = "SuperAppAPI"
    sys_version = ""

    # -- utilidades --------------------------------------------------------

    def log_message(self, formato: str, *args) -> None:
        # Sin query string: ahí viaja el verify token de Meta.
        log.info("%s %s → %s", self.command, urlsplit(self.path).path,
                 args[1] if len(args) > 1 else "")

    def _responder(self, codigo: int, cuerpo: bytes, tipo: str) -> None:
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo: int, obj: dict) -> None:
        self._responder(codigo, json.dumps(obj).encode("utf-8"), "application/json")

    def _config(self) -> Optional[wa.ConfigWhatsApp]:
        try:
            return self.server.cargar_config()
        except wa.ConfigIncompleta as e:
            log.error("Webhook deshabilitado: %s", e)
            self._json(503, {"ok": False, "error": "sin_configurar"})
            return None

    # -- rutas -------------------------------------------------------------

    def do_GET(self) -> None:  # noqa: N802 — nombre que impone http.server
        partes = urlsplit(self.path)
        if partes.path == "/api/health":
            self._json(200, {"ok": True})
        elif partes.path == "/api/privacidad":
            self._responder(200, PRIVACIDAD_HTML.encode("utf-8"), "text/html; charset=utf-8")
        elif partes.path == "/api/whatsapp":
            cfg = self._config()
            if cfg is None:
                return
            challenge = wa.verificar_suscripcion(dict(parse_qsl(partes.query)), cfg.verify_token)
            if challenge is None:
                self._json(403, {"ok": False, "error": "verificacion_fallida"})
            else:
                self._responder(200, challenge.encode("utf-8"), "text/plain")
        else:
            self._json(404, {"ok": False, "error": "no_existe"})

    def do_POST(self) -> None:  # noqa: N802
        ruta = urlsplit(self.path).path
        if ruta == "/api/briefing":
            self._post_briefing()
            return
        if ruta == "/api/balances":
            self._post_balances()
            return
        if ruta != "/api/whatsapp":
            self._json(404, {"ok": False, "error": "no_existe"})
            return
        # El cuerpo se lee **antes** de cualquier rechazo: si se responde sin
        # leerlo, el cliente todavía está mandando y la conexión se corta
        # (en Windows, ConnectionResetError) en vez de recibir el 503.
        largo = int(self.headers.get("Content-Length") or 0)
        if largo <= 0 or largo > MAX_CUERPO:
            self._json(400, {"ok": False, "error": "cuerpo_invalido"})
            return
        cuerpo = self.rfile.read(largo)

        cfg = self._config()
        if cfg is None:
            return
        if not wa.firma_valida(cuerpo, self.headers.get("X-Hub-Signature-256"), cfg.app_secret):
            log.warning("POST /api/whatsapp con firma inválida: descartado")
            self._json(401, {"ok": False, "error": "firma_invalida"})
            return
        try:
            payload = json.loads(cuerpo)
        except json.JSONDecodeError:
            self._json(400, {"ok": False, "error": "json_invalido"})
            return

        try:
            user_id = self.server.resolver_usuario(cfg)
        except LookupError as e:
            log.error("Webhook deshabilitado: %s", e)
            self._json(503, {"ok": False, "error": "usuario_invalido"})
            return

        self.server.recibir(payload, cfg, user_id)
        self._json(200, {"ok": True})


    def _post_autorizado(self, ruta: str, habilitado: bool) -> Optional[tuple]:
        """Lo común de las rutas del Apps Script: cuerpo, Bearer, config y usuario.

        Devuelve `(cfg, datos, user_id)` o None si ya se contestó el error.
        """
        largo = int(self.headers.get("Content-Length") or 0)
        if largo <= 0 or largo > MAX_CUERPO:
            self._json(400, {"ok": False, "error": "cuerpo_invalido"})
            return None
        cuerpo = self.rfile.read(largo)  # antes de cualquier rechazo (ver do_POST)

        token = self.server.cargar_token_api()
        if token is None or not habilitado:
            log.error("%s deshabilitado: falta SUPERAPP_API_TOKEN", ruta)
            self._json(503, {"ok": False, "error": "sin_configurar"})
            return None
        recibido = self.headers.get("Authorization", "").removeprefix("Bearer ").strip()
        if not hmac.compare_digest(recibido.encode("utf-8"), token.encode("utf-8")):
            log.warning("POST %s con token inválido: descartado", ruta)
            self._json(401, {"ok": False, "error": "no_autorizado"})
            return None
        cfg = self._config()
        if cfg is None:
            return None
        try:
            datos = json.loads(cuerpo)
            if not isinstance(datos, dict):
                raise TypeError("el cuerpo tiene que ser un objeto")
        except (json.JSONDecodeError, TypeError) as e:
            self._json(400, {"ok": False, "error": "json_invalido", "detalle": str(e)})
            return None
        try:
            user_id = self.server.resolver_usuario(cfg)
        except LookupError as e:
            log.error("%s deshabilitado: %s", ruta, e)
            self._json(503, {"ok": False, "error": "usuario_invalido"})
            return None
        return cfg, datos, user_id

    def _post_briefing(self) -> None:
        """Briefing de Gemini (vía Apps Script) → se arma y sale por la cola."""
        leido = self._post_autorizado("/api/briefing", self.server.componer is not None)
        if leido is None:
            return
        cfg, datos, user_id = leido
        texto = datos.get("texto")
        tipo = datos.get("tipo") or "briefing"
        id_origen = datos.get("id") or None
        if not isinstance(texto, str) or not isinstance(tipo, str):
            self._json(400, {"ok": False, "error": "json_invalido",
                             "detalle": "texto y tipo tienen que ser texto"})
            return

        set_current_workspace_id(cfg.workspace_id)
        conn = connect(self.server.db_path)
        try:
            final = self.server.componer(conn, texto, tipo, user_id)
        except ValueError as e:
            self._json(400, {"ok": False, "error": "parametros_invalidos", "detalle": str(e)})
            return
        finally:
            conn.close()
            set_current_workspace_id(None)

        resultado = self.server.encolar_saliente(
            cfg, tipo, final, str(id_origen) if id_origen else None)
        self._json(200, {"ok": True, **resultado})

    def _post_balances(self) -> None:
        """Balances (ADR-0011): el Apps Script pone el reloj y la SuperApp arma el mensaje.

        * `{"accion": "semana", "lunes": "AAAA-MM-DD", "id": …}`: la lista del domingo.
        * `{"accion": "resumen", "fecha": "AAAA-MM-DD", "empresas": [{"ticker",
          "momento"}], "id": …}`: el resumen del día (los 📊 que leyó del Calendar).

        Un `id` que ya llegó no rearma nada (si no, la lista guardada cambiaría
        y los números de la que Franco ya tiene dejarían de coincidir). Si
        Nasdaq no contesta la lista: 503, y el Apps Script reintenta a los 10
        minutos. En el resumen, un precio que Yahoo no da sale `s/d` en el texto.
        """
        leido = self._post_autorizado("/api/balances", self.server.balances is not None)
        if leido is None:
            return
        cfg, datos, user_id = leido
        id_origen = datos.get("id")
        tipo = {"semana": "balances", "resumen": "balances_resumen"}.get(datos.get("accion"))
        if tipo is None or not isinstance(id_origen, str) or not id_origen:
            self._json(400, {"ok": False, "error": "parametros_invalidos",
                             "detalle": "hacen falta accion ('semana' o 'resumen') e id"})
            return

        set_current_workspace_id(cfg.workspace_id)
        conn = connect(self.server.db_path)
        try:
            previo = conn.execute("SELECT id, enviado_en FROM whatsapp_salientes "
                                  "WHERE id_origen = ?", (id_origen,)).fetchone()
            if previo is not None:
                log.info("Balances repetidos (%s): ya estaban, no se rearman", id_origen)
                self._json(200, {"ok": True, "estado": "enviado" if previo["enviado_en"]
                                 else "en_cola", "id": previo["id"], "repetido": True})
                return
            texto = self.server.balances(conn, datos, user_id)
        except ValueError as e:
            self._json(400, {"ok": False, "error": "parametros_invalidos", "detalle": str(e)})
            return
        except CalendarioNoDisponible as e:
            log.error("Lista de balances sin calendario: %s", e)
            self._json(503, {"ok": False, "error": "calendario_no_disponible", "detalle": str(e)})
            return
        finally:
            conn.close()
            set_current_workspace_id(None)

        resultado = self.server.encolar_saliente(cfg, tipo, texto, id_origen)
        self._json(200, {"ok": True, **resultado})


def crear_servidor(host: str, puerto: int, **dependencias) -> ServidorAPI:
    return ServidorAPI((host, puerto), **dependencias)
