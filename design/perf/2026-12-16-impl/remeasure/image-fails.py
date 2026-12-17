"""Count image requests / failures (status>=400 or failed) per Lighthouse report, median per label.
Usage: python -I image-fails.py <dir> [<dir> ...]
"""
import glob, json, os, re, statistics, sys
for d in sys.argv[1:]:
    runs = {}
    for f in sorted(glob.glob(os.path.join(d, '*.report.json'))):
        j = json.load(open(f, encoding='utf8'))
        label = re.sub(r'-run\d+\.report\.json$', '', os.path.basename(f))
        items = j['audits']['network-requests']['details']['items']
        imgs = [i for i in items if (i.get('resourceType') == 'Image') or (i.get('mimeType', '').startswith('image/'))]
        fails = [i for i in imgs if (i.get('statusCode') or 0) >= 400 or (i.get('statusCode') or 0) < 0]  # Lighthouse records blocked/4xx image responses as statusCode -1 (e.g. wikimedia 800px -> 400 text/html -> ORB)
        wiki = [i for i in imgs if 'wikimedia' in i.get('url', '')]
        kb = sum(i.get('transferSize', 0) for i in imgs) / 1024
        runs.setdefault(label, []).append((len(imgs), len(fails), kb, len(wiki)))
    print(f'== {d}')
    print('label, n, images(med), fails(med), imageKB(med), wikimedia(med)')
    for label, v in sorted(runs.items()):
        med = lambda k: statistics.median(x[k] for x in v)
        print(f'{label}, {len(v)}, {med(0):.0f}, {med(1):.0f}, {med(2):.0f}, {med(3):.0f}')
