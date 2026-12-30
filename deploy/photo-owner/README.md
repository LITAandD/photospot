# 운영자 제출 사진 — 데이터 경로와 기록 형식

신규 접수는 2027년 1월 11일(한국시간)부터 이메일 info@litaandd.com으로 받는다. 그전에는 신규 사진과 증빙을 검수·등록하지 않고 접수 시작일과 재제출 방법을 안내한다. 기존 사진 관련 문의·삭제 요청은 날짜에 관계없이 처리한다. 일반 이용자의 촬영 예시 제출에는 이 일정을 적용하지 않는다.

**등록은 별도 확인이 필요하다.** 실제 지점 사진과 접수 기록은 Neon 보관·철회·삭제 검증이 끝날 때까지 등록하지 않는다. 아래 파일 경로와 반입 명령은 테스트 자료에만 사용한다.

## 경로

| 항목 | 위치 |
|---|---|
| 접수 기록(검수 명단) | `pipeline/data/owner_photos.json` — `{"places": [entry, …]}` |
| 표시용 파일 | `catalog/photos/owner/<sha256 앞 32자리>.jpg|png|webp`, 파일당 400KB 이하, 짧은 변 100px 이상 |
| 이용 조건 페이지 | `app/public/policies/owner-photos.html` — 2026-12-11 작성(공개 주소 `https://photospot.litaandd.com/policies/owner-photos.html`). 이 파일이 없으면 반입 명령이 멈춘다 |
| 반입 명령 | `python -m pipeline.owner_photos --database <카탈로그 사본>` (검수 명단의 모든 항목을 다시 검사한 뒤 DELETE+INSERT) |
| 앱 표시 경로 | `/preview/photos/owner/<파일>` (api/preview.py, 파일명 형식이 맞는 파일만 제공) |
| 접수 양식 | `deploy/PHOTO_OWNER_SUBMISSION_FORM.md` (제출자에게 보내는 양식; 4항목 확정값으로 채움) |

제출 양식 원본, 제출자 연락처, 위임장 사본은 저장소에 두지 않는다. `submission.reference`(접수 번호)로만 연결한다.

## 기록 형식

`entry.example.json`이 한 장소의 항목이다. 반입 명령이 거부하는 조건:

- `place_id`·`name`·`place_source`·`lat`·`lng`가 카탈로그의 활성 장소와 다르면 거부(지점 불일치).
- `reviewed_at`, `submission.received`가 오늘(KST)보다 뒤면 거부. `submission.reference`는 `OWN-2026-0001`처럼 대문자·숫자·하이픈 4~40자.
- `submission.role`은 `photographer`(촬영자 본인) · `rights_holder`(저작재산권자) · `delegated_operator`(권리자에게 위임받은 지점 운영자) 중 하나. `authority_review`에 확인 근거를 적는다.
- `photos[].file`은 실제 파일 내용의 SHA-256 앞 32자리와 같아야 하고, `width`·`height`는 실제 픽셀과 같아야 한다.
- `permissions` 7항목은 모두 true/false. 표시 3항목(`app_display`·`web_display`·`storage`)은 true여야 하고, 파생 4항목(`resize`·`crop`·`color_analysis`·`form_analysis`)은 **전부 true 또는 전부 false**만 받는다. 전부 false면 화면에 "운영자 제공 · 변경 금지"로 표시하고 자르기·포즈 스케치 겹침을 하지 않는다.
- 인물 클로즈업·단체 사진·공연 사진은 `spatial_review`에서 걸러 넣지 않는다(기존 검수 기준).

## 운영 전 확인

1. `deploy/PHOTO_OWNER_SUBMISSION_FORM.md`와 `app/public/policies/owner-photos.html`의 운영자·접수일·보관 기간·삭제 절차를 대조한다. 처리방침 1.1의 지점 사진 관련 조항은 2027년 1월 11일부터 적용한다.
2. 운영 자료는 Git 또는 배포용 SQLite에 넣지 않는다. 검수 대기 기간, 채택 후 허용 범위와 보존 기한, 삭제·교체 요청 시 공개 중단과 삭제 절차를 제출 양식과 대조한다.
