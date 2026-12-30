// 둘러보기 상세(app/app/browse/[id].tsx) 배치. 2026-12-22 요청자 결정:
// 이름·주소 → 사진 → 사진 출처·이용 조건 → '방문 전 확인'(접힌 한 줄) → 촬영일 기준 방문 정보 → 나머지는 그대로.
// 2026-12-27 요청자 결정: 방문 정보 바로 아래에 '장소 소개' 카드(관광 기관의 소개가 저장소에 있을 때만). 방문 정보는 이용시간·쉬는 날·요금 세 줄.
// 화면을 실제로 그려 순서·펼침·사진 없는 장소를 확인한다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;

// 소개는 있는 장소가 드물다. 기본은 소개 없는 장소로 보고, 소개가 있는 경우는 아래에서 따로 본다
const { intro: sampleIntro, ...fixture } = JSON.parse(fs.readFileSync(path.resolve(__dirname, '../e2e/fixtures/public-detail.json'), 'utf8'));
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
    '@/components/address-link': tag('AddressLink'),
    '@/components/place-photo': tag('PlacePhoto', 'PhotoCredit'),
    '@/components/place-crowding': tag('PlaceCrowding'),
    '@/components/place-hours': tag('PlaceHours'),
    '@/components/browse-customization': tag('BrowseCustomize'),
    '@/share': { shareText: async () => 'copied', shareUrl: () => 'https://x', SHARE_NOTICE: {} },
    '@/components/visitor-examples': tag('VisitorExamples'),
    '@/components/public-visit-info': tag('PublicVisitInfo', 'PlaceIntro'),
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
    else if (['Title', 'PlacePhoto', 'PhotoCredit', 'PublicVisitInfo', 'PlaceIntro', 'PlaceCrowding', 'PlaceHours', 'VisitorExamples', 'BrowseCustomize'].includes(n.type)) out.push(n.type);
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
// 소개가 있는 장소만 방문 정보 바로 아래에 소개 카드. 주소 사이의 여러 칸 띄어쓰기는 한 칸으로 보인다
const introduced = load({ ...fixture, address: '강원특별자치도 강릉시   운정길 63', intro: sampleIntro }, 390);
assert.deepEqual(sequence(introduced), ['Title', 'PlacePhoto', 'PhotoCredit', '방문 전 확인', 'PublicVisitInfo', 'PlaceIntro', ...rest.slice(1)]);
assert.equal(introduced.root.findAll(n => n.type === 'Muted' && n.props.children === '강원특별자치도 강릉시 운정길 63').length, 1);
act(() => introduced.unmount());
// 예약 안내는 펼친 내용 안에 남는다
const booking = load({ ...fixture, facts: [...fixture.facts, { kind: 'reservation', label: '예약', value: '사전 예약 필요', source_label: '공식 안내', source_url: 'https://s', checked_at: '2026-12-01' }] }, 390);
act(() => booking.root.findByProps({ testID: 'visit-check-toggle' }).props.onPress());
assert.equal(booking.root.findByProps({ testID: 'visit-check' }).findAll(n => n.type === 'Muted' && n.props.children === '사전 예약 필요').length, 1);
act(() => booking.unmount());

// ---- 방문 정보 카드와 소개 카드의 내용 --------------------------------------------------------------------------------
{
  const compile = (file, modules) => {
    const mod = { exports: {} };
    vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src', file), 'utf8'), {
      compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
    }).outputText, { module: mod, exports: mod.exports, require: name => { if (name in modules) return modules[name]; throw Error(name); } });
    return mod.exports;
  };
  const opened = [];
  const { PublicVisitInfo, PlaceIntro } = compile('components/public-visit-info.tsx', {
    react: React, 'react-native': tag('Pressable', 'Text', 'View'), '@/public-visit': compile('public-visit.ts', {}),
    '@/theme': { colors: {}, fonts: {} }, './ui': tag('Body', 'Card', 'Muted'),
    './address-link': compile('components/address-link.tsx', { react: React, 'react-native': { Pressable: 'Pressable', Platform: { OS: 'web' } } }),
  });
  const text = n => typeof n === 'string' ? n : (n.children ?? []).map(text).join('');
  const draw = element => { let tree; act(() => { tree = create(element); }); return tree; };
  const visit = place => draw(React.createElement(PublicVisitInfo, { place: { ...fixture, ...place }, date: '2026-11-23', openSource: url => opened.push(url) }));
  const line = (tree, id) => text(tree.root.findByProps({ testID: id }));
  const links = tree => tree.root.findAll(n => n.type === 'Pressable' && n.props.accessibilityRole === 'link');

  const full = visit({});
  assert.equal(line(full, 'visit-hours'), '이용시간09:00–17:00입장 마감 16:00');
  assert.equal(line(full, 'visit-closed-days'), '쉬는 날매주 화요일휴궁일이 공휴일이면 다음 날 휴궁');
  assert.equal(line(full, 'visit-fee'), '요금대인 개인 3,000원(내국인 만 25~64세·외국인 만 19~64세). 무료·할인 대상은 공식 안내 확인', '요금 조건을 숨기지 않는다');
  assert.deepEqual(links(full).map(text), ['궁능유적본부 공식 관람 안내 · 2026-11-12 확인 ↗', '궁능유적본부 관람요금 · 2026-11-12 확인 ↗'], '출처·확인일이 누르지 않아도 보인다');
  assert.ok(links(full).every(n => n.props.style.minHeight >= 44), '출처 링크의 누르는 높이');
  assert.equal(full.root.findAll(n => n.type === 'Pressable' && n.props.accessibilityRole === 'button').length, 0, "'요금 조건·출처·확인일 ＋' 펼침 줄은 없다");
  assert.deepEqual(links(full).map(n => n.props.href), [fixture.hours.source_url, fixture.facts[1].source_url], '출처 링크에 실제 주소가 있어야 키보드 Enter로 열린다');
  act(() => links(full)[1].props.onPress({ preventDefault() {} }));
  assert.equal(opened.pop(), fixture.facts[1].source_url);

  // 일부만 있으면 없는 줄은 '확인 필요', 하나도 없으면 줄 대신 문장 하나. 빈칸·'-' 는 두지 않는다
  const feeOnly = visit({ hours: { ...fixture.hours, stale: true, summary: '방문 전 확인 · 2026-11-12 기준' } });
  assert.equal(line(feeOnly, 'visit-hours'), '이용시간확인 필요');
  assert.equal(line(feeOnly, 'visit-closed-days'), '쉬는 날확인 필요');
  assert.equal(links(feeOnly).length, 1, '보여 주지 않은 시간표의 출처는 달지 않는다');
  assert.equal(line(visit({ facts: [] }), 'visit-fee'), '요금확인 필요');
  for (const none of [{ hours: null, facts: [] }, { hours: { ...fixture.hours, stale: true }, facts: [] }]) {
    const empty = visit(none);
    assert.equal(line(empty, 'visit-empty'), '이용시간·쉬는 날·요금은 아직 확인된 정보가 없어요.방문 전에 지도나 공식 안내를 확인해 주세요.');
    assert.equal(empty.root.findAllByProps({ testID: 'visit-hours' }).length + links(empty).length, 0);
  }
  const closed = visit({ hours: { ...fixture.hours, closed: true, summary: '화 정기휴궁 (정규)' } });
  assert.equal(line(closed, 'visit-hours'), '이용시간선택일 휴관·휴무');

  const reference = { opening: '[평일] 09:00~17:00 입장 마감 16:30 [주말] 행사별 확인', closure: '월요일 (공휴일 제외)',
    admission: '어린이 무료 (특별전 제외)', source_label: '테스트 기관', source_url: 'https://example.test', checked_at: '2026-11-14' };
  const general = visit({ hours: null, facts: [], visit_reference: reference });
  assert.equal(line(general, 'visit-hours'), '이용시간[평일] 09:00~17:00\n입장 마감 16:30\n[주말] 행사별 확인');
  assert.equal(line(general, 'visit-closed-days'), '쉬는 날월요일 (공휴일 제외)');
  assert.equal(line(general, 'visit-fee'), '요금어린이 무료 (특별전 제외)');
  assert.deepEqual(links(general).map(text), ['테스트 기관 · 2026-11-14 확인 ↗']);
  assert.equal(line(visit({ hours: null, facts: [], visit_reference: { ...reference, opening: null } }), 'visit-hours'), '이용시간확인 필요');
  const protectedDay = visit({ hours: { ...fixture.hours, closed: true }, visit_reference: reference });
  assert.equal(line(protectedDay, 'visit-hours'), '이용시간선택일 휴관·휴무');
  assert.equal(line(protectedDay, 'visit-fee'), line(full, 'visit-fee'));
  assert.equal(links(protectedDay).length, 2);
  const stale = visit({ hours: { ...fixture.hours, provider: 'openstreetmap', stale: true }, facts: [], visit_reference: reference });
  assert.equal(line(stale, 'visit-hours'), line(general, 'visit-hours'));
  assert.equal(line(visit({ ...fixture, hours: { ...fixture.hours, stale: true }, visit_reference: reference }), 'visit-hours'), '이용시간확인 필요');

  const intro = excerpt => draw(React.createElement(PlaceIntro, { intro: { excerpt, source_label: '부산관광공사', source_url: 'https://s', checked_at: '2026-11-13' }, openSource: url => opened.push(url) }));
  assert.equal(text(intro('백사장이 있다.').root.findByProps({ testID: 'place-intro' })), '장소 소개백사장이 있다.부산관광공사 · 2026-11-13 확인 ↗');
  assert.match(text(intro('잘 갖춰져 있어').root.findByProps({ testID: 'place-intro' })), /있어…부산/, '문장 중간에서 끊긴 발췌는 말줄임표');
}
console.log('browse detail order: photo + credit, visit check row, visit info OK');
