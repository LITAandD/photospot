# PR1 (나) 수정 — 휴대폰 카드 사진 500px 고정(srcset 없음) 측정·검수, 2026-12-16

**판정: 통과.** 카드(홈·둘러보기)·저장 타일 `<img>`에 `srcset`·`sizes`가 붙지 않고 `currentSrc`가 전부 `/500px-` 썸네일. 이미지 실패(4xx·ORB) 0건. 상세 대표 사진(960px, srcset 없음)·가공 금지 사진(KTO 원본·contain)·갤러리 썸네일(330px·srcset 없음)은 (가)와 같음. 데스크톱은 (가)와 같은 500w. 배치·문구·출처 표시 동일. typecheck·test 통과.

측정 대상: `D:\Docu\Code\photospot-perf-impl` (perf-a-photo-width, b7f9b3f 위 미커밋 5개 파일). 조건은 `before/`·`after/`와 같음(`scripts/images.py`: 모바일 390×844 DPR2 CPU4× 느린4G 3회 중간값, 데스크톱 1280×800 1회; `scripts/dom-check.py`). 서버는 이 폴더에 `.venv`가 없어 `D:\Docu\Code\photospot\.venv\Scripts`를 PATH 앞에 두고 띄움(코드·DB는 모두 이 폴더 것, `/health` catalog_version 2026-10-08).

## 범위·검사

- `git status --short`: 변경 파일은 `app/app/saved.tsx`, `app/scripts/test-place-photo.cjs`, `app/scripts/test-usability.cjs`, `app/src/components/place-photo.tsx`, `app/src/components/place-recommendation.tsx` 5개뿐(그 외 untracked는 `design/perf/` 캡처). `ui.tsx`·`theme.ts`·`login.tsx`·`public/policies`·`vercel.json`·`security/`·`migrations/`·`package.json` 변경 0줄. 새 패키지 없음.
- `git diff app/scripts/`: `-` 줄에 assert 없음. 추가만 — `test-place-photo.cjs` 4+15 단언(`thumbnailSrcSet` 4번째 인자 maxWidth 500/960/undefined, PlacePhoto maxThumbWidth 500 카드·타일 srcset/sizes undefined), `test-usability.cjs` 1 단언(카드 `maxThumbWidth` 500).
- 코드 변경: `thumbnailSrcSet(url, width, originalWidth?, maxWidth?)`에 `if (maxWidth && candidateWidth > maxWidth) break;` 한 줄, `PlacePhoto` prop `maxThumbWidth` 추가해 넘김, 카드·타일 호출에 `maxThumbWidth={500}`. 상세 대표 사진·갤러리·가공 금지 분기는 손대지 않음.
- `npm --prefix app run typecheck` exit 0 · `npm --prefix app test` exit 0.

## 전 / (가) / (나) 비교표 (모바일 390 DPR2 ×3 중간값; 전송 KB는 CDP encodedDataLength 합)

| 화면 | 이미지 요청 | 실패 | 성공 전송 KB | LCP ms | CLS | 브라우저가 고른 폭 |
|---|---|---|---|---|---|---|
| 둘러보기(서울) | 10 / 5 / **5** | 5 / 0 / **0** | 1,104 / 995 / **327** | 13,364 / 12,812 / **9,836** | 0.255 / 0.255 / 0.255 | 800실패+960 / 960w×4·500×1 / **500 ×5** |
| 홈 | 8 / 4 / **4** | 4 / 0 / **0** | 850 / 850 / **263** | 11,884 / 11,992 / **9,484** | 0.117 / 0.117 / 0.117 | 800실패+960 / 960w×4 / **500 ×4** |
| 저장 | 4 / 2 / **2** | 2 / 0 / **0** | 474 / 135 / **135** | 9,332 / 7,768 / 8,076 | 0.011 / 0.011 / 0.011 | 360실패+960 / 500w×2 / **500 ×2** |

데스크톱 1280 ×1 (전 / (가) / (나)):

| 화면 | 요청 | 실패 | 전송 KB | LCP ms | 고른 폭 |
|---|---|---|---|---|---|
| 둘러보기 | 22 / 12 / **12** | 10 / 0 / **0** | 2,505 / 1,209 / 644* | 3,460 / 2,072 / 2,180 | 960+원본 / 500w×11+KTO원본 / **500 ×11 + KTO 원본** |
| 홈 | 20 / 10 / **10** | 10 / 0 / **0** | 2,149 / 670 / **670** | 3,836 / 2,996 / 2,212 | 960 / 500w×10 / **500 ×10** |
| 저장 | 4 / 2 / **2** | 2 / 0 / **0** | 474 / 135 / **135** | 2,208 / 1,960 / 1,700 | 960 / 500w×2 / **500 ×2** |

- \* 데스크톱 둘러보기 644KB는 KTO 원본(백인제가옥 `tong.visitkorea.or.kr`, (가) 579KB)이 이번 run에서 CDP encodedDataLength 0으로 잡힌 측정 편차. 위키미디어 500px 11장은 (가)와 바이트 단위로 같음(예 경복궁 82,362→82,363B). KTO 사진 자체는 이번 수정과 무관(srcset 없음·원본). 644+579≈1,223 ≈ (가) 1,209.
- 모바일 (나)의 저장 LCP 8,076 vs (가) 7,768은 같은 파일(500px ×2, 135KB)을 받는 run 편차.
- 실패·`failed_url_http_check` 모든 run에서 비어 있음(`summary-images-*.json`, `*-run*.json`).

## DOM 확인 (`after-na/dom-check.json`, 모바일 DPR2·데스크톱)

- 둘러보기 카드 12·홈 카드 30·저장 타일 2 (모바일·데스크톱 각각): `srcset` 속성 있는 `<img>` **0개**, `sizes` 속성 0개. `currentSrc`는 가공 금지 1장을 뺀 전부 `/500px-`. 예: 둘러보기 첫 카드(경복궁) `src=https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b3/2012-05-11_Gyeongbokgung.jpg/500px-2012-05-11_Gyeongbokgung.jpg?…`, `srcset=null`, `sizes=null`, `currentSrc`=같은 URL, naturalWidth 500, 칸 344×220 cover.
- 가공 금지 사진(둘러보기 백인제가옥, KTO 원본 940×627): `srcset` 없음, `object-fit: contain`, 원본 URL 그대로 — (가)와 같음.
- 상세(`/place/3e425403-…`): 대표 사진 `<img>`(testid 없음, 390×293 / 680×440) `src` 960px, `srcset` 없음 — (가)와 같음(별도 확인 스크립트 `imgs-all.py`로 `document.images` 전체 13장 점검, srcset 있는 것 0). 갤러리 썸네일 12장 72×60: 330px, contain, srcset 없음, 실패 0.
- 이미지 응답 4xx·ORB·requestfailed: 8개 화면×폼 모두 `failed_responses: []`.

## 캡처 비교 (`after/`(가) vs `after-na/`(나), PIL 픽셀 diff)

| 파일 | 결과 |
|---|---|
| `browse-390.png` | 다른 픽셀은 y 784–1223 ×x 46–734(DPR2 px) = CSS (23,392)–(367,612) = 첫 카드 사진 칸 안에만. 문구·출처·배치 영역 차이 0 |
| `home-390.png` | 다른 곳은 y 686–1125, 1354–1687 = 첫·둘째 카드 사진 칸(CSS 343–563, 677–) 안에만 |
| `saved-390.png` | **픽셀 동일** |
| `browse-1280.png` / `home-1280.png` | 사진 칸 안 미세 차이(diff 비율 0.000), 그 외 동일 |
| `saved-1280.png` | 픽셀 동일 |
| `sharpness-390.png` | 둘러보기 첫 카드 사진(경복궁) 2배 확대(nearest) 나란히: 왼쪽 (가) 960w, 오른쪽 (나) 500px. 눈으로는 구분이 어렵고 가장자리가 아주 조금 부드러움 |

## 알아둘 것 (판정과 별개)

- DPR 2 휴대폰에서 (가) 대비 전송량 둘러보기 995→327KB(−67%), 홈 850→263KB(−69%), LCP 12.8→9.8초·12.0→9.5초(느린 4G 모의). 12-12 보고서의 "500px만 받는 경우" 추정치와 같은 수준(`after-dpr1/` 327KB·9.7초).
- 맞바꾼 것: DPR 2~3 휴대폰 카드 사진의 실제 해상도가 칸 폭 344px의 2배(688px) 대신 500px(1.45배). `sharpness-390.png` 참고.

## 실행 명령

```sh
# 폴더 D:\Docu\Code\photospot-perf-impl, PY=D:\Docu\Code\photospot\.venv\Scripts\python.exe, S=design/perf/2026-12-16-impl/scripts
PATH="D:/Docu/Code/photospot/.venv/Scripts:$PATH" npm --prefix app run demo -- --port 8081   # 백그라운드
$PY -I -X utf8 $S/images.py seed http://localhost:8081 <scratch>/pr1-na/state.json
$PY -I -X utf8 $S/images.py http://localhost:8081 <scratch>/pr1-na/state.json design/perf/2026-12-16-impl/pr1/after-na 3 mobile
$PY -I -X utf8 $S/images.py http://localhost:8081 <scratch>/pr1-na/state.json design/perf/2026-12-16-impl/pr1/after-na 1 desktop
$PY -I -X utf8 $S/dom-check.py http://localhost:8081 <scratch>/pr1-na/state.json design/perf/2026-12-16-impl/pr1/after-na/dom-check.json
```

띄웠다가 내린 서버: expo 8081 PID 55816(자식 34376), uvicorn 8001 PID 25856. 종료 뒤 `netstat -ano | findstr ":8081 :8001"`에 LISTENING 없음 확인.
