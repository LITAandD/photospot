import type { Bookmark } from "@photospot/client";
import React, { useState } from "react";
import { useRouter } from "expo-router";
import { ActivityIndicator, FlatList, Pressable, StyleSheet, Text, View } from "react-native";
import { api, today } from "@/api";
import { Body, Button, Card, EDGE_RING, ErrorBox, IconButton, Muted, RING_ROOM, Screen, Title } from "@/components/ui";
import { ConfirmBox, FocusArea, useConfirmFocus } from "@/components/confirm-box";
import { BackIcon } from "@/components/icons";
import { PlacePhoto } from "@/components/place-photo";
import { errorMessage, useAsync, useDocumentTitle, useRefocus } from "@/hooks";
import { colors, fonts, radius } from "@/theme";

/** 타일 사진의 위키미디어 썸네일 폭(허용 폭 500, 2026-12-12 A안). 이전 360은 허용 폭이 아니었다.
 * DPR 2~3에서도 더 큰 썸네일(960w·1280w)을 받지 않고 500px 고정(maxThumbWidth, 2026-12-16 요청자 결정 (나)). */
const TILE_THUMB_WIDTH = 500;
/** 타일의 CSS 폭(<img sizes>). Screen 본문 내용 폭 min(100vw, 680) − 44(ui.tsx), 2열 사이 12 → 타일 (내용 폭 − 12) / 2, 단 maxWidth 49%.
 * 680px 이상에서는 636 × 0.49 ≈ 312px. */
const TILE_SIZES = '(min-width: 680px) 312px, calc((100vw - 56px) / 2)';

// 2026-12-11 A안: 2열 사진 타일, 비우기는 제목 오른쪽 글자 링크, 돌아가기는 상단 ‹ (design/mockups/2026-12-11-refresh)
export default function Saved() {
  const router = useRouter();
  const saved = useAsync(() => api.getBookmarks(), []);
  useRefocus(saved.reload);
  useDocumentTitle("저장한 장소 · 포토스팟");
  // '처음으로'는 저장한 장소를 남기므로(서버 계약) 공용 기기에서는 여기서 따로 비운다 (S-11). 확인 뒤 하나씩 지우고 목록을 다시 받는다
  const [clearing, setClearing] = useState<"idle" | "confirm" | "busy">("idle");
  const [clearError, setClearError] = useState<string | null>(null);
  const clearAll = async () => {
    if (clearing === "busy") return;
    setClearing("busy"); setClearError(null);
    try {
      for (const p of saved.data ?? []) await api.removeBookmark(p.place_id);
      setClearing("idle"); saved.reload();
    } catch (e) { setClearError(errorMessage(e)); setClearing("confirm"); saved.reload(); }
  };
  const count = saved.data?.length ?? 0;
  const confirming = count > 0 && clearing !== "idle";
  const focus = useConfirmFocus(confirming, clearing === "busy");
  // 읽어줄 이름을 따로 주지 않는다: 타일 안 글(이름·주소·사진 출처·라이선스)을 그대로 읽어야 출처 표시가 보조기기에서도 유지된다
  const item = ({ item: p }: { item: Bookmark }) => <Pressable testID="saved-tile" accessibilityRole="button"
    style={s.tile} onPress={() => router.push({ pathname: "/place/[id]", params: { id: p.place_id, date: today() } })}>
    <PlacePhoto photo={p.cover_photo} fit="cover" style={s.photo} label={p.name} thumbWidth={TILE_THUMB_WIDTH} maxThumbWidth={TILE_THUMB_WIDTH} sizes={TILE_SIZES} />
    <View style={s.tileText}>
      <Text style={s.name} numberOfLines={2}>{p.name}</Text>
      <Muted size={13}>{p.address ?? "주소 정보 준비 중"}</Muted>
      {p.cover_photo ? <Muted size={12}>{p.cover_photo.attribution} · {p.cover_photo.license}</Muted> : null}
    </View>
  </Pressable>;
  return <Screen scroll={false} style={s.screen}>
    <FlatList {...RING_ROOM} data={saved.data ?? []} keyExtractor={(p) => p.place_id} renderItem={item} style={{ flex: 1 }} numColumns={2} columnWrapperStyle={s.row}
      contentContainerStyle={s.list} keyboardShouldPersistTaps="handled" initialNumToRender={8} windowSize={7}
      ListHeaderComponent={<View style={s.header}>
        <View style={s.topBar}>
          <IconButton label="추천 목록으로" onPress={() => router.replace("/home")} style={{ marginLeft: -10, ...EDGE_RING }}><BackIcon /></IconButton>
          <Muted size={13}>추천 목록</Muted>
          <View style={{ width: 34 }} />
        </View>
        <View style={s.titleRow}>
          <View style={s.titleText}>
            <Title headingLevel={1}>저장한 장소</Title>
            {saved.data ? <Text style={s.count}>{count}곳</Text> : null}
          </View>
          {count && clearing === "idle" ? <Pressable ref={focus.opener} accessibilityRole="button" accessibilityLabel="저장 목록 비우기" testID="saved-clear" style={s.textLink} onPress={() => setClearing("confirm")}>
            <Text style={s.textLinkLabel}>목록 비우기</Text>
          </Pressable> : null}
        </View>
        <Muted>다음 촬영을 위해 모아둔 나만의 장소예요.</Muted>
        {saved.loading && !saved.data ? <ActivityIndicator /> : null}
        {saved.error ? <ErrorBox message={errorMessage(saved.error)} onRetry={saved.reload} /> : null}
        {confirming ? <ConfirmBox ref={focus.box} testID="saved-clear-confirm" question={<>저장한 장소 {count}곳을 모두 지울까요? 되돌릴 수 없어요.</>}>
          {clearError ? <ErrorBox message={clearError} /> : null}
          <Button title="모두 지우기" onPress={() => { void clearAll(); }} loading={clearing === "busy"} />
          <Button title="취소" variant="outline" disabled={clearing === "busy"} onPress={() => { setClearing("idle"); setClearError(null); }} />
        </ConfirmBox> : null}
      </View>}
      ListEmptyComponent={saved.data?.length === 0 ? <FocusArea ref={focus.result}><Card><Body>아직 저장한 장소가 없어요. 장소 상세에서 저장을 눌러보세요.</Body></Card></FocusArea> : null} />
  </Screen>;
}

const s = StyleSheet.create({
  screen: { paddingTop: 0, paddingBottom: 0 },
  list: { paddingBottom: 24 },
  header: { gap: 12, paddingBottom: 16 },
  topBar: { minHeight: 48, flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: 8 },
  titleRow: { flexDirection: "row", alignItems: "flex-end", justifyContent: "space-between", gap: 12 },
  titleText: { flexDirection: "row", alignItems: "baseline", gap: 8, flexShrink: 1 },
  count: { fontFamily: fonts.body, fontSize: 15, lineHeight: 22, color: colors.muted },
  textLink: { minHeight: 44, justifyContent: "center", paddingHorizontal: 4 },
  textLinkLabel: { fontFamily: fonts.medium, fontSize: 13, color: colors.accentInk },
  row: { gap: 12, marginBottom: 16 },
  tile: { flex: 1, gap: 8, maxWidth: "49%" },
  photo: { width: "100%", height: 120, borderRadius: radius.control },
  tileText: { gap: 2 },
  name: { fontFamily: fonts.semibold, fontSize: 15, lineHeight: 21, color: colors.ink },
});
