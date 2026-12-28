"""Promote individually reviewed KTO records onto existing places in a catalog copy."""

import argparse
from contextlib import closing
from datetime import date
from functools import lru_cache
import hashlib
from http.client import HTTPException
from io import BytesIO
import json
import logging
from pathlib import Path
import re
import sqlite3
import ssl
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit

from .photo_permissions import TYPE1, TYPE3
from .catalog_visitors import today

METHOD = "reviewed:kto"
log = logging.getLogger(__name__)
# Type 3 (출처표시 + 변경금지) photos are shown as the untouched original only: no
# resize/crop/pose overlay and no colour or form analysis. The review must record
# that none of those operations was granted.
LICENSES = {TYPE1: ("공공누리 제1유형", "Type1"), TYPE3: ("공공누리 제3유형", "Type3")}
DERIVATIVE = ("resize", "crop", "color_analysis", "form_analysis")
SOURCES = {
    "kor": "https://www.data.go.kr/data/15101578/openapi.do",
    "gallery": "https://www.data.go.kr/data/15101914/openapi.do",
}
MANIFEST = (
    Path(__file__).resolve().parents[1] / "deploy/data/reviewed_tourism_photos.json"
)
PLACE_FIELDS = ("id", "name", "source_url", "address", "lat", "lng")


def media_url(url):
    return bool(
        re.fullmatch(
            r"https://tong\.visitkorea\.or\.kr/cms/resource(?:_photo)?/[0-9]+/[\w.-]+\.(?:jpg|jpeg|png)",
            url or "",
            re.I,
        )
    )


def public_row(record, place):
    """Derive every public column from the reviewed image & pinned branch."""
    identity, image = record["place"], record["photo"]
    if any(identity[k] != place[k] for k in PLACE_FIELDS) or not place["active"]:
        raise ValueError("Catalog branch changed")
    provider, review = record["provider"], record["review"]
    if (
        provider not in SOURCES
        or review["status"] != "approved"
        or image["license_url"] not in LICENSES
    ):
        raise ValueError("Only approved Type 1 or Type 3 photos can enter this catalog")
    label, code = LICENSES[image["license_url"]]
    granted = review["permissions"]
    if image["license_url"] == TYPE3 and any(granted.get(k) is not False for k in DERIVATIVE):
        raise ValueError("Type 3 photos must record resize/crop/analysis as not permitted")
    if not media_url(image["url"]) or not re.fullmatch(
        r"[a-f0-9]{64}", image["sha256"]
    ):
        raise ValueError("Missing reviewed KTO image identity")
    if (
        not re.fullmatch(r"[\w-]+", image["provider_id"])
        or not str(record["provider_id"]).isdigit()
    ):
        raise ValueError("Missing provider ID")
    if not all(
        isinstance(review[k], str) and review[k].strip()
        for k in (
            "reviewer",
            "match_evidence",
            "rights_evidence",
            "subject_review",
            "credit_basis",
        )
    ):
        raise ValueError("Incomplete photo review")
    if (
        date.fromisoformat(review["checked_at"]) > today()
        or review["subject"] != "ground_level_space"
        or review["third_party_cleared"] is not True
        or image["width"] < 100
        or image["height"] < 100
        or not image["title"].strip()
        or not image["credit"].strip()
        or not all(granted.get(k) is True for k in ("display", "store"))
        or (
            image["license_url"] == TYPE1
            and not all(granted.get(k) is True for k in DERIVATIVE)
        )
    ):
        raise ValueError("Unverified rights, subject or media")
    if provider == "kor":
        hit = record["provider_place"]
        if (
            str(hit["contentid"]) != str(record["provider_id"])
            or not hit.get("title")
            or not hit.get("addr1")
            or not (33 <= float(hit["mapy"]) <= 39 and 124 <= float(hit["mapx"]) <= 132)
            or image["provider_original"].replace("http:", "https:", 1) != image["url"]
        ):
            raise ValueError("Unverified provider branch or original")
    if provider == "kor" and (
        image["operation"] not in ("detailCommon2", "detailImage2")
        or image["license_code"] != code
    ):
        raise ValueError("Missing image-specific KorService2 license")
    if provider == "gallery" and (
        image["operation"] != "galleryDetailList1" or not image.get("photographer")
    ):
        raise ValueError("Missing Photo Gallery detail/credit")
    return dict(
        place_id=place["id"],
        file_title=f"KTO:{provider}:{record['provider_id']}:{image['provider_id']}",
        url=image["url"],
        original_url=image["url"],
        source_url=SOURCES[provider],
        license=label,
        license_url=image["license_url"],
        attribution=image["credit"],
        description=image["title"],
        width=image["width"],
        height=image["height"],
        match_method=METHOD,
        match_ref=json.dumps(record, ensure_ascii=False, sort_keys=True),
        priority=90,
        fetched_at=review["checked_at"],
    )


def is_tourism_row(row):
    return row["match_method"] == METHOD or any(
        urlsplit(row[k]).hostname == "tong.visitkorea.or.kr"
        for k in ("url", "original_url")
    )


@lru_cache(maxsize=1)
def reviewed_records():
    try:
        rows = json.loads(MANIFEST.read_text(encoding="utf8"))
    except (OSError, ValueError) as exc:
        log.warning("KTO review manifest unavailable (%s); unverified KTO photos excluded", type(exc).__name__)
        return {}
    if not isinstance(rows, list):
        log.warning("KTO review manifest must be a list; unverified KTO photos excluded")
        return {}
    records = {}
    invalid = duplicates = 0
    for row in rows:
        try:
            pid, url = row["place"]["id"], row["photo"]["url"]
            public_row(row, {**row["place"], "active": True})
        except (TypeError, KeyError, ValueError, AttributeError, IndexError):
            invalid += 1
            continue
        if isinstance(pid, str) and isinstance(url, str):
            key = (pid, url)
            # Ambiguous duplicate reviews must not grant rights to either record.
            duplicates += key in records
            records[key] = None if key in records else row
        else:
            invalid += 1
    if invalid or duplicates:
        log.warning("KTO review manifest excluded invalid=%s duplicate=%s records", invalid, duplicates)
    return {key: row for key, row in records.items() if row is not None}


def verified(row, place):
    try:
        record = reviewed_records().get((row["place_id"], row["url"]))
        if record is None:
            return False
        expected = public_row(record, place)
        return all(row[k] == value for k, value in expected.items())
    except (KeyError, IndexError, TypeError, ValueError, AttributeError):
        return False


def transient(error):
    """Network trouble worth another try. A changed hash, a host off the allowlist or a 404 is not."""
    if isinstance(error, HTTPError):
        return error.code in (408, 425, 429) or error.code >= 500
    if isinstance(getattr(error, "reason", error), ssl.SSLCertVerificationError):
        return False  # a certificate that does not verify will not verify in eight seconds either
    # TimeoutError, URLError, ConnectionError and TLS read errors are all OSError.
    return isinstance(error, (OSError, HTTPException))


def retrying(read_image, attempts=4, pause=2.0, sleep=time.sleep):
    """Wrap read_image(url): retry transient failures, waiting pause, 2*pause, 4*pause ... seconds.

    apply() runs in one transaction, so a single timed-out download used to discard a whole
    run (2026-12-19: 403 records, read timeout). The last failure is re-raised unchanged.
    """
    if attempts < 1 or pause < 0:
        raise ValueError("attempts must be at least 1 and pause must not be negative")

    def read(url):
        for attempt in range(attempts):
            try:
                return read_image(url)
            except Exception as error:  # noqa: BLE001 - re-raised unless transient
                if attempt + 1 == attempts or not transient(error):
                    raise
                log.warning("KTO image download failed (%s); retry %s/%s", type(error).__name__, attempt + 1, attempts - 1)
                sleep(pause * 2 ** attempt)

    return read


def catalog_copy(database):
    from .place_catalog import DEFAULT_DB

    database = Path(database).resolve()
    if database in {
        (MANIFEST.parents[2] / "catalog/places.sqlite3").resolve(),
        Path(DEFAULT_DB).resolve(),
    }:
        raise ValueError("Pass a catalog copy")
    return database


def recredit(database, records, changes):
    """Rewrite only the credit line of reviewed photos already in a catalog copy.

    changes lists {place_id, file_title, before, after}: the credit now on screen and the one
    the review manifest already holds. A listed photo that is missing, whose manifest credit
    is not "after", or that differs from its review in anything but that one line stops the
    run, and nothing is written.
    """
    database = catalog_copy(database)
    listed = {(c["place_id"], c["file_title"]): c for c in changes}
    if len(listed) != len(changes):
        raise ValueError("Credit list names a photo twice")
    counts = {"recredited": 0, "unchanged": 0}
    with (
        closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True)) as conn,
        conn,
    ):
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN IMMEDIATE")
        for record in records:
            pid = record["place"]["id"]
            place = conn.execute("SELECT * FROM places WHERE id=?", (pid,)).fetchone()
            if not place:
                continue
            row = public_row(record, place)
            key = (pid, row["file_title"])
            if key not in listed:
                continue
            change = listed.pop(key)
            if row["attribution"] != change["after"]:
                raise ValueError("Manifest credit differs from the credit list")
            existing = conn.execute(
                "SELECT * FROM catalog_photos WHERE place_id=? AND file_title=?", key
            ).fetchone()
            if existing and dict(existing) == row:
                counts["unchanged"] += 1
                continue
            old = {**record, "photo": {**record["photo"], "credit": change["before"]}}
            if not existing or dict(existing) != public_row(old, place):
                raise ValueError("Photo differs in more than its credit; review replacement separately")
            conn.execute(
                "UPDATE catalog_photos SET attribution=?, match_ref=? WHERE place_id=? AND file_title=?",
                (row["attribution"], row["match_ref"], *key),
            )
            counts["recredited"] += 1
        if listed:
            raise ValueError("Credit list names a photo that is not in the review manifest")
    return counts


def apply(database, records, read_image):
    from PIL import Image
    from .place_editorial import official_photos_for

    database = catalog_copy(database)
    records = list(records)
    seen = set()
    for record in records:
        key = (record["place"]["id"], record["photo"]["url"])
        if key in seen:
            raise ValueError("Duplicate review")
        seen.add(key)
    counts = {"added": 0, "unchanged": 0, "existing_cover": 0}
    with (
        closing(sqlite3.connect(database.as_uri() + "?mode=rw", uri=True)) as conn,
        conn,
    ):
        conn.row_factory = sqlite3.Row
        conn.execute("BEGIN IMMEDIATE")
        for record in records:
            pid = record["place"]["id"]
            place = conn.execute("SELECT * FROM places WHERE id=?", (pid,)).fetchone()
            if not place:
                raise ValueError("Unknown catalog place")
            row = public_row(record, place)
            existing = conn.execute(
                "SELECT * FROM catalog_photos WHERE place_id=? AND file_title=?",
                (pid, row["file_title"]),
            ).fetchone()
            if existing:
                if dict(existing) != row:
                    raise ValueError(
                        "Existing photo changed; review replacement separately"
                    )
                counts["unchanged"] += 1
                continue
            if conn.execute(
                "SELECT 1 FROM catalog_photos WHERE place_id=? OR original_url=?",
                (pid, row["original_url"]),
            ).fetchone() or official_photos_for([pid]).get(pid):
                counts["existing_cover"] += 1
                continue
            raw = read_image(row["url"])
            if hashlib.sha256(raw).hexdigest() != record["photo"]["sha256"]:
                raise ValueError("Image bytes changed since review")
            with Image.open(BytesIO(raw)) as image:
                if image.size != (row["width"], row["height"]):
                    raise ValueError("Image size changed")
                image.verify()
            conn.execute(
                f"INSERT INTO catalog_photos ({','.join(row)}) VALUES ({','.join('?' for _ in row)})",
                tuple(row.values()),
            )
            counts["added"] += 1
    return counts


if __name__ == "__main__":
    from .catalog_visuals import read_photo

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True)
    parser.add_argument("--attempts", type=int, default=4, help="Download tries per image (waits 2s, 4s, 8s ... between tries)")
    parser.add_argument("--pause", type=float, default=2.0, help="Seconds before the first retry")
    parser.add_argument(
        "--reuse-downloads",
        action="store_true",
        help="Resumable run: keep downloaded images under storage/analysis-photos and reuse them next time "
        "(each is still checked against the reviewed SHA-256) instead of downloading them again",
    )
    parser.add_argument(
        "--recredit",
        metavar="JSON",
        help="Only rewrite credit lines: a JSON list of {place_id, file_title, before, after}. "
        "The manifest must already hold each 'after'; nothing is downloaded or added",
    )
    args = parser.parse_args()
    records = json.loads(MANIFEST.read_text(encoding="utf8"))
    if args.recredit:
        print(recredit(args.database, records, json.loads(Path(args.recredit).read_text(encoding="utf8"))))
    else:
        print(
            apply(
                args.database,
                records,
                retrying(lambda url: read_photo(url, use_cache=args.reuse_downloads), args.attempts, args.pause),
            )
        )
