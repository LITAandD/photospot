import React from "react";
import { StyleSheet, View, type ViewStyle } from "react-native";
import { colors, radius } from "@/theme";

/**
 * 장소 상세의 접힘 섹션 카드(2026-12-11 A안). 머리는 ui.tsx의 SectionRow, 본문은 SECTION_BODY 여백으로 둔다.
 * 운영시간·정합도·오행·사진·촬영 팁이 모두 같은 모양이 되도록 여기서만 모서리·테두리를 정한다.
 */
export function SectionCard({ children, testID, style }: { children: React.ReactNode; testID?: string; style?: ViewStyle }) {
  return <View testID={testID} style={[s.card, style]}>{children}</View>;
}

export const SECTION_BODY = { paddingTop: 4, paddingHorizontal: 16, paddingBottom: 16, gap: 8 } as const;

const s = StyleSheet.create({
  card: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, borderRadius: radius.card, overflow: "hidden" },
});
