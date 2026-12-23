import React from 'react';
import { Pressable, StyleSheet, Text, View, useWindowDimensions } from 'react-native';
import { ChevronIcon } from './icons';
import { INSET_RING } from '@/components/ui';
import { colors, fonts, radius } from '@/theme';

export type ConditionItem = {
  key: string;
  /** 칸 이름 (12px, 예: '시작 장소') */
  label: string;
  /** 지금 값 (15px, 예: '서울 종로·북촌') */
  value: string;
  /** 칸을 누르면 줄 아래로 펼쳐지는 조정 UI */
  content: React.ReactNode;
  testID?: string;
};

/**
 * 조건 한 줄 (2026-12-11 A안). 칸마다 '이름 / 지금 값 ▾' 를 보이고, 누르면 그 칸의 조정 UI가 같은 카드 안에서 아래로 펼쳐진다.
 * 한 번에 한 칸만 펼친다. 360px 미만에서는 값이 넘치므로 칸을 세로로 쌓는다.
 * 읽어줄 이름은 칸 안의 글자('시작 장소 서울 종로·북촌')로 만들어지고, 펼침 상태는 aria-expanded 와 accessibilityState 둘 다로 알린다.
 */
export function ConditionSheet({ items, open, onToggle }: { items: ConditionItem[]; open: string | null; onToggle: (key: string | null) => void }) {
  const stacked = useWindowDimensions().width < 360;
  const current = items.find((item) => item.key === open) ?? null;
  return <View style={s.card}>
    <View style={[s.row, stacked && s.stacked]}>
      {items.map((item, index) => {
        const expanded = item.key === open;
        return <Pressable key={item.key} testID={item.testID ?? `condition-${item.key}`} accessibilityRole="button"
          aria-expanded={expanded} accessibilityState={{ expanded }} onPress={() => onToggle(expanded ? null : item.key)}
          style={({ pressed }) => [s.cell, INSET_RING, index > 0 && (stacked ? s.cellBelow : s.cellRight), (pressed || expanded) && s.cellActive]}>
          <Text style={s.key}>{item.label}</Text>
          <View style={s.valueRow}>
            <Text numberOfLines={1} style={s.value}>{item.value}</Text>
            <ChevronIcon up={expanded} />
          </View>
        </Pressable>;
      })}
    </View>
    {current ? <View testID={`condition-panel-${current.key}`} style={s.panel}>{current.content}</View> : null}
  </View>;
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, borderRadius: radius.card, overflow: 'hidden' },
  row: { flexDirection: 'row' },
  stacked: { flexDirection: 'column' },
  cell: { flex: 1, minHeight: 52, paddingHorizontal: 14, paddingVertical: 8, justifyContent: 'center', gap: 1 },
  cellRight: { borderLeftWidth: 1, borderLeftColor: colors.line },
  cellBelow: { borderTopWidth: 1, borderTopColor: colors.line },
  cellActive: { backgroundColor: colors.divider },
  key: { fontFamily: fonts.body, fontSize: 12, lineHeight: 16, color: colors.muted },
  valueRow: { flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', gap: 8 },
  value: { flexShrink: 1, fontFamily: fonts.semibold, fontSize: 15, lineHeight: 20, color: colors.ink },
  panel: { padding: 14, gap: 16, borderTopWidth: 1, borderTopColor: colors.line },
});
