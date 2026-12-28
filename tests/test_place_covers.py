"""Reviewed cover photos (pipeline/place_covers): one photo per place comes first, whatever a re-import stores."""
import json
import shutil
import sqlite3
from pathlib import Path

import pytest

from api import catalog_media
from pipeline import catalog_photos as photos, place_covers as covers, place_duplicates
from pipeline.photo_identity import source_key
from pipeline.photo_subjects import SPACE_PHOTOS

ROOT = Path(__file__).resolve().parents[1]
COMMONS = 'https://commons.wikimedia.org/wiki/File:'


def photo(name, url=None, source=None):
    return {'url': url or f'https://upload.wikimedia.org/{name}', 'source_url': source or COMMONS + name}


def test_listed_photo_comes_first_and_the_rest_keep_their_order(monkeypatch):
    a, b, c = photo('a.jpg'), photo('b.jpg'), photo('c.jpg')
    monkeypatch.setattr(covers, 'COVERS', {'p': {'photo_url': c['url'], 'source_url': c['source_url']}})
    assert covers.cover_first('p', [a, b, c]) == [c, a, b]
    assert covers.cover_first('p', [c, a, b]) == [c, a, b]
    assert covers.cover_first('other', [a, b, c]) == [a, b, c]
    # The listed photo is gone: the normal order stays.
    assert covers.cover_first('p', [a, b]) == [a, b] and covers.cover_first('p', []) == []


def test_commons_photo_is_recognised_in_another_size_but_a_shared_source_page_is_not_enough(monkeypatch):
    a, b = photo('a.jpg'), photo('경복궁 1.jpg', url='https://thumb.wikimedia.org/500px-1.jpg')
    monkeypatch.setattr(covers, 'COVERS', {
        'p': {'photo_url': 'https://thumb.wikimedia.org/960px-1.jpg', 'source_url': COMMONS + '%EA%B2%BD%EB%B3%B5%EA%B6%81_1.jpg'},
        'k': {'photo_url': 'https://tong.visitkorea.or.kr/2.jpg', 'source_url': 'https://www.data.go.kr/list'}})
    assert covers.cover_first('p', [a, b]) == [b, a]
    one, two = (photo('', f'https://tong.visitkorea.or.kr/{n}.jpg', 'https://www.data.go.kr/list') for n in (1, 2))
    assert covers.cover_first('k', [one, two]) == [two, one] and covers.cover_first('k', [one]) == [one]


@pytest.fixture
def shipped(tmp_path, monkeypatch):
    path = tmp_path / 'places.sqlite3'
    shutil.copyfile(ROOT / 'catalog/places.sqlite3', path)
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    return path


def shown(ids, path):
    return {pid: [(p['url'], p['source_url']) for p in found] for pid, found in photos.photos_for(ids, path).items()}


def test_every_listed_cover_is_shown_and_only_listed_places_are_reordered(shipped, monkeypatch):
    rows = list(covers.COVERS.values())
    assert rows and all(r['shows'] and r['checked_at'] for r in rows)
    with sqlite3.connect(shipped) as conn:
        active = dict(conn.execute('SELECT id, name FROM places WHERE active=1'))
    assert all(place_duplicates.canonical(r['place_id']) == r['place_id'] in active for r in rows)
    served = catalog_media.photos_for(covers.COVERS)
    for r in rows:
        assert (served[r['place_id']][0]['url'], served[r['place_id']][0]['source_url']) == (r['photo_url'], r['source_url']), r['place_name']
    ids = list(active)
    listed = {}
    for start in range(0, len(ids), 400):
        listed.update(shown(ids[start:start + 400], shipped))
    monkeypatch.setattr(covers, 'COVERS', {})
    for start in range(0, len(ids), 400):
        for pid, plain in shown(ids[start:start + 400], shipped).items():
            if pid in {r['place_id'] for r in rows}:
                assert sorted(plain) == sorted(listed[pid])          # same photos, only the order differs
            else:
                assert plain == listed[pid]


class Commons:
    """Answers a full re-import from the rows a catalog holds, as Wikidata and Commons would."""

    def __init__(self, database, gone=()):
        self.entities, self.members, self.pages = {}, {}, {}
        with sqlite3.connect(database) as conn:
            conn.row_factory = sqlite3.Row
            for r in conn.execute("""SELECT c.*, p.tags FROM catalog_photos c JOIN places p ON p.id=c.place_id
                                     WHERE c.match_method LIKE 'wikidata:%'"""):
                title = r['file_title']
                if title in gone:
                    continue
                self.pages[title] = {'title': title, 'imageinfo': [{
                    'mime': 'image/jpeg', 'width': r['width'], 'height': r['height'], 'url': r['original_url'],
                    'thumburl': r['url'], 'descriptionurl': r['source_url'],
                    'extmetadata': {'LicenseShortName': {'value': r['license']}, 'LicenseUrl': {'value': r['license_url']},
                                    'Attribution': {'value': r['attribution']}}}]}
                for qid in json.loads(r['tags']).get('wikidata', '').split(';'):
                    claims = self.entities.setdefault(qid.strip(), {})
                    prop = r['match_method'].partition(':')[2]
                    value = r['match_ref'].removeprefix('Category:') if prop == 'P373' else title.removeprefix('File:')
                    if prop == 'P373':
                        self.members.setdefault(r['match_ref'], set()).add(title)
                    claims.setdefault(prop, set()).add(value)

    def get(self, endpoint, params):
        if params['action'] == 'wbgetentities':
            return {'entities': {qid: {'id': qid, 'claims': {
                prop: [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': v}}} for v in sorted(values)]
                for prop, values in self.entities.get(qid, {}).items()}} for qid in params.get('ids', '').split('|')}}
        if params.get('list') == 'categorymembers':
            return {'query': {'categorymembers': [{'title': t} for t in sorted(self.members.get(params['cmtitle'], ()))]}}
        return {'query': {'pages': {str(i): self.pages[t] for i, t in enumerate(params['titles'].split('|')) if t in self.pages}}}


def test_full_reimport_keeps_photos_moved_off_hidden_duplicates(shipped, monkeypatch):
    """link() deletes what it cannot find again, and the kept places have no wikidata tag of their own."""
    moved = {(rep, title) for entry in place_duplicates.entries().values() for rep in [entry['representative']['id']]
             for title in {m['file_title'] for m in entry.get('move_photos', [])} if title.startswith('File:')}
    kept = {rep for rep, _ in moved}
    # Before the round: the state Commons still describes, with every photo on the record that was hidden.
    before = shipped.with_name('commons.sqlite3')
    shutil.copyfile(shipped, before)
    with sqlite3.connect(before) as conn:
        for entry in place_duplicates.entries().values():
            for m in entry.get('move_photos', []):
                conn.execute('UPDATE catalog_photos SET place_id=? WHERE place_id=? AND file_title=?',
                             (entry['id'], entry['representative']['id'], m['file_title']))
    with sqlite3.connect(shipped) as conn:
        conn.execute(f"UPDATE places SET active=0 WHERE id NOT IN ({','.join('?' * len(kept))})", sorted(kept))

    def stored():
        with sqlite3.connect(shipped) as conn:
            return {(r[0], r[1]): r[2:] for r in conn.execute(
                """SELECT place_id, file_title, url, source_url, license, license_url, attribution, match_method, match_ref
                   FROM catalog_photos""") if (r[0], r[1]) in moved or r[0] in kept}
    first, order = stored(), shown(kept, shipped)
    assert len(moved) >= 74 and moved <= set(first)
    photos.link(Commons(before))
    assert stored() == first                      # nothing lost, nothing extra (the photos left behind stay behind)
    assert shown(kept, shipped) == order
    # A file that is gone from Commons still goes, and the place falls back to the next photo.
    lake = next(r for r in covers.COVERS.values() if r['place_name'] == '석촌호수')
    photos.link(Commons(before, gone={lake['file_title']}))
    assert set(first) - set(stored()) == {(lake['place_id'], lake['file_title'])}
    assert shown([lake['place_id']], shipped)[lake['place_id']] == [p for p in order[lake['place_id']] if p[1] != lake['source_url']]


def test_cover_survives_a_reimport_and_falls_back_when_the_photo_is_gone(shipped, monkeypatch):
    commons = [r for r in covers.COVERS.values() if source_key(r['source_url'])]
    ids = [r['place_id'] for r in commons]
    with sqlite3.connect(shipped) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute(f"SELECT * FROM catalog_photos WHERE place_id IN ({','.join('?' * len(ids))})", ids)]
    # A re-import writes the importer's own priority and may store another thumbnail size.
    again = [{**r, 'url': r['url'].replace('/960px-', '/1280px-'), 'priority': 40 if r['source_url'] == covers.COVERS[r['place_id']]['source_url'] else 1}
             for r in rows if source_key(r['source_url'])]
    photos.store_photos(again, shipped)
    after = photos.photos_for(ids, shipped)
    # Places with a per-photo space review hide any unreviewed rendition, listed cover or not.
    assert [r['place_name'] for r in commons if r['place_id'] not in SPACE_PHOTOS
            and after[r['place_id']][0]['source_url'] != r['source_url']] == []
    # The photo disappears: the place shows what the normal order gives.
    with sqlite3.connect(shipped) as conn:
        conn.executemany('DELETE FROM catalog_photos WHERE place_id=? AND source_url=?', [(r['place_id'], r['source_url']) for r in commons])
    without = shown(ids, shipped)
    monkeypatch.setattr(covers, 'COVERS', {})
    assert without == shown(ids, shipped) and all(r['source_url'] not in [s for _, s in without.get(r['place_id'], [])] for r in commons)
