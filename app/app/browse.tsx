import React, { useState } from 'react';
import { ActivityIndicator, Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { useLocalSearchParams, useRouter } from 'expo-router';
import { DEMO, today } from '@/api';
import { measuredRecommendations } from '@/analytics';
import { Body, Button, Card, Chip, ErrorBox, IconButton, Muted, Screen, Title } from '@/components/ui';
import { BrandMark } from '@/components/brand-mark';
import { BackIcon } from '@/components/icons';
import { PlaceRecommendation } from '@/components/place-recommendation';
import { PlaceCardPlaceholder } from '@/components/place-card-placeholder';
import { CardExposure } from '@/components/card-exposure';
import { CalendarField } from '@/components/calendar-field';
import { BrowseCustomize } from '@/components/browse-customization';
import { browseContext, browseDate } from '@/browse-context';
import { fetchBrowse, type PublicBrowseList } from '@/public-browse';
import { errorMessage, useAsync, useDocumentTitle } from '@/hooks';
import { IMPORT_REGIONS } from '@/recommendation-regions';
import { fetchShotEntry } from '@/shot-guide';
import { colors, fonts } from '@/theme';

/** 폭 600px 이상에서는 사진 카드를 2열 격자로 (홈과 같은 기준) */
const GRID_MIN_WIDTH = 600;

/** Public URL contains only city/date. No profile, GPS request or implicit consent. */
export default function Browse() {
  const router = useRouter(), params = useLocalSearchParams();
  const date = browseDate(params.date, today()), context = browseContext(params, date);
  const city = context?.city;
  const result = useAsync(() => context && DEMO ? measuredRecommendations(() => fetchBrowse<PublicBrowseList>(context), 'browse') : Promise.resolve(null), [city, date]);
  const shots = useAsync(signal => DEMO && city === 'seoul' ? fetchShotEntry(date,signal) : Promise.resolve(null), [city, date]);
  useDocumentTitle(city ? `${result.data?.browse_origin.label || IMPORT_REGIONS.find(r => r.key === city)?.name} 둘러보기 · 포토스팟` : '둘러보기 · 포토스팟');
  const photoCount = result.data?.items.filter(item => item.cover_photo).length ?? 0;
  const requestId = result.data?.analytics_request_id;
  const [notesOpen, setNotesOpen] = useState(false);
  const twoColumns = useWindowDimensions().width >= GRID_MIN_WIDTH;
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
      <View style={s.wrap}>{IMPORT_REGIONS.map(region => <Chip key={region.key} label={region.name} selected={city === region.key}
        onPress={() => router.setParams({ city: region.key, date })} />)}</View>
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
          <Text accessibilityRole="header" aria-level={2} style={s.sectionTitle}>{result.data.browse_origin.label}<Text style={s.sectionCount}> · {result.data.items.length}곳</Text></Text>
          <Pressable accessibilityRole="button" aria-expanded={notesOpen} accessibilityState={{ expanded: notesOpen }} onPress={() => setNotesOpen(!notesOpen)} style={s.textLink}>
            <Text style={s.textLinkLabel}>{notesOpen ? '거리 기준 닫기' : '거리 기준 안내'}</Text>
          </Pressable>
        </View>
        {notesOpen ? <View style={{ gap: 6 }}>
          <Muted size={13}>{result.data.browse_origin.label} 기준점 주변 5km예요. 카드의 거리는 이 기준점에서의 직선거리이며 내 위치나 도보 거리가 아니에요. 대표사진이 있는 장소를 먼저 보여드려요.</Muted>
          {photoCount < result.data.items.length ? <Muted size={13}>현재 목록에서 사진이 준비된 장소 {photoCount}곳 · 나머지 장소는 사진을 준비 중이에요. 확인된 방문 정보는 볼 수 있어요.</Muted> : null}
        </View> : null}
      </> : null}
      {result.data?.items.length === 0 && !result.loading ? <Card><Body>선택한 기준점 주변 5km에 공개할 장소 정보가 아직 없어요.</Body><Muted>도시를 바꾸거나 다른 촬영일로 다시 확인해 주세요. 실제로 방문할 곳이 없다는 뜻은 아니에요.</Muted><Button title="다시 불러오기" variant="outline" onPress={result.reload} /></Card> : null}
      {result.data?.items.length ? <View style={[s.list, twoColumns && s.grid]}>
        {result.data.items.map((item, index) => <View key={item.place_id} style={twoColumns ? s.cell : undefined}><CardExposure placeId={item.place_id} requestId={requestId} rank={index + 1}>
          <PlaceRecommendation item={item} publicView columns={twoColumns ? 2 : 1} distanceOrigin={result.data?.browse_origin?.label} onPress={() => {
            if (context) router.push({ pathname: '/browse/[id]', params: { city, date, id: item.place_id, request: requestId } });
          }} />
        </CardExposure></View>)}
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
  list: { gap: 14 },
  grid: { flexDirection: 'row', flexWrap: 'wrap', columnGap: 14, rowGap: 14 },
  cell: { flexBasis: '48.5%', flexGrow: 0 },
});
