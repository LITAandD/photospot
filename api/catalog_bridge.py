"""Authenticated production access to the same public catalog as the web preview."""
from fastapi import HTTPException
from pipeline import place_catalog as catalog
from pipeline.place_duplicates import canonical
from pipeline.place_quality import row_exclusion
from .catalog_media import photos_for
from .catalog_models import CatalogQuery
from .catalog_recommendations import recommend, public_name
from .schemas import StoredProfile


def enabled(request):
    return request.app.state.settings.recommendation_backend == 'catalog'


def evaluate(profile, visit, nearby=True, voter=None, **kwargs):
    # 저장된 프로필은 입력 검증(Profile)보다 느슨하게 읽는다: 만 14세 기준 전에 저장된 연도로 추천이 500이 되면 안 된다
    body = CatalogQuery(profile=StoredProfile.model_validate(profile), element=profile.get('element'),
                        percents=profile.get('saju_percents'), visit_date=visit, **kwargs)
    return recommend(body, None, nearby, voter=voter)


def detail(profile, visit, place, use_saju=False, voter=None):
    """Score only the requested place; identical to its entry in a nearby evaluation."""
    return evaluate(profile, visit, nearby=False, lat=place['lat'], lng=place['lng'],
                    use_saju=use_saju, place_ids=[place['id']], voter=voter)['places'][place['id']]


def find_many(place_ids) -> dict[str, dict]:
    """Active, displayable catalog places by requested id in one query (missing ids are omitted).

    A reviewed duplicate that was hidden (pipeline/place_duplicates) resolves to its
    representative: the key stays the requested id, the row (and its 'id') is the representative's.
    """
    ids = list(dict.fromkeys(str(p) for p in place_ids))
    out = {}
    if not ids: return out
    wanted = list(dict.fromkeys(canonical(pid) for pid in ids))
    rows = {}
    with catalog.connect() as conn:
        for start in range(0, len(wanted), 400):
            batch = wanted[start:start + 400]
            for row in conn.execute(f"SELECT * FROM places WHERE active=1 AND id IN ({','.join('?' * len(batch))})", batch):
                if not row_exclusion(row): rows[row['id']] = dict(row)
    for pid in ids:
        row = rows.get(canonical(pid))
        if row is not None: out[pid] = dict(row)
    return out


def find(place_id):
    row = find_many([place_id]).get(str(place_id))
    if row is None: raise HTTPException(404, '장소를 찾을 수 없어요')
    return row


def find_recommendation(rec_id: int):
    """Catalog recommendation IDs are the persistent catalog row IDs (a hidden duplicate's → its representative)."""
    with catalog.connect() as conn:
        row = conn.execute('SELECT * FROM places WHERE row_id=?', (rec_id,)).fetchone()
    if row is not None and canonical(row['id']) != row['id']:
        return find_many([row['id']]).get(row['id']) or _missing_recommendation()
    if row is None or not row['active'] or row_exclusion(row): _missing_recommendation()
    return dict(row)


def _missing_recommendation():
    raise HTTPException(404, '추천 기록을 찾을 수 없어요')


def bookmark_rows(ids):
    """Bookmark entries keyed by the saved id, in the given order; unknown ids are skipped.

    A saved id of a hidden duplicate shows its representative: the entry's place_id is the
    representative's id, so the caller can drop the second entry when both were saved.
    """
    places = find_many(ids)
    photos = photos_for([p['id'] for p in places.values()])
    from . import photo_likes
    votes, enabled = photo_likes.snapshot(photos)
    photos = photo_likes.rank(photos, votes, enabled)
    return {pid: {'place_id': p['id'], 'name': public_name(p), 'address': p['address'],
                  'cover_photo': next(iter(photos.get(p['id'], [])), None)} for pid, p in places.items()}


def preview_summaries(ids, visit, voter=None):
    """Resolve saved IDs without scoring, galleries or nearby-place searches.

    Preserve the preview's existing name/address/cover behavior, including saved
    inactive records that remain displayable. This neither persists saved IDs nor
    creates a voter cookie; photo rights and live vote-based cover choice still apply.

    One entry per resolvable requested id, in request order. A hidden duplicate id
    resolves to its representative: place_id is the representative's and requested_id
    names the id that was asked for, so the browser can rewrite its stored ids.
    """
    from . import photo_likes
    from .catalog_media import cover_thumbnail
    from .scoring_cache import catalog_scope
    from pipeline.place_hours import hours_for
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    with catalog_scope():
        if not catalog.metadata()['count']:
            raise HTTPException(503, '추천할 장소를 준비하고 있어요. 잠시 후 다시 확인해 주세요.')
        places = {p['id']: p for p in catalog.search(37.5796, 126.977, 5000, [canonical(pid) for pid in ids], nearby=False)}
        photos = photos_for(places)
        votes, _, enabled = photo_likes.read(photos, voter)
        photos = photo_likes.rank(photos, votes, enabled)
        result = []
        for requested in ids:
            pid = canonical(requested)
            if pid not in places:
                continue
            place = places[pid]
            hours = hours_for(place, visit)
            cover = next(iter(photos.get(pid, [])), None)
            if cover:
                cover = dict(cover)           # the same representative may be listed twice
                cover['thumb_url'] = cover_thumbnail(cover)
            result.append({'place_id': pid, 'requested_id': requested, 'name': public_name(place),
                           'address': (hours['address'] or place['address']) if hours else place['address'],
                           'cover_photo': cover})
        return result
