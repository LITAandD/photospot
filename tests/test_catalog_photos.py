import copy
import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest

from pipeline import catalog_photos as photos, place_catalog as catalog
from api.preview import PreviewIn, evaluate


def image_page(title='File:Place.jpg'):
    return {'title': title, 'imageinfo': [{
        'mime': 'image/jpeg', 'width': 1800, 'height': 1200,
        'url': 'https://upload.wikimedia.org/wikipedia/commons/a/ab/Place.jpg',
        'thumburl': 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Place.jpg/960px-Place.jpg',
        'descriptionurl': 'https://commons.wikimedia.org/wiki/File:Place.jpg',
        'extmetadata': {'LicenseShortName': {'value': 'CC BY-SA 4.0'},
            'LicenseUrl': {'value': '//creativecommons.org/licenses/by-sa/4.0/'},
            'Artist': {'value': '<a href="https://example.org">Photographer</a>'},
            'ImageDescription': {'value': '<p>Real place photo</p>'}}
    }]}


@pytest.fixture
def db(tmp_path, monkeypatch):
    path = tmp_path / 'catalog.sqlite3'
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    catalog.import_response('seoul', {'elements': [
        {'type': 'node', 'id': 1, 'lat': 37.5796, 'lon': 126.977, 'tags': {'name': 'A', 'amenity': 'cafe'}},
        {'type': 'node', 'id': 2, 'lat': 37.58, 'lon': 126.977, 'tags': {'name': 'B', 'leisure': 'park'}}]}, path)
    return path


def test_photo_reference_enrichment_does_not_replace_place_or_bookmark_identity(db):
    before = catalog.search(37.5796, 126.977, 1000, path=db)
    count = photos.import_references({'elements': [
        {'type': 'node', 'id': 1, 'tags': {'wikidata': 'Q123', 'phone': 'private'}},
        {'type': 'node', 'id': 999, 'tags': {'wikidata': 'Q999'}}]}, db)
    assert count == 1
    after = catalog.search(37.5796, 126.977, 1000, path=db)
    assert [p['id'] for p in before] == [p['id'] for p in after]
    assert json.loads(after[0]['tags']) == {'amenity': 'cafe', 'wikidata': 'Q123'}
    assert catalog.metadata(db)['count'] == 2
    with pytest.raises(ValueError): photos.import_references({'remark': 'timeout', 'elements': []}, db)


@pytest.mark.parametrize('value,expected', [
    ('File:Place_with;a_name.jpg', 'File:Place with;a name.jpg'),
    ('Category:Some_place', 'Category:Some place'),
    ('https://commons.wikimedia.org/wiki/File:Place.jpg', 'File:Place.jpg'),
    ('https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/Place.jpg/200px-Place.jpg', 'File:Place.jpg'),
    ('https://other.example/Place.jpg', None), ('https://commons.wikimedia.org.evil/wiki/File:A.jpg', None),
    ('File:A.jpg|File:B.jpg', None),
])
def test_only_explicit_commons_references_are_resolved(value, expected):
    assert photos.commons_title(value) == expected


def test_image_metadata_carries_author_source_license_and_dimensions():
    image = photos.reusable_image(image_page())
    assert image['attribution'] == 'Photographer'
    assert image['description'] == 'Real place photo'
    assert image['license_url'] == 'https://creativecommons.org/licenses/by-sa/4.0/'
    assert image['width'] == 1800 and image['height'] == 1200


@pytest.mark.parametrize('mutation', ['unknown-license', 'noncommercial', 'missing-artist', 'svg', 'unsafe-url', 'tiny'])
def test_unusable_or_unverified_images_are_excluded(mutation):
    page = image_page()
    info = page['imageinfo'][0]
    if mutation == 'unknown-license': info['extmetadata']['LicenseUrl']['value'] = ''
    if mutation == 'noncommercial': info['extmetadata']['LicenseUrl']['value'] = 'https://creativecommons.org/licenses/by-nc/4.0/'
    if mutation == 'missing-artist': info['extmetadata'].pop('Artist')
    if mutation == 'svg': info['mime'] = 'image/svg+xml'
    if mutation == 'unsafe-url': info['thumburl'] = 'http://localhost/private'
    if mutation == 'tiny': info['width'] = 32
    assert photos.reusable_image(page) is None


def test_storage_is_idempotent_and_list_detail_share_real_photos(db, monkeypatch):
    place = catalog.search(37.5796, 126.977, 1000, path=db)[0]
    record = {**photos.reusable_image(image_page()), 'place_id': place['id'],
              'match_method': 'wikidata:P18', 'match_ref': 'Q123', 'priority': 10}
    photos.store_photos([record, record], db)
    assert photos.summary(db) == {'photo_links': 1, 'unique_files': 1, 'places_with_photos': 1}
    def fail(*a, **kw): raise AssertionError('App queries must never fetch external metadata')
    monkeypatch.setattr(photos.PublicClient, 'get', fail)
    result = evaluate(PreviewIn(visit_date='2026-10-10', profile={'body_type': 'wave'}))
    item = next(i for i in result['recommendations'].items if i.place_id == place['id'])
    detail = result['places'][place['id']]
    assert item.cover_photo == detail.photos[0]
    assert detail.photos[0].keep_aspect_ratio
    assert detail.photos[0].source_url.startswith('https://commons.wikimedia.org/')
    assert detail.analysis_pending and detail.best_scene is None  # Linking images must not invent analysis.
    assert next(i for i in result['recommendations'].items if i.place_id != place['id']).cover_photo is None


def test_changed_cover_does_not_borrow_another_photos_score_evidence(db, monkeypatch):
    from api import catalog_bridge, catalog_media
    from pipeline import catalog_visuals

    place = catalog.search(37.5796, 126.977, 1000, path=db)[0]
    def record(title, priority):
        page = image_page('File:' + title + '.jpg')
        info = page['imageinfo'][0]
        for field in ('url', 'thumburl', 'descriptionurl'):
            info[field] = info[field].replace('Place.jpg', title + '.jpg')
        return {**photos.reusable_image(page), 'place_id': place['id'],
                'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': priority}

    far, near = record('Distant-view', 10), record('Interior', 100)
    photos.store_photos([far], db)
    catalog_visuals.store(place['id'], far, {'color_temp': 'warm'}, 'test-photo-color', db)
    body = PreviewIn(visit_date='2026-10-10', profile={'pc_season': 'spring_warm'})
    before = evaluate(body)
    photos.store_photos([near], db)
    def fail(*args, **kwargs): raise AssertionError('Selecting a cover must not download photos')
    monkeypatch.setattr(photos.PublicClient, 'get', fail)
    monkeypatch.setattr(catalog_visuals, 'read_photo', fail)
    after = evaluate(body)
    detail = after['places'][place['id']]
    item = next(i for i in after['recommendations'].items if i.place_id == place['id'])
    assert [p.url for p in detail.photos] == [near['url'], far['url']]
    assert item.cover_photo == detail.photos[0]
    assert catalog_bridge.bookmark_rows([place['id']])[place['id']]['cover_photo']['url'] == catalog_media.photos_for([place['id']])[place['id']][0]['url']
    assert item.cover_photo.license_url == near['license_url']
    assert item.cover_photo.attribution == near['attribution']
    assert before['places'][place['id']].fit_score == 35   # color_temp 28점 / 80점 기준
    assert detail.fit_score is None
    assert detail.scoring.photo_analysis_pending
    assert detail.scoring.evidence_photo_url == near['url']
    assert detail.scoring.evidence_url is None
    assert catalog_visuals.evidence_for([place['id']])[place['id']]['photo_url'] == far['url']


def test_category_pagination_collects_all_direct_files_and_never_brand_images():
    calls = []
    class Client:
        def get(self, endpoint, params):
            calls.append(params)
            if 'cmcontinue' not in params:
                return {'query': {'categorymembers': [{'title': 'File:A.jpg'}]}, 'continue': {'cmcontinue': 'next'}}
            return {'query': {'categorymembers': [{'title': 'File:B.jpg'}]}}
    result = photos.candidates(Client(), [{'id': 'p', 'tags': json.dumps({'wikimedia_commons': 'Category:Place', 'brand:wikidata': 'Q42'})}])
    assert set(result) == {'File:A.jpg', 'File:B.jpg'} and len(calls) == 2
    assert all('p' in matches for matches in result.values())


def test_entity_from_another_branch_is_excluded():
    entity = {'claims': {'P625': [{'mainsnak': {'snaktype': 'value', 'datavalue': {'value': {
        'latitude': 35.1, 'longitude': 129.1, 'globe': 'http://www.wikidata.org/entity/Q2'}}}}]}}
    assert not photos.nearby_entity(entity, {'lat': 37.5, 'lng': 127, 'category': 'cafe'})


def test_completed_refresh_removes_only_stale_links_in_its_place_scope(db):
    places = catalog.search(37.5796, 126.977, 1000, path=db)
    base = {**photos.reusable_image(image_page()), 'match_method': 'wikidata:P18', 'match_ref': 'Q123', 'priority': 10}
    photos.store_photos([{**base, 'place_id': p['id']} for p in places], db)
    photos.prune_completed_links([places[0]['id']], set(), db)
    assert places[0]['id'] not in photos.photos_for([p['id'] for p in places], db)
    assert places[1]['id'] in photos.photos_for([p['id'] for p in places], db)


def test_long_multibyte_titles_are_split_to_avoid_gateway_url_limits():
    batches = list(photos.chunks(['File:' + '가' * 100 + str(i) + '.jpg' for i in range(45)]))
    assert sum(map(len, batches)) == 45
    assert all(len('|'.join(photos.urllib.parse.quote(v) for v in batch)) < 6600 for batch in batches)


def test_timed_out_response_is_retried_and_only_success_is_cached(tmp_path, monkeypatch):
    from contextlib import contextmanager
    from io import BytesIO
    attempts, delays = [], []
    @contextmanager
    def request(*args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            class InterruptedResponse:
                def read(self, size): raise TimeoutError('interrupted body')
            yield InterruptedResponse()
        else:
            yield BytesIO(b'{"query":{"pages":{}}}')
    monkeypatch.setattr(photos.urllib.request, 'urlopen', request)
    monkeypatch.setattr(photos.time, 'sleep', delays.append)
    client = photos.PublicClient(tmp_path)
    result = client.get(photos.COMMONS, {'action': 'query'})
    assert result == {'query': {'pages': {}}}
    assert len(attempts) == 2 and 30 in delays
    assert len(list(tmp_path.glob('*.json'))) == 1
    assert client.get(photos.COMMONS, {'action': 'query'}) == result
    assert len(attempts) == 2


@pytest.mark.parametrize("url,name,accepted", [
    ("http://www.kogl.or.kr/info/licenseType1.do", "KOGL Type 1", True),
    ("https://www.kogl.or.kr/info/licenseType1.do", "공공누리 제1유형", True),
    ("https://www.kogl.or.kr/info/licenseType2.do", "KOGL Type 2", False),
    ("https://www.kogl.or.kr/info/licenseType1.do", "Unknown", False),
    ("https://www.kogl.or.kr.evil/info/licenseType1.do", "KOGL Type 1", False),
])
def test_commons_kogl_requires_exact_type_and_official_license_url(url, name, accepted):
    page = image_page()
    meta = page['imageinfo'][0]['extmetadata']
    meta['LicenseShortName']['value'] = name
    meta['LicenseUrl']['value'] = url
    result = photos.reusable_image(page)
    assert bool(result) is accepted
    if accepted:
        from api.catalog_media import reusable
        assert reusable(result)
        assert result['attribution'] == 'Photographer'


@pytest.mark.parametrize('given,expected', [
    ('kallerna This photo was taken with Fujifilm X-T30', 'kallerna'),
    ('Kth696586 This photo was taken with Samsung Galaxy J5 (2015)', 'Kth696586'),
    ('Han Kim from San Antonio, United States of America This photo was taken with Nikon D5000',
     'Han Kim from San Antonio, United States of America'),
    ('Sakaori ( talk )', 'Sakaori'),
    ('Jpbarrass ( talk ) ( Uploads )', 'Jpbarrass'),
    ('Joachim Dirauf ( Michael Dirauf ( talk ) )', 'Joachim Dirauf ( Michael Dirauf )'),
    ('Place.jpg : Vmenkov derivative work: Vmenkov ( talk )', 'Place.jpg : Vmenkov derivative work: Vmenkov'),
    ('Sakaori (talk)', 'Sakaori'),
    ('Unknown author Unknown author', 'Unknown author'),
])
def test_credit_text_strips_only_template_residue(given, expected):
    assert photos.credit_text(given) == expected
    assert photos.credit_text(expected) == expected


@pytest.mark.parametrize('camera', [
    'Canon EOS R3', 'DJI FC7203', 'Fujifilm X-T30', 'LG G3', 'LG Optimus G Pro', 'Nikon D5000', 'Samsung Galaxy A30',
    'Samsung Galaxy Grand', 'Samsung Galaxy J5 (2015)', 'Samsung Galaxy Note 5', 'Samsung Galaxy S6', 'Samsung Galaxy S8+',
    'Sharp Aquos R3', 'Sharp Willcom 03', 'Sony DSC-HX5V',
])
def test_camera_note_goes_only_when_nothing_but_the_model_follows(camera):
    note = f'Jane Roe This photo was taken with {camera}'
    assert photos.credit_text(note) == 'Jane Roe'
    for more in (' John Smith', ' and edited by John Smith', ' by John Smith', ', John Smith', ' JS2', ' / Seoul Foundation',
                 ' courtesy of the National Museum of Korea', '. Credit B on reuse', ' 존 스미스'):
        assert photos.credit_text(note + more) == note + more


@pytest.mark.parametrize('kept', [
    'Jane Roe This photo was taken with Canon EOS 5D Mark IV and edited by John Smith',
    'Jane Roe This photo was taken with permission of the National Museum of Korea',
    'Jane Roe. This picture was taken with funding from the Seoul Foundation for Arts and Culture',
    'Jane Roe This photo was taken with Canon EOS 5D Mark IV',        # a model the rule does not know
    'Jane Roe This photo was taken with Samsung',                     # a maker alone may be a sponsor
    'Jane Roe This photo was taken with Nikon 2015',
    'New York New York', 'Kim Lee Kim Lee',                           # only "Unknown author" is ever halved
    'Photographer',
    'Lang Lang',                                    # a one-word name said twice is a name
    'Anonymous Unknown author',                     # not the same words twice
    'Unknown author Unknown photographer',
    'Korea.net / Korean Culture and Information Service (Photographer name)',
    'No machine-readable author provided. IGEL assumed (based on copyright claims).',
    'User:Piotrus', 'myself ( User:Piotrus )',
    'Republic of Korea from Seoul, Republic of Korea',
    'The original uploader was Jtm71 at Korean Wikipedia .',
    'Photograph by Mike Peel ( www.mikepeel.net ).',
    'A This photo was taken with Canon EOS R3. Credit B on reuse',   # more follows: left whole
    'This photo was taken with Canon EOS R3',                        # nothing else to credit
    '한국관광공사 · 구룡산(서울) (개별 촬영자 미표기) · © 서초구청',
])
def test_credit_text_leaves_names_and_ambiguous_wording_alone(kept):
    assert photos.credit_text(kept) == kept


def test_collected_commons_credit_drops_the_camera_note():
    page = image_page()
    page['imageinfo'][0]['extmetadata']['Artist']['value'] = (
        '<a href="//commons.wikimedia.org/wiki/User:Kallerna">kallerna</a> '
        '<div>This photo was taken with <a href="//en.wikipedia.org/wiki/Fujifilm_X-T30">Fujifilm X-T30</a></div>')
    assert photos.reusable_image(page)['attribution'] == 'kallerna'


@pytest.mark.parametrize('asked', [
    'Jane Roe This photo was taken with Canon EOS R3', 'Jane Roe ( talk )', 'Unknown author Unknown author'])
def test_attribution_the_author_asked_for_is_collected_word_for_word(asked):
    page = image_page()
    meta = page['imageinfo'][0]['extmetadata']
    meta['Artist']['value'] = 'Someone ( talk )'
    meta['Attribution'] = {'value': f'<span>{asked}</span>'}
    assert photos.reusable_image(page)['attribution'] == asked
    meta['Attribution']['value'] = ''
    assert photos.reusable_image(page)['attribution'] == 'Someone'


def test_clean_credits_rewrites_only_commons_attribution_in_a_copy(db):
    place = catalog.search(37.5796, 126.977, 1000, path=db)[0]
    base = photos.reusable_image(image_page())

    def record(title, credit, method):
        return {**base, 'file_title': title, 'attribution': credit, 'place_id': place['id'],
                'match_method': method, 'match_ref': 'Q1', 'priority': 10}
    photos.store_photos([
        record('File:Camera.jpg', 'kallerna This photo was taken with Fujifilm X-T30', 'wikidata:P373'),
        record('File:Twice.jpg', 'Unknown author Unknown author', 'wikidata:P18'),
        record('File:Talk.jpg', 'Sakaori ( talk )', 'osm:wikimedia_commons'),
        record('File:Image.jpg', 'Osm ( talk )', 'osm:image'),
        record('File:Curated.jpg', 'Curated ( talk )', 'curated:commons'),
        record('File:Branch.jpg', 'Branch ( talk )', 'reviewed:branch'),
        record('File:Kept.jpg', 'Korea.net / Korean Culture and Information Service (Photographer name)', 'wikidata:P373'),
        record('File:Reviewed.jpg', 'Reviewed This photo was taken with Canon EOS R3', 'reviewed:manifest'),
    ], db)
    with sqlite3.connect(db) as conn:
        before = conn.execute('SELECT * FROM catalog_photos ORDER BY rowid').fetchall()
    with pytest.raises(ValueError, match='catalog copy'):
        photos.clean_credits(catalog.DEFAULT_DB)
    changed = photos.clean_credits(db)
    assert [(c['file_title'], c['before'], c['after']) for c in changed] == [
        ('File:Camera.jpg', 'kallerna This photo was taken with Fujifilm X-T30', 'kallerna'),
        ('File:Twice.jpg', 'Unknown author Unknown author', 'Unknown author'),
        ('File:Talk.jpg', 'Sakaori ( talk )', 'Sakaori'),
        ('File:Image.jpg', 'Osm ( talk )', 'Osm'),
        ('File:Curated.jpg', 'Curated ( talk )', 'Curated'),
        ('File:Branch.jpg', 'Branch ( talk )', 'Branch')]
    with sqlite3.connect(db) as conn:
        conn.row_factory = sqlite3.Row
        after = conn.execute('SELECT * FROM catalog_photos ORDER BY rowid').fetchall()
    fields = {key for old, new in zip(before, after) for key, value in zip(new.keys(), old) if new[key] != value}
    assert fields == {'attribution'} and len(after) == len(before)
    assert {row['file_title']: row['attribution'] for row in after}['File:Reviewed.jpg'].endswith('Canon EOS R3')
    assert photos.clean_credits(db) == []


def test_clean_credits_command_prints_the_changed_rows_without_network(db, monkeypatch, capsys):
    place = catalog.search(37.5796, 126.977, 1000, path=db)[0]
    photos.store_photos([{**photos.reusable_image(image_page()), 'attribution': 'Sakaori ( talk )', 'place_id': place['id'],
                          'match_method': 'wikidata:P373', 'match_ref': 'Q1', 'priority': 10}], db)
    monkeypatch.setattr(photos, 'PublicClient', lambda: pytest.fail('no network client for --clean-credits'))
    monkeypatch.setattr(sys, 'argv', ['catalog_photos', '--clean-credits', str(db)])
    photos.main()
    assert json.loads(capsys.readouterr().out) == [
        {'place_id': place['id'], 'file_title': 'File:Place.jpg', 'before': 'Sakaori ( talk )', 'after': 'Sakaori'}]
    photos.main()
    assert json.loads(capsys.readouterr().out) == []


def test_committed_catalog_has_no_template_residue_left(tmp_path):
    # A hit is new residue to clean, or an Attribution text that must stay: look at the file on Commons.
    path = tmp_path / 'catalog.sqlite3'
    shutil.copyfile(Path(__file__).resolve().parents[1] / 'catalog/places.sqlite3', path)
    assert photos.clean_credits(path) == []
