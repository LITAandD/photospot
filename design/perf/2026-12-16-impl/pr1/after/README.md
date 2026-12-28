# PR1(카드 사진 폭 500px + srcset) — 고친 뒤(after) 측정과 검수, 2026-12-16

**판정: 통과** (지시서 기준: 이미지 실패 0건, DPR 2에서 960w·DPR 1에서 500w 선택, 가공 금지 사진 contain·srcset 없음, 갤러리 썸네일 330px·srcset 없음, 배치·출처 동일, 검사 통과). 아래 "알아둘 것"에 DPR 2 휴대폰에서는 전송량·LCP가 거의 그대로라는 점을 적었습니다 — 설계대로지만 요청자가 알고 고를 사항입니다.

측정 대상: `D:\Docu\Code\photospot-perf-impl` (perf-a-photo-width, 미커밋 변경 7개 파일). 서버·화면 모두 이 폴더의 코드. 스크립트·조건은 before와 같음(`scripts/images.py`, 모바일 390×844 DPR2 CPU4× 느린4G 3회 중간값 / 데스크톱 1280×800 1회). `after-dpr1/`은 모바일에서 DPR만 1로 바꾼 1회(`--dpr 1`).

## 범위·검사

- `git status`: 변경 파일은 지시서의 7개 + 제 `design/perf/`뿐. 검사 파일 diff: `test-place-photo.cjs`·`test_catalog_media.py`의 320px→330px 기대값 4곳(각 2곳; 올림 규칙의 결과), `test-usability.cjs`의 800→500 1곳과 sizes 단언 추가. 지워지거나 느슨해진 단언 없음. 그 외는 전부 추가.
- `npm --prefix app run typecheck` 통과(exit 0) · `npm --prefix app test` 통과(exit 0) · `pytest tests -q` 974 passed, 85 skipped (1분 44초).
- 참고: impl 폴더의 `storage/places.sqlite3`가 57KB 빈 파일(gitignore 대상, 검사 실행 중 생긴 것으로 보임)이라 계산 서버가 `catalog_version: null`을 줬습니다. 그 파일을 스크래치로 옮기고(`…\scratchpad\impl-storage-places-stub.sqlite3`) `catalog/places.sqlite3`를 복사한 뒤 서버를 다시 띄웠습니다(start-demo.cjs가 파일이 없을 때 하는 일과 같음). 저장소 추적 파일은 건드리지 않았습니다.

## 전·후 비교표 (성공 전송 KB는 CDP encodedDataLength 합)

| 화면 | 조건 | 이미지 요청 전→후 | 실패 전→후 | 성공 전→후 | 성공 전송 KB 전→후 | LCP ms 전→후 | CLS 전→후 | 브라우저가 고른 폭(요청 URL) 전→후 |
|---|---|---|---|---|---|---|---|---|
| 둘러보기(서울) | 모바일 DPR2 ×3 | 10 → **5** | 5 → **0** | 5 → 5 | 1,104 → 995 | 13,364 → 12,812 | 0.255 → 0.255 | 800 실패+960 → **960w ×4, 500 ×1**(경회루: 원본이 작아 후보 500뿐) |
| 홈 | 모바일 DPR2 ×3 | 8 → **4** | 4 → **0** | 4 → 4 | 850 → 850 | 11,884 → 11,992 | 0.117 → 0.117 | 800 실패+960 → **960w ×4** |
| 저장 | 모바일 DPR2 ×3 | 4 → **2** | 2 → **0** | 2 → 2 | 474 → **135** | 9,332 → **7,768** | 0.011 → 0.011 | 360 실패+960 → **500w ×2**(타일 167px×2=334 ≤ 500) |
| 둘러보기(서울) | 데스크톱 ×1 | 22 → **12** | 10 → **0** | 12 → 12 | 2,505 → **1,209** | 3,460 → **2,072** | 0.139 → 0.163 | 800 실패+960 ×10+원본 ×2 → **500w ×11 + KTO 원본 ×1**(565KB, contain) |
| 홈 | 데스크톱 ×1 | 20 → **10** | 10 → **0** | 10 → 10 | 2,149 → **670** | 3,836 → **2,996** | 0.056 → 0.047 | 800 실패+960 ×10 → **500w ×10** |
| 저장 | 데스크톱 ×1 | 4 → **2** | 2 → **0** | 2 → 2 | 474 → **135** | 2,208 → **1,960** | 0.007 → 0.007 | 360 실패+960 → **500w ×2** |

- 실패(4xx·ERR_BLOCKED_BY_ORB) **0건**, 모든 run에서 `failed_url_http_check`가 비어 있음(`summary-images-*.json`).
- 데스크톱 둘러보기 before의 "원본 ×2" 중 하나(서울교육박물관, upload.wikimedia 원본 155KB)는 원본 폭이 800 이하라 전에는 원본을 받았고, 지금은 500px 썸네일(95KB)을 받습니다. KTO 원본(백인제가옥 940×627, 565KB)은 전과 같이 원본.
- 네트워크 로그와 DOM의 `currentSrc`가 일치: DPR 2 카드는 960w, DPR 1·데스크톱·저장 타일은 500w.

### 모바일 DPR 1 변형 (`after-dpr1/`, 1회)

| 화면 | 요청 | 실패 | 성공 전송 KB | LCP ms | 고른 폭 |
|---|---|---|---|---|---|
| 둘러보기 | 5 | 0 | **327** (before 1,104) | **9,656** (before 13,364) | 500w ×5 |
| 홈 | 4 | 0 | **263** (before 850) | **9,408** (before 11,884) | 500w ×4 |
| 저장 | 2 | 0 | 135 | 7,752 | 500w ×2 |

## DOM 확인 (`scripts/dom-check.py` → `after/dom-check.json`, `after-dpr1/dom-check-dpr1.json`)

- 둘러보기·홈 카드 `img[data-testid=place-photo-image]`: `srcset="…/500px-… 500w, …/960px-… 960w"`, `sizes` 1열 `calc(100vw - 44px)`(실제 칸 344px), 2열 `(min-width: 680px) 309px, calc((100vw - 44px) * 0.485)`(실제 306px). 1280w 후보는 카탈로그 URL이 960px 썸네일이라 합쳐져 없음(설계대로).
- 저장 타일: `srcset` 500w·960w, `sizes="(min-width: 680px) 312px, calc((100vw - 56px) / 2)"`(실제 모바일 167px, 데스크톱 312px).
- srcset이 없는 카드: 원본 폭이 작아 후보가 500 하나뿐인 사진(경회루 500×332, 서울교육박물관, 안산, 서울광장, 남산서울타워) — `src`는 500px, 실패 없음. 설계대로(원본 폭 이상 후보 제외).
- 가공 금지 사진(둘러보기 백인제가옥, `tong.visitkorea.or.kr` 원본 940×627): `srcset` 없음, `object-fit: contain`, `border-radius: 0px`(부모도 0px), 원본 URL 그대로. 모바일·데스크톱 동일.
- 상세(`/place/3e425403-…`) 갤러리 썸네일 12장(72×60px 칸): `srcset` 없음, 요청 폭 330px, `contain`, 실패 0. 대표 사진은 960px(전과 같음).
- DPR 1에서는 모든 카드·타일이 500w를 고름(`dom-check-dpr1.json`).

## 캡처 비교 (`before/` vs `after/`, 같은 화면·같은 시점)

`browse-390.png`·`home-390.png`·`saved-390.png`·`browse-1280.png`·`home-1280.png`·`saved-1280.png` 6쌍 모두: 카드 배치·크기·순서·문구·출처 표시(저장 화면 "Mario Sánchez Prada · CC BY-SA 2.0" 등) 동일, 사진이 잘리거나 겹친 곳 없음. 육안으로 선명도 차이는 없음(DPR 2 모바일은 전과 같은 960px, 데스크톱은 306px 칸에 500px). 가공 금지 사진은 첫 화면 캡처 범위 밖이라 DOM으로 확인.

## 알아둘 것 (판정과 별개, 요청자가 고를 사항)

- **DPR 2 휴대폰에서는 전송량·LCP가 거의 그대로입니다.** 카드 칸 344px × DPR 2 = 688 > 500이라 브라우저가 960w를 고르고, 이는 before의 960px 재요청과 같은 파일입니다(둘러보기 1,104→995KB, 홈 850→850KB, LCP 13.4→12.8초·11.9→12.0초). 줄어든 것은 실패 요청(−5·−4건)과 그만큼의 왕복뿐입니다. 12-12 보고서의 "둘러보기 2,190→약 850KB, LCP 12→6~7초" 추정은 500px만 받는 경우(DPR 1 또는 srcset 없이 500 고정)에 해당합니다 — 이번 DPR 1 변형(327KB·9.7초)이 그에 가깝습니다.
- 실제 효과가 큰 곳: 데스크톱(둘러보기 2,505→1,209KB·LCP 3.5→2.1초, 홈 2,149→670KB·3.8→3.0초), 저장 화면(474→135KB), DPR 1 기기.
- DPR 2에서도 줄이려면 srcset 후보를 500w까지로 제한하거나(선명도 1.45배 → 1.0배) sizes를 더 작게 쓰는 선택이 있는데, 이는 사진 선명도와 맞바꾸는 결정이라 요청자 몫입니다.

## 실행 명령

before README의 명령과 같고, 폴더만 `photospot-perf-impl`·출력 `pr1/after`. 추가:

```sh
$PY -I -X utf8 $S http://localhost:8081 <scratch>/state.json design/perf/2026-12-16-impl/pr1/after-dpr1 1 mobile --dpr 1
$PY -I -X utf8 design/perf/2026-12-16-impl/scripts/dom-check.py http://localhost:8081 <scratch>/state.json design/perf/2026-12-16-impl/pr1/after/dom-check.json
$PY -I -X utf8 design/perf/2026-12-16-impl/scripts/dom-check.py http://localhost:8081 <scratch>/state.json design/perf/2026-12-16-impl/pr1/after-dpr1/dom-check-dpr1.json --dpr 1
```

띄웠다가 내린 서버: uvicorn 8001(처음 PID 51944, DB 교체 뒤 41904), expo 8081. 종료 뒤 `netstat`에 8081·8001 없음 확인.
