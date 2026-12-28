# PR1(카드 사진 폭 500px + srcset) — 고치기 전(before) 기준 측정, 2026-12-16

측정 대상: `D:\Docu\Code\photospot-perf` worktree(브랜치 `perf-audit` = `origin/main` aecc6b2, 코드 변경 없음)를 개발 체험 서버(`npm run demo`, 8081)로 띄운 화면.
스크립트: `design/perf/2026-12-16-impl/scripts/images.py` (12-12 `measure.py`의 seed·throttle·new_context·OBSERVER·COLLECT 재사용). 고친 뒤(after)도 같은 명령으로 재면 됩니다.

조건: 모바일 390×844 DPR2, CPU 4배, 느린 4G(150ms, 1.6Mbps) · 데스크톱 1280×800, CPU 1배, 40ms/10Mbps. run마다 새 컨텍스트·캐시 비움(`Network.setCacheDisabled`). 온보딩 통과 상태(storage state)는 `seed`로 한 번 만들어 넣음. 모바일 3회 중간값, 데스크톱 1회.

## 요약표

| 화면 | 조건 | 이미지 요청 | 실패(400→ORB) | 성공 | 성공 전송 KB (CDP) | LCP ms | CLS | 폭 분포 (실패 / 성공) |
|---|---|---|---|---|---|---|---|---|
| 둘러보기(서울) | 모바일 ×3 | 10 | 5 | 5 | 1,104 | 13,364 | 0.255 | 800px ×5 실패 / 960px ×5 성공 |
| 홈 | 모바일 ×3 | 8 | 4 | 4 | 850 | 11,884 | 0.117 | 800px ×4 실패 / 960px ×4 성공 |
| 저장 | 모바일 ×3 | 4 | 2 | 2 | 474 | 9,332 | 0.011 | 360px ×2 실패 / 960px ×2 성공 |
| 둘러보기(서울) | 데스크톱 ×1 | 22 | 10 | 12 | 2,505 | 3,460 | 0.139 | 800px ×10 실패 / 960px ×10 + 원본 ×2(KTO, 축소판 없음) 성공 |
| 홈 | 데스크톱 ×1 | 20 | 10 | 10 | 2,149 | 3,836 | 0.056 | 800px ×10 실패 / 960px ×10 성공 |
| 저장 | 데스크톱 ×1 | 4 | 2 | 2 | 474 | 2,208 | 0.007 | 360px ×2 실패 / 960px ×2 성공 |

- 세 화면 모두 **요청의 절반이 실패**합니다. 카드마다 ① 800px(저장 화면은 360px) 축소판 요청 → 위키미디어가 `HTTP 400 "Use thumbnail sizes listed on https://w.wiki/GHai"`(본문 text/html) → 브라우저는 이미지 자리에 HTML이 온 것이라 **`net::ERR_BLOCKED_BY_ORB`로 차단**(그래서 페이지 쪽 응답 기록에는 400이 아니라 "실패"로만 남음) → ② `onError`로 960px 원래 URL을 다시 요청. 실패 URL의 실제 HTTP 상태는 스크립트가 별도 fetch로 확인해 `failed_url_http_check`에 적었습니다(전부 400).
- 모바일 LCP는 세 화면 모두 960px 카드 사진(`IMG`)입니다. 요약 JSON `lcp_element` 참고.
- 모바일 둘러보기는 `<img>` 12개 중 첫 화면 근처 5개만 요청됩니다(`loading="lazy"`). 나머지 7개는 스크롤 전까지 요청되지 않습니다. 데스크톱(2열, 뷰포트 넓음)은 12개 전부 요청.
- 데스크톱 둘러보기의 "성공 전송 KB"는 CDP 2,505KB, 리소스 타이밍 1,921KB로 차이가 납니다. KTO 원본 사진 2장(각 ~290KB, `Timing-Allow-Origin` 없음)이 리소스 타이밍에서는 0으로 잡히기 때문이며 CDP 값이 실제 전송량입니다.

## 실패 URL 예 (모바일 둘러보기 run1, 전부 HTTP 400)

- `https://thumb.wikimedia.org/wikipedia/commons/thumb/b/b3/2012-05-11_Gyeongbokgung.jpg/800px-2012-05-11_Gyeongbokgung.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail`
- `https://thumb.wikimedia.org/wikipedia/commons/thumb/b/bf/Folk_Museum_of_Korea.jpg/800px-Folk_Museum_of_Korea.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail`
- `https://thumb.wikimedia.org/wikipedia/commons/thumb/a/aa/Kumho_Museum_of_Art.jpg/800px-Kumho_Museum_of_Art.jpg?utm_source=commons.wikimedia.org&utm_campaign=imageinfo&utm_content=thumbnail`

저장 화면 예: `.../b/b3/2012-05-11_Gyeongbokgung.jpg/360px-2012-05-11_Gyeongbokgung.jpg?...` (360px도 400).

같은 사진의 960px 재요청은 성공: 경복궁 258KB, 금호미술관 300KB, 경회루 158KB, 현대미술관 173KB, 민속박물관 215KB.

## 12-12 보고서 수치와의 비교

| | 12-12 운영 사이트 Lighthouse(모바일 412×823) | 12-12 운영 번들 복사본 Playwright(390×844) | 이번 로컬 개발 서버 Playwright(390×844) |
|---|---|---|---|
| 둘러보기 모바일 이미지 요청 / 실패 / 성공 KB | 19 / 9 / 2,190 | 10 / 5 / 1,096 | 10 / 5 / 1,104 |
| 둘러보기 데스크톱 | 22 / 10 / 2,507 | — | 22 / 10 / 2,505 |

- 보고서 3절의 "19건 중 9건 실패, 2,190KB"는 **운영 사이트 Lighthouse 모바일** 값입니다. Lighthouse는 뷰포트가 412×823이고 네트워크 제한을 실제가 아니라 계산으로 적용해 페이지가 실제로는 빠르게 내려오므로, 지연 로딩되는 카드 사진이 더 많이(10장, KTO 원본 1장 포함) 요청됩니다.
- 같은 12-12 산출물 안의 Playwright 측정(운영 번들 복사본)은 10 / 5 / 1,096KB로 **이번 값과 같습니다**. 데스크톱도 운영 Lighthouse와 이번 로컬이 22 / 10 / 2,50xKB로 같습니다. 즉 사진 요청 패턴(실패 비율 50%, 960px 재요청, 장당 크기)은 개발 번들·운영 번들·운영 사이트에서 동일하고, 차이는 측정 도구의 뷰포트·지연 로딩 범위 때문입니다.
- 개발 서버라 JS 번들·FCP는 운영과 다릅니다(FCP 모바일 ~5.2초 vs 운영 번들 복사본). 전·후 비교는 **같은 이 스크립트·같은 개발 서버**로 하고, 이미지 요청 수·실패 수·전송 KB·폭 분포를 봅니다. LCP는 같은 조건끼리만 비교합니다.

## 산출물

- `summary-images-mobile.json`, `summary-images-desktop.json` — 화면별 중간값(image_requests, image_failed, image_ok, image_transferKB, lcp, cls, widths_ok_total, widths_failed_total, failed_url_examples, failed_url_http_check)
- `<label>-mobile-run{1..3}.json`, `<label>-desktop-run1.json` — run별 전체 기록(images: URL·status·bytes·failed 사유, imgElements, resources, shifts)
- `browse-390.png`, `home-390.png`, `saved-390.png` — 모바일 첫 화면 캡처(카드 사진이 다 뜬 뒤)
- `browse-1280.png`, `home-1280.png`, `saved-1280.png` — 데스크톱 첫 화면 캡처

## 실행 명령 (고친 뒤 재측정도 같음)

```sh
# 0) 포트 확인 (둘 다 비어 있어야 함)
netstat -ano | findstr ":8081 :8001"

# 1) 계산 서버 (worktree에 .venv가 없으면 photospot의 .venv 사용)
cd /d/Docu/Code/<worktree> && /d/Docu/Code/photospot/.venv/Scripts/python.exe -m uvicorn api.preview:app --host 127.0.0.1 --port 8001 --no-access-log
#    http://localhost:8001/health 가 "mode":"personal-preview" 이면 준비

# 2) 화면 서버 (반드시 8081, 계산 서버 CORS)
cd /d/Docu/Code/<worktree> && npm --prefix app run demo -- --port 8081

# 3) 온보딩 통과 상태 저장 (한 번)
PY=/d/Docu/Code/photospot/.venv/Scripts/python.exe
S=design/perf/2026-12-16-impl/scripts/images.py
$PY -I -X utf8 $S seed http://localhost:8081 <scratch>/state.json

# 4) 측정: 모바일 3회, 데스크톱 1회
$PY -I -X utf8 $S http://localhost:8081 <scratch>/state.json design/perf/2026-12-16-impl/pr1/<before|after> 3 mobile
$PY -I -X utf8 $S http://localhost:8081 <scratch>/state.json design/perf/2026-12-16-impl/pr1/<before|after> 1 desktop

# 5) 서버 내리기: netstat -ano 로 PID 확인 후 taskkill /PID <pid> /T /F, 다시 netstat 로 비었는지 확인
```

이번 측정에서 띄웠다가 내린 서버: uvicorn PID 15808(부모 41400), expo PID 7856(부모 33184·32136·47156). 종료 뒤 `netstat`에 8081·8001 없음 확인.
