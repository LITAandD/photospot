import React, { useEffect, useRef, useState } from 'react';
import { ActivityIndicator, Platform, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { DEMO, today } from '@/api';
import { measuredRecommendations } from '@/analytics';
import { Body, Button, Card, Chip, ErrorBox, IconButton, Muted, Screen, Title } from '@/components/ui';
import { BrandMark } from '@/components/brand-mark';
import { BackIcon } from '@/components/icons';
import { PlaceRecommendation } from '@/components/place-recommendation';
import { PlaceCardPlaceholder } from '@/components/place-card-placeholder';
import { CardExposure } from '@/components/card-exposure';
import { BrowseAreas } from '@/components/browse-areas';
import { CalendarField } from '@/components/calendar-field';
import { BrowseCustomize } from '@/components/browse-customization';
import { areaParam, browseArea, browseAreas, browseContext, browseDate } from '@/browse-context';
import { useBrowsePages } from '@/browse-pages';
import { fetchBrowse, type PublicBrowseList } from '@/public-browse';
import { errorMessage, useAsync, useDocumentTitle } from '@/hooks';
import { IMPORT_REGIONS } from '@/recommendation-regions';
import { fetchShotEntry } from '@/shot-guide';
import { colors, fonts } from '@/theme';

/** 폭 600px 이상에서는 사진 카드를 2열 격자로 (홈과 같은 기준) */
const GRID_MIN_WIDTH = 600;

/**
 * 웹: Enter 를 누른 채 있으면 '더 보기'에서 옮겨 간 새 카드까지 이어서 눌린다. 처음 누른 한 번만 받는다 (사진 더 보기와 같은 규칙).
 * 카드(Pressable)는 키 입력을 위로 올리지 않으므로, 목록에서는 내려가는 단계(capture)에서 받아야 막힌다.
 */
const ignoreHeldEnter: object = Platform.OS === 'web'
  ? { onKeyDownCapture: (e: React.KeyboardEvent) => { if (e.repeat && e.key === 'Enter') e.preventDefault(); } } : {};
const dom = (view: View | null) => Platform.OS === 'web' ? view as unknown as HTMLElement | null : null;

/** Public URL contains only city/area/date. No profile, GPS request or implicit consent. */
export default function Browse() {
  const router = useRouter(), params = useLocalSearchParams();
  const date = browseDate(params.date, today()), context = browseContext(params, date);
  const city = context?.city, area = context?.area;
  const areas = city ? browseAreas(city) : [];
  const result = useAsync(() => context && DEMO ? measuredRecommendations(() => fetchBrowse<PublicBrowseList>(context), 'browse') : Promise.resolve(null), [city, date, area]);
  const pages = useBrowsePages(context, result.data);
  const shots = useAsync(signal => DEMO && city === 'seoul' ? fetchShotEntry(date,signal) : Promise.resolve(null), [city, date]);
  useDocumentTitle(city ? `${result.data?.browse_origin.label || IMPORT_REGIONS.find(r => r.key === city)?.name} 둘러보기 · 포토스팟` : '둘러보기 · 포토스팟');
  const requestId = result.data?.analytics_request_id;
  const [notesOpen, setNotesOpen] = useState(false);
  const twoColumns = useWindowDimensions().width >= GRID_MIN_WIDTH;
  // '더 보기'를 키보드로 누르면 버튼은 새 카드들 뒤로 밀리거나 사라진다. 초점을 첫 새 카드로 옮겨 이어서 볼 수 있게 한다. 마우스·터치는 보던 자리 그대로.
  const list = useRef<View>(null), moreBox = useRef<View>(null);
  const [landing, setLanding] = useState<number | null>(null);
  useEffect(() => {
    if (landing === null) return;
    setLanding(null);
    dom(list.current)?.querySelectorAll<HTMLElement>('[data-testid="place-card"]')[landing]?.focus();
  }, [landing]);
  const more = async () => {
    const firstNew = pages.items.length;
    if (await pages.load() && dom(moreBox.current)?.querySelector('button:focus-visible')) setLanding(firstNew);
  };
  return <Screen style={{ paddingTop: 4, gap: 14 }}>
    <View style={s.topBar}>
      <IconButton label="처음으로" onPress={() => router.replace('/')} style={{ marginLeft: -10 }}><BackIcon /></IconButton>
      <BrandMark compact />
      <View style={{ width: 44 }} />
    </View>
    <View style={{ gap: 4 }}>
      <Title headingLevel={1}>어디를 둘러볼까요</Title>
      <Muted size={13}>개인정보 입력 없이 공간 사진과 방문 정보를 살펴보세요.</Muted>
    </View>
    {!DEMO ? <Muted>공개 둘러보기는 포토스팟 웹에서 이용할 수 있어요.</Muted> : <>
      <View style={{ gap: 8 }}>
        <View role="group" aria-label="도시 선택" style={s.wrap}>{IMPORT_REGIONS.map(region => <Chip key={region.key} label={region.name} selected={city === region.key}
          onPress={() => router.setParams({ city: region.key, date, area: undefined })} />)}</View>
        {/* 구역 칩 (2026-12-27 요청자 결정): 고르면 거리의 기준점만 그 구역으로 바뀐다. 고를 구역이 하나뿐인 제주는 줄을 두지 않는다 */}
        {city && areas.length > 1 ? <BrowseAreas key={city} areas={areas} selected={area ?? browseArea(city).id} wrap={twoColumns}
          onSelect={id => router.setParams({ date, area: areaParam(city, id) })} /> : null}
      </View>
      <CalendarField value={date} onChange={next => router.setParams({ date: next })} />
      {city === 'seoul' && !shots.loading && !shots.error && shots.data?.date === date && shots.data.mode === 'catalog' && shots.data.entry_ready ? <Card style={{ gap: 10 }}><Body headingLevel={2}>오늘의 한 컷</Body><Muted>광화문·정동에서 어디에 서고, 어떻게 담을지. 확인된 촬영 안내부터 만나보세요.</Muted><Button title="오늘의 한 컷 열기" variant="outline" onPress={() => router.push({ pathname: '/today-shot', params: { date, city: 'seoul' } })} /></Card> : null}
      {!city ? <Card><Body>먼저 둘러볼 도시를 선택해 주세요.</Body><Muted>서울·부산·강릉·제주의 준비된 장소를 볼 수 있어요. 현위치는 요청하지 않아요.</Muted></Card> : null}
      {city && result.loading ? <View accessibilityLiveRegion="polite" accessibilityRole="progressbar" accessibilityLabel="선택한 도시와 날짜의 장소를 불러오는 중" style={{ gap: 8 }}>
        <ActivityIndicator /><Muted>{IMPORT_REGIONS.find(r => r.key === city)?.name} · {date} 장소를 불러오고 있어요.</Muted></View> : null}
      {/* 첫 목록을 받는 동안 카드 자리를 미리 잡아 아래 '내 취향으로…' 카드·개인정보 버튼이 위로 올라왔다 밀리지 않게 한다 (CLS 0.255 → 자리 확보) */}
      {city && result.loading && !result.data ? <PlaceCardPlaceholder columns={twoColumns ? 2 : 1} /> : null}
      {result.error ? <ErrorBox message={errorMessage(result.error)} onRetry={result.reload} /> : null}
      {result.data?.browse_origin ? <>
        <View style={s.sectionHead}>
          <Text accessibilityRole="header" aria-level={2} style={s.sectionTitle}>{result.data.browse_origin.label}<Text style={s.sectionCount}> · {pages.photoTotal > pages.photoShown ? `${pages.photoTotal}곳 중 ${pages.photoShown}곳` : `${pages.items.length}곳`}</Text></Text>
          <Pressable accessibilityRole="button" aria-expanded={notesOpen} accessibilityState={{ expanded: notesOpen }} onPress={() => setNotesOpen(!notesOpen)} style={s.textLink}>
            <Text style={s.textLinkLabel}>{notesOpen ? '거리 기준 닫기' : '거리 기준 안내'}</Text>
          </Pressable>
        </View>
        {notesOpen ? <View style={{ gap: 6 }}>
          <Muted size={13}>{result.data.browse_origin.label} 기준점 주변 5km예요. 카드의 거리는 이 기준점에서의 직선거리이며 내 위치나 도보 거리가 아니에요. 대표사진이 있는 장소를 먼저 보여드려요.</Muted>
          {pages.photoShown < pages.items.length ? <Muted size={13}>현재 목록에서 사진이 준비된 장소 {pages.photoShown}곳 · 나머지 장소는 사진을 준비 중이에요. 확인된 방문 정보는 볼 수 있어요.</Muted> : null}
        </View> : null}
      </> : null}
      {result.data?.items.length === 0 && !result.loading ? <Card><Body>선택한 기준점 주변 5km에 공개할 장소 정보가 아직 없어요.</Body><Muted>도시를 바꾸거나 다른 촬영일로 다시 확인해 주세요. 실제로 방문할 곳이 없다는 뜻은 아니에요.</Muted><Button title="다시 불러오기" variant="outline" onPress={result.reload} /></Card> : null}
      {pages.items.length ? <View ref={list} {...ignoreHeldEnter} style={[s.list, twoColumns && s.grid]}>
        {pages.items.map((item, index) => <View key={item.place_id} style={twoColumns ? s.cell : undefined}><CardExposure placeId={item.place_id} requestId={requestId} rank={index + 1}>
          <PlaceRecommendation item={item} publicView columns={twoColumns ? 2 : 1} distanceOrigin={result.data?.browse_origin?.label} onPress={() => {
            if (context) router.push({ pathname: '/browse/[id]', params: { city, date, ...(area ? { area } : {}), id: item.place_id, request: requestId } });
          }} />
        </CardExposure></View>)}
      </View> : null}
      {pages.photoTotal ? <View ref={moreBox} {...ignoreHeldEnter} testID="browse-more" style={{ gap: 10 }}>
        <View role="status" aria-live="polite" accessibilityLiveRegion="polite"><Text style={s.moreNote}>{pages.next
          ? `사진이 준비된 ${pages.photoTotal}곳 중 ${pages.photoShown}곳을 보고 있어요.` : `사진이 준비된 ${pages.photoTotal}곳을 모두 봤어요.`}</Text></View>
        {pages.error ? <ErrorBox message={pages.error} /> : null}
        {/* 기다리는 동안 비활성하면 키보드 초점이 사라지므로, 글자만 바꾸고 다시 눌러도 무시한다 */}
        {pages.next ? <Button title={pages.loading ? '불러오는 중…' : `${pages.next}곳 더 보기`} variant="outline" onPress={() => { void more(); }} /> : null}
      </View> : null}
    </>}
    {context && DEMO ? <Card style={{ gap: 12 }}><Body headingLevel={2}>내 취향으로 더 좁혀볼까요?</Body><BrowseCustomize context={context} /></Card> : null}
    <Button title="개인정보 안내 · 통계 선택" variant="outline" onPress={() => router.push('/privacy')} />
  </Screen>;
}

const s = StyleSheet.create({
  topBar: { minHeight: 56, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  sectionHead: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: 6, marginTop: 8 },
  sectionTitle: { fontFamily: fonts.semibold, fontSize: 17, lineHeight: 23, letterSpacing: -0.3, color: colors.ink },
  sectionCount: { fontFamily: fonts.body, fontSize: 13, color: colors.muted },
  textLink: { minHeight: 44, justifyContent: 'center', paddingHorizontal: 4 },
  textLinkLabel: { fontFamily: fonts.medium, fontSize: 13, color: colors.accentInk },
  moreNote: { fontFamily: fonts.body, fontSize: 13, lineHeight: 21, color: colors.muted, textAlign: 'center' },
  list: { gap: 14 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 14, rowGap: 14 },
  cell: { flexBasis: '48.5%', flexGrow: 0 },
});
