# PR3(B안: 상세 대표 사진 먼저, 갤러리 썸네일은 그 뒤) — 고친 뒤(after) 측정과 검수, 2026-12-16

**판정: 통과** — 대표 사진이 첫 번째 이미지 요청·`fetchpriority=high`로 먼저 끝나고(모바일 5.8 s → 2.8 s), 썸네일 12장은 대표 사진 로드 뒤(+3.1 s)에 `low`로 전부 내려오며, 로드가 끝난 화면은 전과 **픽셀 동일**(4장 모두 diff 0). 검사 typecheck·test 통과. e2e `photo_smoke.py`는 **이 브랜치의 기준 커밋(f283a0d)이 가진 기존 실패**(저장 타일 1×1 대체 사진 → PR1 후속 b7f9b3f에서 고침) 때문에 그대로는 실패하지만, b7f9b3f 판의 같은 검사로는 통과 — 아래 "검사" 참고. 병합 전에 PR1 최신(b7f9b3f 이후)에 올려야 CI가 통과합니다.

측정 대상: `D:\Docu\Code\photospot-perf-detail` (`perf-b-detail-priority`, PR1 커밋 f283a0d 위 미커밋 변경 7개 + 새 검사 2개). 서버·화면 모두 이 폴더의 코드. 조건·스크립트는 `../before/README.md`와 같음(`../../scripts/detail.py`, 모바일 390×844 DPR2 CPU4× 느린4G 3회 중간값 / 데스크톱 1280×800 1회, 새 컨텍스트·캐시 끔). `after-rerun/`은 같은 조건 모바일 3회를 한 번 더 돈 것(아래 "알아둘 것").

## 범위·검사

- `git status`: 변경 파일은 지시서의 7개 + 새 검사 2개(`test-gallery-priority.cjs`, `test-pose-photo-priority.cjs`) + 제 `design/perf/`뿐. 지시 범위 밖 파일 없음.
- 지켜야 할 선(`git diff`로 확인): `package.json`·`package-lock.json`·`vercel.json`·`security/`·`migrations/`·`login.tsx`·`public/policies/`·`ui.tsx`·`theme.ts`·`api/`·`saju/`·`client/` 변경 없음. 색 리터럴 추가 없음(빈 칸 색은 `colors.divider`). 정합도·정렬·사주 계산 코드 없음. 출처 표시(`PhotoCredit`) 코드 변경 없음, 대표 사진은 전과 같이 `contain`·겹치는 요소 없음(DOM `pose-photo-frame` 안 글자·버튼 0개).
- 검사 파일: `test-place-photo.cjs` 단언 15줄 추가, `test-place-sections.cjs`는 셀렉터 1줄 교체(`testID` → `data-testid`, 같은 onLoad 검사)뿐. 지워지거나 느슨해진 단언 없음.
- `npm --prefix app run typecheck` 통과(exit 0) · `npm --prefix app test` 통과(exit 0, 새 검사 2개 포함 모두 출력).
- e2e `python app/e2e/photo_smoke.py --offline-images` (CI와 같이 `PLACE_CATALOG_DB=artifacts/ci-places.sqlite3`, `python -m scripts.load_catalog_fixture` 뒤 계산 서버를 그 DB로 다시 띄움):
  - 저장소 그대로의 파일: **실패** — `/saved` 저장 타일 `loaded()`에서 60 s 타임아웃(193행). 타일 `<img>`가 PR1의 `srcset`(500w·960w)+`sizes`를 가져 1×1 대체 PNG의 `naturalWidth`가 0으로 떨어지는 문제. GitHub CI도 f283a0d에서 같은 줄로 실패(run 49659887322)했고, PR1 브랜치의 다음 커밋 b7f9b3f("e2e: 오프라인 대체 사진 32px로")가 고쳤습니다. PR3 변경(상세·공개 상세)과 무관.
  - b7f9b3f 판 `photo_smoke.py`(스크래치에 복사, 저장소 파일은 손대지 않음)로 같은 서버에 실행: **PASS** `12 distinct poses, keyboard selection, mirroring, person-relative scale, calibration, photo gallery, attribution, previous/next, saved cover; 서대문형무소역사관 (3 photos)`. 포즈 가이드 `pose-photo-frame`·`chalk-pose`·측정·갤러리 토글·좋아요·이전/다음 모두 통과. `pose-place-photo` 셀렉터는 e2e에서 `reviewed_photos_smoke.py`만 쓰며 `[data-testid=pose-place-photo] img, img[data-testid=pose-place-photo]`로 `<img>` 직접 그리기도 받습니다.
  - 참고: 저장소의 `storage/places.sqlite3`(전체 카탈로그)로 돌리면 후보 장소의 사진 수(DB 317 vs API 306)가 달라 86행에서 먼저 실패합니다. CI 픽스처로 돌려야 함(전과 같은 조건).

## 전·후 비교표 — 로그인 상세(경복궁)

| 조건 | FCP ms | LCP ms (요소) | CLS | 이미지 요청/실패/성공 KB | 대표 사진 요청 순위·초기 우선순위 | 대표 시작→끝 (걸린 시간) | LCP − 대표 시작 | 썸네일 첫 시작 − 대표 시작 | 썸네일 12장 |
|---|---|---|---|---|---|---|---|---|---|
| 모바일 ×3 전 | 5,252 | 11,720 (DIV RN Image 배경) | 0.064 | 13 / 0 / 763 | 1번째 · Low(→High +110 ms) | 5,856 → 11,683 (**5,827**) | 5,864 | **+101** (썸네일 12장이 대표와 함께 출발, 대표가 끝나기 전 12장 모두 완료) | 12/12 Low |
| 모바일 ×3 후 | 6,488 | **10,240** (`IMG pose-place-photo`) | 0.064 | 13 / 0 / 763 | 1번째 · **High** | 7,173 → 10,004 (**2,831**) | **3,067** | **+3,132** (대표 로드 10,008 → 빈 칸 제거 10,292 → 썸네일 요청 10,301) | 12/12 **low**, 12,331~13,109 완료 |
| 모바일 ×3 후(재측정) | 6,552 | 10,260 | 0.065 | 13 / 0 / 763 | 1번째 · High | 7,241 → 10,068 (2,827) | 3,019 | +3,120 | 12/12 low |
| 데스크톱 ×1 전 | 1,272 | 2,664 (DIV) | 0.008 | 13 / 0 / 763 | **13번째** · Low | 1,511 → 2,620 (1,109) | 1,153 | −10 (썸네일이 먼저) | 12/12 Low |
| 데스크톱 ×1 후 | 1,244 | **2,212** (IMG) | 0.008 | 13 / 0 / 763 | **1번째** · High | 1,419 → 2,144 (725) | 793 | **+779** | 12/12 low, 2,417~2,709 완료 |

- 이미지 요청 수 13 = 대표 1 + 썸네일 12, 전·후 같고 실패 0, 전송 763 KB 같음(같은 파일). 썸네일은 미뤄질 뿐 결국 전부 내려오고(`thumb_ok` 12/12, DOM `complete` 12/12) 4초 안전장치 전에 대표 사진 로드로 풀림(모든 run에서 `dom_pending_gone_ms` < 대표 로드 +300 ms).
- 모바일 대표 사진 다운로드가 5.8 s → 2.8 s로 줄어든 것은 대역폭(1.6 Mbps)을 썸네일 531 KB와 나누지 않기 때문. 썸네일 완료는 10.9 s → 13.1 s로 늦어짐(설계 의도).
- FCP가 모바일에서 5.25 s → 6.5 s로 다르게 나온 것은 PR3와 무관한 개발 번들 실행 시간 차이입니다("알아둘 것"). 그래서 "LCP − 대표 사진 요청 시작"(이미지 구간)을 같이 적었고, 이 값이 5.9 s → 3.1 s.

요청 순서 타임라인(후 모바일 run1, `detail-mobile-run1.json` `timeline`; 전은 `../before/README.md`):

```
  7173ms →   9999ms  hero  w=960  High     200   232KB      ← 대표 사진만 먼저 (DOM: 빈 칸 12개 7173 ms부터)
 10301ms →  12560ms  thumb w=330  Low      200    39KB      ← 대표 로드(10008 ms) 뒤 빈 칸 제거(10292 ms) → 썸네일 12장 요청
 10301ms →  12529ms  thumb w=330  Low      200    37KB
 … (12장이 10301~10307 ms 사이 시작, 12331~13109 ms 완료)
 10307ms →  12911ms  thumb w=330  Low      200    51KB
```

데스크톱 run1: 대표 1,419 → 2,144 ms(High) → 빈 칸 제거 2,196 ms → 썸네일 12장 2,198 ms 시작 → 2,417~2,709 ms 완료. LCP 2,212 ms.

## 전·후 비교표 — 공개 상세(경복궁, `/browse/<id>?city=seoul&date=2026-12-16`) 1회

| 조건 | FCP | LCP (요소) | CLS | 이미지 요청/실패/KB | 대표 `<img>` 우선순위 | 대표 시작→끝 | LCP − 대표 시작 |
|---|---|---|---|---|---|---|---|
| 모바일 전 | 6,780 | 10,480 (IMG) | 0.011 | 1 / 0 / 232 | fetchpriority 없음, Low → High(+165 ms) | 7,237 → 10,470 | 3,243 |
| 모바일 후 | 6,476 | **10,148** (IMG) | 0.011 | 1 / 0 / 232 | **`fetchpriority="high"`**, 처음부터 High | 6,913 → 10,129 | 3,235 |
| 데스크톱 전 | 1,240 | 2,132 (IMG) | 0.007 | 1 / 0 / 232 | Low → High(+20 ms) | 1,338 → 2,094 | 794 |
| 데스크톱 후 | 1,220 | **2,124** (IMG) | 0.007 | 1 / 0 / 232 | high, 처음부터 High | 1,315 → 2,087 | 809 |

공개 상세는 이미지가 대표 1장뿐이라 경쟁이 없어 LCP 차이는 측정 오차 안(±0.3 s). 속성은 지시대로 붙었고(`loading=eager decoding=async width=3888 height=2592` 전과 같음), 사진 칸·출처 문구·제목 전과 동일.

## DOM 확인 (`dom-detail-{mobile,desktop}.json`, `dom-public-*.json`, 전·후 자동 대조)

- 대표 사진: `<img data-testid="pose-place-photo" fetchpriority="high" loading="eager" decoding="async" alt="경복궁 대표 사진">`(전: RN Web `DIV aria-label="경복궁 대표 사진"` + 배경 + 숨은 `<img>`). 칸·위치 모바일 (0, 81) 390×293, 데스크톱 (300, 81) 680×440 — 전과 같음. `object-fit: contain`, naturalWidth 960, 같은 960px URL. `pose-photo-frame` 안 글자·버튼 0개, RN `Image` 겹침 없음(`innerImgCount` 0, 이중 요청 없음).
- 썸네일: `[data-testid=place-gallery] img[data-testid=place-photo-image]` 12장, 모두 `fetchpriority="low" loading="lazy" decoding="async"`, src 330px, naturalWidth 330, `contain`, `complete` 12/12. 칸 72×60, 위치(모바일 (41, 680)부터 84 px 간격, 데스크톱 (341, 809)부터)·src·alt("사진 1"…) 전과 **동일**. 로드 끝난 뒤 `gallery-thumbnail-pending` 0개. 버튼 14개(머리 + 썸네일 12 + "+159") 라벨·크기·`aria-pressed` 전과 동일.
- 포즈 가이드: `place-pose-guide` 영역·"스케치로 보는 촬영 팁 · 포즈 12가지" 행 위치((23, 560) 344×52)·접힌 상태 `chalk-pose` 0개·안내 문구 목록이 전과 동일. e2e(b7f9b3f 판)로 펼침·12포즈·좌우 반전·인물 크기 맞추기·키보드 입력 통과.
- 출처(`photo-credit`): 문구 "Mario Sánchez Prada · CC BY-SA 2.0 / 크롭·스케치가 적용된 사진 표시에도 같은 CC BY-SA 이용 조건이 적용됩니다. / 사진 출처 · 사진 이용 조건 · 원본 사진"과 위치((22, 382) 346×104 / (322, 529) 636×86)·링크 3개 위치가 전과 동일. 사진 위에 겹치지 않음.
- 제목 "경복궁 · 포토스팟", h1 1개, 공개 상세 제목 "경복궁 · 서울 종로·북촌 · 포토스팟" 전과 같음. 콘솔 오류·경고 0건(모든 run `console: []`).

## 캡처

- `detail-390.png`, `detail-1280.png`, `public-detail-390.png`, `public-detail-1280.png`: 로드가 끝난 첫 화면. `../before/` 같은 이름과 Pillow `ImageChops.difference`로 비교 → **4장 모두 다른 픽셀 0개**.
- `compare-390.png`, `compare-1280.png`, `compare-public-390.png`, `compare-public-1280.png`: 전(왼쪽)·후(오른쪽) 나란히.
- `detail-390-pending.png`: 후 모바일, 대표 사진 로드 전(7,157 ms) 중간 상태 — 사진 칸은 회색, "사진을 불러오는 중…"(전에도 있던 문구), 갤러리 줄에 72×60 회색 빈 칸 12개(`pending-shot.json`: pending 12, heroLoaded false). `detail-390-hero-loaded.png`: 대표 사진 로드 직후(10,708 ms) — 빈 칸 0, 썸네일 `<img>` 12개 생성됐으나 아직 0장 로드.

## 알아둘 것 (판정과 별개)

- **FCP 차이는 PR3가 아님.** 번들(약 905 KB 압축, 4.75 s에 수신 완료)은 전·후 같은 시각에 끝나는데, 번들 실행 → 첫 fetch까지가 전 상세 run은 0.3 s, 후 run은 1.0 s, 전 공개 상세 run은 1.5 s로 같은 서버 안에서도 흔들립니다(CPU 4배 제한에서 개발 번들 실행 시간). 재측정 3회(`after-rerun/`)도 FCP 6.5 s로 같았으므로 환경 편차로 보고, 비교는 이미지 구간(대표 요청 시작 → LCP)으로 하는 것이 정확합니다. 운영 빌드(압축·최적화 번들)에서는 이 구간이 훨씬 짧습니다.
- 모바일 LCP 10.2 s는 여전히 깁니다. 남은 큰 몫은 번들 수신·실행(~7 s)이고 PR3 범위 밖.
- `/browse/<id>`를 `city`·`date` 없이 열면 전·후 모두 "이 장소를 찾을 수 없어요"(계산 서버 422). PR3와 무관한 기존 동작, 지시서 URL 그대로는 잴 수 없어 e2e와 같은 질의를 붙였습니다.
- PR3 브랜치의 기준 커밋 f283a0d는 GitHub CI(app job)가 `release_smoke.py`·`photo_smoke.py`에서 실패한 커밋입니다. PR1 브랜치는 그 뒤 b7f9b3f(e2e 수정)·b6b9634(썸네일 500 고정)가 더 있으므로, PR3는 PR1 최신 또는 PR1 병합 뒤 main에 올려 CI를 다시 받아야 합니다.

## 실행 명령

```sh
PY=D:/Docu/Code/photospot/.venv/Scripts/python.exe; S=design/perf/2026-12-16-impl/scripts/detail.py; O=design/perf/2026-12-16-impl/pr3/after
# D:\Docu\Code\photospot-perf-detail 에서
$PY -m uvicorn api.preview:app --host 127.0.0.1 --port 8001 --no-access-log &    # PID 39244 (측정용, storage DB)
npm --prefix app run demo -- --port 8081 &                                        # PID 31184
$PY -I -X utf8 $S seed http://localhost:8081 <scratch>/pr3-qa/state-after.json
$PY -I -X utf8 $S detail http://localhost:8081 <scratch>/pr3-qa/state-after.json $O 3 mobile
$PY -I -X utf8 $S detail http://localhost:8081 <scratch>/pr3-qa/state-after.json $O 1 desktop
$PY -I -X utf8 $S public http://localhost:8081 - $O 1 mobile
$PY -I -X utf8 $S public http://localhost:8081 - $O 1 desktop
$PY -I -X utf8 $S pending http://localhost:8081 <scratch>/pr3-qa/state-after.json $O
$PY -I -X utf8 $S detail http://localhost:8081 <scratch>/pr3-qa/state-after.json design/perf/2026-12-16-impl/pr3/after-rerun 3 mobile
# e2e (CI 조건): 8001을 내리고 픽스처 DB로 다시
PLACE_CATALOG_DB=$PWD/artifacts/ci-places.sqlite3 $PY -m scripts.load_catalog_fixture
PLACE_CATALOG_DB=$PWD/artifacts/ci-places.sqlite3 $PY -m uvicorn api.preview:app --host 127.0.0.1 --port 8001 &   # PID 32500
PLACE_CATALOG_DB=$PWD/artifacts/ci-places.sqlite3 $PY app/e2e/photo_smoke.py --offline-images        # 실패(193행, f283a0d 기존 문제)
PLACE_CATALOG_DB=$PWD/artifacts/ci-places.sqlite3 PYTHONPATH=$PWD $PY <scratch>/pr3-qa/e2e-b7f9/app/e2e/photo_smoke.py --offline-images   # b7f9b3f 판: PASS
```

캡처 비교: `<scratch>/pr3-qa/compare.py <before.png> <after.png> <out.png>` (Pillow). 임시 파일(state.json, 로그, 디버그 캡처)은 `C:\Users\user\AppData\Local\Temp\claude\s\101800204901\scratchpad\pr3-qa\`. `artifacts/`(gitignore)에 `ci-places.sqlite3`와 e2e 캡처가 남아 있음.
