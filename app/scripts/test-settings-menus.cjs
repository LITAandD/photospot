// 설정 메뉴와 홈 Plus 안내 노출 (2026-12-27 결정 39): 배포한 웹에서는 SNS 계정 연결·후원/Plus·운영 관리로 가는 입구를 숨기고, 설치형 앱과 PC 체험에는 그대로 둔다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;
const source = (file) => fs.readFileSync(path.resolve(__dirname, '../..', file), 'utf8');
function load(file, modules, globals = {}, fallback = (name) => { throw Error(name); }) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(source(file), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText,
    { module: mod, exports: mod.exports, __DEV__: false, ...globals, require: (name) => { if (name === 'react') return React; return name in modules ? modules[name] : fallback(name); } });
  return mod.exports;
}

// 1. 어떤 빌드가 '배포한 웹'인가. 구분하는 값(EXPO_PUBLIC_DEV_LOGIN)이 빠지면 숨기는 쪽이다
const client = { PhotoSpotClient: class {} };
const web = (env) => load('app/src/api.web.ts', { '@photospot/client': client, './web-token-store': { createWebTokenStore: () => ({}) }, './state/auth-session': { observableTokens: (s) => s }, './demo/fetch': { demoFetch() {} } }, { process: { env } }).PUBLIC_WEB;
assert.equal(web({ EXPO_PUBLIC_DEMO: '1', EXPO_PUBLIC_DEV_LOGIN: '0' }), true, '배포 빌드');
assert.equal(web({ EXPO_PUBLIC_DEMO: '1' }), true, '값이 없으면 숨긴다');
assert.equal(web({ EXPO_PUBLIC_DEMO: '1', EXPO_PUBLIC_DEV_LOGIN: '' }), true, '빈 값도 숨긴다');
assert.equal(web({ EXPO_PUBLIC_DEMO: '1', EXPO_PUBLIC_DEV_LOGIN: '1' }), false, 'PC 체험에서만 켠다');
const native = (env) => load('app/src/api.ts', { '@photospot/client': client, 'expo-secure-store': {}, 'expo-constants': { __esModule: true, default: {} }, 'react-native': { Platform: { OS: 'ios' } }, './state/auth-session': { observableTokens: (s) => s } }, { process: { env } }).PUBLIC_WEB;
for (const env of [{}, { EXPO_PUBLIC_DEMO: '1' }, { EXPO_PUBLIC_DEV_LOGIN: '0' }]) assert.equal(native(env), false, '설치형 앱은 환경 값과 상관없이 그대로');
assert.match(source('scripts/build-web-preview.cjs'), /EXPO_PUBLIC_DEV_LOGIN: '0'/, '운영 빌드가 값을 끈다');
assert.match(source('app/scripts/start-demo.cjs'), /EXPO_PUBLIC_DEV_LOGIN: "1"/, 'npm run demo 가 값을 켠다');

// 2. 설정 화면의 행
const tags = (...names) => Object.fromEntries(names.map((name) => [name, name]));
// 이 검사는 메뉴 행만 본다. 화면에 다른 부품(@/components/…)이 더해져도 이름표로 대신해 메뉴와 상관없는 변경에 깨지지 않게 한다
const anyComponent = (name) => {
  if (!name.startsWith('@/components/')) throw Error(name);
  return new Proxy({}, { get: (_, key) => /^use[A-Z]/.test(String(key)) ? () => ({}) : String(key) });
};
async function rows(flags) {
  const calls = [{ data: { saju_enabled: false }, loading: false, error: null, reload() {} }, { data: { is_admin: true }, loading: false, error: null, reload() {} }];
  let call = 0;
  const { default: Settings } = load('app/app/settings.tsx', {
    'expo-router': { useRouter: () => ({ push() {}, replace() {} }) }, 'react-native': { ...tags('ActivityIndicator', 'Text', 'View'), StyleSheet: { create: (s) => s } },
    '@/theme': { colors: {}, fonts: {}, radius: {} }, '@/api': { api: {}, ...flags }, '@/analytics': { analyticsAllowed: async () => false, shotAnalyticsAllowed: async () => false },
    '@/auth/providers': { deleteAccountWithProvider: async () => {}, LoginCancelled: class extends Error {} },
    '@/components/ui': { ...tags('Body', 'Button', 'Card', 'ErrorBox', 'IconButton', 'ListRow', 'Muted', 'Screen', 'Title'), EDGE_RING: {} },
    '@/hooks': { errorMessage: (e) => e.message, useAsync: () => calls[call++ % 2], useDocumentTitle() {}, useRefocus() {} },
    '@/state/onboarding': { useOnboarding: () => ({ dispatch() {} }) }, '@/state/sign-out': { signOutTo() {}, takeSignOutRoute() {} },
  }, {}, anyComponent);
  let tree;
  await act(async () => { tree = create(React.createElement(Settings)); });
  const group = tree.root.findByProps({ testID: 'settings-group-account' });
  const result = { titles: group.findAllByType('ListRow').map((n) => n.props.title), dividers: group.findAllByType('View').length - 1, all: tree.root.findAllByType('ListRow').map((n) => n.props.href).filter(Boolean) };
  await act(async () => tree.unmount());
  return result;
}

// 3. 홈 '촬영일 · 반경' 칸의 Plus 안내. 조건 칸의 내용만 꺼내 그린다
async function plusBlock(flags, premium = false, count = 3) {
  const data = { items: Array.from({ length: count }, (_, i) => ({ place_id: `p${i}` })), missing_inputs: [], catalog: null, score_weights: [] };
  let call = 0;   // useAsync 순서: 구매 상태 → 추천 → 광고
  const results = [{ premium }, data, null];
  const { default: Home } = load('app/app/home.tsx', {
    'expo-router': { useLocalSearchParams: () => ({}), useRouter: () => ({ push() {}, replace() {} }) }, '@photospot/client': {},
    'react-native': { ...tags('ActivityIndicator', 'Pressable', 'ScrollView', 'Text', 'View'), Linking: {}, StyleSheet: { create: (s) => s }, useWindowDimensions: () => ({ width: 390 }) },
    '@/api': { api: {}, today: () => '2026-12-27', ...flags }, '@/theme': { colors: {}, fonts: {}, focusRing: { room: 5 } },
    '@/hooks': { errorMessage: (e) => e.message, useAsync: () => ({ data: results[call++ % 3], loading: false, error: null, reload() {} }), useDocumentTitle() {}, useRefocus() {} },
    '@/place-groups': { PLACE_GROUPS: [], placeGroupLabel: () => '전체' }, '@/local-flags': { readFlag: async () => false, writeFlag: async () => {} },
    '@/browse-context': { browseArea: () => null, browseContext: () => null, browseHref: () => '/browse' }, '@/current-location': {}, '@/analytics': {},
    '@/recommendation-regions': { DEFAULT_PHOTO_READY_AREA: {}, nearestSupportedPreset: () => null, SUPPORTED_REGIONS: '' },
    '@/starting-place': { INITIAL_STARTING_PLACE: { place: { lat: 1, lng: 1, label: '서울' } }, createStartingPlace: () => ({ dispose() {}, locate() {}, select() {} }) },
  }, {}, anyComponent);
  let tree, sheet;
  await act(async () => { tree = create(React.createElement(Home)); });
  const content = tree.root.findByType('ConditionSheet').props.items.find((item) => item.key === 'when').content;
  await act(async () => { sheet = create(content); });
  const text = JSON.stringify(sheet.toJSON());
  const result = { title: text.includes('Plus · 더 세밀하게 찾기'), pitch: text.includes('광고 없는 추천'), button: sheet.root.findAllByType('Button').some((n) => n.props.title === 'Plus 살펴보기'), filter: text.includes('사진 있는 장소만'), radius: text.includes('검색 반경') };
  await act(async () => { sheet.unmount(); tree.unmount(); });
  return result;
}
(async () => {
  const deployed = await rows({ DEMO: true, PUBLIC_WEB: true });
  assert.deepEqual(deployed.titles, ['의견 메모 · 브라우저에 저장']);
  assert.equal(deployed.dividers, 0, '한 줄만 남으면 구분선도 없다');
  assert.deepEqual(deployed.all, ['/result', '/feedback', '/privacy'], '다른 메뉴는 그대로');
  const demo = await rows({ DEMO: true, PUBLIC_WEB: false });
  assert.deepEqual(demo.titles, ['SNS 계정 연결', '개발자 후원 · 포토스팟 Plus', '의견 메모 · 브라우저에 저장', '운영 관리 미리보기']);
  assert.equal(demo.dividers, 3);
  const app = await rows({ DEMO: false, PUBLIC_WEB: false });
  assert.deepEqual(app.titles, ['SNS 계정 연결', '개발자 후원 · 포토스팟 Plus', '의견 보내기 · 내 피드백', '운영 관리']);
  const pitch = { title: true, pitch: true, button: true, filter: false, radius: true };
  assert.deepEqual(await plusBlock({ PUBLIC_WEB: true }), { title: false, pitch: false, button: false, filter: false, radius: true }, '배포한 웹: 버튼과 함께 제목·설명도 남기지 않는다');
  assert.deepEqual(await plusBlock({ PUBLIC_WEB: false }), pitch, '설치형 앱·PC 체험은 그대로');
  assert.equal((await plusBlock({ PUBLIC_WEB: false }, false, 2)).button, false, '추천이 셋보다 적으면 안내하지 않는 것도 그대로');
  assert.deepEqual(await plusBlock({ PUBLIC_WEB: true }, true), { title: true, pitch: false, button: false, filter: true, radius: true }, 'Plus 이용자의 필터는 어디서나 그대로');
  // 숨긴 세 화면으로 가는 입구는 위에서 확인한 두 화면뿐이다. 새로 만들면 배포한 웹에서도 보일지 정하고 여기에 더한다
  const sources = (dir) => fs.readdirSync(path.resolve(__dirname, '..', dir), { withFileTypes: true }).flatMap((e) => e.isDirectory() ? sources(`${dir}/${e.name}`) : /\.tsx?$/.test(e.name) ? [`${dir}/${e.name}`] : []);
  assert.deepEqual([...sources('app'), ...sources('src')].filter((file) => /['"`]\/(support|accounts|admin)\b/.test(source(`app/${file}`))).sort(), ['app/home.tsx', 'app/settings.tsx']);
  for (const file of ['accounts', 'support', 'admin']) assert.ok(fs.existsSync(path.resolve(__dirname, `../app/${file}.tsx`)), `${file} 화면 파일은 남긴다`);
  console.log('Settings menus and home Plus pitch: hidden on the deployed web (and when the flag is missing), unchanged in the installed app and local demo.');
})().catch((e) => { console.error(e); process.exit(1); });
