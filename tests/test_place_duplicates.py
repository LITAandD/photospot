"""Reviewed duplicate places (A안, deploy/CATALOG_DUPLICATES_20261221.md).

Hidden records stay hidden on re-import, and every id-based lookup (detail, saved places,
photos, likes) resolves a hidden id to its representative instead of losing it.
"""
import json
from pathlib import Path
import shutil
import sqlite3
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from pipeline import place_catalog as catalog, place_duplicates as duplicates, place_quality as quality
from pipeline import catalog_photos as photos

ROOT = Path(__file__).resolve().parents[1]
REP_URL, HIDDEN_URL = 'https://www.openstreetmap.org/way/7001', 'https://www.openstreetmap.org/node/7002'
REP_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, REP_URL))
HIDDEN_ID = str(uuid.uuid5(uuid.NAMESPACE_URL, HIDDEN_URL))
PROFILE = dict(gender='female', height_cm=170, pc_season='spring_warm', pc_subtone='light', body_type='wave', mbti='INFP')


def clear_caches():
    for fn in (duplicates._data, duplicates.entries, duplicates._by_id, duplicates._aliases):
        fn.cache_clear()
    duplicates._valid_cache.clear()


@pytest.fixture
def manifest(tmp_path, monkeypatch):
    data = {'checked_at': '2026-12-21', 'review_source': 'test', 'rule': 'test', 'held': [], 'groups': [{
        'key': '테스트 미술관', 'kind': 'photo',
        'representative': {'id': REP_ID, 'source_url': REP_URL, 'name': '테스트 미술관'},
        'hidden': [{'id': HIDDEN_ID, 'source_url': HIDDEN_URL, 'name': '테스트 미술관', 'osm': 'node/7002'}]}]}
    path = tmp_path / 'place_duplicates.json'
    path.write_text(json.dumps(data, ensure_ascii=False), encoding='utf-8')
    monkeypatch.setattr(duplicates, 'MANIFEST', path)
    clear_caches()
    yield data
    clear_caches()


def overpass(name='테스트 미술관'):
    return {'elements': [
        {'type': 'way', 'id': 7001, 'center': {'lat': 37.5796, 'lon': 126.977}, 'tags': {'name': '테스트 미술관', 'tourism': 'museum'}},
        {'type': 'node', 'id': 7002, 'lat': 37.5797, 'lon': 126.977, 'tags': {'name': name, 'tourism': 'museum'}},
        {'type': 'node', 'id': 7003, 'lat': 37.5799, 'lon': 126.977, 'tags': {'name': '다른 카페', 'amenity': 'cafe'}}]}


def import_before_review():
    """The catalog as it was before the duplicate review: both records active."""
    rule = duplicates.hidden_reason
    duplicates.hidden_reason = lambda *_: None
    try:
        catalog.import_response('seoul', overpass())
    finally:
        duplicates.hidden_reason = rule


@pytest.fixture
def catalog_db(tmp_path, monkeypatch, manifest):
    path = tmp_path / 'public.sqlite3'
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    import_before_review()
    with catalog.connect() as conn:
        quality.reconcile(conn)
    from tests.test_catalog_photos import image_page
    photos.store_photos([{**photos.reusable_image(image_page()), 'place_id': REP_ID,
                          'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': 1}], path)
    return path


def active(path, pid):
    with sqlite3.connect(path) as conn:
        return conn.execute('SELECT active FROM places WHERE id=?', (pid,)).fetchone()[0]


def test_reimport_and_reconcile_keep_a_reviewed_duplicate_hidden(catalog_db):
    assert active(catalog_db, REP_ID) == 1 and active(catalog_db, HIDDEN_ID) == 0
    # A record switched back on (e.g. by an older import) is hidden again by reconcile.
    with catalog.connect() as conn:
        conn.execute('UPDATE places SET active=1 WHERE id=?', (HIDDEN_ID,))
        changes = quality.reconcile(conn)
    assert [(c['id'], c['reason'], c['review_source']) for c in changes] == [(HIDDEN_ID, 'duplicate_of_reviewed_place', 'test')]
    assert active(catalog_db, HIDDEN_ID) == 0
    # Re-importing the same OSM response never reactivates it; the row itself is kept.
    catalog.import_response('seoul', overpass())
    assert active(catalog_db, HIDDEN_ID) == 0 and active(catalog_db, REP_ID) == 1
    # A renamed OSM object is a different review subject and comes back.
    catalog.import_response('seoul', overpass(name='새 이름 갤러리'))
    assert active(catalog_db, HIDDEN_ID) == 1


def test_apply_hides_moves_listed_photos_and_is_idempotent(tmp_path, monkeypatch, manifest):
    path = tmp_path / 'copy.sqlite3'
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    import_before_review()
    assert active(path, HIDDEN_ID) == 1
    from tests.test_catalog_photos import image_page
    page = photos.reusable_image(image_page())
    photos.store_photos([{**page, 'place_id': HIDDEN_ID, 'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': 1}], path)
    manifest['groups'][0]['hidden'][0]['move_photos'] = [{'file_title': page['file_title'], 'url': page['url']}]
    duplicates.MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False), encoding='utf-8')
    clear_caches()
    with sqlite3.connect(path) as conn:
        conn.row_factory = sqlite3.Row
        first = duplicates.apply(conn)
        second = duplicates.apply(conn)
        moved = conn.execute('SELECT place_id, license, attribution FROM catalog_photos').fetchall()
    assert first['hidden'] == [HIDDEN_ID] and len(first['moved_photos']) == 1
    assert second == {'hidden': [], 'moved_photos': [], 'skipped': []}
    assert [tuple(r) for r in moved] == [(REP_ID, page['license'], page['attribution'])]


def test_hidden_id_resolves_to_representative_for_detail_and_saved_places(catalog_db, monkeypatch):
    from api.main import create_app
    from api.config import Settings
    from api.auth import current_user
    from api.db import get_conn
    from api import routes, catalog_bridge
    assert catalog_bridge.find(HIDDEN_ID)['id'] == REP_ID
    assert set(catalog_bridge.find_many([HIDDEN_ID, REP_ID])) == {HIDDEN_ID, REP_ID}
    saved = []
    class Conn:
        def cursor(self, **kwargs): return self
        def __enter__(self): return self
        def __exit__(self, *args): pass
        def execute(self, sql, args):
            self.sql = sql
            if sql.startswith('INSERT INTO catalog_bookmarks') and str(args[1]) not in saved: saved.append(str(args[1]))
            if sql.startswith('DELETE FROM catalog_bookmarks'): saved[:] = [p for p in saved if p not in map(str, args[1])]
        def fetchall(self):
            if 'catalog_bookmarks' not in self.sql: return []
            return [{'place_id': p, 'created_at': 0, 'store': 'catalog'} for p in saved]
    app = create_app(Settings(recommendation_backend='catalog'))
    app.dependency_overrides[current_user] = lambda: SimpleNamespace(id='user', is_admin=False)
    app.dependency_overrides[get_conn] = lambda: Conn()
    monkeypatch.setattr(routes, '_profile', lambda *_: PROFILE)
    client = TestClient(app)
    detail = client.get('/v1/places/' + HIDDEN_ID, params={'date': '2026-12-21'})
    assert detail.status_code == 200 and detail.json()['place_id'] == REP_ID and detail.json()['photos']
    # Saving through an old link stores the representative.
    assert client.put('/v1/me/bookmarks/' + HIDDEN_ID).status_code == 204 and saved == [REP_ID]
    # Ids saved before the duplicate was hidden: both show once, as the representative.
    saved[:] = [HIDDEN_ID, REP_ID]
    listed = client.get('/v1/me/bookmarks').json()
    assert [b['place_id'] for b in listed] == [REP_ID] and listed[0]['cover_photo']
    saved[:] = [HIDDEN_ID]
    assert [b['place_id'] for b in client.get('/v1/me/bookmarks').json()] == [REP_ID]
    # Removing the representative (what the detail screen sends) also removes the old id.
    saved[:] = [HIDDEN_ID, REP_ID]
    assert client.delete('/v1/me/bookmarks/' + REP_ID).status_code == 204 and saved == []


def test_renamed_hidden_record_is_its_own_place_again(catalog_db):
    """Review #84: once OSM renames a hidden record, the review no longer applies, so the id
    must stop redirecting to the old representative (the same condition as hidden_reason)."""
    from api import catalog_bridge
    assert duplicates.canonical(HIDDEN_ID) == REP_ID and duplicates.aliases_of(REP_ID) == (HIDDEN_ID,)
    catalog.import_response('seoul', overpass(name='새 이름 갤러리'))
    assert active(catalog_db, HIDDEN_ID) == 1
    assert duplicates.canonical(HIDDEN_ID) == HIDDEN_ID and duplicates.aliases_of(REP_ID) == ()
    renamed = catalog_bridge.find(HIDDEN_ID)
    assert renamed['id'] == HIDDEN_ID and renamed['name'] == '새 이름 갤러리'
    assert set(catalog_bridge.find_many([HIDDEN_ID, REP_ID])) == {HIDDEN_ID, REP_ID}
    assert catalog_bridge.find_many([HIDDEN_ID])[HIDDEN_ID]['id'] == HIDDEN_ID


def test_preview_saved_summaries_and_detail_follow_the_representative(catalog_db):
    from api.preview import app
    with TestClient(app) as client:
        missing = str(uuid.uuid4())          # e.g. a saved place that is no longer displayable
        summary = client.post('/preview/places/summary', json={'place_ids': [missing, HIDDEN_ID, REP_ID], 'visit_date': '2026-12-21'})
        assert summary.status_code == 200
        # Each found id says which id was asked for, so the browser maps it whatever else is missing.
        assert [(p['requested_id'], p['place_id']) for p in summary.json()] == [(HIDDEN_ID, REP_ID), (REP_ID, REP_ID)]
        detail = client.post('/preview/evaluate', json={'visit_date': '2026-12-21', 'profile': {}, 'place_ids': [HIDDEN_ID], 'include_gallery': True})
        assert detail.status_code == 200 and list(detail.json()['places']) == [REP_ID]
        page = client.get(f'/preview/places/{HIDDEN_ID}/photos')
        assert page.status_code == 200 and page.json()['total'] == 1


def test_likes_saved_under_a_hidden_id_count_for_the_representative(monkeypatch, catalog_db):
    from api import photo_likes as likes
    monkeypatch.setattr(likes, 'available', lambda: True)
    asked = []
    def fake_read(ids, identity):
        asked.append(sorted(ids))
        return ({(REP_ID, 'p1'): {'like_count': 2, 'liked': False}, (HIDDEN_ID, 'p1'): {'like_count': 1, 'liked': True},
                 (HIDDEN_ID, 'p2'): {'like_count': 3, 'liked': False}},
                [{'place_id': HIDDEN_ID, 'photo_id': 'p2', 'photo_url': 'u'}, {'place_id': REP_ID, 'photo_id': 'p1', 'photo_url': 'r'},
                 {'place_id': HIDDEN_ID, 'photo_id': 'p1', 'photo_url': 'stale'}])
    monkeypatch.setattr(likes, '_read', fake_read)
    votes, evidence, enabled = likes.read([REP_ID])
    assert enabled and asked == [sorted([REP_ID, HIDDEN_ID])]
    assert votes == {(REP_ID, 'p1'): {'like_count': 3, 'liked': True}, (REP_ID, 'p2'): {'like_count': 3, 'liked': False}}
    assert sorted((r['place_id'], r['photo_id'], r['photo_url']) for r in evidence) == [(REP_ID, 'p1', 'r'), (REP_ID, 'p2', 'u')]


# --- the shipped snapshot -------------------------------------------------------------
@pytest.fixture
def shipped(tmp_path, monkeypatch):
    db = tmp_path / 'public.sqlite3'
    shutil.copyfile(ROOT / 'catalog/places.sqlite3', db)
    monkeypatch.setenv('PLACE_CATALOG_DB', str(db))
    clear_caches()
    return db


def test_shipped_snapshot_has_one_active_place_per_processed_group(shipped):
    data = json.loads(duplicates.MANIFEST.read_text(encoding='utf-8'))
    with sqlite3.connect(shipped) as conn:
        state = dict(conn.execute('SELECT id, active FROM places'))
    assert data['groups'] and all(state[g['representative']['id']] == 1 for g in data['groups'])
    hidden = [h['id'] for g in data['groups'] for h in g['hidden']]
    assert len(hidden) == len(set(hidden)) == 232 + 53 and all(state[pid] == 0 for pid in hidden)
    # Held groups (different cafe addresses, generic names) were left unchanged.
    assert all(state[p['id']] == 1 for h in data['held'] for p in h['places'])
    # Applying the reviewed lists to the shipped snapshot again changes nothing.
    from scripts import build_place_duplicates_2 as second
    with sqlite3.connect(shipped) as conn:
        conn.row_factory = sqlite3.Row
        assert duplicates.apply(conn) == {'hidden': [], 'moved_photos': [], 'skipped': []}
        assert not any(second.apply(conn, second.load(second.DECISIONS)).values())


def test_second_round_matches_its_decisions_and_survives_a_rebuild_of_the_first(shipped):
    from scripts import build_place_duplicates_2 as second
    data, decisions = second.load(second.OUTPUT), second.load(second.DECISIONS)
    later = [g for g in data['groups'] if 'review_source' in g]
    assert [(g['representative']['osm'], [h['osm'] for h in g['hidden'] if 'merged_from' not in h], g['hidden'][0]['review'])
            for g in later] == [(d['keep'], d['hide'], d['evidence']) for d in decisions['groups']]
    assert sum(len(d['hide']) for d in decisions['groups']) == 53
    assert all((ROOT / g['review_source']).is_file() for g in later)
    names = {g['representative']['name'] for g in later}
    # Team decisions: the full name of the private hall stays, and lake and park are one place.
    assert {'한국SGI성북문화회관', '석촌호수', '리움'} <= names and not {'성북문화회관', '송파나루공원'} & names
    # A round-one representative hidden now hands its records to the new one instead of forming a chain.
    museum = next(g for g in later if g['representative']['name'] == '정동진시간박물관')
    assert sorted(h.get('merged_from') is None for h in museum['hidden']) == [False] * 5 + [True]
    with sqlite3.connect(shipped) as conn:
        for hidden in museum['hidden']:
            assert duplicates.canonical(hidden['id']) == museum['representative']['id']
        # The two photos the review left behind did not move.
        kept = {(p['place'], p['file_title']) for p in decisions['photos_not_moved']}
        assert {(f'{kind}/{ref}', title) for kind, ref, title in conn.execute(
            'SELECT osm_type, osm_id, file_title FROM catalog_photos c JOIN places p ON p.id=c.place_id')} >= kept
    first = {**data, 'groups': [g for g in data['groups'] if 'review_source' not in g],
             'held': [h for h in data['held'] if 'review_source' not in h]}
    assert second.carry_over(first, data) == data


def test_moved_photos_show_on_the_representative(shipped):
    from api.catalog_media import photos_for
    data = json.loads(duplicates.MANIFEST.read_text(encoding='utf-8'))
    moves = [(g['key'], g['representative']['id'], m['url']) for g in data['groups'] for h in g['hidden'] for m in h.get('move_photos', [])]
    assert {key for key, _, _ in moves} == {
        '국립민속박물관', '송정해수욕장', '국립현대미술관 덕수궁관·덕수궁 미술관',
        # second round (2026-12-28)
        '덕수궁 중명전', '가회동백인제가옥', '사근진해수욕장', '가시연습지', '사라봉공원', '이촌한강공원', '리움', '사비나미술관', '석촌호수'}
    for key, rep, url in moves:
        shown = photos_for([rep]).get(rep, [])
        assert url in [p['url'] for p in shown], key
        assert all(p['attribution'] and p['license'] for p in shown)


def test_moved_photos_keep_their_credit_licence_and_source(shipped):
    """The record a moved photo was reviewed under now names the new place, and nothing else about it changed."""
    from api.catalog_media import photos_for
    from scripts import build_place_duplicates_2 as second
    rows = [(r['place'], r['place_repinned']['from'], r['photo']['url'], r['photo']['credit'], r['photo']['license_url'])
            for r in second.load(second.TOURISM) if r.get('place_repinned', {}).get('review_source') == second.load(second.DECISIONS)['review_source']]
    rows += [(r['place'], r['place_repinned']['from'], r['app_url'], r['credit'], r['license_url'])
             for r in second.load(ROOT / 'deploy/photo-round7-seoul/approved.json')
             if r.get('place_repinned', {}).get('review_source') == second.load(second.DECISIONS)['review_source']]
    assert len(rows) == 7
    for place, before, url, credit, licence in rows:
        shown = next(p for p in photos_for([place['id']])[place['id']] if p['url'] == url)
        assert (shown['attribution'], shown['license_url']) == (credit, licence)
        assert place['id'] != before['id'] and url not in [p['url'] for p in photos_for([before['id']]).get(before['id'], [])]
