# PR2(레이아웃 밀림·CLS 자리 확보) — 고친 뒤(after) 측정과 검수, 2026-12-16

**판정: 통과.** 네 목표(둘러보기 모바일·데스크톱, 설정 모바일, 홈 모바일) 모두 CLS 0.05 이하(최대 0.031). 로드 완료 화면은 전·후 픽셀 단위로 같고(390px 3화면 다른 픽셀 0), 글자·testid·제목·초점 순서도 같음. 자리표시는 글자 없음·보조기기 숨김·Tab 순서에 안 끼임. 검사(typecheck·test) 통과, 바뀐 파일은 지시서의 5개뿐.
"알아둘 것"에 홈 자리표시가 실제 카드보다 20px 높다는 점과 설정의 남은 밀림(프로필이 아니라 세션 행) 원인을 적었습니다 — 통과 판정과 별개로 담당이 다듬을 수 있는 항목입니다.

측정 대상: `D:\Docu\Code\photospot-perf-cls` (perf-c-cls, 미커밋 변경). 서버·화면 모두 이 폴더의 코드. 스크립트·조건은 before와 같음(`scripts/cls.py`; 모바일 390×844 DPR2 CPU4× 느린4G / 데스크톱 1280×800, 각 3회, run마다 새 컨텍스트·빈 캐시, 핵심 요소 표시 → 네트워크 조용 → 2.5초 뒤 수집).

## 범위·검사

- `git status`: 변경 `app/app/browse.tsx`(+3) · `app/app/home.tsx`(+8/−1) · `app/app/settings.tsx`(+9/−1), 새 파일 `app/src/components/place-card-placeholder.tsx` · `app/scripts/test-layout-placeholders.cjs`. 그 외 추적 파일 변경 없음(제 `design/perf/` 산출물만 추가). 기존 검사 파일 수정 없음(`git diff --stat -- app/scripts tests` 비어 있음), 새 검사만 추가.
- "허락 없이 바꾸지 않는 것" 해당 파일 없음(색은 theme 값만 씀 — 검사가 색상 코드 직접 기입을 막음).
- `npm --prefix app run typecheck` exit 0 · `npm --prefix app test` exit 0(새 검사 "Layout placeholders: …" 포함, 단독 실행도 exit 0). Python·client 변경 없어 그쪽 검사는 돌리지 않음.
- 참고: 이 worktree에는 `storage/`가 없어 `catalog/places.sqlite3`를 `storage/places.sqlite3`로 복사해 계산 서버를 띄움(gitignore 대상, `start-demo.cjs`가 하는 일과 같음). `/health`: `personal-preview`, `catalog_version 2026-10-08…`.

## 전·후 CLS (누적합 `cls`; 괄호는 Lighthouse식 세션 창 `cls_windowed`) — 목표 ≤0.05

| 화면 | 조건 | 전 중간값 | 전 3회 | **후 중간값** | 후 3회 | 목표 |
|---|---|---|---|---|---|---|
| 둘러보기(서울) | 모바일 | 0.255 (0.251) | 0.2548 · 0.2547 · 0.2547 | **0.013** (0.010) | 0.0130 · 0.0130 · 0.0129 | 달성 |
| 둘러보기(서울) | 데스크톱 | 0.139 (0.139) | 0.1393 · 0.1790 · 0.1378 | **0.008** (0.008) | 0.0074 · 0.0082 · 0.0080 | 달성 |
| 설정 | 모바일 | 0.137 (0.136) | 0.1368 ×3 | **0.031** (0.031) | 0.0313 · 0.0313 · 0.0313 | 달성 |
| 홈 | 모바일 | 0.118 (0.107) | 0.1175 ×3 | **0.010** (0.010) | 0.0103 · 0.0102 · 0.0102 | 달성 |
| 홈 | 데스크톱 | 0.059 (0.059) | 0.0748 · 0.0474 · 0.0586 | **0.006** (0.006) | 0.0064 ×3 | (목표 밖) 달성 |
| 설정 | 데스크톱 | 0.053 (0.053) | 0.0525 ×3 | **0.014** (0.014) | 0.0136 · 0.0135 · 0.0135 | (목표 밖) 달성 |

FCP·LCP는 전후 같은 범위(둘러보기 모바일 FCP 5.3초·LCP 13.3초, 홈 5.3·12.0, 설정 5.2·5.2; 데스크톱 FCP 1.25~1.3초). 자리표시는 첫 그리기와 함께(FCP −10ms 안팎) 나타나 카드 도착 때 사라짐(`placeholder_first_ms`/`placeholder_gone_ms`; 둘러보기 모바일 5,288 → 5,823, 홈 5,285 → 6,030, 설정 5,235 → 5,371).

## shift 원인 노드 비교 (`summary-cls-*.json` `shift_nodes`, run json `shifts`)

| 화면 | 전 (가장 큰 shift) | 후 (남은 shift) |
|---|---|---|
| 둘러보기 | 0.2418(모바일)/0.131~0.172(데스크톱): "내 취향으로 더 좁혀볼까요?" 카드·"개인정보 안내 · 통계 선택" 버튼이 카드 도착 시 화면 밖으로 | 그 둘 **사라짐**. 남은 것: noscript 자리 0.0095/0.0063(첫 그리기 직후, PR2 밖), 글꼴 적용 후 3px 이동 0.0028(모바일), 카드 글줄 0.001 |
| 홈 | 0.1072/0.040~0.068: "… 주변 추천이에요 … 베타예요" 안내문·"처음으로" | 그 둘 **사라짐**. 남은 것: noscript 0.0095/0.0063, 칩 글꼴 0.0003~0.0009 |
| 설정 | 0.1264/0.046: 프로필 카드가 들어오며 포토 타입·계정·개인정보·종료 묶음 4개가 밀림 | 포토 타입·계정 묶음은 **안 움직임**. 남은 0.0209(모바일)/0.007(데스크톱): 개인정보·종료 묶음이 53px 내려감 — 세션 응답 뒤 "브라우저 데이터" 묶음에 "운영 관리 미리보기" 행이 늘어나기 때문(`settings-loading-390.png`에 3행, 로드 완료 4행). 프로필 자리표시와는 별개 원인 |

## 자리표시 DOM 검사 (`dom-mobile.json`·`dom-desktop.json`, `/preview/*` 8초 지연 상태에서 측정)

| 항목 | 둘러보기 1열/2열 | 홈 1열/2열 | 설정 |
|---|---|---|---|
| 자리표시 장수 | 3 / 4 | 3 / 4 | 카드 1 |
| 글자(`textContent`) | 없음 | 없음 | 없음 |
| `aria-hidden` | true | true | **없음**(안에 불러오는 중 스피너 `role=progressbar`가 있어 그대로 읽힘 — 전과 같은 스피너) |
| 안쪽 초점 가능 요소 | 0 | 0 | 0 |
| Tab 30회 중 자리표시 진입 | 없음 | 없음 | 없음 |
| 자리표시 높이 | 340 / 320 px | 340 / 320 px | 119.59 px |
| 실제 카드 높이(첫 3~4장) | 340·298·321(·340) / 320·278·301·320 | 320·320·320(·320) / 300·300·300·300 | 119.61 px |
| 차이(자리표시 − 실제) | 0 · +42 · +19 (· 0) | **+20 · +20 · +20 (· +20)** | −0.02 px |
| 로드 뒤 자리표시 잔존 | 0 | 0 | 0 |

- 둘러보기 공개 카드는 특징 줄 수(0~2줄)에 따라 298~340px로 원래 제각각이라 고정 자리표시로는 못 맞추는 차이(담당 주석에 적힌 범위와 일치).
- 홈 카드는 운영시간 줄이 없는 카드가 320px(본문 98: 12 + 배지 줄 26 + 4 + 19 + 4 + 19 + 14)이라 자리표시 본문 118보다 20px 작음. 담당 주석의 "홈 카드 본문 ≈ 119"는 운영시간 줄이 있는 카드(341px) 기준. 첫 화면 안 카드가 모두 자리표시보다 짧아 카드 도착 시 그 아래가 60~80px 위로 당겨지지만 첫 화면 밖이라 CLS에는 0.010/0.006으로만 남음.
- 로드 완료 DOM(`loaded_order`): 본문 글자 전체·testid 순서·제목 목록·초점 가능 요소 목록·문서 높이 모두 전과 **같음**(6개 화면×조건 전부 `same: True`).
- 불러오는 중 순서(`loading_order.testids`): 둘러보기 자리표시 → (내 취향 카드·개인정보 버튼은 그 아래), 홈 condition-place → condition-when → 자리표시, 설정 자리표시 → 포토 타입 → 계정 → 개인정보 → 종료.

## 캡처 비교

- 로드 완료 `browse-390.png`·`home-390.png`·`settings-390.png`: before와 **다른 픽셀 0**(PIL 차이 >16 기준). `browse-1280.png`·`home-1280.png`: 다른 픽셀 0, 미세(≤16) 차이 영역은 사진 영역뿐(사진 디코딩 차이); `settings-1280.png` 완전 동일. 배치·문구·순서·색 같음.
- 불러오는 중 `browse-loading-390.png`·`home-loading-390.png`·`settings-loading-390.png`(`/preview/*`와 체험 데이터 청크를 3초 늦춰 촬영): 스피너·안내문 아래에 회색 사진 칸 + 글줄 막대 카드가 실제 카드 자리에, 설정은 프로필 자리에 같은 높이의 빈 카드 + 스피너. before의 `browse-loading-390.png`는 "내 취향으로…" 카드와 "개인정보 안내" 버튼이 위에 올라와 있던 상태.

## 알아둘 것 (판정과 별개)

1. 홈 자리표시 20px 과대(위 표). 본문 막대 하나를 줄이거나(118 → 98) 홈 전용 높이를 두면 더 정확하지만, 현재도 목표 안.
2. 설정의 남은 0.02는 세션 응답으로 늘어나는 "운영 관리 미리보기" 행(체험판 전용 행) 때문 — 자리표시 범위 밖. 필요하면 별도 작업.
3. 설정 자리표시 카드는 `aria-hidden`이 아님(스피너를 읽어 주기 위해 필요). 지시서의 "보조기기 숨김"은 카드 자리표시(둘러보기·홈)에 해당하고 거기는 충족.
4. noscript 자리(0.0095/0.0063)와 글꼴 적용 후 1~3px 이동은 전후 공통이며 PR2 범위 밖.

## 실행 명령 (photospot-perf-cls/design/perf/2026-12-16-impl 에서)

```sh
PY=/d/Docu/Code/photospot/.venv/Scripts/python.exe; ST=<scratch>/state.json   # state.json 은 before 때 seed 한 것 재사용(같은 origin)
$PY -I -X utf8 scripts/cls.py http://localhost:8081 $ST pr2/after 3 mobile
$PY -I -X utf8 scripts/cls.py http://localhost:8081 $ST pr2/after 3 desktop
$PY -I -X utf8 scripts/cls.py loading http://localhost:8081 $ST pr2/after mobile 3000
$PY -I -X utf8 scripts/cls.py dom http://localhost:8081 $ST pr2/after/dom-mobile.json mobile 8000
$PY -I -X utf8 scripts/cls.py dom http://localhost:8081 $ST pr2/after/dom-desktop.json desktop 8000
npm --prefix app run typecheck && npm --prefix app test
```

산출물: `*-<form>-run<n>.json`(18개), `summary-cls-mobile.json`·`summary-cls-desktop.json`, `dom-mobile.json`·`dom-desktop.json`, 캡처 9장(`*-390.png` 3, `*-1280.png` 3, `*-loading-390.png` 3).

서버: uvicorn 8001 PID 41408, expo 8081 PID 26660 → 측정 뒤 `taskkill /T /F`, `netstat`에 8081·8001 없음 확인(아래 보고에 기록).
