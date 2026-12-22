"""M27: `banco_filas` admite filas iguales sin perder datos ni emparejamientos."""

import sqlite3

from core.db import connect, init_db

VIEJA = """
CREATE TABLE banco_filas (
    id INTEGER PRIMARY KEY AUTOINCREMENT, workspace_id INTEGER NOT NULL,
    orden INTEGER NOT NULL, fecha TEXT NOT NULL, monto INTEGER NOT NULL,
    saldo INTEGER NOT NULL, tipo TEXT NOT NULL, comercio TEXT, cotizacion REAL,
    tratamiento TEXT NOT NULL, estado TEXT NOT NULL,
    UNIQUE (workspace_id, fecha, monto, saldo)
)
"""


def _foto(conn, tabla):
    return [dict(r) for r in conn.execute(f"SELECT * FROM {tabla} ORDER BY id")]


def test_migra_la_tabla_vieja_sin_perder_nada(tmp_path):
    ruta = tmp_path / "vieja.db"
    init_db(ruta)
    conn = connect(ruta)
    conn.execute("DROP TABLE banco_filas")
    conn.execute(VIEJA)
    for i in (1, 2, 3):
        conn.execute("INSERT INTO banco_filas (workspace_id, orden, fecha, monto, saldo, tipo, "
                     "tratamiento, estado) VALUES (1, ?, '2026-12-14', ?, 0, 'X', 'gasto', "
                     "'cargada')", (i, i))
        conn.execute("INSERT INTO emparejamientos (workspace_id, banco_fila_id, rol, creado_en) "
                     "VALUES (1, ?, 'mismo', 'x')", (i,))
    # Un id ya usado y borrado (un `deshacer`): no se puede volver a repartir.
    conn.execute("DELETE FROM banco_filas WHERE id = 3")
    filas, pares = _foto(conn, "banco_filas"), _foto(conn, "emparejamientos")
    conn.close()

    init_db(ruta)
    init_db(ruta)

    conn = connect(ruta)
    assert [{k: v for k, v in f.items() if k != "repeticion"}
            for f in _foto(conn, "banco_filas")] == filas
    assert _foto(conn, "emparejamientos") == pares and len(pares) == 2
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    assert conn.execute("PRAGMA foreign_key_check").fetchall() == []
    nueva = conn.execute(
        "INSERT INTO banco_filas (workspace_id, orden, fecha, monto, saldo, repeticion, tipo, "
        "tratamiento, estado) VALUES (1, 4, '2026-12-14', 1, 0, 1, 'X', 'gasto', 'cargada')")
    assert nueva.lastrowid == 4
    # La FK sigue apuntando a la tabla nueva.
    conn.execute("DELETE FROM banco_filas WHERE id = 1")
    assert len(_foto(conn, "emparejamientos")) == 1
    conn.close()
