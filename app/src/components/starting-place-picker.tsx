import React, { useState } from "react";
import { Linking, Pressable, StyleSheet, View } from "react-native";
import { AddressLink } from "./address-link";
import { Body, Button, Chip, Muted } from "./ui";
import { POLICY_URLS } from "@/policy-links";
import { track } from "@/analytics";
import { RECOMMENDATION_REGIONS, type StartingPlace } from "@/recommendation-regions";
import type { StartingPlaceState } from "@/starting-place";
import { colors, radius } from "@/theme";

/**
 * 시작 장소 선택. 홈의 조건 줄 '시작 장소' 칸을 펼치면 나오는 내용으로, 지금 장소 이름은 그 칸이 보여 주므로 여기서는 반복하지 않는다.
 * 현위치는 자동으로 조회하지 않고 '내 주변에서 찾기' → 위치정보 이용 동의 → 기기 권한 순서로만 요청한다.
 * 동의 전에는 onLocate를 부르지 않으므로 좌표가 서버로 가지 않는다. 동의 문구·절차는 그대로다.
 */
export function StartingPlacePicker({ state, consented, onConsent, onLocate, onSelect, onOpenTerms }: {
  state: StartingPlaceState; consented: boolean; onConsent: () => void; onLocate: () => void; onSelect: (place: StartingPlace) => void;
  /** 위치정보 이용약관 열기. 기본은 EXPO_PUBLIC_LOCATION_TERMS_URL */
  onOpenTerms?: () => void;
}) {
  const [city, setCity] = useState("서울");
  const [asking, setAsking] = useState(false);
  const [termsError, setTermsError] = useState(false);
  const region = RECOMMENDATION_REGIONS.find((item) => item.name === city)!;
  const nearby = () => { if (consented) onLocate(); else setAsking(true); };
  // 동의 기록 직후·위치 조회 전에 이벤트만 남긴다(좌표는 보내지 않음).
  const agree = () => { setAsking(false); onConsent(); void track("gps_allow"); onLocate(); };
  const openTerms = () => {
    if (onOpenTerms) return onOpenTerms();
    if (!POLICY_URLS.location) return setTermsError(true);
    Linking.openURL(POLICY_URLS.location).catch(() => setTermsError(true));
  };
  return <View style={{ gap: 12 }}>
    {asking ? <View style={s.sheet} accessibilityViewIsModal accessibilityLabel="위치정보 이용 동의">
      <Body>위치정보 이용 동의</Body>
      <Muted size={13}>내 주변 장소를 찾기 위해 현재 위치(좌표)를 한 번 확인해 추천 서버로 보내요. 좌표는 추천 계산에만 쓰고 저장하지 않으며, 위치를 계속 추적하지 않아요. 동의하면 기기의 위치 권한을 요청해요.</Muted>
      {/* 약관 주소가 없는 빌드에서는 openTerms가 안내를 띄운다. 주소는 그 안내가 가리키는 화면 */}
      <AddressLink href={POLICY_URLS.location || "/privacy"} onPress={openTerms}><Body size={14}>위치정보 이용약관 보기 ›</Body></AddressLink>
      {termsError ? <Muted size={12}>약관 문서를 열지 못했어요. 개인정보 및 서비스 안내 화면에서 다시 확인해 주세요.</Muted> : null}
      <Button title="동의하고 내 주변에서 찾기" onPress={agree} />
      <Button title="다음에 할게요" variant="outline" onPress={() => setAsking(false)} />
    </View> : <Button title={state.place?.id === "current" ? "내 주변 다시 확인" : "내 주변에서 찾기"} onPress={nearby} loading={state.locating} variant={state.place?.id === "current" ? "primary" : "outline"} />}
    {state.note ? <Muted size={13}>{state.note}</Muted> : null}
    <Body>도시·주요 장소에서 선택</Body>
    <View style={s.row}>
      {RECOMMENDATION_REGIONS.map((item) => <Chip key={item.name} label={`${item.name} ${item.areas.length}곳`} selected={city === item.name} onPress={() => setCity(item.name)} role="radio" />)}
    </View>
    <View style={s.row}>
      {region.areas.map((area) => <Pressable key={area.id} accessibilityRole="button" accessibilityLabel={`${area.label}에서 시작`} accessibilityState={{ selected: state.place?.id === area.id }}
        style={[s.area, state.place?.id === area.id && s.selected]}
        onPress={() => onSelect(area)}>
        <Body size={14}>{area.name}</Body>
        <Muted size={12}>{area.description}</Muted>
      </Pressable>)}
    </View>
    <Muted size={12}>선택한 장소를 중심으로 주변을 검색해요. 검색 반경은 '촬영일 · 반경'에서 조절할 수 있어요.</Muted>
  </View>;
}

const s = StyleSheet.create({
  row: { flexDirection: "row", flexWrap: "wrap", gap: 8 },
  sheet: { gap: 10, padding: 14, borderWidth: 1, borderColor: colors.accent, borderRadius: radius.control, backgroundColor: colors.accentSoft },
  area: { flexGrow: 1, flexBasis: "46%", minWidth: 125, minHeight: 44, padding: 12, gap: 4, borderWidth: 1, borderColor: colors.line, borderRadius: radius.control, backgroundColor: colors.card },
  selected: { borderColor: colors.accentBorder, backgroundColor: colors.accentSoft },
});
