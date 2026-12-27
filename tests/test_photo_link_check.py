"""매일 사진 주소 점검: 고정 입력으로 차례 정하기, 주소 확인, 이틀 연속 판정, 이슈 글, 이슈 생성·갱신·닫기를 확인한다. 네트워크·GitHub를 쓰지 않는다."""
from datetime import date, timedelta
import hashlib
import json
from pathlib import Path
import re
import urllib.error
import urllib.request

import pytest
import yaml

from scripts import check_photo_links as links

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 27)
REPO = 'owner/repo'
FINE = (links.OK, '')
GONE = (links.BROKEN, 'HTTP 404 없음')
DENIED = (links.BLOCKED, 'HTTP 403 거부')
DOWN = (links.ERROR, 'HTTP 503')
WIKI, KOREA, BUSAN = 'upload.wikimedia.org', 'tong.visitkorea.or.kr', 'www.visitbusan.net'


def addresses(host, count):
    return [f'https://{host}/photo/{n:04d}.jpg' for n in range(count)]


def photo_set(counts):
    """{호스트: 장수} → served_photos와 같은 모양."""
    return {url: {'places': [f'{host} 장소 {n}'], 'source_url': f'https://{host}/page/{n}'}
            for host, count in counts.items() for n, url in enumerate(addresses(host, count))}


def run(photos, today=TODAY, bad=None, previous=None):
    """실제 run_check를 가짜 확인 함수로 돌린다. bad: {주소: (결과, 이유)} 또는 주소를 받아 결과를 돌려주는 함수."""
    lookup = bad if callable(bad) else lambda url: (bad or {}).get(url, FINE)
    return links.run_check(photos, today, previous, interval=0, check=lambda url, no_head=None: lookup(url))


def carry(report):
    """다음 날이 읽는 어제 기록: 이슈 본문에 썼다가 다시 읽은 값."""
    state = links.read_state(links.render(report))
    assert state == report['state']
    return state


def days(start, count, photos, bad):
    """count일 동안 매일 돌린 결과 목록. 어제 기록을 다음 날로 넘긴다."""
    reports, previous = [], None
    for offset in range(count):
        reports.append(run(photos, start + timedelta(days=offset), bad, previous))
        previous = carry(reports[-1])
    return reports


def scripted(*steps):
    """차례대로 응답하는 가짜 요청 함수. 응답은 (상태, 종류) · (상태, 종류, Retry-After) · 예외."""
    steps, calls = list(steps), []

    def probe(url, method):
        calls.append((method, url))
        step = steps.pop(0)
        if isinstance(step, Exception): raise step
        return (*step, '')[:3]
    probe.calls = calls
    return probe


# --- 무엇을 언제 확인하나 --------------------------------------------------------------

def test_large_hosts_rotate_through_every_photo_in_a_week_and_small_hosts_are_checked_daily():
    photos = photo_set({WIKI: 400, 'thumb.wikimedia.org': 300, KOREA: 39, 'new-cdn.example.kr': 12})
    week = [links.plan(photos, TODAY + timedelta(days=d)) for d in range(links.CYCLE_DAYS)]
    wiki = [set(day['wikimedia.org']['urls']) for day in week]
    assert set().union(*wiki) == {u for u in photos if 'wikimedia.org' in u}
    assert sum(map(len, wiki)) == 700 and all(50 < len(day) < 150 for day in wiki)     # 한 주에 한 번씩, 하루에 약 1/7
    assert links.plan(photos, TODAY + timedelta(days=7))['wikimedia.org']['urls'] == sorted(wiki[0])
    for day in week:
        assert day['wikimedia.org'] | {'urls': []} == {'served': 700, 'rotating': True, 'urls': []}
        # 호스트 이름은 코드에 없다. 자료에 새 호스트가 생기면 그대로 매일 전부 확인한다
        assert [(g, len(i['urls']), i['rotating']) for g, i in day.items() if g != 'wikimedia.org'] == [
            ('new-cdn.example.kr', 12, False), (KOREA, 39, False)]


def test_rotation_starts_only_above_the_limit_and_a_manual_sweep_checks_everything():
    at_limit, above = photo_set({BUSAN: links.ROTATE_OVER}), photo_set({BUSAN: links.ROTATE_OVER + 1})
    assert len(links.plan(at_limit, TODAY)[BUSAN]['urls']) == links.ROTATE_OVER
    assert links.plan(above, TODAY)[BUSAN]['rotating'] and len(links.plan(above, TODAY)[BUSAN]['urls']) < 150
    assert len(links.plan(above, TODAY, everything=True)[BUSAN]['urls']) == links.ROTATE_OVER + 1


def test_more_photos_in_the_catalog_are_picked_up_without_a_code_change():
    before, after = photo_set({KOREA: 39}), photo_set({KOREA: 359})
    assert len(links.plan(before, TODAY)[KOREA]['urls']) == 39
    assert len(links.plan(after, TODAY)[KOREA]['urls']) == 359 and not links.plan(after, TODAY)[KOREA]['rotating']


@pytest.fixture
def catalog_file(tmp_path, monkeypatch):
    """tests/test_catalog_media.py와 같은 자료: 재사용 라이선스 사진이 있는 공원, 브랜드 공식 사진뿐인 스타벅스, 사진 없는 카페·정원."""
    from pipeline import catalog_photos as photos, official_cafe_photos as official, place_catalog as catalog
    from tests.test_catalog_photos import image_page
    from tests.test_official_cafe_photos import branch
    from pipeline import dining_curation
    monkeypatch.setattr(dining_curation, 'entries', lambda: {      # 남겨 둔 스타벅스 지점만 카탈로그에 들어온다
        'https://www.openstreetmap.org/node/1': {'starbucks_keep': True, 'names': [], 'lat': 37.5, 'lng': 127.0, 'display_name': ''}})
    monkeypatch.delenv('ALLOW_OFFICIAL_BRAND_PHOTOS', raising=False)
    monkeypatch.setenv('PLACE_CATALOG_DB', 'storage/elsewhere.sqlite3')
    path = tmp_path / 'places.sqlite3'
    catalog.import_response('seoul', {'elements': [
        {'type': 'node', 'id': 1, 'lat': 37.5, 'lon': 127.0, 'tags': {'name': '스타벅스', 'amenity': 'cafe'}},
        {'type': 'node', 'id': 2, 'lat': 37.501, 'lon': 127.0, 'tags': {'name': '서울숲', 'leisure': 'park'}},
        {'type': 'node', 'id': 3, 'lat': 37.502, 'lon': 127.0, 'tags': {'name': '골목 카페', 'amenity': 'cafe'}},
        {'type': 'node', 'id': 4, 'lat': 37.503, 'lon': 127.0, 'tags': {'name': '비밀의 정원', 'leisure': 'garden'}}]}, path)
    with catalog.connect(path) as conn:
        ids = {r['osm_id']: r['id'] for r in conn.execute('SELECT id, osm_id FROM places')}
    reusable = {**photos.reusable_image(image_page()), 'match_method': 'reviewed:branch', 'match_ref': 'test', 'priority': 1}
    photos.store_photos(official.records_for(ids[1], branch()), path)        # © Starbucks Korea, 재사용 라이선스 없음
    photos.store_photos([{**reusable, 'place_id': ids[2]}], path)
    return path, ids, reusable


def test_the_list_is_what_the_production_api_serves_read_from_the_catalog_at_run_time(catalog_file, monkeypatch):
    import os
    from pipeline import catalog_photos as photos
    path, ids, reusable = catalog_file
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    served = links.served_photos(path)
    assert served == {reusable['url']: {'places': ['서울숲'], 'source_url': reusable['source_url']}}    # 화면에 안 나가는 브랜드 사진은 묻지 않는다
    assert os.environ['PLACE_CATALOG_DB'] == 'storage/elsewhere.sqlite3'                               # 환경을 되돌려 놓는다
    assert hashlib.sha256(path.read_bytes()).hexdigest() == digest                                     # 카탈로그 파일은 읽기만 한다
    # 다른 작업이 사진을 더 넣으면(새 호스트 포함) 다음 실행에서 그대로 따라간다
    added = 'https://cdn.example.kr/photos/garden.jpg'
    photos.store_photos([{**reusable, 'place_id': ids[4], 'url': added, 'source_url': 'https://example.org/kto/1'}], path)
    again = links.served_photos(path)
    assert again[added] == {'places': ['비밀의 정원'], 'source_url': 'https://example.org/kto/1'} and len(again) == 2
    assert list(links.plan(again, TODAY)) == ['cdn.example.kr', 'wikimedia.org']


def test_list_mode_prints_the_plan_without_sending_requests(catalog_file, monkeypatch, capsys):
    monkeypatch.setattr(links, 'run_check', lambda *a, **k: pytest.fail('요청을 보내면 안 된다'))
    assert links.main(['check', '--list', '--catalog', str(catalog_file[0]), '--today', '2026-12-27']) == 0
    assert capsys.readouterr().out.strip() == 'wikimedia.org: 운영 사진 주소 1, 오늘 확인 1'


# --- 주소 하나 확인 ---------------------------------------------------------------------

def test_head_is_enough_when_the_photo_opens():
    probe = scripted((200, 'image/jpeg'))
    assert links.check_url('https://example.org/a.jpg', probe) == FINE
    assert probe.calls == [('HEAD', 'https://example.org/a.jpg')]


def test_hosts_that_refuse_head_are_confirmed_with_one_byte_and_remembered():
    probe, no_head = scripted((405, 'text/html'), (206, 'image/jpg'), (206, 'image/jpg')), set()
    assert links.check_url(f'https://{KOREA}/a.jpg', probe, no_head=no_head) == FINE
    assert no_head == {KOREA}
    assert links.check_url(f'https://{KOREA}/b.jpg', probe, no_head=no_head) == FINE          # 다음 사진부터는 요청 한 번
    assert [m for m, _ in probe.calls] == ['HEAD', 'GET', 'GET']


def test_a_missing_photo_is_broken_without_retries():
    probe, pauses = scripted((404, 'text/html'), (404, 'text/html')), []
    assert links.check_url('https://example.org/a.jpg', probe, pauses.append) == GONE
    assert [m for m, _ in probe.calls] == ['HEAD', 'GET'] and pauses == []


def test_a_page_instead_of_a_photo_is_broken():
    probe = scripted((200, 'text/html; charset=utf-8'), (200, 'text/html; charset=utf-8'))
    assert links.check_url('https://example.org/a.jpg', probe) == (links.BROKEN, '사진이 아닌 응답 (text/html)')
    assert links.classify(200, '') == FINE and links.classify(206, 'application/octet-stream') == FINE


def test_temporary_errors_are_asked_again_with_longer_waits():
    probe, pauses = scripted((503, ''), TimeoutError(), (200, 'image/png')), []
    assert links.check_url('https://example.org/a.jpg', probe, pauses.append) == FINE
    assert [m for m, _ in probe.calls] == ['HEAD'] * 3 and pauses == list(links.BACKOFF)       # 오류에는 GET을 겹쳐 보내지 않는다
    probe, pauses = scripted(*[ConnectionResetError()] * links.ATTEMPTS), []
    assert links.check_url('https://example.org/a.jpg', probe, pauses.append) == (links.ERROR, '연결 실패 (ConnectionResetError)')
    assert len(probe.calls) == links.ATTEMPTS and pauses == list(links.BACKOFF)


def test_rate_limits_wait_as_asked_and_refusals_are_not_hammered():
    probe, pauses = scripted((429, '', '30'), (200, 'image/jpeg')), []
    assert links.check_url('https://example.org/a.jpg', probe, pauses.append) == FINE and pauses == [30]
    probe, pauses = scripted((429, '', '86400'), (429, '', ''), (429, '', '')), []
    assert links.check_url('https://example.org/a.jpg', probe, pauses.append) == (links.BLOCKED, 'HTTP 429 요청 제한')
    assert pauses == [60, 15]                                                                  # 기다리는 시간에도 상한이 있다
    for status, expected in [(403, DENIED), (400, (links.ERROR, 'HTTP 400'))]:
        probe, pauses = scripted((status, ''), (status, '')), []
        assert links.check_url('https://example.org/a.jpg', probe, pauses.append) == expected
        assert len(probe.calls) == 2 and pauses == []                                          # 거부·잘못된 요청은 다시 묻지 않는다


def test_korean_paths_are_encoded_like_a_browser_and_only_https_is_requested():
    probe = scripted((200, 'image/jpeg'))
    assert links.check_url('https://postfiles.pstatic.net/MjAy/카페-1-3.jpg?type=w773', probe) == FINE
    assert probe.calls == [('HEAD', 'https://postfiles.pstatic.net/MjAy/%EC%B9%B4%ED%8E%98-1-3.jpg?type=w773')]
    already = 'https://upload.wikimedia.org/wikipedia/commons/thumb/a/ab/%EA%B2%BD%EB%B3%B5%EA%B6%81_(1).jpg/960px-x.jpg'
    assert links.request_url(already) == already                                               # 이미 인코딩된 주소는 그대로
    assert links.request_url('https://한글.example.kr/a.jpg') == 'https://xn--bj0bj06e.example.kr/a.jpg'
    for url in ['http://example.org/a.jpg', 'ftp://example.org/a.jpg', 'https:///a.jpg', 'https://example.org/a.jpg#x',
                'https://exa mple.org/a.jpg', 'javascript:alert(1)', '', None]:
        probe = scripted()
        assert links.check_url(url, probe)[0] == links.BROKEN and probe.calls == []


class Response:
    status = 206

    def __init__(self, headers): self.headers, self.read_sizes = headers, []
    def __enter__(self): return self
    def __exit__(self, *exc): return False
    def read(self, size=None):
        self.read_sizes.append(size)
        return b'x'


def test_requests_carry_only_generic_information_and_never_download_the_photo(monkeypatch):
    seen, response = [], Response({'Content-Type': 'image/jpeg'})
    monkeypatch.setattr(links._OPENER, 'open', lambda request, timeout: seen.append((request, timeout)) or response)
    assert links.http_probe('https://example.org/a.jpg', 'HEAD') == (206, 'image/jpeg', '')
    assert response.read_sizes == []
    assert links.http_probe('https://example.org/a.jpg', 'GET') == (206, 'image/jpeg', '')
    assert response.read_sizes == [1]                                                          # 첫 1바이트만
    (head, _), (get, timeout) = seen
    assert head.get_method() == 'HEAD' and not head.has_header('Range')
    assert get.get_method() == 'GET' and get.get_header('Range') == 'bytes=0-0' and timeout == links.TIMEOUT
    for request, _ in seen:
        assert {k.lower() for k in request.headers} <= {'user-agent', 'accept', 'range'}       # 쿠키·인증·Referer 없음
        assert request.get_header('User-agent') == links.USER_AGENT
    assert 'https://github.com/LITAandD/photospot' in links.USER_AGENT
    assert '@' not in links.USER_AGENT and 'mailto' not in links.USER_AGENT.lower()            # 개인 연락처를 넣지 않는다


def test_http_errors_become_a_status_and_redirects_keep_the_light_request(monkeypatch):
    def refuse(request, timeout):
        raise urllib.error.HTTPError(request.full_url, 429, 'Too Many', {'Content-Type': 'text/html', 'Retry-After': '7'}, None)
    monkeypatch.setattr(links._OPENER, 'open', refuse)
    assert links.http_probe('https://example.org/a.jpg', 'HEAD') == (429, 'text/html', '7')
    request = urllib.request.Request('https://a.example/x.jpg', method='HEAD', headers={'User-Agent': links.USER_AGENT})
    handler = links._KeepMethod()
    moved = handler.redirect_request(request, None, 302, 'Found', {}, 'https://b.example/y.jpg')
    assert moved.get_method() == 'HEAD' and moved.full_url == 'https://b.example/y.jpg'
    assert handler.redirect_request(request, None, 302, 'Found', {}, 'http://b.example/y.jpg') is None      # https 밖으로 따라가지 않는다


# --- 한 호스트에 보내는 속도 ---------------------------------------------------------

def test_one_host_gets_one_request_at_a_time_with_a_pause_between():
    order, pauses = [], []
    results, stopped = links.check_group(addresses(KOREA, 4), lambda url, no_head: order.append(url) or FINE,
                                         interval=1.0, clock=lambda: 100.0, pause=pauses.append)
    assert order == addresses(KOREA, 4) and pauses == [1.0, 1.0, 1.0] and stopped == ''
    assert set(results.values()) == {FINE}


def test_the_head_refusal_is_remembered_for_the_rest_of_the_host():
    steps = [(405, 'text/html'), (206, 'image/jpg')] + [(206, 'image/jpg')] * 3
    probe = scripted(*steps)
    results, _ = links.check_group(addresses(KOREA, 4), lambda url, no_head: links.check_url(url, probe, no_head=no_head), interval=0)
    assert set(results.values()) == {FINE} and [m for m, _ in probe.calls] == ['HEAD'] + ['GET'] * 4


def test_a_host_that_keeps_refusing_is_left_alone():
    asked = []
    results, stopped = links.check_group(addresses(KOREA, 39), lambda url, no_head: asked.append(url) or DENIED, interval=0)
    assert len(asked) == links.BREAKER == len(results) and stopped.startswith('거부')
    mixed = iter([DENIED] * (links.BREAKER - 1) + [FINE] + [DOWN] * (links.BREAKER - 1) + [FINE] * 30)
    results, stopped = links.check_group(addresses(KOREA, 39), lambda url, no_head: next(mixed), interval=0)
    assert len(results) == 39 and stopped == ''                                                # 이어진 실패만 센다


def test_the_run_stops_at_the_deadline_and_says_so():
    ticks = iter(range(0, 1000, 10))
    results, stopped = links.check_group(addresses(KOREA, 39), lambda url, no_head: FINE, interval=0,
                                         clock=lambda: next(ticks), deadline=45)
    assert 0 < len(results) < 39 and stopped == '시간 안에 끝내지 못함'


# --- 이틀 연속 판정 -------------------------------------------------------------------

def test_a_first_failure_waits_and_a_second_day_confirms_even_when_it_is_not_the_photos_turn():
    photos = photo_set({WIKI: 600, KOREA: 39})
    bad = next(u for u in photos if WIKI in u and links.bucket(u) == TODAY.toordinal() % links.CYCLE_DAYS)
    tomorrow = TODAY + timedelta(days=1)
    assert bad not in links.plan(photos, tomorrow)['wikimedia.org']['urls']                    # 내일은 이 사진 차례가 아니지만
    first, second = days(TODAY, 2, photos, {bad: GONE})
    assert first['counts'] == {'confirmed': 0, 'pending': 1} and not links.needs_open(first)
    assert first['failed'][0] | {'key': ''} == {'key': '', 'url': bad, 'group': 'wikimedia.org', 'kind': links.BROKEN, 'reason': 'HTTP 404 없음',
                                                'places': photos[bad]['places'], 'source_url': photos[bad]['source_url'],
                                                'since': '2026-12-27', 'days': 1}
    assert second['counts'] == {'confirmed': 1, 'pending': 0} and links.needs_open(second)
    assert (second['failed'][0]['url'], second['failed'][0]['since'], second['failed'][0]['days']) == (bad, '2026-12-27', 2)
    wiki = {g['group']: g for g in second['groups']}['wikimedia.org']
    assert wiki['failed'] == 1 and wiki['checked'] == wiki['planned'] == wiki['ok'] + 1 and not wiki['unable']


def test_a_photo_that_opens_again_is_forgotten_and_a_rerun_on_the_same_day_counts_once():
    photos = photo_set({KOREA: 39})
    bad = addresses(KOREA, 39)[5]
    first = run(photos, TODAY, {bad: DOWN})
    again = run(photos, TODAY, {bad: DOWN}, carry(first))
    assert again['failed'][0]['days'] == 1 and not links.needs_open(again)                     # 같은 날 두 번 돌려도 하루
    recovered = run(photos, TODAY + timedelta(days=1), {}, carry(again))
    assert recovered['failed'] == [] and recovered['state'] == {'date': '2026-12-28', 'urls': {}, 'hosts': {}}
    assert not links.has_record(recovered['state'])


def test_a_photo_removed_from_the_catalog_is_dropped_from_the_record():
    photos = photo_set({KOREA: 39})
    bad = addresses(KOREA, 39)[5]
    first = run(photos, TODAY, {bad: GONE})
    without = {u: v for u, v in photos.items() if u != bad}
    assert run(without, TODAY + timedelta(days=1), {}, carry(first))['state']['urls'] == {}


@pytest.mark.parametrize('gap', [2, 7])
def test_failures_with_a_missed_day_between_them_are_not_two_days_in_a_row(gap):
    photos = photo_set({KOREA: 39})
    bad = addresses(KOREA, 39)[5]
    first = run(photos, TODAY, {bad: DOWN})
    resumed = TODAY + timedelta(days=gap)                                                      # 그 사이 점검이 돌지 않았다
    later = run(photos, resumed, {bad: DOWN}, carry(first))
    assert (later['failed'][0]['since'], later['failed'][0]['days']) == (resumed.isoformat(), 1)
    assert later['counts'] == {'confirmed': 0, 'pending': 1} and not links.needs_open(later)
    again = run(photos, resumed, {bad: DOWN}, carry(later))                                    # 같은 날 한 번 더 돌려도 하루
    assert again['state'] == later['state'] and not links.needs_open(again)
    next_day = run(photos, resumed + timedelta(days=1), {bad: DOWN}, carry(again))             # 다시 이어진 이틀째에 알린다
    assert (next_day['failed'][0]['since'], next_day['failed'][0]['days']) == (resumed.isoformat(), 2) and links.needs_open(next_day)


@pytest.mark.parametrize('first_day', [date(2026, 12, 31), date(2027, 1, 31), date(2027, 2, 28), date(2028, 2, 28), date(2028, 2, 29)])
def test_the_last_day_of_a_month_or_year_and_the_next_morning_are_two_days_in_a_row(first_day):
    photos = photo_set({KOREA: 39, WIKI: 40})
    bad = addresses(KOREA, 39)[5]
    blocked = lambda url: GONE if url == bad else DENIED if WIKI in url else FINE              # noqa: E731
    first, second = days(first_day, 2, photos, blocked)
    assert (second['failed'][0]['since'], second['failed'][0]['days']) == (first_day.isoformat(), 2) and links.needs_open(second)
    assert (second['unable'][0]['since'], second['unable'][0]['days']) == (first_day.isoformat(), 2)


@pytest.mark.parametrize('first_day, resumed', [(date(2026, 12, 30), date(2027, 1, 1)), (date(2026, 12, 31), date(2027, 1, 2)),
                                                (date(2027, 1, 30), date(2027, 2, 1)), (date(2026, 1, 1), date(2027, 1, 1))])
def test_a_missed_day_across_a_month_or_year_end_is_not_in_a_row(first_day, resumed):
    photos = photo_set({KOREA: 39, WIKI: 40})
    bad = addresses(KOREA, 39)[5]
    blocked = lambda url: GONE if url == bad else DENIED if WIKI in url else FINE              # noqa: E731
    later = run(photos, resumed, blocked, carry(run(photos, first_day, blocked)))
    assert (later['failed'][0]['since'], later['failed'][0]['days']) == (resumed.isoformat(), 1) and not links.needs_open(later)
    assert (later['unable'][0]['since'], later['unable'][0]['days']) == (resumed.isoformat(), 1)


def test_a_photo_already_reported_stays_reported_across_a_missed_day():
    photos = photo_set({KOREA: 39})
    bad = addresses(KOREA, 39)[5]
    first, second = days(TODAY, 2, photos, {bad: GONE})
    assert links.needs_open(second)
    later = run(photos, TODAY + timedelta(days=4), {bad: GONE}, carry(second))                 # 이틀 빠진 뒤에도 열리지 않는다
    assert (later['failed'][0]['since'], later['failed'][0]['days']) == ('2026-12-27', 3) and links.needs_open(later)
    opened = run(photos, TODAY + timedelta(days=4), {}, carry(second))                         # 그 사이 고쳐졌으면 빠진다
    assert opened['failed'] == [] and not links.needs_open(opened) and not links.has_record(opened['state'])


def test_a_few_failing_photos_on_a_working_host_are_counted_as_photos():
    photos = photo_set({KOREA: 39})
    bad = dict.fromkeys(addresses(KOREA, 39)[:3], DOWN)
    first, second = days(TODAY, 2, photos, bad)
    assert first['unable'] == [] and first['counts'] == {'confirmed': 0, 'pending': 3}
    assert second['counts'] == {'confirmed': 3, 'pending': 0} and links.needs_open(second)


# --- 호스트가 통째로 막힌 날: 점검하지 못함 -----------------------------------------

def test_a_host_that_refuses_everything_is_reported_as_not_checked_and_never_opens_the_issue():
    photos = photo_set({WIKI: 40, KOREA: 39, BUSAN: 64})
    blocked = lambda url: DENIED if KOREA in url or BUSAN in url else FINE     # noqa: E731
    reports = days(TODAY, 10, photos, blocked)
    for number, report in enumerate(reports, 1):
        assert report['failed'] == [] and report['counts'] == {'confirmed': 0, 'pending': 0}
        assert not links.needs_open(report) and links.has_record(report['state'])
        assert report['unable'] == [{'group': g, 'reason': 'HTTP 403 거부', 'planned': n, 'since': '2026-12-27', 'days': number}
                                    for g, n in [(KOREA, 39), (BUSAN, 64)]]
        table = {g['group']: g for g in report['groups']}
        assert table[KOREA] | {'stopped': ''} == {'group': KOREA, 'served': 39, 'rotating': False, 'planned': 39, 'checked': links.BREAKER,
                                                  'ok': 0, 'failed': 0, 'unable': True, 'stopped': ''}
        assert table['wikimedia.org']['ok'] == 40 and not table['wikimedia.org']['unable']
        body = links.render(report)
        assert '점검하지 못한 곳 (사진이 깨졌다는 뜻이 아님)' in body and '지금은 할 일이 없습니다' in body
        assert f'| `{KOREA}` | 39 | `HTTP 403 거부` | 2026-12-27 | {number}일 |' in body and '### 열리지 않는 사진' not in body
    back = run(photos, TODAY + timedelta(days=10), {}, carry(reports[-1]))
    assert back['unable'] == [] and not links.has_record(back['state'])


def test_connection_failures_across_a_host_are_also_not_checked_rather_than_broken():
    photos = photo_set({KOREA: 39})
    first, second = days(TODAY, 2, photos, lambda url: (links.ERROR, '연결 실패 (TimeoutError)'))
    assert second['failed'] == [] and second['unable'][0] | {'planned': 0} == {
        'group': KOREA, 'reason': '연결 실패 (TimeoutError)', 'planned': 0, 'since': '2026-12-27', 'days': 2}
    assert not links.needs_open(second)


def test_a_clearly_missing_photo_still_counts_on_a_host_that_is_otherwise_refusing():
    photos = photo_set({KOREA: 39})
    gone = addresses(KOREA, 39)[0]
    first, second = days(TODAY, 2, photos, lambda url: GONE if url == gone else DENIED)
    assert [f['url'] for f in second['failed']] == [gone] and second['counts']['confirmed'] == 1
    assert second['unable'][0]['group'] == KOREA and links.needs_open(second)


def test_yesterdays_failures_stay_listed_while_their_host_cannot_be_checked():
    photos = photo_set({KOREA: 39})
    bad = addresses(KOREA, 39)[20]
    first, second = days(TODAY, 2, photos, {bad: DOWN})
    assert links.needs_open(second)
    blind = run(photos, TODAY + timedelta(days=2), lambda url: DENIED, carry(second))
    assert blind['state']['urls'] == second['state']['urls']                                   # 일수를 늘리지도, 지우지도 않는다
    assert [(f['url'], f['kind'], f['reason'], f['days']) for f in blind['failed']] == [(bad, links.UNVERIFIED, '오늘은 확인하지 못함', 2)]
    assert links.needs_open(blind) and blind['unable'][0]['group'] == KOREA                    # 열려 있던 이슈가 닫혔다 열리지 않는다
    third = run(photos, TODAY + timedelta(days=3), {bad: DOWN}, carry(blind))
    assert third['failed'][0]['days'] == 3 and third['unable'] == []


def test_after_a_missed_day_only_reported_photos_are_kept_while_their_host_cannot_be_checked():
    photos = photo_set({KOREA: 39})
    reported, pending = addresses(KOREA, 39)[20], addresses(KOREA, 39)[21]
    first = run(photos, TODAY, {reported: DOWN})
    second = run(photos, TODAY + timedelta(days=1), {reported: DOWN, pending: DOWN}, carry(first))
    assert second['counts'] == {'confirmed': 1, 'pending': 1}
    blind = run(photos, TODAY + timedelta(days=5), lambda url: DENIED, carry(second))          # 사흘 빠진 뒤 호스트가 막혀 있다
    assert [(f['url'], f['kind'], f['days']) for f in blind['failed']] == [(reported, links.UNVERIFIED, 2)]
    assert list(blind['state']['urls']) == [links.key_of(reported)] and links.needs_open(blind)
    assert blind['unable'][0] | {'planned': 0, 'reason': ''} == {'group': KOREA, 'reason': '', 'planned': 0, 'since': '2027-01-01', 'days': 1}


def test_a_host_with_too_few_photos_to_tell_is_counted_photo_by_photo():
    photos = photo_set({KOREA: links.UNABLE_MIN - 1})
    first, second = days(TODAY, 2, photos, lambda url: DENIED)
    assert second['unable'] == [] and second['counts']['confirmed'] == links.UNABLE_MIN - 1


# --- 이슈 글 ---------------------------------------------------------------------------

def test_the_issue_lists_place_photo_source_reason_and_how_long():
    photos = photo_set({WIKI: 40, KOREA: 39})
    old, new = addresses(KOREA, 39)[3], addresses(WIKI, 40)[7]
    photos[old]['places'] = ['경복궁', '광화문']
    reports = days(TODAY, 3, photos, lambda url: GONE if url == old else FINE)
    report = run(photos, TODAY + timedelta(days=3), {old: GONE, new: DOWN}, carry(reports[-1]))
    body = links.render(report, 'https://github.com/owner/repo/actions/runs/1')
    assert '### 열리지 않는 사진 1장 (2일 이상 연속)' in body and '### 확인 중 (아직 알림 아님) 1장' in body
    assert f'| `경복궁`, `광화문` | [사진 주소]({old}) · [출처](https://{KOREA}/page/3) | `HTTP 404 없음` | 2026-12-27 | 4일 |' in body
    assert f'[사진 주소]({new})' in body and '| `HTTP 503` | 2026-12-30 | 1일 |' in body
    assert f'| `{KOREA}` | 39 | 39 | 38 | 1 | 매일 전부 |' in body
    assert '알리기만 하고 사진 자료를 고치지 않습니다' in body and 'deploy/OPERATIONS.md' in body
    assert body.rstrip().endswith('-->') and links.read_state(body) == report['state']
    assert '_마지막 점검: https://github.com/owner/repo/actions/runs/1_' in body


def test_outside_text_cannot_make_markup_mentions_or_links():
    url = 'https://example.org/photo/(1).jpg'
    photos = {url: {'places': ['@everyone <img src=x> | `x`\n# 제목 [가짜](https://evil.example)'], 'source_url': 'javascript:alert(1)'}}
    first, second = days(TODAY, 2, photos, {url: (links.ERROR, '연결 실패 (<b>|`@x`)')})
    body = links.render(second)
    row = next(line for line in body.splitlines() if '[사진 주소]' in line)
    # 바깥에서 온 글(장소 이름·이유·주소)은 모두 코드 표기 안에 있고, 표·HTML·제목을 만들 글자가 없다
    assert re.fullmatch(r'\| `[^`|<>#\[\]]+` \| \[사진 주소\]\(https://example\.org/photo/%281%29\.jpg\) · `javascript:alert\(1\)` '
                        r'\| `[^`|<>#\[\]]+` \| 2026-12-27 \| 2일 \|', row)
    assert 'everyone' in row and '제목' in row and not any(line.startswith('# ') for line in body.splitlines())


def test_a_long_list_still_fits_in_one_issue_and_in_the_hand_over_between_jobs():
    long_name = 'A' * 300
    photos = {f'https://{WIKI}/wikipedia/commons/thumb/a/ab/{long_name}_{n:03d}.jpg/960px-{long_name}_{n:03d}.jpg':
              {'places': ['가' * 60, '나' * 60, '다' * 60], 'source_url': f'https://commons.wikimedia.org/wiki/File:{long_name}_{n:03d}.jpg'}
              for n in range(250)}
    bad = dict.fromkeys(list(photos)[:240], GONE)
    first, second = days(TODAY, 2, photos, bad)
    assert second['counts'] == {'confirmed': 240, 'pending': 0}                                # 장수는 줄이지 않는다
    assert len(json.dumps(second)) <= links.MAX_REPORT and len(second['failed']) + second['omitted'] == 240
    assert len(second['state']['urls']) == 240                                                 # 줄여도 내일 대조할 기록은 남는다
    body = links.render(second)
    assert len(body) < 65536 and '이 밖에' in body and links.read_state(body) == second['state']


def test_a_tampered_record_is_ignored():
    good = {'date': '2026-12-27', 'urls': {'0123456789abcdef': ['2026-12-26', 2]}, 'hosts': {KOREA: ['2026-12-27', 1]}}
    assert links.read_state(f'x\n<!-- photo-link-check: {json.dumps(good)} -->\n') == good
    bad = {'date': 'yesterday', 'urls': {'0123456789abcdef': ['2026-12-26', '2'], 'NOT-A-KEY': ['2026-12-26', 2],
                                         'fedcba9876543210': ['<b>', 2], 'aaaaaaaaaaaaaaaa': ['2026-12-26', -1],
                                         'bbbbbbbbbbbbbbbb': ['2026-12-26', 2, 3]},
           'hosts': {'<img src=x>': ['2026-12-27', 1], KOREA: 'x'}}
    empty = {'date': '', 'urls': {}, 'hosts': {}}
    assert links.read_state(f'<!-- photo-link-check: {json.dumps(bad)} -->') == empty
    for body in ['', None, '<!-- photo-link-check: {not json} -->', '<!-- photo-link-check: [] -->'.replace('[]', '{"urls": []}')]:
        assert links.read_state(body) == empty


# --- 이슈 생성·갱신·닫기 --------------------------------------------------------------

class Api:
    def __init__(self, *issues):
        self.issues, self.calls = list(issues), []

    def __call__(self, method, path, payload=None):
        if method == 'GET':
            assert path.startswith(f'repos/{REPO}/issues?state=all')
            return self.issues
        self.calls.append((method, path, payload))
        if (method, path) == ('POST', f'repos/{REPO}/issues'): return {'number': 7}

    def kinds(self):
        return [(method, path.replace(f'repos/{REPO}/', ''), sorted(k for k in payload if k != 'body')) for method, path, payload in self.calls]


def issue(report=None, state='open', author=links.BOT, **extra):
    return {'number': 7, 'title': links.TITLE, 'state': state, 'user': {'login': author},
            'body': links.render(report) if report else '', **extra}


def scenario():
    """나흘치: 첫 실패 → 확정 → 사진 하나 더 확정 → 모두 다시 열림."""
    photos = photo_set({WIKI: 40, KOREA: 39})
    a, b = addresses(KOREA, 39)[3], addresses(WIKI, 40)[7]
    one = run(photos, TODAY, {a: GONE})
    two = run(photos, TODAY + timedelta(days=1), {a: GONE, b: GONE}, carry(one))
    three = run(photos, TODAY + timedelta(days=2), {a: GONE, b: GONE}, carry(two))
    four = run(photos, TODAY + timedelta(days=3), {}, carry(three))
    return photos, one, two, three, four


def test_nothing_is_written_while_every_photo_opens():
    api = Api()
    assert links.publish(run(photo_set({KOREA: 39})), REPO, api) == '실패한 주소 없음, 이슈 없음'
    assert api.calls == []


def test_the_first_failure_is_only_recorded_and_the_second_day_opens_the_issue():
    _, one, two, _, _ = scenario()
    api = Api()
    assert links.publish(one, REPO, api) == '이슈 #7에 기록하고 닫아 둠'
    assert api.kinds() == [('POST', 'issues', ['title']), ('PATCH', 'issues/7', ['state', 'state_reason'])]
    assert api.calls[1][2] == {'state': 'closed', 'state_reason': 'not_planned'} and '지금은 할 일이 없습니다' in api.calls[0][2]['body']
    api = Api(issue(one, 'closed'))
    assert links.publish(two, REPO, api) == '이슈 #7 다시 엶'
    assert api.kinds() == [('PATCH', 'issues/7', ['state'])] and api.calls[0][2]['state'] == 'open'
    assert '### 열리지 않는 사진 1장' in api.calls[0][2]['body'] and '확인 중 (아직 알림 아님) 1장' in api.calls[0][2]['body']


def test_an_open_issue_is_updated_quietly_and_comments_only_for_new_photos():
    _, _, two, three, _ = scenario()
    api = Api(issue(two))
    assert links.publish(three, REPO, api) == '이슈 #7 갱신'
    assert api.kinds() == [('PATCH', 'issues/7', []), ('POST', 'issues/7/comments', [])]
    assert '열리지 않는 사진이 1장 더 확인됐습니다' in api.calls[1][2]['body']
    api = Api(issue(three))
    links.publish(three, REPO, api)
    assert api.kinds() == [('PATCH', 'issues/7', [])]                                          # 같은 사진뿐이면 본문만 고친다


def test_the_issue_closes_when_the_photos_open_again_and_then_stays_quiet():
    _, _, _, three, four = scenario()
    api = Api(issue(three))
    assert links.publish(four, REPO, api, run_url='https://github.com/owner/repo/actions/runs/9') == '이슈 #7 닫음'
    assert api.kinds() == [('PATCH', 'issues/7', ['state', 'state_reason']), ('POST', 'issues/7/comments', [])]
    assert api.calls[0][2]['state_reason'] == 'completed' and 'actions/runs/9' in api.calls[1][2]['body']
    api = Api(issue(four, 'closed'))
    assert links.publish(four, REPO, api) == '실패한 주소 없음, 닫힌 이슈 그대로' and api.calls == []


def test_a_first_failure_that_recovers_clears_the_record_without_a_notification():
    photos, one, _, _, _ = scenario()
    api = Api(issue(one, 'closed'))
    clean = run(photos, TODAY + timedelta(days=1), {}, carry(one))
    assert links.publish(clean, REPO, api) == '닫힌 이슈 #7의 기록만 고침'
    assert api.kinds() == [('PATCH', 'issues/7', [])] and not links.has_record(links.read_state(api.calls[0][2]['body']))


def test_a_host_that_cannot_be_checked_never_opens_the_issue_and_is_mentioned_once_a_week():
    photos = photo_set({WIKI: 40, KOREA: 39})
    reports = days(TODAY, 15, photos, lambda url: DENIED if KOREA in url else FINE)
    api = Api()
    assert links.publish(reports[0], REPO, api) == '이슈 #7에 기록하고 닫아 둠'                  # 첫날: 기록만
    comments = {}
    for number, report in enumerate(reports[1:], 2):
        api = Api(issue(reports[number - 2], 'closed'))
        links.publish(report, REPO, api)
        assert api.kinds()[0] == ('PATCH', 'issues/7', []) and len(api.calls) <= 2             # 닫힌 채로 본문만
        comments[number] = [payload['body'] for method, path, payload in api.calls if path.endswith('/comments')]
    assert [day for day, said in comments.items() if said] == [7, 14]
    assert f'`{KOREA}` 7일째' in comments[7][0] and '사진이 깨졌다는 뜻은 아닙니다' in comments[7][0]


def test_missed_days_restart_the_count_toward_the_weekly_mention_and_keep_an_open_issue_open():
    photos = photo_set({WIKI: 40, KOREA: 39})
    blocked = lambda url: DENIED if KOREA in url else FINE     # noqa: E731
    reports = days(TODAY, 6, photos, blocked)                                                  # 엿새째까지 점검하지 못함
    assert reports[-1]['unable'][0]['days'] == 6
    resumed = run(photos, TODAY + timedelta(days=9), blocked, carry(reports[-1]))              # 사흘 빠진 뒤에도 막혀 있다
    assert (resumed['unable'][0]['since'], resumed['unable'][0]['days']) == ('2027-01-05', 1)  # 7일째로 세지 않는다
    api = Api(issue(reports[-1], 'closed'))
    assert links.publish(resumed, REPO, api) == '닫힌 이슈 #7의 기록만 고침' and api.kinds() == [('PATCH', 'issues/7', [])]

    _, _, two, _, _ = scenario()                                                               # 이미 열린 이슈의 사진이 며칠 뒤에도 그대로면
    bad = two['failed'][0]['url']
    later = run(photo_set({WIKI: 40, KOREA: 39}), TODAY + timedelta(days=5), {bad: GONE}, carry(two))
    api = Api(issue(two))
    assert links.publish(later, REPO, api) == '이슈 #7 갱신' and api.kinds() == [('PATCH', 'issues/7', [])]   # 닫혔다 다시 열리지 않는다


def test_issues_made_by_someone_else_and_pull_requests_are_never_touched():
    _, one, two, _, _ = scenario()
    strangers = [issue(two, author='mallory'), issue(two, pull_request={}), {**issue(two), 'title': links.TITLE + '!'}]
    api = Api(*strangers)
    assert links.publish(run(photo_set({KOREA: 39})), REPO, api) == '실패한 주소 없음, 이슈 없음' and api.calls == []
    links.publish(one, REPO, api)
    assert api.kinds()[0] == ('POST', 'issues', ['title'])                                     # 남의 이슈를 고치지 않고 새로 만든다


def test_dry_run_writes_nothing(capsys):
    _, one, two, _, _ = scenario()
    for report, existing in [(one, []), (two, [issue(one, 'closed')])]:
        api = Api(*existing)
        links.publish(report, REPO, api, dry_run=True)
        assert api.calls == []
    assert '[dry-run] POST repos/owner/repo/issues' in capsys.readouterr().out


def test_a_missing_result_fails_loudly_and_leaves_the_issue_alone(monkeypatch, capsys):
    monkeypatch.setattr(links, 'gh_api', lambda *a, **k: pytest.fail('GitHub를 부르면 안 된다'))
    monkeypatch.setenv('GITHUB_REPOSITORY', REPO)
    for value in ['', 'not json']:
        monkeypatch.setenv('REPORT', value)
        assert links.main(['publish']) == 1
    assert '이슈를 건드리지 않았습니다' in capsys.readouterr().err


def test_the_result_is_handed_to_the_next_job_as_one_ascii_line(tmp_path, monkeypatch, catalog_file, capsys):
    _, _, two, _, _ = scenario()
    output = tmp_path / 'github-output'
    monkeypatch.setenv('GITHUB_OUTPUT', str(output))
    monkeypatch.setattr(links, 'run_check', lambda *a, **k: two)
    assert links.main(['check', '--catalog', str(catalog_file[0]), '--github-output', '--json', str(tmp_path / 'r.json')]) == 0
    line = output.read_text(encoding='utf-8')
    assert line.startswith('report=') and line.count('\n') == 1 and line.isascii() and json.loads(line[7:]) == two
    assert json.loads((tmp_path / 'r.json').read_text(encoding='utf-8')) == two
    assert '## 사진 주소 점검 2026-12-28 (KST)' in capsys.readouterr().out


# --- 워크플로 ---------------------------------------------------------------------------

def test_the_workflow_only_alerts_with_the_least_permissions():
    workflows = ROOT / '.github' / 'workflows'
    text = (workflows / 'photo-link-check.yml').read_text(encoding='utf-8')
    flow = yaml.safe_load(text)
    check, publish = flow['jobs']['check'], flow['jobs']['publish']
    assert set(flow['jobs']) == {'check', 'publish'} and publish['needs'] == 'check'
    # 읽기만 하는 점검 작업과, 이슈만 쓰는 알림 작업. 코드·PR을 쓰는 권한과 비밀 값은 없다
    assert flow['permissions'] == {'contents': 'read'}
    assert check['permissions'] == {'contents': 'read', 'issues': 'read'}
    assert publish['permissions'] == {'contents': 'read', 'issues': 'write'}
    assert 'secrets.' not in text and 'pull-requests' not in text and 'contents: write' not in text
    steps = check['steps'] + publish['steps']
    pinned = [s['uses'] for s in steps if 'uses' in s]
    assert pinned and all(re.search(r'@[0-9a-f]{40}$', use) for use in pinned)
    assert all(use in (workflows / 'security-watch.yml').read_text(encoding='utf-8') for use in pinned)    # 다른 점검과 같은 판
    assert all(s['with']['persist-credentials'] is False for s in steps if s.get('uses', '').startswith('actions/checkout@'))
    assert all('${{' not in s['run'] for s in steps if 'run' in s)                             # 결과를 셸 문자열에 끼워 넣지 않는다
    assert all("github.ref == 'refs/heads/main'" in job['if'] for job in (check, publish))
    runs = [s['run'] for s in steps if 'run' in s]
    assert any('scripts.check_photo_links check --from-issue --github-output' in r for r in runs)
    assert runs[-1].strip() == 'python3 -m scripts.check_photo_links publish'
    assert not any('git ' in r or 'gh pr' in r for r in runs)
    # 하루 한 번, 점검 제한 시간보다 긴 작업 시간
    assert [entry['cron'] for entry in flow[True]['schedule']] == ['23 23 * * *'] and 'workflow_dispatch' in flow[True]
    assert check['timeout-minutes'] > links.DEADLINE_MINUTES
    assert flow['concurrency'] == {'group': 'photo-link-check', 'cancel-in-progress': False}
