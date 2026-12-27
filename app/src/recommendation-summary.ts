import type { RecommendationItem } from '@photospot/client';
import { coverageLabel, isUnrated, photoScored } from '@/score-status';

type Metric = NonNullable<RecommendationItem['scoring']>['metrics'][number];

/** 카드에 쓰는 항목 이름: 상세의 지표 이름('퍼스널컬러 · 사진 색조')에서 마지막 마디. 연도가 앞서는 방문객 지표만 뜻이 통하게 바꾼다 */
const metricName = (m: Metric) => m.key.endsWith('.crowd_level') ? '방문객 수' : m.label.split(' · ').pop() ?? m.label;
/** 받침이 있으면 '이', 없으면 '가' */
const withSubject = (word: string) => {
  const code = word.charCodeAt(word.length - 1) - 0xac00;
  return `${word}${code >= 0 && code < 11172 && code % 28 ? '이' : '가'}`;
};

/**
 * 추천 이유는 실제로 점수를 얻은 항목만 말한다 (2026-12-27). 배점을 다 받은 항목이 있으면 그 항목이 '맞아요',
 * 일부만 받은 항목뿐이면 '일부 맞아요'. 총점의 높고 낮음을 가르는 기준선은 두지 않고, 얻은 항목이 없으면 맞는다고 하지 않는다.
 */
function matchReason(evaluated: Metric[]) {
  const earned = evaluated.filter(m => (m.points ?? 0) > 0).sort((a, b) => (b.points ?? 0) - (a.points ?? 0));
  if (!earned.length) return null;
  const full = earned.filter(m => (m.points ?? 0) >= (m.maximum ?? m.weight));
  const named = full.length ? full : earned;
  const names = named.slice(0, 2).map(metricName).join(', ');
  return `${named.length > 2 ? `${names} 등 ${named.length}개 항목이` : withSubject(names)} 입력한 취향과 ${full.length ? '' : '일부 '}맞아요`;
}

/** Only evaluated, positive evidence may become a recommendation reason. */
export function recommendationSummary(item: RecommendationItem) {
  const scoring = item.scoring;
  const metrics = scoring?.metrics ?? [];
  const evaluated = metrics.filter(m => m.status === 'scored');
  const reason = matchReason(evaluated)
    ?? (scoring && !isUnrated(scoring) ? '확인된 조건을 비교했어요. 상세 근거를 살펴보세요'
    : '선택한 지역에서 둘러볼 수 있는 장소예요');
  const photo = scoring?.photo_analysis_pending ? '사진 분석 대기'
    : scoring?.basis === 'photo' ? (photoScored(metrics) ? '사진 분석 반영' : '사진 분석 자료 있음') : '사진 분석 미반영';
  return { reason, evidence: `${coverageLabel({ score: scoring?.score ?? null, metrics })} · ${photo}` };
}
