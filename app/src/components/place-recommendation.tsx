import type { RecommendationItem } from "@photospot/client";
import { photoAllowsModifications } from "@photospot/client";
import React from "react";
import { recommendationSummary } from "@/recommendation-summary";
import { shownScore } from "@/score-status";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { PlacePhoto } from "@/components/place-photo";
import { colors, fonts, radius } from "@/theme";
import { RecommendationBadge } from "@/components/recommendation-badge";
import type { PublicBrowseCard } from "@/public-browse";

/** 사진 칸 높이: 1열 220 / 2열(폭 600px 이상) 200 / 사진 없는 장소 96 (2026-12-11 A안) */
export const PHOTO_HEIGHT = { single: 220, grid: 200, empty: 96 } as const;
/** 카드 사진의 위키미디어 썸네일 폭(허용 폭 500, 2026-12-12 A안). 800은 허용 폭이 아니라 HTTP 400 뒤 원본급을 다시 받았다.
 * 1열 카드(390px 화면 → 346px)는 DPR 1에 맞는다. DPR 2~3에서도 더 큰 썸네일(960w·1280w)을 받지 않고 500px 고정
 * (maxThumbWidth, 2026-12-16 요청자 결정 (나)): srcset이 붙지 않아 모바일 전송량이 500px 한 장으로 끝난다. */
const CARD_THUMB_WIDTH = 500;
/** 카드의 CSS 폭(<img sizes>). Screen 본문은 maxWidth 680·좌우 여백 22(ui.tsx) → 내용 폭 min(100vw, 680) − 44.
 * 1열(600px 미만): 내용 폭 그대로. 2열(home·browse 격자, 칸 flexBasis 48.5%): 680px 이상 636 × 0.485 ≈ 309px, 그 아래는 비율 계산. */
const CARD_SIZES = { 1: 'calc(100vw - 44px)', 2: '(min-width: 680px) 309px, calc((100vw - 44px) * 0.485)' } as const;

/** columns: 2열 격자(폭 600px 이상)면 사진을 200px로 낮춘다. 카드 폭 자체는 화면이 감싸는 칸(CardExposure 바깥)에서 정한다 */
type CardProps = { onPress: () => void; distanceOrigin?: string; columns?: 1 | 2 } & (
  { publicView: true; item: PublicBrowseCard } | { publicView?: false; item: RecommendationItem }
);
/**
 * 세로 사진 카드. 사진(위) → 이름·정합도 → 요약 한 줄 → 근거·운영시간·거리.
 * 사진 위에는 글자·배지를 겹치지 않는다. 공공누리 3유형·CC BY-ND처럼 가공이 금지된 사진은 PlacePhoto가 contain 으로 두고,
 * 여기서는 좌우 16px 안쪽으로 들여 카드의 둥근 모서리에도 잘리지 않게 한다.
 */
export function PlaceRecommendation({ item, onPress, publicView, distanceOrigin, columns = 1 }: CardProps) {
  const summary = publicView ? null : recommendationSummary(item);
  const closed = item.hours?.closed === true;   // 촬영일이 확인된 휴무일(서버 PlaceHours.closed)
  const photo = item.cover_photo ?? null;
  const protectedPhoto = !!photo && !photoAllowsModifications(photo);
  const photoHeight = !photo ? PHOTO_HEIGHT.empty : columns === 2 ? PHOTO_HEIGHT.grid : PHOTO_HEIGHT.single;
  const distance = `${publicView ? `${distanceOrigin ?? '도시 기준점'} 기준 · ` : ''}${(item.distance_m / 1000).toFixed(1)}km${publicView ? ' (직선)' : ''}`;
  const publicFeatures = publicView ? (item.public_facts ?? []).filter(f => ['setting', 'background', 'photo_point', 'recommended_time'].includes(f.kind)).slice(0, 2) : [];
  const cardLabel = [item.place_name, closed ? '선택일 휴무' : '', item.hours ? `운영시간 · ${item.hours.summary}` : '',
    ...publicFeatures.map(f => `${f.label} · ${f.value}`), summary?.reason, summary?.evidence, distance,
    !photo ? '사진 준비 중' : ''].filter(Boolean).join(', ');
  return <Pressable testID="place-card" onPress={onPress} accessibilityRole="button" accessibilityLabel={publicView ? cardLabel : undefined}
    style={({ pressed }) => [s.card, pressed && { backgroundColor: colors.accentSoft }]}>
    <View testID={photo ? undefined : 'compact-photo-placeholder'} style={protectedPhoto ? s.protectedFrame : undefined}>
      <PlacePhoto photo={photo} fit="cover" label="" thumbWidth={photo && !protectedPhoto ? CARD_THUMB_WIDTH : undefined} maxThumbWidth={CARD_THUMB_WIDTH} sizes={CARD_SIZES[columns]} style={{ width: '100%', height: photoHeight }} />
    </View>
    <View style={s.body}>
      <View style={s.row}>
        <Text testID="place-name" numberOfLines={2} style={s.name}>{item.place_name}</Text>
        {!publicView ? <RecommendationBadge score={item.scoring ? shownScore(item.scoring) : item.match_basis === "photo" && item.reasons.length ? item.score : item.fit_score} /> : null}
      </View>
      {closed ? <View testID="hours-closed" style={s.closed}><Text style={s.closedText}>선택일 휴무</Text></View> : null}
      {publicView ? publicFeatures.map((f, i) =>
        <Text key={i} testID="public-feature" numberOfLines={2} style={s.lead}>{f.label} · {f.value}</Text>)
        : <Text testID="recommendation-reason" numberOfLines={2} style={s.lead}>{summary?.reason}</Text>}
      <View style={s.row}>
        <View style={s.facts}>
          {!publicView ? <Text testID="recommendation-evidence" style={s.muted}>{summary?.evidence}</Text> : null}
          {item.hours ? <Text testID="hours-summary" numberOfLines={2} style={s.muted}>운영시간 · {item.hours.summary}</Text> : null}
          {!photo && publicView ? <Text style={s.muted}>사진 준비 중 · 확인된 방문 정보는 볼 수 있어요</Text> : null}
        </View>
        {/* 공개 카드의 거리 문구('… 기준 · 0.0km (직선)')는 길어서 옆에 두면 운영시간이 잘린다 → 아래 한 줄로 */}
        {!publicView ? <Text testID="place-distance" style={[s.muted, s.distance]}>{distance}</Text> : null}
      </View>
      {publicView ? <Text testID="place-distance" style={s.muted}>{distance}</Text> : null}
    </View>
  </Pressable>;
}

const s = StyleSheet.create({
  card: { borderRadius: radius.card, backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, overflow: "hidden" },
  protectedFrame: { paddingHorizontal: 16, backgroundColor: colors.divider },
  body: { paddingHorizontal: 16, paddingTop: 12, paddingBottom: 14, gap: 4 },
  row: { flexDirection: "row", alignItems: "flex-start", justifyContent: "space-between", gap: 12 },
  name: { flex: 1, fontFamily: fonts.semibold, fontSize: 17, lineHeight: 23, letterSpacing: -0.3, color: colors.ink },
  lead: { fontFamily: fonts.body, fontSize: 13, lineHeight: 19, color: colors.ink },
  facts: { flex: 1, gap: 2 },
  muted: { fontFamily: fonts.body, fontSize: 13, lineHeight: 19, color: colors.muted },
  distance: { flexShrink: 0, textAlign: "right" },
  closed: { alignSelf: "flex-start", borderRadius: 6, paddingHorizontal: 6, paddingVertical: 2, backgroundColor: "#F7E6DF" },
  closedText: { fontFamily: fonts.semibold, fontSize: 12, lineHeight: 16, color: colors.terracotta },
});
