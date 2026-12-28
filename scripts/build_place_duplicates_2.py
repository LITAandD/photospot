"""Second duplicate round (2026-12-28): places the exact-name survey of round one could not find.

Decisions are written by hand in deploy/data/place_duplicates_20261228.json (why: deploy/
CATALOG_DUPLICATES_20261228.md). This script turns them into the lists the service reads:

  PLACE_CATALOG_DB=<copy taken before this round> python -m scripts.build_place_duplicates_2 build
  python -m scripts.build_place_duplicates_2 apply --db <catalog copy>

build  adds the groups to pipeline/data/place_duplicates.json and points the review records of
       moved photos (reviewed_tourism_photos.json, photo-round*/approved.json) at the new place;
       the photo, licence, credit and review text stay as they are. Running it again changes nothing.
apply  hides the listed records, moves the listed photos (pipeline/place_duplicates.apply) and
       moves the photos under photo_corrections, which were on a different place of the same name.
"""
import argparse
import json
import os
from pathlib import Path
import sqlite3

from pipeline import place_catalog as catalog, place_duplicates as duplicates

ROOT = catalog.ROOT
DECISIONS = ROOT / 'deploy/data/place_duplicates_20261228.json'
OUTPUT = ROOT / 'pipeline/data/place_duplicates.json'
TOURISM = ROOT / 'deploy/data/reviewed_tourism_photos.json'
CATEGORY_KEYS = ('id', 'name', 'category', 'address', 'lat', 'lng', 'source_url')


def load(path):
    return json.loads(path.read_text(encoding='utf-8'))


def save(path, data):
    """Same layout as the file on disk: indent 1, its line ending and its final newline (or none)."""
    raw = path.read_bytes()
    text = json.dumps(data, ensure_ascii=False, indent=1) + ('\n' if raw.endswith(b'\n') else '')
    path.write_bytes((text.replace('\n', '\r\n') if b'\r\n' in raw else text).encode('utf-8'))


def carry_over(data, previous):
    """Keep the groups of a later round (own review_source) when round one is rebuilt."""
    later = [g for g in previous['groups'] if 'review_source' in g]
    placed = {h['id'] for g in later for h in g['hidden']} | {g['representative']['id'] for g in later}
    hidden = {h['id'] for g in later for h in g['hidden']}
    groups = [g for g in data['groups'] if g['representative']['id'] not in hidden]
    held = [h for h in data['held'] if not {p['id'] for p in h['places']} <= placed]
    return {**data, 'groups': groups + later,
            'held': held + [h for h in previous['held'] if 'review_source' in h]}


def record(place, photos, rep=None):
    out = {'id': place['id'], 'source_url': place['source_url'], 'name': place['name'], 'category': place['category'],
           'address': place['address'], 'photos': len(photos.get(place['id'], [])),
           'osm': f"{place['osm_type']}/{place['osm_id']}"}
    if rep is not None:
        out['distance_m'] = catalog.distance_m(rep['lat'], rep['lng'], place)
    return out


def build(conn, decisions, previous):
    from api.catalog_media import photos_for

    def by_osm(ref):
        kind, osm_id = ref.split('/')
        return conn.execute('SELECT * FROM places WHERE osm_type=? AND osm_id=?', (kind, int(osm_id))).fetchone()

    source, checked = decisions['review_source'], decisions['checked_at']
    not_moved = {(p['place'], p['file_title']) for p in decisions['photos_not_moved']}
    # Once a review record is re-pinned the photo is no longer visible on the hidden id: keep the first result.
    done = {(h['id'], g['representative']['id']): h for g in previous['groups'] if g.get('review_source') == source
            for h in g['hidden']}
    first_round = {g['representative']['id']: g for g in previous['groups'] if 'review_source' not in g}
    merged = {h['id']: h.get('merged_from') for h in done.values()}
    groups, held = [], []
    for decision in decisions['groups']:
        rep, others = by_osm(decision['keep']), [by_osm(ref) for ref in decision['hide']]
        if not rep['active']:
            raise ValueError(f"{decision['keep']} is not active")
        photos = photos_for([rep['id'], *(p['id'] for p in others)])
        rows = conn.execute('SELECT file_title,url FROM catalog_photos WHERE place_id=?', (rep['id'],)).fetchall()
        taken = {r['file_title'] for r in rows} | {r['url'] for r in rows}
        hidden = []
        for ref, other in zip(decision['hide'], others):
            entry = done.get((other['id'], rep['id']))
            if entry is None:
                visible = {p['url'] for p in photos.get(other['id'], [])}
                moves = [{'file_title': r['file_title'], 'url': r['url']} for r in conn.execute(
                    'SELECT file_title,url FROM catalog_photos WHERE place_id=? ORDER BY file_title', (other['id'],))
                    if r['url'] in visible and not {r['file_title'], r['url']} & taken and (ref, r['file_title']) not in not_moved]
                entry = {**record(other, photos, rep), **({'move_photos': moves} if moves else {})}
            hidden.append({**entry, 'review': decision['evidence']})
            # A round-one representative that is hidden now hands its own hidden records on.
            for old in first_round.get(other['id'], {}).get('hidden', []):
                place = conn.execute('SELECT * FROM places WHERE id=?', (old['id'],)).fetchone()
                hidden.append({**old, 'distance_m': catalog.distance_m(rep['lat'], rep['lng'], place), 'merged_from': other['id']})
            hidden += [h for (pid, target), h in done.items() if target == rep['id'] and merged.get(pid) == other['id']]
        old = next((g for g in previous['groups'] if g.get('review_source') == source
                    and g['representative']['id'] == rep['id']), None)
        groups.append({'key': rep['name'], 'kind': 'photo' if any(photos.values()) or any(h['photos'] for h in hidden) else 'name_variant',
                       'checked_at': checked, 'review_source': source,
                       'representative': old['representative'] if old else record(rep, photos), 'hidden': hidden})
    known = {frozenset(p['id'] for p in h['places']) for h in previous['held'] if 'review_source' not in h}
    for decision in decisions['held']:
        places = [by_osm(ref) for ref in decision['places']]
        if frozenset(p['id'] for p in places) in known:
            continue                                                    # still held from round one
        photos = photos_for([p['id'] for p in places])
        held.append({'key': '·'.join(p['name'] for p in places), 'kind': 'name_variant', 'checked_at': checked, 'review_source': source,
                     'verdict': 'unclear', 'reason': decision['reason'],
                     'places': [{**record(p, photos), 'verdict': 'unclear', 'reason': decision['reason']} for p in places]})
    first = {**previous, 'groups': [g for g in previous['groups'] if 'review_source' not in g],
             'held': [h for h in previous['held'] if 'review_source' not in h]}
    return carry_over(first, {'groups': groups, 'held': held})


def repin(conn, moves, checked, source):
    """Point the review record of each moved photo at its new place. moves: (from id, to id, file title, url, reason)."""
    files = [TOURISM, *sorted((ROOT / 'deploy').glob('photo-round*/approved.json'))]
    data, changed = {path: load(path) for path in files}, {}
    for old_id, new_id, title, url, reason in moves:
        old, new = (conn.execute('SELECT * FROM places WHERE id=?', (pid,)).fetchone() for pid in (old_id, new_id))
        for path, rows in data.items():
            for i, row in enumerate(rows):
                photo_url = row['photo']['url'] if path == TOURISM else row['app_url']
                if row['place']['id'] != old_id or photo_url != url:
                    continue
                before = row['place']
                place = {**before, **{k: new[k] for k in CATEGORY_KEYS if k in before}}
                note = (f"{'같은 장소의 중복 등록' if reason == duplicates.REASON else '이름이 같은 다른 장소'}"
                        f"({old['osm_type']}/{old['osm_id']})에서 {new['osm_type']}/{new['osm_id']}로 옮김. "
                        '사진·라이선스·출처·검수 내용은 그대로.')
                hit = row.get('provider_place') or {}
                if hit.get('mapx'):
                    note += f" 공통정보 좌표와 새 장소 좌표 거리 {catalog.distance_m(float(hit['mapy']), float(hit['mapx']), new)}m."
                rows[i] = {**row, 'place': place, 'place_repinned': {'from': before, 'reason': reason, 'checked_at': checked,
                                                                     'review_source': source, 'note': note}}
                changed.setdefault(path, []).append(title)
    for path in changed:
        save(path, data[path])
    return {path.relative_to(ROOT).as_posix(): titles for path, titles in changed.items()}


def corrections(conn, decisions):
    for item in decisions['photo_corrections']:
        pair = [conn.execute('SELECT * FROM places WHERE osm_type=? AND osm_id=?', (ref.split('/')[0], int(ref.split('/')[1]))).fetchone()
                for ref in (item['from'], item['to'])]
        yield (*pair, item['file_title'])


def apply(conn, decisions):
    """Returns the report of place_duplicates.apply plus the corrected photos. Running it again changes nothing."""
    report = {**duplicates.apply(conn), 'corrected_photos': []}
    for old, new, title in corrections(conn, decisions):
        photo = conn.execute('SELECT * FROM catalog_photos WHERE place_id=? AND file_title=?', (old['id'], title)).fetchone()
        if photo is None:
            continue
        conn.execute('UPDATE catalog_photos SET place_id=?, match_ref=? WHERE place_id=? AND file_title=?',
                     (new['id'], duplicates._repinned_manifest_ref(photo['match_ref'], old, new), old['id'], title))
        report['corrected_photos'].append((old['id'], new['id'], title))
    return report


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('step', choices=['build', 'apply'])
    ap.add_argument('--db', default=os.environ.get('PLACE_CATALOG_DB', ''), help='catalog COPY (never catalog/places.sqlite3)')
    args = ap.parse_args()
    path = Path(args.db).resolve()
    if not path.is_file() or path in {(ROOT / 'catalog/places.sqlite3').resolve(), Path(catalog.DEFAULT_DB).resolve()}:
        ap.error('Pass a catalog copy')
    os.environ['PLACE_CATALOG_DB'] = str(path)
    decisions = load(DECISIONS)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    try:
        if args.step == 'apply':
            with conn:
                report = apply(conn, decisions)
            print(json.dumps({k: len(v) for k, v in report.items()}, ensure_ascii=False), *report['skipped'])
            return
        data = build(conn, decisions, load(OUTPUT))
        moves = [(h['id'], g['representative']['id'], m['file_title'], m['url'], duplicates.REASON)
                 for g in data['groups'] if g.get('review_source') == decisions['review_source']
                 for h in g['hidden'] for m in h.get('move_photos', [])]
        for old, new, title in corrections(conn, decisions):
            photo = conn.execute('SELECT url FROM catalog_photos WHERE place_id=? AND file_title=?', (old['id'], title)).fetchone()
            if photo:
                moves.append((old['id'], new['id'], title, photo['url'], 'photo_of_another_place'))
        pinned = repin(conn, moves, decisions['checked_at'], decisions['review_source'])
    finally:
        conn.close()
    save(OUTPUT, data)
    added = [g for g in data['groups'] if 'review_source' in g]
    print(json.dumps({'groups': len(data['groups']), 'hidden': sum(len(g['hidden']) for g in data['groups']),
                      'this_round': {'groups': len(added), 'hidden': sum('merged_from' not in h for g in added for h in g['hidden']),
                                     'moved_photos': len(moves)}, 'held': len(data['held']), 'repinned': pinned}, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
