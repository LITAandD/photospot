import React, { useState } from "react";
import { Image, Linking, Platform, Pressable, StyleSheet, Text, View, type ViewStyle } from "react-native";
import Svg, { Circle, Path, Rect } from "react-native-svg";
import { colors, fonts } from "@/theme";
import { photoAllowsModifications } from "@photospot/client";

type Photo = { url: string; attribution: string; keep_aspect_ratio: boolean; license?: string; source_url?: string | null; license_url?: string | null; original_url?: string | null; width?: number | null; height?: number | null };

/** 목록 카드(72px)·갤러리 썸네일(76px)이 DPR 3까지 선명한 위키미디어 썸네일 폭(허용 폭 목록에 있는 값). 상세 대표 사진은 원래 크기(960px)를 쓴다. */
export const THUMB_WIDTH = 330;
/** 이 폭 이하의 칸은 썸네일을 요청한다. */
export const SMALL_FRAME_PX = 160;
/** 위키미디어가 만들어 주는 썸네일 폭(w.wiki/GHai). 그 밖의 폭(예: 800)은 HTTP 400으로 거부돼 원본급을 다시 받게 된다(2026-12-12 측정). */
export const WIKIMEDIA_THUMB_WIDTHS = [20, 40, 60, 120, 250, 330, 500, 960, 1280, 1920, 3840] as const;
/** 웹 srcset 후보 수: 반올림된 폭부터 허용 목록에서 이만큼(예: 500·960·1280 → DPR 1~3). */
const SRCSET_CANDIDATES = 3;
const WIKIMEDIA = /^https:\/\/(upload|thumb)\.wikimedia\.org(\/[^?#]*)(\?[^#]*)?$/;
const THUMB_NAME = /^(\d+)px-(.+)$/;

/** 요청 폭을 위키미디어 허용 폭으로 올림한다(800→960, 360→500). 목록 최대값보다 크면 최대값(3840). */
export function snapThumbWidth(width: number): number {
  return WIKIMEDIA_THUMB_WIDTHS.find(allowed => allowed >= width) ?? WIKIMEDIA_THUMB_WIDTHS[WIKIMEDIA_THUMB_WIDTHS.length - 1];
}

/** 위키미디어 사진 URL의 width px 썸네일. 폭은 허용 폭으로 올림하고, 다른 호스트, 이미 더 작은 썸네일, 원본보다 큰 요청은 그대로 둔다 (api/catalog_media.thumb_url과 같은 규칙). */
export function thumbnailUrl(url: string, width: number, originalWidth?: number | null): string {
  const match = WIKIMEDIA.exec(url);
  if (!match) return url;
  width = snapThumbWidth(width);
  if (originalWidth && width >= originalWidth) return url;
  const [, host, path, query = ""] = match;
  const segments = path.split("/");
  const last = segments.length - 1;
  if (segments.includes("thumb")) {
    const name = THUMB_NAME.exec(segments[last]);
    if (!name || Number(name[1]) <= width) return url;
    segments[last] = `${width}px-${name[2]}`;
  } else {
    if (segments.length < 6 || segments[2] !== "commons" || !/\.(jpe?g|png|gif)$/i.test(segments[last])) return url;
    segments.splice(3, 0, "thumb");
    segments.push(`${width}px-${segments[segments.length - 1]}`);
  }
  return `https://${host}.wikimedia.org${segments.join("/")}${query}`;
}

/** 웹 <img>의 srcset. 반올림된 폭부터 허용 목록을 올라가며 SRCSET_CANDIDATES개(500 요청 → 500w·960w·1280w).
 * 원본 폭 이상인 후보와 maxWidth보다 큰 후보는 넣지 않고, 더 줄일 수 없어 URL이 같아지는 후보는 하나로 합친다.
 * 위키미디어가 아니거나 후보가 하나뿐이면 빈 문자열(= src의 썸네일 하나만 요청). */
export function thumbnailSrcSet(url: string, width: number, originalWidth?: number | null, maxWidth?: number | null): string {
  if (!WIKIMEDIA.test(url)) return "";
  const start = WIKIMEDIA_THUMB_WIDTHS.indexOf(snapThumbWidth(width) as typeof WIKIMEDIA_THUMB_WIDTHS[number]);
  const candidates: string[] = [];
  let previous: string | null = null;
  for (const candidateWidth of WIKIMEDIA_THUMB_WIDTHS.slice(start, start + SRCSET_CANDIDATES)) {
    if (originalWidth && candidateWidth >= originalWidth) break;
    if (maxWidth && candidateWidth > maxWidth) break;
    const candidate = thumbnailUrl(url, candidateWidth, originalWidth);
    if (candidate === previous) break;
    candidates.push(`${candidate} ${candidateWidth}w`);
    previous = candidate;
  }
  return candidates.length > 1 ? candidates.join(", ") : "";
}

/** 칸이 작으면(목록 카드·갤러리 썸네일) 썸네일 폭, 아니면 undefined(원래 URL). thumbWidth={0}은 항상 원래 URL. */
export function thumbWidthFor(style?: ViewStyle, explicit?: number): number | undefined {
  if (explicit !== undefined) return explicit || undefined;
  const width = style?.width;
  return typeof width === "number" && width <= SMALL_FRAME_PX ? THUMB_WIDTH : undefined;
}

/** 출처 링크 하나. 웹은 실제 주소를 붙인 <a>로 그려 브라우저가 연다: 주소 없는 role="link"는 react-native-web이 Enter를 브라우저에 맡기는데
 * 브라우저도 클릭을 만들지 않아 키보드로 열리지 않았다. onPress를 함께 두면 두 번 열리므로 둘 중 하나만 쓴다. 새 탭·noopener는 웹의 Linking.openURL과 같다. */
function CreditLink({ title, url, open }: { title: string; url: string; open: (url: string) => void }) {
  const action = Platform.OS === "web" ? { href: url, hrefAttrs: { target: "_blank", rel: "noopener" } } : { onPress: () => open(url) };
  return <Pressable accessibilityRole="link" style={{ minHeight: 44, justifyContent: "center" }} {...action}><Text style={styles.link}>{title}</Text></Pressable>;
}

export function PhotoCredit({ photo, compact = false }: { photo: Photo; compact?: boolean }) {
  const [error, setError] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const open = (url: string) => { setError(false); Linking.openURL(url).catch(() => setError(true)); };
  return <View testID="photo-credit" style={{ gap: 3 }}>
    <Text style={styles.creditText}>{photo.attribution} {photo.license ? `· ${photo.license}` : ""}</Text>
    {(!compact || expanded) && /creativecommons\.org\/licenses\/by-sa\//i.test(photo.license_url ?? "") ? <Text style={styles.creditText}>크롭·스케치가 적용된 사진 표시에도 같은 CC BY-SA 이용 조건이 적용됩니다.</Text> : null}
    <View style={{ flexDirection: "row", gap: 14, flexWrap: "wrap" }}>
      {photo.source_url ? <CreditLink title="사진 출처" url={photo.source_url} open={open} /> : null}
      {photo.license_url ? <CreditLink title="사진 이용 조건" url={photo.license_url} open={open} /> : null}
      {photo.original_url && (!compact || expanded) ? <CreditLink title="원본 사진" url={photo.original_url} open={open} /> : null}
      {compact ? <Pressable accessibilityRole="button" aria-expanded={expanded} accessibilityState={{ expanded }} style={{ minHeight: 44, justifyContent: 'center' }} onPress={() => setExpanded(!expanded)}><Text style={styles.link}>{expanded ? '사진 안내 접기 −' : '사진 안내 ＋'}</Text></Pressable> : null}
    </View>
    {error ? <Text style={styles.creditText}>링크를 열지 못했어요. 다시 시도해 주세요.</Text> : null}
  </View>;
}

export function PlacePhoto({ photo, style, label = "장소 사진", credit = false, fit, placeholder = "사진 준비 중", thumbWidth, maxThumbWidth, sizes, naturalRatio = false, fetchPriority }: {
  photo?: Photo | null; style?: ViewStyle; label?: string; credit?: boolean; fit?: "contain" | "cover"; placeholder?: string;
  /** 요청할 썸네일 폭. 생략하면 칸 폭으로 정한다(SMALL_FRAME_PX 이하 → THUMB_WIDTH). 허용 폭이 아니면 thumbnailUrl이 올림한다. */
  thumbWidth?: number;
  /** srcset 후보의 최대 폭. 카드·타일처럼 DPR 2~3에서도 더 큰 썸네일을 받지 않을 칸에 쓴다(thumbWidth와 같게 주면 srcset 없이 src 하나만).
   * 2026-12-16 요청자 결정 (나): 휴대폰 카드 사진은 500px 고정. */
  maxThumbWidth?: number;
  /** 웹 <img>의 sizes(칸의 CSS 폭). 생략하면 칸 폭이 숫자일 때 그 px, 아니면 100vw. srcset이 붙을 때만 쓴다. */
  sizes?: string;
  /** Public web detail: intrinsic image height, with no square frame or crop. Other callers keep their frame. */
  naturalRatio?: boolean;
  /** 웹 <img>의 fetchpriority(대표 사진 "high", 갤러리 썸네일 "low"). 생략하면 속성을 붙이지 않고, 네이티브는 무시한다. React 19는 camelCase prop만 DOM 속성으로 옮긴다. */
  fetchPriority?: "high" | "low" | "auto";
}) {
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const [fullSizeFor, setFullSizeFor] = useState<string | null>(null);    // 썸네일을 못 받은 사진은 원래 URL로 한 번 더
  const width = thumbWidthFor(style, thumbWidth);
  // An existing CC BY-ND provider thumbnail keeps the whole image. KOGL 3 and
  // unverified licenses always request the original and skip custom thumbnails.
  const originalOnly = photo && !photoAllowsModifications(photo) && !photo.license_url?.startsWith("https://creativecommons.org/licenses/by-nd/");
  const uri = originalOnly ? (photo.original_url || photo.url) : photo ? (width && fullSizeFor !== photo.url ? thumbnailUrl(photo.url, width, photo.width) : photo.url) : null;
  // 웹 썸네일에만 srcset(DPR 2~3). 가공 금지 사진, 원본으로 떨어진 뒤(fullSizeFor), 그리고 칸 폭이 숫자이고 썸네일이 이미 그 3배 이상인
  // 작은 칸(갤러리 72px × 330)은 더 큰 후보가 필요 없어 붙이지 않는다. maxThumbWidth(카드·타일 500)를 넘는 후보는 넣지 않는다.
  const frameWidth = typeof style?.width === "number" ? style.width : undefined;
  const srcSet = Platform.OS === "web" && photo && !originalOnly && width && fullSizeFor !== photo.url && !(frameWidth && width >= frameWidth * 3)
    ? thumbnailSrcSet(photo.url, width, photo.width, maxThumbWidth) : "";
  const keepSourceCredit = photo?.url.startsWith("https://tong.visitkorea.or.kr/");
  const resizeMode = photo && (keepSourceCredit || !photoAllowsModifications(photo)) ? "contain" : fit ?? (photo?.keep_aspect_ratio ? "contain" : "cover");
  const onError = () => {
    if (!photo) return;
    if (!originalOnly && uri !== photo.url) setFullSizeFor(photo.url); else setFailedUrl(photo.url);
  };
  const frame = <View style={[styles.frame, style, !photoAllowsModifications(photo) && { borderRadius: 0 }]}>
    {photo && uri && failedUrl !== photo.url
      ? Platform.OS === "web"
        // 웹은 <img> 하나만: RN Web Image는 같은 URL을 미리 읽기·숨은 <img>·배경으로 겹쳐 요청한다. 화면 밖 카드는 lazy.
        ? <img data-testid="place-photo-image" src={uri} alt={label} loading={naturalRatio ? 'eager' : 'lazy'} decoding="async" onError={onError}
            fetchPriority={fetchPriority} srcSet={srcSet || undefined} sizes={srcSet ? sizes ?? (frameWidth ? `${frameWidth}px` : "100vw") : undefined}
            width={naturalRatio ? photo.width ?? undefined : undefined} height={naturalRatio ? photo.height ?? undefined : undefined}
            style={naturalRatio ? { display: 'block', width: '100%', height: 'auto', objectFit: 'contain' } : { position: "absolute", top: 0, left: 0, width: "100%", height: "100%", objectFit: resizeMode }} />
        : <Image testID="place-photo-image" source={{ uri }} accessibilityLabel={label} style={StyleSheet.absoluteFill} resizeMode={resizeMode} onError={onError} />
      : <View style={styles.empty}>
          {!photo ? <CameraOutline /> : null}
          <Text style={styles.placeholder}>{photo ? "사진을 불러올 수 없어요" : placeholder}</Text>
        </View>}
  </View>;
  // 출처는 사진 위에 겹치지 않고(어떤 라이선스든 안전) 사진 아래 일반 흐름에 12px로 둔다.
  const showCredit = photo && credit && failedUrl !== photo.url && photoAllowsModifications(photo);
  if (!showCredit) return frame;
  return <View style={styles.withCredit}>
    {frame}
    <Text style={styles.credit}>{photo.attribution} {photo.license ? `· ${photo.license}` : ""}</Text>
  </View>;
}

/** 사진 없는 자리의 카메라 선 아이콘(28px). 장식이라 aria-hidden 으로 읽어주지 않는다.
 * accessible={false}는 웹에서 <svg>의 DOM 속성으로 흘러가 React 경고(개발 모드 토스트)를 내므로 쓰지 않는다. */
function CameraOutline() {
  return <Svg width={28} height={28} viewBox="0 0 24 24" aria-hidden fill="none" stroke={colors.lineStrong} strokeWidth={1.6} strokeLinecap="round" strokeLinejoin="round">
    <Rect x={3} y={7} width={18} height={13} rx={2} />
    <Circle cx={12} cy={13.5} r={3.5} />
    <Path d="M8 7l1.5-2.5h5L16 7" />
  </Svg>;
}

// 글자 크기 12(출처)·13(보조)은 a11y-dev가 theme.ts에 넣는 typeScale.credit·caption과 같은 값. PR1을 합칠 때 그 상수로 교체 예정.
const styles = StyleSheet.create({
  frame: { backgroundColor: colors.divider, overflow: "hidden", justifyContent: "center", alignItems: "center" },
  empty: { flex: 1, alignItems: "center", justifyContent: "center", gap: 6 },
  placeholder: { textAlign: "center", color: colors.muted, fontFamily: fonts.body, fontSize: 13, lineHeight: 18 },
  withCredit: { gap: 6 },
  credit: { fontFamily: fonts.body, fontSize: 12, lineHeight: 18, color: colors.muted },
  creditText: { fontFamily: fonts.body, fontSize: 12, lineHeight: 18, color: colors.muted },
  link: { fontFamily: fonts.body, fontSize: 12, lineHeight: 18, color: colors.accentInk, textDecorationLine: "underline" },
});
