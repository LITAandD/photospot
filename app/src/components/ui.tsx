import { Link, useFocusEffect, useRouter } from "expo-router";
import React, { useCallback, useRef } from "react";
import { ActivityIndicator, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View, type ViewStyle } from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { colors, focusRing, fonts, radius, typeScale } from "@/theme";

/** 처음 열린 화면은 브라우저 기본 초점을 그대로 두고, 화면을 옮긴 뒤부터 새 화면 안으로 초점을 보낸다 */
let screensShown = 0;
let headingIds = 0;

/*
 * 키보드 초점 테두리가 잘리는 자리에 쓰는 값. 선·색은 _layout 의 :focus-visible 이 그리므로 마우스·터치에는 보이지 않는다.
 * StyleSheet 에 넣으면 클래스가 되어 :focus-visible 의 outline-offset 에 지므로 인라인으로 둔다.
 */
/** 넘치는 부분을 자르는 카드(SectionCard·설정 묶음·홈 조건 줄) 안의 줄: 테두리를 줄 안쪽에 그린다 */
export const INSET_RING = { outlineOffset: focusRing.insetOffset };
/** 화면 맨 위에 붙은 상단바 버튼: 버튼 가장자리 안쪽에 그린다 */
export const EDGE_RING = { outlineOffset: focusRing.edgeOffset };
/** 넘치는 부분을 자르는 스크롤 영역(ScrollView·FlatList)에 펼쳐 넣는다. 안쪽에 키보드 초점이 있는 동안만 _layout 의 규칙이
 *  좌우로 넓히고 같은 만큼 안쪽 여백을 둬, 내용은 움직이지 않고 바깥 테두리만 보인다. 앱에서는 쓰이지 않는 값이다 */
export const RING_ROOM: object = { dataSet: { ringRoom: "" } };
/** 가로로 넘기는 줄의 onFocus: 브라우저는 일부만 보이는 버튼으로 Tab 해도 옆으로 넘기지 않으므로, 키보드 초점일 때만 다 보이게 넘긴다 */
export const revealKeyboardFocus = (e: { target: unknown }) => {
  if (Platform.OS !== "web") return;
  const node = e.target as HTMLElement;
  if (node.matches(":focus-visible")) node.scrollIntoView({ block: "nearest", inline: "nearest" });
};

/**
 * 웹: <main> 영역에 화면 이름을 붙인다. 1단계 제목이 그려져 있으면 그 제목을(aria-labelledby),
 * 아직 없으면(결과·장소 상세처럼 내용이 늦게 그려지는 화면) 탭 제목에서 " · 포토스팟"을 뗀 이름을 쓴다.
 */
export function labelScreenMain(node: HTMLElement, documentTitle: string): boolean {
  const heading = node.querySelector<HTMLElement>("h1");
  if (heading) {
    if (!heading.id) heading.id = `screen-title-${++headingIds}`;
    node.setAttribute("aria-labelledby", heading.id);
    node.removeAttribute("aria-label");
    return true;
  }
  node.removeAttribute("aria-labelledby");
  node.setAttribute("aria-label", documentTitle.replace(/ · 포토스팟$/, ""));
  return false;
}

/**
 * 화면 본문. 웹에서는 <main> 영역이 되고, 다른 화면에서 넘어오면 키보드·스크린리더 초점을
 * 본문의 맨 앞(main 영역 자체)으로 옮긴다. 스크린리더는 영역 이름인 화면 제목을 읽고,
 * 다음 Tab은 제목 위에 있는 첫 버튼(뒤로가기·상단 아이콘)으로 간다. 영역 자체에는 초점 테두리를 그리지 않는다.
 * 앱에서는 네비게이터가 화면 전환을 알려 준다.
 */
export function Screen({ children, scroll = true, style, wide = false, footer }: { children: React.ReactNode; scroll?: boolean; style?: ViewStyle; wide?: boolean; footer?: React.ReactNode }) {
  const root = useRef<View>(null);
  useFocusEffect(useCallback(() => {
    if (Platform.OS !== "web") return;
    const moveFocus = screensShown++ > 0;
    const node = root.current as unknown as HTMLElement | null;
    if (!node || typeof node.querySelector !== "function") return;
    const title = () => (typeof document === "undefined" ? "" : document.title);
    let observer: MutationObserver | undefined;
    const frame = requestAnimationFrame(() => {
      // 제목이 아직 없으면 그려질 때까지 지켜보다가 영역 이름을 그 제목으로 바꾼다
      if (!labelScreenMain(node, title()) && typeof MutationObserver === "function") {
        observer = new MutationObserver(() => { if (labelScreenMain(node, title())) observer?.disconnect(); });
        observer.observe(node, { childList: true, subtree: true });
      }
      if (!moveFocus) return;
      node.setAttribute("tabindex", "-1");
      node.style.outline = "none";
      node.focus();
    });
    return () => { cancelAnimationFrame(frame); observer?.disconnect(); };
  }, []));
  const body = <View ref={root} role="main" style={[s.body, wide && { maxWidth: 1080 }, style]}>{children}</View>;
  return (
    <SafeAreaView style={s.safe} edges={["top", "bottom"]}>
      {scroll ? <ScrollView contentContainerStyle={s.scroll} keyboardShouldPersistTaps="handled">{body}</ScrollView> : body}
      {footer}
    </SafeAreaView>
  );
}

type TextProps = { children: React.ReactNode; size?: number; headingLevel?: 1 | 2 | 3 };
export function Title({ children, size = typeScale.title, headingLevel }: TextProps) {
  return <Text accessibilityRole={headingLevel ? "header" : undefined} aria-level={headingLevel} style={[s.title, { fontSize: size, lineHeight: size * 1.35 }]}>{children}</Text>;
}
/** 보조 글자. 12px 미만으로 요청해도 12px로 올린다 */
export const Muted = ({ children, size = 14 }: { children: React.ReactNode; size?: number }) => {
  const fontSize = Math.max(typeScale.credit, size);
  return <Text style={{ fontFamily: fonts.body, fontSize, lineHeight: fontSize * 1.6, color: colors.muted }}>{children}</Text>;
};
export const Label = ({ children }: { children: React.ReactNode }) => <Text style={s.label}>{children}</Text>;
export const Body = ({ children, size = typeScale.body, headingLevel }: TextProps) => (
  <Text accessibilityRole={headingLevel ? "header" : undefined} aria-level={headingLevel} style={{ fontFamily: fonts.body, fontSize: size, lineHeight: size * 1.55, color: colors.ink }}>{children}</Text>
);

export function Button({ title, onPress, variant = "primary", disabled, loading, accessibilityLabel, expanded }:
  { title: string; onPress: () => void; variant?: "primary" | "outline"; disabled?: boolean; loading?: boolean; accessibilityLabel?: string; expanded?: boolean }) {
  const primary = variant === "primary";
  return (
    <Pressable onPress={onPress} disabled={disabled || loading} accessibilityRole="button"
      accessibilityLabel={accessibilityLabel ?? title}
      aria-expanded={expanded} aria-busy={!!loading} accessibilityState={{ disabled: !!(disabled || loading), busy: !!loading }}
      style={({ pressed }) => [s.button, primary ? s.buttonPrimary : s.buttonOutline, disabled && { opacity: 0.48 }, pressed && { opacity: 0.85, transform: [{ scale: 0.99 }] }]}>
      {loading ? <ActivityIndicator color={primary ? colors.onAccent : colors.ink} /> :
        <Text style={[s.buttonText, { color: primary ? colors.onAccent : colors.ink }]}>{title}</Text>}
    </Pressable>
  );
}

export function Chip({ label, selected, onPress, disabled, role = "button" }: { disabled?: boolean; label: string; selected: boolean; onPress: () => void; role?: "button" | "radio" }) {
  return (
    <Pressable onPress={onPress} disabled={disabled} aria-disabled={disabled} accessibilityRole={role} aria-pressed={role === "button" ? selected : undefined} aria-checked={role === "radio" ? selected : undefined} accessibilityState={role === "radio" ? { checked: selected } : { selected }}
      style={({ pressed }) => [s.chip, disabled && {opacity:0.48}, selected && s.selectedChip, pressed && { opacity: 0.8 }]}>
      <Text style={[s.chipText, selected && { color: colors.onAccent, fontFamily: fonts.semibold }]}>{label}</Text>
    </Pressable>
  );
}

/** 왼쪽 제목 + 오른쪽 설명이 있는 선택 카드 (성별·체형·MBTI 등) */
export function OptionRow({ title, desc, selected, onPress, swatch }:
  { title: string; desc?: string; selected: boolean; onPress: () => void; swatch?: string }) {
  return (
    <Pressable onPress={onPress} accessibilityRole="button" aria-pressed={selected} accessibilityState={{ selected }}
      style={[s.option, selected && s.selected]}>
      {swatch ? <View style={[s.swatch, { backgroundColor: swatch }]} /> : null}
      {swatch ? <View style={{ flex: 1, gap: 4 }}>
        <Text style={[s.optionTitle, selected && { color: colors.accentInk }]}>{title}</Text>
        {desc ? <Text style={[s.optionDesc, { textAlign: "left", flex: 0, fontSize: 12 }]}>{desc}</Text> : null}
      </View> : <><Text style={[s.optionTitle, selected && { color: colors.accentInk }]}>{title}</Text>
        {desc ? <Text style={s.optionDesc}>{desc}</Text> : null}</>}
    </Pressable>
  );
}

export function Field({ label, value, onChange, placeholder, suffix, keyboard = "default", invalid, describedBy, onBlur, onSubmit, autoComplete }:
  { label: string; value: string; onChange: (v: string) => void; placeholder?: string; suffix?: string; keyboard?: "default" | "numeric"; invalid?: boolean; describedBy?: string; onBlur?: () => void; onSubmit?: () => void; autoComplete?: "off" }) {
  return (
    <View style={{ gap: 8 }}>
      <Label>{label}</Label>
      <View style={s.field}>
        <TextInput value={value} onChangeText={onChange} placeholder={placeholder} keyboardType={keyboard}
          aria-invalid={invalid} aria-describedby={describedBy} onBlur={onBlur} onSubmitEditing={onSubmit} autoComplete={autoComplete}
          placeholderTextColor={colors.muted} style={s.fieldInput} accessibilityLabel={label} />
        {suffix ? <Text style={s.optionDesc}>{suffix}</Text> : null}
      </View>
    </View>
  );
}

export function StepHeader({ step, total, backHref, skipHref, onSkip, disabled }: { step: number; total: number; backHref: string; skipHref?: string; onSkip?: () => void; disabled?: boolean }) {
  const router = useRouter();
  return (
    <View role="navigation" accessibilityLabel={`단계 이동 · ${step} / ${total}`} style={s.header}>
      <Pressable onPress={() => (router.canGoBack() ? router.back() : router.replace(backHref as never))} accessibilityRole="button" accessibilityLabel="이전" style={s.iconButton}>
        <Text style={{ fontSize: 22, color: colors.ink }}>‹</Text>
      </Pressable>
      <View style={s.progress}>
        {Array.from({ length: total }, (_, i) => (
          <View key={i} style={[s.progressSeg, { backgroundColor: i < step ? colors.accent : colors.line }]} />
        ))}
      </View>
      {onSkip ? <Pressable onPress={onSkip} disabled={disabled} accessibilityRole="button" accessibilityState={{ disabled: !!disabled }} style={s.skipTarget}><Text style={s.skip}>건너뛰기</Text></Pressable> : skipHref ? <Link href={skipHref as never} asChild><Pressable accessibilityRole="link" style={s.skipTarget}><Text style={s.skip}>건너뛰기</Text></Pressable></Link> : <View style={{ width: 56 }} />}
    </View>
  );
}

export function ScoreBar({ label, points, max = 16, auxiliary }: { label: string; points: number; max?: number; auxiliary?: boolean }) {
  return (
    <View style={s.scoreRow}>
      <Text style={[s.optionDesc, { color: colors.ink, width: 126 }]}>{label}</Text>
      <View style={s.track}><View style={[s.fill, { width: `${Math.min(100, (points / max) * 100)}%`, backgroundColor: auxiliary ? colors.terracotta : colors.accent }]} /></View>
      <Text style={[s.optionDesc, { color: colors.ink, fontFamily: fonts.semibold, width: 34, textAlign: "right" }]}>+{points}</Text>
    </View>
  );
}

export const Card = ({ children, style, testID }: { children: React.ReactNode; style?: ViewStyle; testID?: string }) => <View testID={testID} style={[s.card, style]}>{children}</View>;

/** 잠깐 보이는 안내 (공유 복사 등). role=status 로 보조기기에 조용히 읽힌다 */
export function Toast({ message, testID = "toast" }: { message: string | null; testID?: string }) {
  if (!message) return null;
  return (
    <View testID={testID} role="status" aria-live="polite" accessibilityLiveRegion="polite" style={s.toast}>
      <Text style={s.toastText}>{message}</Text>
    </View>
  );
}

export function ErrorBox({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <Card style={{ gap: 12 }}>
      <View accessibilityRole="alert" accessibilityLiveRegion="assertive"><Body>{message}</Body></View>
      {onRetry ? <Button title="다시 시도" variant="outline" onPress={onRetry} /> : null}
    </Card>
  );
}

/** 목록 행 (설정 등). 왼쪽 제목, 오른쪽 보조 글자와 › 표시. 행 사이 구분선은 상위에서 그린다 */
export function ListRow({ ref, title, detail, onPress, href, accessibilityLabel, danger, testID, expanded }:
  { title: string; detail?: string; onPress?: () => void; href?: string; accessibilityLabel?: string; danger?: boolean; testID?: string;
    /** 확인 상자를 닫은 뒤 초점을 돌려받는 행(설정 '이 브라우저의 데이터 삭제') */
    ref?: React.Ref<View>;
    /** 아래로 펼쳐지는 행(설정 '이용 통계 공유'): aria-expanded 와 화살표 방향으로 상태를 알린다 */
    expanded?: boolean }) {
  const label = accessibilityLabel ?? (detail ? `${title}, ${detail}` : title);
  // Link asChild 는 자식 style 을 {...style} 로 펼쳐 합치므로 함수형 style 이 사라진다 — href 면 정적 style 을 넘긴다.
  // 배열이면 expo-router 가 'array of styles to a child of <Slot>' 오류를 던지므로(설정 화면에서 실측) 평탄한 객체로 넘긴다
  const rowStyle = [s.listRow, INSET_RING];
  const flatRow = StyleSheet.flatten(rowStyle);
  const row = (
    <Pressable ref={ref} onPress={onPress} testID={testID} accessibilityRole={href ? "link" : "button"} accessibilityLabel={label}
      aria-expanded={expanded} accessibilityState={expanded === undefined ? undefined : { expanded }}
      style={href ? flatRow : ({ pressed }) => [...rowStyle, pressed && { opacity: 0.8 }]}>
      <Text style={[s.listRowTitle, danger && { color: colors.terracotta }]}>{title}</Text>
      <View style={s.listRowSide}>
        {/* 앞의 공백은 화면에 안 보이지만(줄 앞 공백은 접힘) 제목과 보조 글자가 "공유허용"처럼 붙어 읽히지 않게 한다 */}
        {detail ? <Text style={s.listRowDetail} numberOfLines={1}>{` ${detail}`}</Text> : null}
        <Text aria-hidden importantForAccessibility="no-hide-descendants" style={[s.chevron, expanded ? { transform: [{ rotate: "90deg" }] } : null]}>›</Text>
      </View>
    </Pressable>
  );
  return href ? <Link href={href as never} asChild>{row}</Link> : row;
}

/** 접힘 행 헤더 (운영시간·정합도 등). 눌러서 펼치고 접으며, 상태는 aria-expanded 와 accessibilityState 둘 다로 알린다 */
export function SectionRow({ title, detail, expanded, onPress, testID, headingLevel }:
  { title: string; detail?: string; expanded: boolean; onPress: () => void; testID?: string; headingLevel?: 1 | 2 | 3 }) {
  const label = detail ? `${title}, ${detail}` : title;
  const control = (
    <Pressable onPress={onPress} testID={testID} accessibilityRole="button" accessibilityLabel={label}
      aria-expanded={expanded} accessibilityState={{ expanded }}
      style={({ pressed }) => [s.listRow, INSET_RING, pressed && { opacity: 0.8 }]}>
      <Text style={s.sectionRowTitle}>{title}</Text>
      <View style={s.listRowSide}>
        {detail ? <Text style={s.listRowDetail} numberOfLines={1}>{detail}</Text> : null}
        <Text aria-hidden importantForAccessibility="no-hide-descendants" style={[s.chevron, { transform: [{ rotate: expanded ? "90deg" : "0deg" }] }]}>›</Text>
      </View>
    </Pressable>
  );
  return headingLevel ? <View accessibilityRole="header" aria-level={headingLevel}>{control}</View> : control;
}

/** 44×44 아이콘 버튼. 읽어줄 이름(label)은 필수이고 children 에 SVG 나 글자 아이콘을 넣는다 */
export function IconButton({ label, onPress, children, href, testID, style }:
  { label: string; onPress?: () => void; children: React.ReactNode; href?: string; testID?: string; style?: ViewStyle }) {
  // Link asChild 는 자식 style 을 {...style} 로 펼쳐 합치므로 함수형 style 이 사라진다 — href 면 평탄한 정적 style 을 넘긴다(배열은 expo-router 오류)
  const box = [s.iconButtonBox, style];
  const flatBox = StyleSheet.flatten(box);
  const button = (
    <Pressable onPress={onPress} testID={testID} accessibilityRole={href ? "link" : "button"} accessibilityLabel={label}
      style={href ? flatBox : ({ pressed }) => [...box, pressed && { opacity: 0.7 }]}>
      {children}
    </Pressable>
  );
  return href ? <Link href={href as never} asChild>{button}</Link> : button;
}

const s = StyleSheet.create({
  safe: { flex: 1, backgroundColor: colors.bg },
  scroll: { flexGrow: 1 },
  body: { flex: 1, width: "100%", maxWidth: 680, alignSelf: "center", paddingHorizontal: 22, paddingTop: 12, paddingBottom: 32, gap: 20 },
  title: { fontFamily: fonts.display, color: colors.ink, letterSpacing: -0.9 },
  label: { fontFamily: fonts.semibold, fontSize: 14, color: colors.ink },
  button: { minHeight: 48, paddingVertical: 12, paddingHorizontal: 18, borderRadius: radius.button, alignItems: "center", justifyContent: "center" },
  buttonPrimary: { backgroundColor: colors.accent, borderWidth: 1, borderColor: colors.accentBorder },
  buttonOutline: { borderWidth: 1, borderColor: colors.lineStrong, backgroundColor: colors.card },
  buttonText: { fontFamily: fonts.semibold, fontSize: 15, textAlign: 'center' },
  chip: { minHeight: 44, minWidth: 44, paddingHorizontal: 14, paddingVertical: 10, borderRadius: 999, borderWidth: 1, borderColor: colors.lineStrong, backgroundColor: colors.card, justifyContent: "center" },
  chipText: { fontFamily: fonts.medium, fontSize: 14, color: colors.muted },
  selectedChip: { borderColor: colors.accentBorder, backgroundColor: colors.accent },
  selected: { borderColor: colors.accentBorder, backgroundColor: colors.accentSoft },
  option: { minHeight: 58, paddingHorizontal: 16, paddingVertical: 14, borderRadius: radius.control, borderWidth: 1, borderColor: colors.lineStrong, backgroundColor: colors.card, flexDirection: "row", alignItems: "center", gap: 10 },
  optionTitle: { fontFamily: fonts.semibold, fontSize: 15, color: colors.ink, flexShrink: 1 },
  optionDesc: { fontFamily: fonts.body, fontSize: 13, color: colors.muted, flex: 1, textAlign: "right" },
  swatch: { width: 26, height: 26, borderRadius: 13 },
  field: { minHeight: 56, borderRadius: radius.control, borderWidth: 1, borderColor: colors.lineStrong, backgroundColor: colors.card, paddingHorizontal: 16, flexDirection: "row", alignItems: "center", gap: 8 },
  fieldInput: { flex: 1, fontFamily: fonts.body, fontSize: 16, color: colors.ink },
  header: { height: 44, flexDirection: "row", alignItems: "center", gap: 12 },
  iconButton: { width: 44, height: 44, marginLeft: -10, alignItems: "center", justifyContent: "center" },
  progress: { flex: 1, flexDirection: "row", gap: 6 },
  progressSeg: { flex: 1, height: 5, borderRadius: 3 },
  skip: { fontFamily: fonts.body, fontSize: 14, color: colors.muted, width: 56, textAlign: "right" },
  skipTarget: { minHeight: 44, minWidth: 56, justifyContent: "center" },
  scoreRow: { flexDirection: "row", alignItems: "center", gap: 10 },
  track: { flex: 1, height: 8, borderRadius: 4, backgroundColor: colors.divider },
  fill: { height: 8, borderRadius: 4 },
  card: { backgroundColor: colors.card, borderRadius: radius.card, borderWidth: 1, borderColor: colors.line, padding: 16 },
  listRow: { minHeight: 52, paddingHorizontal: 16, paddingVertical: 8, flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 12, backgroundColor: "transparent" },
  listRowTitle: { fontFamily: fonts.body, fontSize: typeScale.body, lineHeight: typeScale.body * 1.4, color: colors.ink, flexShrink: 1 },
  listRowSide: { flexDirection: "row", alignItems: "center", gap: 8, flexShrink: 1 },
  listRowDetail: { fontFamily: fonts.body, fontSize: typeScale.caption, lineHeight: typeScale.caption * 1.4, color: colors.muted, textAlign: "right", flexShrink: 1 },
  chevron: { fontSize: 20, lineHeight: 22, color: colors.lineStrong },
  sectionRowTitle: { fontFamily: fonts.semibold, fontSize: typeScale.body, lineHeight: typeScale.body * 1.4, color: colors.ink, flexShrink: 0 },
  iconButtonBox: { width: 44, height: 44, borderRadius: radius.control, alignItems: "center", justifyContent: "center" },
  toast: { backgroundColor: colors.ink, borderRadius: radius.control, paddingHorizontal: 16, paddingVertical: 12 },
  toastText: { fontFamily: fonts.body, fontSize: 14, lineHeight: 20, color: colors.bg, textAlign: "center" },
});
