"""Reviewed duplicate catalog records: one representative stays, the others are hidden.

OpenStreetMap often maps one venue twice (a node and a building/area outline). The
reviewed list in data/place_duplicates.json (A안, deploy/CATALOG_DUPLICATES_20261221.md;
second round deploy/CATALOG_DUPLICATES_20261228.md) names, per group, the representative
and the records to hide. Hidden records are never deleted: ``apply`` only sets
``active=0`` and moves listed photo rows.

* ``hidden_reason`` keeps hidden records out on every re-import (place_quality.exclusion_reason).
* ``canonical``/``aliases_of`` let saved places, likes and old links that still carry a
  hidden id resolve to the representative instead of disappearing.

Like REVIEWED_UNAVAILABLE, an entry applies only while the OSM name is unchanged, so a
renamed or reused object is not hidden by an outdated review.
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
from pathlib import Path
import sqlite3

MANIFEST = Path(__file__).parent / 'data/place_duplicates.json'
REASON = 'duplicate_of_reviewed_place'


@lru_cache(maxsize=1)
def _data():
    return json.loads(MANIFEST.read_text(encoding='utf-8'))


@lru_cache(maxsize=1)
def entries() -> dict[str, dict]:
    """Hidden source_url → entry with the hidden record and its representative."""
    result, by_id, reps = {}, {}, set()
    for group in _data()['groups']:
        rep = group['representative']
        reps.add(rep['id'])
        for hidden in group['hidden']:
            entry = {**hidden, 'representative': rep, 'group': group['key'], 'reason': REASON,
                     'review_source': group.get('review_source', _data()['review_source'])}
            if hidden['source_url'] in result or hidden['id'] in by_id:
                raise ValueError('Duplicate hidden place in place_duplicates.json')
            result[hidden['source_url']] = by_id[hidden['id']] = entry
    if reps & set(by_id):
        raise ValueError('A representative cannot itself be hidden')
    return result


@lru_cache(maxsize=1)
def _by_id() -> dict[str, dict]:
    return {entry['id']: entry for entry in entries().values()}


@lru_cache(maxsize=1)
def _aliases() -> dict[str, tuple[str, ...]]:
    result: dict[str, list[str]] = {}
    for entry in entries().values():
        result.setdefault(entry['representative']['id'], []).append(entry['id'])
    return {rep: tuple(sorted(ids)) for rep, ids in result.items()}


def hidden_reason(name, source_url):
    entry = entries().get(source_url)
    return REASON if entry and entry['name'] == name else None


def review_source(source_url):
    entry = entries().get(source_url)
    return entry['review_source'] if entry else None


_valid_cache: dict[tuple, frozenset] = {}


def _valid_ids() -> frozenset:
    """Hidden ids whose current catalog row still has the reviewed name and source.

    The same condition as hidden_reason: once OSM renames a hidden record, the review no
    longer applies, re-import reactivates it, and its id must stop redirecting. Cached per
    catalog file identity (path, inode, mtime, size), so a replaced snapshot is read again.
    """
    from .place_catalog import db_path
    path = db_path()
    try:
        st = path.stat()
    except OSError:
        return frozenset()
    key = (str(path), st.st_ino, st.st_mtime_ns, st.st_size, id(_by_id()))
    if key not in _valid_cache:
        wanted = _by_id()
        valid = set()
        try:
            conn = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
            try:
                ids = list(wanted)
                for start in range(0, len(ids), 400):
                    batch = ids[start:start + 400]
                    for pid, name, source in conn.execute(
                            f"SELECT id, name, source_url FROM places WHERE id IN ({','.join('?' * len(batch))})", batch):
                        if wanted[pid]['name'] == name and wanted[pid]['source_url'] == source:
                            valid.add(pid)
            finally:
                conn.close()
        except sqlite3.Error:
            valid = set()
        _valid_cache.clear()
        _valid_cache[key] = frozenset(valid)
    return _valid_cache[key]


def canonical(place_id) -> str:
    """The representative id for a hidden duplicate id, otherwise the id itself.

    Only while the review still applies to the current catalog row (same name and source).
    """
    pid = str(place_id)
    entry = _by_id().get(pid)
    return entry['representative']['id'] if entry and pid in _valid_ids() else pid


def canonical_ids(ids) -> list[str]:
    """Canonical ids in first-seen order without repeats."""
    return list(dict.fromkeys(canonical(pid) for pid in ids))


def aliases_of(place_id) -> tuple[str, ...]:
    """Hidden ids whose saved/liked records now belong to this representative."""
    aliases = _aliases().get(str(place_id), ())
    if not aliases:
        return ()
    valid = _valid_ids()
    return tuple(pid for pid in aliases if pid in valid)


def apply(conn):
    """Hide listed duplicates and move listed photos onto representatives. Idempotent.

    Returns {'hidden': [...ids], 'moved_photos': [(from, to, file_title)], 'skipped': [...]}.
    Hiding requires the stored name to match the review and the representative to be active.
    Photo rows move only when the representative has no row with the same file_title or url;
    only place_id (and, for reviewed KTO/manifest rows, the pinned review reference) changes.
    """
    from . import tourism_photos
    report = {'hidden': [], 'moved_photos': [], 'skipped': []}
    for entry in entries().values():
        rep = conn.execute('SELECT * FROM places WHERE id=?', (entry['representative']['id'],)).fetchone()
        row = conn.execute('SELECT * FROM places WHERE id=?', (entry['id'],)).fetchone()
        if row is None or rep is None or row['source_url'] != entry['source_url'] or row['name'] != entry['name'] \
                or rep['source_url'] != entry['representative']['source_url'] or not rep['active']:
            report['skipped'].append(entry['id'])
            continue
        for move in entry.get('move_photos', []):
            photo = conn.execute('SELECT * FROM catalog_photos WHERE place_id=? AND file_title=?',
                                 (row['id'], move['file_title'])).fetchone()
            if photo is None or photo['url'] != move['url'] or conn.execute(
                    'SELECT 1 FROM catalog_photos WHERE place_id=? AND (file_title=? OR url=?)',
                    (rep['id'], photo['file_title'], photo['url'])).fetchone():
                continue
            match_ref = photo['match_ref']
            if tourism_photos.is_tourism_row(photo):
                record = tourism_photos.reviewed_records().get((rep['id'], photo['url']))
                if record is None:
                    report['skipped'].append(f"{row['id']}:{photo['file_title']}")
                    continue
                expected = tourism_photos.public_row(record, rep)
                # The review must describe the same image, licence and credit as the stored row.
                if any(photo[k] != expected[k] for k in expected if k not in {'place_id', 'match_ref'}):
                    raise ValueError(f"Reviewed KTO record differs from stored photo {photo['file_title']}")
                match_ref = expected['match_ref']
            else:
                match_ref = _repinned_manifest_ref(match_ref, row, rep)
            conn.execute('UPDATE catalog_photos SET place_id=?, match_ref=? WHERE place_id=? AND file_title=?',
                         (rep['id'], match_ref, row['id'], photo['file_title']))
            report['moved_photos'].append((row['id'], rep['id'], photo['file_title']))
        if row['active']:
            conn.execute('UPDATE places SET active=0 WHERE id=?', (row['id'],))
            report['hidden'].append(row['id'])
    return report


def moved_photo_sources(conn):
    """[(hidden record, representative id, file titles)] for the photos apply() moved.

    The representative often has no wikidata or image tag of its own, so a photo re-import must
    look its moved photos up through the hidden record. A hidden record that was renamed is back
    in the catalog under its own id and is not listed.
    """
    result = []
    for entry in entries().values():
        titles = {move['file_title'] for move in entry.get('move_photos', [])}
        row = conn.execute('SELECT * FROM places WHERE id=? AND active=0', (entry['id'],)).fetchone() if titles else None
        if row and (row['name'], row['source_url']) == (entry['name'], entry['source_url']):
            result.append((dict(row), entry['representative']['id'], titles))
    return result


def _repinned_manifest_ref(match_ref, row, rep):
    """Reviewed manifest rows (scripts/stage_round2_photos) pin {'place', 'source'}: point them at
    the representative, as staging the re-pinned manifest entry would; other references stay."""
    try:
        ref = json.loads(match_ref)
    except ValueError:
        return match_ref
    if not isinstance(ref, dict) or ref.get('place') != row['id']:
        return match_ref
    ref.update(place=rep['id'], source=rep['source_url'] if ref.get('source') == row['source_url'] else ref.get('source'))
    return json.dumps(ref, ensure_ascii=False, sort_keys=True)


def main():
    from . import place_catalog
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--db', required=True, help='catalog COPY to change (never catalog/places.sqlite3)')
    args = ap.parse_args()
    target = Path(args.db).resolve()
    if target in {(place_catalog.ROOT / 'catalog/places.sqlite3').resolve(), Path(place_catalog.DEFAULT_DB).resolve()}:
        ap.error('Pass a catalog copy, not the shipped snapshot or storage DB')
    if not target.is_file():
        ap.error('Catalog copy not found')
    # Plain connection: place_catalog.connect would also add its storage-only index to the copy.
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            report = apply(conn)
    finally:
        conn.close()
    print(json.dumps({k: len(v) for k, v in report.items()}, ensure_ascii=False))
    if report['skipped']:
        print('skipped:', *report['skipped'])


if __name__ == '__main__':
    main()
