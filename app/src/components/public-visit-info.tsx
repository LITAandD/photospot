import React from 'react';
import { Pressable, Text, View } from 'react-native';
import type { PublicPlace } from '@/public-browse';
import { admissionLead, admissionRest, closedDays, openingText, visitHours } from '@/public-visit';
import { colors, fonts } from '@/theme';
import { Body, Card, Muted } from './ui';

type OpenSource = (url: string) => void;

/** 줄 이름(회색 13px)과 값(본문 15px). 값이 없는 줄은 '확인 필요' */
function Row({ label, testID, children }: { label: string; testID: string; children?: React.ReactNode }) {
  return <View testID={testID} style={{ flexDirection: 'row', alignItems: 'baseline', gap: 12 }}>
    <View style={{ width: 58, flexShrink: 0 }}><Muted size={13}>{label}</Muted></View>
    <View style={{ flex: 1, minWidth: 0 }}>{children ?? <Muted size={15}>확인 필요</Muted>}</View>
  </View>;
}

/** '출처 · 확인일 ↗'. 글자는 사진 출처와 같은 12px, 누르는 높이는 44px */
function SourceLink({ label, checkedAt, verb = '확인', url, openSource }: { label: string; checkedAt: string; verb?: string; url: string; openSource: OpenSource }) {
  return <Pressable accessibilityRole="link" onPress={() => openSource(url)} style={{ minHeight: 44, justifyContent: 'center' }}>
    <Text style={{ fontFamily: fonts.body, fontSize: 12, lineHeight: 19, color: colors.muted, textDecorationLine: 'underline' }}>{label} · {checkedAt} {verb} ↗</Text>
  </Pressable>;
}

/** 촬영일 기준 방문 정보 (2026-12-27 요청자 결정): 이용시간 · 쉬는 날 · 요금 세 줄과 늘 보이는 출처 · 확인일. 저장소에 확인된 값만 보여 준다 */
export function PublicVisitInfo({ place, date, openSource }: { place: PublicPlace; date: string; openSource: OpenSource }) {
  const { hours } = place, view = visitHours(hours), opening = openingText(hours), closed = closedDays(hours);
  const fees = place.facts.filter(fact => fact.kind === 'admission');
  const sources = [...(opening && hours ? [{ label: hours.source_label, checkedAt: hours.checked_at, verb: hours.provider === 'openstreetmap' ? '수집' : '확인', url: hours.source_url }] : []),
    ...fees.map(fact => ({ label: fact.source_label, checkedAt: fact.checked_at, verb: '확인', url: fact.source_url }))]
    .filter((source, index, all) => all.findIndex(other => other.url === source.url && other.label === source.label) === index);
  return <Card testID="public-visit-info" style={{ padding: 14, gap: 4, borderRadius: 18, backgroundColor: colors.accentSoft }}>
    <Body size={16} headingLevel={2}>촬영일 기준 방문 정보</Body>
    <Text style={{ color: colors.accentInk, fontFamily: fonts.medium, fontSize: 14 }}>선택한 날짜 · {date}</Text>
    {opening || fees.length ? <>
      <View style={{ gap: 6, marginTop: 6 }}>
        <Row label="이용시간" testID="visit-hours">{opening ? <View style={{ flexDirection: 'row', flexWrap: 'wrap', alignItems: 'baseline', columnGap: 8 }}>
          {view.status === 'closed' ? <Text style={{ fontFamily: fonts.semibold, fontSize: 15, lineHeight: 23, color: colors.terracotta }}>{opening}</Text>
            : view.status === 'unknown' ? <Muted size={15}>{opening}</Muted> : <Body>{opening}</Body>}
          {view.cutoff ? <Body size={13}>입장 마감 {view.cutoff}</Body> : null}
        </View> : undefined}</Row>
        <Row label="쉬는 날" testID="visit-closed-days">{closed ? <>
          <Body>{closed.lead}</Body>
          {closed.rest.map((text, index) => <Muted key={index} size={12}>{text}</Muted>)}
        </> : undefined}</Row>
        <Row label="요금" testID="visit-fee">{fees.length ? fees.map((fact, index) => <View key={index}>
          <Body>{fees.length > 1 ? `${fact.label} · ` : ''}{admissionLead(fact.value)}</Body>
          {admissionRest(fact.value) ? <Muted size={12}>{admissionRest(fact.value)}</Muted> : null}
        </View>) : undefined}</Row>
      </View>
      <View style={{ borderTopWidth: 1, borderTopColor: colors.line, marginTop: 8, paddingTop: 8 }}>
        <Muted size={12}>등록된 안내예요. 임시 휴관이나 요금 변경이 있을 수 있어요.</Muted>
        <View style={{ flexDirection: 'row', flexWrap: 'wrap', columnGap: 14 }}>
          {sources.map((source, index) => <SourceLink key={index} {...source} openSource={openSource} />)}
        </View>
      </View>
    </> : <View testID="visit-empty" style={{ gap: 2, marginTop: 6 }}>
      <Body>이용시간·쉬는 날·요금은 아직 확인된 정보가 없어요.</Body>
      <Muted size={13}>방문 전에 지도나 공식 안내를 확인해 주세요.</Muted>
    </View>}
  </Card>;
}

/** 장소 소개 카드. 출처에서 그대로 옮긴 글이라 문장 중간에서 끝나면 말줄임표를 붙인다 */
export function PlaceIntro({ intro, openSource }: { intro: NonNullable<PublicPlace['intro']>; openSource: OpenSource }) {
  return <Card testID="place-intro" style={{ gap: 6, borderRadius: 18 }}>
    <Body headingLevel={2} size={18}>장소 소개</Body>
    <Body>{/[.!?…。”"]$/.test(intro.excerpt) ? intro.excerpt : `${intro.excerpt}…`}</Body>
    <SourceLink label={intro.source_label} checkedAt={intro.checked_at} url={intro.source_url} openSource={openSource} />
  </Card>;
}
