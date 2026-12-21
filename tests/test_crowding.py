from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
from time import sleep
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest

from api import crowding as c
from api.preview import app

CODE = 'POI009'
PID = '7f590a31-602f-5277-8534-ea1f7d86bc7c'
MUSEUM = 'bfcbd539-f1c5-5dff-97ad-a2fd0d8d8bec'
NOW = datetime(2026, 11, 16, 13, 46, tzinfo=c.KST)
SITE = ('11', '11140', '테스트 관광지')


def seoul(age=30, **overrides):
    row = dict(AREA_CD=CODE, AREA_NM='광화문·덕수궁', AREA_CONGEST_LVL='약간 붐빔', REPLACE_YN='N',
               PPLTN_TIME=(NOW - timedelta(minutes=age)).strftime('%Y-%m-%d %H:%M'))
    return {'RESULT': {'RESULT.CODE': 'INFO-000'}, 'SeoulRtd.citydata_ppltn': [{**row, **overrides}]}


@pytest.mark.parametrize('minutes', [0, 25, 30, 31, 39])
@pytest.mark.parametrize('level', c.LEVELS)
def test_official_level_and_actual_kst_observation(minutes, level):
    value = c.observation(seoul(minutes, AREA_CONGEST_LVL=level), CODE, NOW)
    assert value['level'] == level
    observed = NOW - timedelta(minutes=minutes)
    assert value['observed_at'] == observed.isoformat()
    assert value['expires_at'] == (observed + c.FRESHNESS).isoformat()


@pytest.mark.parametrize('payload', [seoul(40), seoul(180), seoul(-5), seoul(REPLACE_YN='Y'), seoul(REPLACE_YN=None),
                                    seoul(AREA_CD='POI008'), seoul(AREA_NM='경복궁'), seoul(AREA_CONGEST_LVL=''),
                                    seoul(PPLTN_TIME=None), {}, {'RESULT': {'RESULT.CODE': 'ERROR-500'}},
                                    {'RESULT': {'RESULT.CODE': 'INFO-000'}, 'SeoulRtd.citydata_ppltn': []}])
def test_missing_substitutes_and_expired_observations_are_hidden(payload):
    assert c.observation(payload, CODE, NOW) is None


def day(date_string, rate, site=SITE):
    return dict(zip(('areaCd', 'signguCd', 'tAtsNm'), site), baseYmd=date_string, cnctrRate=rate)


def kto(items):
    return {'response': {'header': {'resultCode': '0000'}, 'body': {'items': {'item': items}}}}


def test_forecast_same_site_only_kst_horizon_gaps_and_conflicts():
    data = kto([day('20261115', '2'), day('20261116', '18'), day('20261117', 50, ('11', 'other', SITE[2])),
                day('20261118', 0, ('11', SITE[1], '옆 관광지')), day('20261119', 'NaN'),
                day('20261120', 50), day('20261120', 55), day('20261121', 101), day('20261215', 0),
                day('20261216', 77), day('20261116', 18), None])
    assert c.forecast_days(data, SITE, NOW.date()) == [{'date': '2026-11-16', 'index': 18}, {'date': '2026-12-15', 'index': 0}]
    assert c.forecast_days(kto(day('20261116', 100)), SITE, NOW.date()) == [{'date': '2026-11-16', 'index': 100}]
    truncated = kto([day('20261116', 50)])
    truncated['response']['body']['totalCount'] = 109
    for invalid in [truncated, {}, {'response': {'header': {'resultCode': '03'}, 'body': data['response']['body']}}]:
        assert c.forecast_days(invalid, SITE, date(2026, 11, 16)) == []


def test_shared_reads_coalesce_and_expire(monkeypatch):
    clock, calls = [10], []
    monkeypatch.setattr(c, 'monotonic', lambda: clock[0])
    cache = c.SharedReads()

    def read():
        calls.append(1)
        sleep(.01)
        return {'row': 1}
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(lambda _: cache.get(CODE, read, 300), range(5)))
    assert len(calls) == 1
    clock[0] += 300
    assert cache.get(CODE, read, 300)[0] == {'row': 1}
    assert len(calls) == 2


def test_detail_routes_independent_exact_places_and_canonical_cache(monkeypatch):
    with TestClient(app) as client:
        base = '/preview/crowding'
        monkeypatch.setattr(c, 'find_many', lambda ids: {pid: c.PLACES[pid] for pid in ids})
        monkeypatch.setattr(c, 'reads', c.SharedReads())
        calls = []
        ts = datetime.now(c.KST).replace(second=0, microsecond=0)
        def read(url):
            calls.append(url)
            if url.startswith('https:'):
                return kto(day(ts.strftime('%Y%m%d'), '25'))
            return seoul(PPLTN_TIME=(ts - timedelta(minutes=30)).strftime('%Y-%m-%d %H:%M'))
        monkeypatch.setattr(c, 'read_json', read)
        monkeypatch.setenv('PHOTOSPOT_SEOUL_PUBLIC_SAMPLE', '1')
        monkeypatch.setenv('KTO_CONCENTRATION_SERVICE_KEY', 'fixture-only')
        place = c.PLACES[PID]
        site = c.ForecastSite(place['name'], place['lat'], place['lng'], SITE)
        monkeypatch.setattr(c, 'FORECAST_SITES', {PID: site})
        for pid in [PID, MUSEUM]:
            sources = client.get(f'{base}/places/{pid}').json()
            assert sources == {'area': CODE, 'forecast': pid == PID}
            r = client.get(f'{base}/areas/{sources["area"]}')
            assert r.json()['observed_at'].endswith('+09:00') and r.headers['cache-control'] == 'no-store'
            assert r.headers['vercel-cdn-cache-control'].startswith('public, s-maxage=')
        assert len(calls) == 1 and '/sample/' in calls[0] and 'fixture-only' not in calls[0]
        assert client.get(f'{base}/places/{PID}/forecast').json() == [{'date': ts.date().isoformat(), 'index': 25}]
        assert client.get(f'{base}/places/{MUSEUM}/forecast').json() == []
        assert client.get(f'{base}/areas/POI008').json() is None
        assert client.get(f'{base}/places/{uuid4()}').json() == {'area': None, 'forecast': False}
        monkeypatch.delenv('PHOTOSPOT_SEOUL_PUBLIC_SAMPLE')
        assert client.get(f'{base}/places/{PID}').json() == {'area': None, 'forecast': True}
        assert client.get(f'{base}/areas/{CODE}').json() is None
        monkeypatch.setattr(c, 'PLACES', {})
        monkeypatch.setattr(c, 'find_many', lambda ids: {PID: place})
        assert c.place_sources(UUID(PID)) == {'area': None, 'forecast': True}
        monkeypatch.setattr(c, 'find_many', lambda ids: {PID: {**place, 'lat': 37.0}})
        assert c.place_sources(UUID(PID)) == {'area': None, 'forecast': False}
        assert client.get(f'{base}/places/{PID}/forecast').json() == []


# --- Real provider reads against a local fake server (no read_json stub) -------------------

import ast
import inspect
import socket
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

DEEP = b'[' * 90_000 + b']' * 90_000  # 180KB: inside the size cap, deeper than the parser allows


class FakeProvider(BaseHTTPRequestHandler):
    hits: list = []

    def log_message(self, *args):
        pass

    def send(self, body, status=200):
        self.send_response(status)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        FakeProvider.hits.append(self.path)
        if self.path == '/ok':
            return self.send(b'{"a": 1}')
        if self.path == '/redirect':
            self.send_response(302)
            self.send_header('Location', '/ok')
            self.send_header('Content-Length', '0')
            return self.end_headers()
        if self.path == '/big':
            return self.send(b'{"a": "' + b'x' * 200_000 + b'"}')
        if self.path == '/deep':
            return self.send(DEEP)
        if self.path == '/list':
            return self.send(b'[1, 2]')
        if self.path == '/error':
            return self.send(b'{"a": 1}', 500)
        if self.path == '/slow-body':
            self.send_response(200)
            self.send_header('Content-Length', '100')
            self.end_headers()
        try:
            for _ in range(40):  # one byte every 0.15s, each well inside any per-recv timeout
                self.wfile.write(b' ')
                self.wfile.flush()
                time.sleep(.15)
        except OSError:
            pass

    def handle_one_request(self):
        if self.server.slow_headers:
            try:
                for byte in b'HTTP/1.1 200 OK\r\nContent-Length: 8\r\n\r\n{"a": 1}':
                    self.wfile.write(bytes([byte]))
                    self.wfile.flush()
                    time.sleep(.15)
            except OSError:
                pass
            self.close_connection = True
            return
        super().handle_one_request()


@pytest.fixture
def provider():
    FakeProvider.hits = []
    servers = []

    def start(slow_headers=False):
        server = ThreadingHTTPServer(('127.0.0.1', 0), FakeProvider)
        server.daemon_threads = True
        server.slow_headers = slow_headers
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        return f'http://127.0.0.1:{server.server_address[1]}'
    yield start
    for server in servers:
        server.shutdown()
        server.server_close()


def timed_read(url):
    started = time.monotonic()
    value = c.read_json(url)
    return value, time.monotonic() - started


def test_real_read_accepts_a_small_json_object(provider):
    assert c.read_json(provider() + '/ok') == {'a': 1}


@pytest.mark.parametrize('path', ['/redirect', '/big', '/deep', '/list', '/error'])
def test_real_read_turns_odd_responses_into_empty(provider, path):
    assert c.read_json(provider() + path) == {}
    assert FakeProvider.hits == [path]  # a redirect is never followed, so /ok is never requested


def test_deep_json_is_cached_as_a_failure_instead_of_a_500(provider, monkeypatch):
    url = provider() + '/deep'
    cache = c.SharedReads()
    assert cache.get(('seoul', CODE), lambda: c.read_json(url), 300)[0] == {}
    assert cache.get(('seoul', CODE), lambda: c.read_json(url), 300)[0] == {}
    assert FakeProvider.hits == ['/deep']  # the second request used the 30s failure cache


@pytest.mark.parametrize('slow_headers', [False, True])
def test_dripping_server_is_cut_at_the_total_deadline(provider, monkeypatch, slow_headers):
    monkeypatch.setattr(c, 'READ_DEADLINE', 1.0)
    value, elapsed = timed_read(provider(slow_headers) + '/slow-body')
    assert value == {} and elapsed < 2.0


def test_silent_tls_handshake_is_cut_at_the_total_deadline(monkeypatch):
    monkeypatch.setattr(c, 'READ_DEADLINE', 1.0)
    listener = socket.create_server(('127.0.0.1', 0))
    accepted = []
    threading.Thread(target=lambda: accepted.append(listener.accept()), daemon=True).start()
    try:
        value, elapsed = timed_read(f'https://127.0.0.1:{listener.getsockname()[1]}/')
    finally:
        listener.close()
        for conn, _ in accepted:
            conn.close()
    assert value == {} and elapsed < 2.0


def test_waiters_give_up_on_a_busy_area_and_hide_the_card(monkeypatch):
    monkeypatch.setattr(c, 'LOCK_WAIT', .2)
    cache, release = c.SharedReads(), threading.Event()
    holder = threading.Thread(target=lambda: cache.get('k', lambda: release.wait(5) and {'row': 1}, 300))
    holder.start()
    time.sleep(.05)
    started = time.monotonic()
    assert cache.get('k', lambda: {'row': 2}, 300) == (None, 0)
    assert time.monotonic() - started < 1
    release.set()
    holder.join()
    assert cache.get('k', lambda: {'row': 3}, 300)[0] == {'row': 1}


def test_busy_area_route_returns_null(monkeypatch):
    class Busy:
        def get(self, key, loader, ttl):
            return None, 0
    monkeypatch.setattr(c, 'reads', Busy())
    monkeypatch.setenv('PHOTOSPOT_SEOUL_PUBLIC_SAMPLE', '1')
    with TestClient(app) as client:
        r = client.get(f'/preview/crowding/areas/{CODE}')
    assert r.json() is None and 'vercel-cdn-cache-control' not in r.headers


def test_plain_http_seoul_urls_only_use_the_keyless_sample_path(monkeypatch):
    # Every http:// address in the module must be the anonymous sample route.
    literals = [node.value for node in ast.walk(ast.parse(inspect.getsource(c)))
                if isinstance(node, ast.Constant) and isinstance(node.value, str) and 'http://' in node.value]
    assert literals and all(urlsplit(v).path.startswith('/sample/') for v in literals)
    # ...and every URL the area route really requests over http:// is a /sample/ path with no key.
    calls = []
    monkeypatch.setattr(c, 'read_json', lambda url: calls.append(url) or {})
    monkeypatch.setattr(c, 'reads', c.SharedReads())
    monkeypatch.setenv('PHOTOSPOT_SEOUL_PUBLIC_SAMPLE', '1')
    monkeypatch.setenv('KTO_CONCENTRATION_SERVICE_KEY', 'fixture-only')
    with TestClient(app) as client:
        client.get(f'/preview/crowding/areas/{CODE}')
    assert calls
    for url in calls:
        parts = urlsplit(url)
        assert parts.scheme == 'http' and parts.path.startswith('/sample/') and not parts.query
        assert 'fixture-only' not in url
