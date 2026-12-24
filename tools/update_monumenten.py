"""Ververs monumenten-info.json: naam, soort, datering en beschrijving per rijksmonument.

Haalt eerst alle rijksmonument-vlakken in het kaartgebied op (PDOK, RCE INSPIRE)
en zoekt per monumentnummer de gegevens op in de linked data van de RCE.

Gebruik:  python tools/update_monumenten.py
"""
import json, re, pathlib, urllib.request, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
BBOX = "190000,420000,245000,470000"  # moet gelijk zijn aan de bbox in index.html
WFS = ("https://service.pdok.nl/rce/ps-ch/wfs/v1_0?service=WFS&version=2.0.0&request=GetFeature"
       "&typeNames=ps-ch:rce_inspire_polygons&outputFormat=application/json"
       f"&bbox={BBOX},urn:ogc:def:crs:EPSG::28992")
SPARQL = "https://api.linkeddata.cultureelerfgoed.nl/datasets/rce/cho/services/cho/sparql"
Q = '''PREFIX ceo: <https://linkeddata.cultureelerfgoed.nl/def/ceo#>
PREFIX skos: <http://www.w3.org/2004/02/skos/core#>
SELECT ?nr (SAMPLE(?n) AS ?naam) (GROUP_CONCAT(DISTINCT ?om;separator="|~|") AS ?oms) (SAMPLE(?al) AS ?aard)
 (GROUP_CONCAT(DISTINCT ?fl;separator="; ") AS ?functie) (SAMPLE(?loc) AS ?plaats)
 (SAMPLE(?gem) AS ?gemeente) (SAMPLE(?dt) AS ?datum) (SAMPLE(?cn) AS ?complex) WHERE {
 VALUES ?nr { %s }
 ?m ceo:rijksmonumentnummer ?nr .
 OPTIONAL { ?m ceo:heeftNaam/ceo:naam ?n }
 OPTIONAL { ?m ceo:heeftOmschrijving/ceo:omschrijving ?om }
 OPTIONAL { ?m ceo:heeftMonumentAard/skos:prefLabel ?al }
 OPTIONAL { ?m ceo:heeftOorspronkelijkeFunctie/ceo:heeftFunctieNaam/skos:prefLabel ?fl }
 OPTIONAL { ?m ceo:heeftLocatieAanduiding/ceo:locatienaam ?loc }
 OPTIONAL { ?m ceo:heeftBasisregistratieRelatie/ceo:gemeentenaam ?gem }
 OPTIONAL { ?m ceo:datumInschrijvingInMonumentenregister ?dt }
 OPTIONAL { ?m ceo:isOnderdeelVanComplex/ceo:heeftNaam/ceo:naam ?cn }
} GROUP BY ?nr'''

def get_json(url, data=None):
    req = urllib.request.Request(url, data=data, headers={
        "Accept": "application/sparql-results+json, application/json", "User-Agent": "zoekkaart/1.0"})
    return json.load(urllib.request.urlopen(req, timeout=180))

gj = get_json(WFS)
nums = sorted({f["properties"]["ciCitation"].rstrip("/").rsplit("/", 1)[1]
               for f in gj["features"] if f["properties"]["namespace"] == "nlps-rijksmonumenten"})
print(len(nums), "monumentnummers")
out = {}
for i in range(0, len(nums), 60):
    vals = " ".join(f'"{n}"' for n in nums[i:i + 60])
    rows = get_json(SPARQL, urllib.parse.urlencode({"query": Q % vals}).encode())["results"]["bindings"]
    for r in rows:
        g = lambda k: r.get(k, {}).get("value", "").strip()
        # een monument kan meerdere omschrijvingen hebben: kies de langste die geen bronnenlijst is
        kandidaten = [o.strip() for o in g("oms").split("|~|") if o.strip()]
        echte = [o for o in kandidaten if not o.lower().startswith("bronnen")] or kandidaten
        oms = max(echte, key=len) if echte else ""
        oms = re.sub(r"^Omschrijving\s*", "", re.sub(r"\n\s*\n+", "\n\n", oms).strip())
        rec = dict(n=g("naam"), o=oms[:2500], a=g("aard"), f=g("functie"), p=g("plaats"),
                   g=g("gemeente"), d=g("datum")[:4], c=g("complex"))
        out[g("nr")] = {k: v for k, v in rec.items() if v}
    print(f"{min(i + 60, len(nums))}/{len(nums)}")
(ROOT / "monumenten-info.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
print("klaar:", len(out), "monumenten; ontbrekend:", [n for n in nums if n not in out][:10])
