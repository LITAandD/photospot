"""Personal preview: stateless profile calculations and shared photo likes.

Run on 127.0.0.1:8001 via npm run demo. No birth data or profiles are stored
by this service. Photo likes and exact-image observations use a separate PostgreSQL
store. This application is separate from the authenticated production API.
"""
from pipeline.catalog_visitors import today as kst_today
from datetime import date
from pathlib import Path
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Path as PathParam, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from . import schemas as S, labels as L, observability
from .catalog_models import PreviewQuery as PreviewIn, PlaceSummaryQuery
from .media_constants import BROWSE_PAGE, GALLERY_PAGE
from .rate_limit import per_minute, retry_after
from .crowding import router as crowd_router
from .validation import validation_detail
from .photo_like_routes import preview_router, browser_identity
from .analytics_routes import preview_router as events_router
from .visitor_photo_routes import router as visitor_photo_router, maintenance_router as visitor_maintenance_router
from .shot_guides import router as shot_router
from psycopg import Error as DatabaseError
from psycopg_pool import PoolTimeout
from saju.calculator import ForcetellerStyleCalculator

observability.setup('personal-preview')
app = FastAPI(title="PhotoSpot personal preview", docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(preview_router)
app.include_router(events_router)
app.include_router(visitor_photo_router)
app.include_router(visitor_maintenance_router)
app.include_router(shot_router)
app.include_router(crowd_router, prefix='/preview')
# Innermost so whole bodies reach it and minimum_size applies (BaseHTTPMiddleware streams).
app.add_middleware(observability.SelectiveGZip, exclude=(), minimum_size=1000, compresslevel=5)


# Public and unauthenticated: per-IP, per-process limit (RATE_LIMIT_PREVIEW_PER_MIN, 0 disables).
rate_limits = [("/preview/", per_minute("RATE_LIMIT_PREVIEW_PER_MIN", 120))]


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    wait = retry_after(request, rate_limits)
    if wait is not None:
        return JSONResponse(status_code=429, content={"title": "요청이 너무 많아요. 잠시 후 다시 시도해 주세요", "status": 429},
                            headers={"Retry-After": str(wait)})
    return await call_next(request)


# Added after the limiter so it wraps it: 429 responses keep CORS headers.
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:8081", "http://127.0.0.1:8081"],
                   allow_methods=["POST", "GET"], allow_headers=["Content-Type"], allow_credentials=True)
# no-store for /preview/*, /health and HTML; hashed bundles under /_expo/static and /assets are immutable.
app.add_middleware(observability.ResponseHeaders)
app.add_middleware(observability.RequestLog, service='personal-preview')


@app.exception_handler(RequestValidationError)
async def validation_error(request, exc):
    # Do not echo sensitive birth inputs in validation errors/logs.
    return JSONResponse(status_code=422, content={"title": "입력값을 확인해 주세요", "status": 422,
                        "detail": validation_detail(exc.errors())})


@app.exception_handler(HTTPException)
async def http_error(request, exc):
    return JSONResponse(status_code=exc.status_code, content={"title": str(exc.detail), "status": exc.status_code}, headers=exc.headers)


@app.exception_handler(DatabaseError)
@app.exception_handler(PoolTimeout)
async def likes_database_error(request, exc):
    # Only like writes depend on the store; reads degrade inside api.photo_likes,
    # so a store error anywhere else is a real failure for the error tracker.
    if not request.url.path.startswith('/preview/photo-likes'):
        raise exc
    return JSONResponse(status_code=503, content={'title': '좋아요 저장소에 연결하지 못했어요. 잠시 후 다시 시도해 주세요', 'status': 503})


OWNER_PHOTOS = Path(__file__).resolve().parents[1] / 'catalog' / 'photos' / 'owner'
OWNER_PHOTO_NAME = re.compile(r'[a-f0-9]{32}\.(?:jpg|png|webp)')


@app.get('/preview/photos/owner/{name}')
def owner_photo(name: str):
    """운영자 제출 사진 파일. 이름은 pipeline.owner_photos가 검사한 해시 이름만 받는다."""
    if not OWNER_PHOTO_NAME.fullmatch(name) or not (OWNER_PHOTOS / name).is_file():
        raise HTTPException(404, '사진을 찾지 못했어요.')
    return FileResponse(OWNER_PHOTOS / name)


@app.get("/health")
def health():
    # Always 200: `ok` reports the catalog, `likes.reachable` the store (1s probe).
    return observability.health("personal-preview")


def height_band(profile):
    height = profile.get("height_cm")
    if height is None:
        return None
    low, high = {"female": (157, 167), "male": (170, 180)}.get(profile.get("gender"), (163, 174))
    return "small" if height < low else "tall" if height >= high else "medium"


@app.post("/preview/profile", response_model=S.ProfileOut)
def validate_profile(body: S.Profile):
    p = body.model_dump()
    return {**p, "height_band": height_band(p), "profile_exists": True}


@app.post("/preview/saju", response_model=S.SajuOut)
def calculate_saju(body: S.SajuIn):
    if not body.consent:
        raise HTTPException(400, "사주 계산에는 동의가 필요해요")
    result = ForcetellerStyleCalculator().calculate(body.birth_date, body.birth_time, body.calendar, body.leap_month, body.birth_hour_branch)
    return {"method": "forceteller_v1", "percents": result.elements.percents,
            "dominant_element": result.dominant, "dominant_label": L.VALUE_LABELS["element"][result.dominant],
            "pillars": result.pillars.as_dict(), "corrections": result.elements.corrections,
            "has_birth_time": body.birth_time is not None or body.birth_hour_branch is not None}



def profile_card(body: PreviewIn):
    from .catalog_scoring import catalog_card
    return catalog_card(body.profile.model_dump())


@app.post("/preview/type-card", response_model=S.TypeCard)
def get_type_card(body: S.StoredProfile):
    return profile_card(PreviewIn(profile=body, visit_date=kst_today()))


UNKNOWN_AREA = '선택한 도시에 없는 구역이에요. 구역을 다시 골라 주세요.'


@app.get('/preview/browse', response_model=S.PublicBrowseList)
def browse(city: Literal['seoul', 'busan', 'gangneung', 'jeju'], visit_date: date, area: str | None = None,
           offset: Annotated[int, Query(ge=0, le=1200, multiple_of=BROWSE_PAGE)] = 0):
    """Public city catalog. No profile, GPS, voter cookie, login or consent writes.

    area 는 거리의 기준점만 바꾸고, offset 은 같은 순서를 이어서 보여 준다(사진이 준비된 곳까지만).
    """
    from .catalog_recommendations import recommend
    from .public_place_info import BROWSE_RADIUS_M, origin_for
    origin = origin_for(city, area)
    if not origin: raise HTTPException(422, UNKNOWN_AREA)
    body = PreviewIn(visit_date=visit_date, lat=origin['lat'], lng=origin['lng'], radius_m=BROWSE_RADIUS_M, limit=BROWSE_PAGE)
    result = recommend(body, profile_card(body), nearby=True, detail_ids=set(), public_browse=True, offset=offset)
    return {'items': S.RecommendationList.model_validate(result['recommendations']).items, 'browse_origin': origin,
            'photo_total': result['photo_total']}


@app.get('/preview/browse/{place_id}', response_model=S.PublicPlaceDetail)
def browse_detail(place_id: UUID, city: Literal['seoul', 'busan', 'gangneung', 'jeju'], visit_date: date, area: str | None = None):
    from .catalog_bridge import find_many
    from .public_visit_reference import supplement
    from .catalog_recommendations import recommend
    from .public_place_info import BROWSE_RADIUS_M, detail_origin, intro_for, origin_for
    from pipeline.place_duplicates import canonical
    pid, origin = canonical(place_id), origin_for(city, area)
    if not origin: raise HTTPException(422, UNKNOWN_AREA)
    # 구역이 없거나 맞지 않는 링크(사이트맵·예전 공유)로도 구역 안의 장소는 열린다. 구역 밖이면 아래에서 404.
    if found := find_many([pid]).get(pid): origin = detail_origin(city, area, found) or origin
    body = PreviewIn(visit_date=visit_date, lat=origin['lat'], lng=origin['lng'], radius_m=BROWSE_RADIUS_M, place_ids=[pid], limit=1)
    result = recommend(body, profile_card(body), nearby=False, detail_ids={pid}, public_browse=True)
    items = result['recommendations'].items
    if not items or pid not in result['places']:
        raise HTTPException(404, '선택한 도시의 둘러보기 범위에서 이 장소를 찾지 못했어요.')
    item, place = items[0], result['places'][pid]
    detail = S.PublicPlaceDetail(place_id=pid, name=place.name, place_group=place.place_group, address=place.address,
                                 cover_photo=item.cover_photo, distance_m=item.distance_m, browse_origin=origin,
                                 hours=place.hours, facts=item.public_facts, intro=intro_for(pid))
    return supplement(detail)


@app.post('/preview/places/summary', response_model=list[S.PlaceSummary])
def place_summaries(body: PlaceSummaryQuery, request: Request):
    from .catalog_bridge import preview_summaries
    return preview_summaries(body.place_ids, body.visit_date, browser_identity(request))


@app.get('/preview/places/{place_id}/photos', response_model=S.PhotoPage)
def place_photos(request: Request, place_id: str = PathParam(max_length=64),
                 offset: int = Query(0, ge=0, le=10_000), limit: int = Query(GALLERY_PAGE, ge=1, le=GALLERY_PAGE * 4)):
    """상세 갤러리의 다음 쪽(F-2). 상세 응답의 photos(앞 GALLERY_PAGE 장)와 같은 순서로 offset 번째부터 limit 장.
    보는 사람의 좋아요 표시(liked)가 들어가므로 개인 응답이며 캐시하지 않는다(no-store)."""
    from .catalog_bridge import find
    from .catalog_media import photos_for
    from .catalog_recommendations import ranked_photos
    from .scoring_cache import catalog_scope
    place_id = find(place_id)['id']        # a hidden duplicate's id pages its representative's photos
    with catalog_scope():
        ranked = ranked_photos(place_id, photos_for([place_id]).get(place_id, []), browser_identity(request))
    return {'items': ranked[offset:offset + limit], 'total': len(ranked), 'offset': offset}


def evaluate(body: PreviewIn):
    """Full evaluation used by internal scoring/contract checks."""
    from .catalog_recommendations import recommend
    return recommend(body, profile_card(body))


@app.post("/preview/evaluate")
def evaluate_response(body: PreviewIn, request: Request):
    from .catalog_recommendations import recommend
    return recommend(body, profile_card(body), nearby=not bool(body.place_ids),
                     detail_ids=set(body.place_ids), gallery_ids=set(body.place_ids) if body.include_gallery else set(),
                     voter=browser_identity(request))
