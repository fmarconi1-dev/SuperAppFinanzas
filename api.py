"""Arranque de la API (Fase A y B, ADR-0008). Lo lanza `docker-entrypoint.sh`.

Escucha en 127.0.0.1:8000 (no se expone: nginx le pasa `/api/`). Si se cae,
el entrypoint la vuelve a levantar.
"""

from __future__ import annotations

import logging
import os
from datetime import date
from typing import Optional

from core.api import balances_fuentes
from core.api.cotizaciones import oficial_vendedor
from core.api.gemini import ClienteGemini
from core.api.google import ClienteAgenda
from core.api.servidor import ahora_ar, crear_servidor
from core.db import init_db
from core.workspaces import resolve_workspace_id
from places.finanzas.core import balances, briefing
from places.finanzas.core.comandos import procesar, procesar_archivo


def _procesar(conn, texto: str, user_id: int, id_mensaje: Optional[str] = None):
    # La agenda se lee del entorno en cada mensaje: si faltan sus variables,
    # los comandos de agenda lo dicen y todo lo demás anda igual.
    return procesar(conn, texto, user_id=user_id, agenda=ClienteAgenda.desde_entorno(),
                    id_mensaje=id_mensaje, cotizador=oficial_vendedor,
                    fuentes_balances=balances_fuentes, traductor=_traductor())


def _procesar_basico(conn, texto: str, user_id: int, id_mensaje: Optional[str] = None):
    # Otra persona con su propio Secretario (ADR-0013). A propósito **sin** agenda,
    # Gemini, cotizador ni balances: nada de lo de Franco le llega, ni su Google.
    return procesar(conn, texto, user_id=user_id, id_mensaje=id_mensaje, basico=True)


def _traductor() -> Optional[ClienteGemini]:
    # Lenguaje natural (ADR-0012): apagado hasta probarlo con frases reales
    # (paso 2 del plan). Se prende con LENGUAJE_NATURAL=1 y necesita GEMINI_API_KEY.
    if os.environ.get("LENGUAJE_NATURAL", "").strip() != "1":
        return None
    return ClienteGemini.desde_entorno()


def _estado_lenguaje() -> str:
    """Una línea para `fly logs` que dice si el lenguaje natural quedó prendido.

    Sirve para confirmar `fly secrets set LENGUAJE_NATURAL=1` sin mandar un
    WhatsApp: el reinicio que provoca el secret la deja escrita al arrancar.
    Nunca nombra la clave.
    """
    if os.environ.get("LENGUAJE_NATURAL", "").strip() != "1":
        return "Lenguaje natural: APAGADO (falta LENGUAJE_NATURAL=1)"
    cliente = ClienteGemini.desde_entorno()
    if cliente is None:
        return "Lenguaje natural: APAGADO (LENGUAJE_NATURAL=1 pero falta GEMINI_API_KEY)"
    return f"Lenguaje natural: ENCENDIDO (modelo {cliente.modelo})"


def _procesar_archivo(conn, archivo, user_id: int, id_mensaje: Optional[str] = None):
    # El dólar de los consumos en USD de las tarjetas (ArgentinaDatos, gratis) y,
    # para las fotos, Gemini en el plan gratuito (sin GEMINI_API_KEY no se leen).
    return procesar_archivo(conn, archivo, user_id=user_id, cotizador=oficial_vendedor,
                            lector_fotos=ClienteGemini.desde_entorno())


def _componer(conn, texto: str, tipo: str, user_id: int) -> str:
    return briefing.componer(conn, texto, tipo, user_id=user_id, hoy=ahora_ar().date())


def _fecha(datos: dict, campo: str) -> date:
    try:
        return date.fromisoformat(str(datos.get(campo)))
    except ValueError:
        raise ValueError(f"'{campo}' tiene que ser una fecha AAAA-MM-DD") from None


def _balances(conn, datos: dict, user_id: int) -> str:
    # Balances (ADR-0011). "resumen": el del día, con los 📊 que el Apps Script
    # leyó del Calendar y los precios de Yahoo. "semana": la lista del domingo,
    # con el calendario de Nasdaq y el S&P 500 de Wikipedia.
    if datos.get("accion") == "resumen":
        empresas = datos.get("empresas")
        if not isinstance(empresas, list) or not 1 <= len(empresas) <= 60 or not all(
                isinstance(e, dict) and isinstance(e.get("ticker"), str) and e["ticker"].strip()
                and e.get("momento", "") in ("pre", "post", "", None) for e in empresas):
            raise ValueError("'empresas' tiene que ser una lista de 1 a 60 {ticker, momento}")
        return balances.resumen_del_dia(_fecha(datos, "fecha"), empresas, balances_fuentes)
    lunes = _fecha(datos, "lunes")
    if lunes.weekday() != 0:
        raise ValueError(f"{lunes} no es lunes")
    return balances.armar(conn, workspace_id=resolve_workspace_id(conn, user_id), lunes=lunes,
                          fuentes=balances_fuentes, ahora=ahora_ar())


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="[api] %(levelname)s %(name)s: %(message)s")
    init_db()
    host = os.environ.get("API_HOST", "127.0.0.1")
    puerto = int(os.environ.get("API_PORT", "8000"))
    servidor = crear_servidor(host, puerto, procesar=_procesar, componer=_componer,
                              procesar_archivo=_procesar_archivo, balances=_balances,
                              procesar_basico=_procesar_basico)
    logging.getLogger("superapp.api").info("Escuchando en %s:%s", host, puerto)
    logging.getLogger("superapp.api").info(_estado_lenguaje())
    servidor.serve_forever()


if __name__ == "__main__":
    main()
