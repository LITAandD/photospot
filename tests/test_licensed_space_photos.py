"""Keep the licensed replacements on the actual public preview response path."""
import json
from pathlib import Path
import shutil
import sqlite3

from api.catalog_media import photos_for, photo_counts_for, reusable
from api.preview import app
from fastapi.testclient import TestClient


def test_all_instagram_branches_have_reusable_direct_photos(tmp_path, monkeypatch):
    root = Path(__file__).resolve().parents[1]
    db = tmp_path / 'public.sqlite3'
    shutil.copyfile(root / 'catalog/places.sqlite3', db)
    monkeypatch.setenv('PLACE_CATALOG_DB', str(db))
    monkeypatch.delenv('ALLOW_OFFICIAL_BRAND_PHOTOS', raising=False)
    with sqlite3.connect(db) as conn:
        ids = [r[0] for r in conn.execute('SELECT DISTINCT place_id FROM catalog_instagram')]
    assert len(ids) == 16
    photos = photos_for(ids)
    assert set(photos) == set(ids)
    assert photo_counts_for(ids) == {pid: len(ps) for pid, ps in photos.items()}
    for ps in photos.values():
        assert all(reusable(p) and p['attribution'] and p['source_url'] for p in ps)
        assert all('instagram.com' not in p['url'] and 'cdninstagram.com' not in p['url'] for p in ps)
    with TestClient(app) as client:
        for requested, gallery in [(ids, False), *[([pid], True) for pid in ids]]:
            response = client.post('/preview/evaluate', json={
                'visit_date': '2026-10-13', 'profile': {}, 'place_ids': requested,
                'include_gallery': gallery,
            })
            assert response.status_code == 200, response.text
            data = response.json()
            assert set(data['places']) == set(requested)
            for pid, detail in data['places'].items():
                expected = photos[pid] if gallery else photos[pid][:1]
                assert [p['url'] for p in detail['photos']] == [p['url'] for p in expected]


def test_embed_execution_is_not_allowed_by_hosted_web_policy():
    config = json.loads((Path(__file__).resolve().parents[1] / 'vercel.json').read_text(encoding='utf-8'))
    csp = next(h['value'] for rule in config['headers'] for h in rule['headers'] if h['key'] == 'Content-Security-Policy')
    assert "script-src 'self';" in csp and "frame-src 'none';" in csp
    assert 'instagram.com' not in csp
    assert 'https://www.visitbusan.net' in csp.split('img-src ')[1].split(';')[0]
    assert 'https://archive.visitseoul.net' in csp.split('img-src ')[1].split(';')[0]  # 서울관광아카이브(2026-12-21 요청자 허락)


def test_unmodifiable_photos_store_an_image_as_original():
    # 3유형(변경 금지) 사진은 앱(place-photo.tsx)과 목록 커버(api.catalog_media.cover_thumbnail)가
    # original_url을 그대로 이미지로 띄운다. 자료 페이지(HTML) 주소가 들어가면 깨진 이미지가 된다(2026-12-21 Codex 지적).
    import re
    import sqlite3
    from pipeline.photo_permissions import allowed
    db = Path(__file__).resolve().parents[1] / 'catalog/places.sqlite3'
    with sqlite3.connect(db.as_uri() + '?mode=ro', uri=True) as conn:
        conn.row_factory = sqlite3.Row
        rows = [dict(r) for r in conn.execute('SELECT * FROM catalog_photos')]
    unmodifiable = [p for p in rows if allowed(p) and not allowed(p, modify=True)
                    and not (p['license_url'] or '').startswith('https://creativecommons.org/licenses/by-nd/')]
    assert unmodifiable
    for p in unmodifiable:
        original = p['original_url'] or p['url']
        assert re.search(r'\.(jpe?g|png|webp|gif)(\?|$)', original, re.I), (p['file_title'], original)
