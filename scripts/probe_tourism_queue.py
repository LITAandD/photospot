"""Resumable KTO (KorService2) keyword probe for catalog places that have no public photo.

Same matching rules as scripts/probe_tourism_photos.py (2026-12-10): keyword = catalog name, legal
district filter per city, detail fetch (detailCommon2 + detailImage2) only for a name-matching hit
within 300 m (cafes) or 1,500 m (other places). Reads TOURAPI_KEY from the process environment only,
never prints a URL, and stops at the daily quota (HTTP 429 / resultCode 22). Private output outside
version control; one JSON line per place so an interrupted run resumes where it stopped.

  TOURAPI_KEY=... python -m scripts.probe_tourism_queue --queue artifacts/queue.json --output artifacts/kto-run

The queue is a JSON list of {id, name, city, category, sample_group, legal_region, legal_district, lat, lng},
or the same columns as a tab-separated file (deploy/photo-round5-kto/queue.tsv).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import time
import urllib.error
import urllib.request
from collections import Counter
from os import environ
from pathlib import Path
from urllib.parse import quote, quote_plus, unquote

from pipeline.place_catalog import distance_m
from pipeline.tourapi import TourApiError, build_url, decode_response, items_of
from pipeline.tourism_codes import filters

PLACE_KEYS = ("contentid", "title", "addr1", "addr2", "mapx", "mapy", "contenttypeid", "lDongRegnCd", "lDongSignguCd",
              "lclsSystm1", "lclsSystm2", "lclsSystm3", "firstimage", "firstimage2", "cpyrhtDivCd", "modifiedtime")
IMAGE_KEYS = ("contentid", "originimgurl", "smallimageurl", "serialnum", "imgname", "cpyrhtDivCd")
GENERIC = re.compile(r"(카페|커피|coffee|cafe|roasters|로스터스|로스터리|본점|점)$", re.I)
GENERIC_PREFIX = re.compile(r"^(카페|cafe|coffee)\s+", re.I)
DAILY_LIMIT_CODE = "22"


class DailyLimit(RuntimeError):
    """The provider refused the call because the key's daily quota is used up."""


class BudgetReached(RuntimeError):
    """The next HTTP attempt would go over this run's --budget."""


def normalized(value):
    return "".join(c for c in (value or "").casefold() if c.isalnum())


def strip_generic(name):
    name = re.sub(r"\s*\(.*?\)\s*", " ", name or "").strip()
    return GENERIC_PREFIX.sub("", GENERIC.sub("", name).strip()).strip()


def name_match(place_name, title):
    """exact / contains / none. `contains` hits are review candidates, never accepted automatically."""
    a, b = normalized(place_name), normalized(title)
    if not a or not b:
        return "none"
    if a == b:
        return "exact"
    if a in b or b in a:
        return "contains"
    core = normalized(strip_generic(place_name))
    if len(core) >= 2 and len(b) >= 2 and (core == b or core in b or b in core):
        return "contains"
    return "none"


def pick(row, fields):
    return {key: row[key] for key in fields if key in row}


class Client:
    def __init__(self, key, sleep=0.2, http_get=None):
        self.key = unquote(key)
        self.sleep = sleep
        self.calls = 0
        self.budget = None  # set by run(); None = no limit
        self.http_get = http_get or self._get
        self._secrets = {self.key, quote(self.key, safe=""), quote_plus(self.key)}

    def scrub(self, text):
        text = str(text)
        for secret in self._secrets:
            if secret:
                text = text.replace(secret, "<KEY>")
        return text

    @staticmethod
    def _body_code(error):
        """returnReasonCode inside an HTTP error body: the gateway sends the quota refusal either as an XML
        envelope or (seen 2026-12-17) as JSON {"OpenAPI_ServiceResponse": {"cmmMsgHeader": {...}}}."""
        try:
            text = error.read().decode("utf-8", "replace")
        except Exception:  # noqa: BLE001
            return None
        try:
            header = json.loads(text).get("OpenAPI_ServiceResponse", {}).get("cmmMsgHeader", {})
            if header.get("returnReasonCode") is not None:
                return str(header["returnReasonCode"]).strip().lstrip("0")
        except (ValueError, AttributeError):
            pass
        try:
            decode_response(text, "")
        except TourApiError as inner:
            return str(inner.code).strip().lstrip("0") if inner.code is not None else None
        except Exception:  # noqa: BLE001
            return None
        return None

    @staticmethod
    def _get(url, timeout=30):
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.read()

    def page(self, op, **params):
        url = build_url(op, self.key, **params)
        last = None
        for attempt in range(3):
            if self.budget is not None and self.calls >= self.budget:
                raise BudgetReached(op)
            self.calls += 1
            try:
                data = decode_response(self.http_get(url), op)
                body = (data.get("response") or {}).get("body") or {}
                time.sleep(self.sleep)
                return items_of(data), int(body.get("totalCount") or 0)
            except TourApiError as error:
                if str(error.code).strip().lstrip("0") == DAILY_LIMIT_CODE:
                    raise DailyLimit(op) from None
                last = TourApiError(error.code, self.scrub(error.msg), op)
                if not error.transient:
                    raise last from None
            except urllib.error.HTTPError as error:
                if error.code == 429 or self._body_code(error) == DAILY_LIMIT_CODE:
                    raise DailyLimit(op) from None
                last = RuntimeError(self.scrub(f"HTTP {error.code}"))
                if error.code < 500:
                    raise last from None
            except Exception as error:  # noqa: BLE001 - URL/timeout errors; message scrubbed
                last = RuntimeError(self.scrub(f"{type(error).__name__}: {error}"))
            time.sleep(1.5 * 2 ** attempt)
        raise last


def probe(place, client):
    params = filters(region=place.get("legal_region"), district=place.get("legal_district"), cafe=False)
    cafe = place.get("sample_group") == "cafe" or place.get("category") == "cafe"
    out = {"place_id": place["id"], "name": place["name"], "city": place.get("city"), "category": place.get("category"),
           "sample_group": place.get("sample_group"), "hits": [], "candidates": [], "calls": 0, "error": None}
    start = client.calls
    try:
        hits, total = client.page("searchKeyword2", numOfRows=50, pageNo=1, keyword=place["name"].strip(), arrange="A", **params)
        out["search_total"] = total
        for hit in hits:
            try:
                distance = round(distance_m(float(hit["mapy"]), float(hit["mapx"]), place), 1)
            except (KeyError, ValueError, TypeError):
                distance = None
            out["hits"].append({**pick(hit, PLACE_KEYS), "distance_m": distance, "name_match": name_match(place["name"], hit.get("title"))})
        limit = 300 if cafe else 1500
        for row in out["hits"]:
            cid = str(row.get("contentid") or "")
            if row["name_match"] == "none" or row["distance_m"] is None or row["distance_m"] > limit or not cid.isdigit():
                continue
            candidate = {"contentid": cid, "distance_m": row["distance_m"], "name_match": row["name_match"], "images": []}
            common, _ = client.page("detailCommon2", contentId=cid, numOfRows=1, pageNo=1)
            if len(common) != 1 or str(common[0].get("contentid")) != cid:
                candidate["detail_error"] = "identity_mismatch"
                out["candidates"].append(candidate)
                continue
            candidate["common"] = pick(common[0], PLACE_KEYS + ("homepage", "tel", "zipcode"))
            images, count = client.page("detailImage2", contentId=cid, imageYN="Y", numOfRows=50, pageNo=1)
            candidate["images"] = [pick(image, IMAGE_KEYS) for image in images if str(image.get("contentid")) == cid]
            candidate["images_total"] = count
            candidate["licenses"] = dict(Counter((image.get("cpyrhtDivCd") or "-").strip() for image in candidate["images"]))
            out["candidates"].append(candidate)
    except (DailyLimit, BudgetReached):
        raise
    except TourApiError as error:
        out["error"] = {"kind": "TourApiError", "code": error.code, "msg": client.scrub(error.msg)[:120]}
    except Exception as error:  # noqa: BLE001
        out["error"] = {"kind": type(error).__name__, "msg": client.scrub(error)[:120]}
    out["calls"] = client.calls - start
    return out


def run(queue, output, client, budget, limit_places=0, only=None, exclude=None, log=print):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=True)
    results = output / "results.jsonl"
    done = set()
    if results.exists():
        for line in results.read_text(encoding="utf-8").splitlines():
            if line.strip():
                done.add(json.loads(line)["place_id"])
    pending = [p for p in queue if p["id"] not in done]
    if only:
        pending = [p for p in pending if p.get("sample_group") == only]
    if exclude:
        pending = [p for p in pending if p.get("sample_group") != exclude]
    if limit_places:
        pending = pending[:limit_places]
    log(f"queue {len(pending)} places (already done {len(done)}), budget {budget}")
    client.budget = budget
    stop, consecutive, started, count = "queue_exhausted", 0, time.time(), 0
    with results.open("a", encoding="utf-8") as handle:
        for place in pending:
            if client.calls + 3 > budget:
                stop = "budget"
                break
            try:
                record = probe(place, client)
            except BudgetReached:
                stop = "budget"  # not recorded: the place is retried on the next run
                break
            except DailyLimit:
                stop = "daily_limit"
                log("daily quota reached (resultCode 22); resume tomorrow with the same --output")
                break
            if record["error"]:
                consecutive += 1
                if consecutive >= 5:
                    stop = "errors"
                    log(f"stopped after 5 consecutive errors: {record['error']}")
                    break
                continue  # not recorded: the place is retried on the next run
            consecutive = 0
            record["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            count += 1
            if count % 50 == 0:
                log(f"{count} places, calls {client.calls}, {round(time.time() - started)}s")
    progress = {"finished_at": time.strftime("%Y-%m-%dT%H:%M:%S"), "places_this_run": count, "calls_this_run": client.calls,
                "stop_reason": stop, "remaining_in_queue": len(pending) - count, "seconds": round(time.time() - started)}
    (output / "progress.json").write_text(json.dumps(progress, ensure_ascii=False, indent=1), encoding="utf-8")
    log(json.dumps(progress, ensure_ascii=False))
    return progress


def load_queue(path):
    """JSON list, or the tab-separated form kept under deploy/ (header row: id name city category sample_group
    legal_region legal_district lat lng)."""
    path = Path(path)
    if path.suffix.lower() == ".tsv":
        with path.open(encoding="utf-8", newline="") as handle:
            rows = list(csv.DictReader(handle, delimiter="\t"))
        for row in rows:
            row["lat"], row["lng"] = float(row["lat"]), float(row["lng"])
            for key in ("legal_region", "legal_district"):
                row[key] = row.get(key) or None
        return rows
    return json.loads(path.read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--queue", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="Private folder outside version control")
    parser.add_argument("--budget", type=int, default=1000, help="HTTP attempts this run (the key allowed 1,000/day on 2026-12-17)")
    parser.add_argument("--limit-places", type=int, default=0)
    parser.add_argument("--only", default=None, help="sample_group to keep, e.g. cafe")
    parser.add_argument("--exclude", default=None, help="sample_group to skip, e.g. cafe")
    parser.add_argument("--sleep", type=float, default=0.2)
    args = parser.parse_args()
    key = environ.get("TOURAPI_KEY")
    if not key:
        parser.error("Set TOURAPI_KEY in the collector process")
    queue = load_queue(args.queue)
    if not queue or len({p["id"] for p in queue}) != len(queue):
        parser.error("Queue must list unique catalog places")
    run(queue, args.output, Client(key, args.sleep), args.budget, args.limit_places, args.only, args.exclude)


if __name__ == "__main__":
    main()
