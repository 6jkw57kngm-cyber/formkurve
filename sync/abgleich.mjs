// Formkurve: holt die eigenen Garmin-Daten (offizielle Garmin Connect Personal API), verschlüsselt sie
// und schickt am Wochenende eine Push-Mitteilung. Läuft in GitHub Actions, ohne zusätzliche Pakete.
//
// Geheimnisse (GitHub › Settings › Secrets › Actions):
//   FORMKURVE_CODE   Code aus der App (Schlüssel für die Verschlüsselung, Adresse für Mitteilungen)
//   GARMIN_API_KEY   persönlicher Garmin-Schlüssel
// Das Protokoll ist öffentlich: hier nie Werte, Schlüssel oder Antworten ausgeben.
import fs from 'node:fs';
import {webcrypto as wc} from 'node:crypto';
import {pathToFileURL} from 'node:url';

const BASE = process.env.GARMIN_BASE || 'https://personal.connectapi.garmin.com';
const TZ = 'Europe/Zurich';
const b64 = b => Buffer.from(b).toString('base64url'), un64 = s => Buffer.from(s, 'base64url');
const add = (d, n) => new Date(Date.parse(d + 'T12:00Z') + n * 864e5).toISOString().slice(0, 10);
export const localDay = (t = Date.now()) => new Intl.DateTimeFormat('sv-SE', {timeZone:TZ}).format(t);
const wait = ms => new Promise(r => setTimeout(r, ms));
const num = (v, lo, hi, dec = 0) => typeof v === 'number' && v >= lo && v <= hi ? +v.toFixed(dec) : undefined;
const list = (j, ...ks) => Array.isArray(j) ? j : ks.concat('data').map(k => j?.[k]).find(Array.isArray) || [];

export function readCode(s) {
  const m = /^FK1\.([\w-]+)$/.exec((s || '').trim()); if (!m) throw new Error('FORMKURVE_CODE ist ungültig. Bitte in der App neu kopieren.');
  const c = JSON.parse(un64(m[1])); if (un64(c.k || '').length !== 32) throw new Error('FORMKURVE_CODE ist unvollständig.');
  return c;
}
const aes = (k, use) => wc.subtle.importKey('raw', un64(k), 'AES-GCM', false, [use]);
export async function seal(k, obj) {
  const iv = wc.getRandomValues(new Uint8Array(12));
  return {v:1, iv:b64(iv), ct:b64(await wc.subtle.encrypt({name:'AES-GCM', iv}, await aes(k, 'encrypt'), Buffer.from(JSON.stringify(obj))))};
}
export async function open(k, f) {
  return JSON.parse(Buffer.from(await wc.subtle.decrypt({name:'AES-GCM', iv:un64(f.iv)}, await aes(k, 'decrypt'), un64(f.ct))));
}

/* ---------- Garmin ---------- */
async function token(key) {
  const r = await fetch(BASE + '/personalapitoken-service/personal-api/personal-api-key/token', {method:'POST', headers:{Authorization:'ApiKey ' + key}});
  if (r.status === 401 || r.status === 403) throw new Error('Garmin lehnt den Schlüssel ab. Vermutlich ist er abgelaufen: in Garmin Connect neu erstellen und GARMIN_API_KEY ersetzen.');
  if (!r.ok) throw new Error(`Garmin-Anmeldung nicht möglich (HTTP ${r.status}).`);
  const t = (await r.text()).trim();   // reiner Text, kein JSON; zur Sicherheit beides
  return t.startsWith('{') ? JSON.parse(t).access_token : t.replace(/^"|"$/g, '');
}
function client(tok) {
  return async (path, optional) => {
    for (let n = 0; ; n++) {
      const r = await fetch(BASE + path, {headers:{Authorization:'Bearer ' + tok, Accept:'application/json'}});
      if (r.ok) { const t = await r.text(); await wait(process.env.GARMIN_BASE ? 0 : 400); return t ? JSON.parse(t) : null; }
      if ((r.status === 429 || r.status >= 500) && n < 3) { await wait(process.env.GARMIN_BASE ? 1 : 15000 * 2 ** n); continue; }
      if (optional || r.status === 404) return null;
      throw new Error(`Garmin antwortet mit HTTP ${r.status} (${path.split('/')[1]}).`);
    }
  };
}
const windows = (a, b, n) => { const o = []; for (let c = a; c <= b; c = add(c, n)) { const e = add(c, n - 1); o.push([c, e > b ? b : e]); } return o; };
export async function pull(key, from, to) {
  const get = client(await token(key)), days = {}, acts = [];
  const put = (d, x) => { if (!/^\d{4}-\d\d-\d\d$/.test(d || '')) return; const o = days[d] ||= {}; for (const k in x) if (x[k] !== undefined) o[k] = x[k]; };
  for (const [a, b] of windows(from, to, 90)) for (const s of list(await get(`/usersummary-service/v2/dailysummaries?startDate=${a}&endDate=${b}`)))
    put(s.calendarDate, {steps:num(s.movement?.steps?.value, 0, 2e5), rhr:num(s.heartRate?.restingValue, 20, 150), kcal:num(s.calories?.burnedActive, 0, 2e4),
      stress:num(s.stress?.avgLevel, 0, 100), bb:num(s.bodyBattery?.maxValue, 1, 100)});
  for (const [a, b] of windows(from, to, 28)) {
    for (const s of list(await get(`/sleep-service/sleep/dailySleepSummariesByDate?startDate=${a}&endDate=${b}`, true)))
      if (s.sleepTimeSeconds > 0) put(s.calendarDate, {sleep:num(s.sleepTimeSeconds / 3600, .1, 24, 2), score:num(s.sleepScores?.overall?.value, 1, 100)});
    for (const s of list(await get(`/hrv-service/hrv/daily/${a}/${b}`, true), 'hrvSummaries')) put(s.calendarDate, {hrv:num(s.lastNightAvg, 1, 400)});
    for (const s of list(await get(`/metrics-service/metrics/maxmet/daily/${a}/${b}`, true))) { const g = s.generic || s.cycling; if (g) put(g.calendarDate, {vo2:num(g.vo2MaxPreciseValue ?? g.vo2MaxValue, 10, 100, 1)}); }
  }
  for (let start = 0; start < 2000; start += 100) {
    const p = list(await get(`/activitylist-service/activities/search/activities?start=${start}&limit=100&startDate=${from}&endDate=${to}`), 'activities');
    for (const a of p) {
      const t = Date.parse(String(a.startTimeGMT || '').replace(' ', 'T').replace(/\.\d+$/, '') + 'Z'); if (!t || a.parentId) continue;
      const w = {id:a.activityId, t, type:String(a.activityType?.typeKey || 'other').slice(0, 40), min:num((a.movingDuration > 60 && /run|cycl|bik|walk|hik/.test(a.activityType?.typeKey || '') ? a.movingDuration : a.duration) / 60, 1, 1440, 1),
        km:num(a.distance / 1000, .05, 2000, 2), hm:num(a.elevationGain, 0, 2e4), hr:num(a.averageHR, 40, 230), mx:num(a.maxHR, 40, 240), kcal:num(a.calories, 0, 2e4)};
      if (w.min) acts.push(JSON.parse(JSON.stringify(w)));
    }
    if (p.length < 100) break;
  }
  return {days, acts};
}
export async function sync(code, key, file, today = localDay()) {
  let old = null; try { old = await open(code.k, JSON.parse(fs.readFileSync(file, 'utf8'))); } catch {}   // fehlt oder neuer Schlüssel: alles neu holen
  const cut = add(today, -365), from = old?.to ? add(old.to < today ? old.to : today, -10) : cut;
  const n = await pull(key, from < cut ? cut : from, today), lo = Date.parse(from + 'T00:00Z') - 12 * 36e5;
  const days = {...old?.days, ...n.days}; for (const d in days) if (d < cut) delete days[d];
  const acts = [...(old?.acts || []).filter(a => a.t < lo && a.t > Date.parse(cut)), ...n.acts], seen = new Set();
  const out = {t:Date.now(), to:today, days, acts:acts.filter(a => !seen.has(a.id) && seen.add(a.id)).sort((a, b) => a.t - b.t)};
  fs.writeFileSync(file, JSON.stringify(await seal(code.k, out)));
  return out;
}

/* ---------- Mitteilung ---------- */
const at = (t, o) => new Intl.DateTimeFormat('en-GB', {timeZone:TZ, ...o}).format(t);
const isMrl = a => at(a.t, {weekday:'short'}) === 'Mon' && +at(a.t, {hour:'2-digit', hour12:false}) >= 19;
/* Nur erinnern, wenn seit Freitag noch kein eigenes Training erfasst ist. Ohne Garmin-Daten immer. */
export function shouldRemind(g, now = Date.now()) {
  const wd = at(now, {weekday:'short'}), back = {Fri:0, Sat:1, Sun:2}[wd]; if (back === undefined) return false;
  const since = add(localDay(now), -back);
  return !(g?.acts || []).some(a => localDay(a.t) >= since && a.min >= 15 && !/walk/.test(a.type) && !isMrl(a));
}
export async function push(p) {
  if (!/^https:\/\//.test(p?.e || '') && !process.env.GARMIN_BASE) throw new Error('Adresse für Mitteilungen fehlt.');
  const key = await wc.subtle.importKey('jwk', {kty:'EC', crv:'P-256', x:p.x, y:p.y, d:p.d}, {name:'ECDSA', namedCurve:'P-256'}, false, ['sign']);
  const body = b64(JSON.stringify({typ:'JWT', alg:'ES256'})) + '.' + b64(JSON.stringify({aud:new URL(p.e).origin, exp:Math.floor(Date.now() / 1000) + 12 * 3600, sub:'https://github.com/6jkw57kngm-cyber/formkurve'}));
  const sig = b64(await wc.subtle.sign({name:'ECDSA', hash:'SHA-256'}, key, Buffer.from(body)));
  const pub = b64(Buffer.concat([Buffer.from([4]), un64(p.x), un64(p.y)]));
  const r = await fetch(p.e, {method:'POST', headers:{Authorization:`vapid t=${body}.${sig}, k=${pub}`, TTL:'21600', Urgency:'normal', 'Content-Length':'0'}});
  if (r.status === 404 || r.status === 410) throw new Error('Das iPhone nimmt keine Mitteilungen mehr an. In der App neu einschalten und FORMKURVE_CODE ersetzen.');
  if (!r.ok) throw new Error(`Mitteilung nicht zugestellt (HTTP ${r.status}).`);
}

async function main() {
  const {FORMKURVE_CODE, GARMIN_API_KEY} = process.env, mode = process.argv[2] || 'abgleich', file = process.argv[3] || 'daten.json';
  if (!FORMKURVE_CODE) { console.log('Noch nicht eingerichtet: FORMKURVE_CODE fehlt.'); return; }
  const code = readCode(FORMKURVE_CODE); let g = null, err = null;
  if (GARMIN_API_KEY) { try { g = await sync(code, GARMIN_API_KEY.trim(), file); console.log('Garmin-Daten geholt und verschlüsselt.'); } catch (e) { err = e; } }
  else console.log('GARMIN_API_KEY fehlt, kein Garmin-Abgleich.');
  if (mode !== 'abgleich') {
    if (!code.p) console.log('Mitteilungen sind in der App nicht eingeschaltet.');
    else if (mode === 'test' || shouldRemind(g)) { await push(code.p); console.log('Mitteilung verschickt.'); }
    else console.log('Keine Erinnerung nötig.');
  }
  if (err) throw err;
}
if (import.meta.url === pathToFileURL(process.argv[1] || '').href) main().catch(e => { console.error(e.cause ? 'Verbindung fehlgeschlagen.' : e.message); process.exit(1); });
