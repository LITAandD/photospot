import React, { useEffect, useRef } from 'react';
import { ScrollView, View } from 'react-native';
import { Chip, RING_ROOM, revealKeyboardFocus } from '@/components/ui';
import type { RecommendationArea } from '@/recommendation-regions';
import { focusRing } from '@/theme';

/** 고른 칩을 보이는 자리로 옮길 때 옆 칩이 살짝 걸쳐 보이게 남기는 폭. 줄을 옆으로 더 넘길 수 있다는 표시가 된다 */
const PEEK = 28;

/**
 * 도시 칩 아래의 구역 칩 한 줄 (2026-12-27 요청자 결정). 칩은 도시 칩과 같은 Chip.
 * 휴대폰 폭은 한 줄로 두고 옆으로 넘긴다(홈의 장소 종류 칩과 같은 방식). 넓은 화면(wrap)은 줄바꿈.
 * 고른 칩이 줄 밖에 있으면(구역이 담긴 주소로 들어왔을 때 등) 보이는 자리로 옮긴다. 이미 다 보이면 움직이지 않는다.
 */
export function BrowseAreas({ areas, selected, onSelect, wrap }: { areas: RecommendationArea[]; selected: string; onSelect: (id: string) => void; wrap: boolean }) {
  const scroller = useRef<ScrollView>(null);
  const view = useRef({ x: 0, width: 0 }), chips = useRef<Record<string, { x: number; width: number }>>({});
  const reveal = (id: string) => {
    const chip = chips.current[id], { x, width } = view.current;
    if (!chip || !width) return;
    const next = chip.x < x ? chip.x - PEEK : chip.x + chip.width > x + width ? chip.x + chip.width - width + PEEK : null;
    if (next !== null) scroller.current?.scrollTo({ x: Math.max(0, next), animated: false });
  };
  useEffect(() => { reveal(selected); }, [selected]);
  const row = areas.map(area => <View key={area.id} onLayout={event => {
    chips.current[area.id] = event.nativeEvent.layout;
    if (area.id === selected) reveal(area.id);
  }}><Chip label={area.name} selected={area.id === selected} onPress={() => onSelect(area.id)} /></View>);
  return <View role="group" aria-label="구역 선택" testID="browse-areas">
    {wrap ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', gap: 8 }}>{row}</View>
      : <ScrollView ref={scroller} {...RING_ROOM} onFocus={revealKeyboardFocus} horizontal showsHorizontalScrollIndicator={false} scrollEventThrottle={32}
        onScroll={event => { view.current.x = event.nativeEvent.contentOffset.x; }}
        onLayout={event => { view.current.width = event.nativeEvent.layout.width; reveal(selected); }}
        style={{ marginVertical: -focusRing.room }} contentContainerStyle={{ gap: 8, paddingVertical: focusRing.room }}>{row}</ScrollView>}
  </View>;
}
