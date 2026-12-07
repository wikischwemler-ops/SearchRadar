"""Tests with small, simplified result pages. Run: python -m pytest -q"""
import json
import os

from searchradar import filters
from searchradar.config import load_settings, load_topics
from searchradar.portals import PORTALS, autoscout24, detect_portal, kleinanzeigen, mobile_de, newest_first

ROOT = os.path.dirname(os.path.dirname(__file__))

AS24 = """
<main>
 <article data-guid="abc-123" data-make="volkswagen" data-model="golf" data-price="32990"
          data-mileage="45000" data-first-registration="03-2021" data-listing-zip-code="10115">
   <a href="/angebote/volkswagen-golf-gti-abc-123"><h2>VW Golf GTI 2.0 TSI DSG</h2></a>
   <span>Panorama, AHK</span>
 </article>
</main>"""

AS24_NEXT = json.dumps({"props": {"pageProps": {"listings": [{
    "id": "xyz-9", "url": "/angebote/xyz-9",
    "vehicle": {"make": "VW", "model": "Golf", "modelVersionInput": "GTI DSG"},
    "tracking": {"price": "31000", "mileage": "50000", "firstRegistration": "05-2020"},
    "location": {"zip": "10115", "city": "Berlin"}}]}}})

KA_CAR = """
<ul>
 <li><article class="aditem" data-adid="2711" data-href="/s-anzeige/vw-golf-gti/2711-216-3331">
   <div class="aditem-main--top--left">10115 Berlin</div>
   <h2><a class="ellipsis" href="/s-anzeige/vw-golf-gti/2711-216-3331">VW Golf 8 GTI DSG Pano</a></h2>
   <p class="aditem-main--middle--description">Scheckheft, AHK, Nichtraucher</p>
   <p class="aditem-main--middle--price-shipping--price">29.900 € VB</p>
   <div class="aditem-main--bottom"><span class="simpletag">62.000 km</span><span class="simpletag">EZ 07/2020</span></div>
 </article></li>
</ul>"""

KA_BIKE = """
<article class="aditem" data-adid="555" data-href="/s-anzeige/rennrad/555-217-3331">
  <div class="aditem-main--top--left">10117 Berlin</div>
  <h2><a class="ellipsis" href="/s-anzeige/rennrad/555-217-3331">Canyon Rennrad Carbon Ultegra</a></h2>
  <p class="aditem-main--middle--description">RH 56, top Zustand</p>
  <p class="aditem-main--middle--price-shipping--price">1.450 € VB</p>
  <div class="aditem-main--bottom"><span class="simpletag">Versand möglich</span></div>
</article>"""

MOBILE = """
<div><a href="/fahrzeuge/details.html?id=987654&amp;foo=1">
  <h2>Volkswagen Golf GTI DSG</h2><span>EZ 02/2021 · 38.500 km · 33.450 €</span></a></div>"""


def test_autoscout24_articles():
    (l,) = autoscout24.parse(AS24)
    assert (l.id, l.price, l.mileage, l.year) == ("abc-123", 32990, 45000, 2021)
    assert l.url.endswith("/angebote/volkswagen-golf-gti-abc-123")


def test_autoscout24_next_data_fallback():
    (l,) = autoscout24.parse(f'<script id="__NEXT_DATA__" type="application/json">{AS24_NEXT}</script>')
    assert (l.id, l.price, l.mileage, l.year) == ("xyz-9", 31000, 50000, 2020)


def test_kleinanzeigen_car_and_bike():
    (car,) = kleinanzeigen.parse(KA_CAR)
    assert (car.id, car.price, car.mileage, car.year, car.location) == ("2711", 29900, 62000, 2020, "10115 Berlin")
    (bike,) = kleinanzeigen.parse(KA_BIKE)
    assert (bike.id, bike.price, bike.mileage, bike.year) == ("555", 1450, None, None)


def test_mobile_de():
    (l,) = mobile_de.parse(MOBILE)
    assert (l.id, l.price, l.mileage, l.year) == ("987654", 33450, 38500, 2021)


def test_filters():
    (l,) = kleinanzeigen.parse(KA_CAR)
    f = {"max_price": 30000, "title_must_contain": ["GTI"],
         "must_contain": ["DSG", ["Panorama", "Pano"], "AHK"], "must_not_contain": ["Unfall"]}
    assert filters.check_basic(l, f)[0]
    assert filters.missing_title_keywords(l.title, f) == []
    assert filters.missing_keywords(f"{l.title} {l.text}", f) == []
    assert filters.missing_keywords("Golf GTI", f) == ["DSG", "Panorama / Pano", "AHK"]
    assert not filters.check_basic(l, {"max_price": 20000})[0]
    assert not filters.check_basic(l, {"min_year": 2021})[0]
    assert not filters.check_basic(l, {"require_known": ["year", "price", "location", "mileage"], "max_year": 2019})[0]


def test_word_start_matching():
    t = filters._norm("Ich versuche es mit Panoramadach")
    assert filters.has(t, "pano") and not filters.has(t, "suche")
    (bike,) = kleinanzeigen.parse(KA_BIKE)
    assert not filters.check_basic(bike, {"require_known": ["mileage"]})[0]  # unknown -> rejected


def test_portals():
    assert detect_portal("https://www.autoscout24.de/lst/vw").key == "autoscout24"
    assert detect_portal("https://suchen.mobile.de/fahrzeuge/search.html").key == "mobile_de"
    assert detect_portal("https://www.kleinanzeigen.de/s-fahrraeder/k0c217").key == "kleinanzeigen"
    assert "sort=age" in newest_first("https://www.autoscout24.de/lst/vw?zip=1", PORTALS["autoscout24"])
    url = "https://www.kleinanzeigen.de/s-autos/k0c216"
    assert newest_first(url, PORTALS["kleinanzeigen"]) == url


def test_shipped_config_is_valid():
    s = load_settings(os.path.join(ROOT, "settings.json"))
    assert s["max_notifications_per_run"] > 0
    topics = load_topics(os.path.join(ROOT, "searches"))
    assert {t.file for t in topics} >= {"cars", "bikes", "monitors"}
    for t in topics:
        for search in t.searches:
            assert search.filters.get("must_not_contain"), "defaults must be merged into filters"
            for u in search.urls:
                detect_portal(u)


def test_regex_terms_for_clothing_size():
    import json as _j
    from searchradar.config import merge_filters
    raw = _j.load(open(os.path.join(ROOT, "searches", "clothing.json"), encoding="utf-8"))
    f = merge_filters(raw["defaults"], raw["searches"][1]["filters"])  # eBay search: size via keywords
    for text in ["Adidas Terrex Jacke Größe S", "Terrex Hose Gr. S", "Terrex Softshell S/M", "size small"]:
        assert filters.missing_keywords(text, f) == [], text
    for text in ["Terrex Jacke Größe XS", "Terrex Größe Schwarz M", "Terrex Jacke Gr. M", "Terrex Größe S-M"]:
        assert filters.missing_keywords(text, f) != [], text
    assert filters.found_keywords("Terrex Jacke Größe S", f) == ["größe s"]
    assert filters.excluded_by("Adidas Terrex Kinderjacke Größe S", f) == "Kinder"


# ---- re-checks, price history, overview ------------------------------------------------

from searchradar.portals import check_detail
from searchradar.results import Results
from searchradar import site


def test_check_detail_gone_and_price():
    ka = PORTALS["kleinanzeigen"]
    alive = ('<h1 id="viewad-title">Adidas Terrex Jacke Größe S</h1><h2 id="viewad-price">55 € VB</h2>'
             '<p id="viewad-description-text">Originalkarton nicht mehr verfügbar.</p>'
             '<section class="similar">Andere Anzeige wurde gelöscht</section>')
    url = "https://www.kleinanzeigen.de/s-anzeige/x/777-160-1"
    assert check_detail(200, url, alive, ka, "777") == (False, 55)          # description text must not count
    sold = alive.replace("Adidas Terrex", "Gelöscht • Adidas Terrex")
    assert check_detail(200, url, sold, ka, "777")[0] is True
    assert check_detail(404, url, "", ka, "777")[0] is True
    assert check_detail(200, "https://www.kleinanzeigen.de/s-terrex/k0", "<p>Suche</p>", ka, "777")[0] is True
    gone_page = "<h1>Ups</h1><p>Die Anzeige ist nicht mehr verfügbar.</p>"
    assert check_detail(200, url, gone_page, ka, "777")[0] is True
    ld = '<script type="application/ld+json">{"@type":"Car","offers":{"price":"31490.00"}}</script><h1>x</h1>'
    assert check_detail(200, "https://www.autoscout24.de/angebote/abc-123", ld, PORTALS["autoscout24"], "abc-123") == (False, 31490)


def test_results_history_and_removal(tmp_path):
    (l,) = kleinanzeigen.parse(KA_CAR)
    r = Results(str(tmp_path / "m.json"))
    r.add("cars", "Cars", "🚗", "cars/Golf", "Golf", l, ["DSG"])
    m = r.get("cars/Golf", l.key)
    assert m["history"] == [[m["found"], 29900]]
    assert r.update_price(m, 29900) is None
    assert r.update_price(m, 28500) == (29900, 28500) and len(m["history"]) == 2
    assert r.mark_gone(m) is False            # first "gone" may be a hiccup
    r.update_price(m, None)                   # seen again -> counter reset
    assert m["gone_count"] == 0
    assert r.mark_gone(m) is False and r.mark_gone(m) is True
    assert r.get("cars/Golf", l.key) is None
    r.save()
    assert json.load(open(tmp_path / "m.json"))["matches"] == []


def test_site_build(tmp_path):
    (l,) = kleinanzeigen.parse(KA_CAR)
    r = Results(str(tmp_path / "m.json"))
    r.add("cars", "Cars", "🚗", "cars/Golf", "Golf", l, ["DSG"])
    r.update_price(r.get("cars/Golf", l.key), 27900)
    r.save()
    data = site.load(str(tmp_path / "m.json"))
    html = site.build_html(data)
    assert "VW Golf 8 GTI DSG Pano" in html and "</script><" not in html.split('id="data"')[1].split("</script>")[0]
    md = site.build_markdown(data)
    assert "27.900 € ▼ (was 29.900 €)" in md and "(https://www.kleinanzeigen.de/s-anzeige/" in md


# ---- real HTML samples (Nov 2026) and the Golf 7 search ----------------------------------

FIX = os.path.join(os.path.dirname(__file__), "fixtures")


def _fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as fh:
        return fh.read()


def test_kleinanzeigen_new_layout():
    parsed = kleinanzeigen.parse(_fixture("kleinanzeigen.html"))
    assert [l.id for l in parsed] == ["3562284248", "3554963525", "3521667313"]   # no nationwide "altads"
    golf, facelift, wanted = parsed
    assert (golf.id, golf.title, golf.price, golf.mileage, golf.year, golf.location) == \
        ("3562284248", "VW Golf 7 1.2 TSI", 9490, 90000, 2016, "73061 Ebersbach an der Fils")
    assert golf.url == "https://www.kleinanzeigen.de/s-anzeige/vw-golf-7-1-2-tsi/3562284248-216-8871"
    assert (facelift.price, facelift.mileage, facelift.year) == (7100, 142300, 2018)  # not the struck-through 7.300
    assert wanted.extra["wanted"] is True


def test_mobile_de_current_layout():
    sportsvan, golf = mobile_de.parse(_fixture("mobile_de.html"))
    assert (golf.id, golf.title, golf.price, golf.mileage, golf.year, golf.location) == \
        ("446694686", "Volkswagen Golf VII Lim. Trendline BMT/Start-Stopp- I Hand", 8999, 147000, 2018, "70469 Stuttgart")
    assert golf.url == "https://suchen.mobile.de/fahrzeuge/details.html?id=446694686"
    assert sportsvan.title.startswith("Volkswagen Golf Sportsvan")   # "Gesponsert" badge stripped


def test_golf7_search_criteria():
    topics = {t.file: t for t in load_topics(os.path.join(ROOT, "searches"))}
    f = topics["cars"].searches[0].filters
    assert "Gesuch" in f["must_not_contain"] and "Variant" in f["must_not_contain"]   # lists merged
    golf, facelift, wanted = kleinanzeigen.parse(_fixture("kleinanzeigen.html"))
    sportsvan, golf_mobile = mobile_de.parse(_fixture("mobile_de.html"))

    def ok(l):
        return filters.check_basic(l, f)[0] and not filters.missing_title_keywords(l.title, f)

    assert ok(golf) and ok(facelift) and ok(golf_mobile)           # "Unfallfrei" must not reject
    assert not ok(wanted) and not ok(sportsvan)
    for title in ["VW Golf 6 1.4", "Golf VI Comfortline", "Golf 8 Life", "Golf VIII", "VW Golf 4", "Golf Variant 1.0"]:
        assert filters.excluded_by(title, f), title
    for title in ["Golf VII Highline", "Golf 7.5 TSI", "VW Golf 7 1.0 TSI", "Golf 1.2 TSI BlueMotion"]:
        assert not filters.excluded_by(title, f), title
    assert filters.excluded_by("Golf 7 Unfallwagen", f) and not filters.excluded_by("Golf 7 unfallfrei", f)
    assert filters.excluded_by("Motor defekt", f) and not filters.excluded_by("keine Defekte", f)


def test_detail_color_exclusion():
    from searchradar import filters
    f = {"detail_must_not_contain": ["re:außenfarbe\\W*schwarz"]}
    assert filters.detail_excluded_by("Außenfarbe Schwarz Lackierung Metallisch", f)
    assert filters.detail_excluded_by("Außenfarbe: Schwarz", f)
    assert not filters.detail_excluded_by("Außenfarbe Grau Farbe der Innenausstattung Schwarz", f)


def test_doors_exclusion():
    from searchradar import filters
    f = {"detail_must_not_contain": ["re:(?<!\\w)türen\\W*(2/3|[23])(?![\\d/])"]}
    assert filters.detail_excluded_by("Anzahl Türen 2/3 HU bis", f)
    assert filters.detail_excluded_by("Sitzplätze 5 Türen 3 Angebotsnummer", f)
    assert not filters.detail_excluded_by("Anzahl Türen 4/5", f)
    assert not filters.detail_excluded_by("Türen 4 Angebotsnummer", f)


def test_ebay_parser_and_clothing_filters():
    import json
    from pathlib import Path
    from searchradar import filters
    from searchradar.config import load_topics
    from searchradar.portals import detect_portal
    html = (Path(__file__).parent / "fixtures" / "ebay.html").read_text(encoding="utf-8")
    portal = detect_portal("https://www.ebay.de/sch/i.html?_nkw=x")
    items = portal.parse(html)
    assert [i.id for i in items] == ["800915005919", "920141395112", "800914478652"]  # placeholder skipped
    pants = items[1]
    assert pants.title == "adidas Terrex AXP Damen Multifunktionshose Schwarz Größe s Outdoor"
    assert pants.price == 1 and pants.extra.get("auction")
    assert items[2].price == 1056
    assert pants.url == "https://www.ebay.de/itm/920141395112"
    import json as _j
    raw = _j.loads(Path("searches/clothing.json").read_text(encoding="utf-8"))
    from searchradar.config import merge_filters
    f = merge_filters(raw["defaults"], raw["searches"][1]["filters"])  # eBay search (keyword size filter)
    shoe_ok, why = filters.check_basic(items[0], {**f, "max_price": None})
    assert not shoe_ok, why
    assert not filters.check_basic(items[2], {**f, "max_price": None})[0]
    assert filters.check_basic(pants, f)[1] == "contains 'Damen'"   # men only
    pants.title = pants.title.replace("Damen", "Herren")
    pants.text = pants.text.replace("Damen", "Herren")
    assert filters.check_basic(pants, f)[0]
    assert not filters.missing_keywords(f"{pants.title} {pants.text}", f)


def test_auto_topic_resolution(tmp_path):
    from searchradar.config import Topic
    from searchradar.main import resolve_auto_topics

    class FakeTg:
        calls = []
        def create_topic(self, name, chat_id=None):
            self.calls.append(name)
            return 42

    path = tmp_path / "topics.json"
    t = Topic(file="clothing", topic="Clothing", emoji="👕", telegram_thread_id="auto",
              telegram_topic_name="Bekleidung")
    tg = FakeTg()
    resolve_auto_topics(tg, [t], str(path), dry_run=False)
    assert t.telegram_thread_id == 42 and tg.calls == ["👕 Bekleidung"]
    t2 = Topic(file="clothing", topic="Clothing", telegram_thread_id="auto")
    resolve_auto_topics(tg, [t2], str(path), dry_run=False)
    assert t2.telegram_thread_id == 42 and len(tg.calls) == 1  # created only once


def test_idealo_product_page():
    from pathlib import Path
    from searchradar.portals import detect_portal
    html = (Path(__file__).parent / "fixtures" / "idealo.html").read_text(encoding="utf-8")
    items = detect_portal("https://www.idealo.de/preisvergleich/OffersOfProduct/1_x.html").parse(html)
    assert len(items) == 1
    it = items[0]
    assert it.id == "209644835" and it.price == 689 and it.title == "Garmin Rally RS210 Powermeter Pedale"
    assert it.url.endswith("209644835_-rally-rs210-powermeter-pedale-garmin.html")


def test_hide_via_telegram_button_and_reply(tmp_path):
    import json as _j
    from types import SimpleNamespace
    from searchradar.main import Runner
    from searchradar.models import Listing
    from searchradar.telegram import hide_button

    args = SimpleNamespace(state=str(tmp_path / "seen.json"), matches=str(tmp_path / "m.json"),
                           hidden=str(tmp_path / "hidden.json"), dry_run=False, verbose=False,
                           topic=None, search=None)
    settings = {"request_delay_seconds": [0, 0], "max_detail_checks_per_run": 1, "max_notifications_per_run": 5}
    r = Runner(args, settings)
    a = Listing("kleinanzeigen", "111", "https://www.kleinanzeigen.de/s-anzeige/a/111-160-1", "Terrex A", 50)
    b = Listing("kleinanzeigen", "222", "https://www.kleinanzeigen.de/s-anzeige/b/222-160-1", "Terrex B", 60)
    for l in (a, b):
        r.results.add("clothing", "Clothing", "👕", "clothing/S", "S", l, [])
    assert hide_button(a.key)[0][0]["callback_data"] == "hide:kleinanzeigen:111"

    calls = []
    def api(method, **p):
        calls.append(method)
        if method == "getUpdates":
            return [
                {"update_id": 7, "callback_query": {"id": "c1", "data": "hide:kleinanzeigen:111",
                                                    "message": {"chat": {"id": -1}, "message_id": 5}}},
                {"update_id": 9, "message": {"chat": {"id": 42}, "message_id": 1,
                    "text": "/start h-autoscout24-aca6938d-a083-48b3-9524-b277b58401c0"}},
                {"update_id": 8, "message": {"chat": {"id": -1}, "message_id": 9, "text": "x",
                    "reply_to_message": {"from": {"is_bot": True}, "text": "Terrex B",
                        "entities": [{"type": "text_link", "offset": 0, "length": 8, "url": b.url}]}}},
            ]
        return True
    r.tg.api = api
    r.process_telegram()
    assert a.key in r.hidden and b.key in r.hidden
    assert "autoscout24:aca6938d-a083-48b3-9524-b277b58401c0" in r.hidden
    assert r.results.get("clothing/S", a.key) is None and r.results.get("clothing/S", b.key) is None
    saved = _j.load(open(args.hidden))
    assert saved["telegram_offset"] == 9 and len(saved["hidden"]) == 3
    assert "answerCallbackQuery" in calls and "setMessageReaction" in calls


def test_tablet_search_criteria():
    """Only tablets with USB-C video out: Galaxy Tab S7/S8 (+/Ultra) and Xiaomi Pad 6 - no FE/Lite, no iPad."""
    topics = {t.file: t for t in load_topics(os.path.join(ROOT, "searches"))}
    f = topics["tablets"].searches[0].filters
    for title in ["Samsung Galaxy Tab S7 128 GB", "Galaxy Tab S7+ 5G 256GB", "Samsung Galaxy Tab S8 Ultra",
                  "Tab S8 WiFi mit S Pen", "Xiaomi Pad 6 8/256 GB", "Xiaomi Mi Pad 6 Grau"]:
        assert not filters.missing_title_keywords(title, f), title
        assert not filters.excluded_by(title, f), title
    for title in ["Apple iPad 6 32 GB", "Xiaomi Pad 6S Pro", "Samsung Galaxy Tab S6 Lite", "Galaxy Tab S9 FE",
                  "Samsung Galaxy Tab S10", "Samsung Galaxy Tab S8.4 LTE"]:
        assert filters.missing_title_keywords(title, f) or filters.excluded_by(title, f), title
    for title in ["Galaxy Tab S7 FE 64GB", "Galaxy Tab S7FE 2021", "Samsung Galaxy Tab S7 Lite", "Suche Galaxy Tab S8",
                  "Galaxy Tab S7 Display defekt"]:
        assert filters.excluded_by(title, f), title
    assert not filters.excluded_by("Galaxy Tab S7 sehr guter Zustand, Feiertag Abholung", f)


def test_notify_on_first_run_per_topic():
    topics = {t.file: t for t in load_topics(os.path.join(ROOT, "searches"))}
    assert topics["tablets"].searches[0].notify_on_first_run is True    # topic-level override
    assert topics["cars"].searches[0].notify_on_first_run is None       # falls back to settings.json
