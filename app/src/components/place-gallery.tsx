import type { PlaceDetail } from "@photospot/client";
import React, { useEffect, useMemo, useRef, useState } from "react";
import { Platform, Pressable, ScrollView, View } from "react-native";
import { Body, Button, ErrorBox, Muted, SectionRow } from "@/components/ui";
import { SECTION_BODY, SectionCard } from "@/components/section-card";
import { api } from '@/api';
import { errorMessage } from '@/hooks';
import { PlacePhoto, PhotoCredit, THUMB_WIDTH } from "@/components/place-photo";
import { colors, radius } from "@/theme";

/** deferThumbnails 가 이보다 오래 이어지면(대표 사진이 끝내 응답하지 않을 때) 썸네일을 그냥 내려받는다. */
export const THUMBNAIL_DEFER_MS = 4000;
/** 한 번에 보여 주고 받아 오는 사진 수. 서버가 상세 응답에 싣는 장수(api.media_constants.GALLERY_PAGE)와 같다. */
export const GALLERY_PAGE = 12;

type Photo = PlaceDetail["photos"][number];

/**
 * 웹 키보드 초점 테두리 자리(2026-12-23). 썸네일 줄은 넘치는 부분을 자르므로, 키보드로 썸네일에 와 있는 동안만 줄을 위로 넓혀
 * 사진 바깥에 그리는 테두리(간격 2 + 굵기 3)가 다 보이게 한다. 넓힌 만큼 위로 당겨 사진 위치는 그대로이고,
 * zIndex -1 이라 겹친 자리는 계속 '장소 사진' 머리가 눌린다. 초점이 없을 때와 앱에서는 아무것도 달라지지 않는다.
 */
const RING_ROOM = 8;
const STRIP_RING_ROOM = { marginTop: -RING_ROOM, zIndex: -1 };
/** 키보드 초점일 때만 true. 줄 끝이나 화면 끝에 걸친 썸네일은 테두리까지 보일 만큼 스크롤한다. 마우스·터치 초점에는 움직이지 않는다. */
const revealKeyboardFocus = (e: { currentTarget: unknown }) => {
  if (Platform.OS !== "web") return false;
  const node = e.currentTarget as HTMLElement;
  if (!node.matches(":focus-visible")) return false;
  node.style.scrollMargin = `${RING_ROOM}px`;
  node.scrollIntoView({ block: "nearest", inline: "nearest" });
  return true;
};

/**
 * 장소 사진 섹션(2026-12-11 A안): 머리 '장소 사진 · N장'과 썸네일 한 줄만 보이고,
 * 큰 사진·좋아요·이전/다음은 머리를 누르거나 썸네일을 고르면 펼쳐진다.
 * deferThumbnails(2026-12-16 B안): 대표 사진이 먼저 내려오도록, true 인 동안 썸네일 자리에 같은 크기의 빈 칸을 두고 요청을 미룬다.
 * 배치·버튼·라벨은 그대로이고 안쪽 그림만 비어 있다. false 가 되거나 THUMBNAIL_DEFER_MS 가 지나면 내려받고, 한 번 내려받은 뒤에는 다시 비우지 않는다.
 * total(2026-12-16 F-2): 상세 응답에는 앞 GALLERY_PAGE 장만 오므로 전체 장수를 따로 받는다. 머리 'N장'·'+N'·'n / N' 은 전체 장수로 쓰고,
 * '더 보기'·'다음 사진'이 받은 사진을 넘어서면 api.getPlacePhotos 로 다음 쪽을 받아 뒤에 잇는다. total 이 없으면 전과 같이 photos 만 쓴다.
 */
export function PlaceGallery({ photos, placeId, onLiked, deferThumbnails = false, total }: {
  photos: PlaceDetail["photos"]; placeId: string; onLiked: () => void;
  /** true 인 동안 썸네일 줄의 사진 요청을 미룬다(대표 사진 우선). */
  deferThumbnails?: boolean;
  /** 이 장소의 전체 사진 수(PlaceDetail.discovery.photo_count). photos 보다 크면 나머지를 쪽 단위로 받는다. */
  total?: number;
}) {
  const [thumbnailsReleased, setThumbnailsReleased] = useState(!deferThumbnails);
  useEffect(() => {
    if (thumbnailsReleased) return;
    if (!deferThumbnails) { setThumbnailsReleased(true); return; }
    const timer = setTimeout(() => setThumbnailsReleased(true), THUMBNAIL_DEFER_MS);
    return () => clearTimeout(timer);
  }, [deferThumbnails, thumbnailsReleased]);
  // 상세 응답 뒤에 이어 받은 사진. photos 가 새로 오면(좋아요 뒤 새로고침 등) 순서가 바뀔 수 있어 비우고 다시 받는다.
  const [extra, setExtra] = useState<Photo[]>([]);
  useEffect(() => { setExtra([]); }, [photos]);
  const all = useMemo(() => extra.length ? [...photos, ...extra] : photos, [photos, extra]);
  const count = Math.max(total ?? 0, all.length);
  const [loadingMore, setLoadingMore] = useState(false);
  const [selectedUrl, setSelectedUrl] = useState(photos[0]?.url);
  const index = Math.max(0, all.findIndex(p => p.url === selectedUrl));
  const [shown, setShown] = useState(GALLERY_PAGE);
  const [expanded, setExpanded] = useState(false);
  const [change, setChange] = useState<{ photo_id: string; like_count: number; liked: boolean } | null>(null);
  const [saving, setSaving] = useState(false);
  const [keyboardFocus, setKeyboardFocus] = useState(false);
  const ringEvents = { onFocus: (e: { currentTarget: unknown }) => setKeyboardFocus(revealKeyboardFocus(e)), onBlur: () => setKeyboardFocus(false) };
  const busy = useRef(false);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { setChange(null); setShown(v => Math.max(v, index + 1)); }, [all, index]);
  const original = all[index];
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
  /** 받은 사진이 needed 장에 못 미치면 다음 쪽을 받아 잇는다. 받은 사진 목록(이어 붙인 뒤)을 돌려준다. 실패하면 오류를 적고 그대로 둔다. */
  const fetchUpTo = async (needed: number): Promise<Photo[]> => {
    let loaded = all;
    while (loaded.length < Math.min(needed, count)) {
      const page = await api.getPlacePhotos(placeId, loaded.length, GALLERY_PAGE);
      if (!page.items.length) break;
      loaded = [...loaded, ...page.items];
    }
    if (loaded !== all) setExtra(loaded.slice(photos.length));
    return loaded;
  };
  const more = async () => {
    if (loadingMore || saving) return;
    const target = Math.min(shown + GALLERY_PAGE, count);
    setLoadingMore(true); setError(null);
    try { await fetchUpTo(target); setShown(target); setExpanded(true); }
    catch (e) { setError(errorMessage(e)); }
    finally { setLoadingMore(false); }
  };
  const select = (i: number) => { setSelectedUrl(all[i].url); setShown(v => Math.max(v, i + 1)); setError(null); setExpanded(true); };
  const step = async (i: number) => {
    if (i < all.length) { select(i); return; }
    if (loadingMore) return;
    setLoadingMore(true); setError(null);
    try {
      const loaded = await fetchUpTo(i + 1);
      if (loaded[i]) { setSelectedUrl(loaded[i].url); setShown(v => Math.max(v, i + 1)); setExpanded(true); }
    } catch (e) { setError(errorMessage(e)); }
    finally { setLoadingMore(false); }
  };
  if (!selected) return null;
  const visible = Math.min(shown, all.length);
  const remaining = count - visible;
  return <SectionCard testID="place-gallery">
    <SectionRow title="장소 사진" detail={`${count}장`} expanded={expanded} headingLevel={2} testID="gallery-toggle" onPress={() => setExpanded(!expanded)} />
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
      {count > 1 ? <View style={{ flexDirection: "row", gap: 12, alignItems: "center" }}>
        <View style={{ flex: 1 }}><Button title="이전 사진" variant="outline" disabled={index === 0 || saving || loadingMore} onPress={() => select(index - 1)} /></View>
        <Body size={13}>{index + 1} / {count}</Body>
        <View style={{ flex: 1 }}><Button title="다음 사진" variant="outline" disabled={index >= count - 1 || saving || loadingMore} onPress={() => void step(index + 1)} /></View>
      </View> : null}
    </View> : null}
    {count > 1 ? <ScrollView horizontal showsHorizontalScrollIndicator style={keyboardFocus ? STRIP_RING_ROOM : null} contentContainerStyle={{ gap: 8, paddingTop: keyboardFocus ? RING_ROOM : 0, paddingHorizontal: 16, paddingBottom: expanded ? 12 : 16 }}>
      {all.slice(0, visible).map((photo, i) => <Pressable key={photo.url} accessibilityRole="button"
        accessibilityLabel={`사진 ${i + 1} 선택, 좋아요 ${photo.like_count ?? 0}개`} accessibilityState={{ selected: index === i, disabled: saving }} disabled={saving} onPress={() => select(i)} {...ringEvents}
        style={{ borderWidth: 2, borderColor: index === i ? colors.accentBorder : colors.line, borderRadius: radius.control, overflow: "hidden", minHeight: 44 }}>
        {thumbnailsReleased
          ? <PlacePhoto photo={photo} label={`사진 ${i + 1}`} style={{ width: 72, height: 60 }} thumbWidth={THUMB_WIDTH} fetchPriority="low" />
          : <View testID="gallery-thumbnail-pending" style={{ width: 72, height: 60, backgroundColor: colors.divider }} />}
        {photo.likes_enabled ? <Muted size={12}>♥ {photo.like_count ?? 0}</Muted> : null}
      </Pressable>)}
      {remaining > 0 ? <Pressable accessibilityRole="button" accessibilityLabel={loadingMore ? '사진 불러오는 중' : `사진 ${remaining}장 더 보기`}
        accessibilityState={{ busy: loadingMore }} disabled={loadingMore} onPress={() => void more()} {...ringEvents}
        style={{ width: 72, minHeight: 60, borderRadius: radius.control, borderWidth: 1, borderColor: colors.line, alignItems: "center", justifyContent: "center" }}>
        <Muted size={13}>{loadingMore ? '…' : `+${remaining}`}</Muted>
      </Pressable> : null}
    </ScrollView> : null}
    {expanded ? <View style={{ paddingHorizontal: 16, paddingBottom: 14, gap: 8 }}>
      {remaining > 0 ? <Button title={loadingMore ? '사진 불러오는 중…' : '사진 더 보기'} variant="outline" disabled={loadingMore} onPress={() => void more()} /> : null}
      <Muted size={12}>촬영 시기에 따라 현재 모습과 다를 수 있어요.</Muted>
    </View> : null}
    {!expanded && error ? <View style={{ paddingHorizontal: 16, paddingBottom: 14 }}><ErrorBox message={error} /></View> : null}
  </SectionCard>;
}
