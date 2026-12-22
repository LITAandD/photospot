"""Explicit local photo analysis. No request-time downloads or guessed space tags."""
import argparse
from datetime import datetime, timezone
from io import BytesIO
import json
import hashlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import urllib.request
from urllib.parse import urlsplit, urlunsplit, quote, unquote

from PIL import Image
from .photo_permissions import allowed
from . import place_catalog as catalog
from .catalog_photos import photos_for, photo_counts_for, UA

REVIEWS = {r['place_id']: r for r in json.loads((Path(__file__).parent / 'data/catalog_photo_reviews.json').read_text(encoding='utf-8'))}


def reviewed_evidence(row):
    result = {**dict(row), 'attributes': json.loads(row['attributes'])}
    review = REVIEWS.get(row['place_id'])
    if review and (review['photo_url'], review['source_url']) == (row['photo_url'], row['source_url']):
        if not review['scene_usable']:
            return None
        result['attributes'].pop('form', None)
        if review['form']:
            result['attributes']['form'] = review['form']
        result['method'] = f"사진 색조 통계 + 대표 사진 형태 검토 ({review['checked_at']})"
    elif 'photo-geometry-' in row['method']:
        # CV contours produce review candidates, not final semantic building tags.
        result['attributes'].pop('form', None)
    return result


def initialize(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS catalog_visuals (
        place_id TEXT PRIMARY KEY, photo_url TEXT NOT NULL, source_url TEXT NOT NULL,
        attributes TEXT NOT NULL, method TEXT NOT NULL, checked_at TEXT NOT NULL)''')


def evidence_for(ids, path=None, *, selected_photos=None, diagnostics=None):
    ids = list(ids)
    if not ids: return {}
    current = photos_for(ids, path) if selected_photos is None else selected_photos
    result = {}
    if diagnostics is not None:
        diagnostics.update({pid: 'analysis_pending' if current.get(pid) else 'no_photo' for pid in ids})
    # All places need a reason, but only places with a current photo need a DB lookup.
    eligible = {pid: [p for p in (photos[:1] if selected_photos is not None else photos) if allowed(p, modify=True)]
                for pid, photos in current.items()}
    if diagnostics is not None:
        diagnostics.update({pid: 'license_restricted' for pid in ids if current.get(pid) and not eligible.get(pid)})
    ids = [pid for pid in ids if eligible.get(pid)]
    if not ids: return result
    with catalog.connect(path) as conn:
        initialize(conn)
        for start in range(0, len(ids), 400):
            batch = ids[start:start+400]
            for row in conn.execute(f"SELECT * FROM catalog_visuals WHERE place_id IN ({','.join('?' for _ in batch)})", batch):
                if any((p['url'], p.get('source_url')) == (row['photo_url'], row['source_url'])
                       for p in eligible[row['place_id']]):
                    observed = reviewed_evidence(row)
                    if observed:
                        result[row['place_id']] = observed
                    if diagnostics is not None:
                        diagnostics[row['place_id']] = 'ready' if observed else 'review_required'
                elif diagnostics is not None:
                    diagnostics[row['place_id']] = 'cover_mismatch'
    return result


def store(place_id, photo, attributes, method, path=None):
    if not allowed(photo, modify=True):
        raise ValueError('Photo license does not allow analysis')
    from .vision import ENUMS
    choices = {**ENUMS, 'form': ['linear', 'curved', 'organic', 'volumetric'],
               'setting': ['indoor', 'outdoor', 'mixed'],
               'color_temp': ['warm','neutral','cool'], 'brightness': ['bright_soft','mid','high_contrast'],
               'saturation': ['muted','mid','vivid']}
    if not attributes or any(k not in choices or v not in choices[k] for k,v in attributes.items()):
        raise ValueError('Invalid photo attributes')
    with catalog.connect(path) as conn:
        initialize(conn)
        conn.execute('INSERT OR REPLACE INTO catalog_visuals VALUES (?,?,?,?,?,?)',
            (place_id, photo['url'], photo['source_url'], json.dumps(attributes), method, datetime.now(timezone.utc).isoformat()))


def color_attributes(image):
    # These are whole-image color observations, not lighting/people/space inference.
    from .color import load_rgb, analyze_pixels, classify_color_temp, classify_brightness, classify_saturation
    from .config import PipelineConfig
    # Color classification does not consume clustered palettes. Keep the public
    # serverless runtime independent of the offline pipeline's scipy/sklearn stack.
    cfg = PipelineConfig(analysis_max_side=192, palette_k=0)
    stats = analyze_pixels(load_rgb(image, cfg.analysis_max_side), None, cfg)
    return {'color_temp': classify_color_temp(stats,cfg.colors), 'brightness': classify_brightness(stats,cfg.colors),
            'saturation': classify_saturation(stats,cfg.colors)}


def read_photo(url, *, use_cache=True):
    import os
    import tempfile
    hosts = {'upload.wikimedia.org','thumb.wikimedia.org','cafe24.poxo.com','image.istarbucks.co.kr',
             'postfiles.pstatic.net', 'blogfiles.pstatic.net', 'www.visitbusan.net', 'tong.visitkorea.or.kr',
             'archive.visitseoul.net'}
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.hostname not in hosts or parsed.port not in (None, 443) or parsed.username:
        raise ValueError('Unsupported image host')
    root = Path(tempfile.gettempdir()) / 'photospot' if os.environ.get('VERCEL') == '1' else catalog.ROOT / 'storage'
    cache = root / 'analysis-photos' / (hashlib.sha256(url.encode()).hexdigest() + '.img')
    expected_hash = None
    if parsed.hostname == 'tong.visitkorea.or.kr':
        from .tourism_photos import reviewed_records
        expected_hash = next((r['photo']['sha256'] for (_, src), r in reviewed_records().items() if src == url), None)
        if not expected_hash:
            raise ValueError('KTO image is not in the reviewed manifest')
    if use_cache and cache.exists():
        data = cache.read_bytes()
        if not expected_hash or hashlib.sha256(data).hexdigest() == expected_hash:
            return data
    # Some licensed Naver paths contain Korean characters; retain the catalog
    # identity, percent-encode only the HTTP transport URL (do not double-encode).
    request_url = urlunsplit((parsed.scheme, parsed.netloc, quote(parsed.path, safe='/%:@'),
                             quote(parsed.query, safe='=&%:+/?@'), ''))
    req = urllib.request.Request(request_url, headers={'User-Agent': UA})
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            return None
    # These catalog URLs point straight to public images. Fail closed on redirects
    # instead of contacting an untrusted redirect target before checking its host.
    with urllib.request.build_opener(NoRedirect).open(req, timeout=8) as response:
        data = response.read(12*1024*1024+1)
    if len(data)>12*1024*1024:
        raise ValueError('Image too large')
    with Image.open(BytesIO(data)) as image:
        if image.width * image.height > 30_000_000:
            raise ValueError('Image dimensions too large')
        image.verify()
    if expected_hash and hashlib.sha256(data).hexdigest() != expected_hash:
        raise ValueError('KTO image changed since review')
    if use_cache:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(data)
    return data


def analyze(limit=200, workers=2):
    from .cafe_photos import reviewed
    from .catalog_geometry import analyze_geometry, METHOD
    reviewed_attrs={entry['place_id']:entry for entry in reviewed()}
    with catalog.connect() as conn:
        rows = conn.execute("SELECT id FROM places WHERE active=1 ORDER BY category='cafe' DESC, row_id").fetchall()
    counts = photo_counts_for(r['id'] for r in rows)
    ids = [r['id'] for r in rows if counts.get(r['id'])]
    prior, current = evidence_for(ids), photos_for(ids)
    # 분석한 사진이 더 이상 대표사진이 아니면(대표 교체) 다시 분석한다. evidence_for의 '대표사진만' 규칙은 그대로다.
    pending = [pid for pid in ids if current.get(pid) and allowed(current[pid][0], modify=True)
               and (METHOD not in prior.get(pid, {}).get('method', '') or prior[pid]['photo_url'] != current[pid][0]['url'])][:limit]
    def process(pid):
        photo = current[pid][0]
        manual=reviewed_attrs.get(pid)
        try:
            data = read_photo(photo['url'])
            with Image.open(BytesIO(data)) as image:
                previous = prior.get(pid, {})
                attrs = dict(previous['attributes']) if previous.get('photo_url') == photo['url'] else color_attributes(image)
                attrs.update(analyze_geometry(image))
            manual=reviewed_attrs.get(pid)
            # Observations are tied to this exact image, never to a brand or category.
            method=f'사진 색조 통계 · 윤곽 자동 추정 ({METHOD})'
            if manual and unquote(photo['source_url']).split('/wiki/')[-1].replace('_',' ') == manual['file']:
                attrs.update(manual.get('attributes', {}))
                if manual.get('attributes'): method+=' + 공간 특징 사진 검토'
            return pid, photo, attrs, method, None
        except Exception as error:
            return pid, photo, {}, '', type(error).__name__
    done, failed = 0, 0
    with ThreadPoolExecutor(max_workers=max(1, min(workers, 4))) as executor:
        for pid, photo, attrs, method, error in executor.map(process, pending):
            if error:
                failed += 1
                print(f'{pid}: {error}', flush=True)
            else:
                store(pid, photo, attrs, method)
                done += 1
            if (done + failed) % 25 == 0:
                print(f'Analyzed {done}, unavailable {failed}, total {len(pending)}', flush=True)
    return {'analyzed':done,'unavailable':failed,'existing':len(prior)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=200)
    parser.add_argument('--workers', type=int, default=2)
    args = parser.parse_args()
    print(json.dumps(analyze(args.limit, args.workers)))
