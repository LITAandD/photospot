import copy
import json
from pathlib import Path
import shutil
import sqlite3

import pytest
from fastapi.testclient import TestClient

from api import photo_likes
from api.catalog_media import cover_thumbnail
from api.preview import app
from pipeline import catalog_visuals, tourism_photos
from pipeline.photo_permissions import TYPE1, TYPE3, allowed
from pipeline.tourism_codes import CAFE, filters, matches_filters
from tests.photo_review_fixture import kto_catalog  # noqa: F401
from scripts.export_catalog import export
from scripts.probe_tourism_photos import gallery, tourism


@pytest.mark.parametrize(
    "license_url",
    [
        TYPE3,
        "",
        "https://creativecommons.org/licenses/by-nd/4.0/",
        "https://creativecommons.org/licenses/by-nc/4.0/",
    ],
)
def test_existing_photos_block_analysis_and_stale_results(
    license_url, tmp_path, monkeypatch
):
    db = tmp_path / "test.sqlite3"
    photo = {
        "url": "https://upload.wikimedia.org/a.jpg",
        "original_url": "https://upload.wikimedia.org/full.jpg",
        "source_url": "https://commons.wikimedia.org/wiki/File:A",
        "license_url": TYPE1,
    }
    catalog_visuals.store("p", photo, {"color_temp": "warm"}, "fixture", db)
    blocked = {**photo, "license_url": license_url}
    assert not allowed(blocked, modify=True)
    assert allowed(blocked) == (
        license_url in {TYPE3, "https://creativecommons.org/licenses/by-nd/4.0/"}
    )
    assert cover_thumbnail(blocked) == (
        photo["url"] if "/by-nd/" in license_url else photo["original_url"]
    )
    assert not catalog_visuals.evidence_for(["p"], db, selected_photos={"p": [blocked]})
    with pytest.raises(ValueError):
        catalog_visuals.store("p", blocked, {"color_temp": "cool"}, "fixture", db)
    monkeypatch.setattr(
        catalog_visuals, "read_photo", lambda url: pytest.fail("read blocked photo")
    )
    assert not photo_likes.analyze_photo("p", blocked)
    photo_likes.ensure_evidence("p", blocked)
    assert not photo_likes._reviewed({"p": blocked}, [{"place_id": "p"}])


def test_unreviewed_cdn_image_is_rejected_before_network():
    with pytest.raises(ValueError, match="reviewed manifest"):
        catalog_visuals.read_photo("https://tong.visitkorea.or.kr/cms/resource/0/unknown.jpg")


def test_new_codes_and_matching_without_images():
    class Client:
        def page(self, op, **params):
            if op == "searchKeyword2":
                assert params["arrange"] == "A"
            if op == "detailImage2":
                return [], 0
            return [
                {
                    "contentid": "123",
                    "title": "카페 지점",
                    "mapy": "37.5",
                    "mapx": "127.0",
                }
            ], 1

    assert filters(region=51, district=150, cafe=True) == {
        **CAFE,
        "lDongRegnCd": "51",
        "lDongSignguCd": "150",
    }
    assert not matches_filters({**CAFE, "lclsSystm3": "FD050200"}, CAFE)
    hit = tourism({"name": "카페 지점", "lat": 37.5, "lng": 127.0}, Client())["hits"][0]
    assert hit["common"]["contentid"] == "123" and hit["images"] == []


def test_gallery_title_groups_do_not_confirm_a_branch():
    class Client:
        def page(self, op, **params):
            if op == "gallerySearchList1":
                return [
                    {"galTitle": "다른 장소"},
                    {"galTitle": "경포대"},
                    {"galTitle": "경포대"},
                ], 3
            assert op == "galleryDetailList1" and params["title"] == "경포대"
            return [
                {"galContentId": "1", "galTitle": "경포대", "galPhotographer": "촬영자"}
            ], 1

    rows = gallery({"name": "경포대"}, Client())["hits"]
    assert len(rows) == 2 and len(rows[1]["images"]) == 1 and "approved" not in rows[1]


def test_export_and_public_preview_require_the_reviewed_record(kto_catalog, tmp_path, monkeypatch):
    from pipeline.catalog_photos import photos_for

    source, _, records, _, _ = kto_catalog
    record = records[0]
    pid = record["place"]["id"]
    with sqlite3.connect(source) as conn:
        conn.row_factory = sqlite3.Row
        place = conn.execute("SELECT * FROM places WHERE id=?", (pid,)).fetchone()
        public = tourism_photos.public_row(record, place)

        def insert(row):
            conn.execute(
                f"INSERT INTO catalog_photos ({','.join(row)}) VALUES ({','.join('?' for _ in row)})",
                tuple(row.values()),
            )

        staged = conn.execute("SELECT * FROM catalog_photos WHERE place_id=? AND file_title=?",
                              (pid, public["file_title"])).fetchone()
        assert staged and dict(staged) == public
        insert(
            {
                **public,
                "file_title": "unreviewed",
                "url": public["url"] + "?different",
                "match_ref": "{}",
            }
        )
        insert(
            {
                **public,
                "file_title": "unknown",
                "match_method": "accidental-direct-link",
                "license_url": "",
            }
        )
    assert [p["url"] for p in photos_for([pid], source)[pid]] == [public["url"]]
    out = tmp_path / "public.sqlite3"
    export(out, manifest=False)
    with sqlite3.connect(out) as conn:
        assert conn.execute(
            "SELECT file_title FROM catalog_photos WHERE place_id=?", (pid,)
        ).fetchall() == [(public["file_title"],)]
    monkeypatch.setenv("PLACE_CATALOG_DB", str(out))
    with TestClient(app) as client:
        response = client.get(
            f"/preview/browse/{pid}",
            params={"city": "gangneung", "visit_date": "2026-11-16"},
        )
        assert response.status_code == 200
        photo = response.json()["cover_photo"]
        assert (
            photo["url"],
            photo["attribution"],
            photo["source_url"],
            photo["license_url"],
        ) == tuple(
            public[k] for k in ("url", "attribution", "source_url", "license_url")
        )
    assert (
        tourism_photos.apply(
            source, [record], lambda _: pytest.fail("duplicate fetched")
        )["unchanged"]
        == 1
    )
    changed = copy.deepcopy(record)
    changed["photo"]["credit"] = "다른 표기"
    with pytest.raises(ValueError):
        tourism_photos.apply(source, [changed], lambda _: b"")
    with sqlite3.connect(source) as conn:
        conn.execute(
            "UPDATE catalog_photos SET file_title='prior' WHERE file_title=?",
            (public["file_title"],),
        )
    assert (
        tourism_photos.apply(
            source, [record], lambda _: pytest.fail("existing cover fetched")
        )["existing_cover"]
        == 1
    )


def test_postgres_queue_and_historical_aggregation_filter_existing_licenses():
    # Execute the actual queue SQL against equivalent rows; PostgreSQL-only ::text is removed for SQLite.
    from contextlib import contextmanager
    from pipeline.db import fetch_pending_photos, load_spot_results

    conn = sqlite3.connect(":memory:")
    conn.executescript("""CREATE TABLE photos(id,spot_id,source,storage_path,license,analyzed_at,created_at,time_slot,season,labels);
        CREATE TABLE external_media(spot_id,media_id,labels);
        INSERT INTO photos VALUES ('ok','s','tourapi','1','kogl_type1',NULL,1,NULL,NULL,NULL),
        ('nd','s','tourapi','3','kogl_type3',NULL,2,NULL,NULL,NULL),
        ('unknown','s','tourapi','x',NULL,NULL,3,NULL,NULL,NULL);""")

    class Adapter:
        @contextmanager
        def cursor(self):
            yield self

        def execute(self, sql, params):
            self.result = conn.execute(
                sql.replace("::text", "").replace("%s", "?"), params
            )

        def fetchall(self):
            return self.result.fetchall()

    for force in (False, True):
        assert [x["id"] for x in fetch_pending_photos(Adapter(), "s", force)] == ["ok"]
    conn.execute(
        "UPDATE photos SET analyzed_at='before', labels='old result' WHERE id!='ok'"
    )
    assert load_spot_results(Adapter(), "s") == []


def test_commons_rollout_preserves_occupied_places_and_checks_branch(tmp_path):
    from scripts.apply_reviewed_photos_20261113 import MANIFEST, apply

    db = tmp_path / "catalog.sqlite3"
    shutil.copyfile(Path(__file__).resolve().parents[1] / "catalog/places.sqlite3", db)
    first, second = json.loads(MANIFEST.read_text(encoding="utf8"))
    with sqlite3.connect(db) as conn:
        conn.execute("UPDATE catalog_photos SET file_title='prior', url='https://example.org/prior' WHERE place_id=?",
                     (first["place_id"],))
        conn.execute("DELETE FROM catalog_photos WHERE place_id=?", (second["place_id"],))
    assert apply(db) == 1
    assert apply(db) == 0
    with sqlite3.connect(db) as conn:
        assert conn.execute("SELECT file_title, url FROM catalog_photos WHERE place_id=?", (first["place_id"],)).fetchall() == [
            ("prior", "https://example.org/prior")]
        conn.execute("UPDATE places SET tags='{}' WHERE id=?", (second["place_id"],))
    with pytest.raises(ValueError, match="Wikidata identity"):
        apply(db)


def test_type3_records_are_published_as_untouched_originals(kto_catalog):
    from pipeline.catalog_photos import photos_for

    source, _, records, _, raw = kto_catalog
    record = copy.deepcopy(records[1])
    record["photo"].update(
        url=record["photo"]["url"].replace(".jpg", "-type3.jpg"),
        provider_original=record["photo"]["provider_original"].replace(".jpg", "-type3.jpg"),
        provider_id=record["photo"]["provider_id"] + "3",
        license_url=TYPE3,
        license_code="Type3",
    )
    record["review"]["permissions"].update(
        resize=False, crop=False, color_analysis=False, form_analysis=False
    )
    pid = record["place"]["id"]
    with sqlite3.connect(source) as conn:
        conn.row_factory = sqlite3.Row
        conn.execute("DELETE FROM catalog_photos WHERE place_id=?", (pid,))
        place = conn.execute("SELECT * FROM places WHERE id=?", (pid,)).fetchone()
        row = tourism_photos.public_row(record, place)
    assert (row["license"], row["license_url"]) == ("공공누리 제3유형", TYPE3)
    assert allowed(row) and not allowed(row, modify=True)
    assert cover_thumbnail({**row, "original_url": row["url"]}) == row["url"]
    for granted in ("resize", "crop", "color_analysis", "form_analysis"):
        loose = copy.deepcopy(record)
        loose["review"]["permissions"][granted] = True
        with pytest.raises(ValueError, match="Type 3"):
            tourism_photos.public_row(loose, place)
    mismatch = copy.deepcopy(record)
    mismatch["photo"]["license_code"] = "Type1"
    with pytest.raises(ValueError):
        tourism_photos.public_row(mismatch, place)
    tourism_photos.MANIFEST.write_text(json.dumps(records + [record]), encoding="utf-8")
    tourism_photos.reviewed_records.cache_clear()
    assert tourism_photos.apply(source, [record], lambda _: raw)["added"] == 1
    published = photos_for([pid], source)[pid]
    assert [(p["url"], p["license"]) for p in published] == [(row["url"], "공공누리 제3유형")]


def test_media_url_accepts_both_kto_cms_folders():
    assert tourism_photos.media_url("https://tong.visitkorea.or.kr/cms/resource/33/4119533_image2_1.jpg")
    assert tourism_photos.media_url("https://tong.visitkorea.or.kr/cms/resource_photo/22/4127222_image2_1.jpg")
    assert not tourism_photos.media_url("https://tong.visitkorea.or.kr/cms/other/22/x.jpg")
    assert not tourism_photos.media_url("http://tong.visitkorea.or.kr/cms/resource_photo/22/x.jpg")


def test_download_retry_waits_longer_each_time_then_surfaces_the_last_error():
    from urllib.error import HTTPError, URLError

    calls, waits = [], []

    def flaky(url):
        calls.append(url)
        if len(calls) < 3:
            raise TimeoutError("The read operation timed out")
        return b"image"

    read = tourism_photos.retrying(flaky, attempts=4, pause=2.0, sleep=waits.append)
    assert read("u") == b"image"
    assert (len(calls), waits) == (3, [2.0, 4.0])

    calls.clear(), waits.clear()

    def down(url):
        calls.append(url)
        raise URLError("unreachable")

    with pytest.raises(URLError):
        tourism_photos.retrying(down, attempts=3, pause=1.0, sleep=waits.append)("u")
    assert (len(calls), waits) == (3, [1.0, 2.0])

    # A changed image, an unreviewed host or a missing file will not heal by waiting.
    for permanent in (
        ValueError("KTO image changed since review"),
        HTTPError("u", 404, "Not Found", None, None),
    ):
        calls.clear(), waits.clear()

        def refuse(url, error=permanent):
            calls.append(url)
            raise error

        with pytest.raises(type(permanent)):
            tourism_photos.retrying(refuse, sleep=waits.append)("u")
        assert (len(calls), waits) == (1, [])
    assert tourism_photos.transient(HTTPError("u", 503, "Busy", None, None))
    assert tourism_photos.transient(HTTPError("u", 429, "Slow down", None, None))
    import ssl

    assert not tourism_photos.transient(URLError(ssl.SSLCertVerificationError("certificate verify failed")))
    with pytest.raises(ValueError):
        tourism_photos.retrying(flaky, pause=-1)
    with pytest.raises(ValueError):
        tourism_photos.retrying(flaky, attempts=0)


def test_one_timed_out_download_no_longer_discards_the_whole_run(kto_catalog):
    source, _, records, _, raw = kto_catalog
    pid = records[0]["place"]["id"]
    with sqlite3.connect(source) as conn:
        conn.execute("DELETE FROM catalog_photos WHERE place_id=?", (pid,))
    attempts = []

    def read(url):
        attempts.append(url)
        if len(attempts) == 1:
            raise TimeoutError("The read operation timed out")
        return raw

    # Without the wrapper the first timeout aborts the transaction and nothing is added.
    with pytest.raises(TimeoutError):
        tourism_photos.apply(source, records, read)
    with sqlite3.connect(source) as conn:
        assert not conn.execute("SELECT 1 FROM catalog_photos WHERE place_id=?", (pid,)).fetchone()
    attempts.clear()
    counts = tourism_photos.apply(source, records, tourism_photos.retrying(read, sleep=lambda _: None))
    assert counts["added"] == 1 and len(attempts) == 2
    # The reviewed SHA-256 is still enforced on whatever the retry returns.
    with sqlite3.connect(source) as conn:
        conn.execute("DELETE FROM catalog_photos WHERE place_id=?", (pid,))
    with pytest.raises(ValueError, match="changed since review"):
        tourism_photos.apply(source, records, tourism_photos.retrying(lambda _: raw + b"x", sleep=lambda _: None))


def test_recredit_rewrites_only_the_credit_line_and_keeps_the_photo_published(kto_catalog):
    source, manifest, records, _, _ = kto_catalog
    place_id = records[0]["place"]["id"]
    with sqlite3.connect(source) as conn:
        conn.row_factory = sqlite3.Row
        place = conn.execute("SELECT * FROM places WHERE id=?", (place_id,)).fetchone()
        before_rows = [tuple(r) for r in conn.execute("SELECT * FROM catalog_photos ORDER BY rowid")]
    title = tourism_photos.public_row(records[0], place)["file_title"]
    fixed = copy.deepcopy(records)
    fixed[0]["photo"]["credit"] = "Fixture provider · © Fixture City Hall"
    change = dict(place_id=place_id, file_title=title, before="Fixture provider", after=fixed[0]["photo"]["credit"])
    published = [change]

    # The working catalog itself is refused, like apply(): only a copy is edited.
    from pipeline.place_catalog import DEFAULT_DB
    with pytest.raises(ValueError, match="catalog copy"):
        tourism_photos.recredit(DEFAULT_DB, fixed, published)
    # A wrong "before" or "after", a second changed field, a photo missing from the manifest,
    # or a photo listed twice writes nothing.
    with pytest.raises(ValueError, match="more than its credit"):
        tourism_photos.recredit(source, fixed, [{**change, "before": "Someone else"}])
    with pytest.raises(ValueError, match="differs from the credit list"):
        tourism_photos.recredit(source, fixed, [{**change, "after": "Fixture provider · © Another office"}])
    with pytest.raises(ValueError, match="differs from the credit list"):
        tourism_photos.recredit(source, records, published)
    wider = copy.deepcopy(fixed)
    wider[0]["photo"]["title"] = "Another title"
    with pytest.raises(ValueError, match="more than its credit"):
        tourism_photos.recredit(source, wider, published)
    with pytest.raises(ValueError, match="not in the review manifest"):
        tourism_photos.recredit(source, fixed, [change, {**change, "file_title": "KTO:kor:0:0"}])
    with pytest.raises(ValueError, match="twice"):
        tourism_photos.recredit(source, fixed, [change, change])
    # A later bad entry undoes the earlier good one: the list is applied whole or not at all.
    other_id = records[1]["place"]["id"]
    with sqlite3.connect(source) as conn:
        conn.row_factory = sqlite3.Row
        other = conn.execute("SELECT * FROM places WHERE id=?", (other_id,)).fetchone()
    both = copy.deepcopy(fixed)
    both[1]["photo"]["credit"] = "Fixture provider · © Fixture County"
    second = dict(place_id=other_id, file_title=tourism_photos.public_row(records[1], other)["file_title"],
                  before="Not what is published", after=both[1]["photo"]["credit"])
    with pytest.raises(ValueError, match="more than its credit"):
        tourism_photos.recredit(source, both, [change, second])
    with sqlite3.connect(source) as conn:
        assert [tuple(r) for r in conn.execute("SELECT * FROM catalog_photos ORDER BY rowid")] == before_rows

    assert tourism_photos.recredit(source, fixed, published) == {"recredited": 1, "unchanged": 0}
    assert tourism_photos.recredit(source, fixed, published) == {"recredited": 0, "unchanged": 1}
    with sqlite3.connect(source) as conn:
        conn.row_factory = sqlite3.Row
        after_rows = [dict(r) for r in conn.execute("SELECT * FROM catalog_photos ORDER BY rowid")]
    changed = [(dict(zip(after_rows[0], old)), new) for old, new in zip(before_rows, after_rows) if tuple(new.values()) != old]
    assert len(changed) == 1 and len(after_rows) == len(before_rows)
    old, new = changed[0]
    assert {k for k in new if new[k] != old[k]} == {"attribution", "match_ref"}
    assert new["attribution"] == "Fixture provider · © Fixture City Hall"

    # The photo stays public only while the manifest and the row agree.
    row = next(r for r in after_rows if r["place_id"] == place_id and r["file_title"] == title)
    assert not tourism_photos.verified(row, place)
    manifest.write_text(json.dumps(fixed), encoding="utf-8")
    tourism_photos.reviewed_records.cache_clear()
    assert tourism_photos.verified(row, place)
    assert tourism_photos.apply(source, fixed, lambda url: pytest.fail("no download expected"))["added"] == 0
