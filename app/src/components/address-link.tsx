import React from "react";
import { Platform, Pressable, type GestureResponderEvent, type ViewStyle } from "react-native";

/**
 * 주소가 있는 링크. 화면의 role="link"는 모두 이 부품으로 그린다 (scripts/test-address-link.cjs가 지킨다).
 * react-native-web은 role="link"의 Enter를 브라우저에 맡기는데, 주소(href)가 없으면 브라우저도 클릭을 만들지 않아 키보드로 열리지 않는다.
 * 여는 일은 onPress 하나만 맡는다: 웹에서는 브라우저의 기본 이동을 막아 두 번 열리지 않고, 화면마다 있던 기록·오류 안내가 그대로 남는다.
 * 누르는 높이는 44px. inApp은 앱 안의 화면으로 가는 링크이고, 나머지는 지금처럼 새 탭으로 연다.
 */
export function AddressLink({ href, inApp = false, onPress, style, accessibilityLabel, children }: {
  href: string; inApp?: boolean; onPress: () => void; style?: ViewStyle; accessibilityLabel?: string; children: React.ReactNode;
}) {
  const web = Platform.OS === "web";
  const address = web ? { href, hrefAttrs: inApp ? undefined : { target: "_blank", rel: "noopener" } } : undefined;
  const press = (event: GestureResponderEvent) => {
    if (web) {
      const { ctrlKey, metaKey, shiftKey } = event as unknown as MouseEvent;
      if (inApp && (ctrlKey || metaKey || shiftKey)) return;   // 새 탭·새 창으로 열기는 브라우저에 맡긴다
      event.preventDefault();
    }
    onPress();
  };
  return <Pressable accessibilityRole="link" accessibilityLabel={accessibilityLabel} style={{ minHeight: 44, justifyContent: "center", ...style }} {...address} onPress={press}>{children}</Pressable>;
}
