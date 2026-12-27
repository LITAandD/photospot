// 둘러보기 목록의 구역 칩과 '더 보기' (2026-12-27 요청자 결정). 실제 화면(app/app/browse.tsx)에 서버 응답만 흉내 내어 확인한다.
// 순서는 서버가 준 그대로 이어 붙이고, 사진이 준비된 곳까지만 이어 본다. 키보드 초점 이동은 e2e/public_browse_smoke.py 가 본다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const tag = (...names) => Object.fromEntries(names.map(n => [n, n]));
const text = n => typeof n === 'string' ? n : (n.children ?? []).map(text).join('');
const flush = () => act(async () => { for (let i = 0; i < 8; i++) await Promise.resolve(); });

/** 앱 모듈을 실제 파일로 읽는다. stubs 에 있는 것만 바꿔 끼운다 */
function loader(stubs) {
  const cache = {};
  const load = file => {
    if (cache[file]) return cache[file].exports;
    const mod = cache[file] = { exports: {} };
    const full = [file, `${file}.ts`, `${file}.tsx`].map(f => path.resolve(__dirname, '..', f)).find(f => fs.existsSync(f) && fs.statSync(f).isFile());
    vm.runInNewContext(ts.transpileModule(fs.readFileSync(full, 'utf8'), {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
    }).outputText, { module: mod, exports: mod.exports, Date, Math, Set, Number, console, require: name => {
      if (name in stubs) return stubs[name];
      if (name.startsWith('@/')) return load(`src/${name.slice(2)}`);
      if (name.startsWith('./')) return load(path.posix.join(path.posix.dirname(file.replaceAll('\\', '/')), name));
      throw Error(name);
    } });
    return mod.exports;
  };
  return load;
}

const TOTAL = { 'seoul-jongno': 26, 'seoul-hongdae': 14, 'jeju-city': 9 };
const LABEL = { 'seoul-jongno': '서울 종로·북촌', 'seoul-hongdae': '서울 홍대·연남', 'jeju-city': '제주 제주시' };
const card = (area, n, photo = true) => ({ place_id: `${area}-${n}`, place_name: `장소 ${n}`, distance_m: n * 100, cover_photo: photo ? { url: 'x' } : null, hours: null, public_facts: [] });
const calls = [];
let fail = false, gate = null;
const fetchBrowse = async (context, detail, offset = 0) => {
  const area = context.area ?? { seoul: 'seoul-jongno', jeju: 'jeju-city' }[context.city];
  calls.push(`${area}:${offset}`);
  if (gate) await gate;
  if (fail) throw new Error('장소를 불러오지 못했어요.');
  const total = TOTAL[area], items = [];
  for (let n = offset + 1; n <= Math.min(offset + 12, total); n++) items.push(card(area, n));
  while (!offset && items.length < 12) items.push(card(area, items.length + 1, false));
  return { items, browse_origin: { label: LABEL[area] }, photo_total: total };
};

let params = { city: 'seoul', date: '2026-12-27' }, width = 390, tree = null, Browse = null;
const pushed = [];
const redraw = () => act(async () => { tree.update(React.createElement(Browse)); });
const router = { push: href => pushed.push(href), replace() {}, setParams: next => { params = { ...params, ...next }; } };
// useAsync 의 약속만 지킨다: 조건이 바뀌면 이전 결과를 숨기고 새로 받는다
const useAsync = (fn, deps) => {
  const key = React.useMemo(() => ({}), deps), [state, setState] = React.useState({ key: null, data: null, error: null });
  React.useEffect(() => { let live = true; Promise.resolve().then(fn).then(data => live && setState({ key, data, error: null }), error => live && setState({ key, data: null, error })); return () => { live = false; }; }, [key]);
  return state.key === key ? { ...state, loading: false, reload() {} } : { data: null, error: null, loading: true, reload() {} };
};
const load = loader({
  react: React,
  'react-native': { ...tag('ActivityIndicator', 'Pressable', 'Text', 'View', 'ScrollView'), Platform: { OS: 'web' }, StyleSheet: { create: v => v }, useWindowDimensions: () => ({ width }) },
  'expo-router': { useRouter: () => router, useLocalSearchParams: () => params },
  '@/api': { DEMO: true, today: () => '2026-12-27' }, '@/analytics': { measuredRecommendations: async fn => Object.assign(await fn(), { analytics_request_id: 'req' }) },
  '@/components/ui': { ...tag('Body', 'Button', 'Card', 'Chip', 'ErrorBox', 'IconButton', 'Muted', 'Screen', 'Title'), RING_ROOM: {}, revealKeyboardFocus() {} },
  '@/components/brand-mark': tag('BrandMark'), '@/components/icons': tag('BackIcon'), '@/components/place-recommendation': tag('PlaceRecommendation'),
  '@/components/place-card-placeholder': tag('PlaceCardPlaceholder'), '@/components/card-exposure': tag('CardExposure'), '@/components/calendar-field': tag('CalendarField'),
  '@/components/browse-customization': tag('BrowseCustomize'), '@/public-browse': { fetchBrowse, BROWSE_PAGE: 12 }, '@/shot-guide': { fetchShotEntry: async () => null },
  '@/hooks': { errorMessage: e => e.message, useAsync, useDocumentTitle() {} }, './state/auth-session': {},
});
const chips = label => tree.root.findAll(n => n.type === 'View' && n.props['aria-label'] === label)[0]?.findAllByType('Chip') ?? [];
const names = () => tree.root.findAllByType('PlaceRecommendation').map(n => n.props.item.place_id);
const box = () => tree.root.findAllByProps({ testID: 'browse-more' })[0];
const note = () => text(box().findByProps({ role: 'status' }));
const moreButton = () => box().findAllByType('Button')[0];
const heading = () => text(tree.root.findAll(n => n.type === 'Text' && n.props['aria-level'] === 2)[0]);
const press = async node => { await act(async () => { node.props.onPress(); }); await redraw(); await flush(); };
const range = (area, from, to) => Array.from({ length: to - from + 1 }, (_, i) => `${area}-${from + i}`);

(async () => {
  Browse = load('app/browse').default;
  await act(async () => { tree = create(React.createElement(Browse)); });
  await flush();

  // 처음에는 도시의 기본 구역이 골라져 있고, 첫 목록을 받는 주소도 전과 같다
  assert.deepEqual(chips('도시 선택').map(c => c.props.label), ['서울', '부산', '제주', '강릉']);
  assert.deepEqual(chips('구역 선택').map(c => c.props.label), ['종로·북촌', '성수·서울숲', '홍대·연남', '여의도·한강', '잠실·석촌호수', '남산·이태원', '강남·코엑스']);
  assert.deepEqual(chips('구역 선택').filter(c => c.props.selected).map(c => c.props.label), ['종로·북촌']);
  assert.equal(tree.root.findAllByType('ScrollView').length, 1, '휴대폰 폭: 한 줄로 두고 옆으로 넘긴다');
  assert.equal(heading(), '서울 종로·북촌 · 26곳 중 12곳');
  assert.equal(note(), '사진이 준비된 26곳 중 12곳을 보고 있어요.');
  assert.equal(moreButton().props.title, '12곳 더 보기');

  // 같은 순서로 이어 붙이고, 끝까지 보면 버튼이 사라진다
  await press(moreButton());
  assert.deepEqual(names(), range('seoul-jongno', 1, 24));
  assert.equal(heading(), '서울 종로·북촌 · 26곳 중 24곳');
  assert.equal(moreButton().props.title, '2곳 더 보기');
  // 실패하면 받은 목록은 그대로 두고 알린다. 같은 버튼으로 다시 받는다
  fail = true; await press(moreButton()); fail = false;
  assert.equal(names().length, 24);
  assert.equal(box().findByType('ErrorBox').props.message, '장소를 불러오지 못했어요.');
  await press(moreButton());
  assert.equal(box().findAllByType('ErrorBox').length, 0);
  assert.deepEqual(names(), range('seoul-jongno', 1, 26));
  assert.equal(note(), '사진이 준비된 26곳을 모두 봤어요.');
  assert.equal(moreButton(), undefined);
  assert.equal(heading(), '서울 종로·북촌 · 26곳');
  assert.deepEqual(calls, ['seoul-jongno:0', 'seoul-jongno:12', 'seoul-jongno:24', 'seoul-jongno:24']);
  assert.deepEqual(tree.root.findAllByType('CardExposure').map(n => n.props.rank), range('', 1, 26).map((_, i) => i + 1), '이어 본 카드의 순번도 이어진다');

  // 구역을 고르면 그 구역의 첫 쪽부터. 카드를 열 때 구역을 함께 넘긴다
  await press(chips('구역 선택')[2]);
  assert.equal(params.area, 'seoul-hongdae');
  assert.deepEqual(names(), range('seoul-hongdae', 1, 12));
  assert.deepEqual(chips('구역 선택').filter(c => c.props.selected).map(c => c.props.label), ['홍대·연남']);
  act(() => tree.root.findAllByType('PlaceRecommendation')[0].props.onPress());
  assert.equal(pushed.pop().params.area, 'seoul-hongdae');

  // 받는 동안에는 버튼을 비활성하지 않고(초점 유지) 다시 눌러도 한 번만 받는다. 그 사이 구역을 바꾸면 늦게 온 응답은 버린다
  let open; gate = new Promise(done => { open = done; }); calls.length = 0;
  await press(moreButton()); await press(moreButton());
  assert.equal(moreButton().props.title, '불러오는 중…');
  assert.ok(!moreButton().props.disabled && !moreButton().props.loading);
  assert.deepEqual(calls, ['seoul-hongdae:12']);
  gate = null;
  await press(chips('구역 선택')[0]);
  assert.equal(params.area, undefined, '기본 구역은 주소에 남기지 않는다');
  await act(async () => { open(); }); await flush();
  assert.deepEqual(names(), range('seoul-jongno', 1, 12), '늦게 온 홍대 목록이 섞이지 않는다');

  // 넓은 화면은 줄바꿈
  width = 1280; await redraw();
  assert.equal(tree.root.findAllByType('ScrollView').length, 0);
  assert.equal(chips('구역 선택').length, 7);
  width = 390;

  // 도시를 바꾸면 구역 선택은 비운다. 고를 구역이 하나뿐인 제주는 줄이 없다. 사진 없는 카드가 섞인 첫 쪽에는 버튼이 없다
  params = { ...params, area: 'seoul-hongdae' }; await redraw(); await flush();
  await press(chips('도시 선택')[2]);
  assert.equal(params.city, 'jeju');
  assert.equal(params.area, undefined);
  assert.equal(chips('구역 선택').length, 0);
  assert.equal(names().length, 12);
  assert.equal(heading(), '제주 제주시 · 12곳');
  assert.equal(note(), '사진이 준비된 9곳을 모두 봤어요.');
  assert.equal(moreButton(), undefined);
  await act(() => tree.unmount());
  console.log('browse areas: chips, default area, paging to the last photo, retry, stale responses and card links OK');
})().catch(e => { console.error(e); process.exitCode = 1; });
