// Rooktest: start een lokale webserver, opent de app in Edge en controleert de kernfuncties.
// Eenmalig: cd tests && npm install      Daarna: npm test
import puppeteer from 'puppeteer-core';
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const EDGE = process.env.BROWSER || 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const types = { '.html': 'text/html', '.json': 'application/json', '.js': 'text/javascript', '.png': 'image/png', '.webmanifest': 'application/manifest+json', '.webp': 'image/webp' };
const server = http.createServer((req, res) => {
  const f = path.join(ROOT, decodeURIComponent(new URL(req.url, 'http://x').pathname.replace(/^\/$/, '/index.html')));
  if (!f.startsWith(ROOT) || !fs.existsSync(f)) { res.writeHead(404); return res.end(); }
  let body = fs.readFileSync(f);
  // maak de kaart bereikbaar voor de test
  if (f.endsWith('index.html')) body = body.toString().replace('new Gps().addTo(map);', 'new Gps().addTo(map);window._map=map;');
  res.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream' }); res.end(body);
}).listen(0);
const url = `http://localhost:${server.address().port}/`;

const ok = (cond, msg) => { console.log((cond ? 'OK   ' : 'FOUT ') + msg); if (!cond) process.exitCode = 1; };
const b = await puppeteer.launch({ executablePath: EDGE, headless: true, defaultViewport: { width: 1400, height: 900 } });
try {
  const p = await b.newPage(); const errs = []; p.on('pageerror', e => errs.push(e.message));
  await p.goto(url, { waitUntil: 'networkidle2' }); await new Promise(r => setTimeout(r, 3000));
  const counts = await p.evaluate(() => { let mon = 0, geel = 0; _map.eachLayer(l => { if (l.feature) mon++; if (l.options && l.options.color === '#ffc53d') geel++; }); return { mon, geel }; });
  ok(counts.mon > 100, `rijksmonumenten geladen (${counts.mon})`);
  ok(counts.geel >= 10, `plekken met uitgebreide info (${counts.geel})`);
  // losse oude kaart Sinderen
  await p.click('#okList button');
  await new Promise(r => setTimeout(r, 1500));
  const okImg = await p.evaluate(() => { const i = document.querySelector('.leaflet-hist-pane img.leaflet-image-layer'); return i ? i.naturalWidth : 0; });
  ok(okImg > 500, `losse oude kaart Sinderen zichtbaar (${okImg} px breed)`);
  await p.screenshot({ path: path.join(ROOT, 'analyses', 'oudekaart-test.png') });
  await p.evaluate(() => { document.getElementById('okOn').click(); });
  // monument-popup Oud-Wisch (46148)
  const tekst = await p.evaluate(async () => { let hit; _map.eachLayer(l => { if (l.feature && l.feature.properties.ciCitation.endsWith('/46148')) hit = l; });
    _map.fitBounds(hit.getBounds(), { maxZoom: 13, animate: false }); hit.fire('click', { latlng: hit.getBounds().getCenter(), originalEvent: {} }, true);
    await new Promise(r => setTimeout(r, 800)); return document.querySelector('.leaflet-popup-content')?.innerText || ''; });
  ok(/Wisch/.test(tekst) && /Middeleeuwen/.test(tekst), 'monumentpopup toont naam en datering');
  // hoogtedata laden bij Lichtenberg
  await p.evaluate(() => { _map.closePopup(); _map.setView([51.90086, 6.39467], 12, { animate: false }); });
  await new Promise(r => setTimeout(r, 1000)); await p.click('#load');
  await p.waitForFunction(() => /Geladen|mislukt/.test(document.getElementById('stat').textContent), { timeout: 180000 });
  const stat = await p.$eval('#stat', e => e.textContent);
  ok(/0,50 meter per pixel/.test(stat), 'hoogtedata op volle resolutie: ' + stat);
  await new Promise(r => setTimeout(r, 1500));
  ok(await p.$$eval('.leaflet-lidar-pane img', x => x.length) === 1, 'hoogtekaart zichtbaar');
  await p.click('.lidar-btn');
  ok(await p.$$eval('.leaflet-lidar-pane img', x => x.length) === 0, 'knop zet hoogtekaart uit');
  ok(errs.length === 0, 'geen scriptfouten' + (errs.length ? ': ' + errs.join(' | ') : ''));
} finally { await b.close(); server.close(); }
