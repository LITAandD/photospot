import type { ScoreExplanation } from '@photospot/client';

export const UNRATED = '평가 전';

/**
 * 화면에 점수 대신 '평가 전'을 보일 장소 (2026-12-27 결정 38). 표시만 정하고 점수 값·정렬은 서버가 준 그대로 쓴다.
 * - 총점이 비어 있는 곳
 * - 총점이 0이고 사진 4항목·공간 설명·방문객이 모두 미평가인 곳: 지도 등의 공간 분류(건축·자연) 하나만 비교해 0점이 된 경우다
 * 사진 등을 평가해서 0점인 곳은 0점 그대로 보인다.
 */
export function isUnrated({ score, metrics }: Pick<ScoreExplanation, 'score' | 'metrics'>) {
  return score == null || (score === 0 && metrics.every(m => m.status !== 'scored' || m.key.endsWith('.space_nature')));
}

/** 배지·정합도 영역에 보일 점수. 평가 전이면 null */
export const shownScore = (scoring: ScoreExplanation) => isUnrated(scoring) ? null : scoring.score;

/** 사진 4항목(색조·명도·채도·형태) 가운데 점수에 쓰인 것이 있는가. 사진 분석이 있어도 프로필을 입력하지 않았으면 쓰이지 않는다 */
export const photoScored = (metrics: ScoreExplanation['metrics']) =>
  metrics.some(m => m.status === 'scored' && /^(pc_season|pc_tone|body_type)\./.test(m.key));

/** '평가 5/7항목'. 평가 전인데 공간 분류만 비교한 곳은 '평가 전'과 엇갈려 읽히지 않게 '공간 분류 1/7항목' */
export function coverageLabel(scoring: Pick<ScoreExplanation, 'score' | 'metrics'>) {
  const evaluated = scoring.metrics.filter(m => m.status === 'scored').length;
  return `${evaluated && isUnrated(scoring) ? '공간 분류' : '평가'} ${evaluated}/${scoring.metrics.length}항목`;
}
