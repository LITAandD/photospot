// 장소 상세 접힘 섹션 (2026-12-11 A안): 운영시간·오행·참고 자료는 접혀 있고 정합도만 펼쳐진다.
// 대표 사진 위에는 아무것도 겹치지 않고, 스케치는 '촬영 팁' 행을 펼쳤을 때만 올라간다. 글자는 모두 12px 이상.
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
  }});
  return mod.exports;
}
const tag = (...names) => Object.fromEntries(names.map(n => [n, n]));
const rn = { Platform: { OS: 'web' }, Linking: { openURL: () => Promise.resolve() }, Pressable: 'Pressable', ScrollView: 'ScrollView', Text: 'Text', TextInput: 'TextInput', View: 'View', Image: 'Image',
  StyleSheet: { create: s => s, absoluteFill: {}, flatten: (s) => Object.assign({}, ...(Array.isArray(s) ? s.flat(Infinity) : [s]).filter(Boolean)) } };
const theme = loadTs('theme.ts', { 'react-native': rn });
const ui = { ...tag('Body', 'Button', 'Card', 'Label', 'Muted', 'ErrorBox'), SectionRow: 'SectionRow' };
const section = { SectionCard: 'SectionCard', SECTION_BODY: { paddingHorizontal: 16 } };
const common = { 'react-native': rn, '@/components/ui': ui, '@/components/address-link': { AddressLink: 'AddressLink' }, '@/components/section-card': section, '@/theme': theme, '@/analytics': { track() {} },
  '@photospot/client': { googleMapUrl: () => 'https://g', naverMapUrl: () => 'https://n', photoAllowsModifications: () => true } };
const fontSizes = tree => {
  const out = [];
  const walk = n => { if (!n || typeof n !== 'object') return; const st = [].concat(n.props?.style ?? []).flat(Infinity).filter(Boolean); for (const s of st) if (s.fontSize) out.push(s.fontSize); if (n.props?.size) out.push(n.props.size); (n.children ?? []).forEach(walk); };
  walk(tree.toJSON()); return out;
};
const header = (tree, id) => tree.root.findByProps({ testID: id });
const sectionCheck = (name, tree, id, expanded) => {
  const h = header(tree, id);
  assert.equal(h.type, 'SectionRow', `${name}: 머리는 SectionRow`);
  assert.equal(h.props.expanded, expanded, `${name}: 기본 펼침 ${expanded}`);
  assert.equal(h.props.headingLevel, 2, `${name}: 2단계 제목`);
  assert.ok(fontSizes(tree).every(v => v >= 12), `${name}: 12px 미만 글자 없음 ${fontSizes(tree)}`);
};
let tree;

// 운영시간: 접힘, 머리에 촬영일 요약, 펼치면 주간 시간표·출처 링크·지도 버튼
const { PlaceHours } = loadTs('components/place-hours.tsx', common);
const hours = { summary: '금 09:00–17:00 (정규)', stale: false, weekly_hours: ['월–금 09:00–17:00'], notes: [], checked_at: '2026-12-01', source_label: '공식 안내', source_url: 'https://s', provider: 'official', branch_name: '본관', schedule_kind: 'dated' };
act(() => { tree = create(React.createElement(PlaceHours, { place: { name: '경복궁', hours, place_group: 'travel' } })); });
sectionCheck('운영시간', tree, 'hours-toggle', false);
assert.equal(header(tree, 'hours-toggle').props.title, '관람·운영시간');
assert.equal(header(tree, 'hours-toggle').props.detail, '금 09:00–17:00 (정규)');
assert.ok(!JSON.stringify(tree.toJSON()).includes('월–금 09:00–17:00'), '접힌 상태에서는 주간 시간표가 없다');
assert.equal(tree.root.findAllByType('Button').length, 0, '접힌 상태에서는 지도 버튼이 없다');
act(() => header(tree, 'hours-toggle').props.onPress());
assert.equal(header(tree, 'hours-toggle').props.expanded, true);
assert.ok(JSON.stringify(tree.toJSON()).includes('월–금 09:00–17:00'));
assert.equal(tree.root.findAllByType('Button').length, 2);
act(() => tree.unmount());
act(() => { tree = create(React.createElement(PlaceHours, { place: { name: '카페', hours: null, place_group: 'cafe' } })); });
assert.equal(header(tree, 'hours-toggle').props.detail, '지도에서 확인');
act(() => tree.unmount());

// 오행: 접힘, 머리에 오행 이름·근거 종류
const { PlaceElements } = loadTs('components/place-elements.tsx', common);
act(() => { tree = create(React.createElement(PlaceElements, { profile: { label: '목(木)', basis: 'landscape', explanation: '물과 나무가 많은 공간', sources: [{ url: 'https://x', title: '출처' }], elements: ['wood'] } })); });
sectionCheck('오행', tree, 'elements-toggle', false);
assert.equal(header(tree, 'elements-toggle').props.detail, '목(木) · 경관·소재 해석');
assert.ok(!JSON.stringify(tree.toJSON()).includes('물과 나무'));
act(() => header(tree, 'elements-toggle').props.onPress());
assert.ok(JSON.stringify(tree.toJSON()).includes('물과 나무'));
act(() => tree.unmount());

// 참고 자료: 접힘, 머리에 '사진 명소 선정'
const { DiscoveryDetails } = loadTs('components/place-discovery.tsx', common);
act(() => { tree = create(React.createElement(DiscoveryDetails, { evidence: { photo_count: 3, curation: { note: '선정 이유', sources: [{ url: 'https://c', label: '큐레이션' }], checked_at: '2026-12-01' }, popularity: [] } })); });
sectionCheck('참고 자료', tree, 'discovery-toggle', false);
assert.equal(header(tree, 'discovery-toggle').props.detail, '사진 명소 선정');
act(() => tree.unmount());

// 정합도: 기본 펼침, 지표 줄은 보이고 설명문은 '점수 계산과 평가 범위' 안으로
const scoreStatus = loadTs('score-status.ts', {});
const { ScoreDetails } = loadTs('components/score-explanation.tsx', { ...common, '@/score-status': scoreStatus,
  '@/components/score-pie': { ScorePie: 'ScorePie' }, '@/components/score-disclosure': { ScoreDisclosure: 'ScoreDisclosure' } });
const scoring = { score: 77.5, basis: 'photo', note: '참고', total_weight: 100, evaluated_weight: 80, evidence_ready_count: 6, evidence_photo_id: 'p1', photo_selection: 'likes',
  metrics: [{ key: 'pc', label: '퍼스널컬러 · 사진 색조', status: 'scored', points: 28, maximum: 28, weight: 28 }, { key: 'ei', label: 'MBTI · E/I', status: 'pending', points: null, weight: 10 }] };
act(() => { tree = create(React.createElement(ScoreDetails, { scoring })); });
sectionCheck('정합도', tree, 'score-toggle', true);
assert.equal(header(tree, 'score-toggle').props.title, '정합도 77.5');
assert.equal(header(tree, 'score-toggle').props.detail, '평가 1/2항목');
assert.equal(tree.root.findAllByProps({ testID: 'score-metric-pc' }).length, 1, '지표 줄은 펼쳐져 보인다');
assert.equal(tree.root.findAllByProps({ testID: 'score-evidence-coverage' }).length, 1);
const findJson = (node, id) => { if (!node || typeof node !== 'object') return null; if (node.props?.testID === id) return node; for (const c of node.children ?? []) { const hit = findJson(c, id); if (hit) return hit; } return null; };
const methodJson = JSON.stringify(findJson(tree.toJSON(), 'score-method'));
assert.ok(methodJson.includes('미평가는 부적합 판정이 아니에요') && methodJson.includes('대표사진'), '설명문은 계산 방식 안에');
assert.ok(!JSON.stringify(findJson(tree.toJSON(), 'score-evidence-coverage')).includes('미평가는'), '근거 확보 줄은 설명문과 분리');
act(() => header(tree, 'score-toggle').props.onPress());
assert.equal(tree.root.findAllByProps({ testID: 'score-metric-pc' }).length, 0, '접으면 지표 줄도 숨는다');
act(() => tree.unmount());
// 평가 전(2026-12-27): 공간 분류만 비교해 0점인 곳은 숫자 대신 '평가 전', 건축·자연 0/10점 줄은 사실이므로 그대로 두고 까닭을 한 줄로 알린다
const nature = { key: 'mbti_tf.space_nature', label: 'MBTI · T/F · 건축·자연', status: 'scored', points: 0, maximum: 10, weight: 10 };
const color = { key: 'pc_season.color_temp', label: '퍼스널컬러 · 사진 색조', status: 'pending', points: null, maximum: null, weight: 28 };
const details = (value) => { act(() => { tree = create(React.createElement(ScoreDetails, { scoring: { ...scoring, ...value } })); }); };
details({ score: 0, metrics: [color, nature] });
assert.equal(header(tree, 'score-toggle').props.title, '정합도 평가 전');
assert.equal(header(tree, 'score-toggle').props.detail, '공간 분류 1/2항목', "'평가 전' 옆에 '평가 1/2항목'을 나란히 두지 않는다");
assert.equal(tree.root.findByType('ScorePie').props.score, null);
assert.equal(tree.root.findByProps({ testID: 'score-metric-mbti_tf.space_nature' }).props.summary, '0 / 10점');
const note = () => [].concat(tree.root.findByProps({ testID: 'score-unrated-note' }).findByType('Muted').props.children).join('');
assert.match(note(), /^사진·공간 설명·방문객 항목은 아직 점수에 반영하지 못했어요\. 아래 건축·자연 항목은 공간 분류만 비교한 결과예요\.$/);
act(() => tree.unmount());
details({ score: 0, metrics: [{ ...color, status: 'missing_input' }, nature] });
assert.match(note(), /^입력하지 않은 프로필 항목은 비교하지 않았어요\. 아래 건축/, '이용자가 입력하지 않아 빠진 것을 평가가 늦은 것처럼 말하지 않는다');
act(() => tree.unmount());
details({ score: null, metrics: [color] });
assert.equal(header(tree, 'score-toggle').props.title, '정합도 평가 전');
assert.equal(header(tree, 'score-toggle').props.detail, '평가 0/1항목');
assert.equal(tree.root.findAllByProps({ testID: 'score-unrated-note' }).length, 0);
act(() => tree.unmount());
details({ score: 0, metrics: [{ ...color, status: 'scored', points: 0, maximum: 28 }, nature] });
assert.equal(header(tree, 'score-toggle').props.title, '정합도 0', '사진을 평가해서 0점인 곳은 0점 그대로');
assert.equal(header(tree, 'score-toggle').props.detail, '평가 2/2항목');
assert.equal(tree.root.findByType('ScorePie').props.score, 0);
act(() => tree.unmount());

// 촬영 팁: 사진 위 겹침 없음, 스케치는 행을 펼쳤을 때만
const { PlacePoseGuide } = loadTs('components/place-pose-guide.tsx', { ...common, 'react-native-svg': { __esModule: true, default: 'Svg', G: 'G', Path: 'Path' },
  '@/pose-layout': loadTs('pose-layout.ts', {}), '@/poses': loadTs('poses.ts', {}),
  // 2026-12-17 E안: 대표 사진 썸네일 규칙(thumbnailUrl·thumbnailSrcSet)을 실제 place-photo.tsx 에서 읽는다 (검사 의미는 그대로)
  '@/components/place-photo': loadTs('components/place-photo.tsx', { ...common, 'react-native-svg': { __esModule: true, default: 'Svg', Svg: 'Svg', Circle: 'Circle', Path: 'Path', Rect: 'Rect' } }) });
const photo = { url: 'https://upload.wikimedia.org/a.jpg', attribution: 'a', keep_aspect_ratio: false, width: 1200, height: 900, license_url: 'https://creativecommons.org/licenses/by-sa/4.0/' };
act(() => { tree = create(React.createElement(PlacePoseGuide, { photo, name: '청계천', between: React.createElement('Text', { testID: 'between' }, '이름') })); });
act(() => { tree.root.findByProps({ testID: 'pose-photo-frame' }).props.onLayout({ nativeEvent: { layout: { width: 390, height: 292 } } }); });
// 2026-12-16 B안: 웹 대표 사진은 <img data-testid> 직접(fetchpriority 전달). 로드 알림은 전과 같이 onLoad
act(() => { tree.root.findByProps({ 'data-testid': 'pose-place-photo' }).props.onLoad(); });
const frame = tree.root.findByProps({ testID: 'pose-photo-frame' });
assert.equal(frame.findAllByType('Pressable').length, 0, '사진 위에 버튼이 없다');
assert.equal(frame.findAllByType('Text').length, 0, '사진 위에 글자·배지가 없다');
assert.equal(tree.root.findAllByProps({ testID: 'chalk-pose' }).length, 0, '접힌 상태에서는 스케치가 없다');
sectionCheck('촬영 팁', tree, 'pose-tips', false);
assert.match(header(tree, 'pose-tips').props.detail, /^포즈 \d+가지$/);
const order = tree.root.findAll(n => ['pose-photo-frame', 'between', 'pose-tips'].includes(n.props.testID)).map(n => n.props.testID);
assert.deepEqual(order, ['pose-photo-frame', 'between', 'pose-tips'], '사진 → 사이 내용(출처·이름) → 촬영 팁 행 순서');
act(() => header(tree, 'pose-tips').props.onPress());
assert.equal(tree.root.findAllByProps({ testID: 'chalk-pose' }).length, 1, '펼치면 스케치가 사진에 올라간다');
assert.ok(fontSizes(tree).every(v => v >= 12), `촬영 팁 펼침: 12px 미만 글자 없음`);
act(() => tree.unmount());

console.log('Place sections: hours/elements/discovery collapsed, score expanded with notes folded, pose guide without photo overlays, sketch only when opened, all text >= 12px.');
