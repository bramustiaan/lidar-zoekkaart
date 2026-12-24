"""Ververs de kastelenlijst (const SITES in index.html) vanuit Wikidata.

Zoekt kastelen, havezaten, burchten, ruïnes, forten en archeologische vindplaatsen
binnen 22 km van Doetinchem. Uitgebreide teksten en bronnen staan los hiervan in site-info.json
(gekoppeld op Wikidata-nummer, dus die blijven bewaard).

Gebruik:  python tools/update_sites.py
"""
import json, re, pathlib, urllib.request, urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
Q = '''SELECT DISTINCT ?item ?itemLabel ?typeLabel ?lat ?lon ?inception WHERE {
  SERVICE wikibase:around { ?item wdt:P625 ?c . bd:serviceParam wikibase:center "Point(6.29 51.965)"^^geo:wktLiteral . bd:serviceParam wikibase:radius "22" . }
  ?item wdt:P31 ?type .
  VALUES ?type { wd:Q23413 wd:Q879050 wd:Q1543939 wd:Q16748868 wd:Q109607 wd:Q1785071 wd:Q2087181 wd:Q839954 wd:Q751876 wd:Q57821 wd:Q1068842 wd:Q15848826 wd:Q2232001 }
  BIND(geof:latitude(?c) AS ?lat) BIND(geof:longitude(?c) AS ?lon)
  OPTIONAL { ?item wdt:P571 ?inception }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "nl,en". }
}'''
req = urllib.request.Request("https://query.wikidata.org/sparql",
    data=urllib.parse.urlencode({"query": Q}).encode(),
    headers={"Accept": "application/sparql-results+json", "User-Agent": "zoekkaart/1.0 (hobbyproject)"})
rows = json.load(urllib.request.urlopen(req, timeout=120))["results"]["bindings"]
seen = {}
for b in rows:
    q = b["item"]["value"].rsplit("/", 1)[1]; name = b["itemLabel"]["value"]; t = b["typeLabel"]["value"]
    if "Samian" in name or t in ("voetgangersbrug", "stadsmuur") or name.startswith("Q"):
        continue
    if t == "verdedigingswerk" and "Fort" not in name and "schans" not in name.lower():
        continue
    y = b.get("inception", {}).get("value", "")[:4]
    if q in seen:
        if y and (not seen[q]["y"] or y < seen[q]["y"]):
            seen[q]["y"] = y
        continue
    seen[q] = dict(n=name, t=t, la=round(float(b["lat"]["value"]), 5), lo=round(float(b["lon"]["value"]), 5), y=y, q=q)
sites = sorted(seen.values(), key=lambda s: s["n"])
html = (ROOT / "index.html").read_text(encoding="utf-8")
new, n = re.subn(r"const SITES=\[.*?\];", lambda m: "const SITES=" + json.dumps(sites, ensure_ascii=False, separators=(",", ":")) + ";", html, count=1, flags=re.S)
assert n == 1, "const SITES niet gevonden in index.html"
(ROOT / "index.html").write_text(new, encoding="utf-8")
print(len(sites), "plekken in index.html gezet")
