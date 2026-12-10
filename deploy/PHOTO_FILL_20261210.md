# 대표사진 연결 확대 2단계 (2026-12-10)

12월 8일 조사([총괄 보고 2026-12-08])에서 활성 10,022곳 중 사진 연결 203곳(2.0%)을 확인한 뒤, 요청자가 고른 안 A+B+C(공공누리 제3유형 수용 포함)를 이 브랜치에서 구현했다. 기준 `origin/main` `0fa4b6e`.

## 바뀐 것

| 구분 | 내용 | 위치 |
|---|---|---|
| A. 2차 검수 9곳 반영 | PR #28의 승인 명단을 최신 스냅샷에 적용. 등록값을 `reviewed:manifest`로 바꿔 커먼즈 재수집이 지우지 않게 보호 | `deploy/photo-round2/`, `scripts/stage_round2_photos.py`, `pipeline/catalog_photos.py` |
| B-1. 부산관광아카이브 15곳 | 두 차례 53개 자료 페이지 확인 → 제1유형 36 → 공간·지점 검수 통과 15 | `deploy/photo-round3/` |
| B-3. 관광공사 국문 관광정보 23곳 | 200곳 조회 → 검색 결과 30곳 → 1·3유형 사진 26곳 → 검수 통과 24곳 → 반입 23곳(카페 5) | `deploy/photo-round4-kto/` |
| B-2. 제3유형 수용 | 관광공사 검수 명단이 제3유형(출처표시·변경금지)을 받되 리사이즈·크롭·색상/형태 분석을 모두 미허용으로 기록해야 통과. 화면은 원본 그대로, 크롭·포즈 스케치 없음(기존 CC BY-ND 처리와 동일) | `pipeline/tourism_photos.py`, `scripts/stage_round2_photos.py`, `tests/test_tourism_photos.py`, `tests/test_round2_photo_stage.py` |
| C-1. 운영자 제출 반입 경로 | 제출 사진을 저장소 안 `catalog/photos/owner/`에 해시 이름으로 두고 `/preview/photos/owner/<파일>`로 같은 출처에서 제공. 허용 7항목을 기록하고 전부 허용/전부 미허용만 받음 | `pipeline/owner_photos.py`, `pipeline/data/owner_photos.json`, `api/preview.py`, `pipeline/photo_permissions.py`, `client/src/photo-license.ts`, `tests/test_owner_photos.py`, `deploy/PHOTO_OWNER_SUBMISSION_FORM.md` |
| 스냅샷 | `catalog/places.sqlite3`에 47행 추가(6,901 → 6,948), 기존 행 변경 없음. manifest 갱신 | `catalog/` |

사진 보유 장소: **203 → 250곳** (공개 필터 기준: 203 + 아카이브·커먼즈 24 + 관광공사 23). 추천 점수·정렬, 사주 계산, 동의·약관 문구, `vercel.json`, `security/`, `migrations/`는 건드리지 않았다. 새 외부 패키지 없음.

## 확인한 방법

- `python -m pytest tests -q`: 970 passed, 85 skipped (브랜치 기준 2회 실행. 처음 실행 때 스냅샷을 직접 연 평가 스크립트와 새 테스트가 색인을 만들어 manifest 검사가 실패했고, 테스트에 `PLACE_CATALOG_DB`를 임시 DB로 고정해 해결).
- `npm --prefix client test` 26건, `npm --prefix app run typecheck`, `npm --prefix app test` 통과.
- 로컬 API 평가(출발 권역 17곳 × 30곳, 겨울 프로필 1개): 대표사진 145 → 158 → 관광공사 반영 후 **177/465** (강릉 2개 권역 각 10/30, 제주시 9/30, 성수 13, 강남 9). 카페 목록 32 → 39/433. 둘러보기 12장 중 사진: 서울 12, 부산 12, 강릉 12, 제주 12. 부산 4개 권역 각 +2, 강릉 2개 권역 각 +2, 제주시 +1. 둘러보기 12장 중 사진: 서울 12→12, 부산 8→12, 강릉 6→8, 제주 4→5. 추천 30곳은 점수순이라 사진을 넣어도 순위가 바뀌지 않으며, 1차 조사 대상이던 관광지 다수(흰여울·40계단 등)는 겨울 상위 30에 들지 않아 2차로 상위 목록의 공원·산을 추가로 찾았다.
- 웹 체험(`npm --prefix app run demo -- --port 8081`, 스냅샷 사본) 390px 상세 화면 캡처: 총괄 폴더 `보고/captures/2026-12-10/`.

## 아직 못 한 것

- 관광공사 API 수집(B의 나머지): 요청자의 API 키를 받지 못해 실행하지 않았다. 키는 `TOURAPI_KEY` 환경변수로 수집 명령에만 넘긴다(`scripts/probe_tourism_photos.py`).
- 운영자 제출 접수(C-1): 운영 주체·문의처·보관 기간·삭제 기한 문구와 이용 조건 페이지(`app/public/policies/owner-photos.html`)가 정해지기 전까지 접수를 열지 않는다. 반입 명령은 그 페이지가 없으면 멈춘다.
- 카페 블로그 CC 사진(C-3): 서울 카페 31곳의 블로그 글 30건을 확인했고 상업 이용이 가능한 CCL은 1건(성수 젠젠, CC BY-SA 2.0 KR)이었다. 블로그 기본값은 비영리였고 글 안에 지인이 찍은 사진이 섞여 있어 보류했다. 모바일 화면에는 CCL이 표시되지 않으므로 데스크톱 글 주소로만 확인해야 한다.
- 방문자 사진의 대표사진 승격(C-2): 정책 변경이라 보류.
- 실제 기기(Android·iOS) 확인, 운영 배포.

## 알아둘 점

- 현재 `scripts/export_catalog.py`로 다시 내보내면 스타벅스 공식 사진 27행과 변경 금지 사진의 분석 결과 11행이 빠진다(재사용 허락 필터). 이번에는 내보내기를 다시 돌리지 않고 승인 명단만 사본에 더해 스냅샷을 교체했다.
- `PLACE_CATALOG_DB`를 스냅샷 자체에 지정하면 API가 색인을 만들어 파일이 바뀐다. 데모·평가는 항상 사본을 가리킨다.

[총괄 보고 2026-12-08]: ../../Claude/보고/사진연결-조사-2026-12-08.md
