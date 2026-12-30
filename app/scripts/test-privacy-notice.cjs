// 개인정보 안내 화면의 처리방침 개정 공지: 시행일 전날(한국 시간)까지 맨 위에 있고 시행일 0시부터 사라진다. 웹 체험·앱 두 갈래 모두.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;
const root = path.resolve(__dirname, '..');
const read = file => fs.readFileSync(path.join(root, file), 'utf8');
const tags = names => Object.fromEntries(names.map(name => [name, name]));
function load(file, stubs, env = {}) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(read(file), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.ReactJSX, esModuleInterop: true } }).outputText,
    { module: mod, exports: mod.exports, process: { env }, require: name => { if (name === 'react' || name === 'react/jsx-runtime') return require(name); if (name in stubs) return stubs[name]; throw Error(name); } });
  return mod.exports;
}
/** 앱·웹의 today()를 그대로 꺼내 시계만 바꾼다 */
function todayAt(file, instant) {
  const source = /export const today = (.+?);/.exec(read(file))[1];
  return vm.runInNewContext(`(${source})`, { Date: class extends Date { constructor(...args) { super(...args); } static now() { return Date.parse(instant); } } });
}

const opened = [];
function screen(DEMO, api, instant, { url = '/policies/privacy.html', fails = false } = {}) {
  const links = load('src/components/address-link.tsx', { 'react-native': { Pressable: 'Pressable', Platform: { OS: DEMO ? 'web' : 'ios' } } });
  const Privacy = load('app/privacy.tsx', {
    'expo-router': { useRouter: () => ({ canGoBack: () => true, back() {}, replace() {} }) },
    'react-native': { Linking: { openURL: async to => { if (fails) throw Error('blocked'); opened.push(to); } } },
    '@/components/analytics-choice': { AnalyticsChoice: 'AnalyticsChoice' }, '@/components/address-link': links,
    '@/components/ui': tags(['Body', 'Button', 'Card', 'ErrorBox', 'Muted', 'Screen', 'Title']),
    '@/api': { DEMO, today: todayAt(api, instant) }, '@/hooks': { useDocumentTitle() {} },
    '@/policy-links': load('src/policy-links.ts', {}, { EXPO_PUBLIC_PRIVACY_URL: url }),
  }).default;
  let tree;
  act(() => { tree = create(React.createElement(Privacy)); });
  return tree;
}
const text = node => typeof node === 'string' ? node : node.children.map(text).join('');
const notice = tree => tree.root.findAll(node => node.type === 'Card' && node.props.testID === 'privacy-revision');

(async () => {
  for (const [DEMO, api] of [[true, 'src/api.web.ts'], [false, 'src/api.ts']]) {
    const name = DEMO ? '웹 체험' : '앱';
    const last = screen(DEMO, api, '2027-01-10T23:59:59+09:00');
    assert.equal(notice(last).length, 1, `${name}: 1월 10일 자정 직전까지 보인다`);
    const children = last.root.findByType('Screen').children;
    assert.equal(children[0].type, 'Title');
    assert.equal(children[1].findByType('Card').props.testID, 'privacy-revision', `${name}: 제목 바로 아래, 다른 안내보다 먼저`);
    const words = text(notice(last)[0]);
    for (const part of ['개인정보 처리방침 개정 안내', '지점 운영자 제출 사진의 수집 항목·목적·보유 기간·위탁·국외 이전·파기·권리 행사 방법이 추가돼요.', '2027년 1월 11일', '전문 보기']) assert.ok(words.includes(part), `${name}: ${part}`);
    const first = screen(DEMO, api, '2027-01-11T00:00:00+09:00');
    assert.equal(notice(first).length, 0, `${name}: 1월 11일 0시부터 숨는다`);
    assert.equal(first.root.findAllByType('Card').length, last.root.findAllByType('Card').length - 1, `${name}: 다른 안내는 그대로`);
    assert.equal(notice(screen(DEMO, api, '2026-12-30T09:00:00+09:00')).length, 1);
    assert.equal(notice(screen(DEMO, api, '2027-06-01T09:00:00+09:00')).length, 0);

    const target = DEMO ? '/policies/privacy.html' : 'https://photospot.app/policies/privacy.html';
    const press = tree => act(async () => { await notice(tree)[0].findByType('Pressable').props.onPress({ preventDefault() {} }); });
    opened.length = 0;
    await press(screen(DEMO, api, '2027-01-04T09:00:00+09:00', { url: target }));
    assert.deepEqual(opened, [target], `${name}: 처리방침 전문을 한 번 연다`);
    const blocked = screen(DEMO, api, '2027-01-04T09:00:00+09:00', { url: target, fails: true });
    await press(blocked);
    assert.match(blocked.root.findByType('ErrorBox').props.message, /문서를 열지 못했어요/);
  }
  console.log('Privacy notice: first card through Jan 10 KST, gone from Jan 11 00:00 KST, web and app, opens the policy once.');
})().catch(error => { console.error(error); process.exitCode = 1; });
