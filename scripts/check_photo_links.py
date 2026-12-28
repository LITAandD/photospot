"""운영 화면에 나가는 사진 주소가 열리는지 매일 확인하고, 이틀 연속 열리지 않는 사진을 GitHub 이슈 하나로 알린다.

  python -m scripts.check_photo_links check                    # 오늘 차례를 확인하고 결과 표를 출력 (GitHub에 쓰지 않음)
  python -m scripts.check_photo_links check --list             # 요청을 보내지 않고 오늘 확인할 주소 수만 출력
  python -m scripts.check_photo_links check --all              # 돌아가며 확인하는 곳도 한 번에 전부 (수동 점검용, 오래 걸림)
  python -m scripts.check_photo_links check --from-issue --github-output   # 워크플로: 어제 기록을 읽고 결과를 다음 작업에 넘김
  REPORT='<위 JSON>' python -m scripts.check_photo_links publish --dry-run # 이슈에 할 일을 출력만 함

지키는 것
- 알리기만 한다. 자료를 고치거나 PR을 만들지 않는다.
- 사진을 내려받아 저장하지 않는다. HEAD로 묻고, 열림이 아닐 때만 첫 1바이트를 요청해 한 번 더 확인한다.
- 확인 대상은 운영 API가 내보내는 사진 목록 그대로다 (api.catalog_media.photos_for, catalog/places.sqlite3의 사본).
- 한 곳에 몰아 보내지 않는다. 같은 호스트에는 한 번에 하나씩, INTERVAL초 간격으로 보낸다.
- 사진이 ROTATE_OVER장보다 많은 곳(위키미디어)은 하루에 1/7씩 돌아가며 확인해 7일에 한 바퀴, 나머지는 매일 전부.
- 헛알림을 줄인다. 일시적 오류는 간격을 늘려 다시 묻고, 서로 다른 날 이틀 연속 실패해야 이슈를 연다.
  어제 실패한 주소는 차례와 상관없이 오늘 다시 확인한다. 어제 기록은 이슈 본문 끝의 주석에 둔다(다른 저장소 권한이 필요 없다).
  점검이 하루 이상 빠져 기록이 어제 것이 아니면 '연속'으로 치지 않고 1일부터 다시 센다(이미 알린 사진은 그대로 둔다).
- 한 호스트의 주소가 한꺼번에 거부·오류면 '사진이 깨짐'이 아니라 '점검하지 못함'으로 따로 적는다(호스트 장애이거나 점검 요청이
  막힌 것). 그것만으로는 이슈를 열지 않고, 연속 UNABLE_NOTICE_DAYS일마다 댓글로 한 번만 알린다. 404처럼 없어진 것이 분명한 사진은 그대로 센다.
- 사진 목록과 호스트는 코드에 적어 두지 않는다. 실행할 때마다 카탈로그에서 읽으므로 사진이 늘거나 새 호스트가 생기면 그대로 따라간다.
- 요청의 User-Agent에는 저장소 주소만 넣는다. 비밀 값은 쓰지 않는다.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import sys
from tempfile import TemporaryDirectory
import time
import urllib.error
import urllib.request
from urllib.parse import quote, urlsplit, urlunsplit

from scripts.security_watch import BOT, clean, code, gh_api

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / 'catalog' / 'places.sqlite3'
TITLE = '사진 주소 점검: 열리지 않는 사진 (자동 점검)'
USER_AGENT = 'PhotoSpotLinkCheck/1.0 (+https://github.com/LITAandD/photospot; daily photo link check)'
KST = timezone(timedelta(hours=9))
CYCLE_DAYS = 7          # 사진이 많은 곳을 한 바퀴 도는 날 수
ROTATE_OVER = 500       # 한 곳의 사진 주소가 이보다 많으면 하루에 1/CYCLE_DAYS씩 확인
CONFIRM_DAYS = 2        # 서로 다른 날 이만큼 연속 실패해야 알림
INTERVAL = 1.0          # 같은 호스트에 보내는 요청 사이 간격(초)
TIMEOUT = 20            # 요청 하나의 제한 시간(초)
ATTEMPTS = 3            # 일시적 오류일 때 주소 하나에 묻는 횟수
BACKOFF = (5, 15)       # 다시 묻기 전 기다리는 시간(초)
BREAKER = 8             # 한 호스트에서 거부·오류가 이만큼 이어지면 그 호스트 확인을 멈춤
UNABLE_SHARE, UNABLE_MIN = 0.8, 3   # 확인한 주소의 80% 이상(3개 이상)이 거부·오류면 그 호스트는 '점검하지 못함'
UNABLE_NOTICE_DAYS = 7  # 한 호스트를 연속으로 점검하지 못한 날이 이만큼 쌓일 때마다 댓글로 한 번 알림 (이슈는 열지 않음)
DEADLINE_MINUTES = 40   # 이 시간이 지나면 남은 주소는 '확인하지 못함'으로 두고 끝냄
MAX_ITEMS = 100         # 결과에 싣는 실패 사진 수
MAX_REPORT = 100_000    # 작업 간 전달(환경 변수 하나 128KB) 한도 안에 두기 위한 결과 JSON 크기 상한
MAX_ROWS = 40           # 이슈 본문(65,536자)에 싣는 사진 줄 수. 넘으면 render가 더 줄인다
MAX_BODY = 60000
MAX_STATE = 400         # 이슈에 남기는 기록 수
MARKER = re.compile(r'<!-- photo-link-check: (\{.*\}) -->')
SAFE_URL = re.compile(r"https://[A-Za-z0-9.-]+(?::\d+)?(?:/[A-Za-z0-9\-._~%!$&'*+,;=:@/?()]*)?")
OK, BROKEN, BLOCKED, ERROR, UNVERIFIED = 'ok', 'broken', 'blocked', 'error', 'unverified'


# --- 확인할 사진 목록 -----------------------------------------------------------------

def served_photos(catalog=CATALOG):
    """{사진 주소: {'places': [장소 이름], 'source_url': 출처 페이지}}. 운영 API와 같은 함수로 고른 사진만 담는다."""
    with TemporaryDirectory(prefix='photo-links-') as tmp:
        copy = Path(tmp) / 'places.sqlite3'
        shutil.copyfile(catalog, copy)      # 읽기 함수가 색인을 만들 수 있어 사본을 쓴다 (deploy/vercel/index.py와 같은 방식)
        before = os.environ.get('PLACE_CATALOG_DB')
        os.environ['PLACE_CATALOG_DB'] = str(copy)
        try:
            from api.catalog_media import photos_for
            from api.scoring_cache import catalog_scope, clear
            conn = sqlite3.connect(copy)
            try: names = dict(conn.execute('SELECT id, name FROM places WHERE active=1'))
            finally: conn.close()
            photos, ids = {}, list(names)
            with catalog_scope():
                for start in range(0, len(ids), 400):
                    for place_id, items in photos_for(ids[start:start + 400]).items():
                        for item in items:
                            entry = photos.setdefault(item['url'], {'places': [], 'source_url': item.get('source_url') or ''})
                            if names[place_id] not in entry['places']: entry['places'].append(names[place_id])
            clear()
            return photos
        finally:
            if before is None: os.environ.pop('PLACE_CATALOG_DB', None)
            else: os.environ['PLACE_CATALOG_DB'] = before


def request_url(url):
    """요청·링크에 쓸 주소. 브라우저처럼 경로의 한글 등을 퍼센트 인코딩한다(한글 도메인은 punycode). https가 아니거나 형식이 맞지 않으면 None."""
    try:
        parts = urlsplit(url or '')
        host = parts.netloc.encode('idna').decode('ascii')
    except ValueError: return None      # UnicodeError 포함
    if parts.scheme != 'https' or not host or parts.fragment: return None
    encoded = urlunsplit(('https', host, quote(parts.path, safe="/%!$&'()*+,;=:@~-._"),
                          quote(parts.query, safe="/%!$&'()*+,;=:@~-._?"), ''))
    return encoded if SAFE_URL.fullmatch(encoded) else None


def group_of(url):
    """요청 간격과 돌아가기를 함께 적용할 단위. 위키미디어는 호스트가 둘(upload·thumb)이어도 한 곳으로 센다."""
    host = (urlsplit(url).hostname or '').lower()
    return 'wikimedia.org' if host.endswith('.wikimedia.org') else host


def key_of(url):
    return hashlib.sha256(url.encode()).hexdigest()[:16]


def bucket(url):
    return int(hashlib.sha256(url.encode()).hexdigest()[:8], 16) % CYCLE_DAYS


def plan(urls, today, recheck=(), everything=False):
    """{곳: {'served', 'rotating', 'urls': 오늘 확인할 주소}}. 어제 실패한 주소(recheck)는 차례와 상관없이 넣는다."""
    groups = defaultdict(list)
    for url in urls: groups[group_of(url)].append(url)
    turn, recheck = today.toordinal() % CYCLE_DAYS, set(recheck)
    result = {}
    for group, members in sorted(groups.items()):
        rotating = len(members) > ROTATE_OVER and not everything
        result[group] = {'served': len(members), 'rotating': rotating,
                         'urls': sorted(u for u in members if not rotating or bucket(u) == turn or key_of(u) in recheck)}
    return result


# --- 주소 하나 확인 -------------------------------------------------------------------

class _KeepMethod(urllib.request.HTTPRedirectHandler):
    """리다이렉트 뒤에도 HEAD(또는 1바이트 GET)로 묻는다. 기본 동작은 본문 전체를 받는 GET으로 바뀐다."""
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if urlsplit(newurl).scheme != 'https': return None
        new = super().redirect_request(req, fp, code, msg, headers, newurl)
        if new is not None: new.method = req.get_method()
        return new


_OPENER = urllib.request.build_opener(_KeepMethod)


def http_probe(url, method):
    """(HTTP 상태, Content-Type, Retry-After). 본문은 읽지 않는다. GET은 Range로 첫 1바이트만 요청한다."""
    headers = {'User-Agent': USER_AGENT, 'Accept': 'image/*,*/*;q=0.5'}
    if method == 'GET': headers['Range'] = 'bytes=0-0'
    request = urllib.request.Request(url, method=method, headers=headers)
    try:
        with _OPENER.open(request, timeout=TIMEOUT) as response:
            if method == 'GET': response.read(1)
            return response.status, response.headers.get('Content-Type', ''), ''
    except urllib.error.HTTPError as error:
        with error:
            headers = error.headers or {}
            return error.code, headers.get('Content-Type', ''), headers.get('Retry-After', '')


def classify(status, content_type):
    if 200 <= status < 300:
        kind = content_type.split(';')[0].strip().lower()
        if kind and not kind.startswith('image/') and kind not in {'application/octet-stream', 'binary/octet-stream'}:
            return BROKEN, f'사진이 아닌 응답 ({clean(kind, 40)})'
        return OK, ''
    if status in (404, 410): return BROKEN, f'HTTP {status} 없음'
    if status in (401, 403): return BLOCKED, f'HTTP {status} 거부'
    if status == 429: return BLOCKED, 'HTTP 429 요청 제한'
    return ERROR, f'HTTP {status}'


NO_HEAD = (400, 405, 501)   # HEAD를 받지 않는 곳의 응답 (2026-12-27 측정: tong.visitkorea.or.kr 405, www.visitbusan.net 400)


def check_url(url, probe=http_probe, pause=time.sleep, attempts=ATTEMPTS, no_head=None):
    """(결과, 이유). HEAD로 묻고 열림이 아니면 1바이트 GET으로 확인한다. 시간 초과·연결 실패·5xx·408·429만 간격을 늘려 다시 묻는다.

    no_head(집합)를 주면 HEAD를 받지 않는 호스트를 기억해, 그 호스트의 다음 주소부터는 GET 한 번만 보낸다.
    """
    target = request_url(url)
    if not target: return BROKEN, 'https 주소가 아니거나 형식이 맞지 않음'
    host, outcome = urlsplit(target).hostname, (ERROR, '확인하지 못함')
    for attempt in range(attempts):
        retry_after, head, transient = '', None, False
        for method in ('GET',) if no_head is not None and host in no_head else ('HEAD', 'GET'):
            try:
                status, content_type, retry_after = probe(target, method)
            except (OSError, http.client.HTTPException, ValueError) as error:    # 시간 초과·연결 실패·TLS 오류
                outcome, transient = (ERROR, f'연결 실패 ({clean(type(error).__name__, 40)})'), True
                break
            outcome = classify(status, content_type)
            if outcome[0] == OK:
                if method == 'GET' and head in NO_HEAD and no_head is not None: no_head.add(host)
                return outcome
            if status in (408, 429) or status >= 500 and status != 501:     # 요청 제한·서버 오류에는 GET을 겹쳐 보내지 않고 기다렸다가 다시 묻는다
                transient = True
                break
            head = status
        if not transient or attempt == attempts - 1: break
        wait = BACKOFF[min(attempt, len(BACKOFF) - 1)]
        if retry_after.isdigit(): wait = max(wait, min(int(retry_after), 60))
        pause(wait)
    return outcome


def check_group(urls, check=check_url, interval=INTERVAL, clock=time.monotonic, pause=time.sleep, deadline=None):
    """한 곳의 주소를 차례로 확인한다. ({주소: (결과, 이유)}, 중단 사유 또는 '')."""
    results, streak, last, no_head = {}, 0, None, set()
    for url in urls:
        if deadline is not None and clock() > deadline: return results, '시간 안에 끝내지 못함'
        if last is not None and (wait := interval - (clock() - last)) > 0: pause(wait)
        results[url] = check(url, no_head=no_head)
        last = clock()
        streak = streak + 1 if results[url][0] in (BLOCKED, ERROR) else 0
        if streak >= BREAKER: return results, f'거부·오류가 {BREAKER}번 이어져 멈춤'
    return results, ''


# --- 어제 기록과 합쳐 판정 -----------------------------------------------------------

def read_state(body):
    """이슈 본문 끝의 기록. 형식이 맞는 값만 받는다: {'date', 'urls': {키: [처음 실패한 날, 연속 일수]}, 'hosts': {...}}"""
    match = MARKER.search(body or '')
    try: raw = json.loads(match[1]) if match else {}
    except ValueError: raw = {}
    def entries(value, key_pattern):
        return {k: [v[0], v[1]] for k, v in list(value.items())[:MAX_STATE]
                if re.fullmatch(key_pattern, k) and isinstance(v, list) and len(v) == 2
                and isinstance(v[0], str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', v[0]) and isinstance(v[1], int) and 0 < v[1] < 10000
                } if isinstance(value, dict) else {}
    stamp = raw.get('date') if isinstance(raw, dict) else None
    return {'date': stamp if isinstance(stamp, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', stamp) else '',
            'urls': entries(raw.get('urls') if isinstance(raw, dict) else None, r'[0-9a-f]{16}'),
            'hosts': entries(raw.get('hosts') if isinstance(raw, dict) else None, r'[a-z0-9.-]{1,100}')}


def continuing(previous, today):
    """이어서 셀 수 있는 기록. 오늘·어제 기록이면 그대로다. 점검이 하루 이상 빠져 더 오래된 기록이면 그 뒤의 실패는 '연속'이 아니므로,
    아직 알리지 않은 실패(CONFIRM_DAYS일 미만)와 점검하지 못한 날 수는 버리고 1일부터 다시 센다.
    이미 알린 사진은 다시 열리는 것을 본 적이 없으니 그대로 둔다. 그래야 열려 있던 이슈가 닫혔다가 다음 날 다시 열리지 않는다."""
    if previous['date'] in (today.isoformat(), (today - timedelta(days=1)).isoformat()): return previous
    return {'date': previous['date'], 'urls': {k: v for k, v in previous['urls'].items() if v[1] >= CONFIRM_DAYS}, 'hosts': {}}


def _next(previous, key, table, today):
    since, days = previous[table].get(key, [today, 0])
    return [since, days + (0 if days and previous['date'] == today else 1)]    # 같은 날 다시 돌려도 하루로 센다


def build_report(photos, checked, today, previous=None, seconds=0):
    """checked: {곳: {'served', 'rotating', 'urls', 'results': {주소: (결과, 이유)}, 'stopped': 사유}}"""
    previous = continuing(previous or {'date': '', 'urls': {}, 'hosts': {}}, today)
    today = today.isoformat()
    state = {'date': today, 'urls': {}, 'hosts': {}}
    groups, failed, unable, served_keys = [], [], [], {key_of(u) for u in photos}
    for group, info in checked.items():
        results = info['results']
        refused = [u for u, r in results.items() if r[0] in (BLOCKED, ERROR)]
        # 거의 전부가 거부·오류면 사진이 아니라 호스트(또는 점검 요청)의 문제다. 없어진 것이 분명한 사진(404 등)만 실패로 센다.
        blind = info['stopped'].startswith('거부') or (len(results) >= UNABLE_MIN and len(refused) >= UNABLE_SHARE * len(results))
        bad = {u: r for u, r in results.items() if r[0] == BROKEN or (r[0] != OK and not blind)}
        if blind:
            state['hosts'][group] = _next(previous, group, 'hosts', today)
            reasons = [results[u][1] for u in refused]
            unable.append({'group': group, 'reason': max(reasons, key=reasons.count), 'planned': len(info['urls']),
                           'since': state['hosts'][group][0], 'days': state['hosts'][group][1]})
        for url, (kind, reason) in bad.items():
            key = key_of(url)
            state['urls'][key] = _next(previous, key, 'urls', today)
            failed.append({'key': key, 'url': url, 'group': group, 'kind': kind, 'reason': reason, 'places': photos[url]['places'][:3],
                           'source_url': photos[url]['source_url'], 'since': state['urls'][key][0], 'days': state['urls'][key][1]})
        # 어제 실패했지만 오늘 확인하지 못한 주소(점검하지 못한 호스트·시간 초과)는 기록과 목록에 그대로 둔다.
        # 다시 열린 것으로 보지 않으므로, 호스트가 하루 막혔다고 열려 있던 이슈가 닫혔다가 다시 열리지 않는다.
        unverified = set(info['urls']) - set(results) | (set(refused) if blind else set())
        for url in unverified:
            if (key := key_of(url)) in previous['urls'] and key not in state['urls']:
                state['urls'][key] = previous['urls'][key]
                failed.append({'key': key, 'url': url, 'group': group, 'kind': UNVERIFIED, 'reason': '오늘은 확인하지 못함',
                               'places': photos[url]['places'][:3], 'source_url': photos[url]['source_url'],
                               'since': state['urls'][key][0], 'days': state['urls'][key][1]})
        groups.append({'group': group, 'served': info['served'], 'rotating': info['rotating'], 'planned': len(info['urls']),
                       'checked': len(results), 'ok': sum(r[0] == OK for r in results.values()), 'failed': len(bad),
                       'unable': bool(blind), 'stopped': info['stopped']})
    # 어제 실패한 주소는 차례와 상관없이 오늘 다시 확인했으므로, 여기까지 와서 기록에 없으면 다시 열린 것이다.
    kept = sorted((k for k in state['urls'] if k in served_keys), key=lambda k: (-state['urls'][k][1], state['urls'][k][0], k))
    state['urls'] = {k: state['urls'][k] for k in kept[:MAX_STATE]}     # 넘치면 오래 실패한 것부터 남긴다
    failed.sort(key=lambda f: (-f['days'], f['group'], f['places'][:1], f['url']))
    return {'date': today, 'groups': groups, 'failed': failed[:MAX_ITEMS], 'omitted': max(0, len(failed) - MAX_ITEMS),
            'counts': {'confirmed': sum(f['days'] >= CONFIRM_DAYS for f in failed), 'pending': sum(f['days'] < CONFIRM_DAYS for f in failed)},
            'unable': unable, 'state': state, 'seconds': round(seconds)}


def fit(report, limit=MAX_REPORT):
    """작업 간 전달 한도를 넘지 않게 실패 목록의 뒤(최근에 실패한 것)부터 줄인다. 장수(counts)와 기록(state)은 그대로다."""
    while report['failed'] and len(json.dumps(report)) > limit:
        cut = max(1, len(report['failed']) // 10)
        report['failed'], report['omitted'] = report['failed'][:-cut], report['omitted'] + cut
    return report


def run_check(photos, today, previous=None, everything=False, interval=INTERVAL, check=check_url):
    previous = previous or {'date': '', 'urls': {}, 'hosts': {}}
    todo = plan(photos, today, previous['urls'], everything)
    started = time.monotonic()
    deadline = started + DEADLINE_MINUTES * 60 if not everything else None
    with ThreadPoolExecutor(max_workers=max(1, len(todo))) as pool:     # 곳마다 한 줄씩: 같은 호스트에는 한 번에 하나만 보낸다
        futures = {group: pool.submit(check_group, info['urls'], check, interval, deadline=deadline) for group, info in todo.items()}
        for group, future in futures.items():
            todo[group]['results'], todo[group]['stopped'] = future.result()
    return fit(build_report(photos, todo, today, previous, time.monotonic() - started))


# --- 이슈 글 --------------------------------------------------------------------------

def confirmed(report):
    return [f for f in report['failed'] if f['days'] >= CONFIRM_DAYS]


def needs_open(report):
    """이슈를 열 일은 이틀 이상 열리지 않는 사진뿐이다. 점검하지 못한 호스트만으로는 열지 않는다."""
    return bool(report['counts']['confirmed'])


def has_record(state):
    return bool(state['urls'] or state['hosts'])


def link(label, url):
    """표 안에 넣을 링크. 허용 글자로만 된 https 주소가 아니면 코드 표기로 보여 준다."""
    target = request_url(url)
    if not target: return code(url) if url else '-'
    return f'[{label}]({target.replace("(", "%28").replace(")", "%29")})'


def group_table(report):
    lines = ['| 사진이 있는 곳 | 운영 사진 주소 | 오늘 확인 | 열림 | 실패 | 비고 |', '|---|---|---|---|---|---|']
    for g in report['groups']:
        note = ' · '.join(filter(None, [f'하루 1/{CYCLE_DAYS}씩' if g['rotating'] else '매일 전부',
                                        '점검하지 못함' if g['unable'] else '', clean(g['stopped'], 60)]))
        lines.append(f"| {code(g['group'])} | {g['served']} | {g['checked']} | {g['ok']} | {g['failed']} | {note} |")
    return lines


def photo_rows(items):
    lines = ['| 장소 | 사진 | 이유 | 처음 실패한 날 | 연속 |', '|---|---|---|---|---|']
    for f in items:
        # 장소 이름과 이유(응답 종류 포함)는 바깥에서 온 글이라 코드 표기로 쓴다: @이름 알림이 가지 않고 자동 링크도 되지 않는다
        places = ', '.join(code(clean(p, 40)) for p in f['places']) or '-'
        lines.append(f"| {places} | {link('사진 주소', f['url'])} · {link('출처', f['source_url'])} | {code(clean(f['reason'], 60))} | {f['since']} | {f['days']}일 |")
    return lines


def unable_lines(report):
    if not report['unable']: return []
    lines = ['', '### 점검하지 못한 곳 (사진이 깨졌다는 뜻이 아님)', '',
             '이 호스트는 사진 주소가 한꺼번에 거부되거나 오류가 나서 확인하지 못했습니다. 호스트 장애이거나 자동 점검의 요청이 막힌 것일 수 있습니다. '
             '이것만으로는 이슈를 열지 않고, 다음 날 다시 확인합니다.', '', '| 호스트 | 오늘 확인하려던 주소 | 이유 | 처음 못 한 날 | 연속 |', '|---|---|---|---|---|']
    return lines + [f"| {code(u['group'])} | {u['planned']} | {code(clean(u['reason'], 60))} | {u['since']} | {u['days']}일 |" for u in report['unable']]


def render(report, run_url='', rows=MAX_ROWS):
    sure, waiting = confirmed(report), [f for f in report['failed'] if f['days'] < CONFIRM_DAYS]
    counts = report['counts']
    if needs_open(report):
        lines = [f'매일 자동 점검(`photo-link-check`)에서 {CONFIRM_DAYS}일 이상 연속으로 열리지 않는 사진을 찾았습니다.', '',
                 f'기준일 {report["date"]} (KST)', '',
                 '**무슨 뜻인가요:** 아래 사진은 앱에서 빈 칸으로 보일 수 있습니다. 이 점검은 알리기만 하고 사진 자료를 고치지 않습니다.', '',
                 '**할 일:** 총괄팀장에게 처리를 요청합니다 (예: "이 이슈의 열리지 않는 사진을 처리해 줘"). 사진을 빼거나 바꾸는 일은 사진 담당이 PR로 합니다.', '']
    else:
        note = (f'오늘 처음 열리지 않은 주소가 있어 내일 다시 확인합니다. 서로 다른 날 {CONFIRM_DAYS}일 연속 실패하면 이 이슈가 열립니다.' if waiting else
                '점검하지 못한 곳이 있어 기록해 둡니다. 사진이 깨졌다는 뜻은 아니며, 다음 날 다시 확인합니다.' if report['unable'] else
                f'{CONFIRM_DAYS}일 이상 연속으로 열리지 않는 사진이 없습니다.')
        lines = ['매일 자동 점검(`photo-link-check`)의 기록입니다. **지금은 할 일이 없습니다.**', '', f'기준일 {report["date"]} (KST)', '', note, '']
    lines += group_table(report)
    if sure:
        lines += ['', f'### 열리지 않는 사진 {counts["confirmed"]}장 ({CONFIRM_DAYS}일 이상 연속)', ''] + photo_rows(sure[:rows])
        if counts['confirmed'] > min(rows, len(sure)):
            lines += ['', f'이 밖에 {counts["confirmed"] - min(rows, len(sure))}장이 더 있습니다. 실행 기록의 요약에서 볼 수 있습니다.']
    if waiting:
        lines += ['', f'### 확인 중 (아직 알림 아님) {counts["pending"]}장', '', '오늘 처음 실패했습니다. 내일도 실패하면 위 목록으로 올라갑니다.', '']
        lines += photo_rows(waiting[:rows // 2])
    lines += unable_lines(report)
    lines += ['', '절차: `deploy/OPERATIONS.md`의 "매일 사진 주소 점검". 모두 다시 열리면 이 이슈는 자동으로 닫힙니다.', '']
    if run_url: lines += [f'_마지막 점검: {run_url}_', '']
    lines.append(f'<!-- photo-link-check: {json.dumps(report["state"], separators=(",", ":"))} -->')
    body = '\n'.join(lines) + '\n'
    return render(report, run_url, rows // 2) if len(body) > MAX_BODY and rows else body


def summary(report):
    """실행 요약·로컬 출력용."""
    counts = report['counts']
    lines = [f'## 사진 주소 점검 {report["date"]} (KST)', '', f'걸린 시간 {report["seconds"] // 60}분 {report["seconds"] % 60}초', ''] + group_table(report)
    lines += ['', f'{CONFIRM_DAYS}일 이상 연속 실패 {counts["confirmed"]}장 · 오늘 처음 실패 {counts["pending"]}장 · '
                  f'점검하지 못한 곳 {len(report["unable"])}곳']
    if report['failed']: lines += [''] + photo_rows(report['failed'])
    if report['omitted']: lines += ['', f'이 밖에 {report["omitted"]}장이 더 있습니다.']
    return '\n'.join(lines + unable_lines(report))


# --- GitHub 이슈 ----------------------------------------------------------------------

def find_issue(api, repo):
    """자동 점검이 만든 같은 제목의 이슈 하나(열림·닫힘 모두). 공개 저장소라 남이 만든 같은 제목의 이슈는 건드리지 않는다."""
    for page in range(1, 21):
        batch = api('GET', f'repos/{repo}/issues?state=all&sort=updated&direction=desc&per_page=100&page={page}')
        for issue in batch:
            if issue['title'] == TITLE and issue['user']['login'] == BOT and 'pull_request' not in issue: return issue
        if len(batch) < 100: break
    return None


def publish(report, repo, api=gh_api, run_url='', dry_run=False):
    """이슈를 만들거나 다시 열거나 본문을 고치거나 닫는다. 알림이 가는 일(열기·댓글)은 확정된 실패가 생기거나 없어질 때,
    그리고 한 호스트를 연속으로 점검하지 못한 날이 UNABLE_NOTICE_DAYS일 찰 때마다 한 번뿐이다. 그 밖에는 본문만 조용히 고친다."""
    def write(method, path, payload):
        if dry_run: print(f'[dry-run] {method} {path}\n{payload.get("body", payload)}')
        else: return api(method, path, payload)

    issue = find_issue(api, repo)
    body, alert, record = render(report, run_url), needs_open(report), has_record(report['state'])
    if not issue:
        if not record: return '실패한 주소 없음, 이슈 없음'
        created = write('POST', f'repos/{repo}/issues', {'title': TITLE, 'body': body})
        if alert or not created: return f'이슈 #{created["number"]} 만듦' if created else '이슈를 만들 예정'
        # 첫날 실패·점검하지 못한 곳은 알림이 아니라 내일 대조할 기록이다. 기록할 곳이 이슈뿐이라 만들고 바로 닫아 둔다(이후에는 본문만 조용히 고친다).
        write('PATCH', f'repos/{repo}/issues/{created["number"]}', {'state': 'closed', 'state_reason': 'not_planned'})
        return f'이슈 #{created["number"]}에 기록하고 닫아 둠'
    path, is_open = f'repos/{repo}/issues/{issue["number"]}', issue.get('state') == 'open'
    before = read_state(issue.get('body'))
    if not is_open and not alert and not record and not has_record(before): return '실패한 주소 없음, 닫힌 이슈 그대로'
    blind = [u for u in report['unable']    # 7일째, 14일째… 처럼 한 주가 찰 때만. 어제까지 센 주 수보다 늘었는지로 판단한다
             if u['days'] // UNABLE_NOTICE_DAYS > before['hosts'].get(u['group'], ['', 0])[1] // UNABLE_NOTICE_DAYS]
    if alert:
        known = {k for k, v in before['urls'].items() if v[1] >= CONFIRM_DAYS}
        new = [f for f in confirmed(report) if f['key'] not in known]
        write('PATCH', path, {'body': body} if is_open else {'body': body, 'state': 'open'})
        if is_open and new:     # 본문 수정은 알림이 가지 않으므로, 전에 없던 사진이 생긴 날에만 한 번 알린다
            write('POST', f'{path}/comments', {'body': f'{report["date"]} 점검에서 열리지 않는 사진이 {len(new)}장 더 확인됐습니다. 자세한 내용은 위 본문에 있습니다.'})
        done = f'이슈 #{issue["number"]} ' + ('갱신' if is_open else '다시 엶')
    elif is_open:
        write('PATCH', path, {'body': body, 'state': 'closed', 'state_reason': 'completed'})
        write('POST', f'{path}/comments', {'body': f'{report["date"]} 점검에서 {CONFIRM_DAYS}일 이상 연속으로 열리지 않는 사진이 없어 닫습니다. {run_url}'.strip()})
        done = f'이슈 #{issue["number"]} 닫음'
    else:
        write('PATCH', path, {'body': body})
        done = f'닫힌 이슈 #{issue["number"]}의 기록만 고침'
    if blind:   # 이슈를 열지는 않는다. 오래 점검하지 못한 호스트가 있다는 것만 한 주에 한 번 알린다
        hosts = ', '.join(f"{code(u['group'])} {u['days']}일째" for u in blind)
        write('POST', f'{path}/comments', {'body': f'사진 주소를 점검하지 못하고 있는 곳이 있습니다: {hosts}. 사진이 깨졌다는 뜻은 아닙니다. '
                                                   f'브라우저에서 그 사진들이 보이는지 한 번 확인해 주세요. 이 알림은 {UNABLE_NOTICE_DAYS}일에 한 번만 올립니다.'})
        done += f', 점검하지 못한 호스트 {len(blind)}곳 알림'
    return done


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    check = sub.add_parser('check')
    check.add_argument('--today', type=date.fromisoformat, help='기준일 (기본: 오늘 KST)')
    check.add_argument('--catalog', type=Path, default=CATALOG)
    check.add_argument('--all', action='store_true', help='돌아가며 확인하는 곳도 전부 확인 (시간 제한 없음)')
    check.add_argument('--list', action='store_true', help='요청을 보내지 않고 오늘 확인할 주소 수만 출력')
    check.add_argument('--interval', type=float, default=INTERVAL, help='같은 호스트에 보내는 요청 사이 간격(초)')
    check.add_argument('--from-issue', action='store_true', help='어제 기록을 GitHub 이슈에서 읽음 (GITHUB_REPOSITORY, GH_TOKEN 필요)')
    check.add_argument('--json', type=Path, help='결과 JSON을 이 파일에도 저장')
    check.add_argument('--github-output', action='store_true')
    sub.add_parser('publish').add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    if args.command == 'publish':
        try: report = json.loads(os.environ.get('REPORT', ''))
        except ValueError:
            print('점검 결과를 받지 못해 이슈를 건드리지 않았습니다. 점검 작업의 실행 기록을 확인하세요.', file=sys.stderr)
            return 1
        print(publish(report, os.environ['GITHUB_REPOSITORY'], run_url=os.environ.get('RUN_URL', ''), dry_run=args.dry_run))
        return 0
    today = args.today or datetime.now(KST).date()
    previous = None
    if args.from_issue:
        issue = find_issue(gh_api, os.environ['GITHUB_REPOSITORY'])
        previous = read_state(issue.get('body')) if issue else None
    photos = served_photos(args.catalog)
    if args.list:
        for group, info in plan(photos, today, (previous or {}).get('urls', ()), args.all).items():
            print(f"{group}: 운영 사진 주소 {info['served']}, 오늘 확인 {len(info['urls'])}" + (f' (하루 1/{CYCLE_DAYS}씩)' if info['rotating'] else ''))
        return 0
    report = run_check(photos, today, previous, args.all, args.interval)
    print(summary(report))
    if args.json: args.json.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding='utf-8')
    if args.github_output:
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write(f'report={json.dumps(report)}\n')     # json.dumps는 줄바꿈을 이스케이프하므로 항상 한 줄
    return 0


if __name__ == '__main__':
    sys.exit(main())
