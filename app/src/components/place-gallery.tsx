import type { PlaceDetail } from "@photospot/client";
import React, { useEffect, useRef, useState } from "react";
import { Pressable, ScrollView, View } from "react-native";
import { Body, Button, ErrorBox, Muted, SectionRow } from "@/components/ui";
import { SECTION_BODY, SectionCard } from "@/components/section-card";
import { api } from '@/api';
import { errorMessage } from '@/hooks';
import { PlacePhoto, PhotoCredit, THUMB_WIDTH } from "@/components/place-photo";
import { colors, radius } from "@/theme";

/** deferThumbnails 가 이보다 오래 이어지면(대표 사진이 끝내 응답하지 않을 때) 썸네일을 그냥 내려받는다. */
export const THUMBNAIL_DEFER_MS = 4000;

/**
 * 장소 사진 섹션(2026-12-11 A안): 머리 '장소 사진 · N장'과 썸네일 한 줄만 보이고,
 * 큰 사진·좋아요·이전/다음은 머리를 누르거나 썸네일을 고르면 펼쳐진다.
 * deferThumbnails(2026-12-16 B안): 대표 사진이 먼저 내려오도록, true 인 동안 썸네일 자리에 같은 크기의 빈 칸을 두고 요청을 미룬다.
 * 배치·버튼·라벨은 그대로이고 안쪽 그림만 비어 있다. false 가 되거나 THUMBNAIL_DEFER_MS 가 지나면 내려받고, 한 번 내려받은 뒤에는 다시 비우지 않는다.
 */
export function PlaceGallery({ photos, placeId, onLiked, deferThumbnails = false }: {
  photos: PlaceDetail["photos"]; placeId: string; onLiked: () => void;
  /** true 인 동안 썸네일 줄의 사진 요청을 미룬다(대표 사진 우선). */
  deferThumbnails?: boolean;
}) {
  const [thumbnailsReleased, setThumbnailsReleased] = useState(!deferThumbnails);
  useEffect(() => {
    if (thumbnailsReleased) return;
    if (!deferThumbnails) { setThumbnailsReleased(true); return; }
    const timer = setTimeout(() => setThumbnailsReleased(true), THUMBNAIL_DEFER_MS);
    return () => clearTimeout(timer);
  }, [deferThumbnails, thumbnailsReleased]);
  const [selectedUrl, setSelectedUrl] = useState(photos[0]?.url);
  const index = Math.max(0, photos.findIndex(p => p.url === selectedUrl));
  const [shown, setShown] = useState(12);
  const [expanded, setExpanded] = useState(false);
  const [change, setChange] = useState<{ photo_id: string; like_count: number; liked: boolean } | null>(null);
  const [saving, setSaving] = useState(false);
  const busy = useRef(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { setChange(null); setShown(v => Math.max(v, index + 1)); }, [photos, index]);
  const original = photos[index];
  const selected = original && change?.photo_id === original.photo_id ? { ...original, ...change } : original;
  const toggle = async () => {
    if (busy.current || !selected?.photo_id || !selected.likes_enabled) return;
    busy.current = true; setSaving(true); setError(null);
    try {
      const result = await api.setPhotoLike(placeId, selected.photo_id, !selected.liked);
      setChange(result); onLiked();
    } catch (e) { setError(errorMessage(e)); }
    finally { busy.current = false; setSaving(false); }
  };
  const select = (i: number) => { setSelectedUrl(photos[i].url); setShown(v => Math.max(v, i + 1)); setError(null); setExpanded(true); };
  if (!selected) return null;
  return <SectionCard testID="place-gallery">
    <SectionRow title="장소 사진" detail={`${photos.length}장`} expanded={expanded} headingLevel={2} testID="gallery-toggle" onPress={() => setExpanded(!expanded)} />
    {expanded ? <View style={{ ...SECTION_BODY, paddingBottom: 12, gap: 10 }}>
      <PlacePhoto photo={selected} label={selected.title ?? "장소 사진"} style={{ width: "100%", height: 240, borderRadius: 12 }} />
      <PhotoCredit photo={selected} />
      {selected.photo_id ? <View style={{ gap: 8 }}>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
          <Pressable testID="photo-like" accessibilityRole="button" aria-pressed={!!selected.liked}
            accessibilityLabel={selected.likes_enabled ? `이 사진 좋아요 ${selected.like_count ?? 0}개` : '좋아요 준비 중'}
            accessibilityState={{ selected: !!selected.liked, disabled: saving || !selected.likes_enabled }}
            disabled={saving || !selected.likes_enabled} onPress={toggle}
            // 좋아요 저장소가 없으면 눌리지 않는 버튼임을 흐림·점선·문구로 드러낸다 (F075)
            style={{ minHeight: 44, paddingHorizontal: 16, paddingVertical: 12, borderRadius: 12, borderWidth: 1,
              borderColor: selected.liked ? colors.accentBorder : colors.line, borderStyle: selected.likes_enabled ? 'solid' : 'dashed', opacity: selected.likes_enabled ? 1 : 0.6 }}>
            <Body>{saving ? '저장 중…' : !selected.likes_enabled ? '♡ 좋아요 준비 중' : `${selected.liked ? '♥' : '♡'} 좋아요 ${selected.like_count ?? 0}`}</Body>
          </Pressable>
          {index === 0 ? <Muted size={12}>대표사진 · 정합성 근거</Muted> : null}
        </View>
        {error ? <ErrorBox message={error} /> : null}
        <Muted size={12}>{selected.likes_enabled
          ? '좋아요가 많은 사진을 대표사진으로 사용해요. 동점이면 기존 공간 사진 우선순위를 유지해요.'
          : '좋아요 저장소 연결을 준비하고 있어요.'}</Muted>
      </View> : null}
      {photos.length > 1 ? <View style={{ flexDirection: "row", gap: 12, alignItems: "center" }}>
        <View style={{ flex: 1 }}><Button title="이전 사진" variant="outline" disabled={index === 0 || saving} onPress={() => select(index - 1)} /></View>
        <Body size={13}>{index + 1} / {photos.length}</Body>
        <View style={{ flex: 1 }}><Button title="다음 사진" variant="outline" disabled={index >= photos.length - 1 || saving} onPress={() => select(index + 1)} /></View>
      </View> : null}
    </View> : null}
    {photos.length > 1 ? <ScrollView horizontal showsHorizontalScrollIndicator contentContainerStyle={{ gap: 8, paddingHorizontal: 16, paddingBottom: expanded ? 12 : 16 }}>
      {photos.slice(0, shown).map((photo, i) => <Pressable key={photo.url} accessibilityRole="button"
        accessibilityLabel={`사진 ${i + 1} 선택, 좋아요 ${photo.like_count ?? 0}개`} accessibilityState={{ selected: index === i, disabled: saving }} disabled={saving} onPress={() => select(i)}
        style={{ borderWidth: 2, borderColor: index === i ? colors.accentBorder : colors.line, borderRadius: radius.control, overflow: "hidden", minHeight: 44 }}>
        {thumbnailsReleased
          ? <PlacePhoto photo={photo} label={`사진 ${i + 1}`} style={{ width: 72, height: 60 }} thumbWidth={THUMB_WIDTH} fetchPriority="low" />
          : <View testID="gallery-thumbnail-pending" style={{ width: 72, height: 60, backgroundColor: colors.divider }} />}
        {photo.likes_enabled ? <Muted size={12}>♥ {photo.like_count ?? 0}</Muted> : null}
      </Pressable>)}
      {shown < photos.length ? <Pressable accessibilityRole="button" accessibilityLabel={`사진 ${photos.length - shown}장 더 보기`} onPress={() => { setShown(Math.min(photos.length, shown + 12)); setExpanded(true); }}
        style={{ width: 72, minHeight: 60, borderRadius: radius.control, borderWidth: 1, borderColor: colors.line, alignItems: "center", justifyContent: "center" }}>
        <Muted size={13}>+{photos.length - shown}</Muted>
      </Pressable> : null}
    </ScrollView> : null}
    {expanded ? <View style={{ paddingHorizontal: 16, paddingBottom: 14, gap: 8 }}>
      {shown < photos.length ? <Button title="사진 더 보기" variant="outline" onPress={() => setShown(Math.min(photos.length, shown + 12))} /> : null}
      <Muted size={12}>촬영 시기에 따라 현재 모습과 다를 수 있어요.</Muted>
    </View> : null}
  </SectionCard>;
}
