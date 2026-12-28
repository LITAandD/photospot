const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;
function load(file, modules = {}, globals = {}) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.resolve(__dirname, '../src', file), 'utf8'), {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true },
  }).outputText, { module: mod, exports: mod.exports, ...globals, require: name => {
    if (name === 'react') return React;
    if (name in modules) return modules[name];
    throw Error(name);
  }});
  return mod.exports;
}
const scoreStatus = load('score-status.ts');
const summary = load('recommendation-summary.ts', { '@/score-status': scoreStatus });
const item = { place_id: 'x', place_name: '테스트 장소', distance_m: 1000, reasons: [], hours: { closed: true, summary: '목 정기휴무' },
  scoring: { basis: 'photo', score: 60, metrics: [
    { key: 'pc_season.color_temp', label: '퍼스널컬러 · 사진 색조', status: 'scored', points: 28, maximum: 28, weight: 28 },
    { key: 'body_type.form', label: '체형 · 형태', status: 'pending', points: null, maximum: null, weight: 30 },
    { key: 'pc_tone.brightness', label: '퍼스널컬러 · 명도', status: 'scored', points: -6, maximum: 6, weight: 6 },
  ] } };
// 추천 이유는 실제로 점수를 얻은 항목만 말한다 (2026-12-27): 85점에도 17.5점에도 '잘 맞아요'였던 문구를 항목 근거로 바꿨다
const LABELS = { 'body_type.form': ['체형 · 형태', 30], 'pc_season.color_temp': ['퍼스널컬러 · 사진 색조', 28], 'pc_tone.brightness': ['퍼스널컬러 · 명도', 6], 'pc_tone.saturation': ['퍼스널컬러 · 채도', 6],
  'mbti_ei.crowd_level': ['MBTI · E/I · 2025 방문객', 10], 'mbti_sn.place_character': ['MBTI · S/N · 공간 설명', 10], 'mbti_tf.space_nature': ['MBTI · T/F · 건축·자연', 10] };
const reasonFor = (points) => summary.recommendationSummary({ ...item, scoring: { basis: 'photo', score: 1, metrics: Object.entries(LABELS).map(([key, [label, weight]]) =>
  ({ key, label, weight, status: key in points ? 'scored' : 'pending', points: points[key] ?? null, maximum: key in points ? weight : null })) } }).reason;
assert.equal(summary.recommendationSummary(item).reason, '사진 색조가 입력한 취향과 맞아요');
assert.equal(reasonFor({ 'body_type.form': 30, 'pc_season.color_temp': 28, 'mbti_tf.space_nature': 10, 'pc_tone.saturation': 6 }), '형태, 사진 색조 등 4개 항목이 입력한 취향과 맞아요');
assert.equal(reasonFor({ 'pc_season.color_temp': 28, 'mbti_tf.space_nature': 10 }), '사진 색조, 건축·자연이 입력한 취향과 맞아요');
assert.equal(reasonFor({ 'pc_season.color_temp': 14, 'pc_tone.saturation': 6 }), '채도가 입력한 취향과 맞아요', '배점을 다 받은 항목이 있으면 그 항목만 말한다');
assert.equal(reasonFor({ 'pc_season.color_temp': 14 }), '사진 색조가 입력한 취향과 일부 맞아요', '일부만 받은 항목뿐이면 일부 맞는다고 한다');
assert.equal(reasonFor({ 'mbti_ei.crowd_level': 1.1429 }), '방문객 수가 입력한 취향과 일부 맞아요');
for (const none of [{}, { 'mbti_tf.space_nature': 0 }, { 'pc_season.color_temp': 0, 'pc_tone.brightness': -6 }]) assert.doesNotMatch(reasonFor(none), /맞아요/, '얻은 항목이 없으면 맞는다고 하지 않는다');
assert.equal(summary.recommendationSummary(item).evidence, '평가 2/3항목 · 사진 분석 반영');
// 사진 분석이 있어도 퍼스널컬러·체형을 입력하지 않아 점수에 쓰지 않았으면 '반영'이라고 하지 않는다 ('평가 전'과 '사진 분석 반영'이 나란히 보이던 문제)
const evidenceFor = (points, value) => summary.recommendationSummary({ ...item, scoring: { basis: 'photo', score: value, metrics: Object.entries(LABELS).map(([key, [label, weight]]) =>
  ({ key, label, weight, status: key in points ? 'scored' : 'missing_input', points: points[key] ?? null, maximum: key in points ? weight : null })) } }).evidence;
assert.equal(evidenceFor({ 'mbti_tf.space_nature': 0 }, 0), '공간 분류 1/7항목 · 사진 분석 자료 있음');
assert.equal(evidenceFor({ 'mbti_tf.space_nature': 10 }, 12.5), '평가 1/7항목 · 사진 분석 자료 있음');
assert.equal(evidenceFor({ 'body_type.form': 0 }, 0), '평가 1/7항목 · 사진 분석 반영');
assert.match(summary.recommendationSummary({ ...item, scoring: null }).reason, /둘러볼/);
const { PlaceRecommendation } = load('components/place-recommendation.tsx', {
  'react-native': { Pressable: 'Pressable', Text: 'Text', View: 'View', StyleSheet: { create: (s) => s, flatten: (s) => Object.assign({}, ...(Array.isArray(s) ? s.flat(Infinity) : [s]).filter(Boolean)) } },
  '@photospot/client': { photoAllowsModifications: (photo) => !/공공누리.*3|by-nd/i.test(`${photo?.license ?? ''} ${photo?.license_url ?? ''}`) },
  '@/theme': { colors: {}, fonts: {}, radius: { card: 16, control: 12 } }, '@/recommendation-summary': summary, '@/score-status': scoreStatus,
  '@/components/place-photo': { PlacePhoto: 'PlacePhoto' }, '@/components/recommendation-badge': { RecommendationBadge: 'Badge' },
});
let tree;
act(() => { tree = create(React.createElement(PlaceRecommendation, { item, onPress() {} })); });
assert.ok(JSON.stringify(tree.toJSON()).includes('선택일 휴무'));
assert.ok(!JSON.stringify(tree.toJSON()).includes('오늘 휴무'));
// 2026-12-11 A안: 세로 사진 카드. 사진 없는 장소는 96px 자리, 사진 위에 겹치는 글자·배지 없음(사진 칸 형제들은 모두 body 아래)
const photoFrame = () => tree.root.findByType('PlacePhoto');
assert.equal(photoFrame().props.style.width, '100%');
assert.equal(photoFrame().props.style.height, 96, '사진 없는 장소는 96px 자리');
assert.equal(photoFrame().props.photo, null);
const sizes = tree.root.findAllByType('Text').map(n => [].concat(n.props.style).filter(Boolean).reduce((a, b) => ({ ...a, ...b }), {}).fontSize).filter(Boolean);
assert.ok(sizes.every(size => size >= 12), `카드 글자는 12px 이상: ${sizes}`);
act(() => tree.update(React.createElement(PlaceRecommendation, { item: { ...item, cover_photo: { url: 'https://upload.wikimedia.org/x.jpg', license: 'CC BY-SA 4.0', license_url: 'https://creativecommons.org/licenses/by-sa/4.0/' } }, onPress() {} })));
assert.equal(photoFrame().props.style.height, 220, '1열은 사진 220px');
assert.equal(photoFrame().props.thumbWidth, 500, '카드 폭에 맞는 위키미디어 허용 폭 썸네일을 요청한다 (2026-12-16 A안, 이전 800은 HTTP 400)');
assert.equal(photoFrame().props.maxThumbWidth, 500, '카드 srcset에 960w 없음 (2026-12-16 (나)): DPR 2~3에서도 500px 고정');
assert.equal(photoFrame().props.sizes, 'calc(100vw - 44px)', '1열 카드 폭 = 화면 폭 − 좌우 여백 22×2');
act(() => tree.update(React.createElement(PlaceRecommendation, { item: { ...item, cover_photo: { url: 'https://upload.wikimedia.org/x.jpg' } }, columns: 2, onPress() {} })));
assert.equal(photoFrame().props.style.height, 200, '2열 격자는 사진 200px');
assert.equal(photoFrame().props.sizes, '(min-width: 680px) 309px, calc((100vw - 44px) * 0.485)', '2열 칸 폭 = (min(100vw, 680) − 44) × 48.5%');
assert.ok(![].concat(tree.root.findByType('Pressable').props.style({ pressed: false })).filter(Boolean).some(st => st.flexBasis), '카드 폭은 화면의 격자 칸이 정한다 (웹 CardExposure 가 View 로 감싸므로)');
// 공공누리 3유형처럼 가공이 금지된 사진은 원래 비율(contain)을 PlacePhoto 가 지키고, 카드 모서리에 잘리지 않게 좌우로 들인다
act(() => tree.update(React.createElement(PlaceRecommendation, { item: { ...item, cover_photo: { url: 'https://tong.visitkorea.or.kr/a.jpg', license: '공공누리 제3유형' } }, onPress() {} })));
assert.equal(photoFrame().props.thumbWidth, undefined, '가공 금지 사진은 썸네일을 요청하지 않는다');
assert.equal(photoFrame().parent.props.style.paddingHorizontal, 16);
act(() => tree.unmount());

act(() => { tree = create(React.createElement(PlaceRecommendation, { item, publicView: true, distanceOrigin: '서울 종로·북촌', onPress() {} })); });
const publicCard = JSON.stringify(tree.toJSON());
assert.equal(tree.root.findByType('PlacePhoto').props.photo, null);
assert.equal(tree.root.findAll(n => n.props.testID === 'compact-photo-placeholder').length, 1);
const spoken = tree.root.findByType('Pressable').props.accessibilityLabel;
assert.equal(spoken.split('테스트 장소').length - 1, 1);
assert.ok(spoken.includes('선택일 휴무') && spoken.includes('목 정기휴무') && spoken.includes('서울 종로·북촌'));
// 읽어 주는 이름의 운영시간 문구는 화면에 보이는 줄과 같은 말이다
const shownHours = () => [].concat(tree.root.find(n => n.props.testID === 'hours-summary').props.children).join('');
assert.ok(spoken.includes(shownHours()), `${spoken} ⊇ ${shownHours()}`);
act(() => tree.update(React.createElement(PlaceRecommendation, { item: { ...item, hours: { summary: '방문 전 확인 · 2026-11-12 기준', closed: false } }, publicView: true, distanceOrigin: '서울 종로·북촌', onPress() {} })));
assert.equal(shownHours(), '운영시간 · 방문 전 확인 · 2026-11-12 기준', "요약 앞에 '운영시간'을 한 번만 붙인다");
assert.ok(tree.root.findByType('Pressable').props.accessibilityLabel.includes('운영시간 · 방문 전 확인 · 2026-11-12 기준'), '만료 안내도 보이는 줄과 같은 말로 읽는다');
act(() => tree.update(React.createElement(PlaceRecommendation, { item, publicView: true, distanceOrigin: '서울 종로·북촌', onPress() {} })));

assert.ok(!publicCard.includes('추천해') && !publicCard.includes('평가 2/3'));
assert.equal(tree.root.findAllByType('Badge').length, 0);
assert.ok(publicCard.includes('서울 종로·북촌 기준') && publicCard.includes('(직선)'));
// 공개 카드의 긴 거리 문구는 운영시간 옆이 아니라 아래 한 줄(운영시간이 잘리지 않게, 검수 반려 2)
const publicDistance = tree.root.find(n => n.props.testID === 'place-distance');
assert.ok(!publicDistance.parent.props.style || !publicDistance.parent.props.style.flexDirection, '공개 카드 거리는 가로 줄 안에 두지 않는다');
assert.equal(tree.root.findAll(n => n.props.testID === 'public-feature').length, 0);
assert.ok(publicCard.includes('사진 준비 중'));
act(() => tree.update(React.createElement(PlaceRecommendation, { item: { ...item, public_facts: [{ kind: 'setting', label: '공간', value: '실내 전시실' }] }, publicView: true, onPress() {} })));
assert.ok(JSON.stringify(tree.toJSON()).includes('실내 전시실'));
act(() => tree.update(React.createElement(PlaceRecommendation, { item: { ...item, cover_photo: { url: 'https://example.org/photo.jpg' } }, publicView: true, onPress() {} })));
assert.equal(tree.root.findByType('PlacePhoto').props.photo.url, 'https://example.org/photo.jpg');
assert.equal(tree.root.findByType('PlacePhoto').props.label, '');
assert.equal(tree.root.findAll(n => n.props.testID === 'compact-photo-placeholder').length, 0);
act(() => tree.unmount());

const { PlaceHours } = load('components/place-hours.tsx', {
  '@photospot/client': { googleMapUrl: () => null, naverMapUrl: () => null }, '@/analytics': { track() {} },
  'react-native': { Linking: {}, Pressable: 'Pressable', View: 'View' }, '@/components/address-link': { AddressLink: 'AddressLink' },
  '@/components/ui': { Body: 'Body', Button: 'Button', Card: 'Card', Muted: 'Muted', SectionRow: 'SectionRow' },
  '@/components/section-card': { SectionCard: 'SectionCard', SECTION_BODY: {} },
});
act(() => { tree = create(React.createElement(PlaceHours, { compact: true, place: { name: 'Cafe', hours: {
  summary: '방문 전 확인 · 2026-10-06 기준', stale: true, weekly_hours: ['월–금 10:00–20:00'], notes: ['임시휴무 확인'],
  checked_at: '2026-10-06', source_label: '공식 안내', source_url: 'https://example.com'
} } })); });
// 만료된 시간표: 요약('방문 전 확인 · 날짜 기준')과 이유 한 줄만 보이고, 시간표·출처는 펼쳐야 나온다
assert.ok(JSON.stringify(tree.toJSON()).includes('방문 전 확인 · 2026-10-06 기준'));
assert.ok(JSON.stringify(tree.toJSON()).includes('등록된 시간표는 바뀌었을 수 있어요.'));
assert.ok(!JSON.stringify(tree.toJSON()).includes('10:00–20:00') && !JSON.stringify(tree.toJSON()).includes('2026-10-06 확인'));
act(() => tree.root.findByType('Pressable').props.onPress());
assert.ok(JSON.stringify(tree.toJSON()).includes('2026-10-06'));
assert.ok(JSON.stringify(tree.toJSON()).includes('임시휴무 확인'));
act(() => tree.unmount());

let callback, onVisibility, timer = null, disconnected = 0;
const sent = [], doc = { visibilityState: 'visible', addEventListener: (_, fn) => { onVisibility = fn; }, removeEventListener() {} };
class Observer { constructor(cb) { callback = cb; } observe() {} disconnect() { disconnected++; } }
const { CardExposure } = load('components/card-exposure.web.tsx', {
  'react-native': { View: 'View' }, '@/analytics': { track: async (...args) => { sent.push(args); return true; } },
}, { document: doc, IntersectionObserver: Observer, setTimeout: fn => { timer = fn; return 1; }, clearTimeout: () => { timer = null; } });
act(() => { tree = create(React.createElement(CardExposure, { placeId: 'x', requestId: 'request_1', rank: 1 }, 'card'), { createNodeMock: () => ({}) }); });
callback([{ intersectionRatio: 0.49 }]); assert.equal(timer, null); assert.equal(sent.length, 0);
callback([{ intersectionRatio: 0.6 }]); assert.equal(typeof timer, 'function');
callback([{ intersectionRatio: 0.1 }]); assert.equal(timer, null, 'scroll out cancels dwell');
callback([{ intersectionRatio: 1 }]); doc.visibilityState = 'hidden'; onVisibility(); assert.equal(timer, null);
doc.visibilityState = 'visible'; onVisibility(); timer(); assert.equal(sent.length, 1);
callback([{ intersectionRatio: 1 }]); assert.equal(timer, null, 'same request/place is not repeated');
act(() => tree.update(React.createElement(CardExposure, { placeId: 'x', requestId: 'request_2', rank: 1 }, 'card')));
callback([{ intersectionRatio: 1 }]); timer(); assert.equal(sent.length, 2);
assert.equal(sent[1][1].request_id, 'request_2');
act(() => tree.update(React.createElement(CardExposure, { placeId: 'x', requestId: 'request_3', rank: 1 }, 'card')));
callback([{ intersectionRatio: 1 }]);
act(() => tree.update(React.createElement(CardExposure, { placeId: 'x', requestId: 'request_3', rank: 1, active: false }, 'card')));
assert.equal(timer, null, 'covering modal cancels the impression');
act(() => tree.unmount()); assert.ok(disconnected >= 2);
// A Saju card must carry the same request ID from exposure into detail/save navigation.
const navigations = [];
const { RecommendationRow } = load('components/recommendation-row.tsx', {
  'expo-router': { useRouter: () => ({ push: v => navigations.push(v) }) },
  './card-exposure': { CardExposure: 'CardExposure' },
  './place-recommendation': { PlaceRecommendation: 'PlaceRecommendation' },
});
const { default: Saju } = load('../app/saju.tsx', {
  '@/analytics': { measuredRecommendations: fn => fn() },
  '@/components/card-exposure': { CardExposure: 'CardExposure' },
  'expo-router': { useLocalSearchParams: () => ({ date: '2026-11-12' }), useRouter: () => ({ push: v => navigations.push(v), setParams() {} }) },
  'react-native': { ActivityIndicator: 'ActivityIndicator', Linking: {}, Pressable: 'Pressable', Text: 'Text', View: 'View' }, '@/components/address-link': { AddressLink: 'AddressLink' },
  '@/api': { api: {}, today: () => '2026-11-12' },
  '@/components/ui': Object.fromEntries(['Body', 'Button', 'Card', 'ErrorBox', 'Muted', 'Screen', 'Title'].map(k => [k, k])),
  '@/components/shoot-plan': { ShootPlan: 'ShootPlan' },
  '@/components/place-recommendation': { PlaceRecommendation: 'PlaceRecommendation' },
  '@/components/recommendation-row': { RecommendationRow },
  '@/components/start-over': { StartOver: 'StartOver' },
  '@/hooks': { useRefocus() {}, useDocumentTitle() {}, useAsync: () => ({ data: { analytics_request_id: 'saju_request', daily: { deficient_labels: [] }, items: [item] } }) },
  '@/theme': { colors: {}, fonts: {} },
  '@/place-groups': { PLACE_GROUPS: [], placeGroupLabel: () => '전체' },
});
act(() => { tree = create(React.createElement(Saju)); });
act(() => tree.root.findByType('ShootPlan').props.onApply('2026-11-12'));
const exposureId = tree.root.findByType('CardExposure').props.requestId;
act(() => tree.root.findByType('PlaceRecommendation').props.onPress());
assert.equal(exposureId, 'saju_request');
assert.equal(navigations[0].params.request, exposureId);
assert.equal(navigations[0].params.id, item.place_id);
act(() => tree.unmount());
console.log('Usability: evidence-based card reason, selected-day closure, square photo, real exposure threshold/dwell/dedup/background cleanup pass.');
