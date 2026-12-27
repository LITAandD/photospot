"""시안에 쓴 구역별 둘러보기 목록(data/*.json)을 저장소 코드로 계산한다. 공개 목록 응답과 같은 모양이고, 정렬도 그대로다.

사용(저장소 루트에서, 자료는 읽기만 하도록 사본을 쓴다):
  cp catalog/places.sqlite3 <사본>
  PYTHONPATH=. PLACE_CATALOG_DB=<사본> RATE_LIMIT_PREVIEW_PER_MIN=0 python design/mockups/2026-12-27-browse/lists.py
- 운영 서버는 아직 구역을 고르거나 13번째부터 이어 주지 못하므로, 시안에서는 이 파일들을 목록 응답 자리에 넣는다(capture.py).
- 한 번에 받는 수(12곳)의 제한만 풀어 24곳까지 뽑는다. 순서 규칙은 건드리지 않는다.
"""
import datetime
import json
import pathlib
import re
import sys

from api import schemas
from api.catalog_models import PreviewQuery
from api.catalog_recommendations import recommend
from api.preview import profile_card
from api.public_place_info import BROWSE_RADIUS_M

sys.stdout.reconfigure(encoding='utf-8')
HERE = pathlib.Path(__file__).resolve().parent
SOURCE = (HERE / '../../../app/src/recommendation-regions.ts').read_text(encoding='utf-8')
AREAS = {m[0]: dict(label=m[2], lat=float(m[3]), lng=float(m[4]))
         for m in re.findall(r'\{ id: "([^"]+)", name: "([^"]+)", label: "([^"]+)", description: "[^"]+", lat: ([\d.]+), lng: ([\d.]+)', SOURCE)}
DAY, COUNT = datetime.date(2026, 12, 27), 24

for area in ('seoul-jongno', 'seoul-hongdae', 'busan-haeundae'):
    spot = AREAS[area]
    body = PreviewQuery(visit_date=DAY, lat=spot['lat'], lng=spot['lng'], radius_m=BROWSE_RADIUS_M, limit=12).model_copy(update={'limit': COUNT})
    items = recommend(body, profile_card(body), nearby=True, detail_ids=set(), public_browse=True)['recommendations'].items
    origin = {'city': area.split('-')[0], 'label': spot['label'], 'lat': spot['lat'], 'lng': spot['lng']}
    data = schemas.PublicBrowseList.model_validate({'items': [i.model_dump() for i in items], 'browse_origin': origin}).model_dump(mode='json')
    (HERE / 'data' / f'{area}.json').write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    print(area, len(data['items']), '곳 ·', ', '.join(i['place_name'] for i in data['items'][:3]), '…')
