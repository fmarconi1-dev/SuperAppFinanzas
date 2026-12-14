"""Habilitar el WhatsApp de otra persona en su propio Secretario (ADR-0013).

Lo corre **Franco**, dentro de la máquina de Fly (ahí está la base y los
secretos), después de que la persona creó su cuenta en la web:

    fly ssh console -a superapp-finanzas -C "python /app/scripts/vincular_whatsapp.py usuarios"
    fly ssh console -a superapp-finanzas -C "python /app/scripts/vincular_whatsapp.py vincular <usuario> <549…>"
    fly ssh console -a superapp-finanzas -C "python /app/scripts/vincular_whatsapp.py listar"
    fly ssh console -a superapp-finanzas -C "python /app/scripts/vincular_whatsapp.py desvincular <usuario>"

`usuarios` muestra quién tiene cuenta (para saber el usuario exacto). `vincular`
ata el número al espacio personal de esa persona: desde ese momento lo que
mande por WhatsApp se le carga a ella, en modo básico. Un número por persona
(volver a vincular reemplaza el anterior). El número va con código de país;
con o sin el 9 da igual.

El paso a paso completo (Meta, el código de invitación, qué le decís a la
persona) está en `docs/SUMAR-UNA-PERSONA.md`.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.api import vinculos  # noqa: E402
from core.api.servidor import ahora_ar  # noqa: E402
from core.db import connect, init_db  # noqa: E402


def _enmascarar(numero: str) -> str:
    return numero[:4] + "…" + numero[-2:] if len(numero) > 6 else numero


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Vincular el WhatsApp de otra persona (ADR-0013).")
    sub = p.add_subparsers(dest="accion", required=True)
    sub.add_parser("usuarios", help="usuarios con cuenta y si tienen WhatsApp vinculado")
    sub.add_parser("listar", help="números vinculados")
    v = sub.add_parser("vincular", help="ata un número al espacio personal de un usuario")
    v.add_argument("usuario")
    v.add_argument("numero")
    d = sub.add_parser("desvincular", help="saca el número de un usuario")
    d.add_argument("usuario")
    args = p.parse_args(argv)

    init_db()
    duenio = os.environ.get("SUPERAPP_DEFAULT_USER", "").strip()
    numero_duenio = os.environ.get("WHATSAPP_NUMERO_AUTORIZADO", "").strip()
    conn = connect()
    try:
        if args.accion == "usuarios":
            ligados = {x.username: x.numero for x in vinculos.listar(conn)}
            for u in conn.execute("SELECT username, fullname FROM usuarios ORDER BY id"):
                if u["username"] == duenio:
                    marca = "(vos: tu WhatsApp está en los secretos de Fly)"
                elif u["username"] in ligados:
                    marca = f"WhatsApp {_enmascarar(ligados[u['username']])}"
                else:
                    marca = "sin WhatsApp"
                print(f"  {u['username']:<20} {u['fullname'] or '':<28} {marca}")
            return 0
        if args.accion == "listar":
            filas = vinculos.listar(conn)
            if not filas:
                print("No hay números vinculados.")
            for x in filas:
                print(f"  {x.username:<20} {_enmascarar(x.numero)}  (espacio {x.workspace_id})")
            return 0
        if args.accion == "desvincular":
            numero = vinculos.desvincular(conn, args.usuario)
            print(f"Listo: {args.usuario} ya no tiene WhatsApp ({_enmascarar(numero)})." if numero
                  else f"{args.usuario} no tenía un número vinculado. No cambié nada.")
            return 0

        if not duenio or not numero_duenio:
            print("ERROR: faltan SUPERAPP_DEFAULT_USER o WHATSAPP_NUMERO_AUTORIZADO en el "
                  "entorno. Correlo dentro de Fly (fly ssh console), donde están los secretos.")
            return 2
        conn.execute("BEGIN IMMEDIATE")
        try:
            x = vinculos.vincular(conn, username=args.usuario, numero=args.numero,
                                  numero_duenio=numero_duenio, duenio=duenio, ahora=ahora_ar())
            conn.execute("COMMIT")
        except BaseException:
            conn.execute("ROLLBACK")
            raise
        print(f"Listo: el WhatsApp {_enmascarar(x.numero)} queda vinculado a {x.username} "
              f"(espacio personal {x.workspace_id}).")
        print("Recordá: su número tiene que estar en la lista del panel de Meta (con el 9), "
              "y la persona le escribe primero al Secretario.")
        return 0
    except vinculos.VinculoInvalido as e:
        print(f"ERROR: {e}")
        return 1
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
