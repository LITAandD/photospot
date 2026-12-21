import React from "react";
import { StyleSheet, View } from "react-native";
import { PHOTO_HEIGHT } from "@/components/place-recommendation";
import { colors, radius } from "@/theme";

/**
 * 추천·둘러보기 목록을 불러오는 동안 실제 카드 자리를 미리 잡아 두는 장식용 자리표시 (2026-12-16 CLS 수정).
 * 목록이 오기 전 아래 요소(안내문·버튼)가 위로 올라왔다가 카드가 도착하며 밀리는 것을 막는다.
 * 겉모양 치수는 place-recommendation.tsx 의 실제 카드와 같게 맞춘다 (바꾸면 거기 값도 같이 본다):
 *   - 카드 테두리 1px 위아래 → 2
 *   - 사진 칸: PHOTO_HEIGHT.single 220 (1열) / PHOTO_HEIGHT.grid 200 (2열)
 *   - 본문: paddingTop 12 + 이름 줄 23 + (gap 4 + 글줄 19) × 3 + paddingBottom 14 = 118
 *     (홈 카드 본문 실제값 ≈ 119: 이름·배지 줄 26 + 요약 19 + 근거 19 + 운영시간 19 + 간격, 둘러보기 공개 카드는 특징 줄 수에 따라 95~141)
 *   → 카드 한 장 340px (1열) / 320px (2열). 격자 간격 14, 2열 칸 폭 48.5% 는 화면의 s.list·s.grid·s.cell 과 같다.
 * 글자는 넣지 않고 보조기기에서도 숨긴다 (불러오는 중 안내는 화면의 progressbar 가 읽어 준다).
 */
export function PlaceCardPlaceholder({ columns = 1, count }: { columns?: 1 | 2; count?: number }) {
  const cards = count ?? (columns === 2 ? 4 : 3);
  const photoHeight = columns === 2 ? PHOTO_HEIGHT.grid : PHOTO_HEIGHT.single;
  return <View testID="place-card-placeholder" aria-hidden accessibilityElementsHidden importantForAccessibility="no-hide-descendants"
    style={[s.list, columns === 2 && s.grid]}>
    {Array.from({ length: cards }, (_, i) => <View key={i} testID="place-card-placeholder-cell" style={columns === 2 ? s.cell : undefined}>
      <View style={s.card}>
        <View style={{ height: photoHeight, backgroundColor: colors.divider }} />
        <View style={s.body}>
          <View style={[s.bar, s.name]} />
          <View style={[s.bar, s.line, { width: "92%" }]} />
          <View style={[s.bar, s.line, { width: "78%" }]} />
          <View style={[s.bar, s.line, { width: "56%" }]} />
        </View>
      </View>
    </View>)}
  </View>;
}

const s = StyleSheet.create({
  list: { gap: 14 },
  grid: { flexDirection: "row", flexWrap: "wrap", columnGap: 14, rowGap: 14 },
  cell: { flexBasis: "48.5%", flexGrow: 0 },
  card: { borderRadius: radius.card, backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, overflow: "hidden" },
  body: { paddingHorizontal: 16, paddingTop: 12, paddingBottom: 14, gap: 4 },
  bar: { backgroundColor: colors.divider, borderRadius: 6 },
  name: { height: 23, width: "64%" },
  line: { height: 19 },
});
