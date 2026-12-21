// 혼잡도 시범(PR #26)을 A안 상세 화면에 얹은 뒤의 약속.
// - 확인된 장소만 카드가 보이고, 그 밖의 장소에는 아무것도 그리지 않는다(빈 자리·안내문 없음).
// - 시범 스위치(EXPO_PUBLIC_CROWD_PILOT=1)가 없는 빌드는 혼잡도 주소를 부르지 않는다.
// - 카드 제목은 2단계 제목, 글자는 모두 12px 이상. 계정·위치 없이(credentials: 'omit') 공개 경로만 부른다.
// - 화면 배치: 둘러보기 상세는 날짜·거리 줄 다음·'방문 전 확인' 앞, 장소 상세는 사진 모음 다음·운영시간 앞.
//   장소 이름·대표 사진·공유/지도/저장 버튼보다 앞에 오지 않는다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const kstDay = (offset = 0) => new Date(Date.now() + 9 * 3600_000 + offset * 86400_000).toISOString().slice(0, 10);
const today = kstDay(), tomorrow = kstDay(1);
const pid = '7f590a31-602f-5277-8534-ea1f7d86bc7c';

function load(routes, calls, env = { EXPO_PUBLIC_CROWD_PILOT: '1' }) {
  const fetch = (url, init) => {
    calls.push({ url, init });
    const key = Object.keys(routes).find(k => url.endsWith(k));
    const body = key === undefined ? null : routes[key];
    return Promise.resolve({ ok: body !== undefined, json: () => Promise.resolve(body) });
  };
  const mod = { exports: {} };
  const source = fs.readFileSync(path.resolve(__dirname, '../src/components/place-crowding.tsx'), 'utf8');
  vm.runInNewContext(ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, {
    module: mod, exports: mod.exports, fetch, AbortController, setTimeout, clearTimeout, setInterval, clearInterval,
    process: { env: { EXPO_PUBLIC_PREVIEW_API_URL: 'http://preview.test', ...env } },
    require: name => {
      if (name === 'react') return React;
      if (name === 'react-native') return { AppState: { addEventListener: () => ({ remove() {} }) } };
      if (name === '@/api') return { apiBaseUrl: 'http://api.test', DEMO: true, today: () => today };
      if (name === './ui') return { Body: 'Body', Card: 'Card', Muted: 'Muted' };
      throw Error(name);
    },
  });
  return mod.exports;
}

async function render(routes, visitDate = today, env) {
  const calls = [];
  const { PlaceCrowding } = load(routes, calls, env);
  let tree;
  await act(async () => { tree = create(React.createElement(PlaceCrowding, { placeId: pid, visitDate })); });
  for (let i = 0; i < 4; i++) await act(async () => { await new Promise(r => setImmediate(r)); });
  return { tree, calls };
}

// 각 글자 요소(Body·Muted)의 문자열 자식을 이어 붙인 줄 목록
const lines = node => node.findAll(n => n.type === 'Body' || n.type === 'Muted').map(n => [].concat(n.props.children).join(''));
const sizes = tree => tree.root.findAll(n => typeof n.type === 'string' && n.props.size !== undefined).map(n => n.props.size);

(async () => {
  const now = Date.now();
  const iso = t => new Date(t + 9 * 3600_000).toISOString().slice(0, 19) + '+09:00';
  const fresh = { area_name: '광화문·덕수궁', level: '보통', observed_at: iso(now - 10 * 60_000), expires_at: iso(now + 30 * 60_000) };

  // 구역 관측 + 방문일 전망이 모두 있는 장소
  let { tree, calls } = await render({
    [`/places/${pid}`]: { area: 'POI009', forecast: true },
    '/areas/POI009': fresh,
    [`/places/${pid}/forecast`]: [{ date: today, index: 32 }, { date: tomorrow, index: 68 }],
  });
  const obs = tree.root.findByProps({ testID: 'area-observation' });
  const forecast = tree.root.findByProps({ testID: 'visit-forecast' });
  assert.ok(lines(obs).includes('광화문·덕수궁 일대 · 보통'), lines(obs));
  assert.ok(lines(forecast).some(l => l.endsWith('선택일이 덜 붐빌 전망이에요.')), lines(forecast));
  const headings = tree.root.findAll(n => n.type === 'Body' && n.props.headingLevel === 2).map(n => [].concat(n.props.children).join(''));
  assert.equal(headings.length, 2, '카드마다 2단계 제목 하나');
  assert.ok(headings[0].startsWith('주변 혼잡도') && headings[1] === '방문일별 붐빔 전망', headings);
  assert.ok(sizes(tree).every(v => v >= 12), `12px 미만 글자 없음 ${sizes(tree)}`);
  assert.ok(calls.every(c => c.url.startsWith('http://preview.test/preview/crowding/') && c.init.credentials === 'omit'), calls.map(c => c.url));
  act(() => tree.unmount());

  // 다음 날을 고르면 비교 문구가 바뀐다
  ({ tree } = await render({
    [`/places/${pid}`]: { area: null, forecast: true },
    [`/places/${pid}/forecast`]: [{ date: today, index: 32 }, { date: tomorrow, index: 68 }],
  }, tomorrow));
  assert.equal(tree.root.findAllByProps({ testID: 'area-observation' }).length, 0);
  assert.ok(lines(tree.root).some(l => l.endsWith('선택일이 더 붐빌 전망이에요.')), lines(tree.root));
  act(() => tree.unmount());

  // 확인되지 않은 장소: 아무것도 그리지 않고, 출처 조회 한 번만 한다
  ({ tree, calls } = await render({ [`/places/${pid}`]: { area: null, forecast: false } }));
  assert.equal(tree.toJSON(), null);
  assert.equal(calls.length, 1);
  act(() => tree.unmount());

  // 만료된 관측은 보이지 않는다
  ({ tree } = await render({
    [`/places/${pid}`]: { area: 'POI009', forecast: false },
    '/areas/POI009': { ...fresh, observed_at: iso(now - 50 * 60_000), expires_at: iso(now - 10 * 60_000) },
  }));
  assert.equal(tree.toJSON(), null);
  act(() => tree.unmount());

  // 시범 스위치가 꺼진 빌드(기본값): 확인된 장소라도 요청을 보내지 않고 아무것도 그리지 않는다
  for (const env of [{}, { EXPO_PUBLIC_CROWD_PILOT: '0' }]) {
    ({ tree, calls } = await render({ [`/places/${pid}`]: { area: 'POI009', forecast: true }, '/areas/POI009': fresh }, today, env));
    assert.equal(tree.toJSON(), null);
    assert.equal(calls.length, 0, `스위치 ${JSON.stringify(env)}: 혼잡도 요청 없음`);
    act(() => tree.unmount());
  }

  // 화면 배치 순서
  const screen = file => fs.readFileSync(path.resolve(__dirname, '../app', file), 'utf8');
  const order = (src, names, label) => {
    const at = names.map(n => { const i = src.indexOf(n); assert.ok(i >= 0, `${label}: ${n} 없음`); return i; });
    at.reduce((a, b, i) => { assert.ok(a < b, `${label}: ${names[i - 1]} → ${names[i]} 순서`); return b; });
  };
  order(screen('browse/[id].tsx'), ['<Title headingLevel={1}', '<PlacePhoto', '{!mobile ? actions : null}', '<PlaceCrowding', '방문 전 확인'], '둘러보기 상세');
  order(screen('place/[id].tsx'), ['<PlacePoseGuide', '<PlaceGallery', '<PlaceCrowding', '<PlaceHours'], '장소 상세');
  assert.ok(/footer=\{bar\}/.test(screen('place/[id].tsx')), '장소 상세: 지도·저장은 아래 고정 바');
  console.log('place crowding ok');
})().catch(e => { console.error(e); process.exit(1); });
