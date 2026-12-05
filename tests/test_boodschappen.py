import asyncio
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from custom_components.boodschappen.api import build_base_url  # noqa: E402
from custom_components.boodschappen.logic import GrocyData, match_product, parse_entry  # noqa: E402

RAW = ("1~Wraps volkoren~1~1|2~Tomatenblokjes~1~1|3~Pasta~1~1|4~Kokosmelk~1~1|5~Pesto~1~1|7~Paprika~2~1|8~Bananen~2~1|"
       "9~Veldsla~2~1|10~Komkommer~2~1|12~Snacktomaten~2~1|14~Tomaten~2~1|15~Uien~2~1|16~Peren~2~1|17~Appels~2~1|"
       "23~Lente-ui~2~1|31~Citroen~2~1|37~Knoflook~2~1|42~Wortels~2~1|43~Hummus naturel~3~1|46~Kipfilet~3~1|"
       "51~Kipstukjes~3~1|65~Koffie~4~1|70~Eieren~5~1|81~Melk (houdbaar)~5~1|83~Cottage cheese~6~1|"
       "84~Griekse yoghurt~6~1|85~Yoghurt~6~1|87~Kaas jong (plakken)~6~1|88~Goudse kaas (stuk, jong belegen)~6~1|"
       "98~Toiletpapier~7~1|104~Vaatwastabletten~7~1|109~Bier~8~1|111~Chips~8~1|146~Citroen prikwater (Jumbo)~8~2|"
       "245~Wasverzachter~7~2")
PRODUCTS = []
for row in RAW.split("|"):
    pid, name, gid, loc = row.split("~")
    PRODUCTS.append({"id": int(pid), "name": name, "product_group_id": int(gid), "shopping_location_id": int(loc),
                     "active": 1, "userfields": {"wekelijks": "6" if pid == "83" else ("1" if pid == "8" else None)}})
GROUPS = [{"id": i, "name": n} for i, n in enumerate(
    ["01 Pasta, rijst & wraps", "02 Groente & fruit", "03 Vlees, vis, brood & beleg", "04 Ontbijt", "05 Houdbaar",
     "06 Zuivel", "07 Schoonmaak & huishoud", "08 Noten, chips, wijn & bier", "09 Diepvries"], start=1)]
LISTS = [{"id": 1, "name": "Lidl"}, {"id": 2, "name": "Jumbo"}]
LOCS = [{"id": 1, "name": "Lidl"}, {"id": 2, "name": "Jumbo"}]


def name_of(text):
    p = match_product(parse_entry(text)[0], PRODUCTS)
    return p["name"] if p else None


@pytest.mark.parametrize("text,expected", [
    ("2 melk", ("melk", 2)), ("melk 2", ("melk", 2)), ("melk x2", ("melk", 2)), ("3x eieren", ("eieren", 3)),
    ("eieren", ("eieren", 1)), ("1,5 kipfilet", ("kipfilet", 1.5)), ("Hummus naturel", ("Hummus naturel", 1)),
])
def test_parse(text, expected):
    assert parse_entry(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("melk", "Melk (houdbaar)"), ("banaan", "Bananen"), ("bananen", "Bananen"), ("ui", "Uien"), ("uien", "Uien"),
    ("peer", "Peren"), ("appel", "Appels"), ("tomaat", "Tomaten"), ("ei", "Eieren"), ("eieren", "Eieren"),
    ("hummus", "Hummus naturel"), ("kaas", "Kaas jong (plakken)"), ("goudse kaas", "Goudse kaas (stuk, jong belegen)"),
    ("wc papier", None), ("toiletpapier", "Toiletpapier"), ("wc", None), ("wasverzachter", "Wasverzachter"),
    ("citroen", "Citroen"), ("lente ui", "Lente-ui"), ("komkomer", "Komkommer"), ("yoghurt", "Yoghurt"),
    ("griekse yoghurt", "Griekse yoghurt"), ("biertje", None), ("appeltaart", None), ("wortel", "Wortels"),
])
def test_match(text, expected):
    assert name_of(text) == expected


def make_data(items):
    return GrocyData.from_raw(PRODUCTS, GROUPS, LISTS, LOCS, items)


def test_items_sorted_by_route_and_done_last():
    d = make_data([
        {"id": 1, "product_id": 70, "amount": 12, "shopping_list_id": 1, "done": 0},
        {"id": 2, "product_id": 8, "amount": 1, "shopping_list_id": 1, "done": 0},
        {"id": 3, "product_id": 3, "amount": 1, "shopping_list_id": 1, "done": 1},
        {"id": 4, "product_id": None, "note": "Appeltaart", "amount": 1, "shopping_list_id": 1, "done": 0},
        {"id": 5, "product_id": 245, "amount": 1, "shopping_list_id": 2, "done": 0},
    ])
    lidl = d.items_for_list(1)
    assert [i.summary for i in lidl] == ["Bananen", "Eieren (12)", "Appeltaart", "Pasta"]
    assert lidl[0].description == "02 Groente & fruit"
    assert [i.name for i in d.items_for_list(2)] == ["Wasverzachter"]


def test_store_mapping_and_weekly():
    d = make_data([])
    assert d.list_for_product(245) == 2
    assert d.list_for_product(8) == 1
    assert d.location_for_list(2) == 2
    weekly = {p["name"]: q for p, q in d.weekly_products()}
    assert weekly == {"Cottage cheese": 6, "Bananen": 1}


def test_base_url():
    assert build_base_url("http://a0d7b954-grocy", 9192) == "http://a0d7b954-grocy:9192/api"
    assert build_base_url("http://192.168.1.5:9192/", None) == "http://192.168.1.5:9192/api"
    assert build_base_url("http://192.168.1.5:9192", 9192) == "http://192.168.1.5:9192/api"
    assert build_base_url("https://x.nl/grocy/api", 443) == "https://x.nl:443/grocy/api"


# --- coordinator-acties met een nep-Grocy ---------------------------------
class FakeApi:
    def __init__(self, items):
        self.items = {i["id"]: dict(i) for i in items}
        self.next_id = 100
        self.calls = []
        self.stock_tx = 0

    async def add_list_item(self, list_id, product_id, amount, note):
        self.calls.append(("add", list_id, product_id, amount, note))
        self.next_id += 1
        self.items[self.next_id] = {"id": self.next_id, "product_id": product_id, "amount": amount,
                                    "shopping_list_id": list_id, "note": note, "done": 0}
        return self.next_id

    async def update_list_item(self, item_id, data):
        self.calls.append(("update", item_id, data))
        self.items[item_id].update(data)

    async def delete_list_item(self, item_id):
        self.calls.append(("delete", item_id))
        self.items.pop(item_id)

    async def book_purchase(self, pid, amount, loc, price=None, purchased_date=None):
        self.stock_tx += 1
        self.calls.append(("purchase", pid, amount, loc) + ((round(price, 4),) if price is not None else ()))
        return f"tx{self.stock_tx}"

    async def price_transaction(self, pid, tx, price):
        self.calls.append(("price", pid, tx, round(price, 4)))
        return 1

    async def create_product(self, name, group_id, loc, template):
        self.calls.append(("create", name, group_id, loc))
        return 999

    async def undo_transaction(self, tx):
        self.calls.append(("undo", tx))

    async def get(self, path):
        assert path == "/stock/volatile"
        return {"missing_products": [{"id": 70, "amount_missing": 8}, {"id": 104, "amount_missing": 0.5}]}


class FakeStore:
    def async_delay_save(self, fn, delay):
        self.saved = fn()


def make_coordinator(items):
    from custom_components.boodschappen.coordinator import BoodschappenCoordinator
    c = BoodschappenCoordinator.__new__(BoodschappenCoordinator)
    c.api = FakeApi(items)
    from custom_components.boodschappen.bon import BonVerwerker
    c._store = FakeStore()
    c.state = {"transactions": {}, "afvink": [], "mappings": {}, "queue": [], "bonnen": [], "favorieten": {"vast": [], "verborgen": []},
               "afgevinkt": {}, "herinnerd": []}
    c._purchases = []
    c._purchases_ts = 0
    c.data = make_data(items)
    c.bon = BonVerwerker(c)

    async def _refresh():
        refresh(c)
    c.async_refresh = _refresh
    return c


def refresh(c):
    c.data = make_data(list(c.api.items.values()))


def run(coro):
    return asyncio.run(coro)


def test_add_text_matches_and_merges():
    c = make_coordinator([{"id": 1, "product_id": 70, "amount": 2, "shopping_list_id": 1, "done": 0}])
    run(c.add_text(1, "6 eieren"))
    assert c.api.items[1]["amount"] == 8  # opgehoogd, geen dubbel item
    run(c.add_text(1, "2 banaan"))
    assert c.api.calls[-1] == ("add", 1, 8, 2.0, None)
    run(c.add_text(1, "appeltaart"))
    assert c.api.calls[-1] == ("add", 1, None, 1.0, "appeltaart")


def test_check_only_marks_and_afronden_books_once():
    c = make_coordinator([{"id": 1, "product_id": 245, "amount": 2, "shopping_list_id": 2, "done": 0},
                          {"id": 2, "product_id": None, "note": "Taart", "amount": 1, "shopping_list_id": 2, "done": 0},
                          {"id": 3, "product_id": 70, "amount": 6, "shopping_list_id": 2, "done": 0},
                          {"id": 4, "product_id": 8, "amount": 1, "shopping_list_id": 1, "done": 0}])
    run(c.set_done(1, True))
    run(c.set_done(2, True))
    run(c.set_done(3, True))
    run(c.set_done(4, True))                    # andere winkel: blijft buiten deze afronding
    assert not [x for x in c.api.calls if x[0] == "purchase"]     # afvinken boekt niets meer
    assert c.api.items[1]["done"] == 1 and set(c.state["afgevinkt"]) == {"1", "2", "3", "4"}
    refresh(c)
    run(c.set_done(3, False))                   # foutje in de winkel: terugzetten, zonder Grocy-boeking
    assert c.api.items[3]["done"] == 0 and not [x for x in c.api.calls if x[0] in ("purchase", "undo")]
    refresh(c)
    run(c.set_amount(1, 3))                     # in het afrekenscherm aantal aanpassen
    refresh(c)
    res = run(c.afronden(2))
    assert res == {"geboekt": 1, "zonder_product": 1, "fouten": []}
    assert [x for x in c.api.calls if x[0] == "purchase"] == [("purchase", 245, 3.0, 2)]
    assert set(c.api.items) == {3, 4}           # mandje van de lijst gehaald; open item en andere winkel blijven
    assert c.state["afvink"][0]["datum"] and c.state["afvink"][0]["amount"] == 3.0
    assert set(c.state["afgevinkt"]) == {"4"}
    refresh(c)
    assert run(c.afronden(2))["geboekt"] == 0   # nogmaals: niets dubbel


def test_afronden_legacy_booked_item_not_double():
    c = make_coordinator([{"id": 1, "product_id": 245, "amount": 2, "shopping_list_id": 2, "done": 1}])
    c.state["transactions"] = {"1": "oud"}      # al geboekt onder de oude werkwijze
    assert run(c.afronden(2))["geboekt"] == 0 and not [x for x in c.api.calls if x[0] == "purchase"]


def test_unchecking_legacy_booked_item_undoes():
    c = make_coordinator([{"id": 1, "product_id": 245, "amount": 2, "shopping_list_id": 2, "done": 1}])
    c.state["transactions"] = {"1": "oud"}
    run(c.set_done(1, False))
    assert ("undo", "oud") in c.api.calls and c.state["transactions"] == {}


def test_add_done_goes_to_basket():
    c = make_coordinator([{"id": 1, "product_id": 70, "amount": 6, "shopping_list_id": 1, "done": 0}])
    run(c.add_text(1, "2 eieren", done=True))   # vergeten af te vinken: los in het mandje, open item blijft
    assert c.api.items[1]["amount"] == 6 and c.api.items[101]["done"] == 1 and c.api.items[101]["amount"] == 2
    assert "101" in c.state["afgevinkt"]


def test_vergeten_mandje_herinnering():
    import time as _t
    c = make_coordinator([{"id": 1, "product_id": 245, "amount": 2, "shopping_list_id": 2, "done": 1}])
    c._afgevinkt_bijwerken(c.data)
    assert c.vergeten_mandjes() == []           # net afgevinkt
    c.state["afgevinkt"]["1"] = _t.time() - 4 * 3600
    assert c.vergeten_mandjes() == [{"list_id": 2, "naam": "Jumbo", "aantal": 1}]
    c.herinnering_verstuurd(2)
    assert c.vergeten_mandjes() == []           # maar één keer melden
    run(c.afronden(2))
    assert c.state["herinnerd"] == []


def test_weekly_and_missing():
    c = make_coordinator([{"id": 1, "product_id": 8, "amount": 1, "shopping_list_id": 1, "done": 0}])
    assert run(c.add_weekly()) == 1  # bananen staan er al, cottage cheese erbij
    assert c.api.calls[-1] == ("add", 1, 83, 6.0, "weekvast")
    refresh(c)
    assert run(c.add_weekly()) == 0
    assert run(c.add_missing()) == 2
    assert ("add", 1, 104, 1, "voorraad laag") in c.api.calls


def test_rename_updates_amount():
    c = make_coordinator([{"id": 1, "product_id": 70, "amount": 2, "shopping_list_id": 1, "done": 0},
                          {"id": 2, "product_id": None, "note": "taart", "amount": 1, "shopping_list_id": 1, "done": 0}])
    run(c.rename(1, "Eieren (12)"))
    run(c.rename(2, "slagroomtaart 2"))
    assert c.api.items[1]["amount"] == 12
    assert c.api.items[2]["note"] == "slagroomtaart" and c.api.items[2]["amount"] == 2


# --- bonnetjes -------------------------------------------------------------
from custom_components.boodschappen.bon import prepare_lines, suggest_factor, mapping_key, _date  # noqa: E402


def test_prepare_lines_discount_and_ignore():
    lines = prepare_lines([
        {"bon": "KIPFILET", "product": "Kipfilet", "aantal": 1, "totaal": "5,49"},
        {"bon": "Korting", "product": "Korting", "aantal": 1, "totaal": -1.00},
        {"bon": "STATIEGELD", "product": "Statiegeld", "aantal": 1, "totaal": 0.15},
        {"bon": "BANANEN", "product": "Bananen", "aantal": 1, "totaal": 1.19},
    ])
    assert [(l["tekst"], l["totaal"], l["status"]) for l in lines] == [
        ("KIPFILET", 4.49, "nieuw"), ("STATIEGELD", 0.15, "genegeerd"), ("BANANEN", 1.19, "nieuw")]
    assert lines[0]["korting"] == -1.0
    assert suggest_factor("VRIJE UITLOOP EIEREN 6ST") == 6 and suggest_factor("Eieren 10 stuks") == 10 and suggest_factor("Bananen") == 1
    assert _date("03-10-2026") == "2026-10-03" and _date("2026-10-03") == "2026-10-03" and _date("onzin") is None


def _winkelen(c, item_ids, list_id=1, dagen_terug=0):
    import time as _t
    for i in item_ids:
        run(c.set_done(i, True))
    refresh(c)
    run(c.afronden(list_id))
    if dagen_terug:
        for a in c.state["afvink"]:
            a["ts"] -= dagen_terug * 86400
            a["datum"] = _t.strftime("%Y-%m-%d", _t.localtime(a["ts"]))
    refresh(c)


def test_bon_only_prices_and_never_books():
    c = make_coordinator([{"id": 1, "product_id": 8, "amount": 1, "shopping_list_id": 1, "done": 0},
                          {"id": 2, "product_id": 10, "amount": 1, "shopping_list_id": 1, "done": 0}])
    _winkelen(c, [1])                               # bananen afgerekend -> tx1; komkommer niet afgevinkt
    n_purchase = len([x for x in c.api.calls if x[0] == "purchase"])
    from datetime import date
    res = run(c.bon.verwerk("Lidl", date.today().isoformat(), "/media/bonnetjes/lidl/a.jpg", [
        {"bon": "BANANEN", "product": "Bananen", "grocy": "Bananen", "aantal": 1, "totaal": 1.19},
        {"bon": "KOMKOMMER", "product": "Komkommer", "grocy": "Komkommer", "aantal": 1, "totaal": 0.79},  # niet afgevinkt
        {"bon": "CHOCO PASEO", "product": "Chocoladepasta", "grocy": "", "aantal": 1, "totaal": 2.49},  # onbekend
    ]))
    assert len([x for x in c.api.calls if x[0] == "purchase"]) == n_purchase    # bon boekt NIETS
    assert ("price", 8, "tx1", 1.19) in c.api.calls
    assert c.api.items[2]["done"] == 0             # lijst blijft ongemoeid
    assert res["aantallen"] == {"prijs": 1, "los": 1, "te koppelen": 1} and res["niet_afgevinkt"] == 1
    bon = c.state["bonnen"][0]
    komkommer = next(l for l in bon["regels"] if l["tekst"] == "KOMKOMMER")
    assert komkommer["rest"] == 1.0 and komkommer["tx"] is None
    # zelfde bestand nogmaals: overslaan
    assert run(c.bon.verwerk("Lidl", None, "/media/bonnetjes/lidl/a.jpg", []))["overgeslagen"]
    # vanuit de pop-up alsnog boeken: met bonprijs en bondatum; open lijst-item verdwijnt
    assert run(c.bon.boek(bon["id"], [komkommer["id"]])) == 1
    assert c.api.calls[[x[0] for x in c.api.calls].index("delete", len(c.api.calls) - 2)] == ("delete", 2)
    assert ("purchase", 10, 1.0, 1, 0.79) in c.api.calls
    assert komkommer["status"] == "geboekt" and bon["afgehandeld"]
    assert run(c.bon.boek(bon["id"])) == 0         # niet dubbel


def test_late_bon_matches_on_bondatum():
    """Bon een week later verwerkt: koppelt toch aan de winkelboeking van die dag (de fout van 25 oktober)."""
    import time as _t
    c = make_coordinator([{"id": 1, "product_id": 8, "amount": 2, "shopping_list_id": 1, "done": 0}])
    _winkelen(c, [1], dagen_terug=7)
    bondag = c.state["afvink"][0]["datum"]
    n_purchase = len([x for x in c.api.calls if x[0] == "purchase"])
    res = run(c.bon.verwerk("Lidl", bondag, "laat", [{"bon": "BANANEN", "product": "Bananen", "grocy": "Bananen", "aantal": 2, "totaal": 2.38}]))
    assert res["aantallen"] == {"prijs": 1} and ("price", 8, "tx1", 1.19) in c.api.calls
    assert len([x for x in c.api.calls if x[0] == "purchase"]) == n_purchase
    # bon van een andere dag koppelt niet aan die boeking
    res = run(c.bon.verwerk("Lidl", "2020-01-01", "anders", [{"bon": "BANANEN", "product": "Bananen", "grocy": "Bananen", "aantal": 1, "totaal": 1.19}]))
    assert res["aantallen"] == {"los": 1}


def test_bon_partial_and_niet_boeken():
    from datetime import date
    c = make_coordinator([{"id": 1, "product_id": 8, "amount": 1, "shopping_list_id": 1, "done": 0}])
    _winkelen(c, [1])
    res = run(c.bon.verwerk("Lidl", date.today().isoformat(), "p", [
        {"bon": "BANANEN", "product": "Bananen", "grocy": "Bananen", "aantal": 3, "totaal": 3.57},
        {"bon": "KOMKOMMER", "product": "Komkommer", "grocy": "Komkommer", "aantal": 1, "totaal": 0.79}]))
    assert res["aantallen"] == {"deels": 1, "los": 1} and res["niet_afgevinkt"] == 2
    bon = c.state["bonnen"][0]
    assert bon["regels"][0]["rest"] == 2.0
    c.bon.niet_boeken(bon["id"])
    assert [l["status"] for l in bon["regels"]] == ["prijs", "niet geboekt"] and bon["afgehandeld"]


def test_queue_koppel_remembers_mapping_with_factor():
    c = make_coordinator([{"id": 1, "product_id": 70, "amount": 12, "shopping_list_id": 1, "done": 0}])
    _winkelen(c, [1])                              # 12 eieren afgerekend -> tx1
    run(c.bon.verwerk("Lidl", None, "b1", [{"bon": "SCHARRELEIEREN 6ST", "product": "Scharreleieren", "aantal": 2, "totaal": 3.78}]))
    q = c.state["queue"][0]
    assert q["factor"] == 6
    run(c.bon.koppel(q["id"], 70, 6))
    assert ("price", 70, "tx1", 0.315) in c.api.calls      # 3,78 / 12 stuks
    assert len([x for x in c.api.calls if x[0] == "purchase"]) == 1
    assert c.state["queue"] == []
    assert c.state["mappings"][mapping_key("Lidl", "SCHARRELEIEREN 6ST")]["factor"] == 6
    # volgende bon met dezelfde tekst: automatisch gekoppeld, factor 6, niet afgevinkt -> niet geboekt
    run(c.bon.verwerk("Lidl", None, "b2", [{"bon": "SCHARRELEIEREN 6ST", "product": "Scharreleieren", "aantal": 1, "totaal": 1.89}]))
    assert len([x for x in c.api.calls if x[0] == "purchase"]) == 1 and c.state["queue"] == []
    regel = c.state["bonnen"][0]["regels"][0]
    assert regel["bron"] == "koppeling" and regel["status"] == "los" and regel["rest"] == 6.0


def test_queue_negeer_and_nieuw_product_and_herkoppel():
    c = make_coordinator([])
    run(c.bon.verwerk("Jumbo Centrum", None, "b3", [
        {"bon": "PAPIEREN TAS", "product": "Tas", "aantal": 1, "totaal": 0.25},
        {"bon": "JUMBO WAFELS", "product": "Wafels", "aantal": 1, "totaal": 1.50},
        {"bon": "XYZ SAUS", "product": "Xyz saus", "aantal": 1, "totaal": 2.00},
    ]))
    q = {x["tekst"]: x for x in c.state["queue"]}
    assert set(q) == {"JUMBO WAFELS", "XYZ SAUS"}
    run(c.bon.negeer(q["XYZ SAUS"]["id"]))
    run(c.bon.nieuw_product(q["JUMBO WAFELS"]["id"], "Wafels", 4, 1))
    assert ("create", "Wafels", 4, 2) in c.api.calls       # Jumbo-winkel herkend uit 'Jumbo Centrum'
    assert c.state["queue"] == []
    bon = c.state["bonnen"][0]
    wafel = next(l for l in bon["regels"] if l["tekst"] == "JUMBO WAFELS")
    assert wafel["status"] == "los" and wafel["product_id"] == 999 and not wafel["tx"]
    assert not [x for x in c.api.calls if x[0] == "purchase"]
    run(c.bon.boek(bon["id"], [wafel["id"]]))       # zelf geboekt
    assert wafel["tx"] == "tx1"
    run(c.bon.herkoppel(bon["id"], wafel["id"], 70, 1))   # verkeerd product: boeking verhuist mee
    assert ("undo", "tx1") in c.api.calls
    assert wafel["product_id"] == 70 and wafel["status"] == "geboekt" and wafel["tx"] == "tx2"
    # genegeerde tekst wordt de volgende keer stil overgeslagen
    run(c.bon.verwerk("Jumbo", None, "b4", [{"bon": "XYZ SAUS", "product": "Xyz saus", "aantal": 1, "totaal": 2.0}]))
    assert c.state["queue"] == [] and c.state["bonnen"][0]["regels"][0]["status"] == "genegeerd"


def test_multipack_auto_match_goes_to_queue():
    c = make_coordinator([])
    run(c.bon.verwerk("Lidl", None, "b9", [{"bon": "VRIJE UITLOOP EIEREN 6ST", "product": "Eieren", "grocy": "Eieren", "aantal": 2, "totaal": 3.78}]))
    assert c.state["queue"][0]["factor"] == 6 and not [x for x in c.api.calls if x[0] in ("purchase", "price")]


from custom_components.boodschappen.logic import compute_favorites  # noqa: E402


def _p(pid, amount, day):
    return {"product_id": pid, "amount": amount, "purchased_date": day, "undone": 0}


def test_favorites_frequency_amount_and_filters():
    purchases = [
        _p(70, 12, "2026-09-05"), _p(70, 6, "2026-09-12"), _p(70, 6, "2026-09-12"), _p(70, 12, "2026-09-26"),  # eieren: 3 dagen
        _p(3, 1, "2026-09-05"), _p(3, 2, "2026-09-19"),            # pasta: 2 dagen
        _p(65, 1, "2026-09-05"),                                   # koffie: 1 dag -> te weinig
        _p(83, 6, "2026-09-05"), _p(83, 6, "2026-09-12"),          # cottage cheese: weekvast -> niet
        _p(245, 1, "2026-09-05"), _p(245, 1, "2026-09-20"),        # wasverzachter -> Jumbo
        {"product_id": 10, "amount": 1, "purchased_date": "2026-09-05", "undone": 1},  # ongedaan
        _p(10, 1, "2026-09-06"), _p(10, 1, "2026-09-13"),          # komkommer: staat open op lijst -> niet
    ]
    d = make_data([{"id": 1, "product_id": 10, "amount": 1, "shopping_list_id": 1, "done": 0}])
    fav = compute_favorites(purchases, d)
    assert [(f["name"], f["amount"], f["count"]) for f in fav[1]] == [("Eieren", 12, 3), ("Pasta", 2, 2)]
    assert [f["name"] for f in fav[2]] == ["Wasverzachter"]
    # vastpinnen (ook met weinig historie) en verbergen
    fav = compute_favorites(purchases, d, pinned=[65], hidden=[70])
    assert [f["name"] for f in fav[1]] == ["Koffie", "Pasta"] and fav[1][0]["pinned"]


def test_set_favorite_toggles():
    c = make_coordinator([])
    c.set_favorite(70, "vast"); c.set_favorite(3, "verberg")
    assert c.state["favorieten"] == {"vast": [70], "verborgen": [3]}
    c.set_favorite(70, "reset"); c.set_favorite(3, "vast")
    assert c.state["favorieten"] == {"vast": [3], "verborgen": []}


# --- aanbiedingen ------------------------------------------------------------
from custom_components.boodschappen import aanbiedingen as aanb  # noqa: E402


def test_aanbieding_helpers():
    t = aanb.html_naar_tekst("<html><script>x=1</script><div>Koffie<br>2e halve prijs</div><span>wo 30 sep t/m di 6 okt</span></html>")
    assert t.splitlines() == ["Koffie", "2e halve prijs", "wo 30 sep t/m di 6 okt"]
    assert aanb.parse_json('```json\n[{"key": "a", "product_id": 3}]\n```') == [{"key": "a", "product_id": 3}]
    assert aanb.parse_json("Hier: [1, 2] klaar") == [1, 2] and aanb.parse_json("geen json") is None
    assert aanb.euro("1,49") == 1.49 and aanb.euro("€ 2") == 2.0 and aanb.euro("-") is None
    assert aanb.multibuy("2 voor 4,99") == 2 and aanb.multibuy("2e halve prijs") == 2 and aanb.multibuy("1+1 gratis") == 2
    assert aanb.multibuy("3 voor 5") == 3 and aanb.multibuy("-25%") == 1


def test_inslaad_advies():
    # houdbaar (pasta): 6 weken voorraad, 2 per week, nog 3 thuis -> 12-3 = 9
    a, r = aanb.inslaad_advies(wekelijks=2, gewoon=1, voorraad=3, houdbaar_dagen=365, invries_dagen=0, mag_invriezen=True, actie="-30%")
    assert (a, r) == (9.0, "lang houdbaar")
    # vers vlees, invriesbaar (90 dagen): max 8 weken
    a, r = aanb.inslaad_advies(wekelijks=1, gewoon=1, voorraad=0, houdbaar_dagen=4, invries_dagen=90, mag_invriezen=True, actie="1,99")
    assert (a, r) == (8.0, "in te vriezen")
    # vers, niet invriesbaar: hooguit ~1 week -> gewoon aantal; '2 voor' rondt af op 2
    a, r = aanb.inslaad_advies(wekelijks=1, gewoon=1, voorraad=0, houdbaar_dagen=5, invries_dagen=0, mag_invriezen=False, actie="2 voor 3,00")
    assert (a, r) == (2.0, "beperkt houdbaar")
    # nooit meer dan het maximum
    a, _ = aanb.inslaad_advies(wekelijks=10, gewoon=1, voorraad=0, houdbaar_dagen=-1, invries_dagen=0, mag_invriezen=True, actie="")
    assert a == 12


class _State:
    def __init__(self, attrs):
        self.attributes = attrs


class _Ent:
    def __init__(self, entity_id):
        self.entity_id, self.platform = entity_id, "lidl"


class _Reg:
    def __init__(self, ids):
        self.entities = {i: _Ent(i) for i in ids}


class _States:
    def __init__(self, m):
        self.m = m

    def get(self, eid):
        return self.m.get(eid)

    def async_entity_ids(self, domain):
        return [e for e in self.m if e.startswith(domain + ".")]


class _Services:
    def __init__(self, antwoorden):
        self.antwoorden, self.calls = antwoorden, []

    async def async_call(self, domain, service, data, blocking=False, return_response=False):
        self.calls.append(data["instructions"])
        return {"data": self.antwoorden.pop(0)}


def test_aanbiedingen_ververs(monkeypatch):
    c = make_coordinator([{"id": 1, "product_id": 3, "amount": 1, "shopping_list_id": 1, "done": 0}])
    c._purchases = [_p(70, 12, "2026-09-05"), _p(70, 12, "2026-09-19"), _p(3, 2, "2026-09-05"), _p(3, 2, "2026-09-19"),
                    _p(65, 1, "2026-09-01"), _p(65, 1, "2026-09-20")]
    lidl = {"discounts": [
        {"id": "o1", "title": "Scharreleieren 10 stuks", "brand": "", "price": "2.19", "old_price": "2.79", "discount": "-21%",
         "start_date": "2026-10-05", "end_date": "2099-10-11"},
        {"id": "o2", "title": "Spaghetti", "price": "0.79", "old_price": "-", "discount": "-", "start_date": "2026-10-05", "end_date": "2099-10-11"},
        {"id": "o3", "title": "Grasmaaier", "price": "199", "discount": "-", "start_date": "2026-10-05", "end_date": "2099-10-11"},
    ]}
    states = {"sensor.lidl_offers": _State(lidl), "ai_task.gemini": _State({})}
    services = _Services([
        '[{"key": "lidl:folder:o1", "product_id": 70, "zeker": 0.95}, {"key": "lidl:folder:o2", "product_id": 3, "zeker": 0.9},'
        ' {"key": "lidl:folder:o3", "product_id": 3, "zeker": 0.2}]',
        '```json\n[{"titel": "Alle Jumbo koffiebonen", "actie": "2e halve prijs", "prijs": null, "geldig_tot": "2099-10-06", "product_id": 65, "zeker": 0.9}]\n```',
    ])

    class FakeHass:
        pass
    hass = FakeHass()
    hass.states, hass.services = _States(states), services
    c.hass = hass
    monkeypatch.setattr(aanb.er, "async_get", lambda h: _Reg(["sensor.lidl_offers"]))

    async def jumbo_pagina(self):
        return "Alle Jumbo koffiebonen\n2e halve prijs\nwo 30 sep t/m di 6 okt"
    monkeypatch.setattr(aanb.Aanbiedingen, "_jumbo_pagina", jumbo_pagina)

    async def api_get(path):
        if path.startswith("/stock/products/"):
            return {"stock_amount": 2, "avg_price": 0.25, "last_price": 0.27}
        return {}
    c.api.get = api_get

    a = aanb.Aanbiedingen(c)
    res = run(a.ververs())
    rows = {(r["winkel"], r["product"]): r for r in a.state["resultaat"]}
    assert set(rows) == {("Lidl", "Eieren"), ("Lidl", "Pasta"), ("Jumbo", "Koffie")}   # grasmaaier (laag vertrouwen) eruit
    assert rows[("Lidl", "Eieren")]["normale_prijs"] == 0.25 and rows[("Lidl", "Eieren")]["prijs"] == 2.19
    assert rows[("Jumbo", "Koffie")]["advies"] % 2 == 0          # 2e halve prijs -> even aantal
    # eieren: 2,19 / 10 stuks = 0,22 < 0,25 -> voordeel; pasta 0,79 > 0,25 -> geen voordeel (niet gemeld)
    assert rows[("Lidl", "Eieren")]["voordeel"] is True and rows[("Lidl", "Pasta")]["voordeel"] is False
    assert rows[("Lidl", "Pasta")]["advies"] == rows[("Lidl", "Pasta")]["gewoon"]
    assert {r["product"] for r in res["nieuw"]} == {"Eieren", "Koffie"} and len(services.calls) == 2
    # zichtbaar: pasta staat al op de lijst; negeren werkt
    z = {r["product"]: r for r in a.zichtbaar()}
    assert z["Pasta"]["op_lijst"] and not z["Eieren"]["op_lijst"]
    a.negeer(rows[("Lidl", "Eieren")]["key"])
    assert "Eieren" not in {r["product"] for r in a.zichtbaar()}
    # tweede ronde zonder wijzigingen: geen nieuwe AI-aanroepen, niets nieuw
    res2 = run(a.ververs())
    assert len(services.calls) == 2 and res2["nieuw"] == []


def test_prijs_per_stuk_en_voordeel():
    assert aanb.prijs_per_stuk(1.49, "2 voor 1,49") == 0.745
    assert round(aanb.prijs_per_stuk(2.00, "2e halve prijs"), 2) == 1.50
    assert aanb.prijs_per_stuk(3.00, "1+1 gratis") == 1.50
    assert aanb.prijs_per_stuk(2.49, "voor 2,49") == 2.49
    assert aanb.voordeel(2.99, 4.49) is False and aanb.voordeel(1.17, 0.745) is True
    assert aanb.voordeel(None, 1.0) is None and aanb.voordeel(2.42, 2.40) is False   # minder dan 3% verschil telt niet


def test_stuks_in_verpakking():
    assert aanb.stuks_in_verpakking("Scharreleieren 10 stuks") == 10
    assert aanb.stuks_in_verpakking("Kiwi", "6 st.") == 6 and aanb.stuks_in_verpakking("Yoghurt 4 x 125 g") == 4
    assert aanb.stuks_in_verpakking("Pasta 500 g") == 1


def test_actie_prijs():
    assert aanb.actie_prijs("2 voor 2,99") == 2.99 and aanb.actie_prijs("voor 4,49 per 350 gram") == 4.49
    assert aanb.actie_prijs("1+1 gratis") is None and aanb.actie_prijs("2e halve prijs") is None
    assert aanb.prijs_per_stuk(aanb.actie_prijs("2 voor 2,99"), "2 voor 2,99") == 1.495


def test_korting_pct():
    from custom_components.boodschappen.aanbiedingen import korting_pct
    assert korting_pct("25% KORTING") == 0.25
    assert korting_pct("UP TO 23% OFF") == 0.23
    assert korting_pct("2 voor 2,99") is None


def test_overslaan_onthoudt_niets():
    c = make_coordinator([])
    run(c.bon.verwerk("Lidl", None, "s1", [{"bon": "SPEELGOED TREIN", "product": "Trein", "aantal": 1, "totaal": 12.99}]))
    q = c.state["queue"][0]
    run(c.bon.negeer(q["id"], onthouden=False))
    assert c.state["queue"] == [] and c.state["mappings"] == {}
    assert c.state["bonnen"][0]["regels"][0]["status"] == "overgeslagen"
    assert c.state["bonnen"][0]["totaal"] == 12.99            # betaald is betaald: telt mee in het bontotaal
    # volgende keer weer gewoon in de wachtrij
    run(c.bon.verwerk("Lidl", None, "s2", [{"bon": "SPEELGOED TREIN", "product": "Trein", "aantal": 1, "totaal": 12.99}]))
    assert len(c.state["queue"]) == 1


def _nuxt(promoties, rubrieken):
    """Kleine nagemaakte __NUXT_DATA__: platte lijst met verwijzingen op index."""
    plat = []

    def voeg(v):
        i = len(plat)
        plat.append(None)
        if isinstance(v, dict):
            plat[i] = {k: voeg(x) for k, x in v.items()}
        elif isinstance(v, list):
            plat[i] = [voeg(x) for x in v]
        else:
            plat[i] = v
        return i

    voeg({"promoties": promoties, "rubrieken": [{"__typename": "PromotionCategoryType", "title": t, "promotions": p} for t, p in rubrieken]})
    return f'<html><script type="application/json" id="__NUXT_DATA__">{json.dumps(plat)}</script></html>'


def _promo(pid, titel, tags, sub="", eind="2099-12-08"):
    return {"__typename": "Promotion", "id": pid, "title": titel, "subtitle": sub, "tags": [{"text": t} for t in tags],
            "start": {"iso": "2026-12-02T00:01:00+01:00"}, "end": {"iso": f"{eind}T23:59:59+01:00"}}


def test_jumbo_uit_paginagegevens():
    p1, p2 = _promo("1", "Frambozen", ["voor 2,49"], "Bak 150 gram"), _promo("2", "Broccoli", ["voor 1,19", "Alleen online"])
    uit = {o["titel"]: o for o in aanb.jumbo_uit_nuxt(_nuxt([p1, p2], [("Aardappelen, groente en fruit", [p1])]))}
    assert uit["Frambozen"]["categorie"] == "Aardappelen, groente en fruit" and uit["Frambozen"]["prijs"] == 2.49
    assert uit["Broccoli"]["kanaal"] == "alleen online" and uit["Broccoli"]["actie"] == "voor 1,19"
    assert uit["Broccoli"]["tot"] == "2099-12-08" and len(uit) == 2
    assert aanb.jumbo_uit_nuxt("<html>geen gegevens</html>") == []


def test_variant_klopt():
    vers = {"titel": "Frambozen", "categorie": "Aardappelen, groente en fruit"}
    assert not aanb.variant_klopt(vers, "Frambozen (diepvries)") and aanb.variant_klopt(vers, "Frambozen")
    assert aanb.variant_klopt({"titel": "Frambozen", "categorie": "Diepvries"}, "Frambozen (diepvries)")
    assert not aanb.variant_klopt({"titel": "Shawarma"}, "Vega shoarma")
    assert aanb.variant_klopt({"titel": "Beyond Meat vleesvervangers"}, "Vega hamburgers")
    assert not aanb.variant_klopt({"titel": "Crispy Vegan Chicken Schnitzel"}, "Kipschnitzel")
    assert aanb.variant_klopt({"titel": "Champignons"}, "Champignons")


def test_bonprijs_en_telt():
    bonnen = [{"datum": f"2026-11-0{i}", "regels": [{"product_id": 70, "aantal": 2, "factor": 6, "totaal": t}]}
              for i, t in ((1, 2.86), (2, 2.86), (3, 3.78))]
    assert round(aanb.bonprijs(bonnen, 70), 3) == 0.238 and aanb.bonprijs(bonnen[:1], 70) is None
    assert not aanb.telt_als_actie({"soort": "coupon", "geactiveerd": False, "voordeel": True}, "2026-12-05")
    assert aanb.telt_als_actie({"soort": "coupon", "geactiveerd": True, "voordeel": True}, "2026-12-05")
    assert not aanb.telt_als_actie({"soort": "folder", "van": "2026-12-07"}, "2026-12-05")


def test_coupons_activeren(monkeypatch):
    c = make_coordinator([])
    coupons = [{"id": "a", "title": "Wortels", "activated": False, "end_date": "2099-01-01"},
               {"id": "b", "title": "Taart", "activated": False, "is_special": True, "end_date": "2099-01-01"}]
    states = {"sensor.lidl_coupons": _State({"coupons": coupons})}
    gedrukt = []

    class Diensten:
        async def async_call(self, domain, service, data, blocking=False, return_response=False):
            gedrukt.append((domain, service, data["entity_id"]))
            coupons[0]["activated"] = True

    class FakeHass:
        pass
    hass = FakeHass()
    hass.states, hass.services = _States(states), Diensten()
    c.hass = hass
    monkeypatch.setattr(aanb.er, "async_get", lambda h: _Reg(["sensor.lidl_coupons", "button.lidl_activate_all_coupons"]))
    a = aanb.Aanbiedingen(c)
    assert a.coupon_stand() == {"kan": True, "geactiveerd": 0, "te_activeren": 1, "zelf_kiezen": 1}
    res = run(a.coupons_activeren(automatisch=True, wachten=0))
    assert res["nieuw"] == 1 and gedrukt == [("button", "press", "button.lidl_activate_all_coupons")]
    run(a.coupons_activeren(wachten=0))   # niets meer te doen: niet nog eens drukken
    assert len(gedrukt) == 1
    a.state["resultaat"] = [{"key": "k", "winkel": "Lidl", "product_id": 3, "product": "Pasta", "titel": "Taart", "list_id": 1}]
    a.onjuist("k")
    assert a.zichtbaar() == []
