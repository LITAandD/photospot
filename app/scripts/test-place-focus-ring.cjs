// 장소 상세 초점 테두리 (2026-12-23): 키보드 Tab 으로 온 '장소 사진' 썸네일과 상단바 버튼의 테두리가 네 변 모두 보인다.
// - 썸네일 줄은 넘치는 부분을 자른다. 키보드 초점이 있는 동안만 줄을 위로 넓히고 같은 만큼 당겨, 사진 위치는 그대로 두고 테두리는 사진 밖에 그린다.
// - '+N' 을 키보드로 누르면 기다리는 동안 초점을 지키고 첫 새 사진으로 옮긴다. 줄 안에 키보드 초점이 없으면 줄은 늘 원래 모양이다.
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
const photo = i => ({ url: `https://x/${i}.jpg`, photo_id: `p${i}`, like_count: 0, liked: false, likes_enabled: true });
const pageOf = (from, n) => Array.from({ length: n }, (_, i) => photo(from + i));

/**
 * 브라우저 흉내: 버튼마다 요소가 하나 있고 초점은 문서에 하나다. 초점이 있던 버튼이 비활성되거나 화면에서 빠지면
 * 실제 브라우저처럼 blur 이벤트 없이 초점이 body 로 떨어진다. doc.keyboard 가 true 면 키보드로 온 초점(:focus-visible)이다.
 */
function browser() {
  const body = {};
  const doc = { body, activeElement: body, keyboard: true, nodes: new Set() };
  const drop = node => { if (doc.activeElement === node) doc.activeElement = body; };
  const Pressable = ({ ref, ...props }) => {
    const [node] = React.useState(() => ({
      ownerDocument: doc, style: {}, scrolled: [], attrs: {}, props, disabled: false,
      matches(selector) { assert.equal(selector, ':focus-visible'); return doc.activeElement === this && doc.keyboard; },
      scrollIntoView(options) { this.scrolled.push({ margin: this.style.scrollMargin, ...options }); },
      setAttribute(name, value) { this.attrs[name] = value; }, removeAttribute(name) { delete this.attrs[name]; },
      focus() {
        if (this.disabled || doc.activeElement === this) return;
        const before = doc.activeElement;
        doc.activeElement = body; before.props?.onBlur?.({ currentTarget: before });
        doc.activeElement = this; this.props.onFocus?.({ currentTarget: this });
      },
      press() { if (!this.disabled) return this.props.onPress(); },
    }));
    React.useLayoutEffect(() => { node.props = props; node.disabled = !!props.disabled; if (node.disabled) drop(node); });
    React.useLayoutEffect(() => { doc.nodes.add(node); return () => { doc.nodes.delete(node); drop(node); }; }, []);
    React.useImperativeHandle(ref, () => node);
    return React.createElement('Pressable', props, props.children);
  };
  return { doc, Pressable };
}

function gallery(OS, { total = 30, api = {} } = {}) {
  const { doc, Pressable } = browser();
  const { PlaceGallery } = loadTs('components/place-gallery.tsx', {
    'react-native': { Platform: { OS }, Pressable, ScrollView: 'ScrollView', View: 'View' }, '@/theme': theme, '@/api': { api }, '@/hooks': { errorMessage: e => e.message },
    '@/components/place-photo': { PlacePhoto: 'PlacePhoto', PhotoCredit: 'PhotoCredit', THUMB_WIDTH: 250 },
    '@/components/ui': Object.fromEntries(['Body', 'Button', 'ErrorBox', 'Muted', 'SectionRow'].map(n => [n, n])),
    '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: {} },
  });
  let tree;
  const element = photos => React.createElement(PlaceGallery, { photos, placeId: 'p', total, onLiked() {} });
  act(() => { tree = create(element(pageOf(0, 12))); });
  const strip = () => tree.root.findByType('ScrollView').props;
  const find = pattern => [...doc.nodes].find(node => pattern.test(node.props.accessibilityLabel));
  return {
    tree, doc, refresh: photos => act(() => tree.update(element(photos))),
    thumb: n => find(new RegExp(`^사진 ${n} 선택`)), more: () => find(/더 보기$|불러오는 중$/), like: () => find(/^이 사진 좋아요/),
    count: () => tree.root.findByType('ScrollView').findAllByType('Pressable').length,
    focusedName: () => doc.activeElement === doc.body ? 'body' : doc.activeElement.props.accessibilityLabel,
    // 줄 상자의 위치(marginTop)와 그 안의 위 여백(paddingTop). 둘의 합이 사진의 세로 위치다
    room: () => ({ margin: strip().style?.marginTop ?? 0, padding: strip().contentContainerStyle.paddingTop ?? 0, zIndex: strip().style?.zIndex }),
    content: () => strip().contentContainerStyle,
  };
}
const rest = { margin: 0, padding: 0, zIndex: undefined };
const settle = () => act(async () => { await new Promise(resolve => setTimeout(resolve, 0)); });
/** 답을 손으로 보내는 서버: 느린 응답·실패를 만든다. */
function slowServer(total) {
  const waiting = [];
  return {
    calls: () => waiting.length,
    api: { getPlacePhotos: (_, offset, limit) => new Promise((resolve, reject) => waiting.push({ ok: () => resolve({ items: pageOf(offset, Math.min(limit, total - offset)) }), fail: () => reject(Error('못 불러왔어요')) })) },
    answer: how => act(async () => { waiting.at(-1)[how](); await new Promise(resolve => setTimeout(resolve, 0)); }),
  };
}

(async () => {
const web = gallery('web');
assert.equal(web.count(), 13, "썸네일 12장과 '+18'");
assert.deepEqual(web.room(), rest, '초점이 없으면 줄 모양은 전과 같다');
for (const [name, node] of [['처음', web.thumb(1)], ['가운데', web.thumb(6)], ['마지막', web.thumb(12)], ["'+18'", web.more()]]) {
  assert.equal(typeof node.props.onFocus, 'function', `${name}: 키보드 초점을 알아채야 테두리 자리를 만든다`);
  act(() => node.focus());
  const room = web.room();
  assert.ok(room.padding >= ringReach, `${name}: 테두리 윗변(${ringReach}px)이 잘리지 않을 자리`);
  assert.equal(room.margin + room.padding, 0, `${name}: 사진 위치는 그대로`);
  assert.ok(room.zIndex < 0, "겹친 자리는 계속 '장소 사진' 머리가 눌린다");
  assert.ok(web.content().paddingBottom >= ringReach && web.content().paddingHorizontal >= ringReach && web.content().gap > ringReach, '아래·양옆 테두리도 들어가고 옆 사진을 덮지 않는다');
  assert.equal(node.scrolled.length, 1, '끝에 걸친 썸네일은 보이게 스크롤한다');
  assert.ok(parseFloat(node.scrolled[0].margin) >= ringReach && node.scrolled[0].block === 'nearest' && node.scrolled[0].inline === 'nearest', '테두리까지 보일 만큼만');
  // 테두리는 기본값(사진 바깥)대로 그린다. 선을 직접 넣으면 마우스·터치에도 보인다
  assert.ok(Object.keys(node.props.style).every(key => !key.startsWith('outline')), '사진 위에 그리지 않는다');
}
act(() => { web.doc.activeElement = web.doc.body; web.more().props.onBlur(); });
assert.deepEqual(web.room(), rest, '초점이 떠나면 되돌린다');
web.doc.keyboard = false;
const scrolledBefore = web.thumb(4).scrolled.length;
act(() => web.thumb(4).focus());
assert.deepEqual(web.room(), rest, '마우스·터치 초점에는 바뀌지 않는다');
assert.equal(web.thumb(4).scrolled.length, scrolledBefore, '마우스·터치 초점에는 스크롤하지 않는다');
act(() => web.tree.unmount());

const native = gallery('android');
act(() => native.thumb(1).props.onFocus({ currentTarget: {} }));   // 앱에는 matches·scrollIntoView 가 없다
assert.deepEqual(native.room(), rest, '앱에서는 바뀌지 않는다');
act(() => native.tree.unmount());

// '+N' 을 키보드로 누르면: 기다리는 동안 초점을 지키고, 다 받으면 그 자리에 온 첫 새 사진으로 옮긴다. total 15 는 '+N' 이 사라지는 곳
for (const total of [30, 15]) {
  const server = slowServer(total);
  const g = gallery('web', { total, api: server.api });
  const tile = g.more();
  act(() => tile.focus());
  act(() => { tile.press(); });
  assert.equal(g.focusedName(), '사진 불러오는 중', `${total}장: 기다리는 동안 초점이 사라지지 않는다`);
  assert.ok(g.room().padding >= ringReach, '초점이 있으니 테두리 자리도 그대로');
  assert.equal(tile.props['aria-busy'], true);
  assert.equal(tile.attrs['aria-disabled'], 'true', '비활성 대신 상태로 알린다');
  assert.deepEqual({ ...tile.props.accessibilityState }, { busy: true, disabled: true });
  act(() => { tile.press(); tile.press(); });
  for (const [repeat, blocked] of [[true, true], [false, false]]) {
    let prevented = false;
    g.thumb(1).props.onKeyDown({ key: 'Enter', repeat, preventDefault() { prevented = true; } });
    assert.equal(prevented, blocked, 'Enter 를 누른 채 있어도 옮겨 간 사진이 이어서 눌리지 않는다');
  }
  assert.equal(server.calls(), 1, '기다리는 동안 다시 눌러도 한 번만 받는다');
  // 실패하면 '+N' 에 남아 다시 누를 수 있다
  await server.answer('fail');
  assert.equal(g.focusedName(), `사진 ${total - 12}장 더 보기`, '실패하면 초점은 그 자리');
  assert.equal(tile.attrs['aria-disabled'], undefined);
  assert.equal(tile.props['aria-busy'], false);
  act(() => { tile.press(); });
  await server.answer('ok');
  assert.equal(server.calls(), 2);
  assert.equal(!!g.more(), total === 30, "남은 사진이 없으면 '+N' 은 사라진다");
  assert.match(g.focusedName(), /^사진 13 선택/, `${total}장: 첫 새 사진으로`);
  assert.equal(g.thumb(13).scrolled.length, 1, '옮겨 간 사진이 보이게 스크롤한다');
  assert.ok(g.room().padding >= ringReach);
  act(() => g.tree.unmount());
}

// 기다리는 동안 다른 사진으로 옮겨 갔으면 초점을 빼앗지 않는다
{
  const server = slowServer(30);
  const g = gallery('web', { api: server.api });
  act(() => g.more().focus());
  act(() => { g.more().press(); });
  act(() => g.thumb(12).focus());
  await server.answer('ok');
  assert.match(g.focusedName(), /^사진 12 선택/);
  act(() => g.tree.unmount());
}

// 마우스·터치로 누르면 전과 같다: 기다리는 동안 비활성, 초점은 옮기지 않고 줄 모양도 그대로
{
  const server = slowServer(30);
  const g = gallery('web', { api: server.api });
  g.doc.keyboard = false;
  act(() => g.more().focus());
  act(() => { g.more().press(); });
  assert.equal(g.more().disabled, true);
  await server.answer('ok');
  assert.equal(g.focusedName(), 'body');
  assert.deepEqual(g.room(), rest);
  act(() => g.tree.unmount());
}

// 썸네일에 키보드 초점이 있는 채 좋아요가 저장되는 동안(스크린리더로 누를 때)에도 초점을 지키고, 눌러도 무시한다
{
  let saved;
  const g = gallery('web', { api: { setPhotoLike: () => new Promise(resolve => { saved = resolve; }) } });
  act(() => g.thumb(1).press());   // 펼침
  act(() => g.thumb(5).focus());
  act(() => { g.like().press(); });
  assert.match(g.focusedName(), /^사진 5 선택/);
  assert.equal(g.thumb(5).attrs['aria-disabled'], 'true');
  act(() => { g.thumb(5).press(); });
  assert.equal(g.thumb(1).props.accessibilityState.selected, true, '저장하는 동안에는 고르지 않는다');
  await act(async () => { saved({ photo_id: 'p0', like_count: 1, liked: true }); });
  await settle();
  assert.equal(g.thumb(5).attrs['aria-disabled'], undefined);
  act(() => g.tree.unmount());
}

// 초점이 있던 사진이 blur 없이 목록에서 빠져도(좋아요 뒤 새로고침) 줄 모양은 되돌린다
{
  const server = slowServer(30);
  const g = gallery('web', { api: server.api });
  act(() => { g.more().press(); });
  await server.answer('ok');
  act(() => g.thumb(20).focus());
  assert.ok(g.room().padding >= ringReach);
  g.refresh(pageOf(0, 12));
  assert.equal(g.focusedName(), 'body');
  assert.deepEqual(g.room(), rest, '줄 안에 키보드 초점이 없으면 늘 원래 모양');
  act(() => g.tree.unmount());
}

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
console.log("Place focus ring: room only on keyboard focus, photos do not move, '+N' keeps focus while loading and hands it to the first new photo, top bar rings stay inside.");
})().catch(e => { console.error(e); process.exit(1); });
