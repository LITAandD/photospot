import type { PlaceDetail } from "@photospot/client";
import { googleMapUrl, naverMapUrl } from "@photospot/client";
import { track } from "@/analytics";
import React, { useState } from "react";
import { Linking, Pressable, View } from "react-native";
import { Body, Button, Card, Muted, SectionRow } from "@/components/ui";
import { SECTION_BODY, SectionCard } from "@/components/section-card";

export function PlaceHours({ place, compact = false }: { place: Pick<PlaceDetail, "hours" | "name" | "place_group">; compact?: boolean }) {
  const [error, setError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState(false);
  const { hours } = place;
  const travel = place.place_group === "travel";
  const label = travel ? "관람·운영시간" : "운영시간";
  const naver = naverMapUrl(null, hours?.source_url) ?? naverMapUrl(place.name);
  const google = googleMapUrl(place.name);
  const open = (url: string, kind: "map" | "source" = "map") => {
    setError(null);
    Linking.openURL(url).then(() => { if (kind === "map") void track("map_open", { surface: "hours" }); }).catch(() => setError("지도 정보를 열지 못했어요. 다시 시도해 주세요."));
  };
  // 장소 상세(compact 아님): 접힘 행. 머리에 촬영일 요약만 보이고 주간 시간표·출처·지도 버튼은 펼쳤을 때만 (2026-12-11 A안)
  if (!compact) return <SectionCard testID="place-hours">
    <SectionRow title={label} detail={hours ? hours.summary : "지도에서 확인"} expanded={expanded} headingLevel={2} testID="hours-toggle" onPress={() => setExpanded(!expanded)} />
    {expanded ? <View style={SECTION_BODY}>
      {hours ? <>
        <Muted size={12}>{hours.source_label} · {hours.branch_name}</Muted>
        <Body size={14}>{hours.schedule_kind === "source_text" ? "등록 안내" : "촬영일"} · {hours.summary}</Body>
        {hours.stale ? <Body size={14}>등록된 시간표를 다시 확인해 주세요.</Body> : null}
        {hours.weekly_hours.map((line) => <Body key={line} size={14}>{line}</Body>)}
        {hours.notes.map((line) => <Muted key={line} size={12}>{line}</Muted>)}
        <Pressable accessibilityRole="link" style={{ minHeight: 44, justifyContent: "center" }} onPress={() => open(hours.source_url, "source")}>
          <Muted size={12}>{hours.checked_at} {hours.provider === "openstreetmap" ? "수집" : "확인"} · 운영시간 출처 보기 ↗</Muted>
        </Pressable>
        <Muted size={12}>{hours.schedule_kind === "dated" ? "공식 안내에 게시된 날짜별 시간이에요. 임시 변경이 있을 수 있어요." : "등록된 운영시간이에요. 공휴일·임시휴무에 따라 달라질 수 있어요."}</Muted>
      </> : <>
        <Body size={14}>지도에서 운영시간을 확인해 주세요.</Body>
        <Muted size={12}>{travel ? "관람시간·휴관일·입장 마감을 확인해 주세요. 야외 명소도 구역별 출입 제한이 있을 수 있어요." : "영업시간·휴무일·마지막 입장 안내를 확인해 주세요."}</Muted>
      </>}
      {naver ? <Button title="네이버지도 운영시간 확인" variant="outline" onPress={() => open(naver)} /> : null}
      {google ? <Button title="구글지도 운영시간 확인" variant="outline" onPress={() => open(google)} /> : null}
      {error ? <Muted>{error}</Muted> : null}
    </View> : null}
  </SectionCard>;
  return <View testID="place-hours"><Card style={{ gap: 8 }}>
    <Body headingLevel={2}>{label}{hours && !compact ? ` · ${hours.source_label}` : ""}</Body>
    {hours ? <>
      {!compact ? <Body size={14}>{hours.branch_name}</Body> : null}
      <Body size={14}>{hours.schedule_kind === "source_text" ? "등록 안내" : "촬영일"} · {hours.summary}</Body>
      {hours.stale ? <Body size={14}>등록된 시간표를 다시 확인해 주세요.</Body> : null}
      {compact ? <Pressable accessibilityRole="button" accessibilityState={{ expanded }} aria-expanded={expanded} style={{ minHeight: 44, justifyContent: 'center' }} onPress={() => setExpanded(!expanded)}><Body size={13}>{expanded ? '시간표·출처 접기 −' : '시간표·출처·확인일 보기 ＋'}</Body></Pressable> : null}
      {expanded ? <>
      {compact ? <Muted size={12}>{hours.source_label} · {hours.branch_name}</Muted> : null}
      {hours.weekly_hours.map((line) => <Body key={line} size={14}>{line}</Body>)}
      {hours.notes.map((line) => <Muted key={line} size={12}>{line}</Muted>)}
      <Pressable accessibilityRole="link" style={{ minHeight: 44, justifyContent: "center" }} onPress={() => open(hours.source_url, "source")}>
        <Muted size={12}>{hours.checked_at} {hours.provider === "openstreetmap" ? "수집" : "확인"} · 운영시간 출처 보기 ↗</Muted>
      </Pressable>
      <Muted size={12}>{hours.schedule_kind === "dated" ? "공식 안내에 게시된 날짜별 시간이에요. 임시 변경이 있을 수 있어요." : "등록된 운영시간이에요. 공휴일·임시휴무에 따라 달라질 수 있어요."}</Muted>
      </> : null}
    </> : <>
      <Body size={14}>지도에서 운영시간을 확인해 주세요.</Body>
      <Muted size={12}>{travel ? "관람시간·휴관일·입장 마감을 확인해 주세요. 야외 명소도 구역별 출입 제한이 있을 수 있어요." : "영업시간·휴무일·마지막 입장 안내를 확인해 주세요."}</Muted>
    </>}
    {naver && (expanded || !hours) ? <Button title="네이버지도 운영시간 확인" variant="outline" onPress={() => open(naver)} /> : null}
    {google && (expanded || !hours) ? <Button title="구글지도 운영시간 확인" variant="outline" onPress={() => open(google)} /> : null}
    {error ? <Muted>{error}</Muted> : null}
  </Card></View>;
}
