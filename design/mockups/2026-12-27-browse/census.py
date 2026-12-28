"""구역별로 '사진 있는 장소'가 몇 곳인지 센다. 둘러보기(동의 없이 보는 목록)와 같은 저장소 코드·같은 규칙으로 뽑는다.

사용(저장소 루트에서, 자료는 읽기만 하도록 사본을 쓴다):
  cp catalog/places.sqlite3 <사본>
  PYTHONPATH=. PLACE_CATALOG_DB=<사본> RATE_LIMIT_PREVIEW_PER_MIN=0 python design/mockups/2026-12-27-browse/census.py
- 구역 = app/src/recommendation-regions.ts 의 시작 지점 프리셋 19곳(맞춤 추천 홈에서 이미 쓰는 구역 이름·좌표).
- 범위 = 지금 둘러보기와 같은 기준점 주변 5km(api/public_place_info.BROWSE_RADIUS_M), 정렬도 그대로(사진 있는 곳 → 휴무 아닌 곳 → 거리순).
결과: census.json, 화면에는 표.
"""
import datetime
import json
import math
import pathlib
import re
import sys

from api.catalog_media import photos_for
from api.catalog_models import PreviewQuery
from api.catalog_recommendations import recommend
from api.preview import profile_card
from api.public_place_info import BROWSE_RADIUS_M, ORIGINS
from pipeline import place_catalog

sys.stdout.reconfigure(encoding='utf-8')
HERE = pathlib.Path(__file__).resolve().parent
SOURCE = (HERE / '../../../app/src/recommendation-regions.ts').read_text(encoding='utf-8')
AREAS = [dict(id=m[0], name=m[1], label=m[2], lat=float(m[3]), lng=float(m[4]))
         for m in re.findall(r'\{ id: "([^"]+)", name: "([^"]+)", label: "([^"]+)", description: "[^"]+", lat: ([\d.]+), lng: ([\d.]+)', SOURCE)]
CITIES = [dict(key=m[0], name=m[1], lat=float(m[2]), lng=float(m[3]), radius_km=int(m[4]))
          for m in re.findall(r'\{ key: "(\w+)", name: "([^"]+)", lat: ([\d.]+), lng: ([\d.]+), radiusKm: (\d+) \}', SOURCE)]
DAY = datetime.date(2026, 12, 27)


def browse(lat, lng, radius_m):
    """공개 둘러보기와 같은 목록을 개수 제한 없이 받는다."""
    body = PreviewQuery(visit_date=DAY, lat=lat, lng=lng, limit=12).model_copy(update={'limit': 10 ** 6, 'radius_m': radius_m})
    return recommend(body, profile_card(body), nearby=True, detail_ids=set(), public_browse=True)['recommendations'].items


def km(a_lat, a_lng, b_lat, b_lng):
    r = math.pi / 180
    h = math.sin((b_lat - a_lat) * r / 2) ** 2 + math.cos(a_lat * r) * math.cos(b_lat * r) * math.sin((b_lng - a_lng) * r / 2) ** 2
    return 6371 * 2 * math.asin(min(1, math.sqrt(h)))


with place_catalog.connect() as conn:
    COORDS = {row['id']: (row['lat'], row['lng']) for row in conn.execute('SELECT id, lat, lng FROM places')}
    ACTIVE = [row['id'] for row in conn.execute('SELECT id FROM places WHERE active=1')]
out = {'date': str(DAY), 'radius_m': BROWSE_RADIUS_M, 'areas': [], 'cities': {}}
now = {origin['label'] for origin in ORIGINS.values()}
seen, first = {}, {}
print('구역 (기준점 5km)            목록에 뜰 곳  사진 있는 곳  그중 공공누리 3유형')
for area in AREAS:
    items = browse(area['lat'], area['lng'], BROWSE_RADIUS_M)
    photo = [i for i in items if i.cover_photo]
    city = area['id'].split('-')[0]
    seen.setdefault(city, set()).update(i.place_id for i in photo)
    first.setdefault(city, set()).update(i.place_id for i in items[:12] if i.cover_photo)
    type3 = sum('3유형' in (i.cover_photo.license or '') for i in photo)
    out['areas'].append({**area, 'city': city, 'listed': len(items), 'photo': len(photo), 'type3': type3, 'current_origin': area['label'] in now,
                         'first12': [i.place_name for i in items[:12]], 'first12_photo': sum(bool(i.cover_photo) for i in items[:12])})
    print(f"{area['label']:<20s} {len(items):>8d} {len(photo):>10d} {type3:>10d}   {'← 지금 둘러보기 기준점' if area['label'] in now else ''}")
print()
for c in CITIES:
    items = browse(c['lat'], c['lng'], c['radius_km'] * 1000)
    photo = [i for i in items if i.cover_photo]
    mine = [a for a in AREAS if a['id'].startswith(c['key'])]
    outside = sorted((round(min(km(*COORDS[i.place_id], a['lat'], a['lng']) for a in mine), 1), i.place_name) for i in photo
                     if min(km(*COORDS[i.place_id], a['lat'], a['lng']) for a in mine) > BROWSE_RADIUS_M / 1000)
    current = next(a for a in out['areas'] if a['city'] == c['key'] and a['current_origin'])
    out['cities'][c['key']] = {'name': c['name'], 'radius_km': c['radius_km'], 'listed': len(items), 'photo': len(photo),
                               'now_12': current['first12_photo'], 'more_only': current['photo'], 'areas_first12': len(first[c['key']]), 'areas_and_more': len(seen[c['key']]),
                               'outside_all_areas': [{'km_to_nearest_area': d, 'name': n} for d, n in outside]}
    print(f"{c['name']} (수집 반경 {c['radius_km']}km): 사진 있는 곳 {len(photo)} · 지금 {current['first12_photo']} · (나)만 {current['photo']} · (가)만 {len(first[c['key']])} · (가+나) {len(seen[c['key']])} · 어느 구역에도 안 드는 곳 {len(outside)}")
total = lambda key: sum(c[key] for c in out['cities'].values())
out['total'] = {k: total(k) for k in ('photo', 'now_12', 'more_only', 'areas_first12', 'areas_and_more')}
out['active_places_with_visible_photo'] = sum(bool(v) for v in photos_for(ACTIVE).values())
print('합계', out['total'], '· 활성 장소 중 화면에 보이는 사진이 있는 곳(목록 제외 규칙 적용 전)', out['active_places_with_visible_photo'])
(HERE / 'census.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
