"""Formkurve – automatischer Rauchtest.

Erzeugt Testdaten, startet einen lokalen Server, öffnet die App in Chromium
und prüft Import, Routen und das Layout der Tab-Leiste.

Voraussetzungen:
  pip install playwright pillow && playwright install chromium
  npm install --prefix tests fflate@0.8.2 leaflet@1.9.4
Aufruf (im Projektordner):  python3 tests/run.py
"""
import datetime as dt, functools, http.server, math, os, sys, threading, zipfile
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
T = os.path.join(ROOT, 'tests'); FX = os.path.join(T, 'fixtures'); OUT = os.path.join(T, 'out'); NM = os.path.join(T, 'node_modules')
os.makedirs(FX, exist_ok=True); os.makedirs(OUT, exist_ok=True)
fails = []
def check(ok, msg):
    print(('  ok   ' if ok else '  FAIL ') + msg)
    if not ok: fails.append(msg)

# ---------- Testdaten ----------
C = (47.697, 8.635)
def loop(km, ang=0.0, n=300):
    R = km * 1000 / (2 * math.pi); k = math.cos(math.radians(C[0])); pts = []
    for i in range(n + 1):
        a = ang + i / n * 2 * math.pi
        dx = R * (math.cos(a) - math.cos(ang)); dy = R * (math.sin(a) - math.sin(ang))
        pts.append((C[0] + dy / 111320, C[1] + dx / (111320 * k)))
    return pts
def gpx(pts, start=None, kmh=None, name=None, tag='trkpt', amp=40):
    k = math.cos(math.radians(C[0])); o = ['<?xml version="1.0"?><gpx version="1.1">']
    if name: o.append(f'<metadata><name>{name}</name></metadata>')
    o.append('<trk><trkseg>' if tag == 'trkpt' else '<rte>')
    t, prev = start, None
    for i, (la, lo) in enumerate(pts):
        inner = f'<ele>{450 + amp * math.sin(i / len(pts) * 2 * math.pi):.1f}</ele>'
        if t is not None:
            if prev: t += dt.timedelta(seconds=math.hypot((la - prev[0]) * 111320, (lo - prev[1]) * 111320 * k) / (kmh / 3.6))
            inner += f'<time>{t.strftime("%Y-%m-%dT%H:%M:%SZ")}</time>'
        o.append(f'<{tag} lat="{la:.6f}" lon="{lo:.6f}">{inner}</{tag}>'); prev = (la, lo)
    o.append('</trkseg></trk></gpx>' if tag == 'trkpt' else '</rte></gpx>')
    return '\n'.join(o)

NOW = dt.datetime(2026, 12, 10, 10, 0)  # feste Uhrzeit im Browser, damit das Ergebnis nicht vom Zeitpunkt des Tests abhängt
today = NOW.replace(hour=7)
X = ['<?xml version="1.0"?>', '<HealthData locale="de_CH">']
for i in range(60, 0, -1):
    d = (today - dt.timedelta(days=i)).date(); ds = d.isoformat(); pd = (d - dt.timedelta(days=1)).isoformat()
    for src in ('iPhone', 'Garmin Connect'):  # gleiche Schritte aus zwei Quellen: dürfen nicht doppelt zählen
        X.append(f'<Record type="HKQuantityTypeIdentifierStepCount" sourceName="{src}" unit="count" startDate="{ds} 08:00:00 +0100" endDate="{ds} 09:00:00 +0100" value="9000"/>')
    X.append(f'<Record type="HKQuantityTypeIdentifierRestingHeartRate" sourceName="Garmin Connect" unit="count/min" startDate="{ds} 06:00:00 +0100" endDate="{ds} 06:00:00 +0100" value="52"/>')
    X.append(f'<Record type="HKQuantityTypeIdentifierHeartRateVariabilitySDNN" sourceName="Apple Watch" unit="ms" startDate="{ds} 03:00:00 +0100" endDate="{ds} 03:01:00 +0100" value="50">\n<MetadataEntry key="x" value="y"/>\n</Record>')
    X.append(f'<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="Garmin Connect" startDate="{pd} 23:00:00 +0100" endDate="{ds} 03:00:00 +0100" value="HKCategoryValueSleepAnalysisAsleepCore"/>')
    X.append(f'<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="Garmin Connect" startDate="{ds} 03:00:00 +0100" endDate="{ds} 06:30:00 +0100" value="HKCategoryValueSleepAnalysisAsleepDeep"/>')
    X.append(f'<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="Garmin Connect" startDate="{pd} 22:30:00 +0100" endDate="{ds} 06:45:00 +0100" value="HKCategoryValueSleepAnalysisInBed"/>')
files = {}
for i, (km, kmh, typ, ang) in enumerate([(6, 10, 'Running', 0), (6.1, 10.5, 'Running', 0), (10, 10, 'Running', 1), (30, 24, 'Cycling', 2)]):
    d = today - dt.timedelta(days=5 + i * 3); fn = f'route_{d:%Y-%m-%d}_{i}.gpx'
    files[fn] = gpx(loop(km, ang), d, kmh, name=f'Route {d:%Y-%m-%d}')
    X.append(f'<Workout workoutActivityType="HKWorkoutActivityType{typ}" duration="40" durationUnit="min" sourceName="Apple Watch" startDate="{d:%Y-%m-%d %H:%M:%S} +0100" endDate="{d:%Y-%m-%d %H:%M:%S} +0100">\n<WorkoutStatistics type="HKQuantityTypeIdentifierDistanceWalkingRunning" sum="{km}" unit="km"/>\n<WorkoutStatistics type="HKQuantityTypeIdentifierHeartRate" average="147.6" minimum="90" maximum="171" unit="count/min"/>\n<WorkoutRoute sourceName="Apple Watch">\n<FileReference path="/workout-routes/{fn}"/>\n</WorkoutRoute>\n</Workout>')
X.append('</HealthData>')
with zipfile.ZipFile(os.path.join(FX, 'Export.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
    z.writestr('apple_health_export/export.xml', '\n'.join(X))
    for fn, t in files.items(): z.writestr('apple_health_export/workout-routes/' + fn, t)
open(os.path.join(FX, 'komoot.gpx'), 'w').write(gpx(loop(45, 3, 500), name='Randen-Panorama', tag='rtept', amp=200))
open(os.path.join(FX, 'kaputt.gpx'), 'w').write('<gpx></gpx>')
y = today.date()
open(os.path.join(FX, 'gesundheit.txt'), 'w').write('\n'.join([
    f"Schritte;1'234;count;{y}T08:00:00+01:00;{y}T09:00:00+01:00;iPhone",
    f'Ruhepuls;58;bpm;{y}T06:00:00+01:00;{y}T06:00:00+01:00;Garmin',
    f'Schlafanalyse;Kern;;{y - dt.timedelta(days=1)}T23:30:00+01:00;{y}T05:00:00+01:00;Garmin',
    f'Schlafanalyse;Wach;;{y}T05:00:00+01:00;{y}T05:10:00+01:00;Garmin']))
try:
    from PIL import Image; Image.new('RGB', (256, 256), (222, 226, 214)).save(os.path.join(FX, 'tile.png'))
except ImportError:
    pass

# ---------- Wetter-Attrappe (Open-Meteo) ----------
import json
def wx_json():
    base = NOW.replace(hour=0)
    times = [(base + dt.timedelta(hours=i)).strftime('%Y-%m-%dT%H:%M') for i in range(48)]
    nowh = NOW.hour
    pp = [75 if nowh <= i % 24 <= nowh + 2 else 10 for i in range(48)]
    return json.dumps({'current': {'temperature_2m': 3.4, 'apparent_temperature': 0.8, 'weather_code': 61, 'wind_speed_10m': 14, 'wind_gusts_10m': 30, 'is_day': 1},
        'hourly': {'time': times, 'temperature_2m': [4 + 4 * math.sin((i % 24 - 8) / 24 * math.pi) for i in range(48)], 'apparent_temperature': [2] * 48,
                   'precipitation_probability': pp, 'weather_code': [61 if p > 50 else 2 for p in pp], 'wind_gusts_10m': [25] * 48, 'is_day': [1 if 8 <= i % 24 <= 16 else 0 for i in range(48)]},
        'daily': {'temperature_2m_max': [8, 9], 'temperature_2m_min': [1, 2], 'precipitation_sum': [3, 0], 'precipitation_probability_max': [75, 20],
                  'sunrise': [base.strftime('%Y-%m-%dT07:55')] * 2, 'sunset': [base.strftime('%Y-%m-%dT23:30')] * 2}})
def mehr(pg, sel):
    """Karte auf «Heute» aufklappen und den ganzen Text lesen."""
    b = pg.locator(f"{sel} [data-more][aria-expanded=false]")
    if b.count(): b.first.click(); pg.wait_for_timeout(250)
    return pg.inner_text(sel)
WX = {'calls': []}

# ---------- Server und Netz ----------
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/'
CORS = {'Access-Control-Allow-Origin': '*'}
def net(r):
    u = r.request.url
    if '//api.open-meteo.com' in u:
        WX['calls'].append(u); return r.fulfill(status=200, content_type='application/json', body=wx_json(), headers={'Access-Control-Allow-Origin': '*'})
    if 'geocoding-api.open-meteo.com' in u:
        return r.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'},
                         body=json.dumps({'results': [{'name': 'Schaffhausen', 'latitude': 47.6973, 'longitude': 8.6349, 'admin1': 'Schaffhausen', 'country_code': 'CH'}]}))
    if 'fflate' in u: return r.fulfill(path=os.path.join(NM, 'fflate/umd/index.js'), content_type='application/javascript', headers=CORS)
    if u.endswith('leaflet.js'): return r.fulfill(path=os.path.join(NM, 'leaflet/dist/leaflet.js'), content_type='application/javascript', headers=CORS)
    if u.endswith('leaflet.css'): return r.fulfill(path=os.path.join(NM, 'leaflet/dist/leaflet.css'), content_type='text/css', headers=CORS)
    if 'raw.githubusercontent.com' in u: return r.fulfill(status=404, headers=CORS)
    if 'geo.admin.ch' in u or 'openstreetmap' in u:
        tile = os.path.join(FX, 'tile.png')
        return r.fulfill(path=tile, content_type='image/png') if os.path.exists(tile) else r.abort()
    r.continue_()

# Trainingsdetails im Health-Export
get0 = lambda pg: pg.evaluate("JSON.parse(localStorage.getItem('fk-routes'))")
LAYOUT = """()=>{const v=e=>e.offsetParent!==null;const t=[...document.querySelectorAll('.tab')].map(e=>e.getBoundingClientRect());const n=document.querySelector('.tabs').getBoundingClientRect();
const cs=t.map(x=>x.x+x.width/2);const gaps=cs.slice(1).map((c,i)=>c-cs[i]);
return {gaps, mid:(cs[0]+cs[cs.length-1])/2-(n.x+n.width/2), fit:[...document.querySelectorAll('.tab')].every(e=>e.scrollWidth<=e.clientWidth),
ow:document.documentElement.scrollWidth, minh:Math.min(...[...document.querySelectorAll('.tab,.seg button,#altRoute,.row,.rrow')].filter(v).map(e=>e.getBoundingClientRect().height))}}"""

sys.path.insert(0, T); import csp
check(csp.check()[2], 'Prüfsumme des Skripts in der Sicherheitsrichtlinie aktuell')

with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    def new(w=390, **k):
        c = b.new_context(viewport={'width': w, 'height': 844}, service_workers='block', timezone_id='Europe/Zurich', **k); pg = c.new_page()
        pg.on('pageerror', lambda e: errs.append(str(e))); pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        pg.route('**/*', net); pg.clock.set_fixed_time(NOW.replace(tzinfo=dt.timezone(dt.timedelta(hours=1)))); return pg
    for w in (320, 390, 430):
        pg = new(w)
        pg.goto(URL); pg.evaluate('localStorage.clear()'); pg.reload(); pg.wait_for_timeout(800)
        for v in ('heute', 'form', 'trends', 'routen', 'daten'):
            pg.click(f'.tab[data-v={v}]'); pg.wait_for_timeout(700)
            L = pg.evaluate(LAYOUT)
            check(max(L['gaps']) - min(L['gaps']) <= 1 and abs(L['mid']) <= 1, f'{w}px {v}: Tabs gleich verteilt und zentriert {L["gaps"]}')
            check(L['fit'], f'{w}px {v}: keine Tab-Beschriftung umbrochen')
            check(L['ow'] <= w, f'{w}px {v}: keine Überbreite ({L["ow"]})')
            check(L['minh'] >= 44, f'{w}px {v}: Trefferflächen >= 44 px ({L["minh"]})')
        pg.close()

    pg = new()
    pg.goto(URL); pg.evaluate('localStorage.clear()'); pg.reload(); pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(OUT, '1-heute-beispiel.png'), full_page=True)
    check(pg.locator('#v-heute .smp').count() == 3 and pg.locator('#v-heute .smpn').is_visible(), 'Beispieldaten sind auf jeder Karte erkennbar')
    check(pg.evaluate("[...document.querySelectorAll('body,body *')].every(e=>['','::before','::after'].every(p=>{const c=getComputedStyle(e,p||null);return !['fixed','sticky'].includes(c.position)||c.content==='none'&&p||e.id==='tabs'||c.display==='none'||!e.offsetParent&&!e.getClientRects().length||e.getBoundingClientRect().top>60}))") and 'gradient' in pg.evaluate("getComputedStyle(document.body).backgroundImage"), 'Farbverlauf auf body, kein fixierter Balken am oberen Rand')
    pg.click('.tab[data-v=routen]'); pg.wait_for_timeout(400)
    pg.set_input_files('#fGpx', [os.path.join(FX, 'komoot.gpx'), os.path.join(FX, 'kaputt.gpx')]); pg.wait_for_timeout(600)
    check('1 Route importiert' in pg.inner_text('#rstatus') and 'ohne GPS-Track' in pg.inner_text('#rstatus'), 'GPX-Import meldet 1 Route und 1 fehlerhafte Datei')
    pg.click('.tab[data-v=daten]'); pg.wait_for_timeout(300)
    pg.set_input_files('#fExport', os.path.join(FX, 'Export.zip')); pg.wait_for_timeout(3000)
    st = pg.inner_text('#status'); check('60 Tage' in st and '3 neue Routen' in st, f'Health-Export: {st}')
    d = pg.evaluate("JSON.parse(localStorage.getItem('fk-data'))"); k = sorted(d['days'])[-1]; day = d['days'][k]
    check(day.get('steps') == 9000, f'Schritte nicht doppelt gezählt ({day.get("steps")})')
    check(day.get('sleep') == 7.5, f'Schlaf ohne «Im Bett» ({day.get("sleep")} h)')
    w6 = [w for w in d['w'] if w.get('km') == 6]; check(len(d['w']) == 4 and w6 and w6[0]['hr'] == 148 and w6[0]['mx'] == 171, 'Trainings mit Distanz und Puls importiert')
    rs = pg.evaluate("JSON.parse(localStorage.getItem('fk-routes'))")
    run6 = [r for r in rs if r['sport'] == 'run' and 5.5 < r['km'] < 6.5]
    check(len(run6) == 1 and len(run6[0]['dates']) == 2, '6-km-Runde zusammengeführt (2×)')
    check(any(r['sport'] == 'bike' and 29 < r['km'] < 31 for r in rs), 'Velo-Route aus Workout-Typ erkannt')
    check(not any(r.get('sample') for r in rs), 'Beispielrouten nach Import entfernt')
    pg.set_input_files('#fShortcut', os.path.join(FX, 'gesundheit.txt')); pg.wait_for_timeout(500)
    d = pg.evaluate("JSON.parse(localStorage.getItem('fk-data'))"); t = d['days'].get(y.isoformat(), {})
    check(t.get('steps') == 1234 and t.get('sleep') == 5.5 and t.get('rhr') == 58, f'Kurzbefehl-Datei korrekt gelesen ({t})')
    pg.click('.tab[data-v=routen]'); pg.wait_for_timeout(300); pg.click('.rrow >> nth=0'); pg.wait_for_timeout(900)
    pg.screenshot(path=os.path.join(OUT, '2-routen.png'), full_page=True)
    pg.evaluate("document.querySelector('[data-sp] button[data-s=bike]').dataset.s='<img src=x>'"); pg.click('[data-sp] button >> nth=1'); check(all(r['sport'] in ('run', 'bike', 'hike', 'ski') for r in get0(pg)), 'unbekannte Sportart aus dem DOM wird verworfen')
    pg.click('[data-sp] button[data-s=hike]'); check(pg.locator('[data-sp] button[data-s=hike][aria-pressed=true]').count() == 1, 'Sportart einer Route änderbar')
    pg.click('.tab[data-v=heute]'); pg.wait_for_timeout(900)
    check(pg.locator('#route .rname').count() == 1 or 'keine Route' in pg.inner_text('#route'), 'Tagesroute oder Ruhetag-Hinweis angezeigt')
    pg.screenshot(path=os.path.join(OUT, '3-heute-import.png'), full_page=True)
    # Wetter
    pg.wait_for_timeout(500)
    wx = mehr(pg, '#wx')
    check('3°' in wx and 'Leichter Regen' in wx, 'Wetterkarte zeigt aktuelle Temperatur und Wetterlage')
    check('Bestes Zeitfenster' in wx, 'bestes Trainingsfenster berechnet')
    check('Regen in den nächsten Stunden' in wx, 'Regenhinweis bei hoher Regenwahrscheinlichkeit')
    check(any('meteoswiss_icon_seamless' in c for c in WX['calls']), 'MeteoSchweiz-Modell angefragt')
    check(pg.locator('#wx .hr.win').count() == 2 and 'Open-Meteo (CC BY 4.0)' in pg.inner_text('#wxsrc'), 'bestes Zeitfenster im Stundenband markiert, Quelle genannt')
    pg.click('#wx [data-more]'); pg.wait_for_timeout(200); check('Gefühlt' not in pg.inner_text('#wx') and len(pg.inner_text('#wx')) < 190, 'Wetterkarte zugeklappt kurz')
    pg.click('#route [data-more]'); pg.wait_for_timeout(600); check(pg.locator('#mapToday').is_visible() and pg.locator('#sportSeg button').count() == 2, 'Route klappt mit Karte und Sportwahl auf'); pg.click('#route [data-more]'); pg.wait_for_timeout(200)
    pg.click('.tab[data-v=daten]'); pg.wait_for_timeout(300)
    pg.fill('#wxQ', 'Schaff'); pg.wait_for_timeout(900); pg.click('[data-geo="0"]'); pg.wait_for_timeout(300)
    loc = pg.evaluate("JSON.parse(localStorage.getItem('fk-cfg')).loc")
    check(loc and loc['name'] == 'Schaffhausen', f'Ortssuche setzt Wetter-Ort ({loc})')
    pg.click('.tab[data-v=heute]'); pg.wait_for_timeout(900)
    check('Schaffhausen' in mehr(pg, '#wx'), 'Wetterkarte nutzt neuen Ort')
    pg.screenshot(path=os.path.join(OUT, '4-heute-wetter.png'), full_page=True)
    # Form
    pg.click('.tab[data-v=form]'); pg.wait_for_timeout(500); f = pg.inner_text('#v-form')
    check('Min pro Woche' in f and 'Schmerlat-Runde' in f and 'Ziel 40:00' in f, 'Form zeigt Trainingsform und Ziel')
    check(pg.locator('#fp path').count() >= 2 and pg.locator('#rp circle').count() >= 1 and pg.locator('#wp path').count() >= 1, 'drei Diagramme gezeichnet')
    pg.click('#v-form details summary'); pg.fill('#tform input[name=t]', '31:00'); pg.click('#tform .primary'); pg.wait_for_timeout(300)
    check('31:00' in pg.inner_text('#fcards') and 'bereits unter deiner Zielzeit' in pg.inner_text('#fcards'), 'eingetragene Zeit verbessert die Schätzung')
    pg.locator('#fp').scroll_into_view_if_needed(); bx = pg.locator('#fp').bounding_box(); pg.mouse.move(bx['x'] + 200, bx['y'] + 60); check('Ermüdung' in pg.inner_text('#fp-t'), 'Diagramm zeigt Werte beim Berühren')
    pg.screenshot(path=os.path.join(OUT, '5-form.png'), full_page=True)
    # Linse ziehen
    def drag(a, b, slow=True):
        A, B = (pg.locator(f'.tab[data-v={v}]').bounding_box() for v in (a, b)); y = A['y'] + 25; pg.mouse.move(A['x'] + 30, y); pg.mouse.down()
        for i in range(1, 11): pg.mouse.move(A['x'] + 30 + (B['x'] - A['x']) * i / 10, y); pg.wait_for_timeout(16)
        if slow: pg.wait_for_timeout(120)
    cur = lambda: pg.evaluate("document.querySelector('.tab[aria-current=page]').dataset.v")
    drag('form', 'routen'); mid = pg.evaluate("[document.querySelector('#tabs').classList.contains('drag'),document.querySelector('.tab.on').dataset.v]"); pg.mouse.up(); pg.wait_for_timeout(700)
    check(mid == [True, 'routen'] and cur() == 'routen' and pg.evaluate("Math.abs(document.querySelector('#lens').getBoundingClientRect().x-document.querySelector('.tab[data-v=routen]').getBoundingClientRect().x)") < 1, 'Linse lässt sich ziehen und rastet ein')
    bar = []
    for v in ('heute', 'form', 'trends', 'daten', 'routen'):
        pg.click(f'.tab[data-v={v}]'); pg.wait_for_timeout(1000)
        bar.append(pg.evaluate("()=>{const c=document.createElement('canvas').getContext('2d'),f=x=>{c.clearRect(0,0,1,1);c.fillStyle=x;c.fillRect(0,0,1,1);return [...c.getImageData(0,0,1,1).data]};const a=f(getComputedStyle(document.body).backgroundColor),l=document.querySelector('#lens').style;return [...document.querySelectorAll('meta[name=theme-color]')].every(m=>f(m.content).every((v,i)=>Math.abs(v-a[i])<2))&&a.some((v,i)=>i<3&&Math.abs(v-a[0])>8)&&l.getPropertyValue('--a')===l.getPropertyValue('--b')&&l.getPropertyValue('--a')+a}"))
    bar = [bool(x) for x in bar] if len(set(bar)) == 5 else bar
    check(bar == [True] * 5, f'Statusleiste hat in jeder Ansicht die oberste Verlaufsfarbe ({bar})')
    drag('routen', 'routen'); pg.mouse.up(); check(cur() == 'routen', 'kleine Bewegung wechselt nicht')
    # Trends: kompakt, Details auf Antippen
    pg.click('.tab[data-v=trends]'); pg.wait_for_timeout(300); n0 = pg.locator('.tdet').count(); pg.click('[data-tm=sleep]'); pg.wait_for_timeout(300)
    check(n0 == 0 and pg.locator('.tdet').count() == 1 and 'Nach Wochentag' in pg.inner_text('.tdet'), 'Trend öffnet Details')
    pg.click('[data-range="90"]'); check(pg.locator('[data-range="90"][aria-pressed=true]').count() == 1, 'Zeitraum im Detail umschaltbar')
    pg.click('[data-tm=sleep]'); check(pg.locator('.tdet').count() == 0, 'Trend schliesst wieder')

    # ---------- Auswertung, Speicher, Sicherung ----------
    D = lambda n: (NOW.date() - dt.timedelta(days=n)).isoformat(); Z = '+01:00'
    get = lambda pg, k: pg.evaluate(f"JSON.parse(localStorage.getItem('{k}'))")
    def boot(days=None, v=3, w=None):
        pg = new(); pg.goto(URL)
        if days is not None:
            pg.evaluate("d=>localStorage.setItem('fk-data',JSON.stringify(d))", {'days': days, 'sample': False, 'v': v, 'w': w or []}); pg.reload()
        pg.wait_for_timeout(300); return pg
    def shortcut(days, lines):
        pg = boot(days); pg.click('.tab[data-v=daten]')
        pg.set_input_files('#fShortcut', {'name': 'g.txt', 'mimeType': 'text/plain', 'buffer': '\n'.join(lines).encode()}); pg.wait_for_timeout(300)
        return get(pg, 'fk-data')['days']
    r = shortcut({D(5): {'rhr': 50}}, [f'Schlafanalyse;Kern;;{D(1)}T22:15:00{Z};{D(1)}T23:45:00{Z};W', f'Schlafanalyse;Tief;;{D(1)}T23:45:00{Z};{D(0)}T05:30:00{Z};W'])
    check(r[D(0)].get('sleep') == 7.25 and D(1) not in r, f'Schlaf vor Mitternacht zählt zur richtigen Nacht ({r.get(D(0))})')
    r = shortcut({D(3): {'steps': 12000, 'rhr': 50}}, [f'Schritte;2500;count;{D(3)}T18:00:00{Z};{D(3)}T18:30:00{Z};iPhone', f'Ruhepuls;60;bpm;{D(3)}T18:00:00{Z};{D(3)}T18:00:00{Z};G', f'Schritte;9000;count;{D(2)}T18:00:00{Z};{D(2)}T18:30:00{Z};iPhone'])
    check(r[D(3)] == {'steps': 12000, 'rhr': 50} and r[D(2)]['steps'] == 9000, f'angeschnittener Tag überschreibt nichts ({r[D(3)]})')
    r = shortcut({D(9): {'rhr': 50}}, [f'Training;;;{D(1)}T07:00:00{Z};{D(1)}T07:40:00{Z};Garmin', f'Training;;;{D(1)}T07:01:00{Z};{D(1)}T07:41:00{Z};Watch', f'Training;;;{D(1)}T18:00:00{Z};{D(1)}T18:30:00{Z};Watch'])
    check(r[D(1)]['wmin'] == 70, f'gleiches Training aus zwei Quellen nur einmal ({r[D(1)]["wmin"]} Min)')
    full = {'sleep': 7, 'rhr': 50, 'hrv': 50, 'wmin': 40}
    txt = mehr(boot({D(i): full for i in range(1, 8)}), '#ready'); check('Noch zu wenig Daten' in txt, 'eine Woche Daten: noch keine Empfehlung (zu wenig Vergleichswerte)')
    txt = mehr(boot({D(i): full for i in range(1, 15)}), '#ready'); check('Normal trainieren' in txt and 'Belastung' not in txt, 'zwei Wochen Daten: Empfehlung ohne Belastungsvergleich')
    txt = mehr(boot({D(i): full for i in range(1, 40)}), '#ready'); check('Normal trainieren' in txt and 'Belastung in deinem Schnitt' in txt, 'vier Wochen Daten: Empfehlung mit Belastung')
    check(pg.locator('.smp').count() == 0 and pg.locator('.smpn:not([hidden])').count() == 0, 'mit eigenen Daten kein Beispiel-Hinweis')
    txt = mehr(boot({D(i): full for i in range(10, 60)}), '#ready'); check('Daten nicht aktuell' in txt, 'veraltete Daten: keine Empfehlung')
    pg = boot({D(1): {**full, 'sleep': 6.995}}); check('7:00' in pg.inner_text('#stats'), 'Schlafdauer rundet auf 7:00 statt 6:60')
    pg = boot({D(1): full}, v=2); pg.click('.tab[data-v=daten]'); check(pg.is_visible('#fixNote'), 'Hinweis auf neuen Import bei alten Daten')
    pg.click('#loadSample'); pg.wait_for_timeout(200); check(not get(pg, 'fk-data')['sample'], 'Beispieldaten ersetzen eigene Daten nicht beim ersten Tipp')
    pg.click('#loadSample'); pg.wait_for_timeout(200); check(get(pg, 'fk-data')['sample'], 'zweiter Tipp lädt Beispieldaten')
    # Speicher voll
    pg = boot({D(1): full}); pg.click('.tab[data-v=routen]')
    pg.evaluate("()=>{for(const n of [50000,500,10])try{for(let i=0;;i++)localStorage.setItem('x'+n+'_'+i,'a'.repeat(n))}catch{}}")
    before = get(pg, 'fk-routes'); pg.set_input_files('#fGpx', [{'name': f'{i}.gpx', 'mimeType': 'text/xml', 'buffer': gpx(loop(6 + 3 * i)).encode()} for i in range(9)]); pg.wait_for_timeout(600)
    check('voll' in pg.inner_text('#rstatus') and get(pg, 'fk-routes') == before, 'voller Speicher wird beim Routenimport gemeldet')
    pg = boot({D(1): full}); pg.evaluate("localStorage.setItem('fk-routes','[]')"); pg.reload(); pg.wait_for_timeout(300)
    pg.evaluate("()=>{for(const n of [50000,500,10])try{for(let i=0;;i++)localStorage.setItem('x'+n+'_'+i,'a'.repeat(n))}catch{}}"); before = get(pg, 'fk-data')
    pg.click('.tab[data-v=daten]'); pg.set_input_files('#fExport', os.path.join(FX, 'Export.zip')); pg.wait_for_timeout(2500)
    check(get(pg, 'fk-routes') == [] and get(pg, 'fk-data')['days'] == before['days'] and 'voll' in pg.inner_text('#status'), f'voller Speicher wird beim Health-Import gemeldet ({pg.inner_text("#status")})')
    # Sicherung
    pg = boot({D(i): full for i in range(1, 40)}); pg.click('.tab[data-v=routen]'); pg.set_input_files('#fGpx', os.path.join(FX, 'komoot.gpx')); pg.wait_for_timeout(400)
    pg.click('.tab[data-v=daten]'); pg.evaluate("Object.defineProperty(navigator,'canShare',{value:undefined,configurable:true})")
    check(not pg.is_visible('#bkGo'), 'Wiederherstellen-Zeile ohne Datei unsichtbar')
    with pg.expect_download() as dl: pg.click('#bkSave')
    bk = os.path.join(OUT, 'sicherung.json'); dl.value.save_as(bk); pg.wait_for_timeout(200)
    saved = {k: get(pg, k) for k in ('fk-data', 'fk-cfg', 'fk-plan', 'fk-routes')}
    pg.click('#wipe'); pg.click('#wipe'); pg.wait_for_timeout(300)
    check(get(pg, 'fk-data')['days'] == {} and get(pg, 'fk-routes') == [] and 'loc' not in get(pg, 'fk-cfg') and pg.evaluate("localStorage.getItem('fk-wx')") is None, 'Löschen entfernt Messwerte, Routen, Ort und Wetter')
    pg.set_input_files('#fBackup', bk); pg.wait_for_timeout(300); check(get(pg, 'fk-data')['days'] == {}, 'Sicherung wird erst nach Bestätigung eingespielt')
    pg.click('#bkGo'); pg.wait_for_timeout(300)
    strip = lambda rs: [{k: v for k, v in x.items() if k not in ('id', 'file', 'mid')} for x in rs]
    check(get(pg, 'fk-data')['days'] == saved['fk-data']['days'] and get(pg, 'fk-plan') == saved['fk-plan'] and strip(get(pg, 'fk-routes')) == strip(saved['fk-routes']), 'Sicherung stellt Messwerte, Plan und Routen wieder her')
    evil = json.load(open(bk)); X1 = '"><img src=x onerror="window.pwn=1">'
    evil['data']['days'][X1] = {'steps': 1}; evil['data']['days'][D(1)] = {'steps': X1, 'rhr': 50}; evil['cfg'] = {'order': [X1, 'sleep', 'constructor'], 'loc': {'name': X1, 'lat': 47, 'lon': 8}}
    evil['routes'][0].update(id=X1, name=X1, dates=[X1]); evil['plan'].update(name=X1, hm=X1, done={X1: True}, swaps=[[X1, X1]])
    pg.set_input_files('#fBackup', {'name': 'x.json', 'mimeType': 'application/json', 'buffer': json.dumps(evil).encode()}); pg.wait_for_timeout(300); pg.click('#bkGo'); pg.wait_for_timeout(300)
    for v in ('heute', 'form', 'trends', 'routen', 'daten'): pg.click(f'.tab[data-v={v}]'); pg.wait_for_timeout(150)
    check(pg.evaluate("!window.pwn && !document.querySelector('img[src=x]')"), 'manipulierte Sicherung schleust keinen Code ein')
    pg.set_input_files('#fBackup', {'name': 'x.json', 'mimeType': 'application/json', 'buffer': b'{"a":1}'}); pg.wait_for_timeout(200); check('keine Formkurve-Sicherung' in pg.inner_text('#bkStatus'), 'fremde Datei wird abgelehnt')
    pg.click('.tab[data-v=trends]'); pg.wait_for_timeout(200); pg.locator('.trow').first.focus(); pg.keyboard.press('Enter'); check(pg.evaluate("document.activeElement.classList.contains('trow')"), 'Fokus bleibt beim Aufklappen')
    # Letztes Training, Bewertung, Woche (Donnerstag, 10.12.2026)
    ms = lambda n, h, m=0: int((NOW - dt.timedelta(days=n)).replace(hour=h, minute=m, tzinfo=dt.timezone(dt.timedelta(hours=1))).timestamp() * 1000)
    runs = [{'t': ms(7 * i + 1, 18), 'min': 50, 'type': 'Laufen', 'km': 9, 'hr': 150} for i in range(1, 7)]
    pg = boot({D(i): full for i in range(0, 60)}, w=runs + [{'t': ms(1, 18), 'min': 47, 'type': 'Laufen', 'km': 9, 'hr': 148}]); t = mehr(pg, '#lastw')
    check('Starkes Training' in t and 'gestern' in t and '5:13 /km · üblich 5:33' in t and '148 bpm · üblich 150' in t, 'letztes Training bewertet')
    pg = boot({D(i): full for i in range(0, 60)}, w=runs + [{'t': ms(1, 18), 'min': 51, 'type': 'Laufen', 'km': 9, 'hr': 160}]); check('Anstrengender als üblich' in mehr(pg, '#lastw'), 'höherer Puls wird erkannt')
    pg = boot({D(9): full}, w=[{'t': ms(3, 20, 30), 'min': 88, 'type': 'Cardio'}]); check('MRL-Training' in mehr(pg, '#lastw') and 'mindestens drei ähnliche' in mehr(pg, '#lastw') and pg.locator('.week .mrl').count() == 1, 'MRL-Training am Montagabend erkannt')
    def onday(day, w=[]):
        pg = boot({D(1): full}, w=w); pg.clock.set_fixed_time(dt.datetime(2026, 12, day, 10, tzinfo=dt.timezone(dt.timedelta(hours=1)))); pg.reload(); pg.wait_for_timeout(300); return mehr(pg, '#week')
    check('Zeit für dein Training' in onday(11), 'Freitag: Aufforderung'); check('Wochenendtraining' in onday(12), 'Samstag: Aufforderung'); check('letzte Gelegenheit' in onday(13), 'Sonntag: Aufforderung')
    check('erledigt' in onday(12, [{'t': ms(-1, 17), 'min': 40, 'type': 'Laufen'}]), 'nach Training am Freitag keine Aufforderung mehr')
    # Ski- und Velofahrten, die als Lauf gespeichert sind; doppelte Zeiten; Datumsfeld
    line = [[47.1 + i * .001, 9.5] for i in range(30)]
    rt = lambda i, n, km, hm, h, name: {'id': f'q{i}', 'name': name, 'sport': 'run', 'km': km, 'hm': hm, 'pts': line, 'ele': [], 'start': line[0], 'mid': line[15], 'end': line[-1], 'dates': [(NOW - dt.timedelta(days=n)).isoformat() + 'Z'], 'hrs': [h]}
    pg = boot({D(i): full for i in range(0, 30)}); pg.evaluate("([r,t])=>{localStorage.setItem('fk-routes',JSON.stringify(r));const p=JSON.parse(localStorage.getItem('fk-plan'));p.tests=[t,t];localStorage.setItem('fk-plan',JSON.stringify(p))}", [[rt(1, 2, 42, 5200, 4, 'Laufen 42.0 km'), rt(2, 4, 30, 200, 1.2, 'Runde'), rt(3, 6, 9, 80, .9, 'Lauf'), {**rt(4, 3, 35, 300, 1.5, 'Velo 35.0 km'), 'sport': 'bike', 'guess': True, 'ele': [1800, 2400]}], {'date': D(8), 'sec': 3000, 'km': 9.18}]); pg.reload(); pg.wait_for_timeout(300)
    rs = {r['id']: r for r in get(pg, 'fk-routes')}; check([rs[k]['sport'] for k in ('q1', 'q2', 'q3', 'q4')] == ['ski', 'bike', 'run', 'ski'] and rs['q1']['name'].startswith('Ski '), 'Ski- und Velofahrt nicht mehr als Lauf geführt')
    pg.click('.tab[data-v=form]'); pg.wait_for_timeout(300); big = pg.locator('#fcards .card').nth(1).locator('.big').inner_text(); check(big.startswith('50:00'), f'Schätzung ohne Skifahrt ({big[:5]})')
    pg.click('#v-form details summary'); check(pg.locator('.tests li').count() == 1, 'doppelte Zeit bereinigt')
    bxs = [pg.locator(f'#tform input[name={n}]').bounding_box() for n in ('t', 'km', 'd')]; cd = pg.locator('#fcards .card').nth(1).bounding_box(); check(len({b['height'] for b in bxs}) == 1 and bxs[2]['x'] + bxs[2]['width'] <= cd['x'] + cd['width'] - 15, 'Felder gleich hoch und innerhalb der Karte')
    bs = [pg.locator(f'#pcfg input[name={n}]').bounding_box() for n in ('goal', 'race', 'km')]; check(len({b['height'] for b in bs}) == 1 and len({round(b['x'] + b['width']) for b in bs}) == 1 and "date-and-time-value{text-align:right" in open(os.path.join(ROOT, 'index.html')).read(), 'Zieldatum wie die anderen Zeilen ausgerichtet')
    pg.click('[data-tdel]'); check(pg.locator('.tests li').count() == 0 and get(pg, 'fk-plan')['tests'] == [], 'eingetragene Zeit löschbar')
    # Skifahren separat
    sk = lambda n, hm: {'t': ms(n, 10), 'min': 240, 'type': 'Ski', 'km': 40, 'hm': hm}
    pg = boot({**{D(i): {**full, 'wmin': 0} for i in range(0, 60)}, D(1): {**full, 'wmin': 280}}, w=[sk(1, 5000), sk(2, 4000), {'t': ms(1, 18), 'min': 40, 'type': 'Laufen', 'km': 7}])
    t = mehr(pg, '#lastw'); check('Laufen' in t, 'neuestes Training zuerst'); check(pg.locator('.week .ski').count() == 2 and '280' in mehr(pg, '#week') and '520 Min' in mehr(pg, '#week'), 'Skitage zählen in der Woche')
    pg.click('.tab[data-v=form]'); pg.wait_for_timeout(300); t = pg.inner_text('#ski'); check('2 Skitage' in t and "9’000" in t.replace("'", '’') and '8:00 h' in t and pg.locator('#kp path').count() == 2, 'Skikarte mit Saisonwerten')
    pg.locator('#wp').focus(); pg.keyboard.press('ArrowLeft'); check(': 520 Min' in pg.inner_text('#wp-t') and 'Ski 480' in pg.inner_text('#wp-t'), 'Trainingswoche mit Skiminuten')
    check('erledigt' in onday(12, [sk(-1, 3000)]), 'nach Skitag keine Trainingsaufforderung')
    pg = boot({D(1): full}, w=[sk(0, 3000)]); check('Skifahren' in mehr(pg, '#lastw') and 'Höhenmeter' in mehr(pg, '#lastw'), 'Skitag als letztes Training')
    # Garmin direkt: verschlüsselte Datei
    import subprocess
    pg = boot({**{D(i): {'hrv': 90, 'steps': 1} for i in range(100, 120)}, D(3): {'steps': 12000, 'rhr': 55}}); pg.click('.tab[data-v=daten]'); check(not pg.is_visible('#gSync'), 'Abgleich erst nach der Einrichtung sichtbar'); pg.click('#gCode'); pg.wait_for_timeout(200); code = pg.input_value('#gCodeBox'); check(code.startswith('FK1.'), 'Einrichtungscode erstellt')
    g = {'t': ms(0, 9), 'days': {D(i): {'steps': 9500, 'kcal': 0, 'rhr': 49, 'hrv': 45 + i % 3, 'bb': 90, 'score': 81, 'sleep': 7.4, 'stress': '<b>'} for i in range(0, 20)}, 'acts': [{'id': 5, 't': ms(1, 18), 'type': 'trail_running', 'min': 42, 'km': 8.1, 'hr': 151}, {'t': 'x', 'min': 5, 'type': X1}]}
    enc = subprocess.run(['node', '--input-type=module', '-e', "import {readCode,seal} from '%s/sync/abgleich.mjs';console.log(JSON.stringify(await seal(readCode(process.argv[1]).k,JSON.parse(process.argv[2]))))" % ROOT, code, json.dumps(g)], capture_output=True, text=True).stdout
    G = {'body': enc, 'status': 200}; pg.route('**/raw.githubusercontent.com/**', lambda r: r.fulfill(status=G['status'], body=G['body'], content_type='text/plain', headers=CORS))
    pg.click('#gSync'); pg.wait_for_timeout(500); d = get(pg, 'fk-data'); x = d['gd'][D(0)]
    check('aktuell' in pg.inner_text('#gStatus') and x.get('bb') == 90 and x.get('steps') == 9500 and 'stress' not in x and 'kcal' not in x, f'Garmin-Daten entschlüsselt und geprüft ({x})')
    check(d['days'][D(3)] == {'steps': 12000, 'rhr': 55} and len(d['gw']) == 1 and d['gw'][0]['type'] == 'Laufen' and d['w'] == [], 'Garmin getrennt von Apple gespeichert')
    pg.click('.tab[data-v=heute]'); pg.wait_for_timeout(300); st = pg.inner_text('#stats'); check('8.1 km' in mehr(pg, '#lastw') and 'Body Battery' not in st and '45\nms' in st.replace('ms', '\nms').replace('\n\n', '\n'), 'Garmin-Training und HRV, aber keine reinen Garmin-Werte auf «Heute»')
    pg.click('.tab[data-v=daten]'); pg.set_input_files('#fShortcut', {'name': 'g.txt', 'mimeType': 'text/plain', 'buffer': f'Herzfrequenzvariabilität;62;ms;{D(0)}T03:00:00{Z};{D(0)}T03:01:00{Z};Watch\nSchritte;7000;count;{D(0)}T08:00:00{Z};{D(0)}T09:00:00{Z};Watch'.encode()}); pg.wait_for_timeout(300)
    def stat(pg, name): pg.click('.tab[data-v=heute]'); pg.wait_for_timeout(200); return next(x.inner_text().replace('\n', ' ') for x in pg.locator('.stat').all() if x.inner_text().startswith(name))
    check('62' in stat(pg, 'HRV') and "7" in stat(pg, 'Schritte') and '9' not in stat(pg, 'Schritte'), 'Apple-Werte haben Vorrang')
    pg.evaluate("localStorage.setItem('fk-data',JSON.stringify({...JSON.parse(localStorage.getItem('fk-data')),g:1}))"); pg.reload(); pg.wait_for_timeout(300); pg.click('.tab[data-v=daten]'); pg.click('#gSync'); pg.wait_for_timeout(400); check('62' in stat(pg, 'HRV') and '9' not in stat(pg, 'Schritte'), 'nächster Garmin-Abgleich lässt Apple-Werte stehen'); d = get(pg, 'fk-data')
    # Bestehende, gemischte Daten werden getrennt
    old = {**{D(i): {'hrv': 60, 'rhr': 50} for i in range(8, 40)}, **{D(i): {'hrv': 40, 'rhr': 50, 'steps': 5, 'kcal': 0, 'wmin': 300, 'g': 1} for i in range(0, 8)}}
    pg2 = boot(old, v=3, w=[{'t': ms(2, 18), 'min': 45, 'type': 'Laufen', 'km': 8, 'g': 1}]); d2 = get(pg2, 'fk-data'); check(d2['v'] == 5 and 'hrv' not in json.dumps(d2['days'].get(D(0), {})) and d2['gd'][D(0)]['hrv'] == 40 and len(d2['gw']) == 1, 'gemischte Altdaten nach Quelle getrennt')
    check('keine Daten' in stat(pg2, 'HRV') and 'unter deinem Normalbereich' not in mehr(pg2, '#ready'), 'HRV nie gemischt, auch nicht bei Altdaten')
    pg2.click('.tab[data-v=daten]'); check(pg2.locator('[data-m=bb].sw:checked').count() == 0, 'reine Garmin-Werte standardmässig ausgeschaltet')
    # Reihenfolge Kurzbefehl, Garmin, Export: am Schluss gelten die Apple-Angaben
    tt = today - dt.timedelta(days=5)
    pg3 = boot({D(9): {'rhr': 50}}); pg3.evaluate("g=>{const d=JSON.parse(localStorage.getItem('fk-data'));d.v=5;d.gd={};d.gw=g;localStorage.setItem('fk-data',JSON.stringify(d))}", [{'t': ms(5, 7), 'min': 300, 'type': 'Laufen', 'km': 9.5, 'hr': 171}]); pg3.reload(); pg3.wait_for_timeout(300); pg3.click('.tab[data-v=daten]')
    pg3.set_input_files('#fShortcut', {'name': 'g.txt', 'mimeType': 'text/plain', 'buffer': f'Training;;;{D(5)}T07:00:00{Z};{D(5)}T07:40:00{Z};Watch'.encode()}); pg3.wait_for_timeout(300); pg3.set_input_files('#fExport', os.path.join(FX, 'Export.zip')); pg3.wait_for_timeout(2500)
    w5 = [w for w in get(pg3, 'fk-data')['w'] if abs(w['t'] - ms(5, 7)) < 1000]; check(len(w5) == 1 and w5[0]['type'] == 'Laufen' and w5[0]['km'] == 6 and w5[0]['hr'] == 148 and get(pg3, 'fk-data')['days'][D(5)]['wmin'] == 40, f'Apple-Training gewinnt ({w5})')
    # Sportarten aus dem Kurzbefehl, Training aus anderer Zeitzone
    pg3.set_input_files('#fShortcut', {'name': 'g.txt', 'mimeType': 'text/plain', 'buffer': f'Training;Abfahrtsski;;{D(1)}T10:00:00{Z};{D(1)}T13:00:00{Z};Watch\nTraining;Laufen;;{D(3)}T20:00:00-05:00;{D(3)}T21:00:00-05:00;Watch'.encode()}); pg3.wait_for_timeout(300); d3 = get(pg3, 'fk-data')
    check(any(w['type'] == 'Ski' for w in d3['w']) and 'wmin' not in d3['days'].get(D(3), {}) and d3['days'][D(2)]['wmin'] == 60, 'Abfahrtsski erkannt, Training aus anderer Zeitzone nur an einem Tag')
    check(pg3.evaluate("async()=>{document.querySelector('.tab[data-v=heute]').click();await new Promise(r=>setTimeout(r,200));const r=await (await caches.open('formkurve-stand')).match('./letztes-training');return r&&r.text()}") == D(1), 'Service Worker kennt das Datum des letzten Trainings')
    G['body'] = enc.replace('"ct":"', '"ct":"AAAA'); pg.click('.tab[data-v=daten]'); pg.click('#gSync'); pg.wait_for_timeout(300); check('passen nicht zu diesem Gerät' in pg.inner_text('#gStatus') and get(pg, 'fk-data')['gd'] == d['gd'], 'fremde oder beschädigte Datei wird abgelehnt')
    G['status'] = 404; n_err = len(errs); pg.click('#gSync'); pg.wait_for_timeout(300); check('Noch keine Garmin-Daten' in pg.inner_text('#gStatus'), 'fehlende Datei verständlich erklärt'); del errs[n_err:]
    check('sync' not in json.dumps(list(json.load(open(bk)).keys())), 'Schlüssel steckt nicht in der Sicherung')
    # Service Worker: fremder Cache bleibt, Serverfehler ersetzt die App nicht
    class H2(H):
        bad = False
        def end_headers(s): s.send_header('Cache-Control', 'no-store'); super().end_headers()
        def do_GET(s):
            if H2.bad: s.send_response(503); s.end_headers(); s.wfile.write(b'Wartung'); return
            super().do_GET()
    s2 = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H2, directory=ROOT)); threading.Thread(target=s2.serve_forever, daemon=True).start()
    V = f'http://127.0.0.1:{s2.server_address[1]}/'; c = b.new_context(); pg = c.new_page(); pg.goto(V + 'README.md')
    pg.evaluate("Promise.all(['jassrunde-9','formkurve-v4'].map(n=>caches.open(n)))"); pg.evaluate("navigator.serviceWorker.register('/sw.js').then(()=>navigator.serviceWorker.ready)"); pg.wait_for_timeout(2500)
    ks = pg.evaluate('caches.keys()'); check('jassrunde-9' in ks and 'formkurve-v4' not in ks, f'Service Worker löscht nur eigene alte Caches ({ks})')
    check('formkurve-stand' in pg.evaluate("caches.open('formkurve-stand').then(()=>navigator.serviceWorker.getRegistration()).then(r=>r.update()).then(()=>caches.keys())"), 'Trainingsdatum bleibt bei Updates erhalten')
    H2.bad = True; pg.goto(V); check('Formkurve' == pg.title(), 'App startet trotz Serverfehler aus dem Cache'); s2.shutdown(); s2.server_close()
    pg.goto(V); check('Formkurve' == pg.title(), 'App startet offline')
    check(not errs, f'keine JavaScript- oder CSP-Fehler {errs}')
srv.shutdown()
print(f'\n{len(fails)} Fehler' if fails else '\nAlle Tests bestanden. Screenshots in tests/out/')
sys.exit(1 if fails else 0)
