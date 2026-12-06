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
C = (47.7006, 8.5904)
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

today = dt.datetime.now().replace(hour=7, minute=0, second=0, microsecond=0)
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
    X.append(f'<Workout workoutActivityType="HKWorkoutActivityType{typ}" duration="40" durationUnit="min" sourceName="Apple Watch" startDate="{d:%Y-%m-%d %H:%M:%S} +0100" endDate="{d:%Y-%m-%d %H:%M:%S} +0100">\n<WorkoutRoute sourceName="Apple Watch">\n<FileReference path="/workout-routes/{fn}"/>\n</WorkoutRoute>\n</Workout>')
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
    base = dt.datetime.now().replace(minute=0, second=0, microsecond=0, hour=0)
    times = [(base + dt.timedelta(hours=i)).strftime('%Y-%m-%dT%H:%M') for i in range(48)]
    nowh = dt.datetime.now().hour
    pp = [75 if nowh <= i % 24 <= nowh + 2 else 10 for i in range(48)]
    return json.dumps({'current': {'temperature_2m': 3.4, 'apparent_temperature': 0.8, 'weather_code': 61, 'wind_speed_10m': 14, 'wind_gusts_10m': 30, 'is_day': 1},
        'hourly': {'time': times, 'temperature_2m': [4 + 4 * math.sin((i % 24 - 8) / 24 * math.pi) for i in range(48)], 'apparent_temperature': [2] * 48,
                   'precipitation_probability': pp, 'weather_code': [61 if p > 50 else 2 for p in pp], 'wind_gusts_10m': [25] * 48, 'is_day': [1 if 8 <= i % 24 <= 16 else 0 for i in range(48)]},
        'daily': {'temperature_2m_max': [8, 9], 'temperature_2m_min': [1, 2], 'precipitation_sum': [3, 0], 'precipitation_probability_max': [75, 20],
                  'sunrise': [base.strftime('%Y-%m-%dT07:55')] * 2, 'sunset': [base.strftime('%Y-%m-%dT23:30')] * 2}})
WX = {'calls': []}

# ---------- Server und Netz ----------
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(H, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
URL = f'http://127.0.0.1:{srv.server_address[1]}/'
def net(r):
    u = r.request.url
    if '//api.open-meteo.com' in u:
        WX['calls'].append(u); return r.fulfill(status=200, content_type='application/json', body=wx_json(), headers={'Access-Control-Allow-Origin': '*'})
    if 'geocoding-api.open-meteo.com' in u:
        return r.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'},
                         body=json.dumps({'results': [{'name': 'Schaffhausen', 'latitude': 47.6973, 'longitude': 8.6349, 'admin1': 'Schaffhausen', 'country_code': 'CH'}]}))
    if 'fflate' in u: return r.fulfill(path=os.path.join(NM, 'fflate/umd/index.js'), content_type='application/javascript')
    if u.endswith('leaflet.min.js'): return r.fulfill(path=os.path.join(NM, 'leaflet/dist/leaflet.js'), content_type='application/javascript')
    if u.endswith('leaflet.min.css'): return r.fulfill(path=os.path.join(NM, 'leaflet/dist/leaflet.css'), content_type='text/css')
    if 'geo.admin.ch' in u or 'openstreetmap' in u:
        tile = os.path.join(FX, 'tile.png')
        return r.fulfill(path=tile, content_type='image/png') if os.path.exists(tile) else r.abort()
    r.continue_()

LAYOUT = """()=>{const v=e=>e.offsetParent!==null;const t=[...document.querySelectorAll('.tab')].map(e=>e.getBoundingClientRect());const n=document.querySelector('.tabs').getBoundingClientRect();
const cs=t.map(x=>x.x+x.width/2);const gaps=cs.slice(1).map((c,i)=>c-cs[i]);
return {gaps, mid:(cs[0]+cs[cs.length-1])/2-(n.x+n.width/2), fit:[...document.querySelectorAll('.tab')].every(e=>e.scrollWidth<=e.clientWidth),
ow:document.documentElement.scrollWidth, minh:Math.min(...[...document.querySelectorAll('.tab,.seg button,#altRoute,.row,.rrow')].filter(v).map(e=>e.getBoundingClientRect().height))}}"""

with sync_playwright() as p:
    b = p.chromium.launch(); errs = []
    for w in (320, 390, 430):
        pg = b.new_page(viewport={'width': w, 'height': 844}); pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('**/*', net)
        pg.goto(URL); pg.evaluate('localStorage.clear()'); pg.reload(); pg.wait_for_timeout(800)
        for v in ('heute', 'plan', 'trends', 'routen', 'daten'):
            pg.click(f'.tab[data-v={v}]'); pg.wait_for_timeout(700)
            L = pg.evaluate(LAYOUT)
            check(max(L['gaps']) - min(L['gaps']) <= 1 and abs(L['mid']) <= 1, f'{w}px {v}: Tabs gleich verteilt und zentriert {L["gaps"]}')
            check(L['fit'], f'{w}px {v}: keine Tab-Beschriftung umbrochen')
            check(L['ow'] <= w, f'{w}px {v}: keine Überbreite ({L["ow"]})')
            check(L['minh'] >= 44, f'{w}px {v}: Trefferflächen >= 44 px ({L["minh"]})')
        pg.close()

    pg = b.new_page(viewport={'width': 390, 'height': 844}); pg.on('pageerror', lambda e: errs.append(str(e))); pg.route('**/*', net)
    pg.goto(URL); pg.evaluate('localStorage.clear()'); pg.reload(); pg.wait_for_timeout(800)
    pg.screenshot(path=os.path.join(OUT, '1-heute-beispiel.png'), full_page=True)
    pg.click('.tab[data-v=routen]'); pg.wait_for_timeout(400)
    pg.set_input_files('#fGpx', [os.path.join(FX, 'komoot.gpx'), os.path.join(FX, 'kaputt.gpx')]); pg.wait_for_timeout(600)
    check('1 Route importiert' in pg.inner_text('#rstatus') and 'ohne GPS-Track' in pg.inner_text('#rstatus'), 'GPX-Import meldet 1 Route und 1 fehlerhafte Datei')
    pg.click('.tab[data-v=daten]'); pg.wait_for_timeout(300)
    pg.set_input_files('#fExport', os.path.join(FX, 'Export.zip')); pg.wait_for_timeout(3000)
    st = pg.inner_text('#status'); check('60 Tage' in st and '3 neue Routen' in st, f'Health-Export: {st}')
    d = pg.evaluate("JSON.parse(localStorage.getItem('fk-data'))"); k = sorted(d['days'])[-1]; day = d['days'][k]
    check(day.get('steps') == 9000, f'Schritte nicht doppelt gezählt ({day.get("steps")})')
    check(day.get('sleep') == 7.5, f'Schlaf ohne «Im Bett» ({day.get("sleep")} h)')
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
    pg.click('.tab[data-v=heute]'); pg.wait_for_timeout(900)
    check(pg.locator('#route .rname').count() == 1 or 'keine Route' in pg.inner_text('#route'), 'Tagesroute oder Ruhetag-Hinweis angezeigt')
    pg.screenshot(path=os.path.join(OUT, '3-heute-import.png'), full_page=True)
    # Wetter
    pg.wait_for_timeout(500)
    wx = pg.inner_text('#wx')
    check('3°' in wx and 'Leichter Regen' in wx, 'Wetterkarte zeigt aktuelle Temperatur und Wetterlage')
    check('Bestes Zeitfenster' in wx, 'bestes Trainingsfenster berechnet')
    check('Regen in den nächsten Stunden' in wx, 'Regenhinweis bei hoher Regenwahrscheinlichkeit')
    check(any('meteoswiss_icon_seamless' in c for c in WX['calls']), 'MeteoSchweiz-Modell angefragt')
    pg.click('.tab[data-v=daten]'); pg.wait_for_timeout(300)
    pg.fill('#wxQ', 'Schaff'); pg.wait_for_timeout(900); pg.click('[data-geo="0"]'); pg.wait_for_timeout(300)
    loc = pg.evaluate("JSON.parse(localStorage.getItem('fk-cfg')).loc")
    check(loc and loc['name'] == 'Schaffhausen', f'Ortssuche setzt Wetter-Ort ({loc})')
    pg.click('.tab[data-v=heute]'); pg.wait_for_timeout(900)
    check('Schaffhausen' in pg.inner_text('#wx'), 'Wetterkarte nutzt neuen Ort')
    pg.screenshot(path=os.path.join(OUT, '4-heute-wetter.png'), full_page=True)
    # Trainingsplan
    pl = pg.evaluate("JSON.parse(localStorage.getItem('fk-plan'))")
    check(pl and pl['km'] == 9.18 and pl['goal'] == 2400, 'Plan mit Ziel 40:00 auf 9,18 km angelegt')
    pg.click('.tab[data-v=plan]'); pg.wait_for_timeout(400)
    nweeks = pg.locator('.wkh').count(); check(12 <= nweeks <= 20, f'Plan hat {nweeks} Wochen')
    check('Rennen' in pg.evaluate("[...document.querySelectorAll('.wkh')].pop().click(), document.querySelector('#pweeks').innerText"), 'Rennen in der letzten Woche')
    before = pg.inner_text('#pgoal')
    pg.fill('#tform input[name=t]', '44:30'); pg.click('#tform .primary'); pg.wait_for_timeout(300)
    after = pg.inner_text('#pgoal')
    check("Formtest vom" in after and before != after, 'Formtest aktualisiert Rennpace und Prognose')
    pg.screenshot(path=os.path.join(OUT, '5-plan.png'), full_page=True)
    # Tausch bei schlechter Erholung: Heute-Einheit erzwingen
    pg.evaluate("""()=>{const p=JSON.parse(localStorage.getItem('fk-plan'));const d=new Date();const k=d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0');
      const dow=d.getDay();p.start=(()=>{const x=new Date(d);x.setDate(x.getDate()-(x.getDay()+6)%7);return x.getFullYear()+'-'+String(x.getMonth()+1).padStart(2,'0')+'-'+String(x.getDate()).padStart(2,'0')})();
      p.days=[dow,(dow+2)%7];localStorage.setItem('fk-plan',JSON.stringify(p));}""")
    pg.reload(); pg.wait_for_timeout(800)
    pt = pg.inner_text('#planToday'); check('Heute im Plan' in pt, f'Heute-Karte zeigt Plan-Einheit')
    pg.click('#planToday [data-done]'); pg.wait_for_timeout(300)
    check('Erledigt' in pg.inner_text('#planToday'), 'Einheit als erledigt markierbar')
    check(not errs, f'keine JavaScript-Fehler {errs}')
srv.shutdown()
print(f'\n{len(fails)} Fehler' if fails else '\nAlle Tests bestanden. Screenshots in tests/out/')
sys.exit(1 if fails else 0)
