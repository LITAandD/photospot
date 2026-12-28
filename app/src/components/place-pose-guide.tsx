import type { PlaceDetail } from "@photospot/client";
import { photoAllowsModifications } from "@photospot/client";
import React, { useEffect, useRef, useState } from "react";
import { Image, Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { Button, SectionRow } from '@/components/ui';
import { SECTION_BODY, SectionCard } from '@/components/section-card';
import { thumbnailSrcSet, thumbnailUrl } from '@/components/place-photo';
import Svg, { G, Path } from "react-native-svg";
import { colors, fonts, radius } from "@/theme";
import { containedImage, localPressPoint, measuredPerson, photoPoint, poseLayout, validPersonReference,
  MIN_POSE_SCALE, MAX_POSE_SCALE, type PersonReference } from "@/pose-layout";
import { POSES, POSE_GROUPS, type Pose } from '@/poses';

type Photo = PlaceDetail["photos"][number];
const POSITIONS = [{ x: 1 / 3, label: "왼쪽" }, { x: 0.5, label: "중앙" }, { x: 2 / 3, label: "오른쪽" }];

/** A separate vector guide: the source photo and its attribution stay intact. */
function ChalkPerson({ pose, mirrored = false }: { pose: Pose; mirrored?: boolean }) {
  return <Svg width="100%" height="100%" viewBox="0 0 100 176" aria-hidden>
    <G fill="none" strokeLinecap="round" strokeLinejoin="round" transform={mirrored ? 'translate(100 0) scale(-1 1)' : undefined}>
      {pose.paths.map((d, i) => <G key={i}>
        <Path d={d} stroke="#18201F" strokeWidth={6} opacity={0.45} />
        <Path d={d} stroke="#FFFFFF" strokeWidth={3.1} opacity={0.94} />
        <Path d={d} stroke="#FFFFFF" strokeWidth={1.2} opacity={0.65} strokeDasharray="2 3 5 2" transform="translate(0.9 -0.65)" />
      </G>)}
    </G>
  </Svg>;
}

/**
 * 대표 사진(4:3, 원래 비율 contain)과 '스케치로 보는 촬영 팁' 접힘 행 (2026-12-11 A안).
 * 사진 위에는 아무것도 겹치지 않고, 스케치는 행을 펼쳤을 때만 사진에 올린다. between 은 사진과 행 사이(출처·장소 이름)에 끼운다.
 * 웹에서는 대표 사진을 <img fetchpriority="high">로 직접 그린다(2026-12-16 B안): RN Web Image는 DOM 속성을 넘기지 못해
 * 갤러리 썸네일과 같은 우선순위로 내려받아 LCP가 늦어졌다. onPhotoSettled 는 사진이 로드·실패했거나 사진이 없을 때 한 번 불러,
 * 부모가 썸네일 줄을 그때부터 내려받게 한다.
 * 2026-12-17 E안: 웹 <img>는 칸(모바일 390px·데스크톱 최대 587px)에 맞춰 500px 위키미디어 썸네일 + srcset(500w·960w)을 받는다.
 * 가공 금지 사진(공공누리 3유형 등)은 photo.url 하나(srcset 없음). 썸네일이 실패하면 PlacePhoto처럼 한 번 photo.url로 다시 시도한다.
 * 2026-12-27: 로드·실패는 사진 URL로 기억한다. 목록 카드에서 이미 받은 사진은 브라우저가 마운트 직후(아래 초기화 이펙트보다 먼저) load 를 보내는데,
 * 전에는 이펙트가 그 뒤에 '아직 안 받음'으로 되돌려 사진이 다 뜬 뒤에도 "사진을 불러오는 중…"이 남고 촬영 팁 행이 나오지 않았다.
 */
export function PlacePoseGuide({ photo, name, between, onPhotoSettled }: { photo?: Photo; name?: string; between?: React.ReactNode; onPhotoSettled?: () => void }) {
  const [poseIndex, setPoseIndex] = useState(0);
  const [mirrored, setMirrored] = useState(false);
  const [position, setPosition] = useState(1);
  const [visible, setVisible] = useState(false);
  const [loadedUrl, setLoadedUrl] = useState<string | null>(null);        // 로드가 끝난 사진의 URL. 사진이 바뀌면 저절로 '아직'이 된다
  const [failedUrl, setFailedUrl] = useState<string | null>(null);
  const [fullSizeFor, setFullSizeFor] = useState<string | null>(null);    // 썸네일을 못 받은 사진은 원래 URL로 한 번 더 (웹)
  const [frame, setFrame] = useState({ width: 0, height: 0 });
  const [size, setSize] = useState({ width: photo?.width ?? 0, height: photo?.height ?? 0 });
  const [multiplier, setMultiplier] = useState(1);
  const [manualReference, setManualReference] = useState<PersonReference | null>(null);
  const [measuring, setMeasuring] = useState(false);
  const [head, setHead] = useState<{ x: number; y: number } | null>(null);
  const [measurementError, setMeasurementError] = useState(false);
  const [headPercent, setHeadPercent] = useState('66');
  const [footPercent, setFootPercent] = useState('90');
  const fitToggle = useRef<React.ComponentRef<typeof Pressable>>(null);
  const settled = useRef(onPhotoSettled);
  settled.current = onPhotoSettled;
  const loaded = !!photo && loadedUrl === photo.url;
  const failed = !!photo && failedUrl === photo.url;
  const allowGuide = photoAllowsModifications(photo);
  // 웹 <img>의 src·srcset (2026-12-17 E안). 가공 금지 사진과 원본으로 떨어진 뒤(fullSizeFor)는 photo.url 하나. 네이티브 Image는 photo.url 그대로.
  const useThumb = !!photo && allowGuide && fullSizeFor !== photo.url;
  const webSrc = photo ? (useThumb ? thumbnailUrl(photo.url, 500, photo.width) : photo.url) : undefined;
  const webSrcSet = photo && useThumb ? thumbnailSrcSet(photo.url, 500, photo.width) || undefined : undefined;
  const onLoad = () => { if (photo) setLoadedUrl(photo.url); settled.current?.(); };
  const onError = () => {
    // 썸네일(또는 srcset 후보)을 못 받았으면 원래 URL로 한 번 더 시도하고(아직 settled 아님), 그래도 실패하면 실패 처리
    if (Platform.OS === "web" && photo && webSrc !== photo.url) { setFullSizeFor(photo.url); return; }
    if (photo) setFailedUrl(photo.url); settled.current?.();
  };
  // 사진이 없으면 기다릴 것이 없으니 바로 알린다 (URL이 바뀌어 다시 로드하면 onLoad/onError가 다시 부른다)
  useEffect(() => { if (!photo) settled.current?.(); }, [photo?.url]);
  useEffect(() => {
    let active = true;
    // 로드·실패·원본 재시도는 URL로 기억한다. 지금 사진의 기록은 그대로 두고(이 이펙트보다 먼저 온 load·error 를 덮어쓰지 않게)
    // 다른 사진의 실패 기록만 지워, 그 사진으로 돌아오면 전처럼 썸네일부터 다시 받는다
    setFailedUrl(url => (url === photo?.url ? url : null)); setFullSizeFor(url => (url === photo?.url ? url : null));
    setSize({ width: photo?.width ?? 0, height: photo?.height ?? 0 });
    setMultiplier(1); setManualReference(null); setMeasuring(false); setHead(null);
    setMeasurementError(false);
    if (photo && !(photo.width && photo.height)) Image.getSize(photo.url,
      (width, height) => { if (active) setSize({ width, height }); }, () => {});
    return () => { active = false; };
  }, [photo?.url, photo?.width, photo?.height]);

  // Keep the sketch inside the actual image, excluding contain-mode letterboxing.
  const image = containedImage(frame, size);
  const ready = loaded && !failed && image.width > 0;
  const pose = POSES[poseIndex];
  const reference = manualReference ?? (validPersonReference(photo?.pose_reference) ? photo.pose_reference : null);
  const guide = poseLayout(image, reference, multiplier, POSITIONS[position].x, pose.foot, pose.headY);
  const resetSize = () => {
    setMultiplier(1); setManualReference(null); setMeasuring(false); setHead(null); setMeasurementError(false);
  };
  const measure = (x: number, y: number) => {
    const point = photoPoint(image, x, y);
    if (!point) return;
    if (!head) { setHead(point); return; }
    const measured = measuredPerson(head.y, point.y);
    if (!measured) { setMeasurementError(true); return; }
    setManualReference(measured); setMultiplier(1); setMeasuring(false); setHead(null); setMeasurementError(false);
  };
  // 입력한 %를 적용한다 (적용 버튼·입력칸의 Enter 공용). 입력칸과 버튼이 사라지므로 키보드 초점은 남아 있는 '인물에 맞추기' 토글로 옮긴다 (F078).
  // 결과 문구는 aria-live 상태줄이 읽어 준다
  const applyMeasured = () => {
    const measured = headPercent.trim() && footPercent.trim() ? measuredPerson(Number(headPercent) / 100, Number(footPercent) / 100) : null;
    if (!measured) { setMeasurementError(true); return; }
    setManualReference(measured); setMultiplier(1); setMeasuring(false); setHead(null); setMeasurementError(false);
    (fitToggle.current as unknown as { focus?: () => void } | null)?.focus?.();
  };

  return <View testID="place-pose-guide" style={s.root}>
    <View testID="pose-photo-frame" style={s.photoFrame} onLayout={(e) => setFrame(e.nativeEvent.layout)}>
      {photo && !failed
        ? Platform.OS === "web"
          ? <img data-testid="pose-place-photo" src={webSrc} srcSet={webSrcSet} sizes={webSrcSet ? "(max-width: 680px) 100vw, 587px" : undefined}
              alt={`${name ?? "장소"} 대표 사진`} fetchPriority="high" loading="eager" decoding="async"
              onLoad={onLoad} onError={onError} style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "100%", objectFit: "contain" }} />
          : <Image testID="pose-place-photo" source={{ uri: photo.url }} accessibilityLabel={`${name ?? "장소"} 대표 사진`}
              style={StyleSheet.absoluteFill} resizeMode="contain" onLoad={onLoad} onError={onError} />
        : <View style={{ alignItems: "center", gap: 4 }}>{!photo ? <Text accessible={false} aria-hidden>📷</Text> : null}<Text style={s.placeholder}>{photo ? "사진을 불러올 수 없어요" : "사진 준비 중"}</Text></View>}
      {ready && allowGuide && visible && !measuring ? <View testID="chalk-pose" pointerEvents="none" accessible accessibilityRole="image"
        accessibilityLabel={`촬영 포즈 예시: 사진 ${POSITIONS[position].label}, ${pose.description}${mirrored ? ', 좌우 반전' : ''}`}
        style={{ position: "absolute", width: guide.width, height: guide.height, left: guide.left, top: guide.top }}>
        <ChalkPerson pose={pose} mirrored={mirrored} />
      </View> : null}
      {ready && allowGuide && visible && measuring ? <Pressable testID="pose-measure-surface" style={StyleSheet.absoluteFill}
        accessible={false} focusable={false}
        accessibilityLabel={head ? "같은 사람의 발끝을 눌러 주세요" : "기준으로 삼을 사람의 머리 끝을 눌러 주세요"}
        onPress={(e) => {
          const target = e.currentTarget as unknown as { getBoundingClientRect?: () => { left: number; top: number } };
          const point = localPressPoint(e.nativeEvent, target?.getBoundingClientRect?.());
          if (point) measure(point.x, point.y);
        }}>
        {head ? <View pointerEvents="none" style={[s.measurePoint, { left: image.left + image.width * head.x - 6,
          top: image.top + image.height * head.y - 6 }]} /> : null}
      </Pressable> : null}
    </View>
    {between}
    {ready && !allowGuide ? <Text testID="photo-original-notice" style={s.empty}>작가의 이용 조건에 따라 자르거나 스케치를 겹치지 않은 사진입니다.</Text> : ready ? <View style={s.sectionWrap}><SectionCard>
      <SectionRow title="스케치로 보는 촬영 팁" detail={`포즈 ${POSES.length}가지`} expanded={visible} headingLevel={2} testID="pose-tips"
        onPress={() => { setVisible(!visible); setMeasuring(false); setHead(null); }} />
      {visible ? <View style={s.controls}>
        <View style={s.poseGroups}>
          {POSE_GROUPS.map(group => <Pressable key={group.id} accessibilityRole="button" accessibilityLabel={`${group.label} 포즈 모음`}
            aria-pressed={pose.group === group.id} accessibilityState={{ selected: pose.group === group.id }}
            onPress={() => { if (pose.group !== group.id) setPoseIndex(POSES.findIndex(option => option.group === group.id)); }}
            style={[s.chip, s.groupChip, pose.group === group.id && s.selected]}>
            <Text style={[s.chipText, pose.group === group.id && s.selectedText]}>{group.label}</Text>
          </Pressable>)}
        </View>
        <View style={s.poseOptions}>
          {POSES.map((option, i) => option.group === pose.group ? <Pressable key={option.id}
            accessibilityRole="button" accessibilityLabel={`${option.label} 포즈`} accessibilityHint={option.description}
            aria-pressed={poseIndex === i} accessibilityState={{ selected: poseIndex === i }} onPress={() => setPoseIndex(i)}
            style={[s.poseCard, poseIndex === i && s.poseCardSelected]}>
            <View accessible={false} pointerEvents="none" style={s.posePreview}><ChalkPerson pose={option} mirrored={mirrored} /></View>
            <Text style={[s.poseLabel, poseIndex === i && s.poseLabelSelected]}>{option.label}</Text>
          </Pressable> : null)}
        </View>
        <View style={s.controlHeader}>
          <Text accessibilityLiveRegion="polite" style={s.scaleHint}>{pose.label} · {POSES.length}가지 포즈</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="스케치 좌우 반전" aria-pressed={mirrored} accessibilityState={{ selected: mirrored }}
            onPress={() => setMirrored(value => !value)} style={s.toggle}>
            <Text style={s.toggleText}>{mirrored ? '좌우 반전 켜짐' : '좌우 반전'}</Text>
          </Pressable>
        </View>
        <View style={s.row}><Text style={s.rowLabel}>위치</Text>
          {POSITIONS.map((option, i) => <Pressable key={option.label} accessibilityRole="button" accessibilityLabel={`스케치 ${option.label} 배치`}
            aria-pressed={position === i} accessibilityState={{ selected: position === i }} onPress={() => setPosition(i)} style={[s.chip, position === i && s.selected]}>
            <Text style={[s.chipText, position === i && s.selectedText]}>{option.label}</Text>
          </Pressable>)}
        </View>
        <View style={s.row}><Text style={s.rowLabel}>크기</Text>
          <Pressable accessibilityRole="button" accessibilityLabel="포즈 스케치 작게" disabled={multiplier <= MIN_POSE_SCALE || measuring}
            onPress={() => setMultiplier(v => Math.max(MIN_POSE_SCALE, v / 1.2))} style={s.chip}><Text style={s.chipText}>− 작게</Text></Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel="포즈 스케치 크기 초기화" onPress={resetSize} style={s.chip}><Text style={s.chipText}>초기화</Text></Pressable>
          <Pressable accessibilityRole="button" accessibilityLabel="포즈 스케치 크게" disabled={multiplier >= MAX_POSE_SCALE || measuring}
            onPress={() => setMultiplier(v => Math.min(MAX_POSE_SCALE, v * 1.2))} style={s.chip}><Text style={s.chipText}>+ 크게</Text></Pressable>
        </View>
        <View style={s.controlHeader}>
          <Text testID="pose-scale-status" accessibilityLiveRegion="polite" style={s.scaleHint}>
            {measuring ? (measurementError ? "머리·발끝은 0~100%로, 발끝이 머리보다 최소 1.5% 아래인지 확인해 주세요." : head ? "같은 사람의 발끝을 눌러 주세요." : "사진 속 머리·발끝을 누르거나 아래 수치를 입력해 주세요.")
              : `${manualReference ? "선택한 인물 기준" : reference ? "사진 속 인물 기준" : "기본 크기"} · 사진 높이의 ${Math.round(guide.bodyHeight / image.height * 100)}%`}
          </Text>
          <Pressable ref={fitToggle} accessibilityRole="button" accessibilityLabel={measuring ? "인물 크기 맞추기 취소" : "사진 속 사람 크기에 맞추기"}
            aria-expanded={measuring} accessibilityState={{ expanded: measuring }}
            onPress={() => {
              setMeasuring(!measuring); setHead(null); setMeasurementError(false);
              setHeadPercent(String(Math.round(((reference?.foot_y ?? 0.9) - (reference?.height_ratio ?? 0.24)) * 1000) / 10));
              setFootPercent(String(Math.round((reference?.foot_y ?? 0.9) * 1000) / 10));
            }} style={s.toggle}>
            <Text style={s.toggleText}>{measuring ? "맞추기 취소" : "인물에 맞추기"}</Text>
          </Pressable>
        </View>
        {measuring ? <View style={{ gap: 10 }}>
          <Text style={s.scaleHint}>사진 위쪽을 0%, 아래쪽을 100%로 보아 머리와 발끝의 높이를 입력해요. 키보드로도 맞출 수 있어요.</Text>
          <TextInput accessibilityLabel="인물 머리 위치 (%)" keyboardType="decimal-pad" returnKeyType="done" value={headPercent} onChangeText={setHeadPercent}
            onSubmitEditing={applyMeasured} blurOnSubmit={false} style={s.measureInput} />
          <TextInput accessibilityLabel="인물 발끝 위치 (%)" keyboardType="decimal-pad" returnKeyType="done" value={footPercent} onChangeText={setFootPercent}
            onSubmitEditing={applyMeasured} blurOnSubmit={false} style={s.measureInput} />
          <Button title="입력한 인물 크기 적용" onPress={applyMeasured} />
        </View> : null}
      </View> : null}
    </SectionCard></View> : <Text style={s.empty}>{failed ? "사진을 불러오면 포즈 가이드를 볼 수 있어요." : photo ? "사진을 불러오는 중…" : "사진이 등록되면 스케치 촬영 팁을 볼 수 있어요."}</Text>}
  </View>;
}

const s = StyleSheet.create({
  root: { gap: 12 },
  photoFrame: { width: "100%", aspectRatio: 4 / 3, maxHeight: 440, backgroundColor: colors.divider, overflow: "hidden" },
  placeholder: { margin: "auto", color: colors.muted, fontFamily: fonts.body, fontSize: 13 },
  sectionWrap: { paddingHorizontal: 22 },
  controls: { ...SECTION_BODY, gap: 10 },
  controlHeader: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", justifyContent: "space-between", gap: 8 },
  toggle: { minHeight: 44, minWidth: 44, justifyContent: "center" },
  toggleText: { fontFamily: fonts.body, fontSize: 13, color: colors.accentInk, textDecorationLine: "underline" },
  row: { flexDirection: "row", alignItems: "center", gap: 6, flexWrap: "wrap" },
  rowLabel: { fontFamily: fonts.body, fontSize: 12, color: colors.muted, width: 30 },
  poseGroups: { flexDirection: 'row', gap: 6 },
  groupChip: { flex: 1 },
  poseOptions: { flexDirection: 'row', flexWrap: 'wrap', gap: 6 },
  poseCard: { flex: 1, minWidth: 64, minHeight: 108, padding: 4, gap: 4, borderRadius: radius.card,
    borderWidth: 2, borderColor: colors.lineStrong, backgroundColor: colors.ink, alignItems: 'center', justifyContent: 'center' },
  poseCardSelected: { borderColor: colors.accent, backgroundColor: colors.accentInk },
  posePreview: { width: 40, height: 70 },
  poseLabel: { color: '#FFFFFF', fontFamily: fonts.body, fontSize: 12, textAlign: 'center' },
  poseLabelSelected: { fontFamily: fonts.semibold, textDecorationLine: 'underline' },
  chip: { minHeight: 44, minWidth: 44, paddingHorizontal: 12, borderRadius: 999, borderWidth: 1, borderColor: colors.lineStrong, alignItems: "center", justifyContent: "center" },
  selected: { backgroundColor: colors.accentSoft, borderColor: colors.accentBorder },
  chipText: { fontFamily: fonts.body, fontSize: 13, color: colors.muted },
  selectedText: { color: colors.accentInk, fontFamily: fonts.semibold },
  scaleHint: { color: colors.muted, fontFamily: fonts.body, fontSize: 12 },
  measurePoint: { position: "absolute", width: 12, height: 12, borderRadius: 6, borderWidth: 2, borderColor: "#FFFFFF", backgroundColor: colors.accent },
  measureInput: { minHeight: 44, padding: 10, borderWidth: 1, borderColor: colors.lineStrong, borderRadius: radius.control, color: colors.ink, fontFamily: fonts.body },
  empty: { paddingHorizontal: 22, paddingVertical: 4, fontFamily: fonts.body, fontSize: 13, color: colors.muted },
});
