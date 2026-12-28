// 갤러리 쪽(page) 받기 (2026-12-16 성능 F-2): 상세 응답에는 앞 12장만 오고 total(discovery.photo_count)을 따로 받는다.
// 머리 'N장'·'+N'·'n / N' 은 전체 장수로 쓰고, '+N'·'사진 더 보기'·'다음 사진'이 받은 사진을 넘어서면 api.getPlacePhotos 로
// 다음 쪽을 받아 뒤에 잇는다. 처음 그린 모습(썸네일 12장, 라벨, 접힌 머리)은 전과 같고, total 이 없으면 전처럼 photos 만 쓴다.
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
const rn = { Platform: { OS: 'web' }, Linking: { openURL: () => Promise.resolve() }, Image: 'Image', Pressable: 'Pressable', ScrollView: 'ScrollView', Text: 'Text', View: 'View',
  StyleSheet: { create: s => s, absoluteFill: { position: 'absolute' } } };
const theme = loadTs('theme.ts', { 'react-native': rn });
const license = loadTs('../../client/src/photo-license.ts', {});
const placePhoto = loadTs('components/place-photo.tsx', { 'react-native': rn, '@/components/address-link': { AddressLink: 'AddressLink' }, '@/theme': theme, '@photospot/client': license,
  'react-native-svg': { __esModule: true, default: 'Svg', Svg: 'Svg', Path: 'Path', Rect: 'Rect', Circle: 'Circle' } });

const TOTAL = 30;
const photo = i => ({
  url: `https://upload.wikimedia.org/wikipedia/commons/a/a${i % 10}/Photo_${i}.jpg`, photo_id: `p${i}`, attribution: 'a', keep_aspect_ratio: false, width: 3000, height: 2000,
  license: 'CC BY-SA 4.0', license_url: 'https://creativecommons.org/licenses/by-sa/4.0/', like_count: 0, liked: false, likes_enabled: true,
});
const server = Array.from({ length: TOTAL }, (_, i) => photo(i));
const calls = [];
let fail = false;
const api = {
  setPhotoLike: async () => { throw new Error('not used'); },
  getPlacePhotos: async (placeId, offset, limit) => {
    calls.push([placeId, offset, limit]);
    if (fail) throw new Error('사진을 더 불러오지 못했어요');
    return { items: server.slice(offset, offset + limit), total: TOTAL, offset };
  },
};
const { PlaceGallery, GALLERY_PAGE } = loadTs('components/place-gallery.tsx', {
  'react-native': rn, '@/components/place-photo': placePhoto, '@/theme': theme, '@/api': { api }, '@/hooks': { errorMessage: e => e.message },
  '@/components/ui': Object.fromEntries(['Body', 'Button', 'ErrorBox', 'Muted', 'SectionRow'].map(n => [n, n])),
  '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: { paddingHorizontal: 16 } },
});
assert.equal(GALLERY_PAGE, 12, '한 쪽은 12장(서버 api.media_constants.GALLERY_PAGE 와 같다)');

(async () => {
const first = server.slice(0, 12);
let tree;
const render = props => act(() => { tree = create(React.createElement(PlaceGallery, { placeId: 'place', photos: first, onLiked() {}, ...props })); });
const update = props => act(() => tree.update(React.createElement(PlaceGallery, { placeId: 'place', photos: first, onLiked() {}, ...props })));
const header = () => tree.root.findByProps({ testID: 'gallery-toggle' });
const thumbs = () => tree.root.findAll(n => n.type === 'Pressable' && /^사진 \d+ 선택/.test(n.props.accessibilityLabel ?? ''));
const moreTile = () => tree.root.findAll(n => n.type === 'Pressable' && /더 보기|불러오는 중/.test(n.props.accessibilityLabel ?? ''));
const button = title => tree.root.findAll(n => n.type === 'Button' && n.props.title === title);
const counter = () => tree.root.findAll(n => n.type === 'Body' && Array.isArray(n.props.children) && n.props.children.includes(' / '))
  .map(n => n.props.children.join('')).pop();

// 1) 처음 그린 모습: 전체 장수 머리, 썸네일 12장, '+18', 접힘 (서버가 전체를 보내던 때와 같다)
render({ total: TOTAL });
assert.equal(header().props.detail, '30장', "머리는 전체 장수 'N장'");
assert.equal(header().props.expanded, false);
assert.equal(thumbs().length, 12);
assert.equal(moreTile()[0].props.accessibilityLabel, '사진 18장 더 보기', "'+N' 은 전체 − 보이는 장수");
assert.deepEqual(calls, [], '처음에는 쪽을 받지 않는다');

// 2) '+N' 을 누르면 다음 쪽(offset 12)을 받아 썸네일 24장, '+6', 펼침
await act(async () => { await moreTile()[0].props.onPress(); });
assert.deepEqual(calls, [['place', 12, 12]]);
assert.equal(thumbs().length, 24);
assert.equal(moreTile()[0].props.accessibilityLabel, '사진 6장 더 보기');
assert.equal(header().props.expanded, true);
assert.equal(counter(), '1 / 30', "카운터는 'n / 전체'");

// 3) 펼친 아래의 '사진 더 보기' 버튼으로 마지막 쪽을 받으면 '+N'·버튼이 사라진다
await act(async () => { await button('사진 더 보기')[0].props.onPress(); });
assert.deepEqual(calls[1], ['place', 24, 12]);
assert.equal(thumbs().length, 30);
assert.equal(moreTile().length, 0);
assert.equal(button('사진 더 보기').length, 0);
assert.equal(header().props.detail, '30장');

// 4) '다음 사진'이 받은 사진을 넘어서면 쪽을 받고 그 사진을 고른다
calls.length = 0;
render({ total: TOTAL });
act(() => header().props.onPress());
act(() => thumbs()[11].props.onPress());
assert.equal(counter(), '12 / 30');
await act(async () => { await button('다음 사진')[0].props.onPress(); });
assert.deepEqual(calls, [['place', 12, 12]]);
assert.equal(counter(), '13 / 30');
assert.equal(thumbs().length, 13, '고른 사진까지 썸네일을 보인다');
assert.equal(button('다음 사진')[0].props.disabled, false);
assert.equal(button('이전 사진')[0].props.disabled, false);

// 5) 받기에 실패하면 오류를 보이고 보이는 장수는 그대로
calls.length = 0; fail = true;
render({ total: TOTAL });
await act(async () => { await moreTile()[0].props.onPress(); });
assert.equal(thumbs().length, 12);
assert.equal(tree.root.findAll(n => n.type === 'ErrorBox').map(n => n.props.message)[0], '사진을 더 불러오지 못했어요');
assert.equal(moreTile()[0].props.accessibilityLabel, '사진 18장 더 보기', '실패 뒤 다시 누를 수 있다');
fail = false;

// 6) photos 가 새로 오면(좋아요 뒤 새로고침) 이어 받은 쪽은 비우고 다시 받는다
calls.length = 0;
render({ total: TOTAL });
await act(async () => { await moreTile()[0].props.onPress(); });
assert.equal(thumbs().length, 24);
update({ total: TOTAL, photos: first.map(p => ({ ...p, like_count: 1 })) });
assert.equal(thumbs().length, 12, '새 photos 뒤에는 처음 쪽만');
assert.equal(moreTile()[0].props.accessibilityLabel, '사진 18장 더 보기');

// 7) total 이 없으면 전처럼 photos 만으로 그린다 (실제 API 등 쪽을 주지 않는 서버)
calls.length = 0;
render({});
assert.equal(header().props.detail, '12장');
assert.equal(moreTile().length, 0);
render({ photos: server.slice(0, 13) });
assert.equal(header().props.detail, '13장');
assert.equal(moreTile()[0].props.accessibilityLabel, '사진 1장 더 보기');
await act(async () => { await moreTile()[0].props.onPress(); });
assert.deepEqual(calls, [], '다 받은 사진만 보일 때는 서버를 부르지 않는다');
assert.equal(thumbs().length, 13);

console.log('Gallery pages: header total, +N, next-page fetch on more/next, failure, reset on new photos, no-total fallback passed.');
})().catch(e => { console.error(e); process.exit(1); });
