// 혼잡도 시범(PR #26)을 A안 상세 화면에 얹은 뒤의 약속 (2026-12-21 시안 안 2 · 접힌 한 줄).
// - 운영시간 줄과 같은 접힌 한 줄(SectionCard + SectionRow) 하나로 보이고, 처음에는 접혀 있다.
// - 접힌 줄 글: 관측이 있으면 "주변 혼잡도 / 약간 붐빔 · 13:31 관측", 전망만 있으면 "방문일 붐빔 전망 / 지수 N · 덜 붐빌 전망"
//   (비교할 날이 없으면 "예상 지수 N"). 둘 다 없으면 아무것도 그리지 않는다(빈 자리·안내문 없음).
// - 펼치면 관측·전망 글, "4단계(…) 중 n단계예요.", 출처·한계 안내 문구가 그대로 보인다.
// - 줄 바로 아래 출처 한 줄은 접혀 있어도 늘 보인다(2026-12-22 요청자 결정). 화면에 쓰인 자료의 출처만 적고,
//   줄(버튼) 밖의 글이라 버튼 이름·펼침 상태·터치 영역을 바꾸지 않는다. 자료가 없거나 스위치가 꺼지면 출처 줄도 없다.
// - 펼침 상태는 accessibilityState 와 aria-expanded 둘 다로 알린다(SectionRow).
// - 시범 스위치(EXPO_PUBLIC_CROWD_PILOT=1)가 없는 빌드는 혼잡도 주소를 부르지 않는다.
// - 줄 제목은 2단계 제목, 글자는 모두 12px 이상. 계정·위치 없이(credentials: 'omit') 공개 경로만 부른다.
// - 화면 배치: 둘러보기 상세는 날짜·거리 줄 다음·이용자 촬영 예시 앞('방문 전 확인'은 2026-12-22부터 사진 바로 아래), 장소 상세는 운영시간 줄 바로 다음.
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
      if (name === 'react-native') return { AppState: { addEventListener: () => ({ remove() {} }) }, View: 'View' };
      if (name === '@/api') return { apiBaseUrl: 'http://api.test', DEMO: true, today: () => today };
      if (name === './ui') return { Body: 'Body', Label: 'Label', Muted: 'Muted', SectionRow: 'SectionRow' };
      if (name === './section-card') return { SectionCard: 'SectionCard', SECTION_BODY: {} };
      if (name === '@/theme') return { colors: { divider: '#F1E9E2' } };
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

// 각 글자 요소(Body·Muted·Label)의 문자열 자식을 이어 붙인 줄 목록
const lines = node => node.findAll(n => n.type === 'Body' || n.type === 'Muted' || n.type === 'Label').map(n => [].concat(n.props.children).join(''));
const sizes = tree => tree.root.findAll(n => typeof n.type === 'string' && n.props.size !== undefined).map(n => n.props.size);
const row = tree => tree.root.findByType('SectionRow');
const rows = tree => tree.root.findAllByType('SectionRow');
// 출처 줄: 카드의 직계 자식이고 SectionRow 바로 다음이며, 한 문장·12px·읽을 수 있는 글이다
const SEOUL = '서울시 실시간 인구 기준', KTO = '한국관광공사 관광지 집중률 기준', BOTH = '서울시 실시간 인구 · 한국관광공사 집중률 기준';
const sourceCheck = (tree, text, label) => {
  const card = tree.root.findByType('SectionCard'), kids = card.children;
  assert.equal(kids[0].type, 'SectionRow', `${label}: 줄이 먼저`);
  const line = kids[1];
  assert.equal(line.props.testID, 'crowding-source', `${label}: 출처는 줄 바로 다음(버튼 밖)`);
  assert.deepEqual(lines(line), [text], label);
  assert.ok(line.findByType('Muted').props.size >= 12, `${label}: 12px 이상`);
  assert.ok(!line.props['aria-hidden'] && line.props.importantForAccessibility === undefined, `${label}: 화면 낭독기가 읽는다`);
  assert.equal(line.props.style.pointerEvents, 'none', `${label}: 줄에 겹친 8px도 누름은 줄로 간다`);
  assert.equal(card.findAllByProps({ testID: 'crowding-source' }).filter(n => n.type === 'View').length, 1, `${label}: 출처는 한 번`);
};
const toggle = async tree => { await act(async () => { row(tree).props.onPress(); }); };

(async () => {
  const now = Date.now();
  const iso = t => new Date(t + 9 * 3600_000).toISOString().slice(0, 19) + '+09:00';
  const hhmm = t => iso(t).slice(11, 16);
  const observedAt = now - 10 * 60_000;
  const fresh = { area_name: '광화문·덕수궁', level: '약간 붐빔', observed_at: iso(observedAt), expires_at: iso(now + 30 * 60_000) };

  // 구역 관측 + 방문일 전망이 모두 있는 장소: 줄 하나, 처음에는 접힘
  let { tree, calls } = await render({
    [`/places/${pid}`]: { area: 'POI009', forecast: true },
    '/areas/POI009': fresh,
    [`/places/${pid}/forecast`]: [{ date: today, index: 32 }, { date: tomorrow, index: 68 }],
  });
  assert.equal(rows(tree).length, 1, '혼잡도는 접힌 줄 하나');
  assert.equal(tree.root.findAllByProps({ testID: 'place-crowding' }).filter(n => n.type === 'SectionCard').length, 1);
  let r = row(tree).props;
  assert.equal(r.title, '주변 혼잡도');
  assert.equal(r.detail, `약간 붐빔 · ${hhmm(observedAt)} 관측`, '붐빔 단계를 맨 앞, 관측 시각을 뒤에');
  assert.equal(r.headingLevel, 2, '줄 제목은 2단계 제목');
  assert.equal(r.testID, 'crowding-toggle');
  assert.equal(r.expanded, false, '처음에는 접힘');
  assert.equal(tree.root.findAllByProps({ testID: 'area-observation' }).length, 0, '접힌 동안 본문 없음');
  assert.equal(tree.root.findAllByProps({ testID: 'visit-forecast' }).length, 0);
  sourceCheck(tree, BOTH, '둘 다·접힘');

  // 누르면 펼쳐지고 카드 2장의 글이 한 카드 안에 그대로 보인다
  await toggle(tree);
  assert.equal(row(tree).props.expanded, true, '펼침');
  sourceCheck(tree, BOTH, '둘 다·펼침');
  const obs = tree.root.findByProps({ testID: 'area-observation' });
  const forecast = tree.root.findByProps({ testID: 'visit-forecast' });
  assert.deepEqual(lines(obs), [
    '지금 주변',
    '광화문·덕수궁 일대 · 약간 붐빔',
    '4단계(여유·보통·약간 붐빔·붐빔) 중 3단계예요.',
    `${hhmm(observedAt)} 관측 · 서울시 실시간 인구 · 한국시간 기준`,
    '구역 전체의 인구 밀집 정도예요. 매장 내부 인원이나 대기 시간은 알 수 없어요.',
  ]);
  assert.ok(lines(forecast).includes('방문일 전망'), lines(forecast));
  assert.ok(lines(forecast).some(l => l.endsWith('· 예상 집중률 지수 32')), lines(forecast));
  assert.ok(lines(forecast).some(l => l.endsWith('선택일이 덜 붐빌 전망이에요.')), lines(forecast));
  assert.ok(lines(forecast).includes('한국관광공사 관광지 집중률 · 이 관광지의 가장 붐비는 시기를 100으로 본 날짜별 상대 지수예요.'), '출처 문구 그대로');
  const headings = tree.root.findAll(n => (n.type === 'Body' || n.type === 'Label') && n.props.headingLevel !== undefined);
  assert.equal(headings.length, 0, '펼친 본문에는 제목을 더 만들지 않음 (줄 제목 하나만 2단계)');
  assert.ok(sizes(tree).every(v => v >= 12), `12px 미만 글자 없음 ${sizes(tree)}`);
  assert.ok(calls.every(c => c.url.startsWith('http://preview.test/preview/crowding/') && c.init.credentials === 'omit'), calls.map(c => c.url));
  await toggle(tree);
  assert.equal(row(tree).props.expanded, false, '다시 누르면 접힘');
  assert.equal(tree.root.findAllByProps({ testID: 'area-observation' }).length, 0);
  act(() => tree.unmount());

  // 단계 문장: 4단계 각각
  for (const [level, n] of [['여유', 1], ['보통', 2], ['붐빔', 4]]) {
    ({ tree } = await render({ [`/places/${pid}`]: { area: 'POI009', forecast: false }, '/areas/POI009': { ...fresh, level } }));
    assert.equal(row(tree).props.detail, `${level} · ${hhmm(observedAt)} 관측`);
    await toggle(tree);
    assert.ok(lines(tree.root).includes(`4단계(여유·보통·약간 붐빔·붐빔) 중 ${n}단계예요.`), lines(tree.root));
    assert.ok(!lines(tree.root).includes('지금 주변'), '관측만 있으면 소제목 없이');
    act(() => tree.unmount());
  }

  // 관측만 있는 장소: 같은 줄 글
  ({ tree } = await render({ [`/places/${pid}`]: { area: 'POI009', forecast: false }, '/areas/POI009': fresh }));
  assert.equal(row(tree).props.title, '주변 혼잡도');
  assert.equal(row(tree).props.detail, `약간 붐빔 · ${hhmm(observedAt)} 관측`);
  sourceCheck(tree, SEOUL, '관측만·접힘');
  await toggle(tree);
  sourceCheck(tree, SEOUL, '관측만·펼침');
  act(() => tree.unmount());

  // 전망만 있는 장소: 줄 제목이 "방문일 붐빔 전망", 요약은 지수 + 비교
  for (const [visit, trend, long] of [[today, '덜 붐빌 전망', '선택일이 덜 붐빌 전망이에요.'], [tomorrow, '더 붐빌 전망', '선택일이 더 붐빌 전망이에요.']]) {
    ({ tree } = await render({
      [`/places/${pid}`]: { area: null, forecast: true },
      [`/places/${pid}/forecast`]: [{ date: today, index: 32 }, { date: tomorrow, index: 68 }],
    }, visit));
    const index = visit === today ? 32 : 68;
    assert.equal(row(tree).props.title, '방문일 붐빔 전망');
    assert.equal(row(tree).props.detail, `지수 ${index} · ${trend}`);
    sourceCheck(tree, KTO, '전망만·접힘 (서울시를 출처로 적지 않음)');
    await toggle(tree);
    assert.equal(tree.root.findAllByProps({ testID: 'area-observation' }).length, 0);
    assert.ok(lines(tree.root).some(l => l.endsWith(long)), lines(tree.root));
    assert.ok(!lines(tree.root).includes('방문일 전망'), '전망만 있으면 소제목 없이');
    act(() => tree.unmount());
  }
  // 같은 지수면 "비슷하게"
  ({ tree } = await render({
    [`/places/${pid}`]: { area: null, forecast: true },
    [`/places/${pid}/forecast`]: [{ date: today, index: 50 }, { date: tomorrow, index: 50 }],
  }));
  assert.equal(row(tree).props.detail, '지수 50 · 비슷하게 붐빌 전망');
  act(() => tree.unmount());
  // 비교할 날이 없으면 "예상 지수 N"
  ({ tree } = await render({
    [`/places/${pid}`]: { area: null, forecast: true },
    [`/places/${pid}/forecast`]: [{ date: today, index: 32 }],
  }));
  assert.equal(row(tree).props.detail, '예상 지수 32');
  await toggle(tree);
  assert.ok(!lines(tree.root).some(l => l.includes('비교하면')), lines(tree.root));
  act(() => tree.unmount());

  // 관측 + 전망 자료가 있어도 방문일이 전망 밖이면 관측 줄만
  ({ tree } = await render({
    [`/places/${pid}`]: { area: 'POI009', forecast: true },
    '/areas/POI009': fresh,
    [`/places/${pid}/forecast`]: [{ date: today, index: 32 }, { date: tomorrow, index: 68 }],
  }, kstDay(5)));
  assert.equal(row(tree).props.title, '주변 혼잡도');
  sourceCheck(tree, SEOUL, '방문일이 전망 밖');
  await toggle(tree);
  assert.equal(tree.root.findAllByProps({ testID: 'visit-forecast' }).length, 0);
  act(() => tree.unmount());

  // 확인되지 않은 장소: 아무것도 그리지 않고(빈 줄 없음), 출처 조회 한 번만 한다
  ({ tree, calls } = await render({ [`/places/${pid}`]: { area: null, forecast: false } }));
  assert.equal(tree.toJSON(), null);
  assert.equal(calls.length, 1);
  act(() => tree.unmount());

  // 관측이 만료되고 전망만 남으면 출처도 관광공사만
  ({ tree } = await render({
    [`/places/${pid}`]: { area: 'POI009', forecast: true },
    '/areas/POI009': { ...fresh, observed_at: iso(now - 50 * 60_000), expires_at: iso(now - 10 * 60_000) },
    [`/places/${pid}/forecast`]: [{ date: today, index: 32 }],
  }));
  assert.equal(row(tree).props.title, '방문일 붐빔 전망');
  sourceCheck(tree, KTO, '관측 만료·전망만');
  act(() => tree.unmount());

  // 만료된 관측은 보이지 않는다 (전망도 없으면 줄 자체가 없다)
  ({ tree } = await render({
    [`/places/${pid}`]: { area: 'POI009', forecast: false },
    '/areas/POI009': { ...fresh, observed_at: iso(now - 50 * 60_000), expires_at: iso(now - 10 * 60_000) },
  }));
  assert.equal(tree.toJSON(), null);
  act(() => tree.unmount());

  // 관측·전망 응답이 비어 있으면(null) 줄 없음
  ({ tree } = await render({
    [`/places/${pid}`]: { area: 'POI009', forecast: true },
    '/areas/POI009': null,
    [`/places/${pid}/forecast`]: [],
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

  // 펼침 상태는 SectionRow 가 accessibilityState 와 aria-expanded 둘 다로 알린다 (웹은 accessibilityState 를 옮기지 않음)
  const ui = fs.readFileSync(path.resolve(__dirname, '../src/components/ui.tsx'), 'utf8');
  const sectionRow = ui.slice(ui.indexOf('export function SectionRow'), ui.indexOf('export function IconButton'));
  assert.ok(/aria-expanded=\{expanded\}/.test(sectionRow) && /accessibilityState=\{\{ expanded \}\}/.test(sectionRow), 'SectionRow 펼침 상태 두 가지');
  assert.ok(/accessibilityLabel=\{label\}/.test(sectionRow) && sectionRow.includes('`${title}, ${detail}`'), 'SectionRow 는 "제목, 요약"으로 읽는다');

  // 화면 배치 순서
  const screen = file => fs.readFileSync(path.resolve(__dirname, '../app', file), 'utf8');
  const order = (src, names, label) => {
    const at = names.map(n => { const i = src.indexOf(n); assert.ok(i >= 0, `${label}: ${n} 없음`); return i; });
    at.reduce((a, b, i) => { assert.ok(a < b, `${label}: ${names[i - 1]} → ${names[i]} 순서`); return b; });
  };
  order(screen('browse/[id].tsx'), ['<Title headingLevel={1}', '<PlacePhoto', '<PublicVisitInfo', '{!mobile ? actions : null}', '기준 {(place.distance_m', '<PlaceCrowding', '<VisitorExamples'], '둘러보기 상세');
  const place = screen('place/[id].tsx');
  order(place, ['<PlacePoseGuide', '<PlaceGallery', '<PlaceHours', '<PlaceCrowding'], '장소 상세');
  // 운영시간 줄 바로 다음 (사이에 다른 요소 없음)
  assert.ok(/<PlaceHours place=\{p\} \/>\s*\n\s*<PlaceCrowding /.test(place), '장소 상세: 혼잡도는 운영시간 줄 바로 다음');
  // 숨긴 중복 장소의 예전 주소(/place/<숨긴 ID>)로 들어와도 응답의 대표 ID로 혼잡도를 찾는다 (서버는 숨긴 ID를 모른다)
  assert.ok(place.includes('const placeId = p?.place_id ?? id;') && place.includes('<PlaceCrowding key={placeId} placeId={placeId} '), '장소 상세: 혼잡도는 대표 ID로 조회');
  assert.ok(screen('browse/[id].tsx').includes('<PlaceCrowding key={place.place_id} placeId={place.place_id} '), '둘러보기 상세: 혼잡도는 대표 ID로 조회');
  assert.ok(/footer=\{bar\}/.test(screen('place/[id].tsx')), '장소 상세: 지도·저장은 아래 고정 바');
  console.log('place crowding ok');
})().catch(e => { console.error(e); process.exit(1); });
