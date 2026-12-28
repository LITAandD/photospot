"""Catalog photos as served to people: only images with a reusable licence by default.

Official brand/shop photos (e.g. '© Starbucks Korea') carry no reuse grant. They stay
in the catalog for provenance but are shown only when ALLOW_OFFICIAL_BRAND_PHOTOS=1,
which an operator may set only after obtaining written permission from the owner.

장소별 사진 목록은 프로필과 무관하므로 scoring_cache에 두고 요청 간 재사용한다(F005: 후보
수천 곳의 사진 3천여 장을 매 요청 정규식으로 다시 고르던 비용). thumb_url()은 목록 카드가 960px
썸네일 대신 받을 작은 위키미디어 썸네일 주소를 만든다(F034; 스키마에 thumb_url 필드가 생기면 커버에 싣는다).
"""
import os
import re
from urllib.parse import urlsplit, urlunsplit

from pipeline import catalog_photos
from pipeline.photo_permissions import allowed as license_allows
from .scoring_cache import store

from .media_constants import THUMB_WIDTH
_THUMB_NAME = re.compile(r'^(\d+)px-(.+)$')
_RASTER = re.compile(r'\.(?:jpe?g|png|gif)$', re.I)


def brand_photos_allowed() -> bool:
    return os.environ.get('ALLOW_OFFICIAL_BRAND_PHOTOS') == '1'


def reusable(photo: dict) -> bool:
    return license_allows(photo)


WIKIMEDIA_HOSTS = {'upload.wikimedia.org', 'thumb.wikimedia.org'}
# 위키미디어가 만들어 주는 썸네일 폭(w.wiki/GHai). 그 밖의 폭(예: 800)은 HTTP 400으로 거부된다(2026-12-12 측정).
# 앱의 app/src/components/place-photo.tsx WIKIMEDIA_THUMB_WIDTHS와 같은 목록.
WIKIMEDIA_THUMB_WIDTHS = (20, 40, 60, 120, 250, 330, 500, 960, 1280, 1920, 3840)


def snap_thumb_width(width):
    """요청 폭을 허용 폭으로 올림한다(800→960, 360→500). 목록 최대값보다 크면 최대값(3840)."""
    return next((allowed for allowed in WIKIMEDIA_THUMB_WIDTHS if allowed >= width), WIKIMEDIA_THUMB_WIDTHS[-1])


def thumb_url(url, width=THUMB_WIDTH, original_width=None):
    """위키미디어 사진 URL의 width px 썸네일. 폭은 허용 폭으로 올림하고, 다른 호스트, 이미 더 작은 썸네일, 원본보다 큰 요청은 그대로 둔다.

    .../thumb/a/ab/File.jpg/960px-File.jpg?utm… → .../thumb/a/ab/File.jpg/330px-File.jpg?utm…
    .../commons/a/ab/File.jpg                   → .../commons/thumb/a/ab/File.jpg/330px-File.jpg
    카탈로그 URL의 utm 질의(커먼즈가 요청한 출처 표시)는 그대로 둔다.
    """
    try:
        parts = urlsplit(url or '')
    except ValueError:
        return url
    if parts.scheme != 'https' or parts.hostname not in WIKIMEDIA_HOSTS or parts.fragment:
        return url
    width = snap_thumb_width(width)
    if original_width and width >= original_width:
        return url
    segments = parts.path.split('/')
    if 'thumb' in segments:
        match = _THUMB_NAME.match(segments[-1])
        if not match or int(match.group(1)) <= width:
            return url
        segments[-1] = f'{width}px-{match.group(2)}'
    else:
        # /wikipedia/commons/a/ab/File.jpg: 디렉터리 두 단계 + 파일명. 래스터 파일만 썸네일 경로가 같은 이름을 쓴다.
        if len(segments) < 6 or segments[2] != 'commons' or not _RASTER.search(segments[-1]):
            return url
        segments = segments[:3] + ['thumb'] + segments[3:] + [f'{width}px-{segments[-1]}']
    return urlunsplit(('https', parts.netloc, '/'.join(segments), parts.query, ''))


def cover_thumbnail(photo, width=THUMB_WIDTH):
    """커버 사진의 목록용 썸네일 주소. 원본 폭을 알면 그보다 크게 요청하지 않는다."""
    if not license_allows(photo, modify=True) and not (reusable(photo) and
            (photo.get('license_url') or '').startswith('https://creativecommons.org/licenses/by-nd/')):
        return photo.get('original_url') or photo['url']
    return thumb_url(photo['url'], width, photo.get('width'))


def photos_for(ids) -> dict[str, list[dict]]:
    ids = list(dict.fromkeys(ids))
    cache = store('photos')             # 장소 → 브랜드 사진까지 포함한 전체 목록, None이면 사진 없음
    missing = [pid for pid in ids if pid not in cache]
    if missing:
        fresh = catalog_photos.photos_for(missing)
        for pid in missing:
            cache[pid] = fresh.get(pid)
    allowed = brand_photos_allowed()
    result = {}
    for pid in ids:
        photos = cache.get(pid)
        if photos is None:
            continue
        photos = [p for p in photos if reusable(p) or (allowed and (p.get('license') or '').startswith('© '))]
        if not photos:
            continue
        result[pid] = [dict(p) for p in photos]           # 호출부가 바꿔도 캐시는 그대로
    return result


def photo_counts_for(ids) -> dict[str, int]:
    ids, counts = list(ids), {}
    for start in range(0, len(ids), 400):   # Bounded SQLite parameter lists.
        counts.update({pid: len(photos) for pid, photos in photos_for(ids[start:start + 400]).items()})
    return counts
