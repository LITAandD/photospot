# 운영자 제출 사진 — 데이터 경로와 기록 형식 (2026-12-11 요청자 확정, 접수 가능)

안내문 4항목(운영 주체 LIT A&D, 문의·접수·삭제 요청 이메일 info@litaandd.com, 보관 기간 30일·공개 중 보존, 삭제·교체 처리 10일)은 2026-12-11 요청자가 확정했다. 접수 안내 페이지 `app/public/policies/owner-photos.html`과 제출 양식 `deploy/PHOTO_OWNER_SUBMISSION_FORM.md`가 그 값으로 채워져 있어 접수를 열 수 있다. 접수 채널은 이메일 하나(제목 "포토스팟 지점 사진 제출 · 지점명")로 시작한다.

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

## 접수가 열릴 때 할 일 (요청자 확정 후)

1. (완료 2026-12-11) 4항목을 `deploy/PHOTO_OWNER_SUBMISSION_FORM.md`의 표에 채우고, 같은 내용으로 `app/public/policies/owner-photos.html`을 만들었다. 개인정보 처리방침 문단은 `privacy-addendum-draft.md`의 문구대로 넣었다(2026-12-30 요청자 결정, 2027-01-11 시행).
   - **Neon 보관으로 등록 방식을 고치기 전에는 등록하지 않음(12-30 요청자 결정).** 아래 2·3번은 그 전까지 실행하지 않는다.
2. 접수된 사진을 400KB 이하로 변환해 해시 이름으로 저장하고, 항목을 `owner_photos.json`에 적는다.
3. `python -m pipeline.owner_photos --database artifacts/<사본>.sqlite3` → 사본을 VACUUM해 `catalog/places.sqlite3`로 교체 → `python -m scripts.export_catalog --manifest-only` → `python -m pytest tests -q`.
