| 화면 | LCP 전(중앙값) | LCP 후 | FCP 전 | FCP 후 |
|---|---:|---:|---:|---:|
| 홈 | 9,492ms | 9,524ms | 5,628ms | 5,608ms |
| 둘러보기 | 9,808ms | 9,908ms | 5,628ms | 5,592ms |
| 상세 | 9,208ms | 9,224ms | 5,612ms | 5,584ms |
| 공개 상세 | 9,244ms | 9,252ms | 5,540ms | 5,548ms |

| 화면 | 요청 | 원본 전→후 | 전송 전→후 | 응답시간 전→후 | 캐시 헤더 후 |
|---|---|---:|---:|---:|---|
| 홈 | POST preview/evaluate | 191,485→115,560B | 15,735→11,073B | 279→248ms | no-store |
| 둘러보기 | GET preview/browse | 12,609→12,609B | 2,588→2,639B | 193→191ms | public, max-age=0, s-maxage=300, stale-while-revalidate=600 |
| 둘러보기 | GET preview/shots | 58→58B | 377→377B | 172→162ms | no-store |
| 상세 | GET preview/visitor-photos/policy | 159→159B | 479→530B | 256→329ms | public, max-age=0, s-maxage=300, stale-while-revalidate=600 |
| 상세 | POST preview/evaluate | 218,666→28,277B | 26,276→5,774B | 316→213ms | no-store |
| 공개 상세 | GET preview/browse/3e425403-dffd-54ed-8d4c-eecb2223c763 | 2,372→2,372B | 1,590→1,641B | 191→189ms | public, max-age=0, s-maxage=300, stale-while-revalidate=600 |
| 공개 상세 | GET preview/visitor-photos/policy | 159→159B | 479→530B | 163→159ms | public, max-age=0, s-maxage=300, stale-while-revalidate=600 |
