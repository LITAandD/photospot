// 설정·홈·저장 초점 테두리 (2026-12-23): 키보드로 온 버튼·줄·칩·카드의 테두리가 네 변 모두 보인다.
// - 넘치는 부분을 자르는 카드 안의 줄은 안쪽에, 화면 맨 위 버튼은 가장자리 안쪽에 그린다.
// - 칩과 저장 카드는 바깥 테두리를 그대로 쓰고, 자르는 스크롤 영역이 키보드 초점이 있는 동안만 좌우로 넓어진다. 내용은 움직이지 않는다.
// - 화면 끝에 걸친 버튼으로 Tab 하면 테두리까지 보일 만큼 스크롤한다. 마우스·터치·화면 이동의 스크롤은 전과 같다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const read = (file) => fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8');
function loadTs(file, modules) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(read(file), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, { module: mod, exports: mod.exports, require: (name) => {
    if (name === 'react') return React;
    if (name in modules) return modules[name];
    throw Error(name);
  } });
  return mod.exports;
}
const theme = loadTs('src/theme.ts', { 'react-native': { Platform: { OS: 'web' } } });
const { focusRing } = theme;
const reach = focusRing.offset + focusRing.width;   // 버튼 끝에서 바깥 테두리의 바깥 변까지
const tags = (...names) => Object.fromEntries(names.map((n) => [n, n]));
const uiFor = (OS, width = 390) => loadTs('src/components/ui.tsx', {
  'react-native': { ...tags('ActivityIndicator', 'Pressable', 'ScrollView', 'Text', 'TextInput', 'View'), Platform: { OS }, useWindowDimensions: () => ({ width }),
    StyleSheet: { create: (s) => s, flatten: (s) => Object.assign({}, ...[].concat(s).flat(Infinity).filter(Boolean)) } },
  'expo-router': { Link: 'Link', useRouter: () => ({}), useFocusEffect() {} }, 'react-native-safe-area-context': { SafeAreaView: 'SafeAreaView' }, '@/theme': theme,
});
const ui = uiFor('web');

// 1. 전역 규칙: 실제 _layout 의 글자를 theme 값으로 채워 읽는다
const template = read('app/_layout.tsx').match(/style\.textContent = (`[^`]*`);/)[1];
const css = vm.runInNewContext(template, { focusRing });
const rules = Object.fromEntries([...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => [m[1].trim(),
  Object.fromEntries(m[2].split(';').filter(Boolean).map((d) => d.split(/:(.*)/s).slice(0, 2)))]));
assert.deepEqual(rules[':focus-visible'], { outline: `${focusRing.width}px solid ${focusRing.color}`, 'outline-offset': `${focusRing.offset}px` }, '테두리 모양은 그대로');
for (const selector of Object.keys(rules)) assert.ok(selector.includes(':focus-visible'), `${selector}: 키보드 초점이 없을 때 적용되는 규칙은 두지 않는다`);
const marginRule = Object.entries(rules).find(([, body]) => 'scroll-margin' in body);
assert.ok(marginRule, '화면 끝에 걸친 버튼으로 Tab 하면 테두리까지 보이게 스크롤한다');
assert.ok(parseFloat(marginRule[1]['scroll-margin']) >= reach);
const excluded = marginRule[0].match(/^:focus-visible:not\((.+)\)$/)[1].split(',');
assert.ok(excluded.includes('input') && excluded.includes('textarea'), '마우스로 눌러도 :focus-visible 인 입력칸은 빼서 마우스 스크롤을 바꾸지 않는다');
assert.ok(excluded.includes('[tabindex="-1"]'), '화면 이동 뒤 초점을 받는 main 과 결과 영역은 스크롤 위치가 그대로다');
const box = rules['[data-ring-room]:has(:focus-visible)'];
const inner = rules['[data-ring-room]:has(:focus-visible)>*'];
for (const side of ['left', 'right']) {
  assert.ok(parseFloat(inner[`padding-${side}`]) >= reach);
  assert.equal(parseFloat(box[`margin-${side}`]) + parseFloat(inner[`padding-${side}`]), 0, '넓힌 만큼 안쪽 여백을 둬 내용이 움직이지 않는다');
}
assert.deepEqual([Object.keys(box).length, Object.keys(inner).length], [2, 2], '위아래와 다른 모양은 건드리지 않는다');

// 2. ui.tsx 의 값: 자리만 정하고 선·색은 넣지 않는다 (넣으면 마우스·터치에도 보인다)
assert.equal(JSON.stringify(ui.INSET_RING), JSON.stringify({ outlineOffset: focusRing.insetOffset }));
assert.equal(JSON.stringify(ui.EDGE_RING), JSON.stringify({ outlineOffset: focusRing.edgeOffset }));
assert.ok(focusRing.edgeOffset + focusRing.width <= 0, '테두리 바깥 변이 버튼 밖으로 나가지 않는다');
assert.equal(JSON.stringify(ui.RING_ROOM), JSON.stringify({ dataSet: { ringRoom: '' } }), 'react-native-web 이 data-ring-room 으로 옮긴다');

// 3. 가로 줄: 키보드 초점일 때만 다 보이게 넘긴다. 마우스·터치·앱은 그대로
const chip = (keyboard) => { const calls = []; return { calls, matches: (q) => { assert.equal(q, ':focus-visible'); return keyboard; }, scrollIntoView: (o) => calls.push(o) }; };
for (const [os, keyboard, times] of [['web', true, 1], ['web', false, 0], ['ios', true, 0]]) {
  const target = chip(keyboard);
  uiFor(os).revealKeyboardFocus({ target });
  assert.equal(target.calls.length, times, `${os} 키보드=${keyboard}`);
  if (times) assert.equal(JSON.stringify(target.calls[0]), '{"block":"nearest","inline":"nearest"}');
}

// 4. 홈 조건 줄: 390px(가로)·320px(세로) 모두 두 칸이 안쪽 테두리를 받고, 글자에 닿지 않는다
for (const width of [390, 320]) for (const open of [null, 'place']) {
  const { ConditionSheet } = loadTs('src/components/condition-sheet.tsx', {
    'react-native': { ...tags('Pressable', 'Text', 'View'), StyleSheet: { create: (s) => s }, useWindowDimensions: () => ({ width }) },
    './icons': { ChevronIcon: 'Chevron' }, '@/theme': theme, '@/components/ui': ui,
  });
  let tree;
  act(() => { tree = create(React.createElement(ConditionSheet, { open, onToggle() {}, items: ['place', 'when'].map((key) => ({ key, label: key, value: key, content: null })) })); });
  const cells = tree.root.findAllByType('Pressable');
  assert.equal(cells.length, 2);
  for (const cell of cells) for (const pressed of [true, false]) {
    const parts = [].concat(cell.props.style({ pressed })).filter(Boolean);
    assert.equal(parts.filter((part) => 'outlineOffset' in part).length, 1);
    assert.ok(parts.includes(ui.INSET_RING), `${width}px: 조건 칸은 안쪽 테두리를 인라인으로 받는다`);
    assert.ok(Object.assign({}, ...parts).paddingHorizontal >= -focusRing.insetOffset, '테두리가 글자보다 바깥에 있다');
  }
  act(() => tree.unmount());
}

// 5. 화면: 상단 뒤로가기는 가장자리 안쪽, 저장 목록과 홈 칩 줄은 키보드 초점 자리를 받는다
for (const file of ['app/settings.tsx', 'app/saved.tsx']) {
  const back = read(file).match(/<IconButton label="추천 목록으로"[^]*?<\/IconButton>/)[0];
  assert.match(back, /style=\{\{ marginLeft: -10, \.\.\.EDGE_RING \}\}/, `${file}: 뒤로가기 테두리`);
}
assert.match(read('app/saved.tsx'), /<FlatList \{\.\.\.RING_ROOM\} /, '저장 목록');
assert.ok(focusRing.room >= 10, '목록 왼쪽으로 10px 나온 뒤로가기 버튼도 넓힌 자리 안에 든다');
const home = read('app/home.tsx');
const strips = home.match(/<ScrollView [^>]*horizontal[^>]*>/g);
assert.equal(strips.length, 1);
assert.match(strips[0], /\{\.\.\.RING_ROOM\} onFocus=\{revealKeyboardFocus\}/, '홈 칩 줄');
const number = (name) => vm.runInNewContext(strips[0].match(new RegExp(`${name}: ([^,}]+)`))[1], { focusRing });
assert.ok(number('paddingVertical') >= reach, '칩 위아래에 테두리 자리가 있다');
assert.equal(number('paddingVertical') + number('marginVertical'), 2, '칩 줄과 위아래 간격은 전과 같다');
console.log('Screen focus rings: inset rows and cells, edge ring on back buttons, room for chips and saved cards only on keyboard focus, no scroll change for mouse, touch or screen moves.');
