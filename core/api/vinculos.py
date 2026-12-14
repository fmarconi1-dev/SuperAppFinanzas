"""Otros números de WhatsApp, cada uno con su propio Secretario (ADR-0013).

El número de Franco **no pasa por acá**: es `WHATSAPP_NUMERO_AUTORIZADO`, con
el flujo completo de siempre. Cada fila de `whatsapp_vinculos` es otra persona
(hoy, una familiar de Franco) que creó su cuenta en la web: sus mensajes se
cargan a **su** usuario y a **su** espacio personal, en modo básico (gastos,
`resumen`, `deshacer`, `ayuda`).

Un número que no es el de Franco ni está acá se sigue ignorando sin guardar su
contenido. Vincular lo hace solo Franco, con `scripts/vincular_whatsapp.py`:
no hay forma de vincularse desde WhatsApp.
"""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from core.api.whatsapp_meta import canonico, digitos
from core.workspaces import ensure_personal_workspace


class VinculoInvalido(ValueError):
    """No se puede vincular (o desvincular) así. El texto es para Franco."""


@dataclass(frozen=True)
class Vinculo:
    numero: str
    user_id: int
    workspace_id: int
    username: str = ""


def es_duenio(username: Optional[str]) -> bool:
    """¿Es Franco (`SUPERAPP_DEFAULT_USER`)? Lo suyo (su agenda de Google, su cola
    de briefings) solo se le muestra a él. Sin la variable (la PC, los tests)
    todos lo son: es la app de un solo usuario de siempre.
    """
    duenio = os.environ.get("SUPERAPP_DEFAULT_USER", "").strip()
    return not duenio or (username or "").strip() == duenio


def numero_valido(numero: str) -> str:
    """El número en forma canónica, o `VinculoInvalido` si no parece un celular."""
    d = digitos(numero)
    if len(d) < 10 or len(d) > 15:
        raise VinculoInvalido(
            f"«{numero}» no parece un número de WhatsApp: va con código de país, "
            "por ejemplo 5491123456789.")
    return canonico(d)


def buscar(conn: sqlite3.Connection, numero: str) -> Optional[Vinculo]:
    """El vínculo de ese remitente, o None.

    Solo vale si el usuario **sigue siendo miembro** del workspace: si dejó de
    serlo, el número se ignora como uno desconocido.
    """
    row = conn.execute(
        "SELECT v.numero, v.user_id, v.workspace_id, u.username FROM whatsapp_vinculos v "
        "JOIN usuarios u ON u.id = v.user_id "
        "JOIN workspace_members m ON m.workspace_id = v.workspace_id AND m.user_id = v.user_id "
        "WHERE v.numero = ?",
        (canonico(numero),),
    ).fetchone()
    if row is None:
        return None
    return Vinculo(row["numero"], int(row["user_id"]), int(row["workspace_id"]), row["username"])


def vincular(conn: sqlite3.Connection, *, username: str, numero: str, numero_duenio: str,
             duenio: str, ahora: datetime) -> Vinculo:
    """Ata `numero` al espacio personal de `username`. Un número por persona.

    Si la persona ya tenía otro número, se reemplaza. No se puede vincular el
    número de Franco ni el usuario de Franco (`duenio`): esos van por el
    camino de siempre.
    """
    num = numero_valido(numero)
    if num == canonico(numero_duenio):
        raise VinculoInvalido("Ese es tu número: ya está configurado en el servidor.")
    usuario = conn.execute("SELECT id, username FROM usuarios WHERE username = ?",
                           (username.strip(),)).fetchone()
    if usuario is None:
        raise VinculoInvalido(
            f"No existe el usuario «{username}». Primero tiene que crear su cuenta en la web.")
    if usuario["username"] == duenio:
        raise VinculoInvalido("Ese es tu usuario: tu WhatsApp ya está configurado en el servidor.")
    ocupado = conn.execute("SELECT u.username FROM whatsapp_vinculos v JOIN usuarios u "
                           "ON u.id = v.user_id WHERE v.numero = ?", (num,)).fetchone()
    if ocupado is not None and ocupado["username"] != usuario["username"]:
        raise VinculoInvalido(
            f"Ese número ya está vinculado a «{ocupado['username']}». Desvinculalo primero.")
    wid = ensure_personal_workspace(conn, int(usuario["id"]))
    conn.execute("DELETE FROM whatsapp_vinculos WHERE user_id = ?", (usuario["id"],))
    conn.execute(
        "INSERT INTO whatsapp_vinculos (numero, user_id, workspace_id, creado_en) "
        "VALUES (?, ?, ?, ?)",
        (num, usuario["id"], wid, ahora.isoformat()),
    )
    return Vinculo(num, int(usuario["id"]), wid, usuario["username"])


def desvincular(conn: sqlite3.Connection, username: str) -> Optional[str]:
    """Borra el vínculo de `username`. Devuelve el número que tenía, o None."""
    row = conn.execute(
        "SELECT v.numero, v.user_id FROM whatsapp_vinculos v JOIN usuarios u "
        "ON u.id = v.user_id WHERE u.username = ?", (username.strip(),)).fetchone()
    if row is None:
        return None
    conn.execute("DELETE FROM whatsapp_vinculos WHERE user_id = ?", (row["user_id"],))
    return row["numero"]


def listar(conn: sqlite3.Connection) -> list[Vinculo]:
    rows = conn.execute(
        "SELECT v.numero, v.user_id, v.workspace_id, u.username FROM whatsapp_vinculos v "
        "JOIN usuarios u ON u.id = v.user_id ORDER BY u.username").fetchall()
    return [Vinculo(r["numero"], int(r["user_id"]), int(r["workspace_id"]), r["username"])
            for r in rows]
