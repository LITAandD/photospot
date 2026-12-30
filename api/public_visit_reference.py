"""Optional, reviewed tourism information for the public detail page only.

No requests, imports or writes. The deployment supplies an approved private
snapshot only after the storage application and individual matches are reviewed.
"""
from datetime import date
from functools import lru_cache
import json
import logging
import os
from pathlib import Path
import re
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from pipeline.catalog_visitors import today
from .schemas import PublicPlaceIntro, PublicVisitReference

log = logging.getLogger(__name__)
SOURCE = 'https://conlab.visitkorea.or.kr/TAP/#/useServiceGuide/2'


class ReviewedEntry(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, str_max_length=5000)
    place_id: UUID
    name: str
    content_id: str = Field(pattern=r'^[0-9]+$')
    checked_at: date
    address: str | None = None
    opening: str | None = None
    closure: str | None = None
    admission: str | None = None
    description: str | None = None

    @field_validator('address', 'opening', 'closure', 'admission', 'description')
    @classmethod
    def plain_text(cls, value):
        if not value:
            return None
        text = re.sub(r'<br\s*/?>', '\n', value, flags=re.I)
        if re.search(r'<[^>]+>', text):
            raise ValueError('plain text only')
        return '\n'.join(line.strip() for line in text.splitlines() if line.strip()) or None


@lru_cache(maxsize=1)
def _snapshot(path, modified):
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('approved') is not True or not isinstance(data.get('places'), list):
        return {}
    by_place, seen, ambiguous = {}, {}, set()
    for row in data['places']:
        if not isinstance(row, dict) or row.get('reviewed') is not True:
            continue
        try:
            entry = ReviewedEntry.model_validate({k: v for k, v in row.items() if k != 'reviewed'})
        except ValidationError:
            log.warning('visit_reference_invalid_row')
            continue
        pid = str(entry.place_id)
        if pid in by_place:
            ambiguous.add(pid)
        if entry.content_id in seen:
            ambiguous.update((pid, seen[entry.content_id]))
        by_place[pid] = entry
        seen[entry.content_id] = pid
    return {pid: entry for pid, entry in by_place.items() if pid not in ambiguous}


def supplement(detail, *, on=None):
    """Fill missing fields on a new response. Never feed the scorer or the hours engine."""
    filename = os.environ.get('PHOTOSPOT_APPROVED_VISIT_FILE')
    if not filename:
        return detail
    path = Path(filename)
    try:
        entry = _snapshot(path, path.stat().st_mtime_ns).get(detail.place_id)
    except (OSError, ValueError, RecursionError):
        log.warning('visit_reference_unavailable')
        return detail
    if not entry or entry.name != detail.name or not 0 <= ((on or today()) - entry.checked_at).days <= 30:
        return detail

    source = dict(source_label='출처 · ⓒ한국관광공사', source_url=SOURCE, checked_at=entry.checked_at)
    address = entry.address if not (detail.address or '').strip() else None
    intro = detail.intro
    if not intro and entry.description:
        text = re.split(r'(?:^|\n)\s*◎', entry.description, maxsplit=1)[0].strip()
        if re.search('[가-힣]', text):
            intro = PublicPlaceIntro(excerpt=text, **source)
    hours = detail.hours
    # Do not override even an expired official schedule or extrapolate a date.
    fallback = not hours or (hours.stale and hours.provider == 'openstreetmap')
    opening = entry.opening if fallback else None
    closure = entry.closure if fallback else None
    admission = None if any(f.kind == 'admission' for f in detail.facts) else entry.admission
    reference = None
    if any((opening, closure, admission, address)):
        reference = PublicVisitReference(opening=opening, closure=closure, admission=admission,
                                         address_supplied=bool(address), **source)
    return detail.model_copy(update={'address': address or detail.address, 'intro': intro, 'visit_reference': reference})
