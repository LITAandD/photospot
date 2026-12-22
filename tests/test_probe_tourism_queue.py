"""관광공사 키워드 대기열 수집기(scripts/probe_tourism_queue.py) 테스트. 네트워크 없이 가짜 HTTP만 쓴다."""
import io
import json
import os
import sys
import urllib.error
import urllib.parse

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from scripts.probe_tourism_queue import Client, DailyLimit, load_queue, name_match, probe, run   # noqa: E402

KEY = "secret-key+value/with=chars"
QUOTA_XML = (b"<OpenAPI_ServiceResponse><cmmMsgHeader><errMsg>SERVICE ERROR</errMsg>"
             b"<returnAuthMsg>LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR</returnAuthMsg>"
             b"<returnReasonCode>22</returnReasonCode></cmmMsgHeader></OpenAPI_ServiceResponse>")
PLACE = {"id": "p1", "name": "채그로", "city": "seoul", "category": "cafe", "sample_group": "cafe",
         "legal_region": "11", "legal_district": "11110", "lat": 37.5700, "lng": 126.9800}


def ok(items, total=None):
    return json.dumps({"response": {"header": {"resultCode": "0000", "resultMsg": "OK"},
                                    "body": {"items": {"item": items} if items else "", "totalCount": total if total is not None else len(items)}}}).encode()


@pytest.mark.parametrize("place,title,expected", [
    ("채그로", "채그로", "exact"),
    ("채그로", "채그로 (Chaegro)", "contains"),
    ("더숲 초소책방", "인왕산 더숲 초소책방", "contains"),
    ("카페 아베베", "아베베 베이커리", "contains"),
    ("갤러리", "갤러리 현대", "contains"),
    ("채그로", "로이터 커피", "none"),
    ("", "채그로", "none"),
])
def test_name_match(place, title, expected):
    assert name_match(place, title) == expected


def http_error(code, body=b""):
    return urllib.error.HTTPError("https://example", code, "err", {}, io.BytesIO(body))


def test_daily_limit_from_http_429_is_not_retried():
    calls = []
    def get(url, timeout=30):
        calls.append(url)
        raise http_error(429, QUOTA_XML)
    client = Client(KEY, sleep=0, http_get=get)
    with pytest.raises(DailyLimit):
        client.page("searchKeyword2", keyword="x")
    assert len(calls) == 1


def test_daily_limit_from_json_envelope_without_429():
    body = json.dumps({"OpenAPI_ServiceResponse": {"cmmMsgHeader": {"errMsg": "SERVICE ERROR",
                       "returnAuthMsg": "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR", "returnReasonCode": "22"}}}).encode()
    def get(url, timeout=30):
        raise http_error(500, body)
    with pytest.raises(DailyLimit):
        Client(KEY, sleep=0, http_get=get).page("searchKeyword2", keyword="x")


def test_daily_limit_from_result_code_22_json():
    def get(url, timeout=30):
        return json.dumps({"response": {"header": {"resultCode": "22", "resultMsg": "LIMITED"}}}).encode()
    with pytest.raises(DailyLimit):
        Client(KEY, sleep=0, http_get=get).page("detailCommon2", contentId="1")


def test_error_messages_never_carry_the_key():
    def get(url, timeout=30):
        raise RuntimeError(f"boom {url}")
    client = Client(KEY, sleep=0, http_get=get)
    with pytest.raises(RuntimeError) as info:
        client.page("searchKeyword2", keyword="x")
    text = str(info.value)
    assert KEY not in text and urllib.parse.quote(KEY, safe="") not in text and urllib.parse.quote_plus(KEY) not in text
    assert "<KEY>" in text


def fake_api(hits, images):
    seen = []
    def get(url, timeout=30):
        op = url.split("/")[-1].split("?")[0]
        seen.append(op)
        if op == "searchKeyword2":
            return ok(hits)
        if op == "detailCommon2":
            cid = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["contentId"][0]
            return ok([{"contentid": cid, "title": "채그로", "addr1": "서울 종로구", "mapx": "126.98002", "mapy": "37.57001"}])
        if op == "detailImage2":
            return ok(images)
        raise AssertionError(op)
    return get, seen


def test_probe_fetches_details_only_for_near_name_matches():
    hits = [
        {"contentid": "100", "title": "채그로", "mapx": "126.98002", "mapy": "37.57001", "addr1": "서울 종로구"},   # 2 m, exact
        {"contentid": "200", "title": "채그로", "mapx": "126.99500", "mapy": "37.57001", "addr1": "서울 종로구"},   # ~1.3 km: too far for a cafe
        {"contentid": "300", "title": "전혀 다른 곳", "mapx": "126.98002", "mapy": "37.57001", "addr1": "서울"},     # name mismatch
    ]
    images = [{"contentid": "100", "originimgurl": "https://tong.visitkorea.or.kr/cms/resource/1/a.jpg", "serialnum": "1", "cpyrhtDivCd": "Type3"},
              {"contentid": "100", "originimgurl": "https://tong.visitkorea.or.kr/cms/resource/1/b.jpg", "serialnum": "2", "cpyrhtDivCd": "Type1"},
              {"contentid": "999", "originimgurl": "https://tong.visitkorea.or.kr/cms/resource/1/c.jpg", "serialnum": "3", "cpyrhtDivCd": "Type3"}]
    get, seen = fake_api(hits, images)
    client = Client(KEY, sleep=0, http_get=get)
    record = probe(PLACE, client)
    assert record["error"] is None and record["search_total"] == 3
    assert [h["name_match"] for h in record["hits"]] == ["exact", "exact", "none"]
    assert [c["contentid"] for c in record["candidates"]] == ["100"]
    candidate = record["candidates"][0]
    assert len(candidate["images"]) == 2 and candidate["licenses"] == {"Type3": 1, "Type1": 1}
    assert seen == ["searchKeyword2", "detailCommon2", "detailImage2"] and record["calls"] == 3


def test_run_resumes_and_stops_at_daily_limit(tmp_path):
    state = {"left": 1}
    def get(url, timeout=30):
        if state["left"] <= 0:
            raise http_error(429, QUOTA_XML)
        state["left"] -= 1
        return ok([])
    queue = [PLACE, {**PLACE, "id": "p2", "name": "두번째"}, {**PLACE, "id": "p3", "name": "세번째"}]
    out = tmp_path / "run"
    progress = run(queue, out, Client(KEY, sleep=0, http_get=get), budget=1000, log=lambda *_: None)
    assert progress["stop_reason"] == "daily_limit" and progress["places_this_run"] == 1
    lines = (out / "results.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["place_id"] for line in lines] == ["p1"]
    # 다음 날: 끝난 곳은 건너뛰고 이어서 돈다
    state["left"] = 10
    progress = run(queue, out, Client(KEY, sleep=0, http_get=get), budget=1000, log=lambda *_: None)
    assert progress["stop_reason"] == "queue_exhausted" and progress["places_this_run"] == 2
    lines = (out / "results.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["place_id"] for line in lines] == ["p1", "p2", "p3"]


def test_run_respects_budget(tmp_path):
    def get(url, timeout=30):
        return ok([])
    queue = [{**PLACE, "id": f"p{i}", "name": f"이름{i}"} for i in range(10)]
    progress = run(queue, tmp_path / "run", Client(KEY, sleep=0, http_get=get), budget=5, log=lambda *_: None)
    assert progress["stop_reason"] == "budget" and progress["places_this_run"] == 3   # 3 calls used, a 4th place could need 3 more


SIX_HITS = [{"contentid": str(100 + i), "title": "채그로", "mapx": "126.98002", "mapy": "37.57001"} for i in range(6)]   # 검색 1 + 상세 6×2 = 13회


def saved_ids(out):
    return [json.loads(line)["place_id"] for line in (out / "results.jsonl").read_text(encoding="utf-8").splitlines()]


def test_budget_stops_inside_a_place_with_many_candidates(tmp_path):
    get, seen = fake_api(SIX_HITS, [])
    out, logs = tmp_path / "run", []
    progress = run([PLACE], out, Client(KEY, sleep=0, http_get=get), budget=3, log=logs.append)
    assert len(seen) <= 3
    assert saved_ids(out) == []
    assert progress["stop_reason"] == "budget" and progress["places_this_run"] == 0
    assert progress["calls_this_run"] == len(seen) and progress["remaining_in_queue"] == 1
    assert json.loads((out / "progress.json").read_text(encoding="utf-8"))["stop_reason"] == "budget"
    assert '"stop_reason": "budget"' in logs[-1]


def test_retries_count_towards_the_budget(tmp_path, monkeypatch):
    monkeypatch.setattr("scripts.probe_tourism_queue.time.sleep", lambda *_: None)
    seen = []
    def get(url, timeout=30):
        seen.append(url.split("/")[-1].split("?")[0])
        if seen[-1] == "searchKeyword2":
            return ok(SIX_HITS[:1])
        raise http_error(503)
    out = tmp_path / "run"
    progress = run([PLACE], out, Client(KEY, sleep=0, http_get=get), budget=3, log=lambda *_: None)
    assert seen == ["searchKeyword2", "detailCommon2", "detailCommon2"]   # 세 번째 재시도는 예산 밖
    assert progress["stop_reason"] == "budget" and saved_ids(out) == []


def test_place_cut_off_by_the_budget_is_processed_on_the_next_run(tmp_path):
    details, seen = fake_api(SIX_HITS, [])
    def get(url, timeout=30):
        query = urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)
        if query.get("keyword") == ["먼저"]:
            seen.append("searchKeyword2")
            return ok([])
        return details(url)
    queue = [{**PLACE, "id": "p0", "name": "먼저"}, PLACE]
    out = tmp_path / "run"
    progress = run(queue, out, Client(KEY, sleep=0, http_get=get), budget=5, log=lambda *_: None)
    assert len(seen) == 5 and progress["stop_reason"] == "budget"
    assert saved_ids(out) == ["p0"]   # 먼저 끝난 곳은 남는다
    seen.clear()
    progress = run(queue, out, Client(KEY, sleep=0, http_get=get), budget=13, log=lambda *_: None)
    assert len(seen) == 13 and progress["stop_reason"] == "queue_exhausted"   # 예산을 딱 맞게 써도 완료
    assert saved_ids(out) == ["p0", "p1"]
    record = json.loads((out / "results.jsonl").read_text(encoding="utf-8").splitlines()[1])
    assert record["calls"] == 13 and len(record["candidates"]) == 6 and record["error"] is None


def test_run_within_budget_records_the_same_as_probe(tmp_path):
    get, seen = fake_api(SIX_HITS, [])
    out = tmp_path / "run"
    progress = run([PLACE], out, Client(KEY, sleep=0, http_get=get), budget=1000, log=lambda *_: None)
    assert progress["stop_reason"] == "queue_exhausted" and progress["calls_this_run"] == len(seen) == 13
    record = json.loads((out / "results.jsonl").read_text(encoding="utf-8"))
    record.pop("ts")
    assert record == probe(PLACE, Client(KEY, sleep=0, http_get=fake_api(SIX_HITS, [])[0]))   # 예산 없는 직접 조회와 같다


def test_load_queue_reads_tsv(tmp_path):
    path = tmp_path / "queue.tsv"
    path.write_text("id\tname\tcity\tcategory\tsample_group\tlegal_region\tlegal_district\tlat\tlng\n"
                    "p1\t채그로\tseoul\tcafe\tcafe\t11\t\t37.57\t126.98\n", encoding="utf-8")
    rows = load_queue(path)
    assert rows == [{"id": "p1", "name": "채그로", "city": "seoul", "category": "cafe", "sample_group": "cafe",
                     "legal_region": "11", "legal_district": None, "lat": 37.57, "lng": 126.98}]
