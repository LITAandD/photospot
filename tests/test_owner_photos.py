import copy
import hashlib
import html
from io import BytesIO
import json

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from api import preview
from api.catalog_media import cover_thumbnail, reusable
from pipeline import owner_photos as owner, place_catalog as catalog, catalog_photos
from pipeline.photo_permissions import allowed

PLACE = dict(id='0f8e4c3a-1111-5222-8333-444455556666', name='테스트 찻집', lat=37.5790, lng=126.9850,
             address='서울특별시 종로구 북촌로 1', source_url='https://www.openstreetmap.org/node/900000001')


def jpeg(size=(640, 480), color='white'):
    out = BytesIO()
    Image.new('RGB', size, color).save(out, 'JPEG')
    return out.getvalue()


@pytest.fixture
def setup(tmp_path, monkeypatch):
    path = tmp_path / 'places.sqlite3'
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))   # never let the API touch the shipped snapshot
    with catalog.connect(path) as conn:
        conn.execute('INSERT INTO places(id,osm_type,osm_id,name,category,lat,lng,address,source_url,tags,fetched_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)',
            (PLACE['id'], 'node', 900000001, PLACE['name'], 'cafe', PLACE['lat'], PLACE['lng'], PLACE['address'], PLACE['source_url'], '{}', '2026-12-01'))
    photo_dir = tmp_path / 'owner'
    photo_dir.mkdir()
    policy = tmp_path / 'owner-photos.html'
    policy.write_text('<html></html>', encoding='utf-8')
    monkeypatch.setattr(owner, 'POLICY_PAGE', policy)
    monkeypatch.setattr(preview, 'OWNER_PHOTOS', photo_dir)
    files = {}
    for label, color in (('full', 'white'), ('fixed', 'black')):
        raw = jpeg(color=color)
        name = hashlib.sha256(raw).hexdigest()[:32] + '.jpg'
        (photo_dir / name).write_bytes(raw)
        files[label] = name
    grants = {k: True for k in owner.DISPLAY + owner.DERIVATIVE}
    entry = dict(place_id=PLACE['id'], name=PLACE['name'], place_source=PLACE['source_url'], lat=PLACE['lat'], lng=PLACE['lng'],
        address=PLACE['address'], reviewed_at='2026-12-10', author='테스트 찻집 제공',
        submission=dict(reference='OWN-2026-0001', role='delegated_operator', received='2026-12-09',
                        authority_review='운영자 위임장과 사업자 상호 대조, 접수 양식 보관'),
        photos=[
            dict(file=files['full'], width=640, height=480, description='테스트 찻집 창가 자리', spatial_review='실내 눈높이, 손님 없음', permissions=grants),
            dict(file=files['fixed'], width=640, height=480, description='테스트 찻집 외관', spatial_review='외관 정면, 간판 포함',
                 permissions={**grants, 'resize': False, 'crop': False, 'color_analysis': False, 'form_analysis': False}),
        ])
    manifest = tmp_path / 'owner_photos.json'
    manifest.write_text(json.dumps({'places': [entry]}, ensure_ascii=False), encoding='utf-8')
    return path, manifest, photo_dir, entry, files


def test_owner_photos_import_serve_and_label_by_grant(setup):
    path, manifest, photo_dir, entry, files = setup
    assert owner.apply(path, manifest, photo_dir) == owner.apply(path, manifest, photo_dir) == {'places': 1, 'photos': 2}
    photos = catalog_photos.photos_for([PLACE['id']], path)[PLACE['id']]
    by_title = {p['title']: p for p in photos}
    full, fixed = by_title['테스트 찻집 창가 자리'], by_title['테스트 찻집 외관']
    assert full['url'] == owner.photo_url(files['full']) and full['license'] == '운영자 제공'
    assert fixed['license'] == '운영자 제공 · 변경 금지'
    for photo in photos:
        assert reusable(photo) and photo['attribution'] == '테스트 찻집 제공'
        assert photo['license_url'] == owner.LICENSE_URL and photo['source_url'] == owner.LICENSE_URL
    assert allowed(full, modify=True) and not allowed(fixed, modify=True)
    assert cover_thumbnail(fixed) == fixed['url']
    catalog_photos.prune_completed_links([PLACE['id']], set(), path)
    assert catalog_photos.photo_counts_for([PLACE['id']], path) == {PLACE['id']: 2}
    with TestClient(preview.app) as client:
        ok = client.get('/preview/photos/owner/' + files['full'])
        assert ok.status_code == 200 and ok.content == (photo_dir / files['full']).read_bytes()
        assert ok.headers['content-type'] == 'image/jpeg'
        for bad in ('../places.sqlite3', 'x' * 32 + '.jpg', 'a' * 32 + '.jpg', files['full'].replace('.jpg', '.svg')):
            assert client.get('/preview/photos/owner/' + bad).status_code == 404


@pytest.mark.parametrize('change', [
    ('submission.role', 'friend'), ('submission.reference', ''), ('submission.received', '2099-01-01'),
    ('submission.authority_review', ' '), ('author', ''), ('name', '다른 찻집'), ('lat', 35.0),
    ('photos.0.permissions.crop', False), ('photos.0.permissions.storage', False), ('photos.0.permissions.web_display', 'yes'),
    ('photos.0.width', 641), ('photos.0.spatial_review', ''), ('photos.0.file', 'f' * 32 + '.jpg'),
])
def test_invalid_entries_leave_existing_rows_intact(setup, change):
    path, manifest, photo_dir, entry, files = setup
    expected = owner.apply(path, manifest, photo_dir)
    broken = copy.deepcopy(entry)
    keys, value = change[0].split('.'), change[1]
    target = broken
    for key in keys[:-1]:
        target = target[int(key)] if key.isdigit() else target[key]
    target[keys[-1]] = value
    bad = manifest.with_name('bad.json')
    bad.write_text(json.dumps({'places': [broken]}, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(ValueError):
        owner.apply(path, bad, photo_dir)
    with catalog.connect(path) as conn:
        assert conn.execute('SELECT count(*) FROM catalog_photos').fetchone()[0] == expected['photos']


def test_tampered_file_oversize_file_and_missing_terms_page_block_import(setup, monkeypatch):
    path, manifest, photo_dir, entry, files = setup
    (photo_dir / files['full']).write_bytes(jpeg(color='red'))
    with pytest.raises(ValueError, match='bytes changed'):
        owner.apply(path, manifest, photo_dir)
    big = jpeg(size=(3000, 2200), color='red') + b'\0' * owner.MAX_BYTES
    name = hashlib.sha256(big).hexdigest()[:32] + '.jpg'
    (photo_dir / name).write_bytes(big)
    entry['photos'] = [{**entry['photos'][0], 'file': name, 'width': 3000, 'height': 2200}]
    manifest.write_text(json.dumps({'places': [entry]}, ensure_ascii=False), encoding='utf-8')
    with pytest.raises(ValueError, match='size limit'):
        owner.apply(path, manifest, photo_dir)
    monkeypatch.setattr(owner, 'POLICY_PAGE', photo_dir / 'missing.html')
    with pytest.raises(ValueError, match='terms page'):
        owner.apply(path, manifest, photo_dir)
    empty = manifest.with_name('empty.json')
    empty.write_text('{"places": []}', encoding='utf-8')
    assert owner.apply(path, empty, photo_dir) == {'places': 0, 'photos': 0}


def test_published_terms_page_carries_the_confirmed_notice():
    # The import command refuses to run without this page, so the repository copy must exist
    # and state the four items the operator confirmed on 2026-12-11.
    page = owner.POLICY_PAGE
    assert page.is_file(), 'app/public/policies/owner-photos.html must be published before any owner photo is imported'
    raw = page.read_text(encoding='utf-8')
    text = html.unescape(raw)
    assert '<html lang="ko">' in raw and raw.count('<h1>') == 1
    assert '<h1>우리 공간을 소개합니다</h1>' in raw
    assert owner.LICENSE_URL.endswith('/policies/' + page.name)
    for phrase in ('운영자 LIT A&D', 'info@litaandd.com', '시행일 2026-12-11',
                   '접수 후 최대 30일', '공개하는 동안 보존', '공개가 끝난 뒤 30일 이내', '처리 후 30일 이내',
                   '공개를 즉시 중단', '10일 이내에 원본·썸네일·분석 기록을 삭제',
                   '신분증·주민번호는 보내지 마세요', 'AI 학습에는 쓰지 않아요'):
        assert phrase in text, phrase
