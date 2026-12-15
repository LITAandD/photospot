# PR2(레이아웃 밀림·CLS 자리 확보) — 고치기 전(before) 측정, 2026-12-16

측정 대상: `D:\Docu\Code\photospot-perf` (브랜치 perf-audit = origin/main aecc6b2, 코드 변경 없음). 계산 서버 8001·화면 서버 8081 모두 이 폴더의 코드.
스크립트: `design/perf/2026-12-16-impl/scripts/cls.py` (after 폴더와 같은 파일). 조건: run마다 새 브라우저 컨텍스트·빈 캐시, 모바일 390×844 DPR2 CPU 4배·느린 4G(150ms, 1.6Mbps) / 데스크톱 1280×800 CPU 1배·40ms·10Mbps, 각 3회.
수집 시점: 핵심 요소(카드 `place-card` / 프로필 `settings-profile`) 표시 → 네트워크 조용(진행 중 요청 0·1초 무소식) → 2.5초 뒤.

## CLS (누적합 `cls` / 괄호 안은 Lighthouse식 세션 창 값 `cls_windowed`)

| 화면 | 조건 | 중간값 | 3회 값 | FCP ms | LCP ms | 핵심 요소 표시 ms | 불러오는 중 표시 → 사라짐 ms |
|---|---|---|---|---|---|---|---|
| 둘러보기(서울) | 모바일 | **0.255** (0.251) | 0.2548 · 0.2547 · 0.2547 | 5,272 | 13,264 | 5,791 | 5,266 → 5,791 |
| 홈 | 모바일 | **0.118** (0.107) | 0.1175 · 0.1175 · 0.1175 | 5,248 | 11,916 | 6,092 | 5,241 → 6,092 |
| 설정 | 모바일 | **0.137** (0.136) | 0.1368 · 0.1368 · 0.1368 | 5,268 | 5,268 | 5,411 | 5,260 → 5,411 |
| 둘러보기(서울) | 데스크톱 | **0.139** (0.139) | 0.1393 · 0.1790 · 0.1378 | 1,288 | 3,516 | 1,691 | 1,277 → 1,691 |
| 홈 | 데스크톱 | **0.059** (0.059) | 0.0748 · 0.0474 · 0.0586 | 1,264 | 3,216 | 1,923 | 1,250 → 1,923 |
| 설정 | 데스크톱 | **0.053** (0.053) | 0.0525 · 0.0525 · 0.0525 | 1,268 | 1,268 | 1,321 | 1,257 → 1,321 |

12-12 보고서(Playwright) 값과 같은 범위: 둘러보기 모바일 0.255, 설정 모바일 0.137, 홈 모바일 0.147→0.118(이번 3회 모두 0.1175; 그때와 추천 결과 구성이 다를 수 있음), 데스크톱 둘러보기 0.14~0.18(Lighthouse 0.52는 다른 도구 값).

## shift 원인 노드 (`summary-cls-*.json`의 `shift_nodes`, 각 run json의 `shifts`에 시각·값·전후 좌표)

- **둘러보기**: 큰 shift 한 번(모바일 0.2418, 데스크톱 0.131~0.172) — 카드 목록이 도착하는 순간 "내 취향으로 더 좁혀볼까요?" 카드(y 385→화면 밖)와 "개인정보 안내 · 통계 선택" 버튼(y 581→화면 밖)이 아래로 밀림. 데스크톱 run2는 달력 버튼·도시 칩까지 같이 움직여 0.179.
- **홈**: 큰 shift 한 번(모바일 0.1072, 데스크톱 0.040~0.068) — 추천 도착 시 "… 주변 추천이에요 … 베타예요" 안내문과 "처음으로"가 밀림.
- **설정**: 큰 shift 한 번(모바일 0.1264, 데스크톱 0.046) — 프로필 응답 뒤 프로필 카드가 들어오며 포토 타입·계정·개인정보·종료 묶음 4개가 아래로 밀림.
- 공통 소음: 첫 그리기 직후 `BODY "You need to enable JavaScript"`(noscript 자리, 0.0095/0.0063)와 글꼴 적용 후 1~3px 미세 이동(≤0.003). 이 둘은 PR2 범위 밖.

## 캡처

`browse-390.png`·`home-390.png`·`settings-390.png`(모바일 run1 로드 완료), `browse-1280.png`·`home-1280.png`·`settings-1280.png`(데스크톱 run1). `*-loading-390.png`는 `/preview/*` 응답을 3초 늦춰 "불러오는 중" 상태를 찍은 것 — 둘러보기·홈은 안내문·버튼이 위에 올라와 있는 상태, 설정은 프로필이 즉시(브라우저 저장소) 와서 이미 로드 완료 상태가 찍힘.

## DOM (`dom-mobile.json`·`dom-desktop.json`)

로드 완료 뒤 실제 카드 높이(1열 모바일 / 2열 데스크톱, 첫 6장): 둘러보기 340·298·321·340·340·340 / 320·278·301·320·320·320 px (공개 카드는 특징 줄 수에 따라 다름), 홈 320·320·320·320·360·341 / 300·300·300·300·340·321 px (운영시간 줄 없는 카드 320·300), 설정 프로필 카드 119.61 px. 본문 글자 순서(`loaded_order.text`)·testid 순서는 after 비교의 기준.

## 실행 명령 (photospot-perf-cls/design/perf/2026-12-16-impl 에서, 서버는 photospot-perf 폴더에서 띄움)

```sh
PY=/d/Docu/Code/photospot/.venv/Scripts/python.exe; ST=<scratch>/state.json
$PY -I -X utf8 scripts/cls.py seed http://localhost:8081 $ST
$PY -I -X utf8 scripts/cls.py http://localhost:8081 $ST pr2/before 3 mobile
$PY -I -X utf8 scripts/cls.py http://localhost:8081 $ST pr2/before 3 desktop
$PY -I -X utf8 scripts/cls.py loading http://localhost:8081 $ST pr2/before mobile 3000
$PY -I -X utf8 scripts/cls.py dom http://localhost:8081 $ST pr2/before/dom-mobile.json mobile 8000
$PY -I -X utf8 scripts/cls.py dom http://localhost:8081 $ST pr2/before/dom-desktop.json desktop 8000
```

서버: uvicorn 8001 PID 49996, expo 8081 PID 48456 → 측정 뒤 `taskkill /T /F`, `netstat`에 8081·8001 없음 확인.
