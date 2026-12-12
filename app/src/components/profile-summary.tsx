import type { ProfileOut } from "@photospot/client";
import React from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { Card, Muted } from "@/components/ui";
import { colors, fonts } from "@/theme";
const GENDER: Record<string, string> = { female: "여성", male: "남성", other: "기타", undisclosed: "선택 안 함" };
const SEASON: Record<string, string> = { spring_warm: "봄 웜", summer_cool: "여름 쿨", autumn_warm: "가을 웜", winter_cool: "겨울 쿨" };
const TONE: Record<string, string> = { light: "라이트", bright: "브라이트", true: "트루", mute: "뮤트", deep: "딥" };
const BODY: Record<string, string> = { straight: "스트레이트", wave: "웨이브", natural: "내추럴" };
/** 설정의 프로필 카드: 두 줄 요약 + '수정' 링크 (2026-12-11 A안). 배점 설명은 장소 상세 '정합도 판단 기준'에 있다 */
export function ProfileSummary({ profile: p, onEdit, editDisabled }: { profile: ProfileOut; onEdit?: () => void; editDisabled?: boolean }) {
  return <Card testID="settings-profile" style={s.card}>
    <View style={s.head}>
      <Text style={s.line1} accessibilityRole="header" aria-level={2}>
        {GENDER[p.gender]} · {p.birth_year ? `${p.birth_year}년` : "출생연도 미입력"} · {p.height_cm ? `${p.height_cm}cm` : "키 미입력"}
      </Text>
      {onEdit ? <Pressable accessibilityRole="button" accessibilityLabel="수정, 프로필 수정하기" testID="profile-edit" disabled={editDisabled}
        accessibilityState={{ disabled: !!editDisabled }} aria-disabled={!!editDisabled} style={s.textLink} onPress={onEdit}>
        <Text style={s.textLinkLabel}>수정</Text>
      </Pressable> : null}
    </View>
    <Muted size={14}>{p.pc_season ? SEASON[p.pc_season] : "퍼스널컬러 미입력"}{p.pc_subtone ? ` ${TONE[p.pc_subtone]}` : ""} · {p.body_type ? BODY[p.body_type] : "체형 미입력"} · {p.mbti ?? "MBTI 미입력"}</Muted>
    <Muted size={12}>퍼스널컬러 40 · 체형 30 · MBTI 30점으로 추천해요</Muted>
  </Card>;
}
const s = StyleSheet.create({
  card: { gap: 4, paddingVertical: 12 },
  head: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 12 },
  line1: { fontFamily: fonts.semibold, fontSize: 15, lineHeight: 22, color: colors.ink, flexShrink: 1 },
  textLink: { minHeight: 44, minWidth: 44, justifyContent: "center", alignItems: "flex-end", paddingHorizontal: 4, marginRight: -4 },
  textLinkLabel: { fontFamily: fonts.medium, fontSize: 13, color: colors.accentInk },
});
