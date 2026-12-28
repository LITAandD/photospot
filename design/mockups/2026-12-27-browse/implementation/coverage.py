"""구현 뒤 둘러보기에서 볼 수 있는 사진 장소 수(전·후)와, 그 장소들에 실제로 보이는 정보의 수를 센다.

사용(저장소 루트에서, 자료는 사본으로): PLACE_CATALOG_DB=<사본> RATE_LIMIT_PREVIEW_PER_MIN=0 PYTHONPATH=. python design/mockups/2026-12-27-browse/implementation/coverage.py
- 장소 수: 공개 목록 주소를 화면이 부르는 그대로 불러 센다. 전 = 네 도시의 첫 12곳, 후 = 구역마다 '더 보기'를 끝까지.
- 열리지 않는 곳: 사진이 있지만 어느 구역에도 들지 않아 상세가 404 인 곳(가장 가까운 도시로 나눔).
- 정보: 상세 주소의 응답을 화면과 같은 코드(app/src/public-visit.ts)에 넣어 '확인 필요'가 아닌 줄만 센다.
"""
import datetime
import json
import pathlib
import subprocess
import sys

from fastapi.testclient import TestClient

from api.preview import app
from api.catalog_recommendations import photos_for
from api.public_place_info import AREAS, ORIGINS, covering_origin
from pipeline import place_catalog

sys.stdout.reconfigure(encoding='utf-8')
HERE = pathlib.Path(__file__).resolve().parent
DAY = sys.argv[1] if len(sys.argv) > 1 else '2026-12-27'
NODE = r"""
const fs=require('fs'),vm=require('vm'),ts=require('./app/node_modules/typescript'),mod={exports:{}};
vm.runInNewContext(ts.transpileModule(fs.readFileSync('app/src/public-visit.ts','utf8'),{compilerOptions:{module:1,target:9}}).outputText,{module:mod,exports:mod.exports});
const places=JSON.parse(fs.readFileSync(0,'utf8'));
console.log(JSON.stringify(places.map(p=>({id:p.place_id,name:p.name,address:!!p.address,hours:mod.exports.openingText(p.hours),closed:mod.exports.closedDays(p.hours)?.lead??null,
  fee:p.facts.filter(f=>f.kind==='admission').map(f=>f.value)[0]??null,intro:p.intro?.source_label??null}))));
"""


def pages(client, city, area):
    offset, total = 0, 1
    while offset < total:
        page = client.get('/preview/browse', params={'city': city, 'visit_date': DAY, 'area': area, 'offset': offset}).json()
        total, offset = page['photo_total'], offset + 12
        yield page


with TestClient(app) as client:
    before, after, areas = {}, {}, {}
    for city in ORIGINS:
        before[city] = {i['place_id'] for i in client.get(f'/preview/browse?city={city}&visit_date={DAY}').json()['items'] if i['cover_photo']}
    for area, origin in AREAS.items():
        shown = [i['place_id'] for page in pages(client, origin['city'], area) for i in page['items'] if i['cover_photo']]
        assert len(shown) == len(set(shown)), area
        areas[area] = len(shown)
        after.setdefault(origin['city'], {}).update({pid: area for pid in shown if pid not in after.get(origin['city'], {})})
    details = [client.get(f'/preview/browse/{pid}?city={city}&visit_date={DAY}&area={area}').json() for city, found in after.items() for pid, area in found.items()]
with place_catalog.connect() as conn:
    places = [dict(zip(('id', 'name', 'lat', 'lng'), row)) for row in conn.execute('SELECT id,name,lat,lng FROM places WHERE active=1')]
active = len(places)
photographed = photos_for([place['id'] for place in places])
photographed = [place for place in places if photographed.get(place['id'])]
closed = {}
for place in photographed:
    if not covering_origin(place):
        city = min(ORIGINS, key=lambda key: place_catalog.distance_m(ORIGINS[key]['lat'], ORIGINS[key]['lng'], place))
        closed.setdefault(city, []).append(place['name'])
rows = json.loads(subprocess.run(['node', '-e', NODE], input=json.dumps(details), capture_output=True, text=True, encoding='utf-8', check=True).stdout)
info = {key: [row['name'] for row in rows if row[key]] for key in ('hours', 'closed', 'fee', 'intro')}
out = {'date': DAY, 'counted_on': str(datetime.date.today()), 'active_places': active,
       'photo_places': {city: {'before': len(before[city]), 'after': len(found)} for city, found in after.items()} | {
           'total': {'before': sum(map(len, before.values())), 'after': sum(map(len, after.values()))}},
       'detail_pages': {'photographed_records': len(photographed), 'open': len(photographed) - sum(map(len, closed.values())), 'not_open': sum(map(len, closed.values())),
                        'not_open_by_city': {city: {'count': len(names), 'places': sorted(names)} for city, names in closed.items()}},
       'areas': areas, 'information_in_visible_places': {'address': sum(row['address'] for row in rows), **{key: {'count': len(names), 'places': names} for key, names in info.items()},
                                                         'any_visit_row': sum(bool(row['hours'] or row['fee']) for row in rows)},
       'rows': [row for row in rows if row['hours'] or row['closed'] or row['fee'] or row['intro']]}
(HERE / 'coverage.json').write_text(json.dumps(out, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
print(json.dumps({k: v for k, v in out.items()}, ensure_ascii=False, indent=1))
