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
  '@/theme': { colors: {}, fonts: {} }, '@/components/address-link': { AddressLink: 'AddressLink' },
  '@photospot/client': license,
});
const { thumbnailUrl, thumbnailSrcSet, snapThumbWidth, thumbWidthFor, PlacePhoto, THUMB_WIDTH, SMALL_FRAME_PX, WIKIMEDIA_THUMB_WIDTHS } = photoModule;

assert.equal(THUMB_WIDTH, 330);  // 두 검수 파일의 실제 제공 썸네일 규격
const utm = '?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail';
const big = 'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Pl%20ace.jpg/960px-Pl%20ace.jpg' + utm;
// 320 요청은 위키미디어 허용 폭으로 올림해 330px 썸네일이 된다 (2026-12-16, 이전 기대값 320px)
assert.equal(thumbnailUrl(big, 320), 'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Pl%20ace.jpg/330px-Pl%20ace.jpg' + utm);
assert.equal(thumbnailUrl(big, 960), big);                                             // 이미 그 크기면 그대로
assert.equal(thumbnailUrl(big, 1280), big);
assert.equal(thumbnailUrl(big, 320, 300), big);                                        // 원본보다 크게 요청하지 않는다
const original = 'https://upload.wikimedia.org/wikipedia/commons/5/5d/Noeul_Park.jpg?utm_content=thumbnail_unscaled';
// 위키미디어 허용 폭으로 올림: 320 → 330px (이전 기대값 320px)
assert.equal(thumbnailUrl(original, 320, 732), 'https://upload.wikimedia.org/wikipedia/commons/thumb/5/5d/Noeul_Park.jpg/330px-Noeul_Park.jpg?utm_content=thumbnail_unscaled');

// 2026-12-16 A안: 위키미디어는 w.wiki/GHai 목록의 폭만 만들어 준다(800 → HTTP 400 → 원본급 재요청). 요청 폭은 그 목록으로 올림한다.
assert.deepEqual([...WIKIMEDIA_THUMB_WIDTHS], [20, 40, 60, 120, 250, 330, 500, 960, 1280, 1920, 3840]);
assert.ok(WIKIMEDIA_THUMB_WIDTHS.includes(THUMB_WIDTH), '기본 썸네일 폭 330은 허용 폭');
for (const [requested, snapped] of [[800, 960], [400, 500], [360, 500], [330, 330], [320, 330], [2000, 3840], [5000, 3840], [20, 20], [1, 20]]) {
  assert.equal(snapThumbWidth(requested), snapped, `${requested} → ${snapped}`);
}
const thumbOf = w => `https://upload.wikimedia.org/wikipedia/commons/thumb/5/5d/Noeul_Park.jpg/${w}px-Noeul_Park.jpg?utm_content=thumbnail_unscaled`;
assert.equal(thumbnailUrl(original, 800, 3000), thumbOf(960), '800 요청은 960px 썸네일');
assert.equal(thumbnailUrl(original, 360, 3000), thumbOf(500));
assert.equal(thumbnailUrl(original, 5000), thumbOf(3840));
assert.equal(thumbnailUrl(original, 800, 900), original, '올림한 960이 원본 폭 900 이상이면 원본 그대로');
assert.equal(thumbnailUrl(big, 800), big, '올림한 960은 기존 960px 썸네일 이하 → 그대로');
assert.equal(thumbnailUrl(big, 500), 'https://thumb.wikimedia.org/wikipedia/commons/thumb/a/ab/Pl%20ace.jpg/500px-Pl%20ace.jpg' + utm);
// srcset: 반올림된 폭부터 허용 목록을 올라가며 최대 3개, 원본 폭 이상은 제외, URL이 같아지는 후보는 하나로
assert.equal(thumbnailSrcSet(original, 500, 3000), `${thumbOf(500)} 500w, ${thumbOf(960)} 960w, ${thumbOf(1280)} 1280w`);
assert.equal(thumbnailSrcSet(original, 400, 3000), `${thumbOf(500)} 500w, ${thumbOf(960)} 960w, ${thumbOf(1280)} 1280w`, '400 요청도 500부터');
assert.equal(thumbnailSrcSet(original, 500, 1000), `${thumbOf(500)} 500w, ${thumbOf(960)} 960w`, '원본 폭 1000 이상인 1280은 제외');
assert.equal(thumbnailSrcSet(original, 500, 732), '', '후보가 500 하나뿐이면 생략');
assert.equal(thumbnailSrcSet(big, 500, 3000), `${thumbnailUrl(big, 500)} 500w, ${big} 960w`, '960은 카탈로그 URL 자체, 1280은 같은 URL이라 합침');
assert.equal(thumbnailSrcSet(original, 500), `${thumbOf(500)} 500w, ${thumbOf(960)} 960w, ${thumbOf(1280)} 1280w`, '원본 폭을 모르면 3개');
assert.equal(thumbnailSrcSet('https://postfiles.pstatic.net/a/b.jpg?type=w966', 500, 3000), '', '위키미디어가 아니면 빈 값');
assert.equal(thumbnailSrcSet('https://upload.wikimedia.org/wikipedia/commons/5/5d/Map.svg', 500), '', 'SVG는 썸네일 경로가 없어 빈 값');
// 2026-12-16 (나): maxWidth보다 큰 후보는 넣지 않는다. 카드·타일(500 고정)은 후보가 하나뿐이라 srcset 없음 → src의 500px 하나만 요청
assert.equal(thumbnailSrcSet(original, 500, 3000, 500), '', '카드 srcset에 960w 없음 (2026-12-16 (나)): maxWidth 500이면 후보 500 하나 → 빈 값');
assert.equal(thumbnailSrcSet(original, 500, 3000, 960), `${thumbOf(500)} 500w, ${thumbOf(960)} 960w`, 'maxWidth 960이면 500w·960w만, 1280 제외');
assert.equal(thumbnailSrcSet(original, 500, 3000, undefined), thumbnailSrcSet(original, 500, 3000), 'maxWidth 생략은 이전과 같은 세 후보');
assert.equal(thumbnailSrcSet(big, 500, 3000, 500), '', '카탈로그 960px URL 사진도 maxWidth 500이면 srcset 없음');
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

// 2026-12-16 A안: 카드(폭 '100%', 썸네일 500)는 srcset·sizes로 DPR 2~3을 맡기고, 갤러리 썸네일(72px 칸, 330)에는 붙이지 않는다.
const cardImg = find(PlacePhoto({ photo, fit: 'cover', thumbWidth: 500, style: { width: '100%', height: 220 }, sizes: 'calc(100vw - 44px)' }), 'img');
assert.equal(cardImg.props.src, thumbnailUrl(big, 500));
assert.equal(cardImg.props.srcSet, thumbnailSrcSet(big, 500, 3000));
assert.equal(cardImg.props.srcSet, `${thumbnailUrl(big, 500)} 500w, ${big} 960w`, '후보 500w·960w(1280은 960 썸네일과 같은 URL이라 합침)');
assert.equal(cardImg.props.sizes, 'calc(100vw - 44px)');
const cardOriginal = { ...photo, url: original, width: 3000 };
const cardImg2 = find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 500, style: { width: '100%', height: 220 } }), 'img');
assert.equal(cardImg2.props.srcSet, `${thumbOf(500)} 500w, ${thumbOf(960)} 960w, ${thumbOf(1280)} 1280w`, '원본 URL이면 1280까지 세 후보');
assert.equal(cardImg2.props.sizes, '100vw', 'sizes 생략 + 칸 폭이 숫자가 아니면 100vw');
const tileImg = find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 500, style: { width: 200, height: 200 } }), 'img');
assert.equal(tileImg.props.sizes, '200px', 'sizes 생략 + 칸 폭 숫자면 그 px (200px 칸 × DPR 3 = 600 > 500 → srcset 필요)');
assert.equal(find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 500, style: { width: 120, height: 120 } }), 'img').props.srcSet, undefined, '120px 칸은 500 썸네일이 DPR 3을 이미 덮어 srcset 없음');
assert.equal(card.props.srcSet, undefined, '목록 카드 72px 칸(330)은 srcset 없음');
assert.equal(card.props.sizes, undefined);
const galleryImg = find(PlacePhoto({ photo, style: { width: 72, height: 60 }, thumbWidth: THUMB_WIDTH }), 'img');
assert.equal(galleryImg.props.src, thumbnailUrl(big, THUMB_WIDTH));
assert.equal(galleryImg.props.srcSet, undefined, '갤러리 썸네일(72px 칸 × 330 = DPR 4.5)은 srcset 없음');
assert.equal(galleryImg.props.sizes, undefined);
assert.equal(hero.props.srcSet, undefined, '상세 대표 사진(원래 크기)은 srcset 없음');
assert.equal(natural.props.srcSet, undefined);
assert.equal(ndImage.props.srcSet, undefined, 'BY-ND 썸네일(72px 칸)은 이전과 같이 srcset 없음');
const ndCard = find(PlacePhoto({ photo: nd, fit: 'cover', thumbWidth: 500, style: { width: '100%', height: 220 } }), 'img');
assert.equal(ndCard.props.style.objectFit, 'contain', 'BY-ND 카드는 자르지 않는다');
assert.equal(ndCard.props.src, thumbnailUrl(big, 500), 'BY-ND는 기존 제공 썸네일 규칙 그대로(크기 조정만)');
assert.equal(ndCard.props.srcSet, thumbnailSrcSet(big, 500, 3000), 'BY-ND 카드의 썸네일도 위키미디어 썸네일이라 srcset 가능');
const kogl = { url: 'https://tong.visitkorea.or.kr/cms/resource/a.jpg', original_url: 'https://tong.visitkorea.or.kr/cms/resource/a_original.jpg', attribution: '한국관광공사', license: '공공누리 제3유형', keep_aspect_ratio: true, width: 3000 };
const koglImg = find(PlacePhoto({ photo: kogl, fit: 'cover', thumbWidth: 500, style: { width: '100%', height: 220 } }), 'img');
assert.equal(koglImg.props.src, kogl.original_url, '공공누리 3유형은 원본만(이전과 같음)');
assert.equal(koglImg.props.srcSet, undefined, '가공 금지 사진에는 srcset 없음');
assert.equal(koglImg.props.sizes, undefined);
assert.equal(koglImg.props.style.objectFit, 'contain');
// 2026-12-16 (나): 카드·타일은 maxThumbWidth=500 으로 DPR 2~3에서도 500px 하나만 받는다(srcset·sizes 없음). DPR 2 휴대폰(344px 칸 → 688 필요)이 960w를 고르던 문제.
const fixedCard = find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 500, maxThumbWidth: 500, style: { width: '100%', height: 220 }, sizes: 'calc(100vw - 44px)' }), 'img');
assert.equal(fixedCard.props.src, thumbOf(500), '카드 src는 500px 썸네일 (2026-12-16 (나))');
assert.equal(fixedCard.props.srcSet, undefined, '카드 srcset에 960w 없음 (2026-12-16 (나)): maxThumbWidth 500이면 srcset 자체를 붙이지 않는다');
assert.equal(fixedCard.props.sizes, undefined, 'srcset이 없으면 sizes도 렌더하지 않는다 (2026-12-16 (나))');
const fixedCardBig = find(PlacePhoto({ photo, fit: 'cover', thumbWidth: 500, maxThumbWidth: 500, style: { width: '100%', height: 220 }, sizes: 'calc(100vw - 44px)' }), 'img');
assert.equal(fixedCardBig.props.src, thumbnailUrl(big, 500), '카탈로그 960px URL 카드도 src는 500px');
assert.equal(fixedCardBig.props.srcSet, undefined, '카탈로그 960px URL 카드도 srcset 없음 (2026-12-16 (나))');
const fixedTile = find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 500, maxThumbWidth: 500, style: { width: 200, height: 200 }, sizes: '(min-width: 680px) 312px, calc((100vw - 56px) / 2)' }), 'img');
assert.equal(fixedTile.props.src, thumbOf(500), '저장 타일 src는 500px 썸네일');
assert.equal(fixedTile.props.srcSet, undefined, '저장 타일 srcset에 960w 없음 (2026-12-16 (나))');
assert.equal(fixedTile.props.sizes, undefined);
const cappedCard = find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 500, maxThumbWidth: 960, style: { width: '100%', height: 220 } }), 'img');
assert.equal(cappedCard.props.srcSet, `${thumbOf(500)} 500w, ${thumbOf(960)} 960w`, 'maxThumbWidth 960이면 1280만 빠진다');
assert.equal(cappedCard.props.sizes, '100vw');

// 2026-12-17 E안: 공개 상세 대표 사진(app/app/browse/[id].tsx)은 thumbWidth 500 + sizes 로 칸(모바일 348px·데스크톱 최대 636px)에 맞춰 받는다.
// 경복궁 커버: 카탈로그 960px 썸네일 URL, 원본 3888×2592 → src 500px, srcset "500w, 960w"(1280은 960 URL과 같아 합침), eager, fetchpriority high.
const HERO_SIZES = '(max-width: 680px) calc(100vw - 42px), 636px';
const gyeongbok = { url: 'https://upload.wikimedia.org/wikipedia/commons/thumb/b/b3/2012-05-11_Gyeongbokgung.jpg/960px-2012-05-11_Gyeongbokgung.jpg' + utm,
  attribution: 'G', license: 'CC BY-SA 2.0', license_url: 'https://creativecommons.org/licenses/by-sa/2.0', keep_aspect_ratio: true, width: 3888, height: 2592 };
const publicHero = find(PlacePhoto({ photo: gyeongbok, naturalRatio: true, fit: 'contain', fetchPriority: 'high', thumbWidth: 500, sizes: HERO_SIZES, style: { width: '100%', minHeight: 60, borderRadius: 14 }, label: '경복궁' }), 'img');
assert.equal(publicHero.props.src, 'https://upload.wikimedia.org/wikipedia/commons/thumb/b/b3/2012-05-11_Gyeongbokgung.jpg/500px-2012-05-11_Gyeongbokgung.jpg' + utm, '공개 상세 대표 사진 src는 500px 썸네일');
assert.equal(publicHero.props.srcSet, `${publicHero.props.src} 500w, ${gyeongbok.url} 960w`, 'srcset 500w·960w → DPR1 500, DPR2·데스크톱 636px 칸은 960');
assert.equal(publicHero.props.sizes, HERO_SIZES, 'sizes 는 화면이 준 값 그대로');
assert.equal(publicHero.props.loading, 'eager');
assert.equal(publicHero.props.fetchPriority, 'high');
assert.equal(publicHero.props.style.height, 'auto', 'naturalRatio 배치는 그대로');
assert.equal(publicHero.props.width, 3888, 'width·height 속성(비율 예약)은 원본 크기 그대로');
assert.equal(publicHero.props.height, 2592);
// 2026-12-22: 휴대폰 폭에서는 maxThumbWidth 500 → srcset 없이 500px 한 장. 배치(비율 예약)는 같다.
const phoneHero = find(PlacePhoto({ photo: gyeongbok, naturalRatio: true, fit: 'contain', fetchPriority: 'high', thumbWidth: 500, maxThumbWidth: 500, sizes: HERO_SIZES, style: { width: '100%', minHeight: 60, borderRadius: 14 }, label: '경복궁' }), 'img');
assert.equal(phoneHero.props.src, publicHero.props.src, '휴대폰 공개 상세 대표 사진은 500px');
assert.equal(phoneHero.props.srcSet, undefined, '휴대폰에서는 960w 후보 없음');
assert.deepEqual([phoneHero.props.width, phoneHero.props.height, phoneHero.props.fetchPriority], [3888, 2592, 'high']);
const koglPhoneHero = find(PlacePhoto({ photo: { ...kogl, height: 2000 }, naturalRatio: true, fit: 'contain', thumbWidth: 500, maxThumbWidth: 500, sizes: HERO_SIZES, style: { width: '100%', minHeight: 60 } }), 'img');
assert.equal(koglPhoneHero.props.src, kogl.original_url, '공공누리 3유형은 휴대폰에서도 원본 URL');
const koglHero = find(PlacePhoto({ photo: { ...kogl, height: 2000 }, naturalRatio: true, fit: 'contain', fetchPriority: 'high', thumbWidth: 500, sizes: HERO_SIZES, style: { width: '100%', minHeight: 60 } }), 'img');
assert.equal(koglHero.props.src, kogl.original_url, '공공누리 3유형 커버는 thumbWidth 를 줘도 원본 URL');
assert.equal(koglHero.props.srcSet, undefined, '가공 금지 커버에는 srcset 없음');
assert.equal(koglHero.props.sizes, undefined, 'srcset 이 없으면 sizes 도 없음');
assert.equal(koglHero.props.fetchPriority, 'high');
assert.equal(koglHero.props.loading, 'eager');
const nativePlatform = platform.OS; platform.OS = 'ios';
const nativeHero = find(PlacePhoto({ photo: gyeongbok, fit: 'contain', fetchPriority: 'high', style: { width: '100%', minHeight: 60, aspectRatio: 1 } }), 'Image');
assert.equal(nativeHero.props.source.uri, gyeongbok.url, '네이티브 대표 사진(thumbWidth 없음)은 원래 URL 그대로');
platform.OS = nativePlatform;
// 공개 상세 화면이 실제로 그 값을 넘긴다 (웹만 500, 네이티브는 undefined)
const browseDetail = fs.readFileSync(path.join(root, 'app/browse/[id].tsx'), 'utf8');
assert.ok(browseDetail.includes("thumbWidth={Platform.OS === 'web' ? 500 : undefined}"), '공개 상세 PlacePhoto 에 웹 전용 thumbWidth 500');
assert.ok(browseDetail.includes('maxThumbWidth={mobile && width < 480 ? 500 : undefined}') && browseDetail.includes("const mobile = Platform.OS === 'web' && width < 680;"), '휴대폰 폭의 웹만 500px 고정');
assert.ok(browseDetail.includes(`sizes="${HERO_SIZES}"`), '공개 상세 PlacePhoto 의 sizes');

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

// 사진 출처 링크(2026-12-27): 주소 없는 role="link"는 react-native-web이 Enter를 브라우저에 맡기고 브라우저도 클릭을 만들지 않아 키보드로 열리지 않았다.
// 웹은 설치된 react-native-web으로 실제로 그려 <a href>인지, 앱은 예전처럼 Linking으로 여는지 본다. 실제 키 입력은 e2e/photo_smoke.py가, 공용 부품은 test-address-link.cjs가 맡는다.
{
  const React = require('react');
  const { renderToStaticMarkup } = require('react-dom/server');
  const { act, create } = require('react-test-renderer');
  global.IS_REACT_ACT_ENVIRONMENT = true;
  const credited = { ...photo, license: 'CC BY-SA 4.0', source_url: 'https://commons.wikimedia.org/wiki/File:A.jpg', license_url: 'https://creativecommons.org/licenses/by-sa/4.0/', original_url: 'https://upload.wikimedia.org/a.jpg?x=1&y=2' };
  const expected = [['사진 출처', credited.source_url], ['사진 이용 조건', credited.license_url], ['원본 사진', credited.original_url]];
  const loadCredit = reactNative => load(path.join(root, 'src/components/place-photo.tsx'), {
    react: React, 'react-native': reactNative, 'react-native-svg': { __esModule: true, default: 'Svg', Path: 'Path', Rect: 'Rect', Circle: 'Circle' },
    '@/theme': { colors: {}, fonts: {} }, '@photospot/client': license,
    '@/components/address-link': load(path.join(root, 'src/components/address-link.tsx'), { react: React, 'react-native': reactNative }),
  }).PhotoCredit;
  const html = props => renderToStaticMarkup(React.createElement(loadCredit({ ...require('react-native-web'), Platform: { OS: 'web' } }), props));
  const attribute = (tag, name) => new RegExp(` ${name}="([^"]*)"`).exec(tag)?.[1].replaceAll('&amp;', '&');
  const linkTags = markup => [...markup.matchAll(/<(\w+)([^>]*role="link"[^>]*)>(.*?)<\/\1>/g)].map(([, tag, attributes, body]) => ({ tag, attributes, title: body.replace(/<[^>]*>/g, '') }));
  const web = linkTags(html({ photo: credited }));
  assert.deepEqual(web.map(l => [l.title, attribute(l.attributes, 'href')]), expected, '웹 출처 링크 3개는 실제 주소(href)가 있어야 키보드 Enter로 열린다');
  for (const link of web) {
    assert.equal(link.tag, 'a', `${link.title}: <a>로 그린다`);
    assert.equal(attribute(link.attributes, 'target'), '_blank', `${link.title}: 지금처럼 새 탭`);
    assert.equal(attribute(link.attributes, 'rel'), 'noopener', `${link.title}: Linking.openURL과 같은 noopener`);
  }
  assert.deepEqual(linkTags(html({ photo: credited, compact: true })).map(l => l.title), ['사진 출처', '사진 이용 조건'], '둘러보기의 접힌 안내는 두 개만');
  assert.deepEqual(linkTags(html({ photo: { ...credited, license_url: '' } })).map(l => l.title), ['사진 출처', '원본 사진'], '주소가 없는 항목은 링크를 그리지 않는다');

  const links = os => {
    const opened = [];
    const Credit = loadCredit({ Linking: { openURL: async url => { opened.push(url); } }, Platform: { OS: os }, Pressable: 'Pressable', Text: 'Text', View: 'View', StyleSheet: { create: s => s } });
    let tree; act(() => { tree = create(React.createElement(Credit, { photo: credited })); });
    return { opened, items: tree.root.findAllByType('Pressable').filter(n => n.props.accessibilityRole === 'link') };
  };
  {
    const { opened, items } = links('web'); let prevented = 0;
    act(() => items.forEach(n => n.props.onPress({ preventDefault() { prevented += 1; } })));
    assert.equal(prevented, 3, '웹은 브라우저의 기본 이동을 막는다(막지 않으면 두 번 열린다)');
    assert.deepEqual(opened, expected.map(([, url]) => url), '웹도 한 번씩만 연다');
  }
  for (const os of ['web', 'ios', 'android']) assert.ok(links(os).items.every(n => n.props.style.minHeight === 44), `${os}: 누르는 높이 44px 유지`);
  for (const os of ['ios', 'android']) {
    const { opened, items } = links(os);
    assert.ok(items.every(n => n.props.href === undefined && n.props.hrefAttrs === undefined), `${os}: 웹 속성을 넘기지 않는다`);
    act(() => items.forEach(n => n.props.onPress()));
    assert.deepEqual(opened, expected.map(([, url]) => url), `${os}: 예전처럼 한 번씩 연다`);
  }
}

platform.OS = 'ios';
const native = find(PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 72 } }), 'Image');
assert.equal(native.props.source.uri, thumbnailUrl(big, THUMB_WIDTH));
assert.equal(find(PlacePhoto({ photo, style: { width: 72 } }), 'img'), null);
const nativeCard = find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 500, style: { width: '100%', height: 220 } }), 'Image');
assert.equal(nativeCard.props.source.uri, thumbOf(500), '네이티브 카드는 반올림된 폭의 uri 하나');
assert.equal(nativeCard.props.srcSet, undefined);
assert.equal(find(PlacePhoto({ photo: cardOriginal, fit: 'cover', thumbWidth: 800, style: { width: '100%', height: 220 } }), 'Image').props.source.uri, thumbOf(960), '800 요청도 허용 폭 960으로');

// 2026-12-16 B안: fetchPriority prop은 웹 <img>에 camelCase 그대로 전달(React 19가 DOM fetchpriority로 옮긴다). 생략하면 속성 없음, 네이티브는 무시.
platform.OS = 'web';
assert.equal(find(PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 60 }, thumbWidth: THUMB_WIDTH, fetchPriority: 'low' }), 'img').props.fetchPriority, 'low', '갤러리 썸네일: low');
assert.equal(find(PlacePhoto({ photo: cardOriginal, naturalRatio: true, fetchPriority: 'high', style: { width: '100%', minHeight: 60 } }), 'img').props.fetchPriority, 'high', '공개 상세 대표 사진: high');
assert.equal(find(PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 60 } }), 'img').props.fetchPriority, undefined, '생략하면 fetchPriority 속성이 없다');
assert.equal(Object.keys(find(PlacePhoto({ photo, style: { width: 72, height: 60 } }), 'img').props).includes('fetchpriority'), false, '소문자 fetchpriority는 React 19 경고를 내므로 쓰지 않는다');
const prioritized = find(PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 60 }, thumbWidth: THUMB_WIDTH, fetchPriority: 'low' }), 'img');
assert.equal(prioritized.props.loading, 'lazy', 'fetchPriority를 줘도 lazy·src·srcset 규칙은 그대로');
assert.equal(prioritized.props.src, thumbnailUrl(big, THUMB_WIDTH));
assert.equal(prioritized.props.srcSet, undefined, '72px 칸 × 330 썸네일은 전과 같이 srcset 없음');
platform.OS = 'ios';
const nativePrioritized = find(PlacePhoto({ photo, fit: 'cover', style: { width: 72, height: 60 }, fetchPriority: 'low' }), 'Image');
assert.ok(nativePrioritized, '네이티브는 Image 그대로');
assert.equal(nativePrioritized.props.fetchPriority, undefined, '네이티브 Image에는 fetchPriority를 넘기지 않는다');
console.log('place-photo thumbnails ok');
