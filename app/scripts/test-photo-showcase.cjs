// 대문 사진(PhotoShowcase, 성능 D안): 피아크 사진은 화면 폭 600px 미만이면 780×520 축소본, 그 이상이면 1400×934 원본을 쓴다.
// 두 파일 모두 모듈 최상위의 정적 require 로 불러야 Metro 가 에셋을 내보낸다. 출처·이용 조건 문구와 출처 링크는 그대로여야 한다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const FULL = '../../assets/photography/p-ark-interior.webp';
const SMALL = '../../assets/photography/p-ark-interior-780.webp';
const MOMOS = '../../assets/photography/momos-window.webp';
const file = path.resolve(__dirname, '../src/components/photo-showcase.tsx');
const source = fs.readFileSync(file, 'utf8');

// --- 정적 require: 두 피아크 파일 모두 모듈 최상위에서 한 번씩 ----------------------------------------
for (const asset of [FULL, SMALL, MOMOS]) {
  assert.ok(fs.existsSync(path.resolve(path.dirname(file), asset)), `에셋 파일 존재: ${asset}`);
  const uses = source.split(`require('${asset}')`).length - 1;
  assert.equal(uses, 1, `${asset} 는 정적 require 한 번`);
}
assert.match(source, /^const P_ARK_FULL = require\('\.\.\/\.\.\/assets\/photography\/p-ark-interior\.webp'\);$/m, '원본 require 는 모듈 최상위');
assert.match(source, /^const P_ARK_SMALL = require\('\.\.\/\.\.\/assets\/photography\/p-ark-interior-780\.webp'\);$/m, '축소본 require 는 모듈 최상위');

// --- 렌더 검사: 폭에 따라 한 파일만 쓴다 ------------------------------------------------------------
let width = 390;
const requiredAssets = [];
function load(relative, modules) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src', relative), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, { module: mod, exports: mod.exports, require: name => {
    if (name === 'react') return React;
    if (name in modules) return modules[name];
    if (name.endsWith('.webp')) { requiredAssets.push(name); return { uri: name }; }
    throw Error(name);
  }});
  return mod.exports;
}
const theme = load('theme.ts', { 'react-native': { Platform: { OS: 'web' } } });
const opened = [];
const { PhotoShowcase } = load('components/photo-showcase.tsx', {
  'react-native': { Image: 'Image', Pressable: 'Pressable', Text: 'Text', View: 'View', StyleSheet: { create: (s) => s, absoluteFillObject: {} },
    Linking: { openURL: async (url) => { opened.push(url); } }, useWindowDimensions: () => ({ width, height: 800 }) },
  '@/theme': theme,
  '@/components/address-link': load('components/address-link.tsx', { 'react-native': { Pressable: 'Pressable', Platform: { OS: 'web' } } }),
});
assert.deepEqual(requiredAssets.sort(), [SMALL, FULL].sort(), '모듈을 불러오면 피아크 두 파일이 모두 require 된다 (모모스는 기존대로 렌더 시 인라인 require)');

const flat = (style) => [].concat(style).flat(Infinity).filter(Boolean).reduce((a, b) => ({ ...a, ...b }), {});
const text = (tree) => tree.root.findAllByType('Text').map(n => [].concat(n.props.children).join('')).join('\n');
const images = (tree) => tree.root.findAllByType('Image');
const pArk = (tree) => images(tree).find(n => n.props.accessibilityLabel === '피아크의 바다를 향한 창과 계단식 실내 공간');

const cases = [[390, SMALL], [599, SMALL], [600, FULL], [1280, FULL]];
for (const [w, expected] of cases) {
  width = w;
  for (const compact of [false, true]) {
    let tree;
    act(() => { tree = create(React.createElement(PhotoShowcase, { compact, height: compact ? 150 : 260 })); });
    const main = pArk(tree);
    assert.ok(main, `폭 ${w}: 피아크 사진과 읽어줄 이름이 있다`);
    assert.equal(main.props.source.uri, expected, `폭 ${w} (compact=${compact}): 피아크 파일`);
    assert.equal(main.props.resizeMode, 'cover');
    const pArkImages = images(tree).filter(n => n.props.source.uri.includes('p-ark-interior'));
    assert.equal(pArkImages.length, 1, `폭 ${w}: 피아크 사진은 한 장만 그린다 (두 파일 동시 요청 없음)`);
    const momos = images(tree).find(n => n.props.source.uri === MOMOS);
    if (compact) assert.equal(momos, undefined, 'compact 는 모모스 사진 없음');
    else {
      assert.equal(momos.props.accessibilityLabel, '모모스 영도 카페의 창가 좌석과 항구 풍경');
      assert.ok(text(tree).includes('빛이 머무는 곳') && text(tree).includes('부산 · 모모스 영도'));
    }
    // 캡션·출처·이용 조건 문구는 그대로
    const t = text(tree);
    for (const needle of ['공간의 선을 따라', '부산 · 피아크', '사진: 부산관광공사 글로벌마케팅팀 · 하이픈그룹 (2024)', '공공누리 제1유형 · 화면에 맞춰 크롭', '피아크 출처 ↗', '이용 조건 ↗']) {
      assert.ok(t.includes(needle), `폭 ${w} (compact=${compact}): 문구 유지 "${needle}"`);
    }
    // 출처 링크: 피아크·(모모스)·이용 조건
    const links = tree.root.findAll(n => n.type === 'Pressable' && n.props.accessibilityRole === 'link');
    assert.deepEqual(links.map(n => n.props.accessibilityLabel), compact ? ['피아크 사진 출처', undefined] : ['피아크 사진 출처', '모모스 사진 출처', undefined]);
    assert.ok(links.every(n => flat(n.props.style).minHeight >= 44), '출처 링크 터치 영역 44px 이상');
    opened.length = 0;
    for (const link of links) act(() => link.props.onPress({ preventDefault() {} }));
    assert.deepEqual(links.map(n => n.props.href), opened, '링크의 주소와 여는 주소가 같다 (주소가 있어야 키보드 Enter로 열린다)');
    assert.deepEqual(opened, compact
      ? ['https://www.visitbusan.net/archive/dataSearch/view.nm?dataSid=METADATA015272', 'https://www.kogl.or.kr/info/licenseType1.do']
      : ['https://www.visitbusan.net/archive/dataSearch/view.nm?dataSid=METADATA015272', 'https://www.visitbusan.net/archive/dataSearch/view.nm?dataSid=METADATA013508', 'https://www.kogl.or.kr/info/licenseType1.do']);
    act(() => tree.unmount());
  }
}

// 폭이 600 경계를 넘어 바뀌면 다른 파일로 바뀐다 (리사이즈 후 한 장만)
width = 390;
let tree;
act(() => { tree = create(React.createElement(PhotoShowcase, { height: 260 })); });
assert.equal(pArk(tree).props.source.uri, SMALL);
width = 1280;
act(() => tree.update(React.createElement(PhotoShowcase, { height: 430 })));
assert.equal(pArk(tree).props.source.uri, FULL);
assert.equal(images(tree).filter(n => n.props.source.uri.includes('p-ark-interior')).length, 1);
act(() => tree.unmount());

console.log('photo-showcase: 피아크 사진 폭별 파일 선택·출처 표기 검사 통과');
