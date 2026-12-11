import type { PlaceDetail } from "@photospot/client";
import React, { useState } from "react";
import { Linking, Pressable, View } from "react-native";
import { Body, Label, Muted, SectionRow } from "@/components/ui";
import { SECTION_BODY, SectionCard } from "@/components/section-card";

const BASIS = { traditional: "전통 문헌", regional: "지역 지형 해석", landscape: "경관·소재 해석", unassigned: "근거 확인 전" };

/** 접힘 행: 머리에 오행 이름과 근거 종류만 보이고, 설명·출처는 펼쳤을 때만 */
export function PlaceElements({ profile }: { profile: PlaceDetail["element_profile"] }) {
  const [failed, setFailed] = useState(false);
  const [expanded, setExpanded] = useState(false);
  if (!profile) return null;
  return <SectionCard testID="place-elements">
    <SectionRow title="이 장소의 오행" detail={`${profile.label} · ${BASIS[profile.basis]}`} expanded={expanded} headingLevel={2}
      testID="elements-toggle" onPress={() => setExpanded(!expanded)} />
    {expanded ? <View style={SECTION_BODY}>
      <Body size={14}>{profile.explanation}</Body>
      {profile.sources.length ? <View style={{ gap: 4 }}>
        <Label>지정 근거</Label>
        {profile.sources.map((source) => <Pressable key={source.url} accessibilityRole="link" style={{ minHeight: 44, justifyContent: "center" }} onPress={() => {
          setFailed(false); Linking.openURL(source.url).catch(() => setFailed(true));
        }}><Body size={13}>{source.title} ↗</Body></Pressable>)}
      </View> : null}
      {failed ? <Muted>출처를 열지 못했어요. 다시 시도해 주세요.</Muted> : null}
      {profile.elements.length ? <Muted size={12}>전통 상징과 지형을 참고한 추천 기준이에요. 해석 방식에 따라 달라질 수 있어요.</Muted> : null}
    </View> : null}
  </SectionCard>;
}
