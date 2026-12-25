import React, { useEffect, useRef } from "react";
import { Platform, View } from "react-native";

import { Body, Card, Muted } from "@/components/ui";
import { focusRing, radius } from "@/theme";

const dom = (ref: React.RefObject<View | null>) => ref.current as unknown as HTMLElement | null;
/** 초점을 가진 버튼이 사라졌거나(body) from 에 해당할 때만 옮긴다. 그사이 사용자가 다른 곳으로 갔으면 건드리지 않는다 */
function moveFocus(node: HTMLElement | null, from: (at: Element) => boolean = () => false) {
  const at = document.activeElement;
  if (!node || (at && at !== document.body && !from(at))) return;
  node.focus({ preventScroll: true });   // 마우스·터치는 스크롤 위치가 그대로다
  if (!node.matches(":focus-visible")) return;
  node.style.scrollMargin = `${focusRing.room}px`;   // 테두리까지 보이게
  node.scrollIntoView({ block: "nearest" });
}

/** 취소를 누른 Enter 를 떼지 않고 있으면 초점이 돌아간 버튼이 또 눌려 상자가 다시 열린다. 뗄 때까지 반복 입력만 막는다 */
function ignoreHeldEnter() {
  const block = (e: KeyboardEvent) => { if (e.key === "Enter" && e.repeat) e.preventDefault(); };
  document.addEventListener("keydown", block, true);
  document.addEventListener("keyup", () => document.removeEventListener("keydown", block, true), { capture: true, once: true });
}

/**
 * 버튼이 확인 상자(ConfirmBox)로 바뀌는 자리의 초점 (웹만. 앱에서는 아무 일도 하지 않는다).
 * - 열면 상자 자체로 보낸다. 지우기 버튼이 아니어서 Enter 를 누르고 있거나 두 번 눌러도 지워지지 않는다.
 * - 지우는 동안 버튼이 꺼져도 상자에 머문다.
 * - 취소하면 연 버튼으로 돌아간다. 다 지우면 결과 안내(result)로 가고, 안내가 아직 없으면 그려질 때까지 화면 맨 앞(main)에 둔다.
 */
export function useConfirmFocus(open: boolean, busy: boolean) {
  const opener = useRef<View>(null), box = useRef<View>(null), result = useRef<View>(null);
  const main = useRef<HTMLElement | null>(null);
  const last = useRef({ open: false, busy: false, waiting: false });
  useEffect(() => {
    if (Platform.OS !== "web") return;
    const was = last.current;
    const now = last.current = { open, busy, waiting: was.waiting };
    if (open && (!was.open || (busy && !was.busy))) {
      const node = dom(box);
      main.current = node?.closest<HTMLElement>("main,[role=main]") ?? null;
      moveFocus(node, (at) => !!node?.contains(at));
    } else if (!open && was.open) {
      if (!was.busy && opener.current) { ignoreHeldEnter(); moveFocus(dom(opener)); return; }
      now.waiting = true;
      if (!result.current && main.current) {
        main.current.setAttribute("tabindex", "-1");
        main.current.style.outline = "none";
        moveFocus(main.current);
      }
    }
    if (now.waiting && result.current) {
      now.waiting = false;
      moveFocus(dom(result), (at) => at === main.current);
    }
  });
  return { opener, box, result };
}

/** 초점을 받는 자리: Tab 순서에는 끼지 않고, 키보드로 왔을 때만 카드 모서리를 따라 테두리가 보인다 */
const FOCUS_AREA = { borderRadius: radius.card };

export function FocusArea({ ref, children }: { ref: React.Ref<View>; children: React.ReactNode }) {
  return <View ref={ref} tabIndex={-1} style={FOCUS_AREA}>{children}</View>;
}

/** 되돌릴 수 없는 일을 하기 전의 확인 상자. 초점을 받으면 질문(이름)과 안내(설명)를 읽는다 */
export function ConfirmBox({ ref, testID, question, details = [], children }:
  { ref: React.Ref<View>; testID: string; question: React.ReactNode; details?: string[]; children: React.ReactNode }) {
  const questionId = `${testID}-question`, id = (i: number) => `${testID}-detail-${i}`;
  const web = Platform.OS === "web" ? { role: "group" as const, tabIndex: -1 as const, "aria-labelledby": questionId,
    "aria-describedby": details.map((_, i) => id(i)).join(" ") || undefined } : null;
  return (
    <View ref={ref} {...web} style={FOCUS_AREA}>
      <Card testID={testID} style={{ gap: 12 }}>
        <View id={questionId}><Body>{question}</Body></View>
        {details.map((text, i) => <View key={text} id={id(i)}><Muted>{text}</Muted></View>)}
        {children}
      </Card>
    </View>
  );
}
