"""Date-specific hours published by official branches; never extrapolate a week.

Refresh is an explicit, serial command. Application requests only read the
checked manifest. A 403/429 stops the import; no retries or alternate endpoints.
"""
import argparse
from datetime import date, datetime, timedelta
from functools import lru_cache
import json
from pathlib import Path
import re
from urllib.error import HTTPError
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, model_validator

from . import place_catalog as catalog, official_cafe_photos as official
from .hours_copy import SEE_OFFICIAL_FOR_VISIT_DATE, check_before_visit

DATA = Path(__file__).with_name('data') / 'official_place_hours.json'
DAYS = ['월', '화', '수', '목', '금', '토', '일']
# Catalog place ID → official store ID. Daily reviews update only these schedules.
DAILY_STORES = {
    '4d5e3cfe-6207-5436-b374-ad875122406f': '4091',  # 더북한산
    '0c2fc87c-7956-51b8-a95b-3c9c6030409f': '9990',  # 파미에파크R
    'cf6a3977-440f-5e2b-94f2-74ee49f48c16': '3956',  # 서울웨이브아트센터
}


class DatedHours(BaseModel):
    model_config = ConfigDict(extra='forbid')
    place_id: str
    store_id: str = Field(pattern=r'^\d+$')
    branch: str
    lat: float = Field(ge=33, le=39)
    lng: float = Field(ge=124, le=132)
    address: str
    checked_at: date
    date_hours: dict[date, str] = Field(min_length=1, max_length=7)

    @model_validator(mode='after')
    def valid_dates(self):
        if self.checked_at > datetime.now(ZoneInfo('Asia/Seoul')).date():
            raise ValueError('Future observation date')
        for day, hours in self.date_hours.items():
            if not self.checked_at <= day <= self.checked_at + timedelta(days=6) or not hours.strip():
                raise ValueError('Hours must belong to the observed seven-day window')
        return self


@lru_cache(maxsize=1)
def entries():
    if not DATA.exists(): return {}
    rows = [DatedHours.model_validate(row) for row in json.loads(DATA.read_text(encoding='utf-8'))]
    if len({r.place_id for r in rows}) != len(rows): raise ValueError('Duplicate official branch')
    return {r.place_id: r for r in rows}


def expires_on(entry):
    """게시된 마지막 날짜. 이날이 지나면 날짜별 시간을 쓰지 않는다 (scripts.check_data_freshness)."""
    return max(entry.date_hours)


def hours_for(place, visit_date, today):
    entry = entries().get(place['id'])
    if not entry or not official.valid_branch(place, entry.model_dump()) or entry.checked_at > today:
        return None
    first, last = min(entry.date_hours), expires_on(entry)
    stale = today > last
    selected = entry.date_hours.get(visit_date)
    summary = (f'{DAYS[visit_date.weekday()]} {selected} (공식 날짜별)' if selected and not stale
               else check_before_visit(entry.checked_at.isoformat()) if stale else SEE_OFFICIAL_FOR_VISIT_DATE)
    return {'provider': 'official', 'schedule_kind': 'dated', 'source_label': '스타벅스 공식 매장 안내',
            'source_url': official.SITE + '/store/store_map.do?in_biz_cd=' + entry.store_id,
            'checked_at': entry.checked_at.isoformat(), 'stale': stale, 'summary': summary,
            'weekly_hours': [f'{day:%Y-%m-%d} ({DAYS[day.weekday()]}) {hours}' for day, hours in sorted(entry.date_hours.items())],
            'notes': [f'공식 게시 일정: {first:%Y-%m-%d} ~ {last:%Y-%m-%d}',
                      '게시된 날짜에만 적용해요. 다른 날짜의 운영시간은 공식 안내에서 확인해 주세요.'],
            'address': entry.address, 'branch_name': entry.branch}


def parse_schedule(rows, observed):
    if not isinstance(rows, list) or not 1 <= len(rows) <= 7:
        raise ValueError('Missing or oversized official schedule')
    schedule = {}
    for offset, row in enumerate(rows):
        day = observed + timedelta(days=offset)
        # The source gives day-of-month and Sunday=1 weekday, not year/month.
        # Only a sequence anchored to the observation date is unambiguous.
        if int(row['store_time_day']) != day.day or int(row['store_time_week']) != (day.weekday()+1) % 7 + 1:
            raise ValueError('Source schedule date differs from observation date')
        flag = str(row.get('store_time_hlytag', ''))
        raw = str(row.get('store_opentime') or '').replace(' ', '')
        if flag == '4':
            schedule[day] = '휴점'
            continue
        match = re.fullmatch(r'(\d{2})([0-5]\d)-(\d{2})([0-5]\d)', raw)
        if not match: raise ValueError('Unpublished or malformed hours')
        sh, sm, eh, em = match.groups()
        if int(sh) > 23 or int(eh) > 24 or (eh == '24' and em != '00'):
            raise ValueError('Invalid clock time')
        suffix = ' (다음 날 종료)' if int(eh+em) < int(sh+sm) else ''
        schedule[day] = f'{sh}:{sm}–{eh}:{em}{suffix}'
    return schedule


def discover_branches(records, places, photo_cache, allow_retire):
    by_id = {row['id']: row for row in places}
    retired = sorted(set(records) - set(by_id))
    # A missing/local partial database is not evidence that branches closed.
    # Guard before network access or changing the manifest, including --limit runs.
    if not places:
        raise ValueError('Active cafe catalog is empty; existing hours were not changed')
    if retired and len(retired) / len(records) > 0.25 and not allow_retire:
        raise ValueError('More than 25% of hours would be retired; verify the catalog before using --allow-retire')
    # The shipped manifest also identifies branches, so refresh works on a
    # deployment that has no local photo-research cache.
    stores = {row.store_id: {'s_biz_code': row.store_id, 's_name': row.branch.removeprefix('스타벅스 '),
                             'lat': row.lat, 'lot': row.lng, 'doro_address': row.address}
              for row in records.values()}
    for path in photo_cache.glob('*.json'):
        response = json.loads(path.read_text(encoding='utf-8'))
        for store in response.get('list', []) + response.get('view', []):
            if store.get('s_biz_code') and store.get('lat') and store.get('lot'):
                stores[str(store['s_biz_code'])] = store
    # Curated-out branches must not keep failing the freshness gate forever.
    records = {pid: row for pid, row in records.items() if pid in by_id}
    matched = list(official.match_branches(places, list(stores.values())).items())
    candidate_ids = {pid for pid, _ in matched} | set(records)
    return records, matched, candidate_ids, retired


def run(limit=None, *, allow_retire=False, daily=False):
    if limit is not None and limit < 1:
        raise ValueError('limit must be positive')
    records = dict(entries())
    with catalog.connect() as con:
        places = [dict(row) for row in con.execute("SELECT * FROM places WHERE active=1 AND category='cafe'")]
    by_id = {row['id']: row for row in places}
    observed = datetime.now(ZoneInfo('Asia/Seoul')).date()
    client = official.Client()
    photo_cache = client.cache
    client.cache = catalog.ROOT / 'storage/official-hours-metadata' / observed.isoformat()
    client.cache.mkdir(parents=True, exist_ok=True)
    if daily:
        matched = [(pid, {'s_biz_code': sid}) for pid, sid in DAILY_STORES.items()]
        candidate_ids, retired = set(DAILY_STORES), []
    else:
        records, matched, candidate_ids, retired = discover_branches(records, places, photo_cache, allow_retire)
    if limit is not None: matched = matched[:limit]
    failures, stopped = [], None
    success = 0
    for pid, brief in matched:
        try:
            if daily and (pid not in by_id or pid not in records or records[pid].store_id != brief['s_biz_code']
                          or not official.valid_branch(by_id[pid], records[pid].model_dump())):
                raise ValueError('Scheduled branch does not match active catalog and saved hours')
            views = client.post('getStoreView', {'in_biz_cd': str(brief['s_biz_code'])}).get('view', [])
            if (len(views) != 1 or str(views[0].get('s_biz_code')) != str(brief['s_biz_code'])
                    or not official.valid_branch(by_id[pid], official.entry_for(views[0]))):
                raise ValueError('Official branch identity no longer matches the catalog')
            brief = views[0]
            raw = client.post('getStoreTime', {'in_biz_cd': str(brief['s_biz_code']), 'in_store_type': 'C'})
            schedule = parse_schedule(raw.get('list'), observed)
            row = DatedHours(place_id=pid, **official.entry_for(brief), checked_at=observed, date_hours=schedule)
            if daily:
                if records[pid].date_hours != schedule:
                    records[pid] = records[pid].model_copy(update={'checked_at': observed, 'date_hours': schedule})
            else:
                records[pid] = row
            success += 1
        except HTTPError as error:
            failures.append({'place_id': pid, 'error': f'HTTP {error.code}'})
            if error.code in {403, 429}:
                stopped = f'Provider returned HTTP {error.code}; import stopped without retries'
                break
        except (OSError, ValueError, KeyError, TypeError) as error:
            failures.append({'place_id': pid, 'error': str(error)[:200]})
        if (success + len(failures)) % 25 == 0:
            print(f'Official hours: {success} branches, {len(failures)} unavailable / {len(matched)}', flush=True)
    # Replace atomically only after validation; failures preserve prior records.
    if not daily or records != entries():
        pending = DATA.with_suffix('.tmp')
        pending.write_text(json.dumps([r.model_dump(mode='json') for r in records.values()], ensure_ascii=False, indent=2), encoding='utf-8')
        pending.replace(DATA)
        entries.cache_clear()
    attempted = success + len(failures)
    report = {'checked_at': observed.isoformat(), 'candidates': len(candidate_ids), 'attempted': attempted,
              'unattempted': len(candidate_ids) - attempted, 'updated': success,
              'recorded': len(records), 'retired': retired, 'failures': failures, 'stopped': stopped}
    report['status'] = 'partial' if success and success < len(candidate_ids) else 'complete' if success else 'failed'
    out = catalog.ROOT / 'artifacts/official-hours-import.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int)
    parser.add_argument('--daily', action='store_true', help='Refresh only the three scheduled branches, preserving all other records')
    parser.add_argument('--allow-retire', action='store_true', help='Allow >25%% retirement after manually verifying catalog completeness')
    args = parser.parse_args()
    report = run(args.limit, allow_retire=args.allow_retire, daily=args.daily)
    print(json.dumps(report, ensure_ascii=True))
    # Publish verified successes while retaining failed branches' original dates.
    raise SystemExit(1 if report['status'] == 'failed' else 0)
