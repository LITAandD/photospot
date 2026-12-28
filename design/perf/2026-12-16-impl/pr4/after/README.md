# PR4 검수 — 대문(`/`) 피아크 사진 휴대폰용 축소본 (성능 D안)

검수일 2026-12-16 · 검수 qa-reviewer · 측정 스크립트 `../../scripts/landing.py`, 선명도 `../../scripts/sharpness.py`

- 전(before): `D:\Docu\Code\photospot-perf` = `origin/main` aecc6b2 (추적 파일 수정 없음)
- 후(after): `D:\Docu\Code\photospot-perf-landing` 브랜치 `perf-d-landing-photos`, 미커밋 변경 4개 파일

## 판정: **통과** (단, DPR 3 휴대폰의 선명도 저하는 요청자·팀장 판단 필요 — 아래 4절)

목표였던 "대문 모바일 전송량 약 −190KB"와 "390·1280 캡처(DPR 2 / DPR 1)에서 사진 흐려짐 없음"은 측정으로 확인했습니다. 기준 밖의 추가 확인인 DPR 3(큰 휴대폰)에서는 축소본이 1.5배 늘려 그려져 미세하게 부드러워집니다. 이것은 지시서의 통과 기준에는 없던 항목이라 반려 사유로 삼지 않고 결정 사항으로 올립니다.

## 1. 전·후 표 (대문 `/`, 새 컨텍스트·빈 캐시, 모바일 390×844 CPU 4배·느린 4G / 데스크톱 1280×800 10Mbps)

중간값. 모바일 DPR 2는 3회, 나머지는 1회.

| 항목 | 모바일 DPR 2 전 | 모바일 DPR 2 후 | 차이 | 모바일 DPR 3 전 | 모바일 DPR 3 후 | 데스크톱 전 | 데스크톱 후 |
|---|---|---|---|---|---|---|---|
| 이미지 전송 합계 (KB, 전선 기준) | 330.7 | 144.8 | **−185.9** | 330.7 | 144.8 | 330.7 | 330.7 |
| 피아크 파일 | p-ark-interior.webp 253,589 B | p-ark-interior-780.webp 63,230 B | −190,359 B | 원본 | 780 축소본 | 원본 | 원본 |
| 모모스 파일 | momos-window.webp 85,010 B | 같음 | 0 | 같음 | 같음 | 같음 | 같음 |
| 이미지 요청 수 / 실패 | 2 / 0 | 2 / 0 | — | 2 / 0 | 2 / 0 | 2 / 0 | 2 / 0 |
| LCP (ms) | 9,572 | 6,696 | **−2,876** | 9,496 | 6,284 | 1,752 | 1,720 |
| LCP 요소 | 피아크 배경 DIV (p-ark-interior.webp) | 피아크 배경 DIV (p-ark-interior-780.webp) | | 원본 | 축소본 | 원본 | 원본 |
| FCP (ms) | 5,368 | 5,212 | −156 (오차 범위) | 5,340 | 5,312 | 1,316 | 1,284 |
| "시작하기" 버튼 보임 (ms) | 5,644 | 5,634 | 0 | 5,677 | 5,674 | 1,429 | 1,478 |
| CLS | 0.0127 | 0.0126 | 0 | 0.0126 | 0.0126 | 0.0076 | 0.0078 |

모바일 DPR 2 각 회차 LCP — 전 9,632 / 9,404 / 9,572, 후 6,828 / 6,192 / 6,696. 다섯 회차 모두 네트워크가 조용해질 때까지 기다린 뒤 수집(`network_quiet_reached` 전부 true), 페이지 오류 0.

- 전송 바이트는 CDP `Network.loadingFinished.encodedDataLength`(헤더 포함)라 파일 크기(62,916 B / 253,274 B)보다 약 300 B 큽니다.
- FCP와 "시작하기" 시각은 사진과 무관하게 JS 번들(개발 서버, 비압축)에 묶여 있어 전·후 같습니다. 운영 Lighthouse의 5.7초 LCP와 절대값은 다르고(개발 서버 번들), 여기서는 같은 조건의 전·후 차이만 봅니다.
- 데스크톱은 설계대로 원본을 그대로 쓰므로 변화 없음.

## 2. DOM 확인 — 폭별로 어느 파일을 받는가 (`dom-widths.json`, `dom-widths-dpr3.json`)

RN-Web `Image`는 같은 URL의 배경 `div`와 `<img>`(alt="피아크의 바다를 향한 창과 계단식 실내 공간") 두 노드를 그리고, 요청은 한 번입니다. 필요한 픽셀 = CSS 크기 × DPR. `object-fit: cover`라 가로·세로 모두 파일이 필요 픽셀 이상이어야 늘려 그리지 않습니다.

| 폭 (CSS) | DPR | 후: 받은 피아크 파일 | 렌더 크기 (CSS px) | 필요한 픽셀 | 파일 픽셀 | 늘림 여부 | 전: 받은 파일 |
|---|---|---|---|---|---|---|---|
| 390 | 2 | **p-ark-interior-780.webp** | 189×260 | 378×520 | 780×520 | 없음 (세로 1:1) | p-ark-interior.webp |
| 599 | 2 | **p-ark-interior-780.webp** | 307×260 | 614×520 | 780×520 | 없음 (세로 1:1) | p-ark-interior.webp |
| 600 | 2 | **p-ark-interior.webp** | 307×260 | 614×520 | 1400×934 | 없음 | p-ark-interior.webp |
| 1280 | 1 | **p-ark-interior.webp** | 295×430 | 295×430 | 1400×934 | 없음 | p-ark-interior.webp |
| 390 | 3 | p-ark-interior-780.webp | 189×260 | 567×780 | 780×520 | **1.5배 늘림** (세로 520→780) | 원본 1400×934, 늘림 없음 |
| 599 | 3 | p-ark-interior-780.webp | 307×260 | 921×780 | 780×520 | **1.5배 늘림** | 원본, 늘림 없음 |

폭 600 경계에서 파일이 바뀌는 것(599 축소본 → 600 원본)과, 어느 폭에서도 피아크 파일이 한 장만 요청되는 것을 확인했습니다. 모모스(499×750)는 390 DPR 3에서도 필요 픽셀 435×513 이하라 문제 없음.

참고: 1280 데스크톱에서 피아크 칸은 295×430 CSS(DPR 1)라 원본 1400×934 중 실제로 쓰는 픽셀은 적습니다(DPR 2 모니터여도 590×860). 이번 지시 범위 밖이지만 데스크톱용 중간 크기도 후보가 될 수 있습니다.

## 3. 선명도 (390 캡처의 피아크 영역, 같은 좌표 CSS (22, 548) 189×260 을 잘라 비교)

| 비교 | 파일 | 평균 절대차 (0–255) | 95퍼센타일 | 최대 | 라플라시안 분산 전 → 후 (높을수록 가장자리 세부가 많음) | 육안 |
|---|---|---|---|---|---|---|
| 390 DPR 2 (378×520 px) | `sharpness-390.png`, 확대 `sharpness-390-zoom.png` | 4.40 | 15 | 74 | 2,662 → 1,662 | 실제 크기에서 구분 안 됨. 2배 확대해도 천장 격자·의자·크레인 윤곽이 같고, 후가 미세하게 매끈함(원본의 미세 질감·노이즈가 줄어든 정도) |
| 390 DPR 3 (567×780 px) | `sharpness-390-dpr3.png`, 확대 `sharpness-390-dpr3-zoom.png` | 5.28 | 19 | 80 | 1,696 → 497 | 2배 확대에서 후가 눈에 띄게 부드러움(크레인·의자 다리·병 라벨). 축소본을 1.5배 늘려 그린 결과 |
| 1280 DPR 1 대조군 (295×430 px) | `sharpness-1280-control.png` | 0.00 | 0 | 0 | 1,119 → 1,119 | 같은 원본이라 픽셀까지 동일 |

판정: 지시서 기준인 390(DPR 2)·1280 캡처에서는 흐려짐 없음. DPR 3 휴대폰(갤럭시 S·아이폰 Pro 급)에서는 가장자리 세부가 측정상 71% 줄고 확대하면 보이는 정도의 부드러워짐이 있습니다. 실제 기기에서는 화면이 작아 확대 배율만큼 두드러지지 않겠지만 실기기로는 확인하지 못했습니다.

피아크 영역 밖(제목·버튼·캡션·출처 문구·링크·바닥글)은 390·390 DPR 3·1280 캡처 모두 전·후 픽셀 차이 0 (`compare-390.png`, `compare-1280.png`). 캡션 "공간의 선을 따라 / 부산 · 피아크", "빛이 머무는 곳 / 부산 · 모모스 영도", 출처 "사진: 부산관광공사 글로벌마케팅팀 · 하이픈그룹 (2024) / 공공누리 제1유형 · 화면에 맞춰 크롭", 링크 "피아크 출처 ↗ · 모모스 출처 ↗ · 이용 조건 ↗" 모두 같은 위치에 그대로. 축소본은 자르지 않고 비율 그대로 줄인 파일(1400×934 → 780×520, 비율 1.499 → 1.500)이라 공공누리 사진 처리 규칙에 걸리지 않습니다.

## 4. 결정이 필요한 것

DPR 3 휴대폰에서의 미세한 부드러워짐을 받아들일지. 선택지는 팀장이 정리할 일이지만 측정값으로 본 범위는 다음과 같습니다.

- (가) 지금 그대로(780×520, 63KB): 모바일 전송 −186KB, LCP −2.9초. DPR 3에서 1.5배 늘림.
- (나) 축소본을 DPR 3도 덮는 크기로(세로 780 이상, 예: 1170×780): 파일이 커져 절감 폭이 줄어듦(크기는 brand-asset이 다시 만들어 봐야 앎). `app/assets/photography` 합계 예산 409,600 B 중 지금 400,886 B를 쓰고 있어 8,714 B 여유뿐이므로, 큰 축소본을 추가하려면 예산 조정이나 원본 교체가 같이 필요.
- (다) DPR에 따라 파일을 고르는 방식: 코드 변경이 더 필요하고 이번 범위 밖.

## 5. 검수 항목

| 항목 | 결과 |
|---|---|
| 바뀐 파일 (`git status --short`, 산출물 폴더 `design/perf/` 제외) | `M app/assets/README.md`, `M app/src/components/photo-showcase.tsx`, `?? app/assets/photography/p-ark-interior-780.webp`, `?? app/scripts/test-photo-showcase.cjs` — 4개뿐, 지시서 범위와 일치 |
| `git diff --stat` | README.md +2 −1, photo-showcase.tsx +13 −2 |
| 허락 없이 바꾸지 않는 것 | 해당 파일 없음 (login.tsx·policies·vercel.json·security·migrations·theme.ts·package.json 변경 없음, 새 패키지 없음). 브랜드 색 변경 없음. 사진 출처 표기 그대로 |
| `npm --prefix app run typecheck` | 통과 (exit 0) |
| `npm --prefix app test` | 통과 (exit 0). 새 검사 출력 "photo-showcase: 피아크 사진 폭별 파일 선택·출처 표기 검사 통과" 포함, 기존 `Web asset budget` 검사 통과 |
| `app/assets/photography` 합계 | 84,696 + 62,916 + 253,274 = **400,886 B ≤ 409,600 B** |
| 축소본 파일 | 780×520, 비율 1.500 (원본 1.499), 자르지 않음 |
| `app/assets/README.md` | 축소본 행 추가, 출처·이용 조건 원본과 같음이라고 적음 |
| 모바일 두 파일 동시 요청 | 없음 — 모든 회차에서 피아크 요청 1건 |

## 6. 실행 명령 (각 폴더에서, 8081·8001 비어 있는지 `netstat -ano | findstr ":8081 :8001"` 로 먼저 확인)

```sh
# 계산 서버 (백그라운드) 후 /health 확인
cd <폴더> && /d/Docu/Code/photospot/.venv/Scripts/python.exe -m uvicorn api.preview:app --host 127.0.0.1 --port 8001 --no-access-log
# 화면 서버 (백그라운드)
cd <폴더> && npm --prefix app run demo -- --port 8081
# 측정 (design/perf/2026-12-16-impl 에서)
P=/d/Docu/Code/photospot/.venv/Scripts/python.exe
$P -I -X utf8 scripts/landing.py widths http://localhost:8081 pr4/<before|after>              # 390·599·600·1280 DOM, 번들 예열 겸
$P -I -X utf8 scripts/landing.py widths http://localhost:8081 pr4/after --dpr 3 --widths 390,599
$P -I -X utf8 scripts/landing.py http://localhost:8081 pr4/<before|after> 3 mobile
$P -I -X utf8 scripts/landing.py http://localhost:8081 pr4/<before|after> 1 desktop
$P -I -X utf8 scripts/landing.py http://localhost:8081 pr4/<before|after> 1 mobile --dpr 3
# 선명도 (피아크 영역 CSS 좌표 22,548 189×260; --scale = 캡처 DPR)
$P -I -X utf8 scripts/sharpness.py pr4/before/landing-390.png pr4/after/landing-390.png pr4/after/sharpness-390.png 22 548 189 260 --scale 2
$P -I -X utf8 scripts/sharpness.py pr4/before/landing-390-dpr3.png pr4/after/landing-390-dpr3.png pr4/after/sharpness-390-dpr3.png 22 548 189 260 --scale 3
# 검사 (후 폴더)
npm --prefix app run typecheck && npm --prefix app test
```

서버는 전·후 각각 끝난 뒤 PID로 `taskkill /PID <pid> /T /F` (전: 8001=55616, 8081=13836 / 후: 8001=57296, 8081=52552), 마지막에 두 포트 비어 있음 확인.

## 7. 산출물

| 파일 | 내용 |
|---|---|
| `landing-390.png`, `landing-1280.png`, `landing-390-dpr3.png` | 후 캡처 (뷰포트, 각 780×1688 / 1280×800 / 1170×2532 px) |
| `compare-390.png`, `compare-1280.png` | 전(왼쪽)·후(오른쪽) 나란히 |
| `sharpness-390.png`, `sharpness-390-dpr3.png`, `sharpness-1280-control.png` | 피아크 영역 전·후·차이(×4) |
| `sharpness-390-zoom.png`, `sharpness-390-dpr3-zoom.png` | 의자·스카이라인 부분 120×90 CSS 를 기기 픽셀 2배(최근접)로 |
| `landing-mobile-run1..3.json`, `landing-desktop-run1.json`, `landing-mobile-dpr3-run1.json` | 회차별 원자료 (이미지 응답·LCP·FCP·DOM) |
| `summary-landing-mobile.json`, `summary-landing-desktop.json`, `summary-landing-mobile-dpr3.json` | 중간값 |
| `dom-widths.json`, `dom-widths-dpr3.json` | 폭별 파일 선택·렌더 크기 |
| `../before/` | 전(before) 같은 구성, `../before/README.md` 요약 |
| `../compare-p-ark.png` | brand-asset이 만든 원본·축소본 비교 (검수 전부터 있던 파일) |

## 8. 확인하지 못한 것

- 실제 iOS·Android 기기 화면(특히 DPR 3)에서의 체감 선명도. 여기 수치는 Chromium 에뮬레이션 캡처입니다.
- 운영 배포(Vercel, 압축·CDN)에서의 LCP 절대값. 개발 서버의 비압축 번들 조건이라 FCP가 5초대이고, 사진 절감 효과는 전·후 차이로만 보입니다.
- `login.tsx`의 `PhotoShowcase compact`(폭 840 미만에서 높이 150) 화면은 대문이 아니라 이번 측정 대상에 넣지 않았습니다. 단위 검사(`test-photo-showcase.cjs`)는 compact도 폭별 파일 선택을 검사합니다.
