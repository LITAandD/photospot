# 운영자 제출 사진

`pipeline/data/owner_photos.json`에 기록된 운영자 제출 사진의 표시용 파일을 둡니다. 파일 이름은 내용의 SHA-256 앞 32자리 + 확장자(`jpg`·`png`·`webp`)이고, 한 파일은 400KB 이하입니다. `python -m pipeline.owner_photos`가 이름·크기·해시를 검사한 뒤에만 카탈로그에 넣고, 웹·앱은 `/preview/photos/owner/<파일>` 경로로 같은 출처에서 불러옵니다. 제출 양식 원본과 제출자 연락처는 여기에 두지 않습니다.
