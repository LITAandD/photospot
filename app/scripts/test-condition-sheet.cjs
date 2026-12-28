// 홈 조건 줄(ConditionSheet, 2026-12-11 A안): 칸을 누르면 그 칸만 펼쳐지고, 펼침 상태를 aria-expanded 와 accessibilityState 로 함께 알리며,
// 360px 미만에서는 칸을 세로로 쌓는다. 글자는 12px 이상, 칸 높이는 52px 이상.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;
let width = 390;
function load(file, modules = {}) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src', file), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, { module: mod, exports: mod.exports, require: name => {
    if (name === 'react') return React;
    if (name in modules) return modules[name];
    throw Error(name);
  }});
  return mod.exports;
}
const theme = load('theme.ts', { 'react-native': { Platform: { OS: 'web' } } });
const { ConditionSheet } = load('components/condition-sheet.tsx', {
  'react-native': { Pressable: 'Pressable', Text: 'Text', View: 'View', StyleSheet: { create: (s) => s }, useWindowDimensions: () => ({ width }) },
  './icons': { ChevronIcon: 'Chevron' }, '@/theme': theme, '@/components/ui': { INSET_RING: { outlineOffset: theme.focusRing.insetOffset } },
});
const flat = (style) => [].concat(style).flat(Infinity).filter(Boolean).reduce((a, b) => ({ ...a, ...b }), {});
let open = null;
const render = () => React.createElement(ConditionSheet, { open, onToggle: (key) => { open = key; }, items: [
  { key: 'place', label: '시작 장소', value: '서울 종로·북촌', content: React.createElement('Text', null, '지역 선택') },
  { key: 'when', label: '촬영일 · 반경', value: '12.11 · 5km', content: React.createElement('Text', null, '달력') },
] });
let tree;
act(() => { tree = create(render()); });
const cells = () => tree.root.findAllByType('Pressable');
assert.equal(cells().length, 2);
assert.deepEqual(cells().map(c => c.props.testID), ['condition-place', 'condition-when']);
for (const cell of cells()) {
  assert.equal(cell.props.accessibilityRole, 'button');
  assert.equal(cell.props['aria-expanded'], false);
  assert.equal(cell.props.accessibilityState.expanded, false);
  assert.ok(flat(cell.props.style({ pressed: false })).minHeight >= 52, '칸 높이 52px 이상');
}
assert.equal(tree.root.findAll(n => n.props.testID && n.props.testID.startsWith('condition-panel-')).length, 0, '처음에는 접혀 있다');
const sizes = tree.root.findAllByType('Text').map(n => flat(n.props.style).fontSize);
assert.ok(sizes.every(size => size >= 12), `조건 줄 글자 12px 이상: ${sizes}`);
assert.equal(flat(tree.root.findAllByType('View')[1].props.style).flexDirection, 'row', '390px 에서는 가로 한 줄');

// 한 칸을 누르면 그 칸만 펼쳐진다
act(() => cells()[1].props.onPress()); act(() => tree.update(render()));
assert.equal(cells()[1].props['aria-expanded'], true);
assert.equal(cells()[0].props['aria-expanded'], false);
assert.equal(tree.root.findAll(n => n.props.testID === 'condition-panel-when').length, 1);
assert.ok(JSON.stringify(tree.toJSON()).includes('달력') && !JSON.stringify(tree.toJSON()).includes('지역 선택'));
// 다른 칸을 누르면 바뀌고, 같은 칸을 다시 누르면 접힌다
act(() => cells()[0].props.onPress()); act(() => tree.update(render()));
assert.equal(open, 'place');
assert.ok(JSON.stringify(tree.toJSON()).includes('지역 선택') && !JSON.stringify(tree.toJSON()).includes('달력'));
act(() => cells()[0].props.onPress()); act(() => tree.update(render()));
assert.equal(open, null);
assert.equal(tree.root.findAll(n => n.props.testID && n.props.testID.startsWith('condition-panel-')).length, 0);
act(() => tree.unmount());

// 360px 미만: 칸을 세로로 쌓는다
width = 320;
act(() => { tree = create(render()); });
assert.equal(flat(tree.root.findAllByType('View')[1].props.style).flexDirection, 'column', '320px 에서는 두 줄로 쌓인다');
assert.equal(flat(cells()[1].props.style({ pressed: false })).borderTopWidth, 1, '쌓인 둘째 칸은 위 구분선');
act(() => tree.unmount());
console.log('Condition sheet: one cell open at a time, aria-expanded + accessibilityState, 52px cells, >=12px text, stacked under 360px.');
