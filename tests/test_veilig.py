"""Alleen openbare webadressen ophalen; gevoelige acties alleen voor beheerders."""
import asyncio
import re

import pytest
import voluptuous as vol

from custom_components.boodschappen import veilig, websocket
from custom_components.boodschappen.eten import schoon_recept


@pytest.mark.parametrize("url", [
    "http://127.0.0.1/", "http://192.168.1.1/admin", "http://10.0.0.5:8123", "http://[::1]/",
    "http://169.254.169.254/latest", "file:///etc/passwd", "ftp://voorbeeld.nl/x",
])
def test_interne_en_vreemde_adressen_geweigerd(url):
    with pytest.raises(ValueError):
        veilig.controleer_url(url)


def test_openbare_adressen_mogen():
    veilig.controleer_url("https://www.example.com/recept")
    veilig.controleer_url("https://93.184.216.34/")


def test_naam_die_intern_uitkomt_geweigerd():
    async def run():
        r = veilig.OpenbareResolver()
        with pytest.raises(OSError):
            await r.resolve("localhost", 80)

    asyncio.run(run())


class Verbinding:
    def __init__(self, admin):
        self.user = type("U", (), {"is_admin": admin})()
        self.fouten = []

    def send_error(self, *a):
        self.fouten.append(a)


def test_alleen_beheerder():
    gedaan = []
    handler = lambda h, c, m: gedaan.append(m["id"])  # noqa: E731
    beperkt = websocket._toegang({"type": "boodschappen/eten_instellingen"}, handler)
    gewoon = Verbinding(False)
    beperkt(None, gewoon, {"id": 1})
    assert not gedaan and gewoon.fouten
    beperkt(None, Verbinding(True), {"id": 2})
    assert gedaan == [2]
    assert websocket._toegang({"type": "boodschappen/eten"}, handler) is handler


def test_alle_beperkte_acties_bestaan():
    namen = {s["type"] for lijst in (websocket.ETEN_COMMANDS, websocket.KLUSJES_COMMANDS) for s, *_ in lijst}
    assert websocket.ALLEEN_BEHEERDER <= namen


def test_id_van_buiten_kan_geen_html_bevatten():
    r = schoon_recept({"id": '"><img src=x onerror=alert(1)>', "naam": "Soep", "ingredienten": ["a"], "stappen": ["b"]})
    assert re.fullmatch(r"[A-Za-z0-9_-]+", r["id"])


def test_datum_van_buiten_moet_een_datum_zijn():
    assert websocket._datum("2026-12-01") == "2026-12-01"
    with pytest.raises(vol.Invalid):
        websocket._datum('"><img>')
