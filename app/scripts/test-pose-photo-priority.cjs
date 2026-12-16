// 장소 상세 대표 사진 로드 우선순위 (2026-12-16 B안): 웹에서는 <img fetchpriority="high" loading="eager">를 직접 그려
// 갤러리 썸네일보다 먼저 내려받고, 네이티브는 RN Image 그대로. 로드·실패·사진 없음은 onPhotoSettled로 부모에게 한 번 알린다.
// 포즈 가이드(ready → '촬영 팁' 행, 스케치)는 전과 같이 onLoad 뒤에만 켜진다.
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
  }).outputText, { module: mod, exports: mod.exports, require: name => {
    if (name === 'react') return React;
    if (name in modules) return modules[name];
    throw Error(name);
  } });
  return mod.exports;
}
const platform = { OS: 'web' };
const getSizeCalls = [];
function Image(props) { return React.createElement('Image', props); }   // 호스트 'Image'로 그리고 getSize 도 가진 RN Image 흉내
Image.getSize = (url, onSize) => { getSizeCalls.push(url); onSize(1600, 1200); };
const rn = { Platform: platform, Image, Pressable: 'Pressable', Text: 'Text', TextInput: 'TextInput', View: 'View',
  StyleSheet: { create: s => s, absoluteFill: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 } } };
const theme = loadTs('theme.ts', { 'react-native': rn });
const { PlacePoseGuide } = loadTs('components/place-pose-guide.tsx', {
  'react-native': rn, '@/components/ui': { Button: 'Button', SectionRow: 'SectionRow' },
  '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: { paddingHorizontal: 16 } }, '@/theme': theme,
  'react-native-svg': { __esModule: true, default: 'Svg', G: 'G', Path: 'Path' },
  '@/pose-layout': loadTs('pose-layout.ts', {}), '@/poses': loadTs('poses.ts', {}),
  '@photospot/client': { photoAllowsModifications: () => true },
});

const photo = { url: 'https://upload.wikimedia.org/wikipedia/commons/a/ab/Gyeongbok.jpg', attribution: 'a', keep_aspect_ratio: false, width: 1200, height: 900, license_url: 'https://creativecommons.org/licenses/by-sa/4.0/' };
const LABEL = '경복궁 대표 사진';
let tree, settled = 0;
const render = props => { act(() => { tree = create(React.createElement(PlacePoseGuide, { onPhotoSettled: () => settled++, ...props })); }); };
const layout = () => act(() => { tree.root.findByProps({ testID: 'pose-photo-frame' }).props.onLayout({ nativeEvent: { layout: { width: 390, height: 292 } } }); });
const hero = () => tree.root.findByProps({ 'data-testid': 'pose-place-photo' });
const tipsRows = () => tree.root.findAllByProps({ testID: 'pose-tips' }).length;
const texts = () => tree.root.findAllByType('Text').map(t => [].concat(t.props.children).join(''));

// 웹: <img> 직접, 우선순위 high, 바로 로드, 라벨은 alt로
render({ photo, name: '경복궁' });
const img = hero();
assert.equal(img.type, 'img', '웹 대표 사진은 <img>를 직접 그린다 (RN Web Image는 fetchpriority를 넘기지 못한다)');
assert.equal(img.props.fetchPriority, 'high', '대표 사진은 fetchpriority=high');
assert.equal(img.props.loading, 'eager', '대표 사진은 lazy가 아니다');
assert.equal(img.props.decoding, 'async');
assert.equal(img.props.src, photo.url, '대표 사진은 원래 URL(960px) 그대로');
assert.equal(img.props.alt, LABEL, 'alt는 RN Image의 accessibilityLabel과 같은 문구');
assert.equal(Object.keys(img.props).includes('fetchpriority'), false, '소문자 fetchpriority는 React 19 경고');
assert.deepEqual({ ...img.props.style }, { position: 'absolute', top: 0, left: 0, width: '100%', height: '100%', objectFit: 'contain' }, '칸을 채우되 자르지 않는다(contain)');
assert.equal(tree.root.findAllByType('Image').length, 0, '웹에서는 RN Image를 겹쳐 그리지 않는다(이중 요청 방지)');
assert.equal(tree.root.findAllByProps({ testID: 'pose-place-photo' }).length, 0, '웹 <img>에 testID prop을 흘리지 않는다');
const frame = tree.root.findByProps({ testID: 'pose-photo-frame' });
assert.equal(frame.findAllByType('Pressable').length, 0, '사진 위에 버튼이 없다');
assert.equal(frame.findAllByType('Text').length, 0, '사진 위에 글자가 없다');

// 로드 전: 포즈 가이드 꺼짐, 알림 없음. onLoad → ready → '촬영 팁' 행, 알림 1회
assert.equal(settled, 0, '사진이 로드되기 전에는 onPhotoSettled를 부르지 않는다');
layout();
assert.equal(tipsRows(), 0, '로드 전에는 촬영 팁 행이 없다');
assert.ok(texts().includes('사진을 불러오는 중…'));
act(() => { hero().props.onLoad(); });
assert.equal(settled, 1, 'onLoad에서 onPhotoSettled 1회');
assert.equal(tipsRows(), 1, 'onLoad 뒤 ready → 촬영 팁 행이 켜진다 (전과 같은 동작)');
assert.equal(tree.root.findAllByProps({ testID: 'chalk-pose' }).length, 0, '접힌 상태에서는 스케치 없음');
act(() => tree.root.findByProps({ testID: 'pose-tips' }).props.onPress());
assert.equal(tree.root.findAllByProps({ testID: 'chalk-pose' }).length, 1, '행을 펼치면 스케치가 사진 위에 올라간다');
const sketch = tree.root.findByProps({ testID: 'chalk-pose' });
assert.ok(sketch.props.style.width > 0 && sketch.props.style.height > 0, '스케치 크기는 contain 영역(onLayout × 사진 비율)으로 계산된다');
assert.equal(tree.root.findAllByProps({ testID: 'pose-measure-surface' }).length, 0);
act(() => tree.root.findByProps({ accessibilityLabel: '사진 속 사람 크기에 맞추기' }).props.onPress());
assert.equal(tree.root.findAllByProps({ testID: 'pose-measure-surface' }).length, 1, '인물에 맞추기 → 측정 표면(전과 같음)');
assert.equal(settled, 1, '그 뒤 상호작용으로는 다시 부르지 않는다');
act(() => tree.unmount());

// onError → 실패 안내, 알림 1회, <img> 제거
settled = 0;
render({ photo, name: '경복궁' });
layout();
act(() => { hero().props.onError(); });
assert.equal(settled, 1, 'onError에서도 onPhotoSettled 1회');
assert.equal(tree.root.findAll(n => n.type === 'img').length, 0, '실패하면 <img>를 치운다');
assert.ok(texts().includes('사진을 불러올 수 없어요'), '실패 문구(전과 같음)');
assert.ok(texts().includes('사진을 불러오면 포즈 가이드를 볼 수 있어요.'));
assert.equal(tipsRows(), 0, '실패하면 촬영 팁 행이 없다');
act(() => tree.unmount());

// 사진 없음 → 바로 알림 1회 (부모가 썸네일을 기다리지 않게)
settled = 0;
render({ name: '경복궁' });
assert.equal(settled, 1, '사진이 없으면 마운트 때 onPhotoSettled 1회');
assert.equal(tree.root.findAll(n => n.type === 'img').length, 0);
assert.ok(texts().includes('사진 준비 중'));
act(() => tree.update(React.createElement(PlacePoseGuide, { name: '경복궁', onPhotoSettled: () => settled++ })));
assert.equal(settled, 1, '같은 상태로 다시 그려도 또 부르지 않는다');
act(() => tree.unmount());

// onPhotoSettled 없이도 동작한다 (다른 호출처)
render({ photo, name: '경복궁', onPhotoSettled: undefined });
layout();
act(() => { hero().props.onLoad(); });
assert.equal(tipsRows(), 1);
act(() => tree.unmount());

// 크기 정보가 없는 사진은 전과 같이 Image.getSize로 비율을 받는다 (웹 <img>로 바뀌어도 측정 경로는 그대로)
getSizeCalls.length = 0;
render({ photo: { ...photo, width: null, height: null }, name: '경복궁' });
assert.deepEqual(getSizeCalls, [photo.url], '웹에서도 Image.getSize 호출은 그대로');
layout();
act(() => { hero().props.onLoad(); });
assert.equal(tipsRows(), 1, 'getSize로 받은 크기로 ready');
act(() => tree.unmount());

// 네이티브: RN Image 그대로 (testID·accessibilityLabel·contain), onLoad/onError 알림 동일
platform.OS = 'ios';
settled = 0;
render({ photo, name: '경복궁' });
assert.equal(tree.root.findAll(n => n.type === 'img').length, 0, '네이티브에는 <img>가 없다');
const nativeHero = () => tree.root.findAll(n => n.type === 'Image' && n.props.testID === 'pose-place-photo');   // 호스트 'Image'(함수 Image 흉내의 안쪽)
assert.equal(nativeHero().length, 1, '네이티브 대표 사진은 RN Image 하나');
const native = nativeHero()[0];
assert.equal(native.props.source.uri, photo.url);
assert.equal(native.props.accessibilityLabel, LABEL);
assert.equal(native.props.resizeMode, 'contain');
assert.equal(native.props.fetchPriority, undefined, '네이티브 Image에는 fetchPriority가 없다');
layout();
act(() => { native.props.onLoad(); });
assert.equal(settled, 1);
assert.equal(tipsRows(), 1, '네이티브도 onLoad 뒤 촬영 팁 행');
act(() => tree.unmount());
settled = 0;
render({ photo, name: '경복궁' });
act(() => { nativeHero()[0].props.onError(); });
assert.equal(settled, 1);
act(() => tree.unmount());

console.log('Pose photo priority: web <img fetchpriority=high eager> with alt label, native Image unchanged, onLoad/onError/no-photo settle once, pose guide ready/sketch/measure as before.');
