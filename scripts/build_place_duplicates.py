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
* name variants confirmed during photo review are listed explicitly in VARIANTS;
* requester decisions (2026-12-21): 국립현대미술관 덕수궁관 is the representative of its
  pair (REPRESENTATIVES); 승학산·시약산 stay visible (REQUESTER_KEEP); every held cafe and
  generic-name member was reviewed one by one (cafe_review, GENERIC_REVIEW) and is hidden
  only when the catalog evidence shows the same place.
Hidden photos move to the representative only when it lacks the same file_title/url and
the photo is visible on the hidden record. Moves already recorded in the previous list are
kept: once their review record is re-pinned, the photo is no longer visible on the hidden id.
"""
import json
import os
from pathlib import Path
import re
import sqlite3
import unicodedata

from pipeline import place_catalog as catalog
from pipeline.place_quality import is_franchise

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
    '국립현대미술관 덕수궁관·덕수궁 미술관': ['relation/10718798', 'way/181574568'],
}
# 요청자 결정(2026-12-21): 이름·주소가 있는 덕수궁관을 대표로.
REPRESENTATIVES = {'국립현대미술관 덕수궁관·덕수궁 미술관': 'relation/10718798'}
# 요청자 결정(2026-12-21): 이름이 다르거나 멀리 떨어진 봉우리는 숨기지 않는다(같은 이름 묶음 포함).
REQUESTER_KEEP = {'승학산', '시약산'}
REQUESTER_REASON = '요청자 결정(2026-12-21): 승학산·시약산은 숨기지 않고 되살림'
# 카페 보류분 하나씩 검토(2026-12-21). 카탈로그 근거(상호·지도 ID·주소·영업시간·거리)로 판단.
CAFE_OVERRIDES = {
    'node/8825212085': ('hide', '연속 지도 ID(8825212084·85)로 한 번에 두 번 그린 점, 8 m, 상호·태그 같음: 같은 매장'),
    'way/288727079': ('hide', '맞붙은 두 건물 윤곽(15 m)에 같은 상호, 다른 주소·상호 없음: 한 카페의 두 동'),
    'node/13851760760': ('hide', '지점명(을지로1호점)까지 같은 상호가 7 m 거리: 같은 매장. 주소 번지(156·130-1)는 둘 중 하나가 잘못 입력됨'),
}
CAFE_GROUP_KEEP = {'과기대 생협 카페': '대학 생협이 캠퍼스 여러 건물에서 운영하는 매장(70–493 m): 서로 다른 매장'}
CHAIN_NAMES = {'바나프레소'}
# 일반 명사 이름 28묶음 하나씩 검토(2026-12-21). 키: 묶음 첫 장소의 지도 객체(또는 장소 하나).
GENERIC_REVIEW = {
    'way/761528940': ('unclear', '이름 없는 근린공원 면 두 개가 68 m: 한 공원의 두 구역인지 다른 공원인지 윤곽 없이 알 수 없음'),
    'way/679165588': ('keep', '213 m 떨어져 따로 그려진 공원 면'),
    'way/365947141': ('keep', '단지 안 서로 다른 놀이터 면 5개(166–228 m)'),
    'way/471321428': ('keep', '따로 그려진 놀이터 면, 56 m'),
    'way/1415118267': ('keep', '따로 그려진 놀이터 면, 48 m'),
    'way/469045532': ('keep', '따로 그려진 놀이터 면(137 m)'),
    'way/471305886': ('unclear', '놀이터 면 중심이 24 m: 같은 놀이터를 두 번 그렸는지 맞붙은 두 놀이터인지 알 수 없음'),
    'way/472356315': ('keep', '따로 그려진 놀이터 면(66·69 m)'),
    'node/11469141008': ('keep', '같은 사람이 연속 ID로 무덤 4기를 따로 표시(9 m 간격): 서로 다른 돌덧널 무덤'),
    'node/11469141010': ('keep', '같은 사람이 연속 ID로 무덤 4기를 따로 표시(9 m 간격): 서로 다른 돌방 무덤'),
    'way/895466223': ('unclear', '공원 면 두 개가 36 m: 한 광장의 두 구역인지 알 수 없음'),
    'way/470219328': ('keep', '작은 공원 면 5개(72–252 m)가 따로 그려짐'),
    'node/1451949209': ('keep', '측량 삼각점은 지점마다 따로 있음(110·500 m)'),
    'node/1451947650': ('keep', '측량 삼각점은 지점마다 따로 있음(250 m)'),
    'node/10956478593': ('keep', '성곽을 따라 연속 ID로 표시한 서로 다른 성랑 터(57–243 m)'),
    'node/10956478598': ('keep', '성곽을 따라 연속 ID로 표시한 서로 다른 성랑 터(68–143 m)'),
    'node/10956478581': ('keep', '성곽을 따라 연속 ID로 표시한 서로 다른 성랑 터(247 m)'),
    'way/475779075': ('unclear', '민락 수변공원의 두 구역일 수 있으나(166 m) 공원 경계를 알 수 없음'),
    'way/1339753687': ('unclear', '수변공원 면 두 개가 171 m: 한 공원의 두 구역인지 알 수 없음'),
    'way/1563745360': ('keep', '386 m 떨어져 따로 그려진 쉼터 면'),
    'way/1564560717': ('keep', '169 m 떨어져 따로 그려진 쉼터 면'),
    'way/1551436262': ('keep', '319 m 떨어져 따로 그려진 쉼터 면'),
    'node/12924945160': ('keep', '307 m 떨어진 서로 다른 전망 지점'),
    'way/1565059819': ('unclear', '물 면 두 개의 중심이 9 m: 같은 연못을 두 번 그렸는지 연못 두 개인지 윤곽 없이 알 수 없음'),
    'way/545679949': ('keep', '64 m 떨어진 서로 다른 정원 면'),
    'node/7135382662': ('keep', '63 m 떨어진 서로 다른 전망 지점'),
    'node/7328928059': ('keep', '한양도성을 따라 315 m 떨어진 다른 지점'),
    'way/558534153': ('keep', '32 m 떨어져 따로 그려진 화단 면'),
    'way/559363104': ('keep', '90 m 떨어진 서로 다른 휴식 공간 면'),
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


def cafe_review(rep, other, name, why):
    """(verdict, reason) for a cafe member whose address did not agree with the representative."""
    osm = f"{other['osm_type']}/{other['osm_id']}"
    if osm in CAFE_OVERRIDES:
        return CAFE_OVERRIDES[osm]
    if name in CAFE_GROUP_KEEP:
        return 'keep', CAFE_GROUP_KEEP[name]
    d = catalog.distance_m(rep['lat'], rep['lng'], other)
    if why == 'different_address':
        return 'keep', f'주소가 다름({d} m): 다른 매장'
    chain = name in CHAIN_NAMES or is_franchise(name, json.loads(other['tags']))
    if chain and d >= 100:
        return 'keep', f'체인 매장이 {d} m 떨어짐: 다른 지점'
    if chain:
        return 'unclear', f'체인 매장이 {d} m: 같은 건물·옆 지점인지 중복인지 주소·영업시간 근거 없음'
    return 'unclear', f'독립 상호가 {d} m 떨어진 두 곳: 분점·이전인지 중복인지 지도 정보로 알 수 없음'


def generic_review(members):
    """Per-member (verdict, reason) for a generic-name group; no generic group is hidden."""
    first = f"{members[0]['osm_type']}/{members[0]['osm_id']}"
    default = GENERIC_REVIEW[first]
    return [GENERIC_REVIEW.get(f"{m['osm_type']}/{m['osm_id']}", default) for m in members]


def summary_verdict(verdicts):
    verdicts = set(verdicts)
    return verdicts.pop() if len(verdicts) == 1 else 'partial' if 'hide' in verdicts else 'mixed'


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
    previous = {}
    if OUTPUT.exists():
        for g in json.loads(OUTPUT.read_text(encoding='utf-8'))['groups']:
            for h in g['hidden']:
                previous[(h['id'], g['representative']['id'])] = h.get('move_photos', [])
    candidates = []
    for g in survey['groups']:
        ids = [p['id'] for p in g['places']]
        if set(ids) & variant_ids:
            if not set(ids) <= variant_ids:
                raise ValueError(f"Variant case only partly covers survey group {g['name']}")
            continue                                                    # handled as a variant case
        kind = 'requester_keep' if g['name'] in REQUESTER_KEEP else None
        candidates.append((g['name'], [conn.execute('SELECT * FROM places WHERE id=?', (i,)).fetchone() for i in ids], kind))
    for key, refs in VARIANTS.items():
        candidates.append((key, [by_osm(ref) for ref in refs], 'name_variant'))
    photos = photo_counts_for([p['id'] for _, members, _ in candidates for p in members])
    groups, held = [], []
    for name, members, kind in candidates:
        if any(not m['active'] for m in members):
            raise ValueError(f'{name}: survey member is no longer active')
        if kind == 'requester_keep':
            held.append({'key': name, 'kind': 'requester_keep', 'verdict': 'keep', 'reason': REQUESTER_REASON,
                         'places': [{**record(m, photos), 'verdict': 'keep', 'reason': REQUESTER_REASON} for m in members]})
            continue
        members = sorted(members, key=lambda m: rep_key(m, photos))
        if name in REPRESENTATIVES:
            members.sort(key=lambda m: f"{m['osm_type']}/{m['osm_id']}" != REPRESENTATIVES[name])
        rep, others = members[0], members[1:]
        category = rep['category']
        if kind is None:
            kind = 'photo' if any(photos.get(m['id']) for m in members) else 'cafe' if category in CAFE else 'bulk'
        if kind == 'bulk' and name in GENERIC_NAMES:
            verdicts = generic_review(members)
            held.append({'key': name, 'kind': 'generic_name', 'verdict': summary_verdict(v for v, _ in verdicts),
                         'reason': '; '.join(dict.fromkeys(r for _, r in verdicts)),
                         'places': [{**record(m, photos), 'verdict': v, 'reason': r} for m, (v, r) in zip(members, verdicts)]})
            continue
        hidden, kept = [], []
        for other in others:
            review = None
            if kind == 'cafe':
                ok, why = address_agrees(rep, other)
                if not ok:
                    verdict, review = cafe_review(rep, other, name, why)
                    if verdict != 'hide':
                        kept.append({**record(other, photos, rep), 'address_check': why, 'verdict': verdict, 'reason': review})
                        continue
            entry = {**record(other, photos, rep), 'osm': f"{other['osm_type']}/{other['osm_id']}"}
            if kind == 'cafe':
                entry['address_check'] = why
            if review:
                entry['review'] = review
            rep_photos = {(p['url']) for p in photos_for([rep['id']]).get(rep['id'], [])}
            visible = {p['url'] for p in photos_for([other['id']]).get(other['id'], [])}
            rep_rows = conn.execute('SELECT file_title,url FROM catalog_photos WHERE place_id=?', (rep['id'],)).fetchall()
            carried = {(m['file_title'], m['url']) for m in previous.get((other['id'], rep['id']), [])}
            moves = [{'file_title': r['file_title'], 'url': r['url']} for r in conn.execute(
                'SELECT file_title,url FROM catalog_photos WHERE place_id=? ORDER BY file_title', (other['id'],))
                if (r['url'] in visible or (r['file_title'], r['url']) in carried) and r['url'] not in rep_photos
                and not any(r['file_title'] == x['file_title'] or r['url'] == x['url'] for x in rep_rows)]
            if moves:
                entry['move_photos'] = moves
            hidden.append(entry)
        rep_record = {**record(rep, photos), 'osm': f"{rep['osm_type']}/{rep['osm_id']}"}
        if hidden:
            groups.append({'key': name, 'kind': kind, 'representative': rep_record, 'hidden': hidden})
        if kept:
            held.append({'key': name, 'kind': 'cafe_address', 'representative': rep_record, 'places': kept,
                         'verdict': summary_verdict([p['verdict'] for p in kept] + ['hide'] * len(hidden)),
                         'reason': '; '.join(dict.fromkeys(p['reason'] for p in kept))})
    groups.sort(key=lambda g: (['photo', 'name_variant', 'bulk', 'cafe'].index(g['kind']), g['key'], g['representative']['id']))
    held.sort(key=lambda g: (g['kind'], g['key'], (g.get('representative') or g['places'][0])['id']))
    return {
        'checked_at': '2026-12-21', 'review_source': REVIEW_SOURCE,
        'rule': '묶음마다 대표 하나만 남기고 나머지는 active=0(삭제하지 않음). 대표: 화면에 보이는 사진 수 → 면(way·relation) 우선 → 주소 → wikidata → relation·way 순 → 작은 OSM ID. '
                '카페는 주소가 같거나 한쪽만 주소가 없고 50 m 안일 때 숨기고, 나머지는 하나씩 검토해 같은 장소라는 근거가 있을 때만 숨긴다. '
                '일반 명사 이름(놀이터·쉼터 등)도 하나씩 검토했다. held의 verdict: keep(다른 장소) · unclear(판단 근거 부족). '
                '요청자 결정(2026-12-21): 덕수궁관을 대표로, 승학산·시약산은 숨기지 않음.',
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
    if OUTPUT.exists():                                                 # keep the second round (2026-12-28)
        from scripts.build_place_duplicates_2 import carry_over
        data = carry_over(data, json.loads(OUTPUT.read_text(encoding='utf-8')))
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
