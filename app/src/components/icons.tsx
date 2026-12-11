import React from 'react';
import Svg, { Circle, Path } from 'react-native-svg';
import { colors } from '@/theme';

/**
 * 상단바·조건 줄에 쓰는 선 아이콘(2026-12-11 A안 시안의 경로 그대로). 장식이라 aria-hidden 으로 읽어주지 않고,
 * 뜻은 감싸는 IconButton 의 label 이 전한다. accessible={false} 는 웹에서 React 경고를 내므로 쓰지 않는다 (place-photo 와 같은 이유).
 */
type IconProps = { size?: number; color?: string };

export function HeartIcon({ size = 22, color = colors.ink }: IconProps) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill="none" stroke={color} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
    <Path d="M12 20s-7-4.4-7-10a4 4 0 0 1 7-2.6A4 4 0 0 1 19 10c0 5.6-7 10-7 10z" />
  </Svg>;
}

export function PersonIcon({ size = 22, color = colors.ink }: IconProps) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill="none" stroke={color} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
    <Circle cx={12} cy={8} r={4} />
    <Path d="M4 21a8 8 0 0 1 16 0" />
  </Svg>;
}

export function BackIcon({ size = 22, color = colors.ink }: IconProps) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill="none" stroke={color} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
    <Path d="M15 6l-6 6 6 6" />
  </Svg>;
}

/** 펼침 표시. 펼쳐져 있으면 위를 향한다 */
export function ChevronIcon({ size = 16, color = colors.muted, up = false }: IconProps & { up?: boolean }) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill="none" stroke={color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round">
    <Path d={up ? 'M6 15l6-6 6 6' : 'M6 9l6 6 6-6'} />
  </Svg>;
}

/** 공유(위로 내보내기). 장소 상세 상단바 */
export function ShareIcon({ size = 22, color = colors.ink }: IconProps) {
  return <Svg width={size} height={size} viewBox="0 0 24 24" aria-hidden fill="none" stroke={color} strokeWidth={1.8} strokeLinecap="round" strokeLinejoin="round">
    <Path d="M12 3v12M7 8l5-5 5 5M5 14v5a1 1 0 0 0 1 1h12a1 1 0 0 0 1-1v-5" />
  </Svg>;
}
