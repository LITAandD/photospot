# 앱 아이콘

## 첫 화면 공간 사진 (2026-10-28)

`photography/`의 WebP들은(원본 2장과 휴대폰용 축소본 1장) `pipeline/data/kogl_photos.json`에서 공공누리 제1유형을 확인한 공간 사진입니다. 원본 해상도와 구도를 유지해 압축하고 화면에서만 크롭합니다. 앱의 `PhotoShowcase`는 저작자·연도·이용 조건과 각각의 출처 링크를 표시합니다.

| 파일 | 공간 | 원문 |
|---|---|---|
| `photography/p-ark-interior.webp` | 부산 피아크의 실내 좌석과 계단 | [부산관광공사 사진 아카이브](https://www.visitbusan.net/archive/dataSearch/view.nm?dataSid=METADATA015272) |
| `photography/momos-window.webp` | 부산 모모스 영도의 창가 좌석 | [부산관광공사 사진 아카이브](https://www.visitbusan.net/archive/dataSearch/view.nm?dataSid=METADATA013508) |
| `photography/p-ark-interior-780.webp` | 위 `p-ark-interior.webp`를 폭 780px(780×520)로 축소한 휴대폰용 파일. 자르지 않고 비율 그대로 줄였으며 출처·이용 조건은 원본과 같음 | [부산관광공사 사진 아카이브](https://www.visitbusan.net/archive/dataSearch/view.nm?dataSid=METADATA015272) |

출처: 부산관광공사 글로벌마케팅팀 · 하이픈그룹 (2024). 이용 조건: [공공누리 제1유형](https://www.kogl.or.kr/info/licenseType1.do). 개별 원본 URL·이용 근거는 위 카탈로그 기록에 보존합니다. 이 사진들은 서비스 소개용이며 개인화 점수·인기도를 만들어 표시하지 않습니다.

## 기존 앱 아이콘

`icon.png`는 1024×1024 불투명 PNG이며 `icon-source.png`는 원본입니다.
내장 ImageGen 도구로 생성했고, Expo 이미지 도구로 배포 규격에 맞게 축소했습니다.

생성 프롬프트:

> Use case: logo-brand. Asset type: production app icon, square 1024x1024 full-bleed opaque PNG. Primary request: create an elegant Korean photography location recommendation app icon for PhotoSpot. No letters or text. One distinctive centered emblem combining a camera lens and a softly pointed location pin, with a tiny four-point light glint, large simple forms clearly legible at small size. Sophisticated warm ivory background #F6F3EE, deep muted slate blue emblem #536882 and a subtle terracotta accent. Refined editorial travel brand, very subtle tactile paper softness but essentially crisp flat shapes. No outer rounded square or border, no phone mockup, no shadows outside the emblem, no watermark. Central artwork must fit well inside the central 65 percent safe area. Opaque full canvas.
