import type { PublicPlace } from './public-browse';

type Hours = PublicPlace['hours'];
// Only an unambiguous, single, same-day interval is suitable for a compact clock.
const INTERVAL = /^(?:[월화수목금토일]\s+)?((?:[01]\d|2[0-3]):[0-5]\d)[–~−-]((?:[01]\d|2[0-3]):[0-5]\d)(?:\s+\((?:정규|특별 일정|공식 날짜별)\))?$/;
const minutes = (time: string) => Number(time.slice(0, 2)) * 60 + Number(time.slice(3));
const clock = (value: number) => `${String(Math.floor(value / 60)).padStart(2, '0')}:${String(value % 60).padStart(2, '0')}`;
/** 시간을 알 수 없을 때의 제목. 목록 카드의 '운영시간 · 방문 전 확인 · (날짜) 기준'(pipeline/hours_copy.py)과 같은 말을 쓴다 */
export const CHECK_BEFORE_VISIT = '운영시간은 방문 전 확인해 주세요';

export function visitHours(hours: Hours) {
  if (!hours || hours.stale || hours.schedule_kind === 'source_text') {
    return { status: 'unknown', title: CHECK_BEFORE_VISIT, cutoff: null } as const;
  }
  if (hours.closed) return { status: 'closed', title: '선택일 휴관·휴무', cutoff: null } as const;
  const interval = INTERVAL.exec(hours.summary.trim());
  if (!interval || minutes(interval[2]) <= minutes(interval[1])) {
    // Keep verified overnight/24h/split schedules readable, but do not infer a deadline.
    // '공식 안내 확인': 촬영일이 공식 게시 범위 밖(pipeline/hours_copy.py). '확인 필요'는 바뀌기 전 서버 문구(캐시된 응답)
    const unknown = /확인 필요|공식 안내 확인/.test(hours.summary);
    return { status: unknown ? 'unknown' : 'guidance', title: hours.summary.replace(/^[월화수목금토일]\s+/, ''), cutoff: null } as const;
  }
  let cutoff: string | null = null;
  if (hours.provider === 'official' && hours.source_url && hours.checked_at) {
    const candidates = hours.notes.filter(note => /입장\s*마감/.test(note));
    // Conditional or conflicting instructions remain in details, not an inferred deadline.
    if (candidates.length === 1) {
      const explicit = /^입장\s*마감(?:은)?\s*((?:[01]\d|2[0-3]):[0-5]\d)[.]?$/.exec(candidates[0]);
      const relative = /^입장\s*마감(?:은)? 관람 종료 (\d{1,2})시간 전[.]?$/.exec(candidates[0]);
      const value = explicit ? minutes(explicit[1]) : relative ? minutes(interval[2]) - Number(relative[1]) * 60 : null;
      if (value !== null && value >= minutes(interval[1]) && value <= minutes(interval[2])) cutoff = clock(value);
    }
  }
  return { status: 'hours', title: `${interval[1]}–${interval[2]}`, cutoff } as const;
}

/** A compact lead, always shown together with the remaining conditions (admissionRest). */
export function admissionLead(value: string) {
  const lead = value.split(/\s+[（(]/, 1)[0].trim();
  return lead.length && lead.length <= 40 ? lead : value;
}
/** 요금 줄에서 lead 뒤에 이어 보여 줄 나머지(대상·조건). 줄인 것이 없으면 빈 글 */
export const admissionRest = (value: string) => value.slice(admissionLead(value).length).trim();

/** '이용시간' 줄에 넣을 말. 등록 정보가 없거나 오래됐으면 null(= '확인 필요'). 날짜·조건 때문에 시간을 못 보여 줄 때는 서버 문구(pipeline/hours_copy.py)를 그대로 쓴다 */
export function openingText(hours: Hours): string | null {
  if (!hours || hours.stale) return null;
  const view = visitHours(hours);
  return view.title === CHECK_BEFORE_VISIT ? hours.summary : view.title;
}

const CLOSURE = /(?:정기\s*)?휴(?:무|궁|관|점|장|원)(?:일)?/;
const DAY_NAMES = ['월', '화', '수', '목', '금', '토', '일'];
export type ClosedDays = { lead: string; rest: string[] };
/**
 * '쉬는 날' 줄. 등록된 요일별 시간표와 안내 문장에 적힌 것만 쓰고 짐작하지 않는다.
 * lead = '매주 화요일', '매월 마지막 월요일 · 1월 1일·설날·추석 당일' / rest = 예외 문장('휴궁일이 공휴일이면 다음 날 휴궁').
 * 일곱 요일의 시간이 모두 등록돼 있고 쉬는 날 안내가 없으면 '등록된 쉬는 날 없음'. 날짜별 시간·조건부 원문·오래된 시간표는 null(= '확인 필요').
 */
export function closedDays(hours: Hours): ClosedDays | null {
  if (!hours || hours.stale || (hours.schedule_kind ?? 'regular') !== 'regular') return null;
  const lead: string[] = [], rest: string[] = [], known = new Set<string>(), closed = new Set<string>();
  for (const line of hours.weekly_hours) {
    const [label, ...value] = line.split(' ');
    const days = label === '매일' ? DAY_NAMES : label === '월–금' ? DAY_NAMES.slice(0, 5) : label.split('·');
    if (!days.every(day => DAY_NAMES.includes(day))) return null;
    for (const day of days) { known.add(day); if (CLOSURE.test(value.join(' '))) closed.add(day); }
  }
  const weekly = DAY_NAMES.filter(day => closed.has(day));
  if (weekly.length) lead.push(`매주 ${weekly.join('·')}요일`);
  for (const note of hours.notes.filter(text => CLOSURE.test(text))) {
    const [first, ...others] = note.split(/\.\s+/).map(text => text.replace(/\.$/, '').trim()).filter(Boolean);
    const day = new RegExp(`^(.+?)\\s*(?:은|는)?\\s*${CLOSURE.source}$`).exec(first)?.[1];
    if (!day) { rest.push(note); continue; }
    // '화요일 휴궁'처럼 요일별 시간표와 같은 말은 되풀이하지 않는다
    if (!(weekly.length && new RegExp(`^(?:매주\\s*)?${weekly.join('·')}요일$`).test(day))) lead.push(day);
    rest.push(...others);
  }
  if (lead.length) return { lead: lead.join(' · '), rest };
  if (rest.length) return { lead: rest[0], rest: rest.slice(1) };
  return known.size === DAY_NAMES.length ? { lead: '등록된 쉬는 날 없음', rest: [] } : null;
}
