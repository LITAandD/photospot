"""Sourced public visit facts. Never infer venue setting/time/fees from its category."""
from datetime import date
from functools import lru_cache
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from pipeline.catalog_visitors import today
from pipeline.catalog_visuals import REVIEWS

# Coordinates match the existing starting-place presets, not an invented GPS location.
ORIGINS = {
    'seoul': {'city': 'seoul', 'label': '서울 종로·북촌', 'lat': 37.5796, 'lng': 126.977},
    'busan': {'city': 'busan', 'label': '부산 해운대·미포', 'lat': 35.1587, 'lng': 129.1604},
    'gangneung': {'city': 'gangneung', 'label': '강릉 경포·초당', 'lat': 37.7953, 'lng': 128.9090},
    'jeju': {'city': 'jeju', 'label': '제주 제주시', 'lat': 33.4996, 'lng': 126.5312},
}
# 둘러보기에서 고를 수 있는 구역. id·이름·좌표는 앱의 시작 지점 프리셋(app/src/recommendation-regions.ts)과 같다.
# 사진이 준비된 곳이 10곳이 안 되는 프리셋(주문진·애월·서귀포·성산)은 넣지 않는다(2026-12-27 요청자 결정).
# 앱의 app/src/browse-context.ts 목록과 같아야 한다: tests/test_browse_areas.py 가 둘을 맞춰 본다.
# 도시마다 첫 구역이 구역을 고르지 않았을 때의 기준점(ORIGINS)이다.
AREAS = {
    'seoul-jongno': ORIGINS['seoul'],
    'seoul-seongsu': {'city': 'seoul', 'label': '서울 성수·서울숲', 'lat': 37.5446, 'lng': 127.0438},
    'seoul-hongdae': {'city': 'seoul', 'label': '서울 홍대·연남', 'lat': 37.5587, 'lng': 126.9245},
    'seoul-yeouido': {'city': 'seoul', 'label': '서울 여의도·한강', 'lat': 37.5281, 'lng': 126.9328},
    'seoul-jamsil': {'city': 'seoul', 'label': '서울 잠실·석촌호수', 'lat': 37.5101, 'lng': 127.1026},
    'seoul-namsan': {'city': 'seoul', 'label': '서울 남산·이태원', 'lat': 37.5513, 'lng': 126.9882},
    'seoul-gangnam': {'city': 'seoul', 'label': '서울 강남·코엑스', 'lat': 37.5118, 'lng': 127.0592},
    'busan-haeundae': ORIGINS['busan'],
    'busan-gwangalli': {'city': 'busan', 'label': '부산 광안리', 'lat': 35.1509, 'lng': 129.1191},
    'busan-nampo': {'city': 'busan', 'label': '부산 남포·감천', 'lat': 35.0975, 'lng': 129.0230},
    'busan-yeongdo': {'city': 'busan', 'label': '부산 영도·흰여울', 'lat': 35.0774, 'lng': 129.0457},
    'busan-songjeong': {'city': 'busan', 'label': '부산 송정·기장 해안', 'lat': 35.1805, 'lng': 129.2033},
    'gangneung-gyeongpo': ORIGINS['gangneung'],
    'gangneung-anmok': {'city': 'gangneung', 'label': '강릉 안목·남항진', 'lat': 37.7727, 'lng': 128.9482},
    'jeju-city': ORIGINS['jeju'],
}
DATA = Path(__file__).resolve().parents[1] / 'pipeline/data/public_place_info.json'
BROWSE_RADIUS_M = 5000


def origin_for(city, area=None):
    """고른 구역의 기준점. 구역이 없으면 도시의 기본 기준점, 그 도시의 구역이 아니면 None."""
    if area is None: return ORIGINS.get(city)
    origin = AREAS.get(area)
    return origin if origin and origin['city'] == city else None


def covering_origin(place):
    """구역 없이 열린 장소의 기준점: 도시 기본 구역의 범위 안이면 그 구역, 아니면 범위 안에서 가장 가까운 구역, 없으면 None."""
    from pipeline.place_catalog import distance_m
    distances = [(distance_m(origin['lat'], origin['lng'], place), origin) for origin in AREAS.values()]
    within = [(origin is not ORIGINS[origin['city']], metres, origin) for metres, origin in distances if metres <= BROWSE_RADIUS_M]
    return min(within, key=lambda entry: entry[:2])[2] if within else None


def detail_origin(city, area, place):
    """상세의 기준점(응답과 공개 페이지가 같이 쓴다): 주소의 구역이 이 장소를 담으면 그 구역, 아니면 covering_origin. 그 도시에서 볼 수 없는 장소면 None."""
    from pipeline.place_catalog import distance_m
    chosen = origin_for(city, area) if area else None
    if chosen and distance_m(chosen['lat'], chosen['lng'], place) <= BROWSE_RADIUS_M: return chosen
    origin = covering_origin(place)
    return origin if origin and origin['city'] == city else None


def browse_city(place):
    origin = covering_origin(place)
    return origin['city'] if origin else None


HANGUL = re.compile(r'[가-힣]')


def intro_for(place_id):
    """장소 소개: 저장소에 출처·확인일과 함께 있는 관광 기관의 한국어 소개만. 업체 홍보 글·방문자 평가·외국어 발췌는 소개로 쓰지 않는다."""
    from pipeline.catalog_mbti import descriptions_for
    entry = next((d for d in descriptions_for([place_id]).get(place_id, [])
                  if d['provider'] == 'tourism' and HANGUL.search(d['excerpt'])), None)
    return entry and {'excerpt': entry['excerpt'].strip(), 'source_label': entry['label'].split(' · ')[0],
                      'source_url': entry['source_url'], 'checked_at': entry['checked_at']}


KINDS = {'setting', 'background', 'photo_point', 'recommended_time', 'admission', 'reservation'}
HOSTS = {'royal.khs.go.kr', 'www.gogung.go.kr', 'korean.visitseoul.net'}


@lru_cache(maxsize=1)
def reviewed():
    return json.loads(DATA.read_text(encoding='utf-8'))


def facts_for(place_id, evidence=None, cover=None, *, on=None):
    current = on or today()
    facts = []
    for fact in reviewed().get(place_id, []):
        parsed = urlsplit(fact['source_url'])
        age = (current - date.fromisoformat(fact['checked_at'])).days
        if (fact['kind'] in KINDS and parsed.scheme == 'https' and parsed.hostname in HOSTS
                and not parsed.username and parsed.port in (None, 443) and 0 <= age <= fact.get('valid_days', 30)):
            facts.append({k: v for k, v in fact.items() if k != 'valid_days'})
    # A reviewed observation describes only the exact cover, not the whole venue.
    review = REVIEWS.get(place_id)
    if (evidence and cover and review and review['scene_usable'] and
            (review['photo_url'], review['source_url']) == (evidence['photo_url'], evidence['source_url']) == (cover['url'], cover.get('source_url'))):
        attrs = evidence.get('attributes', {})
        labels = {'linear': '직선적인 구조', 'curved': '곡선이 있는 구조', 'organic': '자연스러운 형태', 'volumetric': '입체적인 구조'}
        if attrs.get('form') in labels and attrs['form'] == review['form']:
            facts.append({'kind': 'background', 'label': '대표사진 배경', 'value': labels[attrs['form']],
                          'source_label': '해당 대표사진 형태 검토', 'source_url': cover['source_url'],
                          'checked_at': review['checked_at']})
    return facts
