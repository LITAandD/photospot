import { AnalyticsChoice } from "@/components/analytics-choice";
import React, { useState } from "react";
import { useRouter } from "expo-router";
import { Linking } from "react-native";
import { AddressLink } from "@/components/address-link";
import { Body, Button, Card, ErrorBox, Muted, Screen, Title } from "@/components/ui";
import { DEMO, today } from "@/api";
import { POLICY_LABELS, POLICY_URLS, SUPPORT_EMAIL } from "@/policy-links";
import { useDocumentTitle } from "@/hooks";

/** 설정된 정책 문서 링크와 문의 연락처. 웹 빌드는 같은 도메인의 /policies/*.html, 스토어 빌드는 .env의 절대 주소 */
function PolicyLinks({ open }: { open: (url: string) => void }) {
  const configured = (Object.keys(POLICY_URLS) as (keyof typeof POLICY_URLS)[]).filter((key) => POLICY_URLS[key]);
  return <>
    {configured.map((key) => <Button key={key} title={key === "deletion" ? POLICY_LABELS[key] : `${POLICY_LABELS[key]} 전문`} variant="outline" onPress={() => open(POLICY_URLS[key])} />)}
    {!configured.length ? <Muted size={12}>정책 문서 주소가 아직 설정되지 않았어요. 정식 배포 전 EXPO_PUBLIC_PRIVACY_URL·TERMS_URL·LOCATION_TERMS_URL·ACCOUNT_DELETION_URL을 설정해야 해요.</Muted> : null}
    {SUPPORT_EMAIL ? <AddressLink href={`mailto:${SUPPORT_EMAIL}`} onPress={() => open(`mailto:${SUPPORT_EMAIL}`)}><Muted size={13}>문의: {SUPPORT_EMAIL}</Muted></AddressLink> : null}
  </>;
}

/** 처리방침 1.1 개정 공지. 시행일(한국 날짜)이 되면 저절로 사라진다. 처리방침 13항: 시행 7일 전부터 서비스 화면과 처리방침 페이지에 공지 */
const REVISION_DATE = "2027-01-11";
function RevisionNotice({ open }: { open: (url: string) => void }) {
  if (today() >= REVISION_DATE) return null;
  const url = POLICY_URLS.privacy || "/policies/privacy.html";
  return <Card testID="privacy-revision">
    <Body>개인정보 처리방침 개정 안내</Body>
    <Muted>지점 운영자 제출 사진의 수집 항목·목적·보유 기간·위탁·국외 이전·파기·권리 행사 방법이 추가돼요.</Muted>
    <Muted>시행일: 2027년 1월 11일</Muted>
    <AddressLink href={url} onPress={() => open(url)}><Body size={14}>개인정보 처리방침 전문 보기 ↗</Body></AddressLink>
  </Card>;
}

export default function Privacy() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);
  const open = (url: string) => Linking.openURL(url).catch(() => setError("문서를 열지 못했어요. 네트워크 연결을 확인해 주세요"));
  useDocumentTitle(DEMO ? "웹 서비스 정보 처리 안내 · 포토스팟" : "개인정보 및 서비스 안내 · 포토스팟");
  if (DEMO) return <Screen style={{ paddingTop: 24 }}>
    <Title headingLevel={1}>웹 서비스 정보 처리 안내</Title>
    <RevisionNotice open={open} />
    <Card><Body>오늘의 한 컷 · 선택 통계</Body><Muted>방문일·동행·사진 목적·시간은 안내 조회에만 서버로 보내고 저장하지 않아요. 오늘의 한 컷 화면 조회 결과·공유·길찾기·대체 컷 열기·촬영 완료 응답(컷 식별자)은 통계 공유와 이 기능의 통계 추가 허용을 모두 선택한 경우에만 집계해요. 기존 동의만으로 수집하지 않아요.</Muted></Card>
    <Card><Body>사진 좋아요</Body><Muted>좋아요는 다른 사용자와 함께 집계해 대표사진을 고르는 데 사용해요. 브라우저에 임의 식별 쿠키를 두고, 서버에는 식별값의 해시와 선택한 장소·사진·시각을 보관해요. 이 집계 데이터베이스는 Neon(싱가포르 리전)에 있어요. 프로필이나 생년월일은 함께 저장하지 않아요. 사진의 하트를 다시 누르면 취소할 수 있어요. 브라우저 쿠키를 지우면 이전 좋아요를 취소할 수 없으므로 먼저 취소해 주세요.</Muted></Card>
    <Card><Body>이 브라우저에 보관해요</Body><Muted>프로필·계산된 오행 비율·저장 목록·후기·앱 의견은 이 브라우저에만 보관해요. 다른 기기와 동기화되지 않으며, 설정의 ‘이 브라우저의 데이터 삭제’로 지울 수 있어요. 공용 기기에서는 체험 후 삭제해 주세요.</Muted></Card>
    <Card><Body>추천·사주 계산</Body><Muted>추천을 요청하면 선택한 프로필과 조회 위치·촬영일을 계산 서버로 보내요. 사주 계산에 동의하면 입력한 생년월일시를 보내요. 공개 웹 체험의 계산 서버는 Vercel Inc.(미국 회사)의 서울 리전에서 실행되며, 포토스팟은 계산 입력을 데이터베이스에 저장하지 않아요. 생년월일시와 사주 기둥은 브라우저에도 저장하지 않아요. 호스팅 제공자는 IP·접속 시각 등 운영 로그를 처리할 수 있어요.</Muted></Card>
    <Card><Body>화면 글꼴</Body><Muted>웹 화면의 글꼴은 Google LLC(미국)의 Google Fonts에서 불러와요. 이때 브라우저가 IP 주소·브라우저 정보를 Google에 보내며, 프로필·좌표·쿠키는 함께 보내지 않아요. 브라우저에서 글꼴 내려받기를 막으면 기본 글꼴로 표시돼요.</Muted></Card>
    <Card><Body>위치와 사진</Body><Muted>현위치는 자동으로 확인하지 않아요. 추천 화면에서 '내 주변에서 찾기'를 누르고 위치정보 이용에 동의한 뒤에만 브라우저 위치 권한을 요청하며, 동의 여부는 이 브라우저에 저장돼요. 동의하지 않아도 도시와 주요 장소를 직접 골라 이용할 수 있어요. 위치를 계속 추적하지 않으며, 좌표는 추천 계산에만 쓰고 저장하지 않아요. 장소 사진은 표시된 외부 출처에서 불러와요. 개인 프로필을 사진·지도 제공자에게 보내지 않으며, 사진 제출은 아래 별도 동의를 거친 경우에만 서버로 전송해요.</Muted></Card>
    <Card><Body>사용자 촬영 예시 · 선택</Body><Muted>직접 요청한 사진은 LIT A&amp;D가 검수하고 별도 예시 영역에 공개해요. 본인 얼굴은 별도 동의와 영역 지정 후 블러 처리하며 원본·메타데이터는 저장하지 않아요. 처리본과 닉네임 등 접수 정보는 Neon 싱가포르에 저장돼요. 대기 최대 30일·공개 최대 365일 후 만료하고 매일 정리해요. 철회하면 활성 사진은 즉시 삭제하며 최소 접수 기록은 30일 뒤 정리해요. 제공자 백업은 최대 30일 남을 수 있어요. 브라우저 데이터 삭제로 서버 사진은 지워지지 않으므로 접수 관리 코드로 철회하세요. 문의: info@litaandd.com.</Muted><Button title="사진 제출·개인정보 안내" variant="outline" onPress={() => void open(POLICY_URLS.visitor || "/policies/visitor-photos.html")} /></Card>
    <Card><Body>체험 범위</Body><Muted>실제 소셜 로그인·SNS 연결·결제·광고 송출·GPT 분석은 실행하지 않아요. 작성한 의견도 운영자에게 전송되지 않고 이 브라우저에만 남아요. 추천과 MBTI·사주 결과는 취향 탐색을 위한 참고이며 사진 결과를 보장하지 않아요.</Muted></Card>
    <PolicyLinks open={open} />
    {error ? <ErrorBox message={error} /> : null}
    <AnalyticsChoice />
    <Button title="돌아가기" onPress={() => router.canGoBack() ? router.back() : router.replace("/")} />
  </Screen>;
  return <Screen style={{ paddingTop: 24 }}>
    <Title headingLevel={1}>개인정보 및 서비스 안내</Title>
    <RevisionNotice open={open} />
    <Card><Body>선택한 프로필</Body><Muted>성별·출생연도·키·체형·퍼스널컬러·MBTI를 계정에 저장해요. 색과 빛, 공간의 형태·크기, 분위기를 맞추는 규칙 기반 추천이며 사진 결과를 보장하지 않아요. 출생연도는 현재 점수 계산에 사용하지 않아요.</Muted></Card>
    <Card><Body>사주 오행 · 선택</Body><Muted>동의하면 생년월일시로 오행을 계산해요. 서버는 원본과 사주 기둥을 저장하지 않고 오행 비율만 보관해요. MBTI·사주는 취향 탐색을 위한 참고 요소예요. 설정에서 오행을 삭제할 수 있어요.</Muted></Card>
    <Card><Body>위치 · 선택</Body><Muted>현위치는 자동으로 확인하지 않아요. 추천 화면에서 '내 주변에서 찾기'를 누르고 위치정보 이용약관에 동의한 뒤에만 기기 위치 권한을 요청해요. 좌표는 주변 장소 조회에만 사용하며 저장하지 않고, 위치를 계속 추적하지 않아요. 동의하지 않아도 도시와 주요 장소를 직접 골라 이용할 수 있어요.</Muted></Card>
    <Card><Body>사진 · 선택</Body><Muted>동의한 사진만 분석해요. 서버는 GPS·기기 메타데이터를 제거하고 촬영 시각은 보관해요. 업로드 원본은 다른 사용자에게 공개하지 않아요. 분석 설정에 따라 외부 AI 서비스로 이미지가 전송될 수 있으므로 얼굴·개인정보 없는 사진을 선택해 주세요. 설정에서 사진을 삭제하고 동의를 철회할 수 있어요.</Muted></Card>
    <Card><Body>의견과 GPT 분석 · 선택</Body><Muted>의견과 선택한 분석 동의를 보관해요. AI 분석에 동의한 의견만 개발자가 개인정보를 검토·제거한 뒤 OpenAI API로 전송해요. 계정·프로필·위치 정보는 함께 전송하지 않아요. API 응답 저장은 끄지만 제공자의 보안상 보관 정책은 별도로 적용돼요. 의견 화면에서 삭제·동의 철회가 가능해요.</Muted></Card>
    <Card><Body>후원·구독·광고</Body><Muted>후원과 구독은 Apple·Google 스토어 및 RevenueCat으로 처리하며 계정 식별자와 구매 내역을 사용해요. 결제 카드 정보는 포토스팟에 저장하지 않아요. 광고는 검색 지역·공간 종류에 따라 표시하고 개인 체형·사주·MBTI를 광고주에게 보내지 않아요. 광고 불러오기·클릭은 계정별 하루 단위로 집계해요.</Muted></Card>
    <Card><Body>Instagram 연결</Body><Muted>본인 인증을 거친 계정 식별자·사용자명·연결 시각을 저장해요. 인증에 사용한 액세스 토큰은 보관하지 않아요. 사진·피드·메시지를 가져오거나 게시하지 않아요. 연결 해제 시 앱의 연결 정보가 삭제돼요.</Muted></Card>
    <Card><Body>계정 삭제</Body><Muted>설정의 회원 탈퇴로 프로필·오행·저장 목록·후기·업로드 사진·앱 의견·연결된 AI 개선안·SNS 연결 정보·앱의 구독 상태를 삭제해요. 이전 토큰 재사용을 막는 탈퇴 상태의 계정 식별자는 남아요. 스토어 구독은 별도로 취소해야 해요.</Muted></Card>
    <PolicyLinks open={open} />
    {error ? <ErrorBox message={error} /> : null}
    <AnalyticsChoice />
    <Button title="돌아가기" onPress={() => router.canGoBack() ? router.back() : router.replace("/")} />
  </Screen>;
}
