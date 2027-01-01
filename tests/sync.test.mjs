// Test für sync/abgleich.mjs mit nachgebautem Garmin- und Push-Server:  node --test tests/sync.test.mjs
import test from 'node:test'; import assert from 'node:assert/strict'; import http from 'node:http'; import fs from 'node:fs'; import os from 'node:os'; import path from 'node:path';
import {webcrypto as wc} from 'node:crypto';
const log = []; let flaky = 1;
const srv = http.createServer((q, r) => {
  log.push([q.method, q.url, q.headers.authorization, q.headers.ttl]); const u = new URL(q.url, 'http://x'), S = u.searchParams, j = o => r.end(JSON.stringify(o));
  if (u.pathname.startsWith('/push')) { r.statusCode = u.pathname === '/push/weg' ? 410 : 201; return r.end(); }
  if (u.pathname.endsWith('/token')) { if (q.headers.authorization !== 'ApiKey gut') { r.statusCode = 401; return r.end(); } return r.end('eyJtoken'); }
  if (q.headers.authorization !== 'Bearer eyJtoken') { r.statusCode = 401; return r.end(); }
  if (u.pathname.includes('dailysummaries')) { if (flaky-- > 0) { r.statusCode = 429; return r.end(); } return j({data:[{calendarDate:S.get('endDate'), movement:{steps:{value:8123}}, heartRate:{restingValue:51}, stress:{avgLevel:-1}, bodyBattery:{maxValue:88}, calories:{burnedActive:420}}]}); }
  if (u.pathname.includes('dailySleep')) return j([{calendarDate:S.get('endDate'), sleepTimeSeconds:27000, sleepScores:{overall:{value:82}}}]);
  if (u.pathname.includes('/hrv/')) return j({hrvSummaries:[{calendarDate:u.pathname.split('/').pop(), lastNightAvg:47}]});
  if (u.pathname.includes('maxmet')) { r.statusCode = 400; return r.end(); }
  if (u.pathname.includes('activities')) return j(S.get('start') === '0' ? [{activityId:1, startTimeGMT:'2026-12-07 19:30:00', activityType:{typeKey:'indoor_cardio'}, duration:5400, averageHR:118}, {activityId:2, startTimeGMT:'2026-12-09T17:00:00.0', activityType:{typeKey:'running'}, duration:3100, movingDuration:3000, distance:9000, averageHR:150, elevationGain:80, startLatitude:47.1}] : []);
  r.statusCode = 404; r.end();
}).listen(0, '127.0.0.1'); await new Promise(r => srv.on('listening', r));
process.env.GARMIN_BASE = `http://127.0.0.1:${srv.address().port}`;
const A = await import('../sync/abgleich.mjs'); const k = Buffer.from(wc.getRandomValues(new Uint8Array(32))).toString('base64url');
const file = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'fk-')), 'daten.json');
test('Abgleich holt, verschlüsselt und ergänzt', async () => {
  const g = await A.sync({k}, 'gut', file, '2026-12-10');
  assert.deepEqual(g.days['2026-12-10'], {steps:8123, rhr:51, kcal:420, bb:88, sleep:7.5, score:82, hrv:47});
  assert.equal(g.acts.length, 2); assert.deepEqual({...g.acts[1], id:0}, {id:0, t:Date.parse('2026-12-09T17:00:00Z'), type:'running', min:50, km:9, hm:80, hr:150});
  const raw = fs.readFileSync(file, 'utf8'); assert.ok(!/running|steps|8123/.test(raw)); assert.equal((await A.open(k, JSON.parse(raw))).acts.length, 2);
  log.length = 0; const h = await A.sync({k}, 'gut', file, '2026-12-11'); assert.equal(h.acts.length, 2); assert.ok(h.days['2026-12-10'] && h.days['2026-12-11']);
  assert.ok(log.filter(l => l[1].includes('dailysummaries')).length === 1, 'zweiter Lauf holt nur die letzten Tage');
});
test('falscher Schlüssel wird klar gemeldet', () => assert.rejects(A.sync({k}, 'schlecht', file, '2026-12-10'), /lehnt den Schlüssel ab/));
test('Erinnerung nur ohne eigenes Training seit Freitag', () => {
  const T = s => Date.parse(s + '+01:00'), run = t => ({acts:[{t:T(t), min:40, type:'running'}]});
  assert.equal(A.shouldRemind(null, T('2026-12-11T17:00:00')), true); assert.equal(A.shouldRemind(null, T('2026-12-10T17:00:00')), false);
  assert.equal(A.shouldRemind(run('2026-12-11T12:00:00'), T('2026-12-13T09:30:00')), false); assert.equal(A.shouldRemind(run('2026-12-09T12:00:00'), T('2026-12-13T09:30:00')), true);
});
test('Mitteilung ist gültig signiert', async () => {
  const kp = await wc.subtle.generateKey({name:'ECDSA', namedCurve:'P-256'}, true, ['sign', 'verify']), j = await wc.subtle.exportKey('jwk', kp.privateKey), e = process.env.GARMIN_BASE + '/push/ok'; log.length = 0;
  await A.push({e, x:j.x, y:j.y, d:j.d}); const t = /t=([^,]+), k=/.exec(log[0][2])[1].split('.');
  assert.ok(await wc.subtle.verify({name:'ECDSA', hash:'SHA-256'}, kp.publicKey, Buffer.from(t[2], 'base64url'), Buffer.from(t[0] + '.' + t[1]))); assert.equal(JSON.parse(Buffer.from(t[1], 'base64url')).aud, process.env.GARMIN_BASE);
  await assert.rejects(A.push({e:e.replace('ok', 'weg'), x:j.x, y:j.y, d:j.d}), /nimmt keine Mitteilungen mehr an/);
});
test('Code wird geprüft', () => { assert.throws(() => A.readCode('abc')); assert.equal(A.readCode(' FK1.' + Buffer.from(JSON.stringify({k})).toString('base64url') + '\n').k, k); });
test.after(() => srv.close());
