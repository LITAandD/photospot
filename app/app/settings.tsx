import { AnalyticsChoice } from "@/components/analytics-choice";
import React, { useCallback, useEffect, useState } from "react";
import { useRouter } from "expo-router";
import { ActivityIndicator, StyleSheet, Text, View } from "react-native";
import { analyticsAllowed, shotAnalyticsAllowed } from "@/analytics";
import { api, DEMO, PUBLIC_WEB } from "@/api";
import { deleteAccountWithProvider, LoginCancelled } from "@/auth/providers";
import { ConfirmBox, useConfirmFocus } from "@/components/confirm-box";
import { BackIcon } from "@/components/icons";
import { Body, Button, Card, EDGE_RING, ErrorBox, IconButton, ListRow, Muted, Screen, Title } from "@/components/ui";
import { errorMessage, useAsync, useDocumentTitle, useRefocus } from "@/hooks";
import { useOnboarding } from "@/state/onboarding";
import { signOutTo, takeSignOutRoute } from "@/state/sign-out";
import { ProfileSummary } from "@/components/profile-summary";
import { SajuSummary } from "@/components/shoot-plan";
import { colors, fonts, radius } from "@/theme";

// 2026-12-11 A안: 같은 폭 버튼 9개 → 목록 행 4묶음(포토 타입 / 계정·함께하기 / 개인정보 / 종료·삭제).
// 동의·통계 공유·삭제 문구와 절차는 그대로 두고 배치만 바꾼다 (design/mockups/2026-12-11-refresh).
export default function Settings() {
  const router = useRouter();
  const { dispatch } = useOnboarding();
  const profile = useAsync(() => api.getProfile(), []);
  const session = useAsync(() => api.session(), []);
  useRefocus(profile.reload);
  useDocumentTitle("내 정보 · 설정 · 포토스팟");
  type Action = "saju" | "photos" | "logout" | "delete";
  const [busy, setBusy] = useState<Action | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  // 삭제가 끝나면 첫 화면으로 옮겨 가고, 초점은 그 화면의 Screen 이 맡는다
  const focus = useConfirmFocus(confirmDelete, busy === "delete");
  // '이용 통계 공유' 행: 현재 상태를 보조 글자로 보이고, 누르면 기존 AnalyticsChoice(문구·버튼 그대로)가 펼쳐진다
  const [statsOpen, setStatsOpen] = useState(false);
  const [stats, setStats] = useState<{ allowed: boolean; shots: boolean } | null>(null);
  useEffect(() => { void Promise.all([analyticsAllowed(), shotAnalyticsAllowed()]).then(([allowed, shots]) => setStats({ allowed, shots })); }, []);
  const onStats = useCallback((allowed: boolean, shots: boolean) => setStats({ allowed, shots }), []);
  const statsLabel = stats == null ? "" : !stats.allowed ? "허용 안 함" : stats.shots ? "허용 · 한 컷 통계 포함" : "허용";
  // 로그아웃·탈퇴 후 이동은 _layout의 onSignedOut 구독이 한 번만 처리한다
  const action = async (name: Action, fn: () => Promise<unknown>, success?: string) => {
    if (busy) return;
    setBusy(name); setError(null); setNotice(null);
    try { await fn(); if (success) setNotice(success); } catch (e) { if (!(e instanceof LoginCancelled)) setError(errorMessage(e)); } finally { setBusy(null); }
  };
  const edit = () => {
    if (!profile.data || busy) return;
    dispatch({ type: "load", profile: profile.data });
    router.push("/onboarding/basic");
  };
  return <Screen style={s.screen}>
    <View style={s.topBar}>
      <IconButton label="추천 목록으로" onPress={() => router.replace("/home")} style={{ marginLeft: -10, ...EDGE_RING }}><BackIcon /></IconButton>
      <Muted size={13}>추천 목록</Muted>
      <View style={{ width: 34 }} />
    </View>
    <Title headingLevel={1}>내 정보 · 설정</Title>
    {/* 프로필이 오기 전에도 ProfileSummary 카드와 같은 높이(119.6px)를 잡아 아래 묶음이 밀리지 않게 한다 (CLS 0.137 → 자리 확보).
        profile-summary.tsx 기준: Card 테두리 1×2 + paddingVertical 12×2 + 헤더 줄 44('수정' 터치 영역, 글줄 22보다 큼) + gap 4 + Muted 14 → 22.4 + gap 4 + Muted 12 → 19.2
        = 2 + 24 + 93.6 = 119.6. 안쪽 View 93.6 = 44 + 4 + 22.4 + 4 + 19.2 */}
    {profile.loading && !profile.data ? <Card testID="settings-profile-placeholder" style={s.profilePlaceholder}>
      <View style={s.profilePlaceholderBody}><ActivityIndicator /></View>
    </Card> : null}
    {profile.error ? <ErrorBox message={errorMessage(profile.error)} onRetry={profile.reload} /> : null}
    {error ? <ErrorBox message={error} /> : null}
    {notice ? <View accessibilityLiveRegion="polite"><Card><Body>{notice}</Body></Card></View> : null}
    {profile.data ? <ProfileSummary profile={profile.data} onEdit={edit} editDisabled={!!busy} /> : null}

    <View style={s.group} testID="settings-group-type">
      <ListRow title="나의 포토 타입 보기" href="/result" />
    </View>

    <View style={s.group} testID="settings-group-account">
      <Text style={s.groupTitle} accessibilityRole="header" aria-level={2}>{DEMO ? "브라우저 데이터 · 포토스팟과 함께하기" : "계정 · 포토스팟과 함께하기"}</Text>
      {/* 배포한 웹에서는 동작하지 않는 메뉴를 숨긴다 (2026-12-27 결정 39). 설치형 앱과 PC 체험에는 그대로 보인다 */}
      {!PUBLIC_WEB ? <><ListRow title="SNS 계정 연결" href="/accounts" />
        <View style={s.divider} /><ListRow title="개발자 후원 · 포토스팟 Plus" href="/support" />
        <View style={s.divider} /></> : null}
      <ListRow title={DEMO ? "의견 메모 · 브라우저에 저장" : "의견 보내기 · 내 피드백"} href="/feedback" />
      {session.data?.is_admin && !PUBLIC_WEB ? <><View style={s.divider} /><ListRow title={DEMO ? "운영 관리 미리보기" : "운영 관리"} href="/admin" /></> : null}
    </View>

    {profile.data?.saju_enabled ? <Card style={{ gap: 12 }}>
      <SajuSummary profile={profile.data} />
      <Muted>촬영 날짜를 정할 때 오행·일진 추천을 켜면 반영해요.</Muted>
      <Button title="사주 정보 삭제 및 동의 철회" variant="outline" loading={busy === "saju"} disabled={!!busy} onPress={() => action("saju", async () => { await api.deleteSaju(); profile.reload(); }, "사주 정보를 삭제하고 동의를 철회했어요.")} />
    </Card> : null}

    <View style={s.group} testID="settings-group-privacy">
      <Text style={s.groupTitle} accessibilityRole="header" aria-level={2}>개인정보</Text>
      <ListRow title="이용 통계 공유" detail={statsLabel} expanded={statsOpen} testID="stats-toggle" onPress={() => setStatsOpen(!statsOpen)} />
      {statsOpen ? <View style={s.groupBody}><AnalyticsChoice onChange={onStats} /></View> : null}
      <View style={s.divider} /><ListRow title="개인정보 및 서비스 안내" href="/privacy" />
      <View style={s.divider} /><ListRow title="내 사진 삭제 및 분석 동의 철회" testID="revoke-photos" onPress={() => action("photos", () => api.revokeConsent("photo_analysis"), "업로드 사진을 삭제하고 분석 동의를 철회했어요.")} />
    </View>

    <View style={s.group} testID="settings-group-exit">
      <ListRow title={DEMO ? "맞춤 추천 종료" : "로그아웃"} testID="logout" onPress={() => action("logout", () => api.auth.logout())} />
      <View style={s.divider} />
      {confirmDelete ? <View style={s.groupBody}><ConfirmBox ref={focus.box} testID="delete-confirm"
        question={DEMO ? "이 브라우저의 데이터를 삭제할까요?" : "계정을 삭제할까요?"}
        details={DEMO ? ["이 브라우저에 보관한 프로필, 오행, 저장한 장소, 후기와 의견 메모를 삭제해요. 되돌릴 수 없어요."]
          : ["프로필, 오행, 저장한 장소, 후기와 업로드한 사진이 삭제돼요. 되돌릴 수 없어요.", "유료 구독은 탈퇴로 취소되지 않아요. 먼저 후원·Plus 화면에서 스토어 구독을 관리해 주세요."]}>
        <Button title={DEMO ? "브라우저 데이터 삭제 확인" : "계정과 개인정보 영구 삭제"} loading={busy === "delete"} disabled={!!busy} onPress={() => action("delete", async () => { signOutTo("/"); try { await deleteAccountWithProvider(); } finally { takeSignOutRoute(); } })} />
        <Button title="취소" variant="outline" disabled={!!busy} onPress={() => setConfirmDelete(false)} />
      </ConfirmBox></View>
      : <ListRow ref={focus.opener} title={DEMO ? "이 브라우저의 데이터 삭제" : "회원 탈퇴"} danger testID="delete-account" onPress={() => { if (!busy) setConfirmDelete(true); }} />}
    </View>
  </Screen>;
}

const s = StyleSheet.create({
  screen: { paddingTop: 0, gap: 12 },
  topBar: { minHeight: 48, flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8, marginBottom: -4 },
  group: { backgroundColor: colors.card, borderWidth: 1, borderColor: colors.line, borderRadius: radius.card, overflow: "hidden", paddingTop: 0 },
  groupBody: { paddingHorizontal: 16, paddingBottom: 16 },
  divider: { height: 1, backgroundColor: colors.divider, marginHorizontal: 16 },
  groupTitle: { fontFamily: fonts.medium, fontSize: 13, lineHeight: 18, color: colors.muted, paddingHorizontal: 16, paddingTop: 14, paddingBottom: 2 },
  // ProfileSummary 의 s.card(paddingVertical 12)와 같은 바깥 치수. 높이 근거는 위 주석
  profilePlaceholder: { paddingVertical: 12 },
  profilePlaceholderBody: { height: 93.6, justifyContent: "center" },
});
