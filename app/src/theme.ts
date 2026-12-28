/** LIT A&D homepage palette, verified 2026-10-30: ivory, cyan and orange.
 * Bright brand fills use dark text; deeper variants keep links and controls legible.
 */
import { Platform } from 'react-native';
export const colors = {
  bg: "#FCF5EF", card: "#FFFFFF", line: "#E4DAD2", lineStrong: "#8D8178",
  ink: "#24211F", muted: "#665D56",
  accent: "#00C3FF", onAccent: "#24211F", accentSoft: "#E2F7FD", accentInk: "#006580", accentBorder: "#007B9E",
  secondary: "#FE7235", onSecondary: "#24211F", secondarySoft: "#FFE8DC", secondaryInk: "#9F3712",
  terracotta: "#AC422E", divider: "#F1E9E2",
};
const family = (name: string, fallback = 'system-ui, sans-serif') => Platform.OS === 'web' ? `${name}, ${fallback}` : name;
export const fonts = { display: family("IBMPlexSansKR_600SemiBold"), body: family("IBMPlexSansKR_400Regular"), medium: family("IBMPlexSansKR_500Medium"), semibold: family("IBMPlexSansKR_600SemiBold") };
/** 모서리 2종: 카드 16 / 버튼·입력칸 12 (칩은 완전 둥글게 999) */
export const radius = { control: 12, card: 16, button: 12 };
/** 글자 단계: 제목 24 / 본문 15 / 보조 13 / 출처 12 — 12px 미만 글자는 쓰지 않는다 */
export const typeScale = { title: 24, body: 15, caption: 13, credit: 12 } as const;
/** 키보드 Tab 초점 테두리 (웹 :focus-visible). 아이보리·흰 배경 모두에서 3:1 이상 대비.
 *  insetOffset: 넘치는 부분을 자르는 카드 안의 줄은 테두리를 안쪽에 그린다. 카드 끝에서 5px 안쪽이라 둥근 모서리(16)에도 잘리지 않는다
 *  edgeOffset: 화면 맨 위에 붙은 버튼은 바깥 테두리의 윗변이 잘리므로 버튼 가장자리에 맞춰 안쪽에 그린다
 *  room: 키보드 초점이 화면·목록 끝에 걸리면 이만큼 더 보이게 한다. 바깥 테두리(5)와, 목록 왼쪽으로 10 나온 뒤로가기 버튼까지 들어가는 값 */
export const focusRing = { color: colors.accentInk, width: 3, offset: 2, insetOffset: -8, edgeOffset: -3, room: 12 };
