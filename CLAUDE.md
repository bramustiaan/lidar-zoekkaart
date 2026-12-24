# Lidar zoekkaart Achterhoek

Webapp (PWA) voor Bram en zijn broers: zoeken naar historische plekken (1400 tot 1800) rond
Doetinchem en Ulft voor metaaldetectie. Live: https://bramustiaan.github.io/lidar-zoekkaart/
(GitHub Pages, repo bramustiaan/lidar-zoekkaart, branch main, publiek). Een push staat binnen
ongeveer een minuut online.

## Opbouw
- `index.html`: de hele app (Leaflet + proj4leaflet + geotiff.js van CDN), geen buildstap.
  - Kaartstelsel: Rijksdriehoek (EPSG:28992) met het tegelraster van Kadaster Topotijdreis,
    omdat de historische kaarten alleen zo bestaan. Andere bronnen gaan via WMS of worden
    omgerekend (OpenStreetMap via tile.openstreetmap.de, per tegel affiene transformatie).
    tile.openstreetmap.org zelf blokkeert verzoeken zonder Referer.
  - Hoogtedata: AHN `dtm_05m`/`dsm_05m` via PDOK WCS, altijd 0,5 m, max 1200 x 1200 m.
    Lokaal reliëf en schaduw worden in de browser berekend (`boxMean`, lopende sommen).
  - `const SITES=[...]`: kastelenlijst uit Wikidata (ververs met `tools/update_sites.py`).
- `site-info.json`: samenvatting, bescherming en bronnen per plek, op Wikidata-nummer.
  Handmatig onderzocht; nu de 10 plekken het dichtst bij Ulft. Alleen feiten uit de bronnen.
- `monumenten-info.json`: naam/beschrijving per rijksmonumentvlak (RCE linked data),
  ververs met `tools/update_monumenten.py`.
- `archeologie-oij.json`: dubbelbestemmingen Waarde - Archeologie uit het bestemmingsplan Buitengebied
  Oude IJsselstreek 2017 (GML van ruimtelijkeplannen.nl, RD, vereenvoudigd op 0,75 m). Alleen buitengebied.
  De PDOK-WMS `kadaster/plu` toont alle dubbelbestemmingen en negeert filters, daarom een eigen bestand.
- `oudekaarten.json` + `oudekaarten/`: laag "Losse oude kaarten" (foto's van oude kaarten, rechtgezet).
  Bron en vaste punten (tekening-px naar RD) in `oudekaarten/bron/<naam>.jpg` en `.punten.json`;
  `python tools/oude_kaart.py <naam> "<titel>" "<bron>"` maakt `<naam>.webp` en werkt de lijst bij.
  Kies vaste punten die in de hoogtedata te zien zijn (kruisingen, grachthoeken). Sinderen: rest 7 tot 23 m.
- `sw.js`: service worker. **Verhoog `CACHE` (zoekkaart-vN) bij elke release**, anders zien
  geïnstalleerde apps de oude versie.
- `tools/analyse_plek.py naam x_rd y_rd [grootte_m] [contrast]`: maakt beelden (lokaal reliëf 10 en 25 m,
  schaduw, kaart 1850, luchtfoto) met lettervakken in `analyses/naam/` om met Claude Code te bekijken.
  Die map staat in .gitignore.
- `analyse/`: wat in de app komt. `vormen.json` is de kaartlaag "Claude-analyse": per vorm q (Wikidata),
  soort (gracht, laag, kern, hoog, verboden, onzeker, modern), naam, tekst, type (line/polygon) en rd
  (RD-coördinaten; polygon = lijst ringen, tweede ring is een gat). Vormen afleiden uit de hoogtedata
  (contouren van lokaal reliëf), niet op het oog tekenen. Tekst en beelden per plek staan in site-info.json (an).
- `tests/smoke.mjs`: rooktest in headless Edge (`cd tests && npm install && npm test`).

## Let op
- Rijksmonumenten die als punt in het register staan (bijvoorbeeld 16074 Slot Ulft, 16066
  Zwanenburg, 39087 Sinderen) hebben geen rood vlak; vermeld dat in site-info.json.
- Monument 46148 "overblijfselen van het kasteel Wisch" is het terrein van Oud-Wisch (De Heuven).
- Teksten in de app: Nederlands, geen gedachtestreepjes als leesteken.
- Nuttige bron voor verdwenen kastelen in Oude IJsselstreek: https://edepot.wur.nl/181215
