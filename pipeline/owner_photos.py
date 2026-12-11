"""Import space photos submitted by a place's own operator under a file-specific grant.

Each entry pins the exact catalog branch, the submission form by reference number only
(no personal data is stored here), the name to credit on screen, and the operations the
submitter granted for this one file. Files live in catalog/photos/owner/ and are served
from the app's own origin, so nothing is fetched from a third party at runtime.
A file is either fully modifiable (resize, crop, colour/form analysis all granted) or
shown untouched (none granted); partial grants are refused so the public licence label
stays truthful.
"""
from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
import re

from . import place_catalog as catalog
from .catalog_photos import initialize
from .catalog_visitors import today as kst_today
from .naver_photos import valid_branch
from .photo_permissions import OWNER as LICENSE_URL

MANIFEST = Path(__file__).with_name('data') / 'owner_photos.json'
METHOD = 'licensed:owner'
PHOTO_DIR = catalog.ROOT / 'catalog' / 'photos' / 'owner'
POLICY_PAGE = catalog.ROOT / 'app' / 'public' / 'policies' / 'owner-photos.html'
PUBLIC_BASE = 'https://photospot.litaandd.com'
ROLES = {'photographer', 'rights_holder', 'delegated_operator'}
DISPLAY = ('app_display', 'web_display', 'storage')
DERIVATIVE = ('resize', 'crop', 'color_analysis', 'form_analysis')
FILE_NAME = re.compile(r'[a-f0-9]{32}\.(?:jpg|png|webp)')
MAX_BYTES = 400 * 1024
LABELS = {True: '운영자 제공', False: '운영자 제공 · 변경 금지'}


def photo_url(file_name):
    return f'{PUBLIC_BASE}/preview/photos/owner/{file_name}'


def checked_file(photo, photo_dir):
    from PIL import Image
    name = photo['file']
    if not FILE_NAME.fullmatch(name):
        raise ValueError('Owner photo file must be named by its SHA-256 prefix')
    path = Path(photo_dir) / name
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        raise ValueError('Owner photo file missing or over the size limit: ' + name)
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest()[:32] != path.stem:
        raise ValueError('Owner photo bytes changed since review: ' + name)
    with Image.open(path) as image:
        image.verify()
    with Image.open(path) as image:
        if image.size != (photo['width'], photo['height']) or min(image.size) < 100:
            raise ValueError('Owner photo size does not match the review: ' + name)
    return name


def granted_operations(photo):
    grants = photo['permissions']
    if any(grants.get(k) not in (True, False) for k in DISPLAY + DERIVATIVE):
        raise ValueError('Every operation must be recorded as granted or refused')
    if not all(grants[k] for k in DISPLAY):
        raise ValueError('App and web display plus storage must be granted')
    derived = {grants[k] for k in DERIVATIVE}
    if len(derived) != 1:
        raise ValueError('Resize, crop and analysis must be granted together or refused together')
    return derived.pop()


def apply(path=None, manifest=MANIFEST, photo_dir=PHOTO_DIR):
    entries = json.loads(Path(manifest).read_text(encoding='utf-8'))['places']
    if entries and not POLICY_PAGE.is_file():
        raise ValueError('Publish the owner photo terms page before importing owner photos')
    prepared = []
    with catalog.connect(path) as conn:
        for entry in entries:
            row = conn.execute('SELECT * FROM places WHERE id=? AND active=1', (entry['place_id'],)).fetchone()
            if row is None or row['source_url'] != entry['place_source'] or not valid_branch(dict(row), entry):
                raise ValueError('Unmatched photo branch: ' + entry['name'])
            if date.fromisoformat(entry['reviewed_at']) > kst_today():
                raise ValueError('Future photo review')
            submission = entry['submission']
            if (submission['role'] not in ROLES or not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{3,39}', submission['reference'])
                    or date.fromisoformat(submission['received']) > kst_today()
                    or not submission['authority_review'].strip()):
                raise ValueError('Submission reference, role, date and authority review are required')
            if not entry['author'].strip() or not entry['address'].strip():
                raise ValueError('Missing credit name or address')
            for index, photo in enumerate(entry['photos']):
                modifiable = granted_operations(photo)
                name = checked_file(photo, photo_dir)
                if not photo['description'].strip() or not photo['spatial_review'].strip():
                    raise ValueError('Unreviewed space photo: ' + name)
                prepared.append((row['id'], 'Owner:' + path_stem(name)[:24], photo_url(name), photo_url(name),
                    LICENSE_URL, LABELS[modifiable], LICENSE_URL, entry['author'], photo['description'],
                    photo['width'], photo['height'], METHOD,
                    json.dumps({k: v for k, v in entry.items() if k != 'photos'}, ensure_ascii=False),
                    5 + index, datetime.now(timezone.utc).isoformat()))
        initialize(conn)
        conn.execute('DELETE FROM catalog_photos WHERE match_method=?', (METHOD,))
        conn.executemany('INSERT INTO catalog_photos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)', prepared)
    return {'places': len({r[0] for r in prepared}), 'photos': len(prepared)}


def path_stem(name):
    return name.rsplit('.', 1)[0]


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description='운영자 제출 사진 검수 명단을 카탈로그 사본에 반입한다.')
    parser.add_argument('--database', required=True, help='catalog/places.sqlite3의 사본 경로 (원본·기본 DB에는 적용하지 않음)')
    args = parser.parse_args()
    print(json.dumps(apply(args.database), ensure_ascii=False))
