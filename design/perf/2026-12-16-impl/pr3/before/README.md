# PR3(B안: 상세 대표 사진 먼저, 갤러리 썸네일은 그 뒤) — 고치기 전(before) 측정, 2026-12-16

측정 대상: `D:\Docu\Code\photospot-perf` (origin/main `aecc6b2`, 추적 파일 수정 없음). 서버·화면 모두 이 폴더의 코드. 계산 서버는 이 폴더에 `.venv`가 없어 `D:\Docu\Code\photospot\.venv\Scripts\python.exe -m uvicorn api.preview:app --host 127.0.0.1 --port 8001`로 직접 띄운 뒤 `npm --prefix app run demo -- --port 8081`(기존 8001을 감지해 화면만 띄움). `storage/places.sqlite3`는 13,611,008 B(12-12 작성본)로 after 폴더(13,004,800 B, `catalog/places.sqlite3`와 md5 동일)와 파일은 다르지만, 테이블·행 수가 모두 같고 경복궁의 `places` 행과 `catalog_photos` 177행이 바이트 단위로 동일함을 확인했습니다(`scratchpad\pr3-qa\dbdiff.py`).

스크립트: `../../scripts/detail.py` (images.py 기반, CDP `Network.requestWillBeSent/responseReceived/loadingFinished` timestamp와 `initialPriority`·`resourceChangedPriority`를 기록해 요청 **시작 순서**를 봄. 문서 요청 시작 = 0 ms). 조건은 PR1과 같음: 모바일 390×844 DPR2, CPU 4배, 느린 4G(150 ms RTT, 1.6 Mbps) 3회 / 데스크톱 1280×800 DPR1, 40 ms RTT, 10 Mbps 1회. 매 회 새 컨텍스트·캐시 끔. 로그인 상세는 `seed`로 온보딩을 통과한 storage state, 공개 상세는 state 없이.

- 로그인 상세: `/place/3e425403-dffd-54ed-8d4c-eecb2223c763?date=2026-12-16`
- 공개 상세: `/browse/3e425403-dffd-54ed-8d4c-eecb2223c763?city=seoul&date=2026-12-16` — 지시서의 `city`·`date` 없는 `/browse/<id>`는 main에서도 "이 장소를 찾을 수 없어요"(계산 서버 `/preview/browse/<id>`가 422)라 e2e `public_detail_mobile.py`와 같은 질의로 쟀습니다. PR3와 무관한 기존 동작.

## 로그인 상세(경복궁) — 모바일 3회 중간값 / 데스크톱 1회

| 조건 | FCP | LCP (요소) | CLS | 이미지 요청/실패/성공 KB | 대표 사진 요청 순위 | 대표 사진 시작→끝 | 썸네일 첫 시작 − 대표 시작 | 썸네일 12장 |
|---|---|---|---|---|---|---|---|---|
| 모바일 ×3 | 5,252 | **11,720** (`DIV` RN Web Image 배경, `pose-place-photo`) | 0.064 | 13 / 0 / 763 | 1번째 (3회 모두) | 5,856 → 11,683 ms (232 KB, 초기 우선순위 Low → ~110 ms 뒤 High) | **+101 ms** (96·101·128) | 12/12 로드, 모두 Low, 12장 전부 대표 사진이 끝나기 전에 시작·완료(9,997~10,917 ms) |
| 데스크톱 ×1 | 1,272 | **2,664** (같은 DIV) | 0.008 | 13 / 0 / 763 | **13번째** | 1,511 → 2,620 ms | **−10 ms** (썸네일이 먼저) | 12/12, Low, 2,305~2,480 ms에 완료 |

요청 순서 타임라인(모바일 run1, `detail-mobile-run1.json` `timeline`):

```
  5856ms →  11681ms  hero  w=960  Low      200   232KB
  5952ms →  10257ms  thumb w=330  Low      200    39KB
  5953ms →  10211ms  thumb w=330  Low      200    37KB
  … (썸네일 12장이 5952~5960 ms 사이에 모두 시작, 9997~10917 ms 완료)
  5960ms →  10642ms  thumb w=330  Low      200    51KB
```

데스크톱 run1: 썸네일 12장 1,501~1,502 ms 시작 → 대표 사진 1,511 ms 시작(13번째) → 썸네일 2,305~2,480 ms 완료 → 대표 2,620 ms 완료 → LCP 2,664 ms.

즉 전에서는 대표 사진과 썸네일 12장이 같은 순간(100 ms 안)에 같은 우선순위(Low)로 출발해 느린 4G의 대역폭을 나눠 쓰고, 대표 사진이 가장 늦게(모바일 11.7 s) 끝납니다. 썸네일 531 KB가 대표 사진 232 KB와 같은 시간대에 내려옵니다.

## DOM (`dom-detail-mobile.json`, `dom-detail-desktop.json`)

- 대표 사진: `[data-testid=pose-place-photo]`는 RN Web `Image`가 그린 `DIV`(role 없음, `aria-label="경복궁 대표 사진"`), 안쪽 배경 `div`에 960px URL + 숨은 `<img alt="경복궁 대표 사진">`(fetchpriority·loading 속성 없음). LCP 요소가 이 DIV.
- 사진 칸 `pose-photo-frame`: 모바일 (0, 81) 390×293, 데스크톱 (300, 81) 680×440. 칸 위 글자·버튼 0개.
- 출처(`photo-credit`, 사진 아래 `identity` 영역): 모바일 (22, 382) 346×104, 데스크톱 (322, 529) 636×86. 문구 "Mario Sánchez Prada · CC BY-SA 2.0 / 크롭·스케치가 적용된 사진 표시에도 같은 CC BY-SA 이용 조건이 적용됩니다. / 사진 출처 · 사진 이용 조건 · 원본 사진"(링크 3개, 높이 44).
- 포즈 가이드: 로드 뒤 "스케치로 보는 촬영 팁 · 포즈 12가지" 행(모바일 (23, 560) 344×52), 접힌 상태 `chalk-pose` 0개.
- 갤러리 `place-gallery`: 모바일 (22, 625) 346×134, 머리 "장소 사진 171장", 썸네일 `<img data-testid=place-photo-image loading=lazy decoding=async>` 12장(fetchpriority 없음, src 330px, naturalWidth 330, contain), 칸 72×60, 첫 칸 (41, 680) 이후 84 px 간격. 데스크톱 첫 칸 (341, 809). `gallery-thumbnail-pending` 0개(전에는 없는 요소). 버튼 14개(머리 1 + 썸네일 12 + "+159" 1).
- 제목 "경복궁 · 포토스팟", h1 "경복궁" 1개.

## 공개 상세(경복궁) — 1회

| 조건 | FCP | LCP (요소) | CLS | 이미지 요청/실패/KB | 대표 사진 `<img>` 속성 | 대표 시작→끝 |
|---|---|---|---|---|---|---|
| 모바일 | 6,780 | **10,480** (`IMG place-photo-image`) | 0.011 | 1 / 0 / 232 | `loading=eager decoding=async width=3888 height=2592`, fetchpriority 없음, 초기 Low → 165 ms 뒤 High | 7,237 → 10,470 ms |
| 데스크톱 | 1,240 | **2,132** (같은 IMG) | 0.007 | 1 / 0 / 232 | 같음 | 1,338 → 2,094 ms |

대표 사진 칸: 모바일 (21, 172) 348×232 contain, 데스크톱 (322, 172) 636×424. 출처 "Mario Sánchez Prada · CC BY-SA 2.0 / 사진 출처 · 사진 이용 조건 · 사진 안내 ＋". 제목 "경복궁 · 서울 종로·북촌 · 포토스팟".

## 캡처

`detail-390.png`, `detail-1280.png`, `public-detail-390.png`, `public-detail-1280.png` (각 run1, 로드가 끝난 첫 화면).

## 실행 명령

```sh
PY=D:/Docu/Code/photospot/.venv/Scripts/python.exe; S=design/perf/2026-12-16-impl/scripts/detail.py   # (스크립트는 after 폴더의 것)
# D:\Docu\Code\photospot-perf 에서
$PY -m uvicorn api.preview:app --host 127.0.0.1 --port 8001 --no-access-log &   # PID 17880
npm --prefix app run demo -- --port 8081 &                                       # PID 31472 (8001 감지)
$PY -I -X utf8 $S seed http://localhost:8081 <scratch>/pr3-qa/state-before.json
$PY -I -X utf8 $S detail http://localhost:8081 <scratch>/pr3-qa/state-before.json design/perf/2026-12-16-impl/pr3/before 3 mobile
$PY -I -X utf8 $S detail http://localhost:8081 <scratch>/pr3-qa/state-before.json design/perf/2026-12-16-impl/pr3/before 1 desktop
$PY -I -X utf8 $S public http://localhost:8081 - design/perf/2026-12-16-impl/pr3/before 1 mobile
$PY -I -X utf8 $S public http://localhost:8081 - design/perf/2026-12-16-impl/pr3/before 1 desktop
```

서버는 측정 뒤 `taskkill /PID 31472 /T /F`, `taskkill /PID 17880 /T /F`로 내리고 `netstat -ano | findstr ":8081 :8001"`에 LISTENING 없음 확인(사용량 한도로 세션이 한 번 끊겨 그 사이 팀장이 먼저 띄운 서버(8001 PID 28892, 8081 PID 44484)를 내렸고, 로그인 상세 결과는 그 전에 완료된 것, 공개 상세는 다시 띄워 잰 것).
