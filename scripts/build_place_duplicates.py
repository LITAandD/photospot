"""Build pipeline/data/place_duplicates.json from the 2026-12-21 duplicate survey (A안).

Run against a catalog COPY taken before the duplicates were applied:

  PLACE_CATALOG_DB=artifacts/dedupe/before.sqlite3 python -m scripts.build_place_duplicates

Rules (deploy/CATALOG_DUPLICATES_20261221.md, A안):
* one representative per group: most visible photos (api.catalog_media), then an area
  (way/relation) over a point (node), then a stored address, a wikidata link, relation over way, the lower OSM id;
* cafes: hide a member only when its address agrees with the representative's (same
  normalized address, or exactly one side without an address and < 50 m); otherwise held;
* generic common nouns (놀이터, 쉼터, 삼각점 …) are held: the same word does not show the
  same place, and the survey grouped e.g. five different playgrounds;
* name variants confirmed during photo review are listed explicitly in VARIANTS.
Hidden photos move to the representative only when it lacks the same file_title/url and
the photo is visible on the hidden record.
"""
import json
import os
from pathlib import Path
import re
import sqlite3
import unicodedata

from pipeline import place_catalog as catalog

ROOT = catalog.ROOT
SURVEY = ROOT / 'deploy/data/catalog_duplicates_20261221.json'
OUTPUT = ROOT / 'pipeline/data/place_duplicates.json'
REVIEW_SOURCE = 'deploy/CATALOG_DUPLICATES_20261221.md'
CAFE = {'cafe', 'bakery', 'restaurant'}
GENERIC_NAMES = {'놀이터', '쉼터', '근린공원', '삼각점', '성랑지', '전망대', '정자', '화단', '휴식공간', '분수광장',
                 '조망점', '수변 공원', '수변공원', '전통연못', '사각공원', '돌덧널 무덤', '돌방 무덤', '한양도성'}
# Same place under different names (confirmed during photo rounds 6–7).
VARIANTS = {
    '용두산·용두산공원': ['way/382696295', 'node/10250246713'],
    '부산근대역사관': ['node/368871416', 'way/739750563'],
    '롯데월드': ['way/636527742', 'node/4792473821'],
    '국립현대미술관 서울관': ['way/421742876', 'relation/14956894'],
    '시약산': ['node/7531158389', 'node/10250275348'],
    '승학산': ['node/5346184206', 'node/10250270865', 'node/10250277955'],
    '덕수궁 미술관·국립현대미술관 덕수궁관': ['way/181574568', 'relation/10718798'],
}
NEAR_M = 50
CITY = re.compile(r'^(?:.+(?:특별시|광역시|특별자치시|특별자치도)|서울시?|부산시?|제주도?|강원도|seoul|busan|jeju|korea|대한민국)$', re.I)


def norm_address(address):
    if not address or not address.strip():
        return None
    tokens = unicodedata.normalize('NFKC', address).split()
    tokens = [t for t in tokens if not CITY.match(t)]
    return re.sub(r'[\s,.·()-]+', '', ''.join(tokens)).casefold() or None


def address_agrees(rep, other):
    a, b = norm_address(rep['address']), norm_address(other['address'])
    if a and b:
        return a == b, 'same_address' if a == b else 'different_address'
    if bool(a) != bool(b):
        near = catalog.distance_m(rep['lat'], rep['lng'], other) < NEAR_M
        return near, 'one_address_missing_within_50m' if near else 'one_address_missing_50m_or_more'
    return False, 'both_addresses_missing'


def rep_key(place, photos):
    tags = json.loads(place['tags'])
    return (-photos.get(place['id'], 0), place['osm_type'] == 'node', not place['address'],
            not tags.get('wikidata'), ['relation', 'way', 'node'].index(place['osm_type']), place['osm_id'])


def record(place, photos, rep=None):
    out = {'id': place['id'], 'source_url': place['source_url'], 'name': place['name'],
           'category': place['category'], 'address': place['address'], 'photos': photos.get(place['id'], 0)}
    if rep is not None:
        out['distance_m'] = catalog.distance_m(rep['lat'], rep['lng'], place)
    return out


def build(conn):
    from api.catalog_media import photo_counts_for, photos_for
    survey = json.loads(SURVEY.read_text(encoding='utf-8'))
    def by_osm(ref):
        kind, osm_id = ref.split('/')
        return conn.execute('SELECT * FROM places WHERE osm_type=? AND osm_id=?', (kind, int(osm_id))).fetchone()
    variant_ids = {by_osm(ref)['id'] for refs in VARIANTS.values() for ref in refs}
    candidates = []
    for g in survey['groups']:
        ids = [p['id'] for p in g['places']]
        if set(ids) & variant_ids:
            if not set(ids) <= variant_ids:
                raise ValueError(f"Variant case only partly covers survey group {g['name']}")
            continue                                                    # handled as a variant case
        candidates.append((g['name'], [conn.execute('SELECT * FROM places WHERE id=?', (i,)).fetchone() for i in ids], None))
    for key, refs in VARIANTS.items():
        candidates.append((key, [by_osm(ref) for ref in refs], 'name_variant'))
    photos = photo_counts_for([p['id'] for _, members, _ in candidates for p in members])
    groups, held = [], []
    for name, members, kind in candidates:
        if any(not m['active'] for m in members):
            raise ValueError(f'{name}: survey member is no longer active')
        members = sorted(members, key=lambda m: rep_key(m, photos))
        rep, others = members[0], members[1:]
        category = rep['category']
        if kind is None:
            kind = 'photo' if any(photos.get(m['id']) for m in members) else 'cafe' if category in CAFE else 'bulk'
        if kind == 'bulk' and name in GENERIC_NAMES:
            held.append({'key': name, 'kind': 'generic_name', 'reason': 'generic_name',
                         'places': [record(m, photos) for m in members]})
            continue
        hidden, kept = [], []
        for other in others:
            if kind == 'cafe':
                ok, why = address_agrees(rep, other)
                if not ok:
                    kept.append({**record(other, photos, rep), 'reason': why})
                    continue
            entry = {**record(other, photos, rep), 'osm': f"{other['osm_type']}/{other['osm_id']}"}
            if kind == 'cafe':
                entry['address_check'] = why
            rep_photos = {(p['url']) for p in photos_for([rep['id']]).get(rep['id'], [])}
            visible = {p['url'] for p in photos_for([other['id']]).get(other['id'], [])}
            rep_rows = conn.execute('SELECT file_title,url FROM catalog_photos WHERE place_id=?', (rep['id'],)).fetchall()
            moves = [{'file_title': r['file_title'], 'url': r['url']} for r in conn.execute(
                'SELECT file_title,url FROM catalog_photos WHERE place_id=? ORDER BY file_title', (other['id'],))
                if r['url'] in visible and r['url'] not in rep_photos
                and not any(r['file_title'] == x['file_title'] or r['url'] == x['url'] for x in rep_rows)]
            if moves:
                entry['move_photos'] = moves
            hidden.append(entry)
        rep_record = {**record(rep, photos), 'osm': f"{rep['osm_type']}/{rep['osm_id']}"}
        if hidden:
            groups.append({'key': name, 'kind': kind, 'representative': rep_record, 'hidden': hidden})
        if kept:
            held.append({'key': name, 'kind': 'cafe_address', 'representative': rep_record, 'places': kept,
                         'reason': 'addresses_do_not_agree'})
    groups.sort(key=lambda g: (['photo', 'name_variant', 'bulk', 'cafe'].index(g['kind']), g['key'], g['representative']['id']))
    held.sort(key=lambda g: (g['kind'], g['key'], (g.get('representative') or g['places'][0])['id']))
    return {
        'checked_at': '2026-12-21', 'review_source': REVIEW_SOURCE,
        'rule': '묶음마다 대표 하나만 남기고 나머지는 active=0(삭제하지 않음). 대표: 화면에 보이는 사진 수 → 면(way·relation) 우선 → 주소 → wikidata → relation·way 순 → 작은 OSM ID. '
                '카페는 주소가 같거나 한쪽만 주소가 없고 50 m 안일 때만 숨긴다. 일반 명사 이름(놀이터·쉼터 등)은 보류.',
        'groups': groups, 'held': held,
    }


def main():
    path = Path(os.environ.get('PLACE_CATALOG_DB', ''))
    if not path.is_file() or path.resolve() == (ROOT / 'catalog/places.sqlite3').resolve():
        raise SystemExit('Set PLACE_CATALOG_DB to a catalog copy taken before the duplicates were applied')
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        data = build(conn)
    finally:
        conn.close()
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    counts = {}
    for g in data['groups']:
        c = counts.setdefault(g['kind'], {'groups': 0, 'hidden': 0, 'moved_photos': 0})
        c['groups'] += 1
        c['hidden'] += len(g['hidden'])
        c['moved_photos'] += sum(len(h.get('move_photos', [])) for h in g['hidden'])
    held = {}
    for h in data['held']:
        held.setdefault(h['kind'], [0, 0])
        held[h['kind']][0] += 1
        held[h['kind']][1] += len(h['places'])
    print(json.dumps({'groups': counts, 'held(groups, places)': held}, ensure_ascii=False))


if __name__ == '__main__':
    main()
