// 갤러리 썸네일 로드 지연 (2026-12-16 B안): deferThumbnails 동안 썸네일 자리에 같은 크기의 빈 칸만 두어 대표 사진이 먼저 내려오게 하고,
// 풀리면 <img fetchpriority="low" loading="lazy">로 바뀐다. 배치·Pressable 개수·라벨·"+N"·펼친 큰 사진은 그대로. 4초 안전장치.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const timers = [];   // 갤러리 모듈 안의 setTimeout/clearTimeout 을 가로채 4초 안전장치를 검사한다
const sandbox = { setTimeout: (fn, ms) => { const t = { fn, ms, cleared: false }; timers.push(t); return t; }, clearTimeout: t => { if (t) t.cleared = true; } };
function loadTs(file, modules, extraGlobals = {}) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src', file), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, { ...extraGlobals, module: mod, exports: mod.exports, require: name => {
    if (name === 'react') return React;
    if (name in modules) return modules[name];
    throw Error(name);
  } });
  return mod.exports;
}
const rn = { Platform: { OS: 'web' }, Linking: { openURL: () => Promise.resolve() }, Image: 'Image', Pressable: 'Pressable', ScrollView: 'ScrollView', Text: 'Text', View: 'View',
  StyleSheet: { create: s => s, absoluteFill: { position: 'absolute' } } };
const theme = loadTs('theme.ts', { 'react-native': rn });
const license = loadTs('../../client/src/photo-license.ts', {});
const placePhoto = loadTs('components/place-photo.tsx', { 'react-native': rn, '@/components/address-link': { AddressLink: 'AddressLink' }, '@/theme': theme, '@photospot/client': license,
  'react-native-svg': { __esModule: true, default: 'Svg', Svg: 'Svg', Path: 'Path', Rect: 'Rect', Circle: 'Circle' } });
const { PlaceGallery, THUMBNAIL_DEFER_MS } = loadTs('components/place-gallery.tsx', {
  'react-native': rn, '@/components/place-photo': placePhoto, '@/theme': theme, '@/api': { api: {} }, '@/hooks': { errorMessage: e => e.message },
  '@/components/ui': Object.fromEntries(['Body', 'Button', 'ErrorBox', 'Muted', 'SectionRow'].map(n => [n, n])),
  '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: { paddingHorizontal: 16 } },
}, sandbox);

assert.equal(THUMBNAIL_DEFER_MS, 4000, '안전장치는 4초');
const photos = Array.from({ length: 13 }, (_, i) => ({
  url: `https://upload.wikimedia.org/wikipedia/commons/a/a${i}/Photo_${i}.jpg`, photo_id: `p${i}`, attribution: 'a', keep_aspect_ratio: false, width: 3000, height: 2000,
  license: 'CC BY-SA 4.0', license_url: 'https://creativecommons.org/licenses/by-sa/4.0/', like_count: i, liked: false, likes_enabled: true,
}));
let tree;
const render = props => act(() => { tree = create(React.createElement(PlaceGallery, { placeId: 'place', photos, onLiked() {}, ...props })); });
const update = props => act(() => tree.update(React.createElement(PlaceGallery, { placeId: 'place', photos, onLiked() {}, ...props })));
const imgs = () => tree.root.findAll(n => n.type === 'img');
const pending = () => tree.root.findAllByProps({ testID: 'gallery-thumbnail-pending' }).filter(n => n.type === 'View');
const pressables = () => tree.root.findAllByType('Pressable').map(n => ({ label: n.props.accessibilityLabel, selected: n.props.accessibilityState?.selected, disabled: n.props.accessibilityState?.disabled }));
const scroller = () => tree.root.findByType('ScrollView');
const thumbSlots = () => scroller().findAllByType('Pressable').filter(n => /^사진 \d+ 선택/.test(n.props.accessibilityLabel));

// 미루는 동안: <img> 0개, 빈 칸 12개(72×60, divider 바탕, 글자·아이콘 없음), Pressable·라벨·"+1"은 그대로
render({ deferThumbnails: true });
assert.equal(tree.root.findByProps({ testID: 'gallery-toggle' }).props.expanded, false, '머리는 접힘(전과 같음)');
assert.equal(imgs().length, 0, '미루는 동안 썸네일 <img>가 없다');
assert.equal(pending().length, 12, '빈 칸 12개(한 줄 기본 12장)');
for (const slot of pending()) {
  assert.deepEqual({ ...slot.props.style }, { width: 72, height: 60, backgroundColor: theme.colors.divider }, '빈 칸은 썸네일과 같은 72×60, divider 바탕');
  assert.equal(slot.children.length, 0, '빈 칸 안에는 글자·아이콘이 없다');
}
const deferredPressables = pressables();
assert.equal(thumbSlots().length, 12, '썸네일 Pressable 12개');
assert.deepEqual(thumbSlots().map(n => n.props.accessibilityLabel), photos.slice(0, 12).map((p, i) => `사진 ${i + 1} 선택, 좋아요 ${p.like_count}개`), '라벨은 전과 같음');
assert.deepEqual(thumbSlots().map(n => ({ ...n.props.accessibilityState })), [{ selected: true, disabled: false }, ...Array(11).fill({ selected: false, disabled: false })]);
assert.equal(thumbSlots()[0].props.style.borderColor, theme.colors.accentBorder, '선택 테두리도 그대로');
assert.equal(scroller().findByProps({ accessibilityLabel: '사진 1장 더 보기' }).props.accessibilityLabel, '사진 1장 더 보기', '"+N" 버튼 그대로');
assert.equal(timers.length, 1, '4초 안전장치 타이머가 걸린다');
assert.equal(timers[0].ms, 4000);
assert.equal(timers[0].cleared, false);

// 풀리면: <img fetchpriority=low loading=lazy> 12개, 빈 칸 0, Pressable 동일, 타이머 정리
update({ deferThumbnails: false });
assert.equal(pending().length, 0, '풀리면 빈 칸이 없다');
assert.equal(imgs().length, 12, '썸네일 <img> 12개');
for (const img of imgs()) {
  assert.equal(img.props.fetchPriority, 'low', '썸네일은 fetchpriority=low');
  assert.equal(img.props.loading, 'lazy', '썸네일은 전과 같이 lazy');
  assert.match(img.props.src, /\/330px-Photo_\d+\.jpg$/, '썸네일 폭 330 그대로');
}
assert.deepEqual(pressables(), deferredPressables, '빈 칸 → 사진으로 바뀌어도 Pressable 개수·라벨·상태는 동일');
assert.equal(timers[0].cleared, true, '풀리면 타이머를 정리한다');

// 다시 true 가 와도(좋아요로 대표 사진이 바뀌어 다시 로드될 때) 이미 보인 썸네일을 비우지 않는다
update({ deferThumbnails: true });
assert.equal(imgs().length, 12, '한 번 보인 썸네일은 다시 비우지 않는다(깜빡임 방지)');
assert.equal(pending().length, 0);
assert.equal(timers.length, 1, '새 타이머를 걸지 않는다');

// 펼친 큰 사진은 영향 없음: 미루는 동안에도 240px 큰 사진은 바로 그리고, 우선순위 속성이 없다(전과 같음)
act(() => tree.unmount());
timers.length = 0;
render({ deferThumbnails: true });
act(() => tree.root.findByProps({ testID: 'gallery-toggle' }).props.onPress());
assert.equal(tree.root.findByProps({ testID: 'gallery-toggle' }).props.expanded, true);
const bigImgs = imgs();
assert.equal(bigImgs.length, 1, '펼치면 큰 사진 하나만 <img>(썸네일은 아직 빈 칸)');
assert.equal(bigImgs[0].props.fetchPriority, undefined, '큰 사진에는 우선순위 속성을 붙이지 않는다(전과 같음)');
assert.equal(bigImgs[0].props.src, photos[0].url, '큰 사진은 원래 URL(전과 같음)');
assert.equal(pending().length, 12);
assert.equal(tree.root.findAllByProps({ testID: 'photo-like' }).length, 1, '좋아요 버튼 그대로');
assert.ok(tree.root.findAllByProps({ title: '다음 사진' }).length === 1 && tree.root.findAllByProps({ title: '이전 사진' }).length === 1, '이전/다음 그대로');
// 썸네일을 눌러 고르는 동작도 빈 칸 상태에서 그대로
act(() => thumbSlots()[3].props.onPress());
assert.equal(thumbSlots()[3].props.accessibilityState.selected, true, '빈 칸 상태에서도 썸네일을 고를 수 있다');
assert.equal(imgs()[0].props.src, photos[3].url, '큰 사진이 고른 사진으로 바뀐다');

// 4초 안전장치: 풀리지 않아도 타이머가 울리면 썸네일을 내려받는다
assert.equal(timers.length, 1);
act(() => { timers[0].fn(); });
assert.equal(pending().length, 0, '4초 뒤에는 빈 칸이 없다');
assert.equal(imgs().filter(i => i.props.fetchPriority === 'low').length, 12, '썸네일 12장 low 로 로드');
act(() => tree.unmount());

// 기본값(prop 없음): 전과 같이 바로 썸네일, 타이머 없음
timers.length = 0;
render({});
assert.equal(imgs().length, 12);
assert.equal(pending().length, 0);
assert.equal(timers.length, 0, 'deferThumbnails 없이는 타이머를 걸지 않는다');
act(() => tree.unmount());

// 언마운트 때 타이머 정리
render({ deferThumbnails: true });
assert.equal(timers.length, 1);
act(() => tree.unmount());
assert.equal(timers[0].cleared, true, '언마운트하면 타이머를 정리한다');

console.log('Gallery priority: deferred thumbnails are blank 72x60 slots with identical pressables/labels, released thumbnails are <img fetchpriority=low lazy>, big photo unaffected, 4s fallback, timers cleaned.');
