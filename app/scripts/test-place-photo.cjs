// 목록·갤러리 썸네일 크기(F034): 위키미디어 330px 썸네일, 웹은 <img> 하나(lazy), 다른 호스트·ND 사진은 그대로.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const root = path.resolve(__dirname, '..');

function transpile(file, jsx) {
  return ts.transpileModule(fs.readFileSync(file, 'utf8'), { compilerOptions: {
    module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, esModuleInterop: true, jsx } }).outputText;
}
function load(file, modules, jsx = ts.JsxEmit.React) {
  const mod = { exports: {} };
  vm.runInNewContext(transpile(file, jsx), { module: mod, exports: mod.exports, console,
    require: name => { if (!(name in modules)) throw new Error('unexpected import ' + name); return modules[name]; } }, { filename: file });
  return mod.exports;
}
const license = load(path.join(root, '../client/src/photo-license.ts'), {});
// 함수 부품(CameraOutline 등)은 바로 펼쳐서 트리에 넣는다.
const react = { createElement: (type, props, ...children) => typeof type === 'function' ? type({ ...(props ?? {}), children }) : ({ type, props: { ...(props ?? {}), children } }),
  useState: init => [typeof init === 'function' ? init() : init, () => {}] };
const platform = { OS: 'web' };
const photoModule = load(path.join(root, 'src/components/place-photo.tsx'), {
  react: { __esModule: true, default: react, ...react },
  'react-native': { Image: 'Image', Linking: { openURL: async () => {} }, Platform: platform, Pressable: 'Pressable',
    StyleSheet: { create: s => s, absoluteFill: { position: 'absolute' } }, Text: 'Text', View: 'View' },
  'react-native-svg': { __esModule: true, default: 'Svg', Svg: 'Svg', Path: 'Path', Rect: 'Rect', Circle: 'Circle' },
  '@/theme': { colors: {}, fonts: {} },
  '@photospot/client': license,
});
const { thumbnailUrl, thumbWidthFor, PlacePhoto, THUMB_WIDTH, SMALL_FRAME_PX } = photoModule;

assert.equal(THUMB_WIDTH, 330);  // 두 검수 파일의 실제 제공 썸네일 규격
const utm = '?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail';
const big = 'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Pl%20ace.jpg/960px-Pl%20ace.jpg' + utm;
assert.equal(thumbnailUrl(big, 320), 'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Pl%20ace.jpg/320px-Pl%20ace.jpg' + utm);
assert.equal(thumbnailUrl(big, 960), big);                                             // 이미 그 크기면 그대로
assert.equal(thumbnailUrl(big, 1280), big);
assert.equal(thumbnailUrl(big, 320, 300), big);                                        // 원본보다 크게 요청하지 않는다
const original = 'https://upload.wikimedia.org/wikipedia/commons/5/5d/Noeul_Park.jpg?utm_content=thumbnail_unscaled';
assert.equal(thumbnailUrl(original, 320, 732), 'https://upload.wikimedia.org/wikipedia/commons/thumb/5/5d/Noeul_Park.jpg/320px-Noeul_Park.jpg?utm_content=thumbnail_unscaled');
assert.equal(thumbnailUrl('https://upload.wikimedia.org/wikipedia/commons/5/5d/Map.svg', 320), 'https://upload.wikimedia.org/wikipedia/commons/5/5d/Map.svg');
for (const untouched of ['https://postfiles.pstatic.net/a/b.jpg?type=w966', 'https://image.istarbucks.co.kr/upload/store/x.jpg',
  'http://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/P.jpg/960px-P.jpg', 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/P.jpg/960px-P.jpg#x']) {
  assert.equal(thumbnailUrl(untouched, 320), untouched);
}
assert.equal(thumbWidthFor({ width: 72, height: 72 }), THUMB_WIDTH);                    // 목록 카드
assert.equal(thumbWidthFor({ width: 76, height: 64 }), THUMB_WIDTH);                    // 갤러리 썸네일
assert.equal(thumbWidthFor({ width: '100%', height: 240 }), undefined);                 // 상세 대표 사진
assert.equal(thumbWidthFor({ width: SMALL_FRAME_PX + 1 }), undefined);
assert.equal(thumbWidthFor({ width: 72 }, 0), undefined);
assert.equal(thumbWidthFor(undefined, 480), 480);

const find = (node, type) => {
  if (!node || typeof node !== 'object') return null;
  if (node.type === type) return node;
  for (const child of [].concat(node.props?.children ?? [])) { const found = find(child, type); if (found) return found; }
  return null;
};
const photo = { url: big, attribution: 'A', license: 'CC BY-SA 4.0', license_url: 'https://creativecommons.org/licenses/by-sa/4.0', keep_aspect_ratio: true, width: 3000 };
const card = find(PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 72 }, label: '장소' }), 'img');
assert.ok(card, '웹은 <img> 하나로 그린다');
assert.equal(card.props.src, thumbnailUrl(big, THUMB_WIDTH));
assert.equal(card.props.loading, 'lazy');
assert.equal(card.props.decoding, 'async');
assert.equal(card.props.alt, '장소');
assert.equal(card.props.style.objectFit, 'cover');
assert.equal(card.props['data-testid'], 'place-photo-image');
const hero = find(PlacePhoto({ photo, style: { width: '100%', height: 240 } }), 'img');
assert.equal(hero.props.src, big);                                                      // 상세 대표 사진은 원래 크기
assert.equal(hero.props.style.objectFit, 'contain');
const natural = find(PlacePhoto({ photo, naturalRatio: true, style: { width: '100%' } }), 'img');
assert.equal(natural.props.style.height, 'auto', 'public hero uses decoded image aspect, not a square frame');
assert.equal(natural.props.style.position, undefined, 'intrinsic image participates in layout');
assert.equal(natural.props.style.objectFit, 'contain');
assert.equal(natural.props.loading, 'eager');
assert.equal(natural.props.src, big);
const nd = { ...photo, license: 'CC BY-ND 4.0', license_url: 'https://creativecommons.org/licenses/by-nd/4.0' };
const ndImage = find(PlacePhoto({ photo: nd, fit: 'cover', style: { width: 72, height: 72 } }), 'img');
assert.equal(ndImage.props.style.objectFit, 'contain');                                 // 변경 금지 사진은 자르지 않는다
assert.equal(ndImage.props.src, thumbnailUrl(big, THUMB_WIDTH));                        // 크기 조정은 위키미디어 썸네일: 자르기 아님
assert.equal(find(PlacePhoto({ photo: null, style: { width: 72 } }), 'img'), null);

// 2026-12-11 A안 1단계: 글자 12px 이상, 빈 자리는 카메라 선 아이콘 + "사진 준비 중", 출처는 사진 위에 겹치지 않는다.
const source = fs.readFileSync(path.join(root, 'src/components/place-photo.tsx'), 'utf8');
const fontSizes = [...source.matchAll(/fontSize:\s*(\d+)/g)].map(m => Number(m[1]));
assert.ok(fontSizes.length >= 3, 'place-photo에 글자 크기 선언이 있다');
assert.deepEqual(fontSizes.filter(n => n < 12), [], '12px 미만 글자가 없다: ' + fontSizes.join(','));
const texts = (node, out = []) => {
  if (!node || typeof node !== 'object') return out;
  if (node.type === 'Text') out.push(node);
  for (const child of [].concat(node.props?.children ?? [])) texts(child, out);
  return out;
};
const flat = node => [].concat(node.props?.children ?? []).flat().map(c => typeof c === 'string' ? c : c && typeof c === 'object' && c.props ? flat(c) : '').join('');
const empty = PlacePhoto({ photo: null, style: { width: 72, height: 72 } });
assert.equal(find(empty, 'img'), null, '사진이 없으면 <img>를 그리지 않는다');
assert.ok(texts(empty).some(t => flat(t) === '사진 준비 중'), '빈 자리에 "사진 준비 중"');
const camera = find(empty, 'Svg');
assert.ok(camera, '빈 자리에 카메라 선 아이콘(Svg)');
assert.equal(camera.props['aria-hidden'], true, '아이콘은 읽어주지 않는다');
assert.equal(camera.props.accessible, undefined, '웹에서 accessible={false}는 DOM 속성 경고를 낸다 (CI run 48727486704)');
assert.equal(camera.props.fill, 'none');
assert.ok(find(camera, 'Rect') && find(camera, 'Circle') && find(camera, 'Path'), '카메라 몸체·렌즈·윗부분');
assert.ok(texts(empty).every(t => !/📷/.test(flat(t))), '이모지 카메라는 쓰지 않는다');
const withPhoto = PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 72 } });
assert.equal(find(withPhoto, 'Svg'), null, '사진이 있으면 아이콘을 그리지 않는다');
const credited = PlacePhoto({ photo, credit: true, style: { width: '100%', height: 240 } });
assert.ok(find(credited, 'img'), 'credit이어도 사진은 그린다');
const creditNode = texts(credited).find(t => flat(t).includes('CC BY-SA 4.0'));
assert.ok(creditNode, 'credit=true면 출처 글자가 있다');
assert.notEqual(creditNode.props.style.position, 'absolute', '출처는 사진 위에 겹치지 않는다');
assert.ok(creditNode.props.style.fontSize >= 12);
const frameOf = node => [].concat(node.props?.children ?? []).find(c => c && typeof c === 'object' && find(c, 'img'));
const creditedFrame = frameOf(credited);
assert.ok(creditedFrame && creditedFrame !== credited, '사진 프레임은 바깥 View의 자식이고 출처는 그 형제다');
assert.equal(find(creditedFrame, 'Text'), null, '프레임 안에는 글자가 없다');
assert.ok([].concat(credited.props.children).includes(creditNode), '출처 글자는 프레임의 형제(사진 아래)');
const creditedNd = PlacePhoto({ photo: nd, credit: true, style: { width: 72, height: 72 } });
assert.equal(find(creditedNd, 'img').props.style.objectFit, 'contain', 'BY-ND는 credit이어도 자르지 않는다');
assert.equal(texts(creditedNd).length, 0, 'ND 사진의 짧은 출처는 PhotoCredit이 맡는다(기존 동작 유지)');

platform.OS = 'ios';
const native = find(PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 72 } }), 'Image');
assert.equal(native.props.source.uri, thumbnailUrl(big, THUMB_WIDTH));
assert.equal(find(PlacePhoto({ photo, style: { width: 72 } }), 'img'), null);
console.log('place-photo thumbnails ok');
