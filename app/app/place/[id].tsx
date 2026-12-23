import { useLocalSearchParams, useRouter } from "expo-router";
import { naverMapUrl } from "@photospot/client";
import { ApiError } from '@photospot/client';
import React, { useEffect, useState } from "react";
import { ActivityIndicator, Linking, StyleSheet, View } from "react-native";

import { api, DEMO, today } from "@/api";
import { track } from "@/analytics";
import { PhotoCredit } from "@/components/place-photo";
import { PlacePoseGuide } from "@/components/place-pose-guide";
import { PlaceGallery } from "@/components/place-gallery";
import { VisitorExamples } from '@/components/visitor-examples';
import { InstagramPosts } from "@/components/instagram-posts";
import { PlaceElements } from "@/components/place-elements";
import { DiscoveryDetails } from "@/components/place-discovery";
import { PlaceCrowding } from '@/components/place-crowding';
import { PlaceHours } from "@/components/place-hours";
import { BackIcon, ShareIcon } from "@/components/icons";
import { SECTION_BODY, SectionCard } from "@/components/section-card";
import { Body, Button, Card, ErrorBox, IconButton, Label, Muted, Screen, ScoreBar, SectionRow, Title, Toast } from "@/components/ui";
import { errorMessage, useAsync, useDocumentTitle, useNoIndex, useToast } from "@/hooks";
import { SHARE_NOTICE, shareText, shareUrl } from "@/share";
import { colors, focusRing } from "@/theme";
import { RecommendationBadge } from "@/components/recommendation-badge";
import { ScoreDetails, ScoringGuide } from "@/components/score-explanation";

/**
 * 장소 상세 (2026-12-11 A안): 상단바(‹ · 추천 목록 · 공유) → 대표 사진(겹침 없음) → 출처 → 이름·정합도 알약 →
 * 접힘 행(촬영 팁·사진·운영시간·정합도·오행·참고 자료) → 방문 전 확인 → 다녀왔어요. 네이버 지도·저장은 화면 아래 고정 바.
 */
export default function Place() {
  const { id, rec, date, spot, scene, saju, request } = useLocalSearchParams<{ id: string; rec?: string; date?: string; spot?: string; scene?: string; saju?: string; request?: string }>();
  const router = useRouter();
  const place = useAsync(() => api.getPlace(id, date, saju === "1"), [id, date, saju]);
  const p = place.data;
  const best = [p?.best_scene, ...(p?.other_scenes ?? [])].find((s) => s?.scene_id === scene) ?? p?.best_scene ?? null;
  const cover = p?.photos[0];
  // 대표 사진이 로드·실패했는지(2026-12-16 B안). URL로 기억해 두어 대표 사진이 바뀌면 자동으로 false 가 되고, 그동안 갤러리 썸네일 요청을 미룬다
  const [settledCoverUrl, setSettledCoverUrl] = useState<string | null>(null);
  const heroSettled = !!cover && settledCoverUrl === cover.url;
  const mapUrl = naverMapUrl(p?.name, p?.links.naver_map_url);
  // 없는 장소: 포즈 가이드 자리표시 없이 안내 카드만 보여주고, 웹에서는 색인되지 않게 표시한다 (S-7·F077)
  const notFound = place.error instanceof ApiError && [400, 404, 422].includes(place.error.status);
  useNoIndex(notFound, "장소를 찾을 수 없어요 · 포토스팟");
  useDocumentTitle(notFound ? null : p ? `${p.name} · 포토스팟` : "장소 정보 · 포토스팟");
  useEffect(() => { if (p) void track("place_view", { place_id: id, has_photo: !!p.photos.length, from_recommendation: !!rec, request_id: request ?? null }); }, [!!p, id, rec, request]);
  useEffect(() => { if (place.error) void track("client_error", { operation: "place_detail", name: notFound ? "not_found" : "request_failed" }); }, [place.error, notFound]);
  const [notice, showNotice] = useToast();
  const back = () => router.canGoBack() ? router.back() : router.replace("/home");
  const share = async () => {
    if (!p) return;
    const outcome = await shareText({
      title: `${p.name} · 포토스팟`,
      lines: [p.name, p.address ?? p.category, best ? `추천 장면: ${SLOT[best.time_slot] ?? best.time_slot}, ${best.spot_name}` : null, "포토스팟에서 나에게 어울리는 촬영 장소를 찾아보세요"],
      url: shareUrl(`/place/${encodeURIComponent(id)}`, "share", { utm_medium: "place" }),
    });
    void track("share_click", { surface: "place", outcome, place_id: id });
    showNotice(SHARE_NOTICE[outcome]);
  };
  // API에 장소별 저장 여부가 없어 목록으로 확인한다. 상세 표시와 병렬로 불러오고, 저장·해제 후에는 목록을 다시 받지 않는다
  const saved = useAsync(() => api.getBookmarks(), [id]);
  const [savedLocal, setSavedLocal] = useState<boolean | null>(null);
  // 숨긴 중복 장소의 예전 주소로 들어와도 대표 장소의 ID로 저장 여부를 확인하고 저장·해제하며, 혼잡도도 대표 ID로 찾는다
  const placeId = p?.place_id ?? id;
  const isSaved = savedLocal ?? !!saved.data?.some((b) => b.place_id === placeId);
  const [saving, setSaving] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [reasonsOpen, setReasonsOpen] = useState(false);
  const toggleSaved = async () => {
    if (saving) return;
    setSaving(true); setActionError(null);
    try { if (isSaved) await api.removeBookmark(placeId); else await api.saveBookmark(placeId); setSavedLocal(!isSaved); if (!isSaved && DEMO) showNotice("이 브라우저에 저장했어요. 다른 기기와 자동 동기화되지 않아요."); void track("save", { saved: !isSaved, place_id: placeId, request_id: request ?? null }); }
    catch (e) { setActionError(errorMessage(e)); void track("client_error", { operation: "save", name: "request_failed" }); }
    finally { setSaving(false); }
  };

  // 사진 바로 아래: 출처·라이선스(12px + 링크) → 장소 이름 + 회색 정합도 알약 → 주소·추천 장면 한 줄
  const identity = p ? <View style={s.identity}>
    {cover ? <PhotoCredit photo={cover} /> : null}
    <View style={s.nameRow}>
      <View style={{ flex: 1 }}><Title headingLevel={1}>{p.name}</Title></View>
      <RecommendationBadge score={best?.scoring ? best.scoring.score : p.scoring ? p.scoring.score : best?.reasons.length ? best.score : p.fit_score} saju={saju === "1"} elements={best?.recommended_elements ?? p.recommended_elements} />
    </View>
    <Muted size={13}>{p.address ?? p.category}{best ? ` · 추천 장면: ${SLOT[best.time_slot] ?? best.time_slot}, ${best.spot_name}` : ""}</Muted>
    {best ? <Muted size={12}>{best.evidence === "human" ? "검수 확정 태그" : `사진 ${best.photo_count ?? 0}장 분석 · 신뢰도 ${Math.round((best.confidence ?? 0) * 100)}%`}</Muted> : null}
  </View> : null;

  // 화면 아래 고정 바: 네이버 지도 · 저장. 저장 결과 안내와 오류도 여기에 보인다
  const bar = p ? <View testID="place-actions" style={s.bar}><View style={s.barInner}>
    {actionError ? <ErrorBox message={actionError} /> : null}
    {saved.error ? <ErrorBox message={errorMessage(saved.error)} onRetry={saved.reload} /> : null}
    <Toast message={notice} />
    <View style={s.barButtons}>
      <View style={{ flex: 1 }}>
        <Button title="네이버 지도" variant="outline" disabled={!mapUrl}
          onPress={() => { if (mapUrl) Linking.openURL(mapUrl).then(() => { void track("map_open", { place_id: id, provider: "naver" }); }).catch(() => setActionError("지도를 열지 못했어요. 다시 시도해 주세요")); }} />
      </View>
      <View style={{ flex: 1 }}><Button title={isSaved ? "저장됨 ♥" : "저장 ♡"} variant="outline" onPress={toggleSaved} loading={saving} disabled={savedLocal === null && (saved.loading || !!saved.error)} /></View>
    </View>
  </View></View> : null;

  return (
    <Screen style={s.screen} footer={bar}>
      <View style={s.topBar}>
        <IconButton label="추천 목록으로" onPress={back} style={{ marginLeft: -10, ...TOP_BAR_RING }}><BackIcon /></IconButton>
        <Muted size={13}>추천 목록</Muted>
        {p ? <IconButton label="이 장소 공유하기" onPress={() => { void share(); }} style={{ marginRight: -10, ...TOP_BAR_RING }}><ShareIcon /></IconButton> : <View style={{ width: 34 }} />}
      </View>
      {notFound ? null : !cover && p?.instagram_posts?.length ? identity
        : <PlacePoseGuide key={cover?.url ?? id} photo={cover} name={p?.name} between={identity} onPhotoSettled={() => setSettledCoverUrl(cover?.url ?? null)} />}
      <View style={s.sections}>
        {place.loading && !p ? <ActivityIndicator color={colors.accentInk} /> : null}
        {notFound ? <Card testID="place-not-found" style={{ gap: 12 }}>
          <Title headingLevel={1} size={20}>장소를 찾을 수 없어요</Title>
          <Muted>장소 주소가 잘못되었거나 더 이상 제공되지 않아요.</Muted>
          <Button title="추천 목록으로 돌아가기" onPress={() => router.replace('/home')} />
        </Card> : place.error ? <ErrorBox message={errorMessage(place.error)} onRetry={place.reload} /> : null}
        {p ? (
          <>
            <PlaceGallery key={`gallery:${id}`} placeId={id} photos={p.photos} total={p.discovery?.photo_count} onLiked={place.reload} deferThumbnails={!!cover && !heroSettled} />
            {!p.photos.length ? <InstagramPosts key={`sources:${id}`} posts={p.instagram_posts ?? []} /> : null}
            <PlaceHours place={p} />
            <PlaceCrowding key={placeId} placeId={placeId} visitDate={date ?? today()} />
            {DEMO ? <VisitorExamples placeId={id} placeName={p.name} /> : null}
            <ScoreDetails key={`score:${id}`} scoring={best?.scoring ?? p.scoring} />
            {saju === "1" && p.saju_match ? <Card style={{ gap: 8 }}>
              <Body>오행 종합 {p.saju_match.score}점 · {p.saju_match.label} 기준</Body>
              <Muted>내 오행 비율 {p.saju_match.personal_percent}% · 개인 보완 {p.saju_match.personal_points}/70 + 일진 관계 {p.saju_match.day_points}/30</Muted>
              <Muted>{p.saju_match.day_relation_label}</Muted>
              <Muted size={12}>이 점수는 선택한 촬영일의 오행 탐색 기준이에요. 사진 정합도와는 별도로 계산해요.</Muted>
            </Card> : null}
            <PlaceElements profile={p.element_profile} />
            <DiscoveryDetails evidence={p.discovery} />
            <ScoringGuide weights={p.score_weights} />
            {p.discovery_reasons?.length ? <SectionCard testID="discovery-reasons">
              <SectionRow title="추천 이유" detail={`${p.discovery_reasons.length}가지`} expanded={reasonsOpen} headingLevel={2} testID="reasons-toggle" onPress={() => setReasonsOpen(!reasonsOpen)} />
              {reasonsOpen ? <View style={SECTION_BODY}>
                {p.discovery_reasons.map((reason) => <Body key={reason.label} size={14}>{reason.label}</Body>)}
                <Muted size={12}>사진 특징·공간 설명·건축과 자연·2025년 방문객 통계를 프로필과 비교해요. 전체 기본 배점을 기준으로 계산하며 미평가 항목은 확인 전까지 점수를 더하지 않아요. 오행·일진은 별도로 평가해요.</Muted>
              </View> : null}
            </SectionCard> : null}
            {!best?.scoring && !p.scoring && best && best.reasons.length ? (
              <View style={{ gap: 12 }}>
                <Label>나와 맞는 이유</Label>
                <Card style={{ gap: 10 }}>
                  {best.reasons.map((r) => <ScoreBar key={r.label} label={r.label} points={r.points} auxiliary={r.layer === "auxiliary"} />)}
                  <View style={{ flexDirection: "row", gap: 16, paddingTop: 6 }}>
                    <Muted size={12}>■ 사진발 (실용)</Muted><Muted size={12}>■ 성향 (보조)</Muted>
                  </View>
                </Card>
              </View>
            ) : null}
            <SectionCard style={s.visitCard}>
              <Label>방문 전 확인</Label>
              {!p.hours && p.opening_hours ? <Body size={14}>원본 지도에 등록된 시간: {p.opening_hours}</Body> : null}
              {p.visit_notes.map((n) => <Body key={n} size={14}>{n}</Body>)}
              {p.source ? <Muted size={12}>{p.source.label}</Muted> : null}
              {p.source?.url ? <Button title="원본 지도에서 장소 확인" variant="outline" onPress={() => Linking.openURL(p.source!.url!).catch(() => setActionError("원본 지도를 열지 못했어요"))} /> : null}
              {!mapUrl ? <Muted size={12}>장소명이 아직 없어 네이버지도 검색을 준비 중이에요. 원본 지도에서 위치를 확인할 수 있어요.</Muted> : null}
              {DEMO ? <Muted size={12}>저장한 장소는 이 브라우저에만 보관돼요. 기기 간 자동 동기화되지 않으며 브라우저 데이터를 지우면 사라져요.</Muted> : null}
            </SectionCard>
            {rec && best ? (
              <Button title="다녀왔어요" onPress={() => router.push({ pathname: "/feedback/[recId]", params: { recId: rec, name: p.name, spot: spot ?? best.spot_id } })} />
            ) : null}
          </>
        ) : null}
      </View>
    </Screen>
  );
}

const SLOT: Record<string, string> = { morning: "아침", midday: "낮", golden_hour: "골든아워", night: "밤" };

/** 상단바는 화면 맨 위에 붙어 바깥 초점 테두리의 윗변이 잘린다. 버튼 가장자리 안쪽에 그린다. _layout 의 :focus-visible 규칙을 이기려면 인라인이어야 한다(StyleSheet 에 넣지 않는다) */
const TOP_BAR_RING = { outlineOffset: -focusRing.width };

const s = StyleSheet.create({
  screen: { paddingHorizontal: 0, paddingTop: 0, gap: 12 },
  topBar: { minHeight: 48, marginBottom: -4, paddingHorizontal: 22, flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  identity: { paddingHorizontal: 22, gap: 4, marginTop: -4 },
  nameRow: { flexDirection: "row", justifyContent: "space-between", alignItems: "flex-start", gap: 12 },
  sections: { paddingHorizontal: 22, gap: 12 },
  visitCard: { padding: 16, gap: 10 },
  bar: { backgroundColor: colors.bg, borderTopWidth: 1, borderTopColor: colors.line, paddingHorizontal: 16, paddingTop: 10, paddingBottom: 14 },
  barInner: { width: "100%", maxWidth: 680, alignSelf: "center", gap: 8 },
  barButtons: { flexDirection: "row", gap: 10 },
});
