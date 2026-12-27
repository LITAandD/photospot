# 홈 Plus 안내 숨김 · '정합도 판단 기준'의 J/P 문구 (2026-12-27)

#104에서 이어진 두 가지입니다. 점수 값·배점·정렬은 바꾸지 않았습니다. 비교 그림은 휴대폰 폭 390px입니다.

## 1. 홈 '촬영일 · 반경' 칸의 Plus 안내 — `compare-home-when.png`

배포한 웹에서는 "Plus 살펴보기" 버튼을 구분선·제목("Plus · 더 세밀하게 찾기")·설명("사진·정합도 추가 필터와 광고 없는 추천을 이용해 보세요.")과 함께 숨깁니다. 버튼만 빼면 누를 곳 없는 홍보 문구가 남기 때문입니다.

| | 배포한 웹 | PC 체험 (`npm run demo`) | 설치형 앱 |
|---|---|---|---|
| Plus 안내 | 숨김 | 그대로 | 그대로 |
| Plus 이용자의 필터 (사진 있는 장소만 · 최소 정합도) | 그대로 | 그대로 | 그대로 |

구분은 설정 메뉴와 같은 `PUBLIC_WEB`(`app/src/api.web.ts`)입니다.

| 폭 | 펼친 칸 높이 전 → 후 | 마지막 글과 칸 아래 테두리 사이 (칸 안쪽 여백 14px) |
|---|---|---|
| 390px | 591 → 448px | 14px |
| 320px | 633 → 469px | 14px |
| 1280px | 466 → 323px | 14px |

## 2. '정합도 판단 기준'의 J/P — `compare-home-guide.png`, `compare-detail-guide.png`

홈의 '추천 기준 보기'와 장소 상세가 같은 문구를 씁니다. 서버가 아니라 `app/src/components/score-explanation.tsx`에 있습니다.

| 전 | 후 |
|---|---|
| J/P 검토안: 일정 확정 가능성 / 방문 자유도. 예약 조건·운영시간·자유 관람 근거를 갖춘 뒤 도입할 항목으로, 현재 점수에는 포함하지 않아요. | J/P: 일정 확정 / 자유 방문 취향이에요. 아직 추천 점수에는 반영하지 않아요. |

## 배포한 웹에서 숨긴 세 화면으로 가는 다른 입구

`/support`, `/accounts`, `/admin`으로 가는 **버튼·링크**는 설정과 홈에만 있었고 이제 배포한 웹에서는 둘 다 숨깁니다. 코드에 `'/support'`처럼 주소를 적은 버튼이 다른 화면에 새로 생기면 `app/scripts/test-settings-menus.cjs`가 알립니다(주소를 조합해 만드는 이동은 잡지 못합니다).

버튼이 아닌 길은 남아 있고, 이번에 고치지 않았습니다.

- 프로필이 없는 사람이 `/support`나 `/accounts` 주소를 직접 열면 로그인으로 가고, 온보딩을 마치면 처음 연 그 화면으로 갑니다 (`app/src/state/auth-session.ts`). `/admin`은 해당하지 않습니다.
- 프로필이 있으면 세 주소 모두 직접 열립니다.
- `robots.txt`는 `/admin`과 `/accounts`를 막지만 `/support`는 막지 않습니다. 사이트맵에는 셋 다 없습니다.

## 다시 재는 방법

```sh
python design/mockups/2026-12-27-plus-jp-copy/capture.py after <캡처 폴더> http://127.0.0.1:8084
python design/mockups/2026-12-27-plus-jp-copy/compose.py <캡처 폴더> design/mockups/2026-12-27-plus-jp-copy
```
