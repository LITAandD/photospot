// 2026-12-16 CLS 수정: 목록·프로필을 불러오는 동안 자리표시가 실제 카드 자리를 미리 잡고, 아래 요소가 위로 올라왔다 밀리지 않는지 검사한다.
// 측정(Playwright CPU 4배·느린 4G): 둘러보기 0.255 / 설정 0.137 / 홈 0.147 — 원인은 로딩 중 아래 요소가 위에 그려졌다가 카드 도착 뒤 밀리는 것.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const RN = ['ActivityIndicator', 'Pressable', 'Text', 'View', 'ScrollView', 'TextInput'];
const UI = ['Body', 'Button', 'Card', 'Chip', 'ErrorBox', 'Muted', 'Screen', 'Title', 'Label', 'Field', 'OptionRow', 'StepHeader', 'IconButton', 'ListRow', 'SectionRow'];
const tags = (names) => Object.fromEntries(names.map((n) => [n, n]));
const flatten = (s) => Object.assign({}, ...(Array.isArray(s) ? s.flat(Infinity) : [s]).filter(Boolean));
const reactNative = (width) => ({ ...tags(RN), Platform: { OS: 'web' }, useWindowDimensions: () => ({ width }), StyleSheet: { create: (s) => s, flatten }, Linking: { openURL: async () => {} } });
const theme = { colors: { card: '#FFFFFF', line: '#E4DAD2', divider: '#F1E9E2', accentInk: '#006580' }, fonts: {}, radius: { control: 12, card: 16, button: 12 }, focusRing: { room: 12 } };
const PHOTO_HEIGHT = { single: 220, grid: 200, empty: 96 };
const transpile = (file) => ts.transpileModule(fs.readFileSync(file, 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022, esModuleInterop: true },
}).outputText;
/** 소스 모듈을 실행한다 (test-location-consent.cjs 와 같은 방식). stubs 에 없는 '@/...' 모듈은 실제 소스를 다시 불러온다 */
function load(relative, stubs) {
  const file = path.resolve(__dirname, '..', relative);
  const mod = { exports: {} };
  const context = { module: mod, exports: mod.exports, setTimeout, clearTimeout, Error, Promise, Math, Number, Date, Object, Map, Set, Array, String, console, process: { env: {} },
    require(name) {
      if (name === 'react' || name === 'react/jsx-runtime') return require(name);
      if (name in stubs) return stubs[name];
      if (name === './ui' && stubs['@/components/ui']) return stubs['@/components/ui'];
      if (name.startsWith('@/')) {
        const base = 'src/' + name.slice(2);
        for (const ext of ['.ts', '.tsx']) if (fs.existsSync(path.resolve(__dirname, '..', base + ext))) return load(base + ext, stubs);
      }
      if (name.startsWith('./')) { const base = path.join(path.dirname(relative), name); for (const ext of ['.ts', '.tsx']) if (fs.existsSync(path.resolve(__dirname, '..', base + ext))) return load(base + ext, stubs); }
      throw new Error(`stub 없는 모듈: ${name} (from ${relative})`);
    } };
  vm.runInNewContext(transpile(file), context, { filename: file });
  return mod.exports;
}
const flush = () => act(async () => { await Promise.resolve(); await Promise.resolve(); });
/** 문서 순서(깊이 우선)대로 모든 노드. 인덱스가 작을수록 화면에서 위에 있다 */
const ordered = (tree) => tree.root.findAll(() => true);
const indexOf = (tree, predicate) => { const i = ordered(tree).findIndex(predicate); assert.ok(i >= 0, `노드를 찾지 못함: ${predicate}`); return i; };
const hasText = (node, text) => JSON.stringify(node.props.children ?? '').includes(text);
const source = (relative) => fs.readFileSync(path.resolve(__dirname, '..', relative), 'utf8');

(async () => {
  // --- PlaceCardPlaceholder: 1열 3장 / 2열 4장, 글자 없음, 보조기기에서 숨김, 사진 칸 높이는 실제 카드와 같음 -------
  const placeholderSource = source('src/components/place-card-placeholder.tsx');
  assert.match(placeholderSource, /import \{ PHOTO_HEIGHT \} from "@\/components\/place-recommendation"/, '사진 칸 높이는 실제 카드의 PHOTO_HEIGHT 를 그대로 쓴다');
  assert.ok(!/#[0-9A-Fa-f]{3,8}\b/.test(placeholderSource), '색상 코드는 theme 값만 (직접 적지 않음)');
  const { PlaceCardPlaceholder } = load('src/components/place-card-placeholder.tsx', {
    'react-native': reactNative(390), '@/theme': theme, '@/components/place-recommendation': { PlaceRecommendation: 'PlaceRecommendation', PHOTO_HEIGHT },
  });
  let tree;
  await act(() => { tree = create(React.createElement(PlaceCardPlaceholder, { columns: 1 })); });
  const cells = () => tree.root.findAll((n) => n.props.testID === 'place-card-placeholder-cell');
  const wrapper = () => tree.root.find((n) => n.props.testID === 'place-card-placeholder');
  assert.equal(cells().length, 3, '1열은 3장');
  assert.equal(tree.root.findAllByType('Text').length, 0, '자리표시에는 글자가 없다');
  assert.ok(!JSON.stringify(tree.toJSON()).includes('"children":"'), '문자열 자식 없음');
  assert.equal(wrapper().props['aria-hidden'], true);
  assert.equal(wrapper().props.accessibilityElementsHidden, true);
  assert.equal(wrapper().props.importantForAccessibility, 'no-hide-descendants');
  const photoBoxes = () => cells().map((cell) => cell.findAll((n) => n.type === 'View' && flatten(n.props.style).height === (flatten(wrapper().props.style).flexDirection === 'row' ? PHOTO_HEIGHT.grid : PHOTO_HEIGHT.single)));
  assert.ok(photoBoxes().every((boxes) => boxes.length === 1), '각 장에 1열 사진 칸(220px) 하나');
  // 본문 높이: paddingTop 12 + 이름 23 + (gap 4 + 19) × 3 + paddingBottom 14 = 118 → 카드 2 + 220 + 118 = 340px
  const body = cells()[0].findAll((n) => n.type === 'View' && flatten(n.props.style).paddingTop === 12)[0];
  const bodyStyle = flatten(body.props.style);
  const bars = body.children.map((bar) => flatten(bar.props.style).height);
  assert.deepEqual(bars, [23, 19, 19, 19]);
  const bodyHeight = bodyStyle.paddingTop + bodyStyle.paddingBottom + bars.reduce((a, b) => a + b, 0) + bodyStyle.gap * (bars.length - 1);
  assert.equal(bodyHeight, 118, '본문 자리 118px (홈 카드 본문 ≈ 119px)');
  assert.ok(!flatten(wrapper().props.style).flexDirection, '1열은 세로 쌓기');
  await act(() => tree.update(React.createElement(PlaceCardPlaceholder, { columns: 2 })));
  assert.equal(cells().length, 4, '2열은 4장(2×2)');
  assert.equal(flatten(wrapper().props.style).flexDirection, 'row');
  assert.equal(flatten(wrapper().props.style).columnGap, 14, '격자 간격은 화면의 s.grid 와 같은 14');
  assert.ok(cells().every((cell) => flatten(cell.props.style).flexBasis === '48.5%'), '2열 칸 폭은 화면의 s.cell 과 같은 48.5%');
  assert.ok(photoBoxes().every((boxes) => boxes.length === 1), '각 장에 2열 사진 칸(200px) 하나');
  await act(() => tree.update(React.createElement(PlaceCardPlaceholder, { columns: 1, count: 5 })));
  assert.equal(cells().length, 5, 'count 로 장수를 정할 수 있다');
  await act(() => tree.unmount());

  // --- 둘러보기: 불러오는 동안 안내문 아래에 자리표시, '내 취향으로…' 카드와 개인정보 버튼은 그 뒤 (순서 유지) ----------
  let asyncState = { data: null, error: null, loading: true };
  const useAsync = (fn) => { const r = fn(); if (r && r.catch) r.catch(() => {}); return { ...asyncState, reload() {} }; };
  const browseStubs = (width) => ({
    'expo-router': { useLocalSearchParams: () => ({ city: 'seoul', date: '2026-12-20' }), useRouter: () => ({ push() {}, replace() {}, setParams() {} }) },
    'react-native': reactNative(width), '@/theme': theme,
    '@/api': { DEMO: true, today: () => '2026-12-16' }, '@/analytics': { measuredRecommendations: (fn) => fn() },
    '@/components/ui': tags(UI), '@/components/brand-mark': { BrandMark: 'BrandMark' }, '@/components/icons': { BackIcon: 'BackIcon' },
    '@/components/place-recommendation': { PlaceRecommendation: 'PlaceRecommendation', PHOTO_HEIGHT }, '@/components/card-exposure': { CardExposure: 'CardExposure' },
    '@/components/calendar-field': { CalendarField: 'CalendarField' }, '@/components/browse-customization': { BrowseCustomize: 'BrowseCustomize' },
    '@/browse-context': { browseContext: (params, date) => ({ city: params.city, date }), browseDate: (value, fallback) => value ?? fallback, browseAreas: () => [], browseArea: () => ({ id: 'seoul-jongno' }), areaParam: () => undefined },
    '@/browse-pages': { useBrowsePages: (context, first) => ({ items: first?.items ?? [], photoTotal: 0, photoShown: 0, next: 0, loading: false, error: null, load: async () => false }) },
    '@/components/browse-areas': { BrowseAreas: 'BrowseAreas' },
    '@/public-browse': { fetchBrowse: async () => ({ items: [] }) }, '@/shot-guide': { fetchShotEntry: async () => null },
    '@/hooks': { errorMessage: (e) => e.message, useAsync, useDocumentTitle() {} },
    '@/recommendation-regions': { IMPORT_REGIONS: [{ key: 'seoul', name: '서울' }, { key: 'busan', name: '부산' }] },
  });
  const browseSource = source('app/browse.tsx');
  assert.match(browseSource, /import \{ PlaceCardPlaceholder \} from '@\/components\/place-card-placeholder'/);
  for (const [width, expected] of [[390, 3], [1280, 4]]) {
    const browse = load('app/browse.tsx', browseStubs(width));
    asyncState = { data: null, error: null, loading: true };
    await act(() => { tree = create(React.createElement(browse.default)); });
    await flush();
    const placeholderIndex = indexOf(tree, (n) => n.props.testID === 'place-card-placeholder');
    assert.equal(tree.root.findAll((n) => n.props.testID === 'place-card-placeholder-cell').length, expected, `${width}px: 자리표시 ${expected}장`);
    assert.equal(tree.root.findAll((n) => n.props.testID === 'place-card-placeholder').length, 1, '자리표시 묶음 하나');
    const loadingIndex = indexOf(tree, (n) => n.props.accessibilityRole === 'progressbar' && n.props.accessibilityLiveRegion === 'polite');
    const customizeIndex = indexOf(tree, (n) => n.type === 'Body' && hasText(n, '내 취향으로 더 좁혀볼까요?'));
    const privacyIndex = indexOf(tree, (n) => n.type === 'Button' && n.props.title === '개인정보 안내 · 통계 선택');
    assert.ok(loadingIndex < placeholderIndex, '불러오는 중 안내(progressbar) 다음에 자리표시');
    assert.ok(placeholderIndex < customizeIndex && customizeIndex < privacyIndex, '자리표시 → 내 취향 카드 → 개인정보 버튼 순서 유지');
    assert.equal(tree.root.findAllByType('BrowseCustomize').length, 1, '내 취향 카드는 불러오는 동안에도 그대로 (자리만 아래로)');
    // 목록이 도착하면 자리표시가 사라지고 실제 카드가 그 자리에 온다
    asyncState = { data: { items: [{ place_id: 'p1', place_name: '장소', distance_m: 100 }], browse_origin: { label: '서울 종로·북촌' } }, error: null, loading: false };
    await act(() => tree.update(React.createElement(browse.default)));
    await flush();
    assert.equal(tree.root.findAll((n) => n.props.testID === 'place-card-placeholder').length, 0, '목록 도착 뒤 자리표시 없음');
    const cardIndex = indexOf(tree, (n) => n.type === 'PlaceRecommendation');
    assert.ok(cardIndex < indexOf(tree, (n) => n.type === 'Body' && hasText(n, '내 취향으로 더 좁혀볼까요?')), '실제 카드도 내 취향 카드보다 위');
    // 다시 불러올 때(이전 목록 있음)는 자리표시를 겹쳐 그리지 않는다
    asyncState = { ...asyncState, loading: true };
    await act(() => tree.update(React.createElement(browse.default)));
    assert.equal(tree.root.findAll((n) => n.props.testID === 'place-card-placeholder').length, 0, '이전 목록이 있으면 자리표시 없음');
    await act(() => tree.unmount());
  }

  // --- 설정: 프로필이 오기 전 ProfileSummary 와 같은 높이의 자리표시 카드 (묶음들이 밀리지 않게) --------------------
  const settingsStubs = {
    '@/components/analytics-choice': { AnalyticsChoice: 'AnalyticsChoice' },
    'expo-router': { useRouter: () => ({ push() {}, replace() {} }) }, 'react-native': reactNative(390), '@/theme': theme,
    '@/analytics': { analyticsAllowed: async () => false, shotAnalyticsAllowed: async () => false },
    '@/api': { DEMO: true, api: { getProfile: async () => null, session: async () => null } },
    '@/auth/providers': { deleteAccountWithProvider: async () => {}, LoginCancelled: class extends Error {} },
    '@/components/icons': { BackIcon: 'BackIcon' }, '@/components/ui': tags(UI),
    '@/hooks': { errorMessage: (e) => e.message, useAsync, useDocumentTitle() {}, useRefocus() {} },
    '@/state/onboarding': { useOnboarding: () => ({ dispatch() {} }) }, '@/state/sign-out': { signOutTo() {}, takeSignOutRoute() {} },
    '@/components/profile-summary': { ProfileSummary: 'ProfileSummary' }, '@/components/shoot-plan': { SajuSummary: 'SajuSummary' },
  };
  const settings = load('app/settings.tsx', settingsStubs);
  asyncState = { data: null, error: null, loading: true };
  await act(() => { tree = create(React.createElement(settings.default)); });
  await flush();
  const profilePlaceholder = () => tree.root.findAll((n) => n.props.testID === 'settings-profile-placeholder');
  assert.equal(profilePlaceholder().length, 1, '프로필 자리표시 카드 하나');
  assert.equal(profilePlaceholder()[0].type, 'Card', 'ProfileSummary 와 같은 Card 부품');
  assert.equal(profilePlaceholder()[0].findAllByType('ActivityIndicator').length, 1, '불러오는 중 표시는 자리표시 안에');
  // profile-summary.tsx: Card 테두리 1×2 + paddingVertical 12×2 + 헤더 44 + gap 4 + Muted14 22.4 + gap 4 + Muted12 19.2 = 119.6
  const profileCard = source('src/components/profile-summary.tsx');
  assert.match(profileCard, /card: \{ gap: 4, paddingVertical: 12 \}/, '실제 카드 패딩·간격이 바뀌면 자리표시 높이 근거(아래)를 다시 계산한다');
  assert.match(profileCard, /lineHeight: 22/); assert.match(profileCard, /minHeight: 44/); assert.match(profileCard, /<Muted size=\{14\}>/); assert.match(profileCard, /<Muted size=\{12\}>/);
  const expectedInner = 44 + 4 + 14 * 1.6 + 4 + 12 * 1.6;   // Muted 의 lineHeight 는 fontSize × 1.6 (ui.tsx)
  const inner = profilePlaceholder()[0].children[0];
  assert.equal(flatten(profilePlaceholder()[0].props.style).paddingVertical, 12);
  assert.equal(flatten(inner.props.style).height, Number(expectedInner.toFixed(1)), `안쪽 높이 ${expectedInner} → 카드 전체 ${2 + 24 + expectedInner}px`);
  assert.ok(indexOf(tree, (n) => n.props.testID === 'settings-profile-placeholder') < indexOf(tree, (n) => n.props.testID === 'settings-group-type'), '자리표시는 포토 타입 묶음 위(프로필 카드 자리)');
  assert.equal(tree.root.findAllByType('ProfileSummary').length, 0);
  asyncState = { data: { gender: 'female', saju_enabled: false }, error: null, loading: false };
  await act(() => tree.update(React.createElement(settings.default)));
  await flush();
  assert.equal(profilePlaceholder().length, 0, '프로필 도착 뒤 자리표시 없음');
  assert.equal(tree.root.findAllByType('ProfileSummary').length, 1);
  asyncState = { data: null, error: new Error('실패'), loading: false };
  await act(() => tree.update(React.createElement(settings.default)));
  assert.equal(profilePlaceholder().length, 0);
  assert.equal(tree.root.findAllByType('ErrorBox').length, 1, '오류면 지금처럼 ErrorBox');
  await act(() => tree.unmount());

  // --- 홈: 첫 추천을 받는 동안 카드 자리표시, 목록 끝 안내문·'처음으로'는 그 뒤에만 -------------------------------
  const homeStubs = (width) => ({
    '@photospot/client': {}, 'expo-router': { useLocalSearchParams: () => ({}), useRouter: () => ({ push() {}, replace() {} }) },
    'react-native': reactNative(width), '@/theme': theme,
    '@/api': { today: () => '2026-12-16', api: { billing: async () => ({ configured: false }), syncBilling: async () => ({}), sponsorships: async () => null, grantConsent: async () => {},
      getRecommendations: async () => ({ items: [], missing_inputs: [], catalog: null, score_weights: [] }) } },
    '@/components/ui': tags(UI), '@/components/calendar-field': { CalendarField: 'CalendarField' },
    '@/components/place-recommendation': { PlaceRecommendation: 'PlaceRecommendation', PHOTO_HEIGHT },
    '@/components/recommendation-row': { RecommendationRow: 'RecommendationRow' },
    '@/components/score-explanation': { ScoringGuide: 'ScoringGuide' }, '@/components/sponsored-places': { SponsoredPlaces: 'SponsoredPlaces' },
    '@/components/starting-place-picker': { StartingPlacePicker: 'StartingPlacePicker' }, '@/components/start-over': { StartOver: 'StartOver' },
    '@/components/brand-mark': { BrandMark: 'BrandMark' }, '@/components/icons': { HeartIcon: 'HeartIcon', PersonIcon: 'PersonIcon' },
    '@/components/condition-sheet': { ConditionSheet: 'ConditionSheet' },
    '@/hooks': { errorMessage: (e) => e.message, useAsync, useRefocus() {}, useDocumentTitle() {} },
    '@/place-groups': { PLACE_GROUPS: [{ value: 'all', label: '전체' }], placeGroupLabel: () => '전체' },
    '@/current-location': { getCurrentLocation: async () => ({ lat: 0, lng: 0 }) }, '@/local-flags': { readFlag: async () => false, writeFlag: async () => {} },
    '@/analytics': { track: async () => true, measuredRecommendations: (fn) => fn() },
  });
  assert.match(source('app/home.tsx'), /import \{ PlaceCardPlaceholder \} from "@\/components\/place-card-placeholder"/);
  const betaLine = (n) => n.type === 'Muted' && hasText(n, '베타예요');
  for (const [width, expected] of [[390, 3], [1280, 4]]) {
    const home = load('app/home.tsx', homeStubs(width));
    asyncState = { data: null, error: null, loading: true };
    await act(() => { tree = create(React.createElement(home.default)); });
    await flush();
    assert.equal(tree.root.findAll((n) => n.props.testID === 'place-card-placeholder-cell').length, expected, `${width}px: 홈 자리표시 ${expected}장`);
    assert.equal(tree.root.findAll(betaLine).length, 0, '불러오는 동안 목록 끝 안내문 없음');
    assert.equal(tree.root.findAllByType('StartOver').length, 0, "불러오는 동안 '처음으로' 없음");
    assert.equal(tree.root.findAllByType('ActivityIndicator').length, 1, '불러오는 중 표시는 유지');
    // 광고 자리(우선 추천)는 지금처럼 자리표시보다 앞, 배너는 뒤 — 노출 방식·순서 변경 없음
    const sponsored = tree.root.findAllByType('SponsoredPlaces').map((n) => n.props.placement);
    assert.deepEqual(sponsored, ['priority', 'banner']);
    const placeholderIndex = indexOf(tree, (n) => n.props.testID === 'place-card-placeholder');
    assert.ok(indexOf(tree, (n) => n.type === 'SponsoredPlaces' && n.props.placement === 'priority') < placeholderIndex);
    assert.ok(placeholderIndex < indexOf(tree, (n) => n.type === 'SponsoredPlaces' && n.props.placement === 'banner'));
    // 추천 도착: 자리표시 → 실제 카드, 안내문·처음으로가 그 뒤에 그려진다
    asyncState = { data: { items: [{ place_id: 'p1' }, { place_id: 'p2' }], missing_inputs: [], catalog: null, score_weights: [] }, error: null, loading: false };
    await act(() => tree.update(React.createElement(home.default)));
    await flush();
    assert.equal(tree.root.findAll((n) => n.props.testID === 'place-card-placeholder').length, 0, '추천 도착 뒤 자리표시 없음');
    assert.equal(tree.root.findAllByType('RecommendationRow').length, 2);
    assert.equal(tree.root.findAll(betaLine).length, 1, '안내문 한 줄');
    assert.equal(tree.root.findAllByType('StartOver').length, 1);
    assert.ok(indexOf(tree, (n) => n.type === 'RecommendationRow') < indexOf(tree, betaLine) && indexOf(tree, betaLine) < indexOf(tree, (n) => n.type === 'StartOver'), '카드 → 안내문 → 처음으로');
    // 실패해도 안내문·처음으로는 보인다 (빈 화면이 되지 않게)
    asyncState = { data: null, error: new Error('실패'), loading: false };
    await act(() => tree.update(React.createElement(home.default)));
    assert.equal(tree.root.findAllByType('ErrorBox').length, 1);
    assert.equal(tree.root.findAll(betaLine).length, 1);
    assert.equal(tree.root.findAllByType('StartOver').length, 1);
    assert.equal(tree.root.findAll((n) => n.props.testID === 'place-card-placeholder').length, 0);
    await act(() => tree.unmount());
  }
  console.log('Layout placeholders: browse/home card placeholders (1열 3장·2열 4장, 글자 없음, aria-hidden), settings profile placeholder 119.6px, trailing notice/StartOver after data pass.');
})().catch((e) => { console.error(e); process.exitCode = 1; });
