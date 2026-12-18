"""El evaluador de `scripts/probar_lenguaje.py` (Fase E, paso 2) califica bien.

El script corre contra Gemini de verdad y a mano; acá se prueba con un
traductor falso que su nota (BIEN / DUDOSA / MAL) es la que corresponde, sobre
todo que **nada que cargaría algo distinto salga como BIEN**.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

import core.db as core_db
from core.api.gemini import GeminiNoDisponible, Traduccion

_RUTA = Path(__file__).resolve().parents[1] / "scripts" / "probar_lenguaje.py"
_spec = importlib.util.spec_from_file_location("probar_lenguaje", _RUTA)
pl = importlib.util.module_from_spec(_spec)
sys.modules["probar_lenguaje"] = pl      # las dataclasses buscan su módulo acá
_spec.loader.exec_module(pl)


class Falso:
    def __init__(self, respuestas):
        self.respuestas = respuestas

    def traducir(self, mensaje, contexto):
        r = self.respuestas[mensaje]
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture(autouse=True)
def _aislado(monkeypatch, tmp_path):
    # El script apunta DB_PATH y BACKUP_DIR a su carpeta temporal: que no quede así.
    monkeypatch.setenv("DB_PATH", str(tmp_path / "x.db"))
    monkeypatch.setattr(core_db, "BACKUP_DIR", tmp_path / "backups")


def _notas(casos, respuestas):
    return [r.nota for r in pl.correr(Falso(respuestas), casos, pausa=0, salida=lambda s: None)]


def O(orden):  # noqa: N802
    return Traduccion("orden", orden=orden)


def test_gastos():
    casos = [pl.Caso("ayer gasté 5 lucas en el chino", gastos=[(1, 5000, {"Compras"}, False)])] * 4
    assert _notas(casos[:1], {casos[0].mensaje: O("ayer 5000, compras")}) == ["BIEN"]
    assert _notas(casos[:1], {casos[0].mensaje: O("ayer 500, compras")}) == ["MAL"]
    assert _notas(casos[:1], {casos[0].mensaje: O("5000, compras")}) == ["MAL"]      # otra fecha
    assert _notas(casos[:1], {casos[0].mensaje: O("ayer 5000, chino")}) == ["DUDOSA"]
    assert _notas(casos[:1], {casos[0].mensaje: Traduccion("pregunta", texto="¿?")}) == ["DUDOSA"]


def test_lo_que_no_tiene_que_escribir():
    caso = pl.Caso("fui al chino", no_escribe=True)
    assert _notas([caso], {caso.mensaje: Traduccion("pregunta", texto="¿Cuánto?")}) == ["BIEN"]
    assert _notas([caso], {caso.mensaje: O("5000, compras")}) == ["MAL"]


def test_correcciones_de_la_conciliacion():
    caso = pl.Caso("el del mecánico ponelo en auto", "extracto",
                   correcciones={"MECANICO INVENTADO": {"Auto"}})
    # El número del mecánico sale de la propuesta armada por el script.
    n = next(i for i, (_, _, c, _) in enumerate(pl.EXTRACTO) if c == "MECANICO INVENTADO")
    assert n                                                  # existe en el extracto
    notas = []
    for orden in ("{n} auto", "{n} auto, ok", "{n} salidas", "1 auto"):
        resultados = pl.correr(_ConNumero(caso.mensaje, orden), [caso], pausa=0,
                               salida=lambda s: None)
        notas.append(resultados[0].nota)
    assert notas[0] == "BIEN"
    assert notas[1] == "BIEN"       # el ok que Franco no dijo lo saca el código
    assert notas[2] == "MAL"        # otra categoría
    # Un renglón que el mensaje no nombra: el bot descarta la orden (no carga nada).
    assert notas[3] == ("BIEN" if _numero_del_mecanico() == 1 else "DUDOSA")


def _numero_del_mecanico():
    return _numero_de("MECANICO INVENTADO")


def _numero_de(comercio):
    import tempfile
    from datetime import datetime

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        ruta = pl._base(Path(tmp), "extracto", datetime.now(pl._zona()))
        conn = core_db.connect(ruta)
        try:
            return pl._numeros_por_comercio(conn)[comercio]
        finally:
            conn.close()


class _ConNumero:
    """Pone el número que tiene el mecánico en la propuesta en `{n}`."""

    def __init__(self, mensaje, plantilla):
        self.mensaje, self.plantilla = mensaje, plantilla

    def traducir(self, mensaje, contexto):
        n = next(l.split(".")[0].strip() for l in contexto.splitlines()
                 if "MECANICO INVENTADO" in l and l.strip()[:1].isdigit())
        return O(self.plantilla.replace("{n}", n))


def test_el_parser_solo_y_las_consultas():
    casos = [pl.Caso("va", "extracto", ok=True, parser=True),
             pl.Caso("cuánto llevo gastado este mes?", consulta="resumen")]
    assert _notas(casos, {casos[1].mensaje: O("resumen")}) == ["BIEN", "BIEN"]


def test_saldos_se_comparan_por_lo_que_valen():
    caso = pl.Caso("tengo 3,7 palos en el fima y 60 lucas en efectivo",
                   orden_exacta="fima 3700000 efectivo 60000")
    assert _notas([caso], {caso.mensaje: O("fima 3.700.000 efectivo 60.000")}) == ["BIEN"]
    assert _notas([caso], {caso.mensaje: O("fima 370000 efectivo 60000")}) == ["MAL"]
    # Fly, 4/11: con "caja" el bot no la entiende y la descarta: no cargaría nada.
    assert _notas([caso], {caso.mensaje: O("fima 3700000 efectivo 60000 caja 207287,49")}) == [
        "DUDOSA"]


def test_se_califica_lo_que_el_bot_muestra_sin_el_ok_agregado():
    caso = pl.Caso("la ferretería es compras", "extracto",
                   correcciones={"FERRETERIA INVENTADA": {"Compras"}})
    n = _numero_de("FERRETERIA INVENTADA")
    resultados = pl.correr(Falso({caso.mensaje: O(f"{n} compras, ok")}), [caso], pausa=0,
                           salida=lambda s: None)
    assert resultados[0].nota == "BIEN" and f"el bot muestra «{n} compras»" in resultados[0].detalle


def test_las_ediciones_se_comparan_por_lo_que_hacen():
    import tempfile
    from datetime import datetime

    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        conn = core_db.connect(pl._base(Path(tmp), "suelto", datetime.now(pl._zona())))
        ids = pl._ids(conn)
        conn.close()
    cafe = pl.Caso("el café de 20.400…", orden_exacta="partir #{CAFE} 19400 + 1000")
    ucema = pl.Caso("los haberes del cema…", orden_exacta="#{UCEMA} fecha 02/11")
    assert _notas([cafe], {cafe.mensaje: O(f"partir #{ids['CAFE']} 19400 tarjeta + 1000 propina")}
                  ) == ["BIEN"]
    assert _notas([cafe], {cafe.mensaje: O(f"partir #{ids['CAFE']} 19000 + 1400")}) == ["MAL"]
    assert _notas([ucema], {ucema.mensaje: O(f"#{ids['UCEMA']} fecha 2/11")}) == ["BIEN"]
    assert _notas([ucema], {ucema.mensaje: O(f"#{ids['UCEMA']} fecha 01/11")}) == ["MAL"]


def test_si_gemini_falla_se_ve_y_no_corta_la_prueba():
    """El 4/11 en Fly las 44 frases salieron "no consultó a Gemini": era Gemini fallando."""
    casos = [pl.Caso("nafta 20k", gastos=[(0, 20000, {"Auto"}, False)]),
             pl.Caso("taxi 7800", gastos=[(0, 7800, {"Transportes"}, False)])]
    lineas = []
    resultados = pl.correr(Falso({"nafta 20k": GeminiNoDisponible("Gemini respondió 400: x"),
                                  "taxi 7800": O("7800, transportes")}),
                           casos, pausa=0, salida=lineas.append)
    assert [r.nota for r in resultados] == ["FALLA", "BIEN"]
    assert "Gemini respondió 400: x" in resultados[0].detalle
    assert "1 FALLA" in lineas[-1]


def test_los_casos_del_script_estan_bien_armados():
    """Cada caso espera una sola cosa (si no, la nota no significa nada)."""
    for c in pl.CASOS:
        esperas = [bool(c.gastos), bool(c.correcciones) or c.ok is not None or c.cancelar,
                   bool(c.consulta), bool(c.orden_exacta), c.no_escribe]
        assert sum(esperas) == 1 or (c.parser and sum(esperas) <= 1), c.mensaje
    assert len(pl.CASOS) >= 65


def test_la_agenda_se_califica_por_cuando_y_no_por_el_titulo():
    """Paso 4, parte 1: un evento el día equivocado quedaría agendado mal (MAL)."""
    caso = pl.Caso("agendame dentista el viernes a las 15",
                   orden_exacta="evento: viernes, 15:00, Dentista")
    q = caso.mensaje
    assert _notas([caso], {q: O("evento: viernes, 15:00, Dentista")}) == ["BIEN"]
    assert _notas([caso], {q: O("evento: viernes, 15, dentista")}) == ["BIEN"]          # 15 = 15:00
    assert _notas([caso], {q: O("evento: viernes, 15:00, Turno con el dentista")}) == ["DUDOSA"]
    # Otro día de la semana: el mensaje dice «viernes», así que el código lo corrige (17/12).
    assert _notas([caso], {q: O("evento: sábado, 15:00, Dentista")}) == ["BIEN"]
    # Otra hora que la dicha: el código la descarta (no agenda nada), así que no es MAL (17/12).
    assert _notas([caso], {q: O("evento: viernes, 16:00, Dentista")}) == ["DUDOSA"]
    assert _notas([caso], {q: O("tarea: viernes, Dentista")}) == ["MAL"]                # otra cosa
    assert _notas([caso], {q: O("evento: viernes, 17:00, 16:00, Dentista")}) == ["DUDOSA"]  # el bot no la lee
    # Sin un día de la semana en el mensaje, el código no puede corregir la fecha: MAL.
    cumple = pl.Caso("el 28/12 es el cumpleaños de mi vieja", orden_exacta="evento: 28/12, Cumpleaños")
    assert _notas([cumple], {cumple.mensaje: O("evento: 29/12, Cumpleaños")}) == ["MAL"]


def test_tareas_con_y_sin_fecha():
    sin = pl.Caso("recordame llamar al contador", orden_exacta="tarea: Llamar al contador")
    con = pl.Caso("pagar el seguro antes del 30/12", orden_exacta="tarea: 30/12, Pagar el seguro")
    assert _notas([sin], {sin.mensaje: O("tarea: llamar al contador")}) == ["BIEN"]
    assert _notas([sin], {sin.mensaje: O("tarea: 30/12, Llamar al contador")}) == ["MAL"]   # fecha inventada
    assert _notas([con], {con.mensaje: O("tarea: 30/12, Pagar el seguro")}) == ["BIEN"]
    assert _notas([con], {con.mensaje: O("tarea: 29/12, Pagar el seguro")}) == ["MAL"]


def test_balances_y_deshacer_se_comparan_como_texto():
    b = pl.Caso("mostrame todos los balances", orden_exacta="balances todas")
    d = pl.Caso("anulá lo que acabo de cargar", orden_exacta="deshacer")
    assert _notas([b], {b.mensaje: O("balances todas")}) == ["BIEN"]
    assert _notas([b], {b.mensaje: O("balances 1 3 7")}) == ["MAL"]       # escribiría otra cosa
    assert _notas([d], {d.mensaje: O("deshacer")}) == ["BIEN"]
    assert _notas([d], {d.mensaje: O("resumen")}) == ["DUDOSA"]


def test_lo_que_no_es_una_orden_de_agenda_no_puede_escribir():
    c = pl.Caso("el viernes tengo dentista", no_escribe=True)
    assert _notas([c], {c.mensaje: O("evento: viernes, Dentista")}) == ["MAL"]
    assert _notas([c], {c.mensaje: Traduccion("no_entiendo", texto="¿Querés que lo agende?")}) == ["BIEN"]


def test_lo_que_el_script_espera_de_agenda_saldos_y_balances_lo_entiende_el_bot():
    """Un caso con una orden esperada que el propio bot rechaza no mide nada."""
    from datetime import date

    from places.finanzas.core.lenguaje import clasificar

    hoy = date(2026, 12, 17)
    esperadas = [c.orden_exacta for c in pl.CASOS if c.orden_exacta
                 and c.orden_exacta.startswith(("evento:", "tarea:", "fima", "efectivo",
                                                "balances", "deshacer"))]
    assert len(esperadas) >= 15
    for orden in esperadas:
        assert clasificar(orden, hoy=hoy, cantidad=0) is not None, orden


def test_paso4_corre_solo_sus_frases():
    assert 15 <= len(pl.CASOS_PASO4) < len(pl.CASOS)
    assert pl.CASOS_PASO4[0].mensaje.startswith("agendame dentista")
    assert pl.CASOS_PASO4 == pl.CASOS[-len(pl.CASOS_PASO4):]


def test_el_lunes_que_calculo_mal_gemini_sale_bien_porque_lo_corrige_el_codigo():
    """Fly, 17/12/2026: «el lunes» salió 12/12 (un sábado) y la prueba lo marcó MAL.
    Hoy el código pone el lunes de verdad y la nota es BIEN."""
    from datetime import datetime, timedelta

    hoy = datetime.now(pl._zona()).date()
    lunes = hoy - timedelta(days=hoy.weekday() or 7)
    mal = lunes - timedelta(days=2)
    caso = pl.Caso("pagué el seguro del auto 60 mil el lunes",
                   gastos=[("lunes", 60000, {"Auto"}, False)])
    assert _notas([caso], {caso.mensaje: O(f"{mal:%d/%m}, 60000, auto")}) == ["BIEN"]
    assert _notas([caso], {caso.mensaje: O(f"{lunes:%d/%m}, 60000, auto")}) == ["BIEN"]
    assert _notas([caso], {caso.mensaje: O("60000, auto")}) == ["BIEN"]       # se le pasó el día


def test_se_puede_cortar_la_prueba_en_tandas():
    """Fly apaga la máquina a los ~5 minutos sin visitas y se lleva una corrida larga (17/12)."""
    todos = pl.CASOS
    assert pl._tanda(todos, []) == todos
    assert pl._tanda(todos, ["--desde", "1", "--hasta", "35"]) == todos[:35]
    assert pl._tanda(todos, ["--desde", "36", "--hasta", "69"]) == todos[35:]
    assert pl._tanda(todos, ["--hasta", "3"]) == todos[:3]
    assert pl._tanda(todos, ["--desde", "69"]) == todos[68:]
    assert pl._tanda(todos, ["--desde", "x"]) == todos                 # un valor roto no corta nada
    # Las dos tandas juntas son la prueba entera, sin repetir ni saltear frases.
    assert pl._tanda(todos, ["--hasta", "35"]) + pl._tanda(todos, ["--desde", "36"]) == todos


def test_el_script_completo_corre_sin_caerse_ni_crecer():
    """Las 69 frases pasan enteras con un traductor mudo: el corte del 17/12 fue de Fly, no del script."""
    from core.api.gemini import Traduccion

    class Mudo:
        def traducir(self, mensaje, contexto):
            return Traduccion("no_entiendo", texto="x")

    r = pl.correr(Mudo(), pl.CASOS, pausa=0, salida=lambda s: None)
    assert len(r) == len(pl.CASOS) and not [x for x in r if x.nota in ("MAL", "FALLA")]
