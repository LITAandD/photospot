"""상세 응답 다이어트(2026-12-16 성능 F-2·F-3).

F-2: 상세 evaluate 의 photos 는 앞 GALLERY_PAGE(12)장만, 전체 수는 discovery.photo_count, 나머지는
GET /preview/places/{id}/photos 로 같은 순서로 잇는다. 정합도 점수·정렬·사진 순서는 바뀌지 않는다.
F-3: 목록 카드 항목은 카드가 읽지 않는 상세 전용 필드(source·element_profile·점수 설명의 문장·출처)를 비우고,
점수·배점·상태 값은 전체 평가(evaluate())와 같다. 상세로 요청한 장소는 전부 싣는다.
"""
from datetime import date
import hashlib
import hmac

from fastapi.testclient import TestClient

from api import catalog_recommendations as rec, photo_likes
from api.media_constants import GALLERY_PAGE
from api.preview import app, PreviewIn, evaluate
from pipeline import place_catalog as catalog, catalog_photos as photos
from tests.test_catalog_photos import image_page

D = date(2026, 12, 16)
PHOTO_COUNT = 15


def make_catalog(tmp_path, monkeypatch):
    path = tmp_path / 'gallery.sqlite3'
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    catalog.import_response('seoul', {'elements': [
        {'type': 'node', 'id': n, 'lat': 37.5796 + n * .001, 'lon': 126.977,
         'tags': {'name': f'Museum {n}', 'tourism': 'museum'}} for n in range(1, 6)]})
    ids = [row['id'] for row in catalog.search(37.5796, 126.977, 5000)]
    records = []
    for i in range(PHOTO_COUNT):
        page = image_page(f'File:Place{i}.jpg')
        page['imageinfo'][0]['url'] = f'https://upload.wikimedia.org/wikipedia/commons/a/a{i % 10}/Place{i}.jpg'
        page['imageinfo'][0]['thumburl'] = f'https://upload.wikimedia.org/wikipedia/commons/thumb/a/a{i % 10}/Place{i}.jpg/960px-Place{i}.jpg'
        records.append({**photos.reusable_image(page), 'place_id': ids[0], 'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': i + 1})
    records.append({**photos.reusable_image(image_page('File:Other.jpg')), 'place_id': ids[1], 'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': 1})
    photos.store_photos(records, path)
    return ids


def body(place_ids=(), gallery=False, **extra):
    return {'profile': {'gender': 'female', 'pc_season': 'summer_cool', 'body_type': 'wave', 'mbti': 'INFP'}, 'visit_date': str(D),
            'lat': 37.5796, 'lng': 126.977, 'radius_m': 5000, 'place_ids': list(place_ids), 'include_gallery': gallery, **extra}


def test_detail_gallery_is_first_page_and_pages_continue_in_the_same_order(tmp_path, monkeypatch):
    pid = make_catalog(tmp_path, monkeypatch)[0]
    with TestClient(app) as client:
        detail = client.post('/preview/evaluate', json=body([pid], True))
        assert detail.status_code == 200
        place = detail.json()['places'][pid]
        assert len(place['photos']) == GALLERY_PAGE == 12
        assert place['discovery']['photo_count'] == PHOTO_COUNT
        assert place['photos'][0] == detail.json()['recommendations']['items'][0]['cover_photo']
        first = client.get(f'/preview/places/{pid}/photos')
        assert first.status_code == 200 and first.headers['cache-control'] == 'no-store'
        assert first.json() == {'items': place['photos'], 'total': PHOTO_COUNT, 'offset': 0}
        rest = client.get(f'/preview/places/{pid}/photos?offset={GALLERY_PAGE}')
        assert rest.json()['total'] == PHOTO_COUNT and rest.json()['offset'] == GALLERY_PAGE
        assert len(rest.json()['items']) == PHOTO_COUNT - GALLERY_PAGE
        urls = [p['url'] for p in place['photos']] + [p['url'] for p in rest.json()['items']]
        assert len(set(urls)) == PHOTO_COUNT
        # 전체 순서는 좋아요 저장소 없이 큐레이션 우선순위 그대로이고(url 은 카탈로그의 960px 썸네일), 썸네일 주소도 상세와 같은 규칙으로 붙는다
        assert urls == [f'https://upload.wikimedia.org/wikipedia/commons/thumb/a/a{i % 10}/Place{i}.jpg/960px-Place{i}.jpg' for i in range(PHOTO_COUNT)]
        assert all(p['thumb_url'].endswith(f'/330px-Place{i}.jpg') for i, p in enumerate(rest.json()['items'], GALLERY_PAGE))
        assert client.get(f'/preview/places/{pid}/photos?offset=3&limit=2').json()['items'] == place['photos'][3:5]
        assert client.get(f'/preview/places/{pid}/photos?offset=100').json() == {'items': [], 'total': PHOTO_COUNT, 'offset': 100}
        assert client.get(f'/preview/places/{pid}/photos?limit=0').status_code == 422
        assert client.get(f'/preview/places/{pid}/photos?limit={GALLERY_PAGE * 4 + 1}').status_code == 422
        assert client.get('/preview/places/00000000-0000-0000-0000-000000000000/photos').status_code == 404
        assert client.get(f'/preview/places/{"x" * 65}/photos').status_code == 422


def test_pages_follow_like_ranking_and_viewer_flags(tmp_path, monkeypatch):
    """좋아요로 대표사진이 바뀌면 상세 photos 와 사진 페이지가 같은 새 순서를 따르고, 보는 사람의 liked 표시도 같다."""
    pid = make_catalog(tmp_path, monkeypatch)[0]
    secret, token = 's' * 32, 'a' * 64
    monkeypatch.setenv('PHOTO_LIKES_COOKIE_SECRET', secret)
    cookie = token + '.' + hmac.new(secret.encode(), token.encode(), hashlib.sha256).hexdigest()
    photo_list = rec.photos_for([pid])[pid]
    leader = photo_likes.photo_id(photo_list[PHOTO_COUNT - 1])
    monkeypatch.setattr(photo_likes, 'read', lambda ids, identity=None: ({(pid, leader): {'like_count': 5, 'liked': identity == 'browser:' + token}}, [], True))
    monkeypatch.setattr(photo_likes, 'min_votes', lambda: 1)
    monkeypatch.setattr(photo_likes, 'min_margin', lambda: 1)
    full = rec.ranked_photos(pid, rec.photos_for([pid])[pid], 'browser:' + token)
    assert full[0]['photo_id'] == leader and full[0]['liked'] is True and full[0]['like_count'] == 5
    anonymous = rec.ranked_photos(pid, rec.photos_for([pid])[pid])
    assert [p['url'] for p in anonymous] == [p['url'] for p in full] and anonymous[0]['liked'] is False
    with TestClient(app) as client:
        # 쿠키 없는 상세·페이지: 같은 순서, liked 는 False
        detail = client.post('/preview/evaluate', json=body([pid], True)).json()['places'][pid]
        assert detail['photos'] == anonymous[:GALLERY_PAGE]
        assert client.get(f'/preview/places/{pid}/photos?offset={GALLERY_PAGE}').json()['items'] == anonymous[GALLERY_PAGE:]
        # 서명된 좋아요 쿠키가 있으면 상세·페이지 모두 보는 사람의 liked 를 싣는다
        client.cookies.set('photospot_photo_voter', cookie)
        detail = client.post('/preview/evaluate', json=body([pid], True)).json()['places'][pid]
        assert detail['photos'] == full[:GALLERY_PAGE] and detail['photos'][0]['liked'] is True
        page = client.get(f'/preview/places/{pid}/photos')
        assert page.json()['items'] == full[:GALLERY_PAGE] and page.headers['cache-control'] == 'no-store'


def test_trimmed_gallery_keeps_scores_ranking_and_public_views_unchanged(tmp_path, monkeypatch):
    ids = make_catalog(tmp_path, monkeypatch)
    full = evaluate(PreviewIn.model_validate(body([ids[0]], True)))
    assert len(full['places'][ids[0]].photos) == GALLERY_PAGE
    with TestClient(app) as client:
        routed = client.post('/preview/evaluate', json=body([ids[0]], True)).json()
        assert routed['places'][ids[0]]['fit_score'] == full['places'][ids[0]].fit_score
        assert routed['recommendations']['items'][0]['scoring'] == full['recommendations'].items[0].scoring.model_dump(mode='json')
        # 공개 둘러보기·공개 상세는 사진 수와 무관하게 대표 사진 하나다
        listing = client.get(f'/preview/browse?city=seoul&visit_date={D}').json()
        assert [item['place_id'] for item in listing['items']][:2] == ids[:2]
        public = client.get(f'/preview/browse/{ids[0]}?city=seoul&visit_date={D}').json()
        assert public['cover_photo']['url'] == full['places'][ids[0]].photos[0].url


def test_list_items_drop_detail_only_fields_but_keep_scores(tmp_path, monkeypatch):
    ids = make_catalog(tmp_path, monkeypatch)
    full = evaluate(PreviewIn.model_validate(body())).get('recommendations')   # detail_ids=None: 전부 상세로 취급
    with TestClient(app) as client:
        listed = client.post('/preview/evaluate', json=body()).json()
        assert listed['places'] == {}
        items = listed['recommendations']['items']
        assert [i['place_id'] for i in items] == [i.place_id for i in full.items]
        assert [i['score'] for i in items] == [i.score for i in full.items]
        for item, complete in zip(items, full.items):
            assert item['source'] is None and item['element_profile'] is None
            scoring, whole = item['scoring'], complete.scoring.model_dump(mode='json')
            assert scoring['note'] == '' and scoring['visitor_context'] is None
            assert scoring['evidence_url'] is None and scoring['evidence_photo_url'] is None and scoring['evidence_photo_id'] is None
            assert all(m['sources'] == [] and m['note'] == '' for m in scoring['metrics'])
            # 점수·배점·상태·라벨은 전체 평가와 같다
            for key in ('basis', 'score', 'evaluated_weight', 'total_weight', 'preference_score', 'photo_selection', 'photo_analysis_pending'):
                assert scoring[key] == whole[key], key
            keep = ('key', 'label', 'points', 'maximum', 'weight', 'status', 'evidence_status')
            assert [{k: m[k] for k in keep} for m in scoring['metrics']] == [{k: m[k] for k in keep} for m in whole['metrics']]
            assert item['reasons'] == complete.model_dump(mode='json')['reasons']
            assert item['fit_score'] == complete.fit_score and item['saju_match'] == complete.saju_match
            assert item['discovery'] == complete.discovery.model_dump(mode='json') and item['hours'] == complete.model_dump(mode='json')['hours']
            assert item['cover_photo'] == complete.model_dump(mode='json')['cover_photo']
        # 상세로 요청한 장소의 항목은 전부 싣는다
        detail = client.post('/preview/evaluate', json=body([ids[0]])).json()['recommendations']['items'][0]
        whole = next(i for i in full.items if i.place_id == ids[0]).model_dump(mode='json')
        assert detail['source'] == whole['source'] and detail['element_profile'] == whole['element_profile']
        assert detail['scoring'] == whole['scoring']
