# 포토스팟 미연결 대표사진 3차 검수 (부산관광아카이브)

2026-12-10, `origin/main` `0fa4b6e` 기준. 2차 검수([photo-round2](../photo-round2/README.md))의 승인 9곳을 먼저 스냅샷에 반영한 뒤, 부산관광아카이브에서 두 차례에 걸쳐 15곳을 추가해 **활성 10,022곳 중 227곳 연결(2.3%)** 이 됐다. 카탈로그 스냅샷(`catalog/places.sqlite3`)은 승인 명단 24행만 늘고 기존 행은 모두 그대로다.

## 조사 범위와 판정

1차: 부산 출발 권역 5곳(해운대·광안리·남포·영도·송정)에서 추천에 노출되지만 사진이 없는 관광·문화 장소 30곳을 아카이브 통합검색으로 찾고 33개 자료 페이지를 열었다. 2차: 같은 권역의 실제 추천 상위 30곳 목록(겨울 기준, 공원·산이 많음)에서 사진 없는 20곳을 골라 20개 자료 페이지를 더 열었다. 자료별 공공누리 유형·제작자·발행자·생산일자·주소는 [candidates.json](candidates.json)에 그대로 적었다. 이미지는 공개 표시본(`_m.png`, 1400px)을 내려받아 눈으로 검수했다.

|단계|자료 수|기준|
|---|---:|---|
|페이지 확인|53|자료유형 이미지/사진, 공공누리 유형 표기 확인|
|제1유형|36|제2·4유형 15건(영도구 문화관광과 일괄 등록분, BIFF, 북항, 오륙도 일부 등)과 미표시 1건, 중복 1건 제외|
|공간·구도 통과|15|드론 조감 10건, 야간 조감 1건, 인물 중심 4건, 번호판 클로즈업 1건, 검은 여백 파일 1건, 이미 사진이 있는 장소 2건, 지점 불일치 보류 2건, 같은 장소 중복 1건 제외|

제3유형 자료는 한 건도 없었다. 제3유형을 받는 코드 경로(`pipeline/tourism_photos.py`, `scripts/stage_round2_photos.py`)는 이번에 준비했고 관광공사 사진 수집 때 쓴다.

### 채택한 15장

|지점|자료|제작자·발행자|비고|
|---|---|---|---|
|흰여울문화마을|METADATA006081|부산광역시|전망 테라스, 인물 없음|
|40계단문화관광 테마거리|METADATA004736|부산관광 시민사진기자 권기학·부산광역시|계단 아래 광장|
|해운대 영화의 거리|METADATA004277|(주)써머트리, 이음미디어(주)·부산광역시, 부산관광공사|조형물과 산책로, 보행자 원거리|
|해월전망대|METADATA019046|써머트리, 신경민·부산광역시 관광정책과|2025-11 촬영, 방문객 원거리|
|Busan X the SKY|METADATA009717|하이픈그룹·부산관광공사 글로벌마케팅팀|라운지 실내|
|동생말 전망대|METADATA003361|김수도(공모전 입선)·부산광역시|포토존 조형물과 광안대교|
|이기대해안산책로|METADATA010101|하이픈그룹·부산관광공사 글로벌마케팅팀|해안 산책로 난간 길|
|경성대 문화골목|METADATA001159|(주)써머트리·부산광역시, 부산관광공사|골목 안쪽|
|영도해녀문화전시관|METADATA015599|하이픈그룹·부산관광공사 글로벌마케팅팀|상설 전시실, 마네킹만|
|다대포해수욕장|METADATA004476|부산관광시민기자 정해진·부산광역시|노을, 인물 실루엣 원거리|
|오륙도 스카이워크|METADATA005707|부산광역시 시민사진기자 김민근·부산광역시|스카이워크에서 본 오륙도|
|봉래산|METADATA004342|(주)써머트리, 이음미디어(주)·부산광역시, 부산관광공사|정상에서 본 부산항대교, 2차|
|달맞이 벚꽃길|METADATA005239|부산관광공사|달맞이길 벚꽃 터널, 2차|
|중앙공원(부산)|METADATA018201|써머트리, 신경민·부산광역시 관광정책과|충혼탑 아래 계단, 2025-09, 2차|
|해마루|METADATA005845|부산광역시|정자와 데크, 2차|

표시 파일은 자료 페이지가 공개하는 표시본 주소를 그대로 쓰고 SHA-256과 크기를 [approved.json](approved.json)에 기록했다. 2차 검수와 달리 **정식 원본(용도 선택 후 다운로드)은 받지 않았다.** 원본 보관이 필요하면 운영자가 자료 페이지에서 홈페이지/앱개발·일반기업 용도로 내려받아 `original_sha256`을 채운다.

## 재현

```sh
python -c "from pathlib import Path; from shutil import copyfile; p=Path('artifacts/round3.sqlite3'); p.parent.mkdir(exist_ok=True); copyfile('catalog/places.sqlite3', p)"
python -m scripts.stage_round2_photos artifacts/round3.sqlite3                                          # 2차 9곳
python -m scripts.stage_round2_photos artifacts/round3.sqlite3 --manifest deploy/photo-round3/approved.json  # 3차 15곳
python -m pytest -q tests/test_round2_photo_stage.py tests/test_review_hardening.py
```

스냅샷을 바꿀 때는 사본에 적용한 뒤 `VACUUM`한 파일로 교체하고 `python -m scripts.export_catalog --manifest-only`로 manifest를 다시 쓴다. `PLACE_CATALOG_DB`를 스냅샷 자체에 지정하면 API가 색인을 만들어 파일이 바뀌므로 반드시 사본을 가리킨다.
