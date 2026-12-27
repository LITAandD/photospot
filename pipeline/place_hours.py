"""Reviewed public official and directory schedules, kept separate from live open/closed status."""
from calendar import monthrange
from datetime import date, datetime
from functools import lru_cache
import json
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .hours_copy import check_before_visit
from .place_catalog import distance_m

DATA = Path(__file__).with_name('data') / 'place_hours.json'
DAYS = ['월', '화', '수', '목', '금', '토', '일']


class WeekSchedule(BaseModel):
    model_config = ConfigDict(extra='forbid')
    week: list[str] = Field(min_length=7, max_length=7)

    @field_validator('week')
    @classmethod
    def complete_week(cls, week):
        if any(not text.strip() for text in week):
            raise ValueError('All seven days need reviewed hours or an explicit closure')
        return week


class SeasonalHours(WeekSchedule):
    months: list[int] = Field(min_length=1, max_length=12)

    @field_validator('months')
    @classmethod
    def valid_months(cls, months):
        if len(set(months)) != len(months) or any(not 1 <= month <= 12 for month in months):
            raise ValueError('Seasonal months must be unique values from 1 to 12')
        return months


class MonthlyClosure(BaseModel):
    model_config = ConfigDict(extra='forbid')
    weekday: int = Field(ge=0, le=6)
    occurrence: Literal[-1, 1, 2, 3, 4, 5]
    label: str = Field(min_length=1)

    def applies(self, day):
        if day.weekday() != self.weekday:
            return False
        return (day.day + 7 > monthrange(day.year, day.month)[1] if self.occurrence == -1
                else (day.day - 1) // 7 + 1 == self.occurrence)


class ReviewedHours(WeekSchedule):
    place_id: str
    place_name: str
    branch_name: str
    lat: float = Field(ge=33, le=39)
    lng: float = Field(ge=124, le=132)
    address: str = Field(min_length=1)
    seasonal_hours: list[SeasonalHours] = Field(default_factory=list)
    monthly_closures: list[MonthlyClosure] = Field(default_factory=list)
    date_overrides: dict[date, str] = Field(default_factory=dict)
    notes: list[str] = Field(default_factory=list)
    source_url: str
    source_label: str = '네이버지도'
    provider: Literal['naver', 'official', 'directory'] = 'naver'
    checked_at: date

    @model_validator(mode='after')
    def validate_source(self):
        url = urlsplit(self.source_url)
        if (url.scheme != 'https' or url.hostname not in {'map.naver.com', 'pcmap.place.naver.com', 'm.place.naver.com', 'search.naver.com', 'royal.khs.go.kr', 'www.gogung.go.kr', 'www.diningcode.com', 'korean.visitseoul.net', 'baekmidang.co.kr'}
                or url.username or url.password or url.port):
            raise ValueError('Use a reviewed public source host')
        months = [month for season in self.seasonal_hours for month in season.months]
        if len(months) != len(set(months)):
            raise ValueError('Seasonal schedules must not overlap')
        if any(not value.strip() for value in self.date_overrides.values()):
            raise ValueError('A date override needs explicit hours or closure')
        if self.checked_at > datetime.now(ZoneInfo('Asia/Seoul')).date(): raise ValueError('Future observation date')
        return self


@lru_cache(maxsize=1)
def reviewed_hours():
    entries = [ReviewedHours.model_validate(row) for row in json.loads(DATA.read_text(encoding='utf-8'))]
    if len({e.place_id for e in entries}) != len(entries): raise ValueError('Duplicate branch')
    return {e.place_id: e for e in entries}


def hours_for(place, visit_date, today=None):
    today = today or datetime.now(ZoneInfo('Asia/Seoul')).date()
    visit_date = date.fromisoformat(visit_date) if isinstance(visit_date, str) else visit_date
    from . import official_place_hours, osm_place_hours
    official = official_place_hours.hours_for(place, visit_date, today)
    if official and official['stale']:
        # 공식 날짜별 게시가 만료됐으면 (갱신 전까지) 지도 등록시간이 있을 때 그쪽을 보여 준다
        fallback = osm_place_hours.hours_for(place, visit_date, today)
        if fallback and not fallback['stale']:
            fallback['notes'] = [f"공식 날짜별 시간({official['checked_at']} 확인)의 게시 기간이 지나 지도 등록시간을 보여드려요.",
                                 *fallback['notes']]
            return fallback
    if official: return official
    entry = reviewed_hours().get(place['id'])
    if (not entry or entry.place_name != place['name'] or
            distance_m(entry.lat, entry.lng, place) > 100):
        return osm_place_hours.hours_for(place, visit_date, today)
    age = (today - entry.checked_at).days
    if age < 0: return None
    week = next((season.week for season in entry.seasonal_hours if visit_date.month in season.months), entry.week)
    visit_hours = next((rule.label for rule in entry.monthly_closures if rule.applies(visit_date)),
                       week[visit_date.weekday()])
    visit_hours = entry.date_overrides.get(visit_date, visit_hours)
    notes = list(entry.notes)
    if entry.seasonal_hours:
        notes.insert(0, f'촬영월 {visit_date.month}월 기준 관람시간')
    groups = {}
    for day, hours in enumerate(week): groups.setdefault(hours, []).append(day)
    lines = []
    for hours, days in groups.items():
        label = '매일' if len(days) == 7 else '월–금' if days == [0, 1, 2, 3, 4] else '·'.join(DAYS[d] for d in days)
        lines.append(f'{label} {hours}')
    stale = age > 30
    if stale:
        # 검수 후 30일이 지난 시간표는 사실처럼 보여 주지 않는다. 지도 등록시간이 최신이면 그쪽을, 아니면 확인 날짜와 함께 '방문 전 확인'으로 표시
        fallback = osm_place_hours.hours_for(place, visit_date, today)
        if fallback and not fallback['stale']:
            fallback['notes'] = [f'검수한 영업시간({entry.checked_at.isoformat()} 확인)이 30일을 넘겨 지도 등록시간을 보여드려요.',
                                 *fallback['notes']]
            return fallback
        notes.insert(0, f'{entry.checked_at.isoformat()}에 확인한 시간표예요. 30일이 지나 바뀌었을 수 있으니 출처에서 다시 확인해 주세요.')
    basis = '특별 일정' if visit_date in entry.date_overrides else '정규'
    summary = (check_before_visit(entry.checked_at.isoformat()) if stale
               else f'{DAYS[visit_date.weekday()]} {visit_hours} ({basis})')
    return {'provider': entry.provider, 'source_label': entry.source_label, 'source_url': entry.source_url,
            'checked_at': entry.checked_at.isoformat(), 'stale': stale, 'summary': summary,
            'weekly_hours': lines, 'notes': notes, 'address': entry.address,
            'branch_name': entry.branch_name}
