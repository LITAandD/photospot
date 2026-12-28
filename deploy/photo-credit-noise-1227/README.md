# 위키미디어 사진 출처 줄의 잡음 정리 + 관광공사 사진 3장 출처 정정 — 2026-12-27

요청자 결정 40(출처 줄의 잡음 정리)과 결정 50(별도봉·경포대·제주성지)에 따른 변경이다. 새로 붙이거나 뺀 사진은 없다. 관광공사 API는 부르지 않았다.

| 무엇 | 행 수 |
|---|---:|
| 위키미디어 사진: 출처 줄 끝의 카메라 안내문을 지움 | 28 |
| 위키미디어 사진: 위키 서명의 링크 꼬리 `( talk )`·`( Uploads )`를 지움 | 19 |
| 위키미디어 사진: 글자까지 똑같이 두 번 적힌 말을 한 번으로 | 48 |
| 관광공사 사진: 출처 문구 정정 (결정 50) | 3 |

바뀐 것은 출처 문구 98행뿐이다. 이 글은 장소 상세, 사진 모아 보기, 둘러보기 상세, 저장한 장소, 홈의 제휴 장소 카드(승인된 광고가 있을 때만 나옴)의 사진 아래에 나온다. 작가 이름·이용 조건·링크(사진 출처, 사진 이용 조건, 원본 사진)·사진 주소·사진 순서·대표 사진·정합도 점수는 그대로다(아래 "main과 비교").

## 1. 잡음 95행 (위키미디어 사진, 40곳)

위키미디어 커먼즈의 저작자 칸에는 이름 말고도 커먼즈의 틀이 만든 글이 섞여 온다. 그중 저작자 표시와 상관없는 세 가지만 지웠다. 화면에는 `출처 문구 · 이용 조건` 순서로 나간다(예: `Kth696586 This photo was taken with Samsung Galaxy A30 · CC BY-SA 4.0` → `Kth696586 · CC BY-SA 4.0`).

| 종류 | 전 | 후 | 행 수 |
|---|---|---|---:|
| 카메라 안내문 | `Republic of Korea from Seoul, Republic of Korea This photo was taken with Canon EOS R3` | `Republic of Korea from Seoul, Republic of Korea` | 5 |
| 카메라 안내문 | `kallerna This photo was taken with Fujifilm X-T30` | `kallerna` | 4 |
| 카메라 안내문 | `Stck w This photo was taken with Sharp Aquos R3` | `Stck w` | 3 |
| 카메라 안내문 | `Glabb This photo was taken with DJI FC7203` | `Glabb` | 2 |
| 카메라 안내문 | `Jocelyndurrey This photo was taken with LG G3` | `Jocelyndurrey` | 2 |
| 카메라 안내문 | `Kth696586 This photo was taken with Samsung Galaxy A30` | `Kth696586` | 2 |
| 카메라 안내문 | `Han Kim from San Antonio, United States of America This photo was taken with Nikon D5000` | `Han Kim from San Antonio, United States of America` | 1 |
| 카메라 안내문 | `Handan99 This photo was taken with LG Optimus G Pro` | `Handan99` | 1 |
| 카메라 안내문 | `Kth696586 This photo was taken with Samsung Galaxy Grand` | `Kth696586` | 1 |
| 카메라 안내문 | `Kth696586 This photo was taken with Samsung Galaxy J5 (2015)` | `Kth696586` | 1 |
| 카메라 안내문 | `Kuruman This photo was taken with Sharp Willcom 03` | `Kuruman` | 1 |
| 카메라 안내문 | `Ox1997cow This photo was taken with Samsung Galaxy S6` | `Ox1997cow` | 1 |
| 카메라 안내문 | `Ox1997cow This photo was taken with Samsung Galaxy S8+` | `Ox1997cow` | 1 |
| 카메라 안내문 | `haustory on Pixabay This photo was taken with Samsung Galaxy Note 5` | `haustory on Pixabay` | 1 |
| 카메라 안내문 | `jgmarcelino This photo was taken with Sony DSC-HX5V` | `jgmarcelino` | 1 |
| 카메라 안내문 | `고려 This photo was taken with Samsung Galaxy S6` | `고려` | 1 |
| 위키 링크 꼬리 | `Sakaori ( talk )` | `Sakaori` | 8 |
| 위키 링크 꼬리 | `Jpbarrass ( talk ) ( Uploads )` | `Jpbarrass` | 3 |
| 위키 링크 꼬리 | `Bcody80 ( talk ) ( Uploads )` | `Bcody80` | 2 |
| 위키 링크 꼬리 | `DaronDierkes ( talk ) ( Uploads )` | `DaronDierkes` | 2 |
| 위키 링크 꼬리 | `Cheolstar ( talk )` | `Cheolstar` | 1 |
| 위키 링크 꼬리 | `E8976-Namdaemun-Turtles-sold-in-ginseng-shop.jpg : Vmenkov derivative work: Vmenkov ( talk )` | `E8976-Namdaemun-Turtles-sold-in-ginseng-shop.jpg : Vmenkov derivative work: Vmenkov` | 1 |
| 위키 링크 꼬리 | `Joachim Dirauf ( Michael Dirauf ( talk ) )` | `Joachim Dirauf ( Michael Dirauf )` | 1 |
| 위키 링크 꼬리 | `Korea-Seoul-Blue_House_(Cheongwadae)_Reception_Center_0688&9-07.jpg : Steve46814 derivative work: Humorahead01 ( talk )` | `Korea-Seoul-Blue_House_(Cheongwadae)_Reception_Center_0688&9-07.jpg : Steve46814 derivative work: Humorahead01` | 1 |
| 같은 말 두 번 | `Unknown author Unknown author` | `Unknown author` | 48 |

지우는 규칙(`pipeline/catalog_photos.py`의 `credit_text`):

1. **카메라 안내문**: 맨 끝이 `This photo was taken with <제조사> <기종>`으로 끝나고, 그 자리에 카메라 이름 말고는 아무것도 없을 때만 지운다. 제조사는 이 카탈로그에 실제로 나온 8곳(Canon, DJI, Fujifilm, LG, Nikon, Samsung, Sharp, Sony)이고, 기종은 정해 둔 시리즈 이름과 기종 번호 하나까지만 인정한다. 편집자 이름, 허락·후원 문구처럼 다른 말이 한 마디라도 섞이면 그대로 둔다. 규칙이 모르는 기종(예: `Canon EOS 5D Mark IV`)도 그대로 둔다. 덜 지우는 쪽이 저작자 이름을 잃는 것보다 낫기 때문이다.
2. **위키 링크 꼬리**: 위키 서명에서 링크 이름만 남은 `( talk )`, `( Uploads )`.
3. **같은 말 두 번**: `Unknown author Unknown author` 한 가지만 `Unknown author`로 줄인다. `Lang Lang`, `New York New York`처럼 원래 반복일 수 있는 이름과, `Anonymous Unknown author`처럼 앞뒤가 조금이라도 다른 것은 그대로 둔다.

지우고 나면 아무것도 남지 않는 문구는 원문 그대로 둔다. 저작자가 커먼즈의 `Attribution` 칸에 직접 정해 둔 표시 문구에는 규칙을 적용하지 않는다(`Artist` 칸에만 적용). 관광공사·검수·제휴·공식 사진(연결 방식이 `reviewed:kto`, `reviewed:manifest`, `licensed:*`, `official:*`)은 대상이 아니다. 그 579행에 같은 규칙을 대 보면 걸리는 것이 없다.

- 95행은 사진 파일 85개, 장소 40곳(공개 35곳, 비공개 5곳)에 걸쳐 있다. 연결 방식은 `wikidata:P373` 87행, `wikidata:P18` 8행이다.
- 화면에 나가는 것은 70행(공개 장소 32곳)이다. 나머지는 비공개 장소의 10행과, 공개 장소에 있지만 표시 단계(`photos_for`)가 내보내지 않는 15행이다.
- 전·후 전체 목록: `deploy/photo-credit-noise-1227/noise.json`과 이 문서 끝의 표.

## 2. 고치지 않고 남긴 것

저작자가 요구한 표시 문구일 수 있거나 뜻이 애매한 문구는 손대지 않았다. 정리한 뒤의 위키미디어 사진 6,834행 가운데 아래 묶음에 드는 것이 2,287행(문구 232가지)이다. 한 문구가 여러 묶음에 들 수 있어 묶음별 수를 더하면 이보다 크다. 전체 목록: `deploy/photo-credit-noise-1227/left-as-is.json`.

| 묶음 | 행 | 문구 가짓수 | 예 | 그대로 둔 까닭 |
|---|---:|---:|---|---|
| 자리 표시 "(Photographer name)" | 399 | 1 | `Korea.net / Korean Culture and Information Service (Photographer name)` | 커먼즈의 Korea.net 표시 틀이 정한 문구 전체다. 저작자가 요구한 표시 문구일 수 있다. |
| "No machine-readable author provided … assumed" | 10 | 7 | `No machine-readable author provided. IGEL assumed (based on copyright claims).` | 커먼즈가 "저작자를 추정했다"고 밝힌 문장이다. 지우면 추정이 확정처럼 보인다. |
| "User:" 머리말 | 395 | 26 | `User:Piotrus` | 위키 계정 표시다. 이름의 일부로 쓰였다. |
| "from 도시" (계정 소재지) | 1,075 | 62 | `Republic of Korea from Seoul, Republic of Korea` | 플리커 계정 이름 뒤에 붙는 소재지다. 계정 표시의 일부일 수 있다. |
| "via …" | 23 | 2 | `Lee Jeong Woo (이정우) / Ministry of Culture, Sports and Tourism via Republic of Korea from Seoul, Republic of Korea` | 원저작자와 전달 계정을 함께 적은 문구다. |
| 올린 사람 안내 | 13 | 9 | `The original uploader was Jtm71 at Korean Wikipedia .` | 저작자 대신 올린 사람을 밝힌 문구다. 하나뿐인 출처 정보일 수 있다. |
| 파일 이름 + "derivative work" | 7 | 7 | `Andrew_Kim.jpg : Swiss James derivative work: Maliepa` | 원본 파일과 2차 저작자를 밝힌 문구다. "( talk )" 꼬리만 지우고 나머지는 그대로 두었다. |
| 주소·메일 | 34 | 14 | `Photograph by Mike Peel ( www.mikepeel.net ).` | 저작자가 넣은 연락처·출처 주소일 수 있다. |
| 저작권 기호 | 7 | 3 | `© Jorge Royan / http://www.royan.com.ar` | 저작자가 요구한 표시 문구일 수 있다. |
| "Unknown"·"Anonymous" 꼴 | 57 | 7 | `Unknown author` | 글자까지 똑같이 두 번인 것만 한 번으로 줄였다. 줄인 뒤의 "Unknown author"와, "Anonymous Unknown author"처럼 앞뒤가 다른 것은 그대로다. |
| "own work"·"자작"·"myself" | 34 | 3 | `myself ( User:Piotrus )` | 저작자 표시를 대신하는 말이다. |
| 출처 사이트 꼬리 ("at English Wikipedia", "(a flickr user)", "at Picasa") | 203 | 64 | `Robert at w:Picasa` | 어느 사이트의 계정인지 밝힌 문구다. 계정 표시의 일부다. |
| "by …"·"Photo by"·"Source:"·"Photographer:" 머리말 | 122 | 42 | `by bdnegin (Brian Negin)` | 이름 앞의 머리말이다. 떼어도 뜻은 같지만 저작자가 적은 문구 그대로일 수 있다. |
| 이름이 아닌 설명 문장 | 21 | 11 | `March 16, 2015` | 저작자 칸에 이름 대신 설명이 들어 있다. 무엇이 표시 문구인지 가릴 수 없다. |

- 이 표에 없는 나머지 4,547행(문구 919가지)은 한 줄씩 분류하지 않았다. 대부분 이름이나 기관 이름으로 보이지만 이름이 아닌 것도 섞여 있다(예: `문화재청 (공공누리 제1유형)`, `Encyclopedia Britannica, Vol. II, pg. 681`, `Armillary Sphere in Falkland Palace Gardens by Oliver Dixon`, `iTurtle from kowp`). 이 줄들도 바뀌지 않았다(카탈로그 전·후 비교에서 바뀐 위키미디어 행은 95행뿐).
- 묶음은 문구에 정규식을 대어 나눴고, 쓴 식은 `left-as-is.json`의 `pattern`에 있다.
- 작업 전에 보고한 수와 다른 두 묶음: `User:`는 380행으로 보고했는데 표의 395행은 소문자 `user:`까지 센 수다(대문자만 세면 지금도 380행). "from 도시"는 1,076행으로 보고했는데 PR #106이 그중 1장을 빼서 지금은 1,075행이다. 이 변경으로 두 묶음의 행 수는 달라지지 않았다. `User:` 묶음에서 바뀐 행은 없고, "from 도시" 묶음에서는 6행(국립서울현충원 5행, 부산항대교 1행)의 카메라 안내문만 지워졌으며 이름과 소재지는 그대로다.

## 3. 수집 단계에도 같은 규칙

- 커먼즈의 저작자 글이 사진 기록으로 들어오는 길은 `reusable_image()` 하나다(위키미디어 수집 `python -m pipeline.catalog_photos --link`가 쓴다). 여기서 `Artist` 칸의 글을 `credit_text()`에 통과시키고, `Attribution` 칸이 있으면 그 글을 그대로 쓴다. 이전에는 이 단계에 잡음 규칙이 없었다. 재수집은 출처 줄을 받아 온 글로 덮어쓰고 커먼즈의 글은 지금도 "전"과 같으므로, 규칙을 넣지 않으면 재수집 때 95행이 되살아날 것으로 본다(재수집을 돌려 보지는 않았다).
- **실제 커먼즈 자료로 확인**: 95행의 사진 파일 85개를 2026-12-27에 커먼즈 API에서 다시 읽어(수집과 같은 요청) 수집 함수에 넣었고, 규칙을 좁힌 뒤 2026-12-28에 한 번 더 했다. 커먼즈가 주는 글은 85개 모두 지금도 "전"과 같고, 수집 함수가 돌려준 출처 문구는 85개 모두 "후"와 같다. 85개 가운데 `Attribution` 칸이 있는 파일은 없다.
- 재수집 전체(`--link`)를 돌려 보지는 않았다. 카탈로그 전체를 다시 쓰는 작업이라 이 변경의 범위가 아니다.
- 이미 카탈로그에 있는 행은 `python -m pipeline.catalog_photos --clean-credits <카탈로그 사본>`으로 같은 규칙을 적용한다. 커먼즈 파일 정보로 만든 행(`wikidata:*`, `osm:*`, `curated:commons`, `reviewed:branch`)의 출처 줄만 고치고 바뀐 행의 전·후를 내놓는다. 스냅샷 자체에는 쓰지 않는다("Pass a catalog copy"). 카탈로그에는 출처가 커먼즈의 어느 칸에서 왔는지 적혀 있지 않으므로, 다음에 쓸 때는 바뀐 파일에 `Attribution` 칸이 있는지 커먼즈에서 확인해야 한다.
- 검사(`tests/test_catalog_photos.py`): 지우는 꼴과 그대로 두는 꼴, 카탈로그에 나온 기종 15가지 뒤에 이름·허락 문구 등이 이어지면 통째로 남는지, `Attribution` 칸의 글이 그대로 수집되는지, 기존 행 정리가 네 가지 연결 방식의 출처 줄만 바꾸는지, `--clean-credits` 명령이 네트워크 없이 바뀐 행만 내놓는지, 커밋된 카탈로그에 규칙을 대면 걸리는 행이 없는지를 본다.

## 4. 관광공사 사진 3장의 출처 정정 (결정 50)

`deploy/photo-credit-fix-1227/`(PR #106)에서 "지시 범위 밖"으로 남겨 두었던 3장이다. 2026-12-27 요청자 허락(결정 50)으로 같은 방식을 적용했다. 전·후 목록: `deploy/photo-credit-noise-1227/credits.json`.

| 장소 | 이용 조건 | 무엇 | 전 | 후 |
|---|---|---|---|---|
| 별도봉 | 3유형 | 사진 안 기관 표기 덧붙임 | `한국관광공사 · 별도봉 (개별 촬영자 미표기)` | `한국관광공사 · 별도봉 (개별 촬영자 미표기) · © 제주관광공사 비짓제주` |
| 경포대 | 1유형 | 출처를 자료 제목으로 정정 | `한국관광공사 · 배움에서 풍류로, 옛 선비를 따라가는 강릉 여행_강원_강릉_경포대_3 (개별 촬영자 미표기)` | `한국관광공사 · 강릉 경포대 (개별 촬영자 미표기)` |
| 제주성지 | 1유형 | 출처를 자료 제목으로 정정 | `한국관광공사 · 제주_제주성지 (6) (개별 촬영자 미표기)` | `한국관광공사 · 제주성지 (개별 촬영자 미표기)` |

- **별도봉**: 원본 사진(`https://tong.visitkorea.or.kr/cms/resource/07/3527107_image2_1.jpg`, 받은 파일의 해시가 검수 명단과 같음)의 오른쪽 아래 표기를 확대해 읽었다. `ⓒ 제주관광공사 비짓제주`로 또렷하게 읽힌다. PR #106의 8장과 같은 모양(`기존 문구 · © 기관명`)으로 덧붙였다. 사진은 공공누리 3유형이라 자르지 않고 전체를 보여 주므로 사진 속 표기도 화면에 그대로 보인다.
- **경포대·제주성지**: 11-16 회차 2장으로, 출처에 사진 한 장의 이름(관광공사 이미지 제목)이 들어가 있었다. 12-17 회차 9장과 같은 방식으로 관광공사 자료 제목(`provider_place.title`: "강릉 경포대", "제주성지")으로 고쳤다. 틀은 그대로 `한국관광공사 · {자료 제목} (개별 촬영자 미표기)`다.
- 세 장 모두 이용 조건(공공누리 유형)·링크 3개·사진 주소·표시 권한·검수 기록의 다른 칸은 그대로다. 검수 명단에서 바뀐 것은 `photo.credit` 3줄뿐이다.
- 화면은 검수 명단과 카탈로그 행이 글자까지 같을 때만 관광공사 사진을 내보내므로 명단과 카탈로그를 한 커밋에서 함께 바꿨다. 배포 검사(`tests/smoke_docker_kto.py`)도 경포대·제주성지의 화면 출처가 명단의 `photo.credit`과 같은지 본다.

## 5. main과 비교: 바뀌지 않은 것

main(4778e2a)의 카탈로그·검수 명단·서버 코드와 이 변경의 최종 상태를 같은 조건으로 비교했다.

| 무엇을 | 어떻게 | 결과 |
|---|---|---|
| 카탈로그 파일 | 표 11개를 행 단위로 비교 | `catalog_photos` 7,413 → 7,413행. 바뀐 98행 가운데 95행은 `attribution` 한 칸만, 관광공사 3행은 `attribution`·`match_ref` 두 칸만 다르다(`match_ref`는 검수 기록 전체를 담는 칸이라 출처 문구가 바뀌면 함께 바뀐다). 더해지거나 없어진 행 0, 행 순서 같음. 다른 표 10개와 스키마는 같음 |
| 바뀐 행의 다른 칸 | 사진 주소·원본 주소·출처 주소·이용 조건 이름·이용 조건 주소·설명·크기·연결 방식·우선순위·수집 시각 | 모두 같음 |
| 표시 단계가 내보내는 사진 전체 | `api.catalog_media.photos_for`가 사진을 내보내는 732곳 6,419장을 전·후 비교 | 장소·사진·사진 순서·대표 사진 같음. 이용 조건 이름·이용 조건 링크·출처 링크·원본 링크가 다른 사진 0장. 출처 문구가 다른 사진은 83장(공개 장소 73장, 비공개 장소 10장)이고 모두 목록의 전→후와 같음 |
| 정합도 점수 | 출처 줄이 바뀐 장소 가운데 공개 장소 38곳을 취향 2가지·방문일 2026-12-28로 물어 비교 (76건) | 점수·세부 점수·사진 수·사진 순서·대표 사진 주소 모두 같음. 달라진 것은 출처 문구뿐: 대표 사진 9곳(76건 중 18건), 사진 목록 73장(35곳, 위키미디어 70장 + 관광공사 3장) |
| 추천 목록 | 서울·부산 위에서 50곳씩, 취향 2가지 | 순서·점수·대표 사진 주소 같음 |
| 둘러보기(로그인 없이) | `/preview/browse`의 네 도시 목록 273곳과, 출처가 바뀐 장소의 상세 36건(35곳. 경희궁은 대표 주소와 숨은 중복 주소로 두 번 물음) | 출처 문구 말고 모두 같음. 상세에서 대표 사진의 출처가 바뀌는 곳은 7곳(청계천, 청계천공원, 소마미술관, 조선일보미술관, 경포대, 별도봉, 제주성지) |

- 취향 가: 여성·여름 쿨·웨이브·INFP, 취향 나: 남성·가을 웜·스트레이트·ESTJ. 비공개 장소 5곳은 추천 요청에 나오지 않아 점수 비교에서 빠졌다.
- 작가 이름: 지운 것은 위 세 가지 토막뿐이라 이름 부분은 그대로 남는다. 95행의 전→후는 아래 "전·후 전체 목록"에서 한 줄씩 볼 수 있다.
- 대표 사진의 출처 줄이 달라지는 곳은 위키미디어 사진 6곳(관악산, 소마미술관, 조선일보미술관, 중랑천, 청계천, 청계천공원)과 관광공사 사진 3곳(별도봉, 경포대, 제주성지)이다. 대표 사진 자체는 같다.
- `pipeline/data/photo_analysis_manifest.json`(11-13 사진 분석 기록)에는 분석 당시의 출처 문구가 사진마다 적혀 있고, 그중 한 줄(관악산 대표 사진)이 옛 문구 `Kth696586 This photo was taken with Samsung Galaxy A30`다. 그날의 분석 기록이라 고치지 않았다. 이 파일을 읽는 코드는 검사 하나뿐이고 그 검사는 출처 문구를 비교하지 않는다.

## 바꾼 방법

```sh
# 1) main의 스냅샷을 사본으로 두고, 위키미디어 행의 출처 줄에 규칙 적용 (바뀐 95행의 전·후가 출력됨)
python -m pipeline.catalog_photos --clean-credits artifacts/<스냅샷 사본>.sqlite3
# 2) 다시 돌리면 [] (더 바뀔 것 없음)
# 3) 관광공사 3장: 검수 명단의 photo.credit 3줄을 바꾼 뒤, 사본의 출처 줄만 고쳐 씀
python -m pipeline.tourism_photos --database artifacts/<스냅샷 사본>.sqlite3 --recredit deploy/photo-credit-noise-1227/credits.json
#    {'recredited': 3, 'unchanged': 0} → 다시 돌리면 {'recredited': 0, 'unchanged': 3}
python -m pipeline.tourism_photos --database artifacts/<스냅샷 사본>.sqlite3 --reuse-downloads
#    {'added': 0, 'unchanged': 358, 'existing_cover': 1}
# 4) 사본을 catalog/places.sqlite3 로 바꾸고 매니페스트만 다시 씀
python -m scripts.export_catalog --manifest-only
```

main의 스냅샷에서 위 순서를 다시 밟으면 커밋한 `catalog/places.sqlite3`와 바이트까지 같은 파일이 나온다(재현 확인).

## 화면 캡처

`design/photos/2026-12-27-credit-noise/README.md` (390px 전·후, 별도봉은 320px도).

## 전·후 전체 목록 (잡음 95행)

"(비공개)"는 지금 앱에 나오지 않는 장소다. 이용 조건은 전·후가 같다.

| # | 장소 | 사진 파일 | 이용 조건 | 전 | 후 |
|---:|---|---|---|---|---|
| 1 | 경복궁 | `File:Notice about infection prevention for 2019-nCoV in Gyeongbokgung, Seoul, South Korea 2020-02-01.jpg` | CC BY-SA 4.0 | `Stck w This photo was taken with Sharp Aquos R3` | `Stck w` |
| 2 | 관악산 | `File:20201006 관악산입구.jpg` | CC BY-SA 4.0 | `Kth696586 This photo was taken with Samsung Galaxy A30` | `Kth696586` |
| 3 | 국립서울현충원 | `File:Japanese Prime Minister Seoul National Cemetery 02 (52876641324).jpg` | CC BY-SA 2.0 | `Republic of Korea from Seoul, Republic of Korea This photo was taken with Canon EOS R3` | `Republic of Korea from Seoul, Republic of Korea` |
| 4 | 국립서울현충원 | `File:Japanese Prime Minister Seoul National Cemetery 04 (52876477786).jpg` | CC BY-SA 2.0 | `Republic of Korea from Seoul, Republic of Korea This photo was taken with Canon EOS R3` | `Republic of Korea from Seoul, Republic of Korea` |
| 5 | 국립서울현충원 | `File:Japanese Prime Minister Seoul National Cemetery 05 (52876477761).jpg` | CC BY-SA 2.0 | `Republic of Korea from Seoul, Republic of Korea This photo was taken with Canon EOS R3` | `Republic of Korea from Seoul, Republic of Korea` |
| 6 | 국립서울현충원 | `File:Japanese Prime Minister Seoul National Cemetery 06 (52876641194).jpg` | CC BY-SA 2.0 | `Republic of Korea from Seoul, Republic of Korea This photo was taken with Canon EOS R3` | `Republic of Korea from Seoul, Republic of Korea` |
| 7 | 국립서울현충원 | `File:Japanese Prime Minister Seoul National Cemetery 08 (52876641144).jpg` | CC BY-SA 2.0 | `Republic of Korea from Seoul, Republic of Korea This photo was taken with Canon EOS R3` | `Republic of Korea from Seoul, Republic of Korea` |
| 8 | 남대문시장 | `File:南大門 (4) (2889560159).jpg` | CC BY 2.0 | `Kuruman This photo was taken with Sharp Willcom 03` | `Kuruman` |
| 9 | 보라매공원 | `File:20140714 보라매공원.jpg` | CC BY-SA 4.0 | `Kth696586 This photo was taken with Samsung Galaxy Grand` | `Kth696586` |
| 10 | 보라매공원 | `File:20200220 보라매공원.jpg` | CC BY-SA 3.0 | `Kth696586 This photo was taken with Samsung Galaxy A30` | `Kth696586` |
| 11 | 봉은사 | `File:봉은사-4609050968 648755565f c.jpg` | CC BY 2.0 | `jgmarcelino This photo was taken with Sony DSC-HX5V` | `jgmarcelino` |
| 12 | 부산항대교 | `File:Busan Harbor Bridge 20140719 1724 (14844004842).jpg` | Public domain | `Han Kim from San Antonio, United States of America This photo was taken with Nikon D5000` | `Han Kim from San Antonio, United States of America` |
| 13 | 부산항대교 | `File:Busan Harbor Bridge 20180923 1050 (3787044).jpg` | Public domain | `haustory on Pixabay This photo was taken with Samsung Galaxy Note 5` | `haustory on Pixabay` |
| 14 | 부산항대교 | `File:Busan Harbor Bridge1.jpg` | Public domain | `Glabb This photo was taken with DJI FC7203` | `Glabb` |
| 15 | 부산항대교 | `File:Busan Harbor Bridge2.jpg` | Public domain | `Glabb This photo was taken with DJI FC7203` | `Glabb` |
| 16 | 서울광장 | `File:Democratic Party held up a mourning banner reading “We will uphold your wishes.”.jpg` | CC BY 4.0 | `고려 This photo was taken with Samsung Galaxy S6` | `고려` |
| 17 | 서울어린이대공원 | `File:Grant's zebra in Seoul Children's Park.jpg` | CC BY-SA 4.0 | `Handan99 This photo was taken with LG Optimus G Pro` | `Handan99` |
| 18 | 소마미술관 | `File:Soma Art Museum.jpg` | CC BY-SA 4.0 | `Jocelyndurrey This photo was taken with LG G3` | `Jocelyndurrey` |
| 19 | 소마미술관 | `File:Somaartmuseum main.jpg` | CC BY-SA 4.0 | `Jocelyndurrey This photo was taken with LG G3` | `Jocelyndurrey` |
| 20 | 송파나루공원 | `File:석촌호수.jpg` | CC BY-SA 4.0 | `Kth696586 This photo was taken with Samsung Galaxy J5 (2015)` | `Kth696586` |
| 21 | 스프링 (비공개) | `File:Cheonggye Plaza 2021.jpg` | CC BY 4.0 | `Ox1997cow This photo was taken with Samsung Galaxy S8+` | `Ox1997cow` |
| 22 | 스프링 (비공개) | `File:Cheonggyecheon evening 1.jpg` | CC BY-SA 4.0 | `kallerna This photo was taken with Fujifilm X-T30` | `kallerna` |
| 23 | 스프링 (비공개) | `File:Cheonggyecheon evening 2.jpg` | CC BY-SA 4.0 | `kallerna This photo was taken with Fujifilm X-T30` | `kallerna` |
| 24 | 중랑천 | `File:Jungnangcheon from Hannae Bridge.jpg` | CC BY-SA 3.0 | `Ox1997cow This photo was taken with Samsung Galaxy S6` | `Ox1997cow` |
| 25 | 청계천 | `File:Cheonggyecheon evening 2.jpg` | CC BY-SA 4.0 | `kallerna This photo was taken with Fujifilm X-T30` | `kallerna` |
| 26 | 청계천 | `File:Pyoung Hwa Fashion Plaza, Seoul 2020-02-01.jpg` | CC BY-SA 4.0 | `Stck w This photo was taken with Sharp Aquos R3` | `Stck w` |
| 27 | 청계천공원 | `File:Cheonggyecheon evening 2.jpg` | CC BY-SA 4.0 | `kallerna This photo was taken with Fujifilm X-T30` | `kallerna` |
| 28 | 청계천공원 | `File:Pyoung Hwa Fashion Plaza, Seoul 2020-02-01.jpg` | CC BY-SA 4.0 | `Stck w This photo was taken with Sharp Aquos R3` | `Stck w` |
| 29 | 광안대교 | `File:Gwangan Bridge at night.JPG` | Public domain | `Cheolstar ( talk )` | `Cheolstar` |
| 30 | 남대문시장 | `File:E8976-Namdaemun-Turtles-sold-in-ginseng-shop-cropped.jpg` | CC BY-SA 3.0 | `E8976-Namdaemun-Turtles-sold-in-ginseng-shop.jpg : Vmenkov derivative work: Vmenkov ( talk )` | `E8976-Namdaemun-Turtles-sold-in-ginseng-shop.jpg : Vmenkov derivative work: Vmenkov` |
| 31 | 남대문시장 | `File:Namdaemun market restaurants street.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 32 | 남산 | `File:Bamseom and Namsan.jpg` | Public domain | `Jpbarrass ( talk ) ( Uploads )` | `Jpbarrass` |
| 33 | 봉은사 | `File:Bongeunsa behind buddha.jpg` | Public domain | `DaronDierkes ( talk ) ( Uploads )` | `DaronDierkes` |
| 34 | 봉은사 | `File:Bongeunsa dance.jpg` | Public domain | `DaronDierkes ( talk ) ( Uploads )` | `DaronDierkes` |
| 35 | 북악산 | `File:Korea-Seoul-Blue House (Cheongwadae) Reception Center 0688&9-07 cropped.jpg` | CC BY-SA 3.0 | `Korea-Seoul-Blue_House_(Cheongwadae)_Reception_Center_0688&9-07.jpg : Steve46814 derivative work: Humorahead01 ( talk )` | `Korea-Seoul-Blue_House_(Cheongwadae)_Reception_Center_0688&9-07.jpg : Steve46814 derivative work: Humorahead01` |
| 36 | 북촌한옥마을 | `File:Area east of Bukchon Hanok Village A.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 37 | 북촌한옥마을 | `File:Area east of Bukchon Hanok Village B.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 38 | 북촌한옥마을 | `File:Area west of Bukchon Hanok Village A.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 39 | 북촌한옥마을 | `File:Area west of Bukchon Hanok Village B.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 40 | 북촌한옥마을 | `File:Area west of Bukchon Hanok Village C.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 41 | 북촌한옥마을 | `File:Area west of Bukchon Hanok Village D.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 42 | 서울역사박물관 | `File:Tram Seoul Car 381.JPG` | CC BY 3.0 | `Joachim Dirauf ( Michael Dirauf ( talk ) )` | `Joachim Dirauf ( Michael Dirauf )` |
| 43 | 청계천 | `File:Cheonggyecheon dongmyo.jpg` | Public domain | `Bcody80 ( talk ) ( Uploads )` | `Bcody80` |
| 44 | 청계천공원 | `File:Cheonggyecheon dongmyo.jpg` | Public domain | `Bcody80 ( talk ) ( Uploads )` | `Bcody80` |
| 45 | 평화의소녀상 (비공개) | `File:Japanese Embassy in Seoul and watched from behind a bronze statue of comfort women.JPG` | CC BY-SA 3.0 | `Sakaori ( talk )` | `Sakaori` |
| 46 | 한강 | `File:Bamseom and Namsan.jpg` | Public domain | `Jpbarrass ( talk ) ( Uploads )` | `Jpbarrass` |
| 47 | 한강 | `File:Bamseom and Yeouido.jpg` | Public domain | `Jpbarrass ( talk ) ( Uploads )` | `Jpbarrass` |
| 48 | North American T-28A Trojan (비공개) | `File:Félix Rodríguez, Bruno Evans Rosales and Pepín Pujol T-28 Trojan.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 49 | 경희궁 | `File:경희궁지 (c. 1900).jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 50 | 경희궁 (비공개) | `File:경희궁지 (c. 1900).jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 51 | 국립서울현충원 | `File:Chaemyungshin2.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 52 | 남대문시장 | `File:Seoul-in-korean-empire-1900s-vintage-everyday-life.jpg` | CC0 | `Unknown author Unknown author` | `Unknown author` |
| 53 | 노들섬 | `File:인천수도 노량진수원지와 한강인도교 일대의 전경.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 54 | 덕수궁 중명전 | `File:덕수궁 중명전.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 55 | 북악산 | `File:백악산에서 내려다 본 조선박람회장의 전경 (cropped).jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 56 | 북악산 | `File:백악산에서 내려다 본 조선박람회장의 전경.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 57 | 북촌한옥마을 | `File:Gahoe-dong in the 1910s.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 58 | 서대문형무소역사관 | `File:Pak Kum-chol's prison record at Seodaemun Prison.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 59 | 서대문형무소역사관 | `File:Prison Release of Korean activists.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 60 | 서대문형무소역사관 | `File:Seidaimon Prison1.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 61 | 서대문형무소역사관 | `File:Seidaimon Prison2.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 62 | 서울한양도성 | `File:Walls of Seoul 1904.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 63 | 석조전 | `File:하정웅2 영친왕 부처 관련 사진.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 64 | 재한국 국제연합 기념공원 | `File:Burial service for two No. 77 Squadron pilots at the UN Cemetery in Pusan.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 65 | 재한국 국제연합 기념공원 | `File:Funeral service at the UN Cemetery for Flight Lieutenant K. Matthews.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 66 | 제주목관아 | `File:Gwandeokjeong.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 67 | 조선일보미술관 | `File:19270319 이상재 별세 기사.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 68 | 조선일보미술관 | `File:1929년 조선일보 부사장 시절 안재홍.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 69 | 조선일보미술관 | `File:ChosunIlbo (January1-1940).jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 70 | 조선일보미술관 | `File:Yi Sun-sin, Chungminsa, The Chosun Ilbo 1929.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 71 | 종묘 | `File:일제강점기 종묘 항공사진.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 72 | 창덕궁 | `File:창덕궁 (1996).jpg` | CC BY 2.0 kr | `Unknown author Unknown author` | `Unknown author` |
| 73 | 청계천 | `File:Cheonggyecheon 1904.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 74 | 청계천 | `File:Frame house along Seikei-Sen.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 75 | 청계천 | `File:Women washing laundry in stream, Korea 3b44420v.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 76 | 청계천공원 | `File:Cheonggyecheon 1904.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 77 | 청계천공원 | `File:Frame house along Seikei-Sen.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 78 | 청계천공원 | `File:Women washing laundry in stream, Korea 3b44420v.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 79 | 탑골공원 | `File:Pagoda Park in 1930s.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 80 | 탑골공원 | `File:일제강점기 종묘 항공사진.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 81 | 한강 | `File:Airview of bombs dropped by U.S. Air Force, exploding on three parallel railroad bridges across Han River, southwest of Seoul, former capitol of Republic of Korea HD-SN-50-00935.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 82 | 한강 | `File:Elbow fort on the Han river, 1904.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 83 | 한국은행 화폐박물관 | `File:Bank of Chosen postcard-1920.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 84 | 한국은행 화폐박물관 | `File:Bank of Chosen.JPG` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 85 | 한국은행 화폐박물관 | `File:View from Keijo Post Office (c. 1936).jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 86 | 한국은행 화폐박물관 | `File:朝鮮銀行幹部1913年頃.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 87 | 혼천의 (비공개) | `File:Armillary Sphere Sculpture.jpg` | CC BY-SA 4.0 | `Unknown author Unknown author` | `Unknown author` |
| 88 | 혼천의 (비공개) | `File:Brockhaus and Efron Jewish Encyclopedia e7 698-0.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 89 | 혼천의 (비공개) | `File:Meyers b1 s0846 b1.png` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 90 | 혼천의 (비공개) | `File:Spheremarteau.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 91 | 홍난파 가옥 | `File:Hong Nan-pa photograph (cropped).jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 92 | 홍난파 가옥 | `File:Hong Nan-pa photograph.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 93 | 효창공원 | `File:Distant View from Third Green, Koshoen Gold Course, Keijo; View of Third Tee, Koshoen Golf Course, Keijo.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 94 | 효창공원 | `File:Golfing in Hyochangwon.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
| 95 | 효창공원 | `File:Occupied Korea Postcard Koshoen Golf Course Seoul South Manchurian Railway Keijo.jpg` | Public domain | `Unknown author Unknown author` | `Unknown author` |
