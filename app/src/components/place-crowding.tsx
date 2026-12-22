import React, { useEffect, useState } from 'react';
import type { CrowdSources, AreaObservation as Reading, ForecastDay } from '@photospot/client';
import { AppState, View } from 'react-native';
import { apiBaseUrl, DEMO, today } from '@/api';
import { colors } from '@/theme';
import { Body, Label, Muted, SectionRow } from './ui';
import { SECTION_BODY, SectionCard } from './section-card';

const base = (DEMO ? process.env.EXPO_PUBLIC_PREVIEW_API_URL ?? '' : apiBaseUrl).replace(/\/$/, '');
const prefix = base + (DEMO ? '/preview' : '/v1') + '/crowding';
const fiveMinutes = 300_000;

// Each indicator refreshes independently. No account, location, or profile is sent.
// path 가 null 이면 부르지 않는다(출처 조회 전, 또는 그 자료가 없는 장소). 경로가 바뀌면 이전 값을 지운다.
function usePublicData<T>(path: string | null, refresh = false) {
  const [value, setValue] = useState<T | null>(null);
  useEffect(() => {
    setValue(null);
    if (path === null) return;
    let active = true;
    let pending: AbortController | null = null;
    async function read() {
      if (pending) return;
      const controller = new AbortController();
      pending = controller;
      const timer = setTimeout(() => controller.abort(), 8000);
      try {
        const response = await fetch(prefix + path, { credentials: 'omit', signal: controller.signal });
        const next = response.ok ? await response.json() as T : null;
        if (active) setValue(next);
      } catch { if (active) setValue(null); }
      finally { clearTimeout(timer); pending = null; }
    }
    void read();
    const interval = refresh ? setInterval(read, fiveMinutes) : undefined;
    const sub = refresh ? AppState.addEventListener('change', s => { if (s === 'active') void read(); }) : undefined;
    return () => { active = false; pending?.abort(); clearInterval(interval); sub?.remove(); };
  }, [path, refresh]);
  return value;
}

// 관측은 만료 시각이 지나면 스스로 사라진다.
function useObservation(area: string | null) {
  const observation = usePublicData<Reading>(area === null ? null : '/areas/' + encodeURIComponent(area), true);
  const [, redraw] = useState(0);
  useEffect(() => {
    if (!observation) return;
    const remaining = Date.parse(observation.expires_at) - Date.now();
    if (remaining <= 0) return;
    const timer = setTimeout(() => redraw(n => n + 1), remaining + 1);
    const sub = AppState.addEventListener('change', () => redraw(n => n + 1));
    return () => { clearTimeout(timer); sub.remove(); };
  }, [observation]);
  if (!observation || !(Date.now() < Date.parse(observation.expires_at))) return null;
  const [day, time] = observation.observed_at.split('T');
  const stamp = (day === today() ? '' : day.slice(5) + ' ') + time.slice(0, 5);
  return { ...observation, stamp };
}

function shortDate(iso: string) {
  const d = new Date(iso + 'T00:00:00Z');
  return `${d.getUTCMonth() + 1}월 ${d.getUTCDate()}일(${'일월화수목금토'[d.getUTCDay()]})`;
}

type Trend = 'same' | 'less' | 'more';
function useForecast(placeId: string | null, visitDate: string) {
  const days = usePublicData<ForecastDay[]>(placeId === null ? null : '/places/' + encodeURIComponent(placeId) + '/forecast', true);
  const current = today();
  const available = days?.filter(day => day.date >= current);
  const selected = available?.find(day => day.date === visitDate);
  if (!selected) return null;
  // Compare with the nearest other returned date. The feed is chronologically sorted.
  const other = available?.filter(day => day.date !== visitDate).sort((a, b) =>
    Math.abs(Date.parse(a.date) - Date.parse(visitDate)) - Math.abs(Date.parse(b.date) - Date.parse(visitDate)))[0];
  const trend: Trend | null = other ? (selected.index === other.index ? 'same' : selected.index < other.index ? 'less' : 'more') : null;
  return { index: selected.index, other, trend };
}

// 서울시 공식 4단계. 색 없이 글로 정도를 알린다.
const LEVELS = ['여유', '보통', '약간 붐빔', '붐빔'] as const;
const TREND_SHORT: Record<Trend, string> = { same: '비슷하게 붐빌 전망', less: '덜 붐빌 전망', more: '더 붐빌 전망' };
const TREND_LONG: Record<Trend, string> = { same: '비슷하게 붐빌 전망이에요.', less: '선택일이 덜 붐빌 전망이에요.', more: '선택일이 더 붐빌 전망이에요.' };

// 시범 스위치. 빌드에 EXPO_PUBLIC_CROWD_PILOT=1 이 있을 때만 혼잡도 주소를 부른다(서버 쪽 PHOTOSPOT_SEOUL_PUBLIC_SAMPLE·관광공사 키와 함께 켠다).
// 꺼져 있으면 요청도 화면도 없다. 상세 화면을 열 때마다 공개 요청 한도(/preview/ 분당 120회)를 한 번 더 쓰지 않게 한다.
export const crowdPilotEnabled = process.env.EXPO_PUBLIC_CROWD_PILOT === '1';

export function PlaceCrowding(props: { placeId: string; visitDate: string }) {
  return crowdPilotEnabled ? <CrowdRow {...props} /> : null;
}

// 줄(52px)의 아래 여백 안으로 8px 올려 한 덩어리로 보이게 한다. 누름은 줄로 통과시켜 터치 영역 52px을 지킨다.
const SOURCE_LINE = { marginTop: -8, paddingHorizontal: 16, paddingBottom: 8, pointerEvents: 'none' } as const;

/**
 * 혼잡도 접힌 한 줄(2026-12-21 시안 안 2). 운영시간 줄과 같은 SectionCard + SectionRow.
 * 접힌 줄: 관측이 있으면 "주변 혼잡도 / 약간 붐빔 · 13:31 관측", 전망만 있으면 "방문일 붐빔 전망 / 지수 32 · 덜 붐빌 전망".
 * 줄 바로 아래 출처 한 줄은 접혀 있어도 늘 보인다(2026-12-22 요청자 결정). 버튼 밖의 글이라 버튼 이름·펼침 상태는 그대로다.
 * 펼치면 관측·전망 글과 출처·한계 안내를 한 카드 안에 보여 준다. 둘 다 없으면 아무것도 그리지 않는다.
 */
function CrowdRow({ placeId, visitDate }: { placeId: string; visitDate: string }) {
  const sources = usePublicData<CrowdSources>('/places/' + encodeURIComponent(placeId));
  const observation = useObservation(sources?.area ?? null);
  const forecast = useForecast(sources?.forecast ? placeId : null, visitDate);
  const [expanded, setExpanded] = useState(false);
  if (!observation && !forecast) return null;

  const step = observation ? LEVELS.indexOf(observation.level) + 1 : 0;
  const title = observation ? '주변 혼잡도' : '방문일 붐빔 전망';
  const detail = observation ? `${observation.level} · ${observation.stamp} 관측`
    : forecast!.trend ? `지수 ${forecast!.index} · ${TREND_SHORT[forecast!.trend]}` : `예상 지수 ${forecast!.index}`;
  const both = !!(observation && forecast);
  // 화면에 실제로 쓰인 자료의 출처만 적는다. 전망만 있을 때 서울시를 출처로 적지 않는다.
  // 둘 다면 320px에서도 한 줄이 되게 관광공사 자료 이름을 줄인다(전체 이름은 펼친 글에 그대로).
  const source = both ? '서울시 실시간 인구 · 한국관광공사 집중률 기준' : observation ? '서울시 실시간 인구 기준' : '한국관광공사 관광지 집중률 기준';

  return <SectionCard testID="place-crowding">
    <SectionRow title={title} detail={detail} expanded={expanded} headingLevel={2} testID="crowding-toggle" onPress={() => setExpanded(!expanded)} />
    <View testID="crowding-source" style={SOURCE_LINE}><Muted size={12}>{source}</Muted></View>
    {expanded ? <View style={SECTION_BODY}>
      {observation ? <View testID="area-observation" style={{ gap: 8 }}>
        {both ? <Label>지금 주변</Label> : null}
        <Body size={15}>{observation.area_name} 일대 · {observation.level}</Body>
        {step > 0 ? <Muted size={13}>4단계(여유·보통·약간 붐빔·붐빔) 중 {step}단계예요.</Muted> : null}
        <Muted size={12}>{observation.stamp} 관측 · 서울시 실시간 인구 · 한국시간 기준</Muted>
        <Muted size={12}>구역 전체의 인구 밀집 정도예요. 매장 내부 인원이나 대기 시간은 알 수 없어요.</Muted>
      </View> : null}
      {both ? <View aria-hidden importantForAccessibility="no-hide-descendants" style={{ height: 1, backgroundColor: colors.divider }} /> : null}
      {forecast ? <View testID="visit-forecast" style={{ gap: 8 }}>
        {both ? <Label>방문일 전망</Label> : null}
        <Body size={15}>{shortDate(visitDate)} · 예상 집중률 지수 {forecast.index}</Body>
        {forecast.other && forecast.trend ? <Muted>{shortDate(forecast.other.date)}와 비교하면 {TREND_LONG[forecast.trend]}</Muted> : null}
        <Muted size={12}>한국관광공사 관광지 집중률 · 이 관광지의 가장 붐비는 시기를 100으로 본 날짜별 상대 지수예요.</Muted>
      </View> : null}
    </View> : null}
  </SectionCard>;
}
