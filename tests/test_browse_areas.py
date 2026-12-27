"""공개 둘러보기의 구역 고르기·더 보기(2026-12-27 요청자 결정): 구역 목록, 이어 보기, 구역이 담긴 링크."""
from datetime import date
from pathlib import Path
import re
import shutil

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import public_place_info as info
from api.media_constants import BROWSE_PAGE
from api.observability import PUBLIC_CDN
from api.preview import app
from pipeline import place_catalog as catalog, catalog_photos as photos
from tests.test_catalog_photos import image_page

ROOT = Path(__file__).resolve().parents[1]
DAY = '2026-12-27'
HONGDAE = info.AREAS['seoul-hongdae']


def test_areas_match_the_app_presets_and_leave_out_the_ones_without_photos():
    presets = {m[0]: {'city': m[0].split('-')[0], 'label': m[1], 'lat': float(m[2]), 'lng': float(m[3])} for m in re.findall(
        r'\{ id: "([^"]+)", name: "[^"]+", label: "([^"]+)", description: "[^"]+", lat: ([\d.]+), lng: ([\d.]+)',
        (ROOT / 'app/src/recommendation-regions.ts').read_text(encoding='utf-8'))}
    block = re.search(r'NOT_ENOUGH_PHOTOS = new Set\(\[(.*?)\]\)', (ROOT / 'app/src/browse-context.ts').read_text(encoding='utf-8'), re.S)
    assert block, 'app/src/browse-context.ts 의 제외 구역 목록을 찾지 못했어요'
    hidden = set(re.findall(r"'([a-z-]+)'", block[1]))
    assert hidden == {'gangneung-jumunjin', 'jeju-aewol', 'jeju-seogwipo', 'jeju-seongsan'}
    assert info.AREAS == {key: area for key, area in presets.items() if key not in hidden}
    # 구역을 고르지 않은 첫 목록은 전과 같다: 도시의 첫 구역이 곧 기본 기준점
    for city, origin in info.ORIGINS.items():
        assert next(area for area in info.AREAS.values() if area['city'] == city) is origin
        assert info.origin_for(city) is origin
    assert info.origin_for('seoul', 'busan-nampo') is None and info.origin_for('seoul', 'nowhere') is None


def test_every_offered_area_has_a_page_of_photographed_places(tmp_path, monkeypatch):
    """배포되는 자료 기준: 고를 수 있는 구역에는 사진이 준비된 곳이 10곳 이상이고, 끝까지 겹치지 않게 이어 볼 수 있다."""
    path = tmp_path / 'places.sqlite3'
    shutil.copy2(ROOT / 'catalog/places.sqlite3', path)
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    monkeypatch.setenv('RATE_LIMIT_PREVIEW_PER_MIN', '0')
    with TestClient(app) as client:
        for area, origin in info.AREAS.items():
            first = client.get(f"/preview/browse?city={origin['city']}&visit_date={DAY}&area={area}").json()
            assert first['photo_total'] >= 10, (area, first['photo_total'])
            assert first['browse_origin'] == origin
        total, seen, order = first['photo_total'], [], []
        assert origin['city'] == 'jeju' and total > BROWSE_PAGE
        for offset in range(0, total, BROWSE_PAGE):
            page = client.get(f'/preview/browse?city=jeju&visit_date={DAY}&offset={offset}').json()
            assert page['photo_total'] == total and all(item['cover_photo'] for item in page['items'])
            seen += [item['place_id'] for item in page['items']]
            order += [(bool(item['hours'] and item['hours']['closed']), item['distance_m']) for item in page['items']]
        assert len(seen) == len(set(seen)) == total
        assert order == sorted(order), '쪽을 넘겨도 휴무 아닌 곳 → 가까운 순이 이어진다'


@pytest.fixture
def museums(tmp_path, monkeypatch):
    """종로 기준점 둘레의 장소 30곳(그중 사진 14곳)과 홍대 구역에만 드는 한 곳."""
    path = tmp_path / 'browse.sqlite3'
    monkeypatch.setenv('PLACE_CATALOG_DB', str(path))
    monkeypatch.setenv('RATE_LIMIT_PREVIEW_PER_MIN', '0')
    catalog.import_response('seoul', {'elements': [
        {'type': 'node', 'id': n, 'lat': 37.5796 + n * .001, 'lon': 126.977,
         'tags': {'name': f'Museum {n}', 'tourism': 'museum'}} for n in range(1, 31)] + [
        {'type': 'node', 'id': 99, 'lat': HONGDAE['lat'], 'lon': 126.90, 'tags': {'name': 'West Museum', 'tourism': 'museum'}}]})
    rows = catalog.search(37.5796, 126.977, 5000)
    west = catalog.search(HONGDAE['lat'], HONGDAE['lng'], 3000)
    west = next(row for row in west if row['name'] == 'West Museum')
    photo = photos.reusable_image(image_page())
    # 사진은 먼 쪽 14곳에만: 가까워도 사진이 없으면 뒤로 간다
    photographed = [row['id'] for row in rows[-14:]] + [west['id']]
    photos.store_photos([{**photo, 'place_id': pid, 'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': 1} for pid in photographed], path)
    return {'photographed': photographed[:-1], 'rows': [row['id'] for row in rows], 'west': west['id']}


def test_more_continues_the_same_order_and_stops_at_the_last_photo(museums):
    url = f'/preview/browse?city=seoul&visit_date={DAY}'
    with TestClient(app) as client:
        first = client.get(url).json()
        assert first == client.get(url + '&offset=0').json() == client.get(url + '&area=seoul-jongno').json()
        assert first['photo_total'] == 14
        assert [item['place_id'] for item in first['items']] == museums['photographed'][:12]
        rest = client.get(url + '&offset=12')
        assert [item['place_id'] for item in rest.json()['items']] == museums['photographed'][12:]
        assert rest.json()['photo_total'] == 14 and rest.headers['cache-control'] == PUBLIC_CDN and 'set-cookie' not in rest.headers
        assert client.get(url + '&offset=24').json()['items'] == [], '사진 없는 곳으로는 이어지지 않는다'
        for offset in ('-12', '5', '1212', 'x'):
            bad = client.get(url + '&offset=' + offset)
            assert bad.status_code == 422 and bad.headers['cache-control'] == 'no-store', offset


def test_first_page_still_fills_up_with_places_waiting_for_photos(museums, monkeypatch):
    from api import catalog_recommendations as rec
    kept = set(museums['photographed'][:3])
    original = rec.photos_for
    monkeypatch.setattr(rec, 'photos_for', lambda ids: {pid: found for pid, found in original(ids).items() if pid in kept})
    with TestClient(app) as client:
        listing = client.get(f'/preview/browse?city=seoul&visit_date={DAY}').json()
        assert listing['photo_total'] == 3 and len(listing['items']) == 12
        assert [bool(item['cover_photo']) for item in listing['items']] == [True] * 3 + [False] * 9


def test_area_moves_only_the_origin_and_must_belong_to_the_city(museums):
    url, west = f'/preview/browse?city=seoul&visit_date={DAY}', museums['west']
    with TestClient(app) as client:
        assert west not in {item['place_id'] for item in client.get(url).json()['items']}
        listing = client.get(url + '&area=seoul-hongdae')
        assert listing.headers['cache-control'] == PUBLIC_CDN and listing.json()['browse_origin'] == HONGDAE
        assert listing.json()['items'][0]['place_id'] == west
        for area in ('busan-nampo', 'jeju-seogwipo', 'x', ''):
            assert client.get(url + '&area=' + area).status_code == 422, area
        detail = f'/preview/browse/{west}?city=seoul&visit_date={DAY}'
        assert client.get(detail + '&area=seoul-hongdae').json()['browse_origin'] == HONGDAE
        # 구역 없는 링크(사이트맵·예전 공유)는 그 장소가 드는 구역을 기준으로 연다
        assert client.get(detail).json()['browse_origin'] == HONGDAE
        assert client.get(detail).json()['distance_m'] == listing.json()['items'][0]['distance_m']
        assert client.get(detail + '&area=seoul-jamsil').status_code == 404
        assert client.get(detail + '&area=busan-nampo').status_code == 422
        # 기본 구역에도 드는 장소는 전처럼 기본 기준점
        near = f"/preview/browse/{museums['rows'][0]}?city=seoul&visit_date={DAY}"
        assert client.get(near).json()['browse_origin'] == info.ORIGINS['seoul']


def test_area_places_have_public_pages_and_area_titles(museums, tmp_path):
    from deploy.vercel.frontend import register_seo_routes, register_spa_routes
    entry = tmp_path / 'index.html'
    entry.write_text('<html><head><title>포토스팟</title><link rel="canonical" href="/"><meta property="og:url" content="/"></head></html>', encoding='utf-8')
    site = FastAPI()
    register_spa_routes(site, entry)
    register_seo_routes(site)
    base, west = 'https://photospot.litaandd.com', museums['west']
    with TestClient(site) as web:
        page = web.get(f'/browse/{west}?city=seoul')
        assert page.status_code == 200 and '<title>West Museum · 서울 홍대·연남 · 포토스팟</title>' in page.text
        assert f'{base}/browse/{west}?city=seoul' in web.get('/sitemap.xml').text
        listed = web.get(f'/browse?city=seoul&date={DAY}&area=seoul-hongdae').text
        assert '<title>서울 홍대·연남 둘러보기 · 포토스팟</title>' in listed
        assert f'rel="canonical" href="{base}/browse?city=seoul"' in listed, '검색에는 도시 주소 하나만'
        assert f'content="{base}/browse?city=seoul&amp;area=seoul-hongdae&amp;date={DAY}"' in listed
        for area in ('busan-nampo', '<script>', 'jeju-aewol'):
            other = web.get('/browse', params={'city': 'seoul', 'area': area}).text
            assert '<title>서울 종로·북촌 둘러보기 · 포토스팟</title>' in other and area not in other


def test_intro_uses_only_korean_text_from_tourism_bodies(monkeypatch):
    from pipeline import catalog_mbti
    row = {'provider': 'tourism', 'label': '국가유산진흥원 · 강릉 선교장', 'excerpt': ' 한국 전통가옥이다. ', 'source_url': 'https://www.kh.or.kr/x', 'checked_at': '2026-11-13'}
    def intro(**changes):
        monkeypatch.setattr(catalog_mbti, 'descriptions_for', lambda ids: {'p': [{**row, **changes}]})
        return info.intro_for('p')
    assert intro() == {'excerpt': '한국 전통가옥이다.', 'source_label': '국가유산진흥원', 'source_url': 'https://www.kh.or.kr/x', 'checked_at': '2026-11-13'}
    for provider in ('instagram', 'naver', 'official'):
        assert intro(provider=provider) is None, provider
    assert intro(excerpt='a spacious courtyard') is None
    assert info.intro_for('other') is None


def test_detail_carries_the_intro(museums, monkeypatch):
    pid = museums['rows'][0]
    url = f'/preview/browse/{pid}?city=seoul&visit_date={date(2026, 12, 27)}'
    with TestClient(app) as client:
        assert client.get(url).json()['intro'] is None
        intro = {'excerpt': '소개', 'source_label': '기관', 'source_url': 'https://www.kh.or.kr/x', 'checked_at': '2026-11-13'}
        monkeypatch.setattr(info, 'intro_for', lambda place_id: intro if place_id == pid else None)
        assert client.get(url).json()['intro'] == intro
