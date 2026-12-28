// react-native-web 0.21 은 accessibilityState 를 DOM 에 옮기지 않는다 — 공용 컨트롤이 aria-* 를 함께 내는지 확인한다 (S-3·N-copy-1).
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

// 설치된 RNW 가 accessibilityState 를 그대로 흘리지 않는지(즉 aria-* 가 필요한지) 소스에서 확인한다
const rnw = fs.readFileSync(path.resolve(__dirname, '../node_modules/react-native-web/dist/modules/createDOMProps/index.js'), 'utf8');
assert.equal(rnw.includes('accessibilityState'), false, 'RNW 가 accessibilityState 를 매핑하기 시작했다면 이 테스트와 aria-* 중복을 재검토');
assert.ok(rnw.includes('"aria-checked"') && rnw.includes('"aria-pressed"') && rnw.includes('"aria-busy"'));

const compilerOptions = { module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX, target: ts.ScriptTarget.ES2022, esModuleInterop: true };
const load = (file, requireMock) => {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions }).outputText,
    { module: mod, exports: mod.exports, Object, Array, Math, Number, require: requireMock }, { filename: file });
  return mod;
};
// 실제 theme.ts 를 그대로 띄워 모서리·글자 단계 값이 검사에 들어오게 한다
const theme = load(path.resolve(__dirname, '../src/theme.ts'), (name) => {
  if (name === 'react-native') return { Platform: { OS: 'web' } };
  throw new Error(name);
}).exports;
assert.equal(JSON.stringify(theme.radius), JSON.stringify({ control: 12, card: 16, button: 12 }));
assert.equal(JSON.stringify(theme.typeScale), JSON.stringify({ title: 24, body: 15, caption: 13, credit: 12 }));

const file = path.resolve(__dirname, '../src/components/ui.tsx');
const source = fs.readFileSync(file, 'utf8');
const mod = load(file, (name) => {
  if (name === 'react' || name === 'react/jsx-runtime') return require(name);
  if (name === 'react-native') return { ...Object.fromEntries(['ActivityIndicator', 'Pressable', 'ScrollView', 'Text', 'TextInput', 'View'].map(n => [n, n])), StyleSheet: { create: (s) => s, flatten: (s) => Object.assign({}, ...(Array.isArray(s) ? s.flat(Infinity) : [s]).filter(Boolean)) } };
  if (name === 'expo-router') return { useRouter: () => ({}), Link: 'Link', Stack: 'Stack' };
  if (name === 'react-native-safe-area-context') return { useSafeAreaInsets: () => ({ top: 0, bottom: 0, left: 0, right: 0 }) };
  if (name === '@/theme') return theme;
  throw new Error(name);
});
const { Button, Chip, OptionRow, Toast, Card, ListRow, SectionRow, IconButton, Muted, Title } = mod.exports;
const render = (el) => { let t; act(() => { t = create(el); }); return t; };
const pressable = (t) => t.root.findByType('Pressable');
// Pressable 의 style 은 함수이거나 배열일 수 있다 — 평탄화해 하나의 객체로 만든다
const flatStyle = (style) => [].concat(typeof style === 'function' ? style({ pressed: false }) : style).flat(Infinity).filter(Boolean).reduce((acc, part) => ({ ...acc, ...part }), {});

// Button: 로딩이면 aria-busy, 비활성은 Pressable 의 disabled (RNW 가 aria-disabled 로 출력)
let t = render(React.createElement(Button, { title: '저장', onPress() {}, loading: true }));
assert.equal(pressable(t).props['aria-busy'], true);
assert.equal(pressable(t).props.disabled, true);
t = render(React.createElement(Button, { title: '저장', onPress() {} }));
assert.equal(pressable(t).props['aria-busy'], false);
assert.ok(!pressable(t).props.disabled);
// Chip: radio 는 aria-checked, button 은 aria-pressed — 둘 다 accessibilityState 도 유지
t = render(React.createElement(Chip, { label: '여성', selected: true, onPress() {}, role: 'radio' }));
assert.equal(pressable(t).props['aria-checked'], true);
assert.equal(pressable(t).props['aria-pressed'], undefined);
assert.equal(JSON.stringify(pressable(t).props.accessibilityState), '{"checked":true}');
t = render(React.createElement(Chip, { label: '5km', selected: false, onPress() {} }));
assert.equal(pressable(t).props['aria-pressed'], false);
assert.equal(pressable(t).props['aria-checked'], undefined);
assert.equal(JSON.stringify(pressable(t).props.accessibilityState), '{"selected":false}');
// OptionRow
t = render(React.createElement(OptionRow, { title: '봄 웜', selected: true, onPress() {} }));
assert.equal(pressable(t).props['aria-pressed'], true);
// Toast: 조용한 상태 알림, 메시지 없으면 렌더하지 않음
t = render(React.createElement(Toast, { message: '복사했어요' }));
assert.equal(t.root.findByType('View').props.role, 'status');
assert.equal(t.root.findByType('View').props['aria-live'], 'polite');
assert.equal(render(React.createElement(Toast, { message: null })).toJSON(), null);
// Card 는 testID 를 넘긴다 (없는 장소 카드 검사용)
t = render(React.createElement(Card, { testID: 'x' }, 'c'));
assert.equal(t.root.findByType('View').props.testID, 'x');
console.log('UI aria: Button aria-busy, Chip aria-checked/aria-pressed, OptionRow aria-pressed, Toast role=status, Card testID.');


for (const component of [mod.exports.Title, mod.exports.Body]) {
  for (const headingLevel of [undefined, 1, 2]) {
    const text = render(React.createElement(component, { headingLevel }, '제목')).root.findByType('Text');
    assert.equal(text.props.accessibilityRole, headingLevel ? 'header' : undefined);
    assert.equal(text.props['aria-level'], headingLevel);
  }
}

// 2026-12-11 간결 디자인 1단계: 공용 부품 크기 기준 (칩 44 · 버튼 48 · 목록 행 52 · 아이콘 44, 12px 미만 글자 0)
let st = flatStyle(pressable(render(React.createElement(Button, { title: '저장', onPress() {} }))).props.style);
assert.ok(st.minHeight >= 44, '버튼 44px 이상');
assert.equal(st.minHeight, 48);
assert.equal(st.borderRadius, 12);
st = flatStyle(pressable(render(React.createElement(Chip, { label: '5km', selected: false, onPress() {} }))).props.style);
assert.equal(st.minHeight, 44);
assert.ok(st.minWidth >= 44, '한 글자 칩(낮·밤)도 폭 44 이상');
assert.equal(st.borderRadius, 999);
assert.equal(render(React.createElement(Chip, { label: '5km', selected: false, onPress() {} })).root.findByType('Text').props.style[0].fontSize, 14);
// Card 패딩 16, 모서리 16
assert.equal(render(React.createElement(Card, null, 'c')).root.findByType('View').props.style[0].padding, 16);
assert.equal(render(React.createElement(Card, null, 'c')).root.findByType('View').props.style[0].borderRadius, 16);
// Title 기본 24, Muted 는 12px 미만을 12 로 올림
assert.equal(render(React.createElement(Title, null, '제목')).root.findByType('Text').props.style[1].fontSize, 24);
assert.equal(render(React.createElement(Muted, null, '보조')).root.findByType('Text').props.style.fontSize, 14);
assert.equal(render(React.createElement(Muted, { size: 11 }, '보조')).root.findByType('Text').props.style.fontSize, 12);
assert.equal(render(React.createElement(Muted, { size: 10 }, '보조')).root.findByType('Text').props.style.lineHeight, 12 * 1.6);
assert.equal(render(React.createElement(Muted, { size: 13 }, '보조')).root.findByType('Text').props.style.fontSize, 13);

// ListRow: 역할 button, 읽어줄 이름은 제목(+보조 글자), 높이 52
t = render(React.createElement(ListRow, { title: '포토 타입 다시 고르기', onPress() {} }));
assert.equal(pressable(t).props.accessibilityRole, 'button');
assert.equal(pressable(t).props.accessibilityLabel, '포토 타입 다시 고르기');
st = flatStyle(pressable(t).props.style);
assert.ok(st.minHeight >= 44);
assert.equal(st.minHeight, 52);
assert.equal(st.paddingHorizontal, 16);
t = render(React.createElement(ListRow, { title: '이용 통계 공유', detail: '허용 안 함', onPress() {} }));
assert.equal(pressable(t).props.accessibilityLabel, '이용 통계 공유, 허용 안 함');
assert.equal(pressable(t).props['aria-expanded'], undefined, 'ListRow: expanded 를 안 주면 aria-expanded 없음');
t = render(React.createElement(ListRow, { title: '이용 통계 공유', detail: '허용 안 함', expanded: false, onPress() {} }));
assert.equal(pressable(t).props['aria-expanded'], false);
assert.deepStrictEqual({ ...pressable(t).props.accessibilityState }, { expanded: false });
assert.equal(pressable(t).props.accessibilityRole, 'button');
// 명시한 accessibilityLabel 이 우선, href 가 있으면 Link + role=link, › 는 보조기기에서 숨김
t = render(React.createElement(ListRow, { title: '계정', href: '/accounts', accessibilityLabel: '계정 관리로 이동' }));
assert.equal(t.root.findByType('Link').props.asChild, true);
assert.equal(pressable(t).props.accessibilityRole, 'link');
assert.equal(pressable(t).props.accessibilityLabel, '계정 관리로 이동');
// Link asChild(Slot) 는 함수형 style 을 {...style} 로 펼쳐 버리므로 href 면 정적 style 이어야 52px 가 웹에 남는다
assert.notEqual(typeof pressable(t).props.style, 'function', 'ListRow href: style 은 함수가 아니어야');
assert.ok(!Array.isArray(pressable(t).props.style), 'ListRow href: style 은 배열이 아니어야 (expo-router Slot 이 배열을 거부)');
st = flatStyle(pressable(t).props.style);
assert.equal(st.minHeight, 52);
const chevrons = t.root.findAllByType('Text').filter((n) => n.props.children === '›');
assert.equal(chevrons.length, 1);
assert.equal(chevrons[0].props['aria-hidden'], true);
// danger 는 테라코타 글자색
t = render(React.createElement(ListRow, { title: '이 브라우저의 데이터 삭제', danger: true, onPress() {} }));
assert.equal(flatStyle(t.root.findAllByType('Text')[0].props.style).color, theme.colors.terracotta);

// SectionRow: aria-expanded 와 accessibilityState.expanded 를 함께 낸다 (true/false)
for (const expanded of [true, false]) {
  t = render(React.createElement(SectionRow, { title: '운영시간', detail: '10:00–18:00', expanded, onPress() {} }));
  assert.equal(pressable(t).props.accessibilityRole, 'button');
  assert.equal(pressable(t).props['aria-expanded'], expanded);
  assert.equal(JSON.stringify(pressable(t).props.accessibilityState), JSON.stringify({ expanded }));
  assert.equal(pressable(t).props.accessibilityLabel, '운영시간, 10:00–18:00');
  st = flatStyle(pressable(t).props.style);
  assert.ok(st.minHeight >= 44);
  assert.equal(st.minHeight, 52);
  const chevron = t.root.findAllByType('Text').find((n) => n.props.children === '›');
  assert.equal(chevron.props['aria-hidden'], true);
  assert.equal(flatStyle(chevron.props.style).transform[0].rotate, expanded ? '90deg' : '0deg');
}
// headingLevel 을 주면 제목 요소(h2 등)가 버튼을 감싼다 (펼침 패턴)
t = render(React.createElement(SectionRow, { title: '정합도', expanded: false, onPress() {}, headingLevel: 2 }));
const heading = t.root.findAllByType('View').find((n) => n.props.accessibilityRole === 'header');
assert.ok(heading, 'SectionRow headingLevel → header');
assert.equal(heading.props['aria-level'], 2);
assert.equal(heading.findByType('Pressable').props['aria-expanded'], false);
assert.equal(render(React.createElement(SectionRow, { title: '정합도', expanded: false, onPress() {} })).root.findAllByType('View').filter((n) => n.props.accessibilityRole === 'header').length, 0);

// SectionRow·ListRow 초점 테두리: 담는 카드(SectionCard·설정 묶음)가 넘치는 부분을 자르므로 네 변 모두 카드 안쪽에 그린다 (2026-12-23)
for (const [row, expanded] of [[SectionRow, true], [SectionRow, false], [ListRow, true], [ListRow, undefined]]) {
  t = render(React.createElement(row, { title: '운영시간', expanded, onPress() {} }));
  for (const isPressed of [true, false]) {
    const parts = [].concat(pressable(t).props.style({ pressed: isPressed })).filter(Boolean);
    const ring = parts.filter((part) => 'outlineOffset' in part);
    assert.equal(ring.length, 1);
    // 자기 값만 가진 인라인 객체여야 한다. StyleSheet 클래스가 되면 _layout 의 :focus-visible{outline-offset} 에 진다
    assert.equal(JSON.stringify(ring[0]), JSON.stringify({ outlineOffset: theme.focusRing.insetOffset }));
    // 선·색은 넣지 않는다. 넣으면 마우스·터치에도 테두리가 보인다
    assert.ok(parts.every((part) => !['outlineStyle', 'outlineWidth', 'outlineColor', 'outline'].some((key) => key in part)));
  }
}
const ringEdge = -(theme.focusRing.insetOffset + theme.focusRing.width);   // 줄 끝에서 테두리 바깥 변까지
const innerRadius = theme.radius.card - 1;                                 // 카드 테두리 1px 안쪽의 둥글기
assert.ok(ringEdge >= 0, '테두리 바깥 변이 줄 안에 있다');
assert.ok(Math.hypot(innerRadius - ringEdge, innerRadius - ringEdge) <= innerRadius, '카드의 둥근 모서리가 테두리 귀퉁이를 자르지 않는다');
assert.equal(theme.focusRing.width, 3);
assert.match(fs.readFileSync(path.resolve(__dirname, '../src/components/section-card.tsx'), 'utf8'), /card: \{[^}]*overflow: "hidden"/, 'SectionCard 는 넘치는 내용을 계속 자른다');
assert.match(fs.readFileSync(path.resolve(__dirname, '../app/settings.tsx'), 'utf8'), /group: \{[^}]*borderRadius: radius\.card, overflow: "hidden"/, '설정 묶음도 같은 모서리로 자른다');
// 링크 줄은 style 이 평탄한 객체 하나이므로 그 안에 값이 있어야 한다
t = render(React.createElement(ListRow, { title: '나의 포토 타입 보기', href: '/result' }));
assert.equal(pressable(t).props.style.outlineOffset, theme.focusRing.insetOffset);
assert.ok(!Object.keys(pressable(t).props.style).some((key) => /^outline(Style|Width|Color)?$/.test(key)));

// IconButton: 읽어줄 이름 = label, 44×44, href 면 link
t = render(React.createElement(IconButton, { label: '저장한 장소', onPress() {} }, React.createElement('Text', null, '♡')));
assert.equal(pressable(t).props.accessibilityLabel, '저장한 장소');
assert.equal(pressable(t).props.accessibilityRole, 'button');
st = flatStyle(pressable(t).props.style);
assert.equal(st.width, 44);
assert.equal(st.height, 44);
assert.equal(st.borderRadius, theme.radius.control);
t = render(React.createElement(IconButton, { label: '설정', href: '/settings', testID: 'settings-btn' }, '⚙'));
assert.equal(pressable(t).props.accessibilityRole, 'link');
assert.equal(pressable(t).props.testID, 'settings-btn');
assert.equal(t.root.findByType('Link').props.href, '/settings');
assert.notEqual(typeof pressable(t).props.style, 'function', 'IconButton href: style 은 함수가 아니어야');
assert.ok(!Array.isArray(pressable(t).props.style), 'IconButton href: style 은 배열이 아니어야');
st = flatStyle(pressable(t).props.style);
assert.equal(st.width, 44);
assert.equal(st.height, 44);
assert.equal(flatStyle(pressable(render(React.createElement(IconButton, { label: 'x', style: { marginLeft: -10 } }, 'x'))).props.style).marginLeft, -10);
// href 없으면 눌림 투명도를 위한 함수형 style 그대로
assert.equal(typeof pressable(render(React.createElement(IconButton, { label: 'x', onPress() {} }, 'x'))).props.style, 'function');
assert.equal(typeof pressable(render(React.createElement(ListRow, { title: 'x', onPress() {} }))).props.style, 'function');

// ui.tsx 안에 12px 미만 글자가 하나도 없어야 한다
const tooSmall = [...source.matchAll(/fontSize:\s*(\d+)/g)].map((m) => Number(m[1])).filter((n) => n < 12);
assert.equal(tooSmall.length, 0, `ui.tsx 에 12px 미만 fontSize: ${tooSmall.join(', ')}`);
assert.ok(source.match(/fontSize:\s*\d+/g).length >= 3, 'fontSize 숫자 리터럴 검사가 실제로 동작하는지');
console.log('UI sizes: Button 48, Chip 44/999 minWidth 44, Card 16, Title 24, Muted >=12, ListRow 52, SectionRow aria-expanded, SectionRow·ListRow 초점 테두리 안쪽, IconButton 44x44, href 정적 style(ListRow 52·IconButton 44), <12px fontSize 0.');
