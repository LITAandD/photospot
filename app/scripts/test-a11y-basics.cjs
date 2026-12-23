// 접근성 기본기: 화면마다 브라우저 탭 제목과 1단계 제목이 하나씩 있고, 공용 부품이 영역·초점 테두리를 책임지는지 확인한다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;
const root = path.resolve(__dirname, '..');
const read = relative => fs.readFileSync(path.join(root, relative), 'utf8');
const count = (text, needle) => text.split(needle).length - 1;

// 1. 사용자 화면 목록: _layout(화면이 아님)과 oauth/naver(바로 닫히는 복귀 화면)만 제외한다.
const screens = [];
(function walk(dir) {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) walk(full);
    else if (entry.name.endsWith('.tsx')) screens.push(path.relative(root, full).split(path.sep).join('/'));
  }
})(path.join(root, 'app'));
const userScreens = screens.filter(f => !f.endsWith('_layout.tsx') && f !== 'app/oauth/naver.tsx');
assert.ok(userScreens.length >= 16, `사용자 화면이 16개 이상이어야 하는데 ${userScreens.length}개`);
// 갈림길마다 h1이 하나씩 있어 소스에 headingLevel={1}이 두 번 나오는 화면 (한 번에 하나만 그려진다).
const branchHeadings = {
  'app/diagnosis/[kind].tsx': '질문 / 진단 결과',
  'app/place/[id].tsx': '장소 / 장소를 찾을 수 없어요',
  'app/privacy.tsx': '웹 체험 / 앱 안내',
  'app/today-shot.tsx': '앱 준비 중 / 웹 화면',
};
for (const file of userScreens) {
  const source = read(file);
  // 없는 페이지(+not-found)는 useNoIndex(true, 제목)가 탭 제목도 함께 정한다.
  const titleCalls = count(source, 'useDocumentTitle(') + count(source, 'useNoIndex(true, ');
  assert.equal(titleCalls, 1, `${file}: 탭 제목 훅(useDocumentTitle) 호출이 정확히 하나여야 해요`);
  const h1 = count(source, 'headingLevel={1}');
  assert.equal(h1, branchHeadings[file] ? 2 : 1, `${file}: headingLevel={1} 제목이 ${branchHeadings[file] ? '갈림길마다 하나씩(2개)' : '정확히 하나'}여야 해요`);
  const titles = [...source.matchAll(/(?:useDocumentTitle\(|useNoIndex\(true, )([^;]*)\);/g)].map(m => m[1]);
  assert.ok(titles.length === 1 && titles.every(t => /· 포토스팟|['"`]포토스팟 · /.test(t)), `${file}: 탭 제목은 "화면 이름 · 포토스팟" 형식이어야 해요`);
  assert.ok(/from ['"]@\/hooks['"]/.test(source), `${file}: 탭 제목 훅은 @/hooks에서 가져와야 해요`);
}
// 랜드마크와 초점 테두리는 화면마다 반복하지 않고 공용 부품·레이아웃이 책임진다.
for (const file of userScreens) {
  assert.ok(!read(file).includes('role="main"'), `${file}: role="main"은 Screen 부품이 붙여요`);
}
assert.ok(read('app/_layout.tsx').includes(':focus-visible'), '_layout.tsx가 웹 초점 테두리(:focus-visible)를 넣어야 해요');
// 화면 이동 뒤 초점은 main 영역 맨 앞으로 간다. 그래서 제목 위 버튼(상단 아이콘·이전·건너뛰기)이 main 안, 제목보다 앞에 있어야
// 다음 Tab 한 번에 닿는다 (요청자 결정 2026-12-21 "제목 위 버튼 우선").
const buttonsAboveTitle = {
  'app/home.tsx': 'label="저장한 장소"',
  'app/onboarding/basic.tsx': '<StepHeader',
  'app/onboarding/style.tsx': '<StepHeader',
  'app/onboarding/traits.tsx': '<StepHeader',
};
for (const [file, button] of Object.entries(buttonsAboveTitle)) {
  const source = read(file);
  const [screen, first, h1] = [source.indexOf('<Screen'), source.indexOf(button), source.indexOf('headingLevel={1}')];
  assert.ok(screen >= 0 && screen < first && first < h1, `${file}: ${button}은(는) <Screen> 안, 1단계 제목보다 앞에 있어야 해요`);
}
assert.ok(!/#[0-9A-Fa-f]{3,8}/.test(read('app/_layout.tsx').split('useFocusRingStyles')[1].split('export default')[0]), '초점 테두리 색은 theme.ts 값만 써요');

// 2. 공용 부품을 실제로 그려서 확인한다 (브라우저·네비게이터 없이).
function load(relative, mocks, sandbox = {}) {
  const file = path.join(root, relative);
  const output = ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true,
  } }).outputText;
  const mod = { exports: {} };
  Object.assign(sandbox, { module: mod, exports: mod.exports, console, requestAnimationFrame: fn => fn(), cancelAnimationFrame() {},
    require(name) {
      if (name === 'react') return React;
      if (name in mocks) return mocks[name];
      throw new Error(`Unexpected import: ${name}`);
    } });
  vm.runInNewContext(output, sandbox, { filename: file });
  return mod.exports;
}
const focusEffects = [];
const expoRouter = { Link: 'Link', useRouter: () => ({}), useFocusEffect(effect) { focusEffects.push(effect); } };
const reactNative = { Platform: { OS: 'ios' }, StyleSheet: { create: styles => styles },
  ...Object.fromEntries(['ActivityIndicator', 'Pressable', 'ScrollView', 'Text', 'TextInput', 'View'].map(n => [n, n])) };
const uiSandbox = {};   // ui.tsx가 보는 전역: 웹 흉내를 낼 때 document·MutationObserver를 넣는다
const ui = load('src/components/ui.tsx', { 'expo-router': expoRouter, 'react-native': reactNative,
  'react-native-safe-area-context': { SafeAreaView: 'SafeAreaView' }, '@/theme': { colors: {}, fonts: {}, radius: {}, focusRing: {}, typeScale: { title: 24, body: 15, caption: 13, credit: 12 } } }, uiSandbox);

// 브라우저 없이 초점 이동을 확인하는 작은 DOM: 태그·속성·자식, 초점, 문서 순서대로 다음 Tab 대상 찾기.
class El {
  constructor(tag, attrs = {}, children = [], text = '') {
    Object.assign(this, { tag, attrs: { ...attrs }, children, text, style: {}, parent: null });
    children.forEach(c => { c.parent = this; });
  }
  get id() { return this.attrs.id ?? ''; }
  set id(value) { this.attrs.id = value; }
  getAttribute(name) { return name in this.attrs ? this.attrs[name] : null; }
  setAttribute(name, value) { this.attrs[name] = String(value); }
  hasAttribute(name) { return name in this.attrs; }
  removeAttribute(name) { delete this.attrs[name]; }
  append(child) { child.parent = this; this.children.push(child); }
  *walk() { for (const c of this.children) { yield c; yield* c.walk(); } }
  querySelector(selector) { return [...this.walk()].find(e => e.tag === selector) ?? null; }
  focus() { fakeDom.activeElement = this; }
}
const fakeDom = { activeElement: null };
const nextTab = from => {
  const order = [from, ...from.walk()];
  return order.slice(1).find(e => e.tag === 'button' || (e.hasAttribute('tabindex') && Number(e.getAttribute('tabindex')) >= 0)) ?? null;
};
/** 영역이 읽히는 이름: aria-labelledby가 가리키는 제목 글자, 없으면 aria-label */
const nameOf = el => el.hasAttribute('aria-labelledby')
  ? [...el.walk()].find(e => e.id === el.getAttribute('aria-labelledby'))?.text : el.getAttribute('aria-label');
class FakeObserver {
  constructor(callback) { this.callback = callback; this.connected = false; FakeObserver.last = this; }
  observe() { this.connected = true; }
  disconnect() { this.connected = false; }
}
const hooksSandbox = {};   // 훅이 보는 전역: 여기에 document를 넣고 빼서 웹과 앱을 흉내 낸다
const hooks = load('src/hooks.ts', { 'expo-router': { useFocusEffect(effect) { focusEffects.push(effect); } }, '@photospot/client': { ApiError: class extends Error {} } }, hooksSandbox);

(async () => {
  // Title: headingLevel이 있으면 제목 역할 + 수준, 없으면 평범한 글자.
  let tree;
  await act(() => { tree = create(React.createElement(ui.Title, { headingLevel: 1 }, '내 정보 · 설정')); });
  let text = tree.root.findByType('Text');
  assert.equal(text.props.accessibilityRole, 'header');
  assert.equal(text.props['aria-level'], 1);
  await act(() => tree.update(React.createElement(ui.Title, { headingLevel: 2, size: 20 }, '소제목')));
  text = tree.root.findByType('Text');
  assert.equal(text.props['aria-level'], 2);
  await act(() => tree.update(React.createElement(ui.Title, null, '제목 아님')));
  text = tree.root.findByType('Text');
  assert.equal(text.props.accessibilityRole, undefined);
  assert.equal(text.props['aria-level'], undefined);
  await act(() => tree.unmount());

  // Screen: 본문은 main 영역이고, 앱(iOS)에서는 초점을 건드리지 않는다.
  await act(() => { tree = create(React.createElement(ui.Screen, null, React.createElement('Text', null, '본문'))); });
  const mains = tree.root.findAllByType('View').filter(v => v.props.role === 'main');
  assert.equal(mains.length, 1, 'Screen 본문은 role="main" 하나');
  assert.equal(focusEffects.length, 1, 'Screen은 화면이 보일 때 초점 처리를 등록한다');
  assert.equal(focusEffects[0](), undefined, 'iOS·Android에서는 아무 일도 하지 않는다');
  await act(() => tree.unmount());

  // Screen (웹): 화면 이동 뒤 초점은 main 영역 맨 앞, 읽히는 이름은 화면 제목, 다음 Tab은 제목 위 첫 버튼.
  reactNative.Platform.OS = 'web';
  Object.assign(uiSandbox, { MutationObserver: FakeObserver, document: { title: '' } });
  const renderWebScreen = async (main, title) => {
    focusEffects.length = 0;
    uiSandbox.document.title = title;
    await act(() => { tree = create(React.createElement(ui.Screen, null, React.createElement('Text', null, '본문')),
      { createNodeMock: el => (el.props.role === 'main' ? main : null) }); });
    assert.equal(focusEffects.length, 1);
    return focusEffects[0]();
  };
  const onboardingMain = () => new El('main', {}, [
    new El('nav', {}, [new El('button', { 'aria-label': '이전' }), new El('button', {}, [], '건너뛰기')]),
    new El('h1', {}, [], '기본 정보를 알려주세요'),
    new El('button', {}, [], '다음'),
  ]);
  try {
    // 주소로 처음 연 화면: 초점은 그대로 두고 영역 이름만 붙인다.
    fakeDom.activeElement = null;
    let main = onboardingMain();
    await renderWebScreen(main, '시작하기 · 포토스팟');
    assert.equal(fakeDom.activeElement, null, '처음 연 화면은 초점을 옮기지 않는다');
    assert.equal(main.hasAttribute('tabindex'), false);
    assert.equal(nameOf(main), '기본 정보를 알려주세요', 'main 영역 이름은 1단계 제목');
    await act(() => tree.unmount());

    // 다른 화면에서 넘어옴: 초점은 h1이 아니라 main 자체(맨 앞), 읽는 이름은 제목, 다음 Tab은 '이전'.
    main = onboardingMain();
    const cleanup = await renderWebScreen(main, '기본 정보 · 포토스팟');
    assert.equal(fakeDom.activeElement, main, '화면 이동 뒤 초점은 main 영역 시작점');
    assert.equal(main.getAttribute('tabindex'), '-1', 'main은 Tab 순서에 끼지 않고 초점만 받는다');
    assert.equal(main.style.outline, 'none', '영역 전체에 초점 테두리를 그리지 않는다');
    assert.equal(nameOf(main), '기본 정보를 알려주세요', '스크린리더는 화면 제목을 읽는다');
    assert.equal(main.querySelector('h1').hasAttribute('tabindex'), false, '제목에는 초점을 주지 않는다');
    assert.equal(nextTab(fakeDom.activeElement).getAttribute('aria-label'), '이전', '다음 Tab은 제목 위 첫 버튼');
    assert.equal(typeof cleanup, 'function');
    cleanup();
    await act(() => tree.unmount());

    // 내용이 늦게 그려지는 화면(장소 상세): 바로 main에 초점 + 탭 제목으로 이름, 제목이 그려지면 그 제목으로 바꾼다.
    main = new El('main', {}, [new El('button', {}, [], '추천 목록으로')]);
    const stop = await renderWebScreen(main, '장소 정보 · 포토스팟');
    assert.equal(fakeDom.activeElement, main);
    assert.equal(nameOf(main), '장소 정보', '제목이 아직 없으면 탭 제목에서 " · 포토스팟"을 뗀 이름');
    assert.equal(nextTab(main).text, '추천 목록으로');
    const observer = FakeObserver.last;
    assert.ok(observer && observer.connected, '제목이 그려지기를 기다린다');
    main.append(new El('h1', {}, [], '인왕산수성동계곡'));
    observer.callback([]);
    assert.equal(nameOf(main), '인왕산수성동계곡', '제목이 그려지면 영역 이름이 그 제목이 된다');
    assert.equal(main.hasAttribute('aria-label'), false);
    assert.equal(observer.connected, false, '제목을 찾으면 그만 지켜본다');
    stop();
    await act(() => tree.unmount());
  } finally {
    reactNative.Platform.OS = 'ios';
    delete uiSandbox.MutationObserver;
    delete uiSandbox.document;
  }

  // StepHeader: 단계 이동은 navigation 영역.
  await act(() => { tree = create(React.createElement(ui.StepHeader, { step: 1, total: 3, backHref: '/' })); });
  const navs = tree.root.findAllByType('View').filter(v => v.props.role === 'navigation');
  assert.equal(navs.length, 1);
  assert.ok(navs[0].props.accessibilityLabel.includes('1 / 3'));
  await act(() => tree.unmount());

  // useDocumentTitle: 웹에서는 탭 제목을 바꾸고, document가 없는 앱에서는 조용히 넘어간다.
  focusEffects.length = 0;
  function Probe({ title }) { hooks.useDocumentTitle(title); return null; }
  await act(() => { tree = create(React.createElement(Probe, { title: '저장한 장소 · 포토스팟' })); });
  assert.equal(focusEffects.length, 1);
  assert.doesNotThrow(() => focusEffects[0](), 'document가 없으면 그냥 넘어간다');
  const fakeDocument = { title: '포토스팟' };
  hooksSandbox.document = fakeDocument;
  try {
    focusEffects[0]();
    assert.equal(fakeDocument.title, '저장한 장소 · 포토스팟');
    await act(() => tree.update(React.createElement(Probe, { title: '내 정보 · 설정 · 포토스팟' })));
    focusEffects.at(-1)();
    assert.equal(fakeDocument.title, '내 정보 · 설정 · 포토스팟');
  } finally { delete hooksSandbox.document; }
  await act(() => tree.unmount());
  console.log(`A11y basics passed: ${userScreens.length} screens with one tab title and one level-1 heading, main/navigation landmarks, focus to main start after navigation (next Tab = first top button), focus ring and document title hook.`);
})().catch(error => { console.error(error); process.exitCode = 1; });
