// 장소 상세 초점 테두리 (2026-12-23): 키보드 Tab 으로 온 '장소 사진' 썸네일과 상단바 버튼의 테두리가 네 변 모두 보인다.
// - 썸네일 줄은 넘치는 부분을 자른다. 키보드 초점이 있는 동안만 줄을 위로 넓히고 같은 만큼 당겨, 사진 위치는 그대로 두고 테두리는 사진 밖에 그린다.
// - 초점이 없을 때·마우스·터치·앱에서는 전과 같다. 상단바는 화면 맨 위에 붙어 있어 테두리를 버튼 안쪽에 그린다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

function loadTs(file, modules) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src', file), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, { setTimeout, clearTimeout, module: mod, exports: mod.exports, require: name => {
    if (name === 'react') return React;
    if (name in modules) return modules[name];
    throw Error(name);
  } });
  return mod.exports;
}
const theme = loadTs('theme.ts', { 'react-native': { Platform: { OS: 'web' } } });
const ringReach = theme.focusRing.offset + theme.focusRing.width;   // 버튼 끝에서 테두리 바깥 변까지
const photos = Array.from({ length: 12 }, (_, i) => ({ url: `https://x/${i}.jpg`, photo_id: `p${i}`, like_count: 0, liked: false, likes_enabled: false }));

function gallery(OS) {
  const { PlaceGallery } = loadTs('components/place-gallery.tsx', {
    'react-native': { Platform: { OS }, Pressable: 'Pressable', ScrollView: 'ScrollView', View: 'View' }, '@/theme': theme, '@/api': { api: {} }, '@/hooks': { errorMessage: String },
    '@/components/place-photo': { PlacePhoto: 'PlacePhoto', PhotoCredit: 'PhotoCredit', THUMB_WIDTH: 250 },
    '@/components/ui': Object.fromEntries(['Body', 'Button', 'ErrorBox', 'Muted', 'SectionRow'].map(n => [n, n])),
    '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: {} },
  });
  let tree;
  act(() => { tree = create(React.createElement(PlaceGallery, { photos, placeId: 'p', total: 30, onLiked() {} })); });
  const strip = () => tree.root.findByType('ScrollView').props;
  return {
    tree, stops: () => tree.root.findByType('ScrollView').findAllByType('Pressable'),
    // 줄 상자의 위치(marginTop)와 그 안의 위 여백(paddingTop). 둘의 합이 사진의 세로 위치다
    room: () => ({ margin: strip().style?.marginTop ?? 0, padding: strip().contentContainerStyle.paddingTop ?? 0, zIndex: strip().style?.zIndex }),
    content: () => strip().contentContainerStyle,
  };
}
const fakeNode = focusVisible => ({ style: {}, scrolled: [], matches: selector => { assert.equal(selector, ':focus-visible'); return focusVisible; }, scrollIntoView(options) { this.scrolled.push({ margin: this.style.scrollMargin, ...options }); } });
const rest = { margin: 0, padding: 0, zIndex: undefined };

const web = gallery('web');
assert.equal(web.stops().length, 13, "썸네일 12장과 '+18'");
assert.deepEqual(web.room(), rest, '초점이 없으면 줄 모양은 전과 같다');
for (const index of [0, 5, 11, 12]) {   // 처음 · 가운데 · 마지막 썸네일 · '+18'
  const stop = () => web.stops()[index];
  assert.equal(typeof stop().props.onFocus, 'function', `${index}번째: 키보드 초점을 알아채야 테두리 자리를 만든다`);
  const node = fakeNode(true);
  act(() => stop().props.onFocus({ currentTarget: node }));
  const room = web.room();
  assert.ok(room.padding >= ringReach, `${index}번째: 테두리 윗변(${ringReach}px)이 잘리지 않을 자리`);
  assert.equal(room.margin + room.padding, 0, `${index}번째: 사진 위치는 그대로`);
  assert.ok(room.zIndex < 0, "겹친 자리는 계속 '장소 사진' 머리가 눌린다");
  assert.ok(web.content().paddingBottom >= ringReach && web.content().paddingHorizontal >= ringReach && web.content().gap > ringReach, '아래·양옆 테두리도 들어가고 옆 사진을 덮지 않는다');
  assert.equal(node.scrolled.length, 1, '끝에 걸친 썸네일은 보이게 스크롤한다');
  assert.ok(parseFloat(node.scrolled[0].margin) >= ringReach && node.scrolled[0].block === 'nearest' && node.scrolled[0].inline === 'nearest', '테두리까지 보일 만큼만');
  // 테두리는 기본값(사진 바깥)대로 그린다. 선을 직접 넣으면 마우스·터치에도 보인다
  assert.ok(Object.keys(stop().props.style).every(key => !key.startsWith('outline')), '사진 위에 그리지 않는다');
  act(() => stop().props.onBlur());
  assert.deepEqual(web.room(), rest, '초점이 떠나면 되돌린다');
}
const pointer = fakeNode(false);
act(() => web.stops()[3].props.onFocus({ currentTarget: pointer }));
assert.deepEqual(web.room(), rest, '마우스·터치 초점에는 바뀌지 않는다');
assert.equal(pointer.scrolled.length, 0, '마우스·터치 초점에는 스크롤하지 않는다');
act(() => web.tree.unmount());

const native = gallery('android');
act(() => native.stops()[0].props.onFocus({ currentTarget: {} }));   // 앱에는 matches·scrollIntoView 가 없다
assert.deepEqual(native.room(), rest, '앱에서는 바뀌지 않는다');
act(() => native.tree.unmount());

// 상단바: 버튼 두 개 모두 같은 안쪽 테두리. StyleSheet 에 넣으면 클래스가 되어 _layout 의 :focus-visible{outline-offset} 에 진다
const place = fs.readFileSync(path.resolve(__dirname, '../app/place/[id].tsx'), 'utf8');
const topBar = place.slice(place.indexOf('<View style={s.topBar}>'), place.indexOf('{notFound ? null'));
const buttons = topBar.match(/<IconButton [^]*?<\/IconButton>/g) ?? [];
assert.deepEqual(buttons.map(b => b.match(/label="([^"]+)"/)[1]), ['추천 목록으로', '이 장소 공유하기']);
for (const button of buttons) assert.match(button, /style=\{\{[^}]*\.\.\.TOP_BAR_RING \}\}/, '상단바 버튼은 안쪽 테두리를 인라인으로 받는다');
const inset = place.match(/^const TOP_BAR_RING = (\{[^\n]*\});$/m);
assert.ok(inset, 'TOP_BAR_RING 은 StyleSheet 밖의 객체');
const ring = vm.runInNewContext(`(${inset[1]})`, { focusRing: theme.focusRing });
assert.deepEqual(Object.keys(ring), ['outlineOffset'], '선·색은 넣지 않는다. 넣으면 마우스·터치에도 보인다');
assert.ok(ring.outlineOffset + theme.focusRing.width <= 0, '테두리 바깥 변이 버튼 밖으로 나가지 않는다');
console.log('Place focus ring: thumbnails get room only on keyboard focus, photos do not move, top bar rings stay inside the buttons.');
