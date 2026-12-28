// '평가 전' 표시 규칙 (2026-12-27 결정 38): 화면 표시만 정하고 점수 값은 바꾸지 않는다. 배지·원 그래프·낭독기 이름이 같은 말을 쓴다.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const React = require('react');
const { act, create } = require('react-test-renderer');
global.IS_REACT_ACT_ENVIRONMENT = true;
const source = (file) => fs.readFileSync(path.resolve(__dirname, '..', file), 'utf8');
function load(file, modules = {}) {
  const mod = { exports: {} };
  vm.runInNewContext(ts.transpileModule(source(file), { compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022, jsx: ts.JsxEmit.React, esModuleInterop: true } }).outputText,
    { module: mod, exports: mod.exports, require: (name) => { if (name === 'react') return React; if (name in modules) return modules[name]; throw Error(name); } });
  return mod.exports;
}
const status = load('src/score-status.ts');
const KEYS = ['pc_season.color_temp', 'pc_tone.brightness', 'pc_tone.saturation', 'body_type.form', 'mbti_ei.crowd_level', 'mbti_sn.place_character', 'mbti_tf.space_nature'];
const scoring = (score, points, rest = 'pending') => ({ score, metrics: KEYS.map((key) => ({ key, status: key in points ? 'scored' : rest, points: points[key] ?? null })) });

const mapOnly = scoring(0, { 'mbti_tf.space_nature': 0 });
assert.equal(status.isUnrated(mapOnly), true, '공간 분류 하나만 비교해 0점');
assert.equal(status.isUnrated(scoring(0, { 'mbti_tf.space_nature': 0 }, 'missing_input')), true, '프로필을 덜 입력한 사람도 같다');
assert.equal(status.isUnrated(scoring(null, {})), true, '총점이 비어 있는 곳');
assert.equal(status.shownScore(mapOnly), null);
assert.equal(status.coverageLabel(mapOnly), '공간 분류 1/7항목');
assert.equal(status.coverageLabel(scoring(null, {})), '평가 0/7항목');
// 사진 4항목·공간 설명·방문객 중 하나라도 평가했으면 0점은 0점이다
for (const key of KEYS.slice(0, 6)) {
  const rated = scoring(0, { [key]: 0, 'mbti_tf.space_nature': 0 });
  assert.equal(status.shownScore(rated), 0, key);
  assert.equal(status.coverageLabel(rated), '평가 2/7항목', key);
}
assert.equal(status.shownScore(scoring(0, { 'pc_tone.brightness': -6, 'pc_tone.saturation': 6, 'mbti_tf.space_nature': 0 })), 0, '더하고 빼서 0점도 0점');
assert.equal(status.shownScore(scoring(12.5, { 'mbti_tf.space_nature': 10 })), 12.5, '공간 분류로 점수를 얻은 곳은 그 점수');
assert.equal(mapOnly.score, 0, '점수 값은 그대로 둔다');

const native = { Text: 'Text', View: 'View' }, theme = { colors: {}, fonts: {} };
const texts = (tree) => tree.root.findAllByType('Text').map((n) => [].concat(n.props.children).join(''));
let tree;
const { RecommendationBadge } = load('src/components/recommendation-badge.tsx', { 'react-native': native, '@/theme': theme, '@/score-status': status });
for (const [score, label] of [[null, '평가 전'], [undefined, '평가 전'], [0, '정합도 0점'], [12.5, '정합도 12.5점']]) {
  act(() => { tree = create(React.createElement(RecommendationBadge, { score })); });
  assert.deepEqual(texts(tree), [label]);
  act(() => tree.unmount());
}
const { ScorePie } = load('src/components/score-pie.tsx', { 'react-native': native, '@/theme': theme, '@/score-status': status, 'react-native-svg': { __esModule: true, default: 'Svg', Circle: 'Circle', Path: 'Path' } });
act(() => { tree = create(React.createElement(ScorePie, { score: null })); });
assert.equal(tree.root.findByProps({ testID: 'score-total' }).props.children, '평가 전');
assert.match(tree.root.findByProps({ testID: 'score-pie' }).props.accessibilityLabel, /^정합도 평가 전\. 점수를 얻은 항목이 없어요\.$/);
assert.ok(!texts(tree).some((t) => /0점|\/ 100/.test(t)), texts(tree).join(' | '));
act(() => tree.unmount());
// 카드와 상세가 같은 규칙을 거친다. 서버 점수를 바로 배지에 넣으면 '0점'으로 되돌아간다
assert.match(source('src/components/place-recommendation.tsx'), /score=\{item\.scoring \? shownScore\(item\.scoring\)/);
assert.match(source('app/place/[id].tsx'), /score=\{best\?\.scoring \? shownScore\(best\.scoring\) : p\.scoring \? shownScore\(p\.scoring\)/);
for (const file of ['app/home.tsx', 'src/components/score-pie.tsx', 'src/components/recommendation-badge.tsx']) assert.doesNotMatch(source(file), /산정 전/, file);
// 성향 화면(온보딩 3/3)에 내부용 메모를 두지 않는다. J/P 는 점수에 쓰지 않지만 네 글자가 다 모여야 MBTI 가 저장된다는 것은 알린다
const traits = source('app/onboarding/traits.tsx');
assert.doesNotMatch(traits, /검토안|배점 제외|판단 예정|문구 확인/);
assert.match(traits, /아직 추천 점수에는 반영하지 않아요\. MBTI를 저장하려면 골라 주세요/);
const guide = source('src/components/score-explanation.tsx');
assert.doesNotMatch(guide, /검토안|도입할 항목/);
assert.match(guide, /J\/P: 일정 확정 \/ 자유 방문 취향이에요\. 아직 추천 점수에는 반영하지 않아요\./, "'정합도 판단 기준'도 성향 화면과 같은 뜻으로 말한다");
assert.match(traits, /mbti: next\.includes\("_"\) \? null : next/, '저장 조건이 바뀌면 위 안내도 고친다');
console.log('Score status: map-class-only zero and empty totals read 평가 전, measured zeros keep 0점, badge/pie/accessible name agree.');
