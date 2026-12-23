// 둘러보기 상세(app/app/browse/[id].tsx) 배치. 2026-12-22 요청자 결정:
// 이름·주소 → 사진 → 사진 출처·이용 조건 → '방문 전 확인'(접힌 한 줄) → 촬영일 기준 방문 정보 → 나머지는 그대로.
// 화면을 실제로 그려 순서·펼침·사진 없는 장소를 확인한다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

const fixture = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../e2e/fixtures/public-detail.json'), 'utf8'));
const tag = (...names) => Object.fromEntries(names.map(n => [n, n]));
function load(place, width) {
  const modules = {
    react: React,
    'react-native': { ...tag('ActivityIndicator', 'Pressable', 'Text', 'View'), Linking: { openURL: () => Promise.resolve() }, Platform: { OS: 'web' }, useWindowDimensions: () => ({ width }) },
    'expo-router': { useRouter: () => ({ dismissTo() {} }), useLocalSearchParams: () => ({ id: place.place_id }) },
    '@photospot/client': { naverMapUrl: () => 'https://map.naver.com' },
    '@/format-date': { formatVisitDate: d => d },
    '@/api': { DEMO: true, today: () => '2026-11-23' },
    '@/analytics': { track: () => Promise.resolve() },
    '@/browse-context': { browseContext: () => ({ city: 'seoul', date: '2026-11-23', place: place.place_id }), browseHref: () => '/browse' },
    '@/public-browse': { BrowseError: class extends Error {}, fetchBrowse: () => {} },
    '@/hooks': { errorMessage: String, useAsync: () => ({ data: place, loading: false, error: null, reload() {} }), useNoIndex() {}, useDocumentTitle() {} },
    '@/components/ui': tag('Body', 'Button', 'Card', 'ErrorBox', 'Muted', 'SectionRow', 'Title', 'Screen'),
    '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: {} },
    '@/components/place-photo': tag('PlacePhoto', 'PhotoCredit'),
    '@/components/place-crowding': tag('PlaceCrowding'),
    '@/components/place-hours': tag('PlaceHours'),
    '@/components/browse-customization': tag('BrowseCustomize'),
    '@/share': { shareText: async () => 'copied', shareUrl: () => 'https://x', SHARE_NOTICE: {} },
    '@/components/visitor-examples': tag('VisitorExamples'),
    '@/components/public-visit-info': tag('PublicVisitInfo'),
    '@/theme': { colors: {}, fonts: {} },
  };
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../app/browse/[id].tsx'), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, { module: mod, exports: mod.exports, encodeURIComponent, require: name => { if (name in modules) return modules[name]; throw Error(name); } });
  let tree;
  act(() => { tree = create(React.createElement(mod.exports.default)); });
  return tree;
}
// 화면에 그려진 순서대로 이름을 늘어놓는다
const sequence = tree => {
  const out = [];
  const text = n => typeof n === 'string' ? n : (n.children ?? []).map(text).join('');
  const walk = n => {
    if (!n || typeof n === 'string') return;
    if (n.props.testID === 'visit-check') out.push('방문 전 확인');
    else if (n.type === 'Muted' && text(n) === '사진 준비 중') out.push('사진 준비 중');
    else if (n.type === 'Muted' && text(n).includes('직선거리')) out.push('날짜·거리');
    else if (n.type === 'Body' && text(n) === '어디에서 찍을까요?') out.push('어디에서');
    else if (['Title', 'PlacePhoto', 'PhotoCredit', 'PublicVisitInfo', 'PlaceCrowding', 'PlaceHours', 'VisitorExamples', 'BrowseCustomize'].includes(n.type)) out.push(n.type);
    (n.children ?? []).forEach(walk);
  };
  [tree.toJSON()].flat().forEach(walk);
  return out;
};
const rest = ['PublicVisitInfo', '어디에서', '날짜·거리', 'PlaceCrowding', 'VisitorExamples', 'BrowseCustomize'];

for (const width of [320, 390, 1280]) {
  const tree = load(fixture, width);
  assert.deepEqual(sequence(tree), ['Title', 'PlacePhoto', 'PhotoCredit', '방문 전 확인', ...rest], `${width}px: 사진 → 출처 → 방문 전 확인 → 방문 정보`);
  // 출처는 사진과 한 묶음, '방문 전 확인'은 그 묶음 바로 다음
  const photoBlock = tree.root.findByType('PlacePhoto').parent;
  assert.ok(photoBlock.findByType('PhotoCredit'), '출처·이용 조건은 사진과 같은 묶음');
  const siblings = photoBlock.parent.children;
  assert.equal(siblings[siblings.indexOf(photoBlock) + 1].props.testID, 'visit-check', '사진 묶음과 방문 전 확인 사이에 다른 요소 없음');
  assert.equal(tree.root.findByProps({ testID: 'visit-check' }).props.style, undefined, '카드 모양은 공용 SectionCard 그대로(초점 테두리는 SectionRow 가 안쪽에 그린다)');
  // 사진 크기는 그대로: 원래 비율, 높이 제한 없음
  const photo = tree.root.findByType('PlacePhoto').props;
  assert.equal(photo.naturalRatio, true);
  assert.ok(!('maxHeight' in photo.style) && !('height' in photo.style), '사진 높이 제한 없음');

  const row = () => tree.root.findByProps({ testID: 'visit-check-toggle' });
  assert.equal(row().type, 'SectionRow');
  assert.equal(row().props.title, '방문 전 확인');
  assert.equal(row().props.detail, '시간표·휴관일·예약');
  assert.equal(row().props.headingLevel, 2);
  assert.equal(row().props.expanded, false, '처음에는 접혀 있다');
  act(() => row().props.onPress());
  assert.equal(row().props.expanded, true);
  assert.deepEqual(sequence(tree), ['Title', 'PlacePhoto', 'PhotoCredit', '방문 전 확인', 'PlaceHours', ...rest], '펼친 내용은 줄 바로 아래, 방문 정보 위');
  act(() => row().props.onPress());
  assert.equal(tree.root.findAllByType('PlaceHours').length, 0, '다시 누르면 접힌다');
  act(() => tree.unmount());
}
// 사진이 없는 장소: 안내 글 다음에 같은 줄
const bare = load({ ...fixture, cover_photo: null }, 390);
assert.deepEqual(sequence(bare), ['Title', '사진 준비 중', '방문 전 확인', ...rest]);
act(() => bare.unmount());
// 예약 안내는 펼친 내용 안에 남는다
const booking = load({ ...fixture, facts: [...fixture.facts, { kind: 'reservation', label: '예약', value: '사전 예약 필요', source_label: '공식 안내', source_url: 'https://s', checked_at: '2026-12-01' }] }, 390);
act(() => booking.root.findByProps({ testID: 'visit-check-toggle' }).props.onPress());
assert.equal(booking.root.findByProps({ testID: 'visit-check' }).findAll(n => n.type === 'Muted' && n.props.children === '사전 예약 필요').length, 1);
act(() => booking.unmount());
console.log('browse detail order: photo + credit, visit check row, visit info OK');
