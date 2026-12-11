import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import Svg, { Circle, Path } from 'react-native-svg';
import { colors, fonts } from '@/theme';

/**
 * 로고. 기본(36px 아이콘·23px 글자)은 첫 화면·로그인에서 쓴다.
 * compact(26px 아이콘·17px 글자)는 2026-12-11 A안 홈 상단용. 아직 어느 화면에도 꽂지 않았다(PR2).
 */
export function BrandMark({ compact = false }: { compact?: boolean }) {
  if (compact) {
    return <View accessible accessibilityLabel="포토스팟" style={s.rowCompact}>
      <View style={s.iconCompact}>
        {/* 시안 .brand i::after: inset 7px, 2px 흰 테두리 원 → 26px 안에서 지름 12px 고리 */}
        <Svg width={26} height={26} viewBox="0 0 26 26" aria-hidden>
          <Circle cx={13} cy={13} r={5} stroke={colors.card} strokeWidth={2} fill="none"/>
        </Svg>
      </View>
      <Text style={s.nameCompact}>photospot<Text style={{ color: colors.secondary }}>.</Text></Text>
    </View>;
  }
  return <View accessible accessibilityLabel="포토스팟" style={s.row}>
    <View style={s.icon}>
      <Svg width={24} height={24} viewBox="0 0 24 24" aria-hidden>
        <Path d="M8 3H5a2 2 0 0 0-2 2v3m13-5h3a2 2 0 0 1 2 2v3M3 16v3a2 2 0 0 0 2 2h3m13-5v3a2 2 0 0 1-2 2h-3" stroke={colors.onSecondary} strokeWidth={1.8} fill="none" strokeLinecap="round"/>
        <Circle cx={12} cy={12} r={4} stroke={colors.onSecondary} strokeWidth={1.8} fill="none"/>
      </Svg>
    </View>
    <Text style={s.name}>photospot<Text style={{ color: colors.secondary }}>.</Text></Text>
  </View>;
}

const s = StyleSheet.create({
  row: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  icon: { width: 36, height: 36, borderRadius: 12, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.secondary },
  name: { fontFamily: fonts.semibold, fontSize: 23, letterSpacing: -1, color: colors.ink },
  rowCompact: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  iconCompact: { width: 26, height: 26, borderRadius: 8, alignItems: 'center', justifyContent: 'center', backgroundColor: colors.secondary },
  nameCompact: { fontFamily: fonts.semibold, fontSize: 17, letterSpacing: -0.3, color: colors.ink },
});
