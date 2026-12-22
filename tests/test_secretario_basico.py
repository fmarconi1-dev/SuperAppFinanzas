"""Otra persona con su propio Secretario, en modo básico (ADR-0013).

Lo que se prueba es que **nunca se crucen** Franco y ella: el *sí* de uno no
confirma lo del otro, el *deshacer* de uno no borra lo del otro, sus gastos van
a su espacio aunque la config apunte al de Franco, sus mensajes no abren la
ventana de 24 h de Franco ni le vacían la cola, y nada de lo de Franco (Google,
Gemini, conciliación) le llega. Mismo servidor HTTP real que
`test_api_whatsapp.py`; lo único falso es el envío a Meta.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
import urllib.request
from datetime import date, datetime

import pytest

import api
import core.db as core_db
from core.api import vinculos
from core.api import whatsapp_meta as wa
from core.api.servidor import SOLO_TEXTO_BASICO, ZONA, crear_servidor
from core.context import set_current_workspace_id
from core.db import connect, init_db
from core.workspaces import ensure_personal_workspace
from places.finanzas.core import comandos

SECRETO = "secreto-de-la-app"
FRANCO = "5491100001111"
ELLA = "5491122223333"
DESCONOCIDO = "5491199998888"
AHORA = datetime(2026, 12, 14, 12, 0, tzinfo=ZONA)


def _cfg(workspace_id=None):
    return wa.ConfigWhatsApp(token="tok", phone_number_id="123", app_secret=SECRETO,
                             verify_token="verif", numero_autorizado=FRANCO, usuario="franco",
                             workspace_id=workspace_id)


@pytest.fixture()
def entorno(tmp_path, monkeypatch):
    db_path = tmp_path / "finanzas.db"
    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")
    init_db(db_path)
    set_current_workspace_id(None)
    conn = connect(db_path)
    conn.execute("INSERT OR IGNORE INTO usuarios (id, username, fullname) "
                 "VALUES (1, 'franco', 'Franco')")
    conn.execute("UPDATE usuarios SET username = 'franco' WHERE id = 1")
    conn.execute("INSERT INTO usuarios (id, username, fullname) VALUES (2, 'ana', 'Ana')")
    ws_franco = ensure_personal_workspace(conn, 1)
    conn.execute("INSERT OR IGNORE INTO categorias (motivo, grupo, user_id, workspace_id) "
                 "VALUES ('Nafta', 'Gasto Variable', 1, ?)", (ws_franco,))
    vinculo = vinculos.vincular(conn, username="ana", numero=ELLA, numero_duenio=FRANCO,
                                duenio="franco", ahora=AHORA)
    conn.close()

    # Lo de Franco que **no** le puede llegar a ella: si alguien lo pide, queda anotado.
    pedidos: list[str] = []
    monkeypatch.setattr(api.ClienteAgenda, "desde_entorno",
                        classmethod(lambda cls: pedidos.append("agenda")))
    monkeypatch.setattr(api.ClienteGemini, "desde_entorno",
                        classmethod(lambda cls: pedidos.append("gemini")))
    descargas: list[str] = []
    enviados: list[tuple[str, str]] = []
    # La config apunta al espacio de Franco a propósito (SUPERAPP_DEFAULT_WORKSPACE).
    srv = crear_servidor(
        "127.0.0.1", 0,
        procesar=api._procesar,
        procesar_basico=api._procesar_basico,
        enviar=lambda cfg, numero, texto: enviados.append((numero, texto)) or ["w"],
        cargar_config=lambda: _cfg(ws_franco),
        db_path=db_path,
        procesar_archivo=api._procesar_archivo,
        descargar=lambda cfg, media_id: descargas.append(media_id) or b"",
    )
    hilo = threading.Thread(target=srv.serve_forever, daemon=True)
    hilo.start()
    yield {"srv": srv, "url": f"http://127.0.0.1:{srv.server_address[1]}", "db": db_path,
           "enviados": enviados, "pedidos": pedidos, "descargas": descargas,
           "ws_franco": ws_franco, "ws_ella": vinculo.workspace_id}
    srv.shutdown()
    srv.server_close()
    set_current_workspace_id(None)


_contador = iter(range(1, 10_000))


def _mandar(e, de: str, texto: str) -> str:
    """Manda un texto como lo manda Meta y devuelve lo que se le contestó a `de`."""
    wamid = f"w{next(_contador)}"
    _post(e["url"], {"object": "whatsapp_business_account", "entry": [{"changes": [{"value": {
        "messages": [{"id": wamid, "from": de, "type": "text", "text": {"body": texto}}]}}]}]})
    e["srv"].cola.join()
    respuestas = [t for n, t in e["enviados"] if n == de]
    return respuestas[-1] if respuestas else ""


def _post(url: str, payload: dict) -> int:
    cuerpo = json.dumps(payload).encode("utf-8")
    firma = "sha256=" + hmac.new(SECRETO.encode(), cuerpo, hashlib.sha256).hexdigest()
    pedido = urllib.request.Request(url + "/api/whatsapp", data=cuerpo, method="POST",
                                    headers={"Content-Type": "application/json",
                                             "X-Hub-Signature-256": firma})
    with urllib.request.urlopen(pedido, timeout=10) as r:
        return r.status


def _filas(db_path, sql, params=()):
    conn = connect(db_path)
    try:
        return [dict(r) for r in conn.execute(sql, params)]
    finally:
        conn.close()


# ------------------------------------------------------------------ carga

def test_su_gasto_va_a_su_espacio_aunque_la_config_apunte_al_de_franco(entorno):
    assert "no existe" in _mandar(entorno, ELLA, "2500, super")
    assert "✅ Cargado" in _mandar(entorno, ELLA, "sí")
    (txn,) = _filas(entorno["db"], "SELECT motivo, pasivos, workspace_id, user_id FROM transacciones")
    assert txn == {"motivo": "Super", "pasivos": 2500.0, "workspace_id": entorno["ws_ella"],
                   "user_id": 2}
    # La categoría nueva queda como gasto variable, en su espacio: su resumen no da $0.
    assert _filas(entorno["db"], "SELECT grupo FROM categorias WHERE motivo = 'Super' "
                                 "AND workspace_id = ?", (entorno["ws_ella"],)) \
        == [{"grupo": "Gasto Variable"}]
    resumen = _mandar(entorno, ELLA, "resumen")
    assert "Gastos: $2.500" in resumen and "FIMA" not in resumen
    assert entorno["pedidos"] == []


def test_un_ingreso_nuevo_queda_como_ingreso(entorno):
    _mandar(entorno, ELLA, "+300000, jubilacion")
    _mandar(entorno, ELLA, "sí")
    assert _filas(entorno["db"], "SELECT grupo FROM categorias WHERE motivo = 'Jubilacion'") \
        == [{"grupo": "Ingreso"}]


def test_varios_gastos_con_su_ok(entorno):
    assert "Te cargo 2" in _mandar(entorno, ELLA, "100, super\n200, cine")
    # El *ok* de Franco en el medio no toca la propuesta de ella.
    assert "No tengo nada pendiente" in _mandar(entorno, FRANCO, "ok")
    assert "Cargados 2" in _mandar(entorno, ELLA, "ok")
    assert {r["workspace_id"] for r in _filas(entorno["db"],
                                             "SELECT workspace_id FROM transacciones")} \
        == {entorno["ws_ella"]}
    assert len(_filas(entorno["db"], "SELECT 1 FROM categorias WHERE workspace_id = ?",
                      (entorno["ws_ella"],))) == 2


# ------------------------------------------------------------------ no se cruzan

def test_el_si_de_franco_no_confirma_lo_de_ella(entorno):
    _mandar(entorno, ELLA, "2500, super")
    assert "No tengo nada pendiente" in _mandar(entorno, FRANCO, "sí")
    assert _filas(entorno["db"], "SELECT 1 FROM transacciones") == []
    assert "✅ Cargado" in _mandar(entorno, ELLA, "sí")


def test_el_si_de_ella_no_confirma_lo_de_franco(entorno):
    assert "no existe" in _mandar(entorno, FRANCO, "3000, cosa rara")
    assert "No tengo nada pendiente" in _mandar(entorno, ELLA, "sí")
    assert _filas(entorno["db"], "SELECT 1 FROM transacciones") == []
    assert "✅ Cargado" in _mandar(entorno, FRANCO, "sí")


def test_su_deshacer_no_borra_lo_de_franco(entorno):
    _mandar(entorno, ELLA, "100, super")
    _mandar(entorno, ELLA, "sí")
    assert "✅ Cargado" in _mandar(entorno, FRANCO, "2500, nafta")  # lo último, de Franco
    assert "Borré" in _mandar(entorno, ELLA, "deshacer")
    assert _filas(entorno["db"], "SELECT motivo FROM transacciones") == [{"motivo": "Nafta"}]
    assert "No hay nada" in _mandar(entorno, ELLA, "deshacer")
    assert _filas(entorno["db"], "SELECT motivo FROM transacciones") == [{"motivo": "Nafta"}]


def test_sus_mensajes_no_abren_la_ventana_de_franco_ni_vacian_su_cola(entorno):
    conn = connect(entorno["db"])
    conn.execute("INSERT INTO whatsapp_salientes (tipo, texto, creado_en) "
                 "VALUES ('briefing', 'Buen día, Franco', ?)", (AHORA.isoformat(),))
    conn.close()
    _mandar(entorno, ELLA, "resumen")
    assert all(n != FRANCO for n, _ in entorno["enviados"])
    assert _filas(entorno["db"], "SELECT enviado_en FROM whatsapp_salientes") \
        == [{"enviado_en": None}]
    assert _filas(entorno["db"], "SELECT 1 FROM whatsapp_estado "
                                 "WHERE clave = 'ultimo_entrante'") == []
    # Cuando escribe Franco, sale lo suyo como siempre.
    _mandar(entorno, FRANCO, "resumen")
    assert any(n == FRANCO and "Buen día, Franco" in t for n, t in entorno["enviados"])


# ------------------------------------------------------------------ lo de Franco no le llega

@pytest.mark.parametrize("texto", [
    "evento: viernes, 15:00, 16:00, Dentista",
    "tarea: Llamar al contador",
    "agenda",
    "balances",
    "controles",
    "fima 512.300 efectivo 98.000",
    "hola gemini",
    "#5 fecha 02/11",
    "partir #5 100 + 50",
    "dólar 1500",
])
def test_lo_de_franco_no_esta_habilitado(entorno, texto):
    assert _mandar(entorno, ELLA, texto) == comandos.NO_HABILITADO
    assert _filas(entorno["db"], "SELECT 1 FROM transacciones") == []
    assert _filas(entorno["db"], "SELECT 1 FROM lotes") == []
    assert entorno["pedidos"] == []


def test_un_archivo_de_ella_ni_se_baja(entorno):
    _post(entorno["url"], {"object": "whatsapp_business_account", "entry": [{"changes": [{
        "value": {"messages": [{"id": "wa1", "from": ELLA, "type": "document",
                                "document": {"id": "m1", "mime_type": "application/pdf"}}]}}]}]})
    entorno["srv"].cola.join()
    assert entorno["descargas"] == [] and entorno["pedidos"] == []
    assert entorno["enviados"] == [(ELLA, SOLO_TEXTO_BASICO)]
    assert _filas(entorno["db"], "SELECT resultado FROM whatsapp_mensajes") \
        == [{"resultado": "rechazado"}]


def test_un_audio_de_ella_no_la_invita_a_mandar_archivos(entorno):
    _post(entorno["url"], {"object": "whatsapp_business_account", "entry": [{"changes": [{
        "value": {"messages": [{"id": "wa2", "from": ELLA, "type": "sticker",
                                "sticker": {"id": "m2"}}]}}]}]})
    entorno["srv"].cola.join()
    assert entorno["enviados"] == [(ELLA, SOLO_TEXTO_BASICO)]


def test_su_ayuda_es_la_basica(entorno):
    ayuda = _mandar(entorno, ELLA, "hola")
    assert ayuda == comandos.AYUDA_BASICA
    assert "evento" not in ayuda and "fima" not in ayuda and "gemini" not in ayuda.lower()


def test_un_numero_desconocido_se_sigue_ignorando_sin_guardar_nada(entorno):
    _mandar(entorno, DESCONOCIDO, "2500, super")
    assert entorno["enviados"] == []
    assert _filas(entorno["db"], "SELECT 1 FROM whatsapp_mensajes") == []


def test_si_deja_de_ser_miembro_de_su_espacio_se_ignora(entorno):
    conn = connect(entorno["db"])
    conn.execute("DELETE FROM workspace_members WHERE user_id = 2")
    conn.close()
    _mandar(entorno, ELLA, "2500, super")
    assert entorno["enviados"] == []


# ------------------------------------------------------------------ vincular

@pytest.fixture()
def base(tmp_path, monkeypatch):
    db_path = tmp_path / "v.db"
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")
    init_db(db_path)
    set_current_workspace_id(None)
    conn = connect(db_path)
    conn.execute("INSERT OR IGNORE INTO usuarios (id, username) VALUES (1, 'franco')")
    conn.execute("UPDATE usuarios SET username = 'franco' WHERE id = 1")
    conn.execute("INSERT INTO usuarios (id, username) VALUES (2, 'ana'), (3, 'beto')")
    yield conn
    conn.close()


def _vincular(conn, usuario, numero):
    return vinculos.vincular(conn, username=usuario, numero=numero, numero_duenio=FRANCO,
                             duenio="franco", ahora=AHORA)


def test_vincular_con_o_sin_el_9_es_lo_mismo(base):
    v = _vincular(base, "ana", "+54 9 11 2222-3333")
    assert v.numero == "541122223333"
    assert vinculos.buscar(base, ELLA) == v
    assert vinculos.buscar(base, "541122223333") == v


@pytest.mark.parametrize("usuario, numero, error", [
    ("ana", FRANCO, "tu número"),
    ("ana", "541100001111", "tu número"),
    ("franco", ELLA, "tu usuario"),
    ("nadie", ELLA, "crear su cuenta"),
    ("ana", "123", "no parece"),
])
def test_lo_que_no_se_puede_vincular(base, usuario, numero, error):
    with pytest.raises(vinculos.VinculoInvalido, match=error):
        _vincular(base, usuario, numero)
    assert vinculos.listar(base) == []


def test_un_numero_no_puede_ser_de_dos_personas(base):
    _vincular(base, "ana", ELLA)
    with pytest.raises(vinculos.VinculoInvalido, match="ya está vinculado a «ana»"):
        _vincular(base, "beto", ELLA)


def test_volver_a_vincular_reemplaza_el_numero(base):
    _vincular(base, "ana", ELLA)
    _vincular(base, "ana", DESCONOCIDO)
    assert [v.numero for v in vinculos.listar(base)] == [wa.canonico(DESCONOCIDO)]
    assert vinculos.buscar(base, ELLA) is None


def test_desvincular(base):
    _vincular(base, "ana", ELLA)
    assert vinculos.desvincular(base, "ana") == wa.canonico(ELLA)
    assert vinculos.desvincular(base, "ana") is None
    assert vinculos.buscar(base, ELLA) is None


def test_el_script_vincula_y_lista(tmp_path, monkeypatch, capsys):
    from scripts import vincular_whatsapp as script

    db_path = tmp_path / "s.db"
    monkeypatch.setenv("DB_PATH", str(db_path))
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")
    monkeypatch.setenv("SUPERAPP_DEFAULT_USER", "franco")
    monkeypatch.setenv("WHATSAPP_NUMERO_AUTORIZADO", FRANCO)
    init_db(db_path)
    conn = connect(db_path)
    conn.execute("INSERT OR IGNORE INTO usuarios (id, username) VALUES (1, 'franco')")
    conn.execute("UPDATE usuarios SET username = 'franco' WHERE id = 1")
    conn.execute("INSERT INTO usuarios (id, username) VALUES (2, 'ana')")
    conn.close()
    assert script.main(["vincular", "ana", ELLA]) == 0
    assert script.main(["vincular", "ana", FRANCO]) == 1
    assert script.main(["listar"]) == 0
    salida = capsys.readouterr().out
    assert "queda vinculado a ana" in salida and "ERROR: Ese es tu número" in salida
    assert script.main(["desvincular", "ana"]) == 0


def test_sin_los_secretos_el_script_no_vincula(tmp_path, monkeypatch, capsys):
    from scripts import vincular_whatsapp as script

    monkeypatch.setenv("DB_PATH", str(tmp_path / "s.db"))
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")
    monkeypatch.delenv("SUPERAPP_DEFAULT_USER", raising=False)
    monkeypatch.delenv("WHATSAPP_NUMERO_AUTORIZADO", raising=False)
    assert script.main(["vincular", "ana", ELLA]) == 2
    assert "dentro de Fly" in capsys.readouterr().out


# ------------------------------------------------------------------ la web

def test_la_agenda_del_inicio_es_solo_del_duenio(monkeypatch):
    monkeypatch.setenv("SUPERAPP_DEFAULT_USER", "franco")
    assert vinculos.es_duenio("franco")
    assert not vinculos.es_duenio("ana")
    assert not vinculos.es_duenio(None)
    monkeypatch.delenv("SUPERAPP_DEFAULT_USER")
    assert vinculos.es_duenio("ana")  # sin la variable (la PC): la app de un solo usuario
