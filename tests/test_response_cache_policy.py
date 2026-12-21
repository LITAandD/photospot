"""공개 응답에만 CDN 캐시(2026-12-16 성능 F-1): 허용 목록 세 경로의 200 GET 만 `public, s-maxage`, 그 밖은 전부 no-store.

개인 응답(좋아요 쿠키를 읽는 evaluate·places/summary·사진 페이지, 접수 관리 코드 receipts, 프로필·사주 계산)에
캐시 헤더가 붙지 않음을 고정하고, 캐시되는 응답이 쿠키·Origin 과 무관하게 같은 바이트임을 확인한다.
"""
from datetime import date
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from api import observability, preview
from api.preview import app
from api.rate_limit import SlidingWindow
from pipeline import place_catalog as catalog, catalog_photos as photos
from tests.test_catalog_photos import image_page

UUID = '3e425403-dffd-54ed-8d4c-eecb2223c763'
PUBLIC = observability.PUBLIC_CDN
# 허용 목록 전체. 여기 없는 preview 앱의 모든 경로는 no-store 여야 한다(아래 test_every_other_preview_route_is_no_store).
PUBLIC_ROUTES = {('GET', '/preview/browse'), ('GET', '/preview/browse/{place_id}'), ('GET', '/preview/visitor-photos/policy')}


def test_public_policy_values():
    assert PUBLIC == 'public, max-age=0, s-maxage=300, stale-while-revalidate=600'
    assert 'no-store' not in PUBLIC and 'private' not in PUBLIC


@pytest.mark.parametrize('path', ['/preview/browse', f'/preview/browse/{UUID}', '/preview/visitor-photos/policy'])
def test_listed_public_gets_cache_only_when_200_without_cookie(path):
    assert observability.cache_control(path) == PUBLIC
    assert observability.cache_control(path, method='HEAD') == PUBLIC
    assert observability.cache_control(path, method='POST') == 'no-store'
    for status in (301, 304, 404, 422, 429, 500, 503):
        assert observability.cache_control(path, status=status) == 'no-store', status
    assert observability.cache_control(path, set_cookie=True) == 'no-store'


@pytest.mark.parametrize('path', [
    '/preview/evaluate', '/preview/places/summary', f'/preview/places/{UUID}/photos', '/preview/profile', '/preview/saju',
    '/preview/type-card', '/preview/photo-likes/session', f'/preview/photo-likes/{UUID}', '/preview/events',
    '/preview/visitor-photos', f'/preview/visitor-photos/images/{UUID}', f'/preview/visitor-photos/receipts/{UUID}',
    # 방문객 예시사진 목록은 철회 뒤 CDN 사본으로 다시 보이면 안 되므로 공개 목록에 넣지 않는다(결정 대기)
    f'/preview/visitor-photos/places/{UUID}',
    f'/preview/visitor-photos/receipts/{UUID}/image', f'/preview/visitor-photos/receipts/{UUID}/withdraw',
    '/preview/shots', '/preview/photos/owner/0123456789abcdef0123456789abcdef.jpg', '/internal/visitor-photos/prune',
    '/health', '/v1/me', '/v1/recommendations', '/v1/places/x',
    # 허용 경로의 변형·하위 경로도 공개가 아니다
    '/preview/browse/', '/preview/browse/not-a-uuid', f'/preview/browse/{UUID}/x', '/preview/visitor-photos/places/',
    '/preview/visitor-photos/places/not-a-uuid', '/preview/browsex',
])
def test_personal_and_unlisted_paths_stay_no_store(path):
    assert observability.cache_control(path) == 'no-store'
    assert observability.cache_control(path, method='GET', status=200, set_cookie=False) == 'no-store'


def walk(routes):
    """include_router 로 붙은 라우터(_IncludedRouter.original_router)까지 펼쳐 모든 경로를 낸다."""
    for route in routes:
        nested = getattr(route, 'original_router', None) or (route if getattr(route, 'path', None) is None else None)
        if nested is not None and hasattr(nested, 'routes'):
            yield from walk(nested.routes)
        else:
            yield route


def test_every_other_preview_route_is_no_store():
    """preview 앱에 등록된 모든 경로를 훑어, 허용 목록 밖은 200 GET 이어도 no-store 임을 확인한다(새 경로는 기본 차단)."""
    seen = set()
    for route in walk(app.routes):
        path, methods = getattr(route, 'path', ''), getattr(route, 'methods', None) or set()
        if not path.startswith(('/preview', '/internal', '/health')):
            continue
        sample = path.replace('{place_id}', UUID).replace('{submission_id}', str(uuid4())).replace('{name}', '0' * 32 + '.jpg')
        assert '{' not in sample, f'새 경로 변수 {path} 를 이 검사의 치환 목록에 추가하세요'
        for method in methods - {'HEAD', 'OPTIONS'}:
            seen.add((method, path))
            policy = observability.cache_control(sample, method=method, status=200)
            if (method, path) in PUBLIC_ROUTES:
                assert policy == PUBLIC, (method, path)
            else:
                assert policy == 'no-store', (method, path)
    assert PUBLIC_ROUTES <= seen, PUBLIC_ROUTES - seen


def make_catalog(tmp_path, monkeypatch):
    path = tmp_path / 'cache.sqlite3'
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    catalog.import_response('seoul', {'elements': [
        {'type': 'node', 'id': n, 'lat': 37.5796 + n * .001, 'lon': 126.977,
         'tags': {'name': f'Museum {n}', 'tourism': 'museum'}} for n in range(1, 4)]})
    pid = catalog.search(37.5796, 126.977, 5000)[0]['id']
    photo = photos.reusable_image(image_page())
    photos.store_photos([{**photo, 'place_id': pid, 'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': 1}], path)
    return pid


def test_public_responses_carry_cdn_policy_and_personal_ones_do_not(tmp_path, monkeypatch):
    pid = make_catalog(tmp_path, monkeypatch)
    day = date(2026, 12, 16).isoformat()
    body = {'profile': {'gender': 'female', 'pc_season': 'summer_cool'}, 'visit_date': day, 'lat': 37.5796, 'lng': 126.977, 'radius_m': 5000}
    with TestClient(app) as client:
        listing = client.get(f'/preview/browse?city=seoul&visit_date={day}')
        assert listing.status_code == 200 and listing.headers['cache-control'] == PUBLIC
        assert 'set-cookie' not in listing.headers
        detail = client.get(f'/preview/browse/{pid}?city=seoul&visit_date={day}')
        assert detail.status_code == 200 and detail.headers['cache-control'] == PUBLIC and 'set-cookie' not in detail.headers
        policy = client.get('/preview/visitor-photos/policy')
        assert policy.status_code == 200 and policy.headers['cache-control'] == PUBLIC
        examples = client.get(f'/preview/visitor-photos/places/{pid}')
        assert examples.status_code == 200 and examples.headers['cache-control'] == 'no-store'
        # 오류 응답은 공개 경로라도 보관하지 않는다
        assert client.get(f'/preview/browse/{uuid4()}?city=seoul&visit_date={day}').status_code == 404
        assert client.get(f'/preview/browse/{uuid4()}?city=seoul&visit_date={day}').headers['cache-control'] == 'no-store'
        assert client.get('/preview/browse?city=seoul').status_code == 422
        assert client.get('/preview/browse?city=seoul').headers['cache-control'] == 'no-store'
        # 개인 응답: 프로필·좋아요 쿠키·접수 코드가 들어가는 것은 전부 no-store
        for method, path, payload in [('POST', '/preview/evaluate', body),
                                      ('POST', '/preview/evaluate', {**body, 'place_ids': [pid], 'include_gallery': True}),
                                      ('POST', '/preview/places/summary', {'place_ids': [pid], 'visit_date': day}),
                                      ('POST', '/preview/profile', {'gender': 'female'}),
                                      ('POST', '/preview/type-card', {'gender': 'female'}),
                                      ('GET', f'/preview/places/{pid}/photos', None),
                                      ('GET', f'/preview/visitor-photos/receipts/{uuid4()}', None),
                                      ('GET', '/preview/shots?view=entry', None), ('GET', '/health', None)]:
            response = client.request(method, path, json=payload)
            assert response.headers['cache-control'] == 'no-store', (method, path, response.status_code)
        # GET 전용 경로라 HEAD 는 405 이고, 오류라 보관하지 않는다
        head = client.head(f'/preview/browse?city=seoul&visit_date={day}')
        assert head.status_code == 405 and head.headers['cache-control'] == 'no-store'


def test_cached_public_bytes_do_not_depend_on_cookie_or_origin(tmp_path, monkeypatch):
    """캐시 키는 경로·쿼리뿐이어야 한다: 좋아요 쿠키·Origin·UA 가 달라도 공개 응답 본문이 같다."""
    from api import photo_likes
    pid = make_catalog(tmp_path, monkeypatch)
    monkeypatch.setenv('PHOTO_LIKES_COOKIE_SECRET', 's' * 32)

    class Everything(dict):  # 어느 사진이든 좋아요 1개, 보는 사람이 식별되면 liked=True
        def __init__(self, liked): self.liked = liked
        def get(self, key, default=None): return {'like_count': 1, 'liked': self.liked}

    # 좋아요 저장소가 켜져 있고 쿠키 주인이 모든 사진을 좋아요한 상황: 공개 경로는 voter 를 넘기지 않아야 한다.
    monkeypatch.setattr(photo_likes, 'read', lambda ids, identity=None: (Everything(identity is not None), [], True))
    day = date(2026, 12, 16).isoformat()
    paths = [f'/preview/browse?city=seoul&visit_date={day}', f'/preview/browse/{pid}?city=seoul&visit_date={day}',
             '/preview/visitor-photos/policy']
    with TestClient(app) as plain, TestClient(app, headers={'Origin': 'http://localhost:8081', 'User-Agent': 'other'}) as other:
        other.cookies.set('photospot_photo_voter', 'a' * 64 + '.' + 'b' * 64)
        for path in paths:
            a, b = plain.get(path), other.get(path)
            assert a.status_code == b.status_code == 200
            assert a.content == b.content, path
            assert b'"liked":true' not in b.content.replace(b' ', b''), path
            assert a.headers['cache-control'] == b.headers['cache-control'] == PUBLIC
            assert 'set-cookie' not in b.headers
            assert 'cookie' not in (b.headers.get('vary') or '').lower(), path


def test_rate_limited_public_path_is_not_cached(tmp_path, monkeypatch):
    pid = make_catalog(tmp_path, monkeypatch)
    monkeypatch.setattr(preview, 'rate_limits', [('/preview/', SlidingWindow(1))])
    day = date(2026, 12, 16).isoformat()
    with TestClient(app) as client:
        first = client.get(f'/preview/browse?city=seoul&visit_date={day}')
        limited = client.get(f'/preview/browse?city=seoul&visit_date={day}')
        assert first.status_code == 200 and first.headers['cache-control'] == PUBLIC
        assert limited.status_code == 429 and limited.headers['cache-control'] == 'no-store'
        assert limited.headers['retry-after']
