import { browseArea, browseContext, browseHref } from "@/browse-context";
import { type TimeSlot, type PlaceGroup } from "@photospot/client";
import { useLocalSearchParams, useRouter } from "expo-router";
import React, { useEffect, useMemo, useRef, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";

import { api, PUBLIC_WEB, today } from "@/api";
import { Body, Button, Chip, ErrorBox, IconButton, Muted, RING_ROOM, revealKeyboardFocus, Screen, Title } from "@/components/ui";
import { BrandMark } from "@/components/brand-mark";
import { CalendarField } from "@/components/calendar-field";
import { ConditionSheet } from "@/components/condition-sheet";
import { HeartIcon, PersonIcon } from "@/components/icons";
import { RecommendationRow } from "@/components/recommendation-row";
import { PlaceCardPlaceholder } from "@/components/place-card-placeholder";
import { ScoringGuide } from "@/components/score-explanation";
import { errorMessage, useAsync, useDocumentTitle, useRefocus } from "@/hooks";
import { colors, focusRing, fonts } from "@/theme";
import { PLACE_GROUPS, placeGroupLabel } from "@/place-groups";
import { SponsoredPlaces } from '@/components/sponsored-places';
import { AddressLink } from '@/components/address-link';
import { StartingPlacePicker } from '@/components/starting-place-picker';
import { StartOver } from '@/components/start-over';
import { getCurrentLocation } from '@/current-location';
import { readFlag, writeFlag } from '@/local-flags';
import { measuredRecommendations } from '@/analytics';
import { DEFAULT_PHOTO_READY_AREA, nearestSupportedPreset, SUPPORTED_REGIONS } from '@/recommendation-regions';
import { createStartingPlace, INITIAL_STARTING_PLACE, type StartingPlaceState } from '@/starting-place';

/** 기기에 남기는 플래그 이름: 위치정보 이용 동의 */
const LOCATION_CONSENT = "location-consent";
const TIME_SLOTS = [[undefined, "전체 시간"], ["morning", "아침"], ["midday", "낮"], ["golden_hour", "골든아워"], ["night", "밤"]] as const;
/** 폭 600px 이상에서는 사진 카드를 2열 격자로 (시안 README 3절 '320px · 1280px에서') */
const GRID_MIN_WIDTH = 600;

/** 스토어 구매 상태 동기화(느린 외부 호출)는 앱 실행당 한 번만. 이후 돌아올 때는 저장된 상태만 읽는다 */
let billingSynced = false;
async function loadBilling() {
  const status = await api.billing();
  if (!status.configured || billingSynced) return status;
  billingSynced = true;
  return api.syncBilling().catch(() => status);
}

export default function Home() {
  const router = useRouter();
  const params = useLocalSearchParams();
  const context = browseContext(params, today());
  const initialPlace = context ? browseArea(context.city) : DEFAULT_PHOTO_READY_AREA;
  const appliedContext = useRef(context ? `${context.city}:${context.date}` : "");
  // 기본 시작 장소는 사진이 준비된 프리셋(종로·북촌). 현위치는 '내 주변에서 찾기' → 위치정보 동의 뒤에만 조회한다
  const [location, setLocation] = useState<StartingPlaceState>({ ...INITIAL_STARTING_PLACE, place: initialPlace });
  const startingPlace = useMemo(() => createStartingPlace(async () => {
    const position = await getCurrentLocation();
    // 수집 반경 밖 좌표는 추천 0건이므로 쓰지 않고 지역 선택을 안내한다
    if (!nearestSupportedPreset(position.lat, position.lng)) throw new Error(`현위치는 아직 추천하지 않는 지역이에요. 지금은 ${SUPPORTED_REGIONS} 지역을 추천하니 아래에서 가까운 곳을 골라 주세요.`);
    return position;
  }, setLocation, 12000, initialPlace), []);
  const [locationConsent, setLocationConsent] = useState(false);
  const pos = location.place;
  const [linkError, setLinkError] = useState<string | null>(null);
  const [date, setDate] = useState(context?.date ?? today());
  useEffect(() => {
    const key = context ? `${context.city}:${context.date}` : '';
    if (context && key !== appliedContext.current) {
      appliedContext.current = key;
      startingPlace.select(browseArea(context.city));
      setDate(context.date);
    }
  }, [context?.city, context?.date, startingPlace]);
  const [radiusM, setRadius] = useState(5000);
  const [timeSlot, setTimeSlot] = useState<TimeSlot | undefined>();
  const [placeGroup, setPlaceGroup] = useState<PlaceGroup>("all");
  const [revision, setRevision] = useState(0);
  // 조건 줄에서 펼친 칸('place' 시작 장소 / 'when' 촬영일·반경·시간) 과 '추천 기준 보기' 펼침
  const [condition, setCondition] = useState<string | null>(null);
  const [guideOpen, setGuideOpen] = useState(false);
  const [photoOnly,setPhotoOnly] = useState(false);
  const [minFit,setMinFit] = useState(0);
  const twoColumns = useWindowDimensions().width >= GRID_MIN_WIDTH;
  useDocumentTitle('오늘의 추천 · 포토스팟');
  useEffect(() => {
    let active = true;
    void readFlag(LOCATION_CONSENT).then((consent) => { if (active) setLocationConsent(consent); });
    return () => { active = false; startingPlace.dispose(); };
  }, [startingPlace]);
  // 상세에서 돌아올 때만 새로고침 (첫 마운트는 아래 useAsync가 이미 불러온다). 이전 결과는 유지돼 화면·스크롤이 그대로다
  useRefocus(() => setRevision((v) => v + 1));

  const billing = useAsync(loadBilling, [], revision);
  const premium = !!billing.data?.premium;
  const billingKnown = !!billing.data || !!billing.error;
  // Plus 전용 필터는 실제 값이 바뀔 때만 다시 요청한다 (premium 확인만으로는 재요청하지 않음)
  const photoFilter = premium && photoOnly, fitFilter = premium ? minFit : 0;
  const home = useAsync(() => pos ? measuredRecommendations(() => api.getRecommendations({ ...pos, date, radiusM, timeSlot, placeGroup, useSaju: false, photoOnly: photoFilter, minFit: fitFilter }), "home") : Promise.resolve(null), [pos?.lat, pos?.lng, date, radiusM, timeSlot, placeGroup, photoFilter, fitFilter], revision);
  // 요청 ID로 실제 카드 노출을 연결한다. 데이터 갱신을 첫 카드 노출로 세지 않는다.
  const requestId = (home.data as (typeof home.data & { analytics_request_id?: string }))?.analytics_request_id;
  // 두 광고 자리(우선 추천·배너)가 같은 조회를 공유한다. Plus 여부를 확인한 뒤 한 번만 요청
  const ads = useAsync(() => pos && billingKnown && !premium ? api.sponsorships({ ...pos, radiusM, placeGroup }) : Promise.resolve(null), [pos?.lat, pos?.lng, radiusM, placeGroup, billingKnown, premium], revision);
  const addSaju = () => { if (pos) router.push({ pathname: "/saju", params: { date, lat: String(pos.lat), lng: String(pos.lng), radius: String(radiusM), label: pos.label, group: placeGroup, ...(timeSlot ? { time: timeSlot } : {}) } }); };

  const items = home.data?.items ?? [];
  const columns = twoColumns ? 2 : 1;
  // 첫 추천을 받는 동안(이전 결과 없음)에는 카드 자리표시를 두고, 목록 끝 안내문·'처음으로'는 그리지 않는다.
  // 그 둘이 위로 올라왔다가 카드가 도착하며 밀리던 것이 CLS 0.147 의 원인이었다. 조건을 바꿀 때는 이전 결과가 남아 있어 자리표시 없이 그대로 둔다
  const firstLoad = home.loading && !home.data;
  const slotLabel = TIME_SLOTS.find(([slot]) => slot === timeSlot)?.[1];
  const whenValue = `${date.slice(5).replace("-", ".")} · ${radiusM / 1000}km${timeSlot && slotLabel ? ` · ${slotLabel}` : ""}`;
  const placeValue = location.locating ? "현위치를 확인하고 있어요" : pos?.label ?? "어디서 출발할까요?";
  const cards = (list: typeof items, offset: number) => list.length ? <View style={[s.list, twoColumns && s.grid]}>
    {list.map((item, index) => <View key={item.place_id} style={twoColumns ? s.cell : undefined}><RecommendationRow item={item} date={date} requestId={requestId} rank={offset + index + 1} columns={columns} /></View>)}
  </View> : null;

  return (
    <Screen style={{ paddingTop: 4, gap: 14 }}>
      <View style={s.topBar}>
        <BrandMark compact />
        <View role="navigation" accessibilityLabel="화면 이동" style={s.topIcons}>
          {/* href 대신 onPress: expo-router Link asChild 가 Pressable 의 함수형 style 을 잃어 44px 크기가 사라진다 (ui.tsx 수정은 팀장 확인 뒤) */}
          <IconButton label="저장한 장소" onPress={() => router.push("/saved")}><HeartIcon /></IconButton>
          <IconButton label="내 정보 · 설정" onPress={() => router.push("/settings")}><PersonIcon /></IconButton>
        </View>
      </View>
      <View style={{ gap: 4 }}>
        <Title headingLevel={1}>오늘 어디서 찍을까요</Title>
        {home.data?.missing_inputs.length ? <Muted size={13}>선택하면 추천에 반영해요: {home.data.missing_inputs.join(", ")}</Muted> : null}
      </View>
      {context ? <View style={{ gap: 6 }}>
        <Muted size={13}>둘러보던 도시·촬영일을 이어받았어요. 아래에서 조건을 바꿀 수 있어요.</Muted>
        <Button title={context.place ? "보던 장소 다시 보기" : "공개 둘러보기로 돌아가기"} variant="outline" onPress={() => router.push(browseHref(context))} />
      </View> : null}
      <ConditionSheet open={condition} onToggle={setCondition} items={[
        { key: "place", label: "시작 장소", value: placeValue, content:
          <StartingPlacePicker state={location} consented={locationConsent}
            onConsent={() => { setLocationConsent(true); void writeFlag(LOCATION_CONSENT, true); void api.grantConsent("location").catch(() => { /* 동의 기록 실패는 조회를 막지 않는다 (체험은 브라우저에만 남음) */ }); }}
            onLocate={() => { void startingPlace.locate(); }} onSelect={(area) => { startingPlace.select(area); setCondition(null); }} /> },
        { key: "when", label: "촬영일 · 반경", value: whenValue, content: <>
          <CalendarField value={date} onChange={setDate} />
          <View style={{ gap: 8 }}>
            <Body>검색 반경</Body>
            <View style={s.wrap}>
              {[1000, 3000, 5000, 10000, 30000, 50000].map((r) => <Chip key={r} label={`${r / 1000}km`} selected={radiusM === r} onPress={() => setRadius(r)} />)}
            </View>
          </View>
          <View style={{ gap: 8 }}>
            <Body>시간대</Body>
            <View style={s.wrap}>
              {TIME_SLOTS.map(([slot, label]) => <Chip key={label} label={label} selected={timeSlot === slot} onPress={() => setTimeSlot(slot)} />)}
            </View>
            {home.data?.catalog ? <Muted size={13}>시간대는 촬영 일정 참고용이에요. 확인된 정규 영업시간을 표시하며, 임시휴무와 공휴일 운영은 달라질 수 있어요.</Muted> : null}
          </View>
          {/* 배포한 웹에는 구매 화면으로 가는 안내를 두지 않는다 (설정의 같은 메뉴와 함께 숨김). 이용 중인 사람의 필터는 그대로 */}
          {premium || (!PUBLIC_WEB && items.length >= 3) ? <View style={{ gap: 10, borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: 14 }}>
            <Body>Plus · 더 세밀하게 찾기</Body>
            {premium ? <><Chip label="사진 있는 장소만" selected={photoOnly} onPress={()=>setPhotoOnly(!photoOnly)}/><View style={s.wrap}>{[0,50,70,90].map(n=><Chip key={n} label={n?`정합도 ${n}점 이상`:'점수 제한 없음'} selected={minFit===n} onPress={()=>setMinFit(n)}/>)}</View><Muted size={13}>정합도가 아직 계산되지 않은 장소는 점수 필터에서 제외돼요.</Muted></>
              : <><Muted size={13}>사진·정합도 추가 필터와 광고 없는 추천을 이용해 보세요.</Muted><Button title="Plus 살펴보기" variant="outline" onPress={()=>router.push('/support')}/></>}
          </View> : null}
        </> },
      ]} />
      <View style={{ gap: 8 }}>
        {/* 위아래로 넘치는 부분도 잘리므로 칩의 초점 테두리 자리를 안쪽 여백으로 두고, 같은 만큼 당겨 간격은 전과 같다 */}
        <ScrollView {...RING_ROOM} onFocus={revealKeyboardFocus} horizontal showsHorizontalScrollIndicator={false} style={{ marginVertical: 2 - focusRing.room }} contentContainerStyle={{ gap: 8, paddingVertical: focusRing.room }}>
          {PLACE_GROUPS.map((group) => <Chip key={group.value} label={group.label} selected={placeGroup === group.value} onPress={() => setPlaceGroup(group.value)} />)}
        </ScrollView>
        {placeGroup === "cafe" ? <Muted size={13}>카페·베이커리·식당을 함께 찾아요. 사진 명소로 선정한 곳은 상세에서 선정 이유와 사진 출처를 볼 수 있어요.</Muted> : null}
        {placeGroup === "travel" ? <Muted size={13}>자연 명소·전망대·해변·테마파크·박물관·역사 명소를 찾아요.</Muted> : null}
        {placeGroup === "festival" ? <Muted size={13}>축제장·공연장·전시 공간을 찾아요. 선택한 촬영일에 행사가 열린다는 뜻은 아니며, 일정·입장 조건은 별도 확인이 필요해요.</Muted> : null}
      </View>
      {pos ? <>
      <View style={s.sectionHead}>
        <Text accessibilityRole="header" aria-level={2} style={s.sectionTitle}>{placeGroupLabel(placeGroup)} 추천{home.data ? <Text style={s.sectionCount}> · {items.length}곳</Text> : null}</Text>
        <Pressable accessibilityRole="button" aria-expanded={guideOpen} accessibilityState={{ expanded: guideOpen }} onPress={() => setGuideOpen(!guideOpen)} style={s.textLink}>
          <Text style={s.textLinkLabel}>{guideOpen ? "추천 기준 닫기" : "추천 기준 보기"}</Text>
        </Pressable>
      </View>
      {guideOpen ? <View style={{ gap: 10 }}>
        <Muted size={13}>현재 적용: 기본 프로필 · 사주·일진 미반영 · {radiusM / 1000}km · {date}</Muted>
        <View testID="discovery-order"><Muted size={13}>전체 정합도가 높은 순으로 추천해요. 동점이면 평가 항목이 많은 장소를 먼저 보여드려요. 평가 전인 장소는 마지막에 표시해요.</Muted></View>
        <ScoringGuide weights={home.data?.score_weights} compact />
      </View> : null}
      {firstLoad ? <ActivityIndicator color={colors.accentInk} /> : null}
      {home.error ? <ErrorBox message={errorMessage(home.error)} onRetry={home.reload} /> : null}
      {!premium ? <SponsoredPlaces items={ads.data} placement="priority"/> : null}
      {home.data?.items.length === 0 ? <View style={{ gap: 12 }}><Body>이 조건에 맞는 장소를 찾지 못했어요. 지금은 {SUPPORTED_REGIONS} 지역을 추천해요. 지역을 바꾸거나 반경을 넓혀보세요.</Body>{radiusM < 50000 ? <Button title="50km까지 넓혀 찾기" variant="outline" onPress={() => setRadius(50000)} /> : null}<Button title="프로필 수정하기" variant="outline" onPress={() => router.push("/settings")} /></View> : null}
      {firstLoad ? <PlaceCardPlaceholder columns={columns} /> : null}
      {cards(items.slice(0, 3), 0)}
      {home.data ? <Button title="사주·일진까지 반영해 다시 추천받기" variant="outline" onPress={addSaju} /> : null}
      {cards(items.slice(3), 3)}
      {!premium ? <SponsoredPlaces items={ads.data} placement="banner"/> : null}
      {!firstLoad ? <>
      <View style={{ gap: 4 }}>
        <Muted size={12}>{pos.label} 주변 추천이에요. 지금은 {SUPPORTED_REGIONS} 지역 베타예요. 방문 전 영업 여부와 행사 일정을 확인해 주세요.</Muted>
        {home.data?.catalog ? <AddressLink href={home.data.catalog.license_url} style={{ alignSelf: "flex-start" }} onPress={() => Linking.openURL(home.data!.catalog!.license_url).catch(() => setLinkError("출처 링크를 열지 못했어요"))}><Muted size={12}>{home.data.catalog.label} · 이용 조건</Muted></AddressLink> : null}
        {linkError ? <Muted size={12}>{linkError}</Muted> : null}
      </View>
      <StartOver />
      </> : null}
      </> : null}
    </Screen>
  );
}

const s = StyleSheet.create({
  topBar: { minHeight: 56, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  topIcons: { flexDirection: 'row', gap: 4, marginRight: -10 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  sectionHead: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 6, marginTop: 8 },
  sectionTitle: { fontFamily: fonts.semibold, fontSize: 17, lineHeight: 23, letterSpacing: -0.3, color: colors.ink },
  sectionCount: { fontFamily: fonts.body, fontSize: 13, color: colors.muted },
  textLink: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 4 },
  textLinkLabel: { fontFamily: fonts.medium, fontSize: 13, color: colors.accentInk },
  list: { gap: 14 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 14, rowGap: 14 },
  // 웹의 CardExposure 가 카드를 View 로 감싸므로 격자 칸 폭은 그 바깥에서 정한다
  cell: { flexBasis: '48.5%', flexGrow: 0 },
});
