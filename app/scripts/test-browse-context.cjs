const assert = require('node:assert/strict');
const fs = require('node:fs'), path = require('node:path'), vm = require('node:vm'), ts = require('typescript');
const storage = new Map();
let intended = null;
function load() {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src/browse-context.ts'), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText, { module: mod, exports: mod.exports, sessionStorage: { getItem: k => storage.get(k), setItem: (k, v) => storage.set(k, v), removeItem: k => storage.delete(k) },
    require: name => name === './recommendation-regions' ? { ALL_AREAS: [{ id: 'busan-haeundae', lat: 35.1587 }, { id: 'busan-nampo', lat: 35.0975 }, { id: 'gangneung-gyeongpo' }, { id: 'gangneung-anmok' }, { id: 'gangneung-jumunjin' }, { id: 'jeju-city' }, { id: 'jeju-aewol' }] } : {
      clearIntendedRoute: () => { intended = null; }, peekIntendedRoute: () => intended, rememberIntendedRoute: v => { intended = v; },
    } });
  return mod.exports;
}
let c = load();
assert.equal(c.browseDate('2026-02-31', 'fallback'), 'fallback');
assert.equal(c.browseContext({ city: '__proto__' }, '2026-11-12'), null);
const context = c.browseContext({ city: 'busan', date: '2026-11-19', place: '11111111-2222-3333-4444-555555555555' }, '');
assert.equal(c.browseArea(context.city).lat, 35.1587);
c.beginBrowseCustomization(context);
assert.equal(intended, '/home?city=busan&date=2026-11-19&place=11111111-2222-3333-4444-555555555555');
c = load(); // reload a tab: no module memory, but the context survives
assert.equal(c.pendingBrowse().place, context.place);
assert.equal(c.browseHref(context).pathname, '/browse/[id]');
assert.equal(c.browseHref(context, false).pathname, '/browse');
c.clearBrowseCustomization(true);
assert.equal(intended, null);
assert.equal(c.pendingBrowse(), null);
storage.set('photospot.browse.customization', JSON.stringify({ context, at: Date.now() - 7200001 }));
assert.equal(c.pendingBrowse(), null);
storage.set('photospot.browse.customization', JSON.stringify({ context: null, at: Date.now() }));
assert.equal(c.pendingBrowse(), null);
storage.set('photospot.browse.customization', JSON.stringify({ context: { city: 'busan', date: 'bad' }, at: Date.now() }));
assert.equal(c.pendingBrowse(), null);

// 구역(2026-12-27): 사진이 준비된 구역만 고를 수 있고, 기본 구역·모르는 구역·다른 도시의 구역은 주소에 남기지 않는다
const ids = city => Array.from(c.browseAreas(city), area => area.id).join();
assert.equal(ids('gangneung'), 'gangneung-gyeongpo,gangneung-anmok', '주문진은 뺀다');
assert.equal(ids('jeju'), 'jeju-city', '제주는 고를 구역이 하나뿐');
assert.equal(c.areaParam('busan', 'busan-nampo'), 'busan-nampo');
for (const id of ['busan-haeundae', 'gangneung-anmok', 'nowhere', undefined, ['busan-nampo']]) assert.equal(c.areaParam('busan', id), undefined, String(id));
const area = c.browseContext({ city: 'busan', date: '2026-11-19', area: 'busan-nampo', place: context.place }, '');
assert.equal(area.area, 'busan-nampo');
assert.ok(!('area' in c.browseContext({ city: 'busan', area: 'jeju-aewol' }, '2026-11-19')));
for (const detail of [true, false]) assert.equal(c.browseHref(area, detail).params.area, 'busan-nampo', '상세로 가고 목록으로 돌아올 때 구역이 이어진다');
assert.ok(!('area' in c.browseHref(context).params), '기본 구역의 주소는 전과 같다');
c.beginBrowseCustomization(area);
assert.equal(intended, `/home?city=busan&date=2026-11-19&area=busan-nampo&place=${context.place}`);
assert.equal(load().pendingBrowse().area, 'busan-nampo', '맞춤 설정을 중단하면 고른 구역으로 돌아온다');
c.clearBrowseCustomization(true);
console.log('Browse context: validated city/area/date/UUID, tab reload, cancellation and expiry pass.');


(async()=>{
  const mod={exports:{}},calls=[];
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname,'../src/public-browse.ts'),'utf8'),{
    compilerOptions:{module:ts.ModuleKind.CommonJS,target:ts.ScriptTarget.ES2022},
  }).outputText,{module:mod,exports:mod.exports,process:{env:{}},AbortController,setTimeout,clearTimeout,
    fetch:async(url,init)=>{calls.push({url,init});return {ok:init.credentials==='same-origin',status:401,json:async()=>({items:[]})};}});
  const result=await mod.exports.fetchBrowse({city:'seoul',date:'2026-11-25'});
  assert.equal(result.items.length,0,'protected preview requires same-origin access cookie');
  assert.equal(calls[0].init.headers,undefined,'no app Authorization token');
  await mod.exports.fetchBrowse({city:'seoul',date:'2026-11-25',place:'a/b'},true);
  assert.match(calls[1].url,/browse\/a%2Fb\?/);
  assert.equal(calls[0].url,'/preview/browse?city=seoul&visit_date=2026-11-25','기본 구역 첫 쪽의 주소(CDN 캐시 키)는 전과 같다');
  await mod.exports.fetchBrowse({city:'seoul',date:'2026-11-25',area:'seoul-hongdae'},false,24);
  assert.equal(calls[2].url,'/preview/browse?city=seoul&visit_date=2026-11-25&area=seoul-hongdae&offset=24');
  console.log('Public browse: protected preview access, no app token, encoded place route pass.');
})().catch(e=>{console.error(e);process.exitCode=1});
