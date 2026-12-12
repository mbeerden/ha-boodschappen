"""Boodschappen: eenvoudige winkellijsten per winkel bovenop Grocy, met bonnetjesverwerking."""
from __future__ import annotations

from datetime import date, timedelta
import logging
from pathlib import Path

import voluptuous as vol

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall, ServiceResponse, SupportsResponse
from homeassistant.exceptions import ConfigEntryNotReady
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import async_call_later, async_track_time_change, async_track_time_interval

from . import websocket
from .api import GrocyApi, GrocyError, build_base_url
from .aanbiedingen import Aanbiedingen
from .bon import BonVerwerker
from .eten import Eten
from .klusjes import Klusjes
from .producten import Producten
from .const import (
    CONF_API_KEY,
    CONF_PORT,
    CONF_URL,
    CONF_VERIFY_SSL,
    DOMAIN,
    SERVICE_TEKORTEN,
    SERVICE_WEEKVAST,
)
from .coordinator import BoodschappenCoordinator

_LOGGER = logging.getLogger(__name__)
PLATFORMS = [Platform.TODO]

SERVICE_BON = "bon_verwerken"
SERVICE_AANBIEDINGEN = "aanbiedingen_verversen"
SERVICE_COUPONS = "coupons_activeren"
PANEL_URL = "boodschappen"
ETEN_URL = "eten"
KLUSJES_URL = "klusjes"
STATIC_URL = "/boodschappen_static"
VERSION = "0.16.2"

BON_SCHEMA = vol.Schema(
    {
        vol.Required("winkel"): cv.string,
        vol.Optional("datum"): vol.Any(None, cv.string),
        vol.Optional("bestand"): vol.Any(None, cv.string),
        vol.Required("regels"): vol.All(cv.ensure_list, [dict]),
        vol.Optional("opnieuw", default=False): cv.boolean,
    },
    extra=vol.ALLOW_EXTRA,
)


def grocy_connection(hass: HomeAssistant, entry: ConfigEntry) -> dict | None:
    """Verbindingsgegevens: eigen invoer, of hergebruik van de Grocy-integratie."""
    if entry.data.get(CONF_URL) and entry.data.get(CONF_API_KEY):
        return dict(entry.data)
    for grocy in hass.config_entries.async_entries("grocy"):
        if grocy.data.get(CONF_URL) and grocy.data.get(CONF_API_KEY):
            return dict(grocy.data)
    return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    conn = grocy_connection(hass, entry)
    if not conn:
        raise ConfigEntryNotReady("Geen Grocy-verbinding gevonden")
    verify = bool(conn.get(CONF_VERIFY_SSL, False))
    api = GrocyApi(
        async_get_clientsession(hass, verify_ssl=verify),
        build_base_url(conn[CONF_URL], conn.get(CONF_PORT)),
        conn[CONF_API_KEY],
        verify,
    )
    coordinator = BoodschappenCoordinator(hass, api, entry.entry_id)
    await coordinator.async_load_store()
    await coordinator.async_config_entry_first_refresh()
    coordinator.bon = BonVerwerker(coordinator)
    coordinator.aanbiedingen = Aanbiedingen(coordinator)
    coordinator.producten = Producten(coordinator)
    coordinator.eten = Eten(coordinator, entry.entry_id)
    await coordinator.eten.async_load()
    entry.async_on_unload(coordinator.eten.async_sluit)
    entry.async_create_background_task(hass, coordinator.eten.index_werker(), "boodschappen bronindex")
    coordinator.klusjes = Klusjes(coordinator, entry.entry_id)
    await coordinator.klusjes.async_load()
    entry.runtime_data = coordinator

    async def _dagelijks(_now=None) -> None:
        await _ververs_aanbiedingen(hass, coordinator, melden=True)

    # een paar keer per dag (de AI wordt alleen gevraagd als er iets veranderd is); en kort na het opstarten
    entry.async_on_unload(async_track_time_change(hass, _dagelijks, hour=[0, 7, 10, 13, 16, 19], minute=5, second=0))
    entry.async_on_unload(async_call_later(hass, 120, _opstart_check(hass, coordinator)))

    async def _agenda_sync(_now=None) -> None:
        try:
            await coordinator.eten.sync(forceer=True)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Eet-agenda synchroniseren mislukt: %s", err)

    entry.async_on_unload(async_track_time_interval(hass, _agenda_sync, timedelta(minutes=30)))

    async def _klusjes_minuut(_now=None) -> None:
        try:
            await coordinator.klusjes.melden()
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Klusjes-melding mislukt: %s", err)

    async def _klusjes_sync(_now=None) -> None:
        try:
            await coordinator.klusjes.sync(forceer=True)
        except Exception as err:  # noqa: BLE001
            _LOGGER.warning("Klusjes-agenda synchroniseren mislukt: %s", err)

    entry.async_on_unload(async_track_time_change(hass, _klusjes_minuut, second=7))
    entry.async_on_unload(async_track_time_interval(hass, _klusjes_sync, timedelta(minutes=15)))

    async def _mandje_check(_now=None) -> None:
        for m in coordinator.vergeten_mandjes():
            _notify_mandje(hass, m)
            coordinator.herinnering_verstuurd(m["list_id"])

    entry.async_on_unload(async_track_time_interval(hass, _mandje_check, timedelta(minutes=10)))

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    _register_services(hass)
    websocket.async_register(hass)
    await _register_panel(hass)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok and hass.data.pop(f"{DOMAIN}_panel", False):
        frontend.async_remove_panel(hass, PANEL_URL)
        frontend.async_remove_panel(hass, ETEN_URL)
        frontend.async_remove_panel(hass, KLUSJES_URL)
    return ok


async def _register_panel(hass: HomeAssistant) -> None:
    if hass.data.get(f"{DOMAIN}_panel"):
        return
    if not hass.data.get(f"{DOMAIN}_static"):
        await hass.http.async_register_static_paths(
            [StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "www"), cache_headers=False)]
        )
        hass.data[f"{DOMAIN}_static"] = True
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=PANEL_URL,
        webcomponent_name="boodschappen-panel",
        sidebar_title="Boodschappen",
        sidebar_icon="mdi:cart-variant",
        module_url=f"{STATIC_URL}/panel.js?v={VERSION}",
        require_admin=False,
        config={},
    )
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=ETEN_URL,
        webcomponent_name="eten-panel",
        sidebar_title="Eten",
        sidebar_icon="mdi:silverware-fork-knife",
        module_url=f"{STATIC_URL}/eten.js?v={VERSION}",
        require_admin=False,
        config={},
    )
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=KLUSJES_URL,
        webcomponent_name="klusjes-panel",
        sidebar_title="Klusjes",
        sidebar_icon="mdi:broom",
        module_url=f"{STATIC_URL}/klusjes.js?v={VERSION}",
        require_admin=False,
        config={},
    )
    hass.data[f"{DOMAIN}_panel"] = True


def _coordinators(hass: HomeAssistant) -> list[BoodschappenCoordinator]:
    return [
        e.runtime_data
        for e in hass.config_entries.async_loaded_entries(DOMAIN)
        if isinstance(getattr(e, "runtime_data", None), BoodschappenCoordinator)
    ]


def _register_services(hass: HomeAssistant) -> None:
    if hass.services.has_service(DOMAIN, SERVICE_WEEKVAST):
        return

    async def _weekvast(call: ServiceCall) -> ServiceResponse:
        total = 0
        for c in _coordinators(hass):
            await c.async_refresh()
            total += await c.add_weekly()
            await c.async_refresh()
        return {"toegevoegd": total}

    async def _tekorten(call: ServiceCall) -> ServiceResponse:
        total = 0
        for c in _coordinators(hass):
            await c.async_refresh()
            try:
                total += await c.add_missing()
            except GrocyError as err:
                _LOGGER.error("Tekorten ophalen mislukt: %s", err)
            await c.async_refresh()
        return {"toegevoegd": total}

    async def _bon(call: ServiceCall) -> ServiceResponse:
        coords = _coordinators(hass)
        if not coords:
            return {"fout": "Boodschappen is niet geladen"}
        c = coords[0]
        d = call.data
        result = await c.bon.verwerk(d["winkel"], d.get("datum"), d.get("bestand"), d["regels"], d.get("opnieuw", False))
        if not result.get("overgeslagen"):
            _notify(hass, result, len(c.state["queue"]))
        return result

    async def _aanb(call: ServiceCall) -> ServiceResponse:
        res = {}
        for c in _coordinators(hass):
            res = await _ververs_aanbiedingen(hass, c, melden=True, forceer=bool(call.data.get("forceer", False)))
        return {"aanbiedingen": res.get("aanbiedingen", 0), "nieuw": len(res.get("nieuw", []))}

    async def _coupons(call: ServiceCall) -> ServiceResponse:
        res = {}
        for c in _coordinators(hass):
            res = await c.aanbiedingen.coupons_activeren()
        return res

    hass.services.async_register(DOMAIN, SERVICE_AANBIEDINGEN, _aanb, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_COUPONS, _coupons, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_WEEKVAST, _weekvast, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_TEKORTEN, _tekorten, supports_response=SupportsResponse.OPTIONAL)
    hass.services.async_register(DOMAIN, SERVICE_BON, _bon, schema=BON_SCHEMA, supports_response=SupportsResponse.OPTIONAL)


def _notify(hass: HomeAssistant, result: dict, open_queue: int) -> None:
    t = result["aantallen"]
    delen = []
    for key, label in (("prijs", "prijs bijgewerkt"), ("deels", "deels afgevinkt"), ("los", "niet afgevinkt"),
                       ("te koppelen", "te koppelen"), ("genegeerd", "genegeerd"), ("fout", "fout")):
        if t.get(key):
            delen.append(f"{t[key]} {label}")
    msg = f"**{result['winkel']}** {result.get('datum') or ''} — totaal € {result['totaal']:.2f}\n\n" + ", ".join(delen)
    msg += "\n\nDe voorraad is niet aangepast."
    if result.get("niet_afgevinkt"):
        msg += (f"\n\n**{result['niet_afgevinkt']} product(en) stonden niet afgevinkt.** "
                f"[Bekijk en kies wat in de voorraad moet](/boodschappen?tab=bonnen&bon={result['bon_id']})")
    if open_queue:
        msg += f"\n\n{open_queue} regel(s) wachten op een koppeling: [open Boodschappen → Bonnetjes](/boodschappen?tab=bonnen)"
    elif not result.get("niet_afgevinkt"):
        msg += "\n\n[Bekijk het overzicht](/boodschappen?tab=bonnen)"
    hass.async_create_task(
        hass.services.async_call(
            "persistent_notification", "create",
            {"title": "Bonnetje verwerkt", "message": msg, "notification_id": f"boodschappen_bon_{result['bon_id']}"},
        )
    )


def _notify_mandje(hass: HomeAssistant, m: dict) -> None:
    hass.async_create_task(
        hass.services.async_call(
            "persistent_notification", "create",
            {
                "title": f"Boodschappen {m['naam']} nog niet afgerond",
                "message": (f"Er zitten {m['aantal']} afgevinkte producten in je mandje die nog niet in de voorraad staan.\n\n"
                            f"[Nu verwerken](/boodschappen?tab={m['list_id']}&afronden=1)"),
                "notification_id": f"boodschappen_mandje_{m['list_id']}",
            },
        )
    )


def _opstart_check(hass: HomeAssistant, c: BoodschappenCoordinator):
    async def _run(_now=None) -> None:
        laatst = (c.state.get("aanbiedingen") or {}).get("bijgewerkt")
        if not laatst or laatst[:10] != date.today().isoformat() or c.aanbiedingen.verouderd():
            await _ververs_aanbiedingen(hass, c, melden=True)
    return _run


async def _ververs_aanbiedingen(hass: HomeAssistant, c: BoodschappenCoordinator, melden: bool, forceer: bool = False) -> dict:
    try:
        await c.async_refresh()
        res = await c.aanbiedingen.ververs(forceer=forceer)
    except Exception as err:  # noqa: BLE001
        _LOGGER.error("Aanbiedingen verversen mislukt: %s", err)
        return {}
    nieuw = res.get("nieuw") or []
    if melden and nieuw:
        regels = []
        for r in nieuw[:8]:
            extra = f" — advies {int(r['advies']) if float(r['advies']).is_integer() else r['advies']}" if r.get("advies", 1) > r.get("gewoon", 1) else ""
            regels.append(f"- **{r['product']}** bij {r['winkel']}: {r.get('actie') or r.get('titel')}{extra}")
        hass.async_create_task(hass.services.async_call("persistent_notification", "create", {
            "title": "Aanbiedingen van je vaste producten",
            "message": "\n".join(regels) + "\n\n[Open Boodschappen](/boodschappen)",
            "notification_id": "boodschappen_aanbiedingen",
        }))
    return res
