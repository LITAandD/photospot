# 포토스팟 작업 안내

퍼스널컬러·체형·MBTI·사주 오행으로 사진 촬영 장소를 추천하는 서비스입니다.
웹 체험: https://photospot.litaandd.com · Android/iOS 앱은 출시 후보 단계입니다.

## 누구와 일하는가

- 요청자는 개발자가 아닌 디자인 회사 대표입니다. 보고는 한국어로, 코드 용어보다 "어느 화면이 어떻게 달라지는지"로 설명합니다.
- 작업을 마치면 ① 바뀐 화면 ② 확인한 방법과 결과 ③ 확인하지 못한 것 ④ 결정이 필요한 것 순서로 보고합니다.
- 추측을 사실처럼 쓰지 않습니다. 측정하거나 실행해 본 것만 "확인했다"고 씁니다.

## 폴더 구조

| 폴더 | 내용 |
|---|---|
| `app/app/` | 화면 (expo-router, 파일 하나가 화면 하나) |
| `app/src/components/` | 화면 부품. 공용 버튼·칩·입력칸은 `ui.tsx` |
| `app/src/theme.ts` | 색·글꼴·모서리 값. 색을 화면 파일에 직접 쓰지 않습니다 |
| `app/scripts/test-*.cjs` | 앱 검사. 파일을 추가하면 `npm test`가 자동으로 실행합니다 |
| `app/e2e/` | 브라우저로 실제 흐름을 눌러보는 검사 (Playwright, Python) |
| `client/` | 앱이 쓰는 API 클라이언트 (TypeScript) |
| `api/`, `saju/`, `pipeline/` | 추천 서버, 사주 계산, 사진·장소 데이터 처리 (Python) |
| `deploy/` | 배포·운영 문서. 웹 배포는 `deploy/VERCEL.md` |
| `design/` | 코드가 아닌 디자인 산출물. 전·후 비교 시안은 `design/mockups/`, 스토어 이미지는 `design/store/` |
| `.claude/agents/` | 팀 담당(에이전트) 정의. 한 파일이 담당 한 명 |

`이름.web.tsx` 파일은 웹 전용 버전입니다. 한쪽을 고치면 짝이 되는 파일도 확인합니다.

## 명령어 (저장소 루트에서)

```sh
# 처음 한 번
python -m venv .venv && .venv/bin/pip install -r requirements.txt
npm --prefix client ci && npm --prefix client run build && npm --prefix app ci

# 웹 체험 실행 (화면 8081, 계산 서버 8001)
npm --prefix app run demo -- --port 8081

# 고친 뒤 반드시
npm --prefix app run typecheck
npm --prefix app test
npm --prefix client test          # client/ 를 고쳤을 때
python -m pytest tests -q         # api/ saju/ pipeline/ 을 고쳤을 때
```

Node 22.13 이상, Python 3.12~3.14를 씁니다.

## 화면을 고칠 때 지킬 기준

접근성

- 글자와 배경의 대비는 4.5:1 이상, 누를 수 있는 것은 44×44px 이상.
- 새로 쓰는 글자는 12px 이상. 기존 10~11px 글자는 손댈 때 함께 키웁니다.
- 화면마다 `useDocumentTitle('화면 이름 · 포토스팟')`과 `headingLevel={1}` 제목 하나를 둡니다.
- 상태(선택됨·펼쳐짐·비활성)는 `accessibilityState`와 `aria-*`를 함께 씁니다. react-native-web이 `accessibilityState`를 웹에 옮기지 않기 때문입니다.
- 색만으로 뜻을 전하지 않습니다. 꺼진 버튼에는 켜는 방법을 글로 알려줍니다.
- 아이콘·사진에는 읽어줄 이름(`accessibilityLabel`)을 붙입니다.

사용성

- 화면에 들어오면 그 화면의 핵심(장소 이름, 추천 목록)이 첫 화면 안에 보여야 합니다.
- 자주 쓰는 동작(저장·지도·공유)은 스크롤 끝에 두지 않습니다.
- 문구는 기존 말투(해요체, 짧은 문장)를 따릅니다.
- 휴대폰 폭 390px을 기준으로 만들고 320px과 1280px에서도 확인합니다.

## 화면을 고친 뒤 확인하는 법

1. 웹 체험을 띄우고 고친 화면을 390px 폭으로 캡처해 직접 봅니다. 고치기 전 화면과 나란히 비교합니다.
2. 키보드 Tab만으로 그 화면의 모든 동작을 할 수 있는지 확인합니다.
3. 고친 동작을 지키는 검사를 `app/scripts/test-*.cjs`에 추가하거나 고칩니다.
4. 외부 사진이 안 뜨는 환경이면 사진 관련 확인은 "못 했다"고 보고합니다.

## 허락 없이 바꾸지 않는 것

- 정합도 점수의 배점·정렬 순서·사주 계산 방식.
- 동의·약관·개인정보 문구와 동의 절차 (`app/app/login.tsx`, `app/public/policies/`). 법적 요건이 걸려 있습니다.
- 사진 출처·라이선스 표시. 공공누리 3유형 사진은 자르거나 그 위에 그림을 겹치지 않습니다.
- 브랜드 색 (아이보리 `#FCF5EF`, 시안 `#00C3FF`, 오렌지 `#FE7235`).
- `vercel.json`의 보안 설정, `security/`, `migrations/`, 운영 DB.
- 새 외부 패키지 추가. 필요하면 이유를 먼저 설명하고 묻습니다.

## 팀으로 일할 때 (에이전트 여러 명)

- 팀장은 일을 나누고 결과를 합칩니다. 직접 코드를 고치지 않습니다.
- 한 파일은 한 사람만 고칩니다. 일을 나눌 때 각자의 담당 파일을 적어 줍니다.
- `app/src/components/ui.tsx`와 `app/src/theme.ts`는 모든 화면에 영향을 주므로 한 번에 한 사람만 고치고, 고친 뒤 팀 전체에 알립니다.
- 검수 담당은 코드를 고치지 않고, 위의 "확인하는 법"대로 직접 띄워 보고 통과·반려만 판단합니다.
- 화면 배치를 크게 바꾸는 일은 만들기 전에 시안(전·후 비교)으로 요청자의 확인을 받습니다. 시안은 `design/mockups/`에 두고, 요청자가 "이대로"라고 한 뒤에만 화면 구현을 시작합니다.

담당은 `.claude/agents/`에 한 명씩 정의되어 있고, 일은 보통 이 순서로 흐릅니다.

| 담당 | 하는 일 | 고치는 곳 |
|---|---|---|
| 팀장 | 일을 나누고 결과를 합쳐 보고 | 코드는 고치지 않음 |
| 시안 (design-mock) | 전·후 비교 시안을 만들어 요청자 확인 | `design/mockups/`만 |
| 화면 구현 (screen-dev) | 확인된 시안대로 배치·순서·문구 수정 | 지정된 화면 파일과 그 부품 |
| 접근성 (a11y-dev) | 제목·초점·읽어줄 이름·글자·터치 영역 | `ui.tsx`, `hooks.ts`, `theme.ts`, `_layout.tsx` |
| 브랜드·에셋 (brand-asset) | 글꼴·아이콘·로고·소개 사진·스토어 이미지 | `app/assets/`, `fonts.ts`, `brand-mark.tsx`, `photo-showcase.tsx` |
| 검수 (qa-reviewer) | 실제로 띄워 기준과 시안 일치 확인, 통과·반려 | 코드는 고치지 않음 |
| 보안 (security-dev) | npm·Python 보안 권고 조사와 처리 안, 검토 예외 초안, CI security 실패 분석 | `security/`(허락 뒤), `scripts/check-app-audit.cjs`, `app/package.json`의 `overrides` |

## Git

- `main`에 직접 커밋하지 않습니다. 주제별 브랜치를 만들고 PR로 올립니다.
- PR 하나에는 한 가지 주제만 담습니다. 접근성 수정과 화면 개편을 섞지 않습니다.
- PR 설명에는 바뀐 화면의 전·후 캡처와 실행한 검사 결과를 넣습니다.
- 커밋·푸시·PR 생성은 요청자가 하라고 했을 때만 합니다.
