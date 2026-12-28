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
const rn = { Platform: platform, Image, Linking: { openURL: async () => {} }, Pressable: 'Pressable', Text: 'Text', TextInput: 'TextInput', View: 'View',
  StyleSheet: { create: s => s, absoluteFill: { position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 } } };
const theme = loadTs('theme.ts', { 'react-native': rn });
// 실제 라이선스 판정(공공누리 3유형 → 가공 금지)과 실제 썸네일 규칙(place-photo.tsx)을 쓴다 (2026-12-17 E안)
const license = loadTs('../../client/src/photo-license.ts', {});
const photoModule = loadTs('components/place-photo.tsx', { 'react-native': rn, '@/components/address-link': { AddressLink: 'AddressLink' }, '@/theme': theme, '@photospot/client': license,
  'react-native-svg': { __esModule: true, default: 'Svg', Svg: 'Svg', Circle: 'Circle', Path: 'Path', Rect: 'Rect' } });
const { thumbnailUrl, thumbnailSrcSet } = photoModule;
const { PlacePoseGuide } = loadTs('components/place-pose-guide.tsx', {
  'react-native': rn, '@/components/ui': { Button: 'Button', SectionRow: 'SectionRow' },
  '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: { paddingHorizontal: 16 } }, '@/theme': theme,
  'react-native-svg': { __esModule: true, default: 'Svg', G: 'G', Path: 'Path' },
  '@/pose-layout': loadTs('pose-layout.ts', {}), '@/poses': loadTs('poses.ts', {}),
  '@photospot/client': license, '@/components/place-photo': photoModule,
});

// 경복궁 커버(카탈로그 960px 썸네일 URL, 원본 3888×2592, CC BY-SA 2.0) — 2026-12-17 E안의 측정 대상
const utm = '?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail';
const photo = { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/b/b3/2012-05-11_Gyeongbokgung.jpg/960px-2012-05-11_Gyeongbokgung.jpg' + utm,
  attribution: 'a', keep_aspect_ratio: false, width: 3888, height: 2592, license: 'CC BY-SA 2.0', license_url: 'https://creativecommons.org/licenses/by-sa/2.0' };
const thumb500 = 'https://upload.wikimedia.org/wikipedia/commons/thumb/b/b3/2012-05-11_Gyeongbokgung.jpg/500px-2012-05-11_Gyeongbokgung.jpg' + utm;
const SIZES = '(max-width: 680px) 100vw, 587px';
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
// 2026-12-17 E안: 칸(모바일 390px·데스크톱 최대 587px)에 맞춰 500px 썸네일을 src로, DPR 2·데스크톱은 srcset 960w 로 받는다(이전: 카탈로그 960px URL 그대로, 약 250KB)
assert.equal(img.props.src, thumb500, '대표 사진 src는 500px 위키미디어 썸네일');
assert.equal(img.props.src, thumbnailUrl(photo.url, 500, photo.width), 'PlacePhoto와 같은 thumbnailUrl 규칙');
assert.equal(img.props.srcSet, `${thumb500} 500w, ${photo.url} 960w`, 'srcset 500w·960w (1280은 960 카탈로그 URL과 같아 합침)');
assert.equal(img.props.srcSet, thumbnailSrcSet(photo.url, 500, photo.width));
assert.equal(img.props.sizes, SIZES, 'sizes: 휴대폰은 화면 폭(paddingHorizontal 0), 데스크톱은 4:3 × maxHeight 440 = 587px');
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

// 썸네일 onError 1회 → photo.url(srcset 없음)로 한 번 더(아직 settled 0) → 2회 → 실패 안내, 알림 1회, <img> 제거 (2026-12-17 E안, PlacePhoto와 같은 재시도)
settled = 0;
render({ photo, name: '경복궁' });
layout();
act(() => { hero().props.onError(); });
assert.equal(settled, 0, '썸네일 실패는 아직 settled 가 아니다(원본으로 재시도 중)');
assert.equal(hero().props.src, photo.url, '첫 onError 뒤 src는 원래 URL');
assert.equal(hero().props.srcSet, undefined, '재시도에는 srcset 없음');
assert.equal(hero().props.sizes, undefined, 'srcset이 없으면 sizes도 없다');
assert.equal(hero().props.fetchPriority, 'high', '재시도도 우선순위 high·eager 그대로');
assert.equal(hero().props.loading, 'eager');
assert.equal(tipsRows(), 0);
act(() => { hero().props.onError(); });
assert.equal(settled, 1, '두 번째 onError에서 onPhotoSettled 1회');
assert.equal(tree.root.findAll(n => n.type === 'img').length, 0, '실패하면 <img>를 치운다');
assert.ok(texts().includes('사진을 불러올 수 없어요'), '실패 문구(전과 같음)');
assert.ok(texts().includes('사진을 불러오면 포즈 가이드를 볼 수 있어요.'));
assert.equal(tipsRows(), 0, '실패하면 촬영 팁 행이 없다');
act(() => tree.unmount());

// 재시도한 원본이 로드되면 전과 같이 ready·알림 1회
settled = 0;
render({ photo, name: '경복궁' });
layout();
act(() => { hero().props.onError(); });
act(() => { hero().props.onLoad(); });
assert.equal(settled, 1, '원본 로드에서 onPhotoSettled 1회');
assert.equal(tipsRows(), 1, '원본으로 받아도 촬영 팁 행이 켜진다');
act(() => tree.unmount());

// 사진이 바뀌면 재시도 상태를 버리고 새 사진의 썸네일부터 다시 받는다
settled = 0;
render({ photo, name: '경복궁' });
act(() => { hero().props.onError(); });
assert.equal(hero().props.src, photo.url);
const other = { ...photo, url: 'https://upload.wikimedia.org/wikipedia/commons/a/ab/Other.jpg', width: 3000, height: 2000 };
act(() => tree.update(React.createElement(PlacePoseGuide, { photo: other, name: '경복궁', onPhotoSettled: () => settled++ })));
assert.equal(hero().props.src, thumbnailUrl(other.url, 500, other.width), '새 사진은 다시 500px 썸네일부터');
assert.equal(hero().props.src, 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Other.jpg/500px-Other.jpg');
assert.equal(hero().props.srcSet, `${hero().props.src} 500w, https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Other.jpg/960px-Other.jpg 960w, https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Other.jpg/1280px-Other.jpg 1280w`, '원본 URL 사진은 1280까지 세 후보');
assert.equal(settled, 0);
act(() => tree.unmount());

// 공공누리 3유형(photoAllowsModifications false): 가공 금지 → photo.url 하나(srcset·sizes 없음), 첫 onError 에서 바로 실패
settled = 0;
const kogl = { url: 'https://tong.visitkorea.or.kr/cms/resource/a.jpg', attribution: '한국관광공사', license: '공공누리 제3유형', keep_aspect_ratio: true, width: 3000, height: 2000 };
assert.equal(license.photoAllowsModifications(kogl), false, '공공누리 3유형은 가공 금지(실제 판정)');
render({ photo: kogl, name: '경복궁' });
assert.equal(hero().props.src, kogl.url, '가공 금지 사진은 원본 URL 그대로');
assert.equal(hero().props.srcSet, undefined, '가공 금지 사진에는 srcset 없음');
assert.equal(hero().props.sizes, undefined);
assert.equal(hero().props.fetchPriority, 'high');
layout();
act(() => { hero().props.onError(); });
assert.equal(settled, 1, '재시도할 썸네일이 없으므로 첫 onError 에서 바로 실패·알림 1회');
assert.equal(tree.root.findAll(n => n.type === 'img').length, 0);
assert.ok(texts().includes('사진을 불러올 수 없어요'));
act(() => tree.unmount());
// 공공누리 사진이 로드되면 전과 같이 원본 안내 문구(스케치 없음)
render({ photo: kogl, name: '경복궁' });
layout();
act(() => { hero().props.onLoad(); });
assert.equal(tree.root.findAllByProps({ testID: 'photo-original-notice' }).length, 1, '가공 금지 사진은 원본 안내(전과 같음)');
assert.equal(tipsRows(), 0);
act(() => tree.unmount());

// 위키미디어가 아닌 URL(네이버 등): 썸네일 규칙이 없어 photo.url 하나, 첫 onError 에서 바로 실패
settled = 0;
const naver = { ...photo, url: 'https://postfiles.pstatic.net/a/b.jpg?type=w966' };
render({ photo: naver, name: '경복궁' });
assert.equal(hero().props.src, naver.url);
assert.equal(hero().props.srcSet, undefined, '비위키미디어 URL에는 srcset 없음');
assert.equal(hero().props.sizes, undefined);
act(() => { hero().props.onError(); });
assert.equal(settled, 1, '비위키미디어 URL은 첫 onError 에서 바로 실패');
assert.equal(tree.root.findAll(n => n.type === 'img').length, 0);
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

// 2026-12-27: 이미 받아 둔 사진(목록 카드와 같은 썸네일, 같은 장소를 다시 열 때)은 브라우저가 마운트 직후, 초기화 이펙트(패시브)보다 먼저 load 를 보낸다.
// 전에는 이펙트가 그 뒤에 '아직 안 받음'으로 되돌려, 사진과 썸네일 줄이 다 뜬 뒤에도 "사진을 불러오는 중…"이 남고 촬영 팁 행이 나오지 않았다.
platform.OS = 'web';
function SettlesDuringMount({ event, guide }) {
  React.useLayoutEffect(() => { hero().props[event](); }, []);   // 레이아웃 이펙트는 PlacePoseGuide의 초기화 이펙트보다 먼저 실행된다
  return React.createElement(PlacePoseGuide, guide);
}
settled = 0;
act(() => { tree = create(React.createElement(SettlesDuringMount, { event: 'onLoad', guide: { photo, name: '경복궁', onPhotoSettled: () => settled++ } })); });
layout();
assert.equal(settled, 1, '마운트 직후의 load 도 onPhotoSettled 1회');
assert.equal(tipsRows(), 1, '초기화 이펙트보다 먼저 온 load 를 지우지 않는다 → 촬영 팁 행이 켜진다');
assert.ok(!texts().includes('사진을 불러오는 중…'), '사진이 로드된 뒤에는 "사진을 불러오는 중…"이 남지 않는다');
act(() => tree.unmount());
// 마운트 직후의 썸네일 error 도 지우지 않는다 → 원래 URL로 한 번 더 받는다(전에는 재시도 표시가 지워져 실패한 썸네일에 머물렀다)
settled = 0;
act(() => { tree = create(React.createElement(SettlesDuringMount, { event: 'onError', guide: { photo, name: '경복궁', onPhotoSettled: () => settled++ } })); });
assert.equal(hero().props.src, photo.url, '마운트 직후 썸네일이 실패해도 원래 URL로 재시도한다');
assert.equal(hero().props.srcSet, undefined);
assert.equal(settled, 0, '재시도 중에는 아직 settled 가 아니다');
layout();
act(() => { hero().props.onLoad(); });
assert.equal(settled, 1);
assert.equal(tipsRows(), 1);
act(() => tree.unmount());
// 같은 사진(URL 그대로)의 크기 정보만 나중에 채워져도 로드 상태를 잃지 않는다(<img> src 가 그대로라 load 가 다시 오지 않는다)
settled = 0;
render({ photo: { ...photo, width: null, height: null }, name: '경복궁' });
layout();
act(() => { hero().props.onLoad(); });
assert.equal(tipsRows(), 1);
act(() => tree.update(React.createElement(PlacePoseGuide, { photo: { ...photo, width: null, height: null, pose_reference: null }, name: '경복궁', onPhotoSettled: () => settled++ })));
assert.equal(tipsRows(), 1, '같은 URL로 다시 그려도 촬영 팁 행이 그대로');
assert.ok(!texts().includes('사진을 불러오는 중…'));
act(() => tree.unmount());
render({ photo: { ...photo, width: 3000, height: 2000 }, name: '경복궁' });
layout();
act(() => { hero().props.onLoad(); });
const sameSrc = hero().props.src;
act(() => tree.update(React.createElement(PlacePoseGuide, { photo: { ...photo, width: 3000, height: 2001 }, name: '경복궁', onPhotoSettled: () => settled++ })));
assert.equal(hero().props.src, sameSrc, '크기 정보만 달라져 src 가 그대로면');
assert.equal(tipsRows(), 1, '…load 가 다시 오지 않으므로 로드 상태를 지우지 않는다');
assert.ok(!texts().includes('사진을 불러오는 중…'));
act(() => tree.unmount());
// 실패한 사진에서 다른 사진으로 갔다가 돌아오면 전처럼 썸네일부터 다시 받는다(실패 기록은 그 사진을 보는 동안만)
settled = 0;
render({ photo, name: '경복궁' });
act(() => { hero().props.onError(); });
act(() => { hero().props.onError(); });
assert.equal(tree.root.findAll(n => n.type === 'img').length, 0, '두 번 실패 → 실패 안내');
act(() => tree.update(React.createElement(PlacePoseGuide, { photo: other, name: '경복궁', onPhotoSettled: () => settled++ })));
assert.equal(hero().props.src, thumbnailUrl(other.url, 500, other.width));
assert.ok(texts().includes('사진을 불러오는 중…'), '새 사진은 로드 전');
act(() => tree.update(React.createElement(PlacePoseGuide, { photo, name: '경복궁', onPhotoSettled: () => settled++ })));
assert.equal(hero().props.src, thumb500, '돌아온 사진은 썸네일부터 다시 시도');
act(() => tree.unmount());

console.log('Pose photo priority: web <img fetchpriority=high eager> with alt label, 500px thumbnail + srcset 500w/960w + sizes (KOGL/non-wikimedia: photo.url only), thumbnail onError retries photo.url once then fails, native Image unchanged, onLoad/onError/no-photo settle once, pose guide ready/sketch/measure as before, load/error arriving before the mount effect is kept (no lingering "loading" text).');
