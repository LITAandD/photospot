const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const ts = require('typescript');
const mod = { exports: {} };
vm.runInNewContext(ts.transpileModule(fs.readFileSync(path.join(__dirname, '../src/public-visit.ts'), 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText, { module: mod, exports: mod.exports });
const { visitHours, admissionLead, admissionRest, openingText, closedDays } = mod.exports;
const hours = { provider: 'official', schedule_kind: 'regular', source_url: 'https://royal.khs.go.kr/ROYAL/contents/R702000000.do', checked_at: '2026-11-12',
  stale: false, closed: false, summary: '월 09:00–17:00 (정규)', notes: ['입장 마감은 관람 종료 1시간 전'] };
assert.equal(visitHours(hours).title, '09:00–17:00');
assert.equal(visitHours(hours).cutoff, '16:00');
assert.equal(visitHours({ ...hours, summary: '월 09:00–18:30 (정규)' }).cutoff, '17:30', 'seasonal hours, not a hardcoded palace deadline');
assert.equal(visitHours({ ...hours, summary: '월 09:00–21:00 (정규)', notes: ['입장 마감 20:00'] }).cutoff, '20:00');
assert.equal(visitHours({ ...hours, summary: '화 정기휴궁 (정규)', closed: true }).status, 'closed');
for (const uncertain of [null, { ...hours, stale: true }, { ...hours, schedule_kind: 'source_text' }]) {
  assert.equal(visitHours(uncertain).status, 'unknown');
  assert.equal(visitHours(uncertain).cutoff, null);
}
assert.equal(visitHours({ ...hours, closed: true, stale: true }).status, 'unknown', 'expired closure is not a verified closure');
// 시간을 알 수 없을 때의 제목은 목록 카드('운영시간 · 방문 전 확인 · 날짜 기준')와 같은 말
for (const uncertain of [null, { ...hours, stale: true, summary: '방문 전 확인 · 2026-11-12 기준' }, { ...hours, schedule_kind: 'source_text', summary: '조건마다 달라요 · 시간표 확인' }]) {
  assert.equal(visitHours(uncertain).title, '운영시간은 방문 전 확인해 주세요');
}
// 촬영일이 공식 게시 범위 밖: 서버 문구를 그대로 제목으로, 상태는 unknown (바뀌기 전 문구도 같은 상태)
for (const summary of ['촬영일 시간은 공식 안내 확인', '촬영일 운영시간 · 공식 안내 확인']) {
  const view = visitHours({ ...hours, schedule_kind: 'dated', summary });
  assert.equal(view.status, 'unknown', summary);
  assert.equal(view.title, summary);
}
// 촬영일 요일이 지도에 등록되지 않음: 전과 같이 guidance
assert.equal(visitHours({ ...hours, provider: 'openstreetmap', summary: '촬영일 시간 미등록 · 시간표 확인' }).status, 'guidance');
assert.equal(visitHours({ ...hours, summary: '월 24시간 개방 (정규)' }).title, '24시간 개방 (정규)');
assert.equal(visitHours({ ...hours, summary: '월 24시간 개방 (정규)' }).status, 'guidance');
for (const overrides of [
  { provider: 'openstreetmap' }, { source_url: '' }, { checked_at: '' },
  { notes: [] }, { notes: ['토요일 입장 마감 16:00'] },
  { notes: ['입장 마감은 관람 종료 1시간 전', '입장 마감 15:30'] },
  { notes: ['입장 마감 08:00'] }, { notes: ['입장 마감 18:00'] },
  { notes: ['입장 마감은 관람 종료 24시간 전'] },
  { summary: '금 22:00–02:00 (정규)' },
  { summary: '월 09:00–17:00 / 야간 19:00–22:00 (특별 일정)' },
]) assert.equal(visitHours({ ...hours, ...overrides }).cutoff, null, JSON.stringify(overrides));
assert.equal(admissionLead('대인 개인 3,000원 (내국인 만 25~64세). 무료 대상은 공식 안내 확인'), '대인 개인 3,000원');
assert.equal(admissionLead('무료. 특별전은 별도 요금'), '무료. 특별전은 별도 요금');
// 줄인 요금 뒤의 조건은 버리지 않고 이어서 보여 준다
assert.equal(admissionRest('대인 개인 3,000원 (내국인 만 25~64세). 무료 대상은 공식 안내 확인'), '(내국인 만 25~64세). 무료 대상은 공식 안내 확인');
assert.equal(admissionRest('무료. 특별전은 별도 요금'), '');

// '이용시간' 줄: 없음·오래됨은 null(확인 필요), 그 밖에는 아는 만큼만
assert.equal(openingText(hours), '09:00–17:00');
assert.equal(openingText({ ...hours, summary: '화 정기휴궁 (정규)', closed: true }), '선택일 휴관·휴무');
assert.equal(openingText({ ...hours, schedule_kind: 'source_text', summary: '조건마다 달라요 · 시간표 확인' }), '조건마다 달라요 · 시간표 확인');
assert.equal(openingText({ ...hours, schedule_kind: 'dated', summary: '촬영일 시간은 공식 안내 확인' }), '촬영일 시간은 공식 안내 확인');
for (const none of [null, { ...hours, stale: true, summary: '방문 전 확인 · 2026-11-12 기준' }]) assert.equal(openingText(none), null);

// '쉬는 날' 줄: 저장소에 실제로 있는 시간표·안내 문장 모양
const week = (weekly_hours, notes = [], more = {}) => { const v = closedDays({ ...hours, weekly_hours, notes, ...more }); return v && [v.lead, ...v.rest]; };
const same = (actual, expected, message) => assert.equal(JSON.stringify(actual), JSON.stringify(expected), message);
same(week(['월·수·목·금·토·일 09:00–17:00', '화 정기휴궁'], ['촬영월 12월 기준 관람시간', '입장 마감은 관람 종료 1시간 전', '화요일 휴궁. 휴궁일이 공휴일이면 다음 날 휴궁', '야간 관람·특별 개방 일정은 별도 확인']),
  ['매주 화요일', '휴궁일이 공휴일이면 다음 날 휴궁'], '경복궁');
same(week(['월·화·수·목·금·일 09:30–17:30', '토 09:30–21:00'], ['매월 마지막 월요일 휴관. 공휴일이면 공휴일이 끝난 다음 날 휴관', '그 외 관람일 입장 마감 17:00', '1월 1일·설날·추석 당일 휴관. 공휴일·연도별 특별 일정은 공식 안내 확인']),
  ['매월 마지막 월요일 · 1월 1일·설날·추석 당일', '공휴일이면 공휴일이 끝난 다음 날 휴관', '공휴일·연도별 특별 일정은 공식 안내 확인'], '국립고궁박물관');
same(week(['매일 10:00–23:00'], ['라스트오더 22:00', '설날·추석 연휴 휴무. 해당 기간은 방문 전 매장에 확인']), ['설날·추석 연휴', '해당 기간은 방문 전 매장에 확인'], '학림다방');
same(week(['월–금 10:00–20:00', '토·일 10:00–21:00'], ['설날 및 추석 연휴 단축영업']), ['등록된 쉬는 날 없음'], '일곱 요일이 모두 등록됨');
same(week(['화·수·목·금·토 11:00–20:00', '월·일 휴무'], ['공개 지도에 등록된 시간이에요. 현장 운영 여부와 공휴일 변동은 출처에서 확인해 주세요.']), ['매주 월·일요일']);
same(week(['매일 10:00–20:00'], ['임시휴무는 매장에 문의']), ['임시휴무는 매장에 문의'], '모양을 모르는 문장은 그대로 보여 준다');
// 등록되지 않은 요일이 있으면 쉬는 날인지 알 수 없다
assert.equal(week(['월·화·수·목·금 09:00–18:00']), null);
for (const more of [{ stale: true }, { schedule_kind: 'source_text' }, { schedule_kind: 'dated' }]) assert.equal(week(['화 정기휴궁'], [], more), null, JSON.stringify(more));
assert.equal(week(['2026-12-27 (일) 09:00–21:00']), null);
assert.equal(closedDays(null), null);
console.log('public visit: closed/unknown/expired, official explicit/seasonal deadlines, ambiguous notes and fees OK');
