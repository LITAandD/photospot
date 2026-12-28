"""Reviewed cover photos: which photo of a place is shown first.

data/place_cover_photos.json names one photo per place. Re-importing photos resets the
stored priority of Commons rows, so the choice is kept here instead of in the catalog.
Only the order inside that one place changes. While the listed photo is missing, hidden
by a review or not reusable, the place falls back to the normal order.
"""
import json
from pathlib import Path

from .photo_identity import source_key

MANIFEST = Path(__file__).parent / 'data/place_cover_photos.json'
COVERS = {row['place_id']: row for row in json.loads(MANIFEST.read_text(encoding='utf-8'))['places']}


def cover_first(place_id, photos):
    """photos with the reviewed cover moved to the front; the rest keep their order."""
    cover = COVERS.get(place_id)
    if cover is None:
        return photos
    # A Commons file page is one photo whatever thumbnail size the row stores; other
    # source pages can list several photos, so there the image address must match too.
    key = source_key(cover['source_url'])
    for i, photo in enumerate(photos):
        if (source_key(photo['source_url']) == key if key else
                (photo['url'], photo['source_url']) == (cover['photo_url'], cover['source_url'])):
            return [photo, *photos[:i], *photos[i + 1:]]
    return photos
