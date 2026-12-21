"""Summarize Lighthouse JSON reports: metrics, medians per (label), request breakdown, failing audits.
Usage: python -I lh-summary.py <dir-or-glob> [--csv out.csv]
Files are expected to be named <label>-run<N>.report.json
"""
import glob, json, os, re, statistics, sys

paths = []
for arg in sys.argv[1:]:
    if arg.startswith('--'): break
    paths += glob.glob(os.path.join(arg, '*.report.json')) if os.path.isdir(arg) else glob.glob(arg)
csv_out = sys.argv[sys.argv.index('--csv') + 1] if '--csv' in sys.argv else None
METRICS = ['first-contentful-paint', 'largest-contentful-paint', 'total-blocking-time', 'cumulative-layout-shift', 'speed-index', 'interactive', 'server-response-time', 'max-potential-fid']
runs = {}
rows = []
for f in sorted(paths):
    d = json.load(open(f, encoding='utf8'))
    a = d['audits']
    label = re.sub(r'-run\d+\.report\.json$', '', os.path.basename(f))
    vals = {k: a[k]['numericValue'] for k in METRICS if k in a and a[k].get('numericValue') is not None}
    vals['score'] = (d['categories']['performance']['score'] or 0) * 100
    items = a['network-requests']['details']['items']
    vals['requests'] = len(items)
    vals['transferKB'] = sum(i.get('transferSize', 0) for i in items) / 1024
    vals['resourceKB'] = sum(i.get('resourceSize', 0) for i in items) / 1024
    runs.setdefault(label, []).append(vals)
    rows.append((label, os.path.basename(f), vals, d, a, items))

def fmt(k, v):
    if k == 'cumulative-layout-shift': return f'{v:.3f}'
    if k in ('score', 'requests'): return f'{v:.0f}'
    if k.endswith('KB'): return f'{v:.0f}KB'
    return f'{v/1000:.2f}s' if v >= 1000 else f'{v:.0f}ms'

print('== per run ==')
for label, name, vals, d, a, items in rows:
    print(name, ' '.join(f'{k.split("-")[0] if k not in ("score","requests","transferKB","resourceKB") else k}={fmt(k, v)}' for k, v in vals.items()))
print('\n== medians per label (n runs) ==')
keys = ['score', 'first-contentful-paint', 'largest-contentful-paint', 'total-blocking-time', 'cumulative-layout-shift', 'speed-index', 'interactive', 'server-response-time', 'requests', 'transferKB', 'resourceKB']
for label, vs in runs.items():
    med = {k: statistics.median([v[k] for v in vs if k in v]) for k in keys if any(k in v for v in vs)}
    print(f'{label} (n={len(vs)}):', ' | '.join(f'{k}={fmt(k, v)}' for k, v in med.items()))
if csv_out:
    with open(csv_out, 'w', encoding='utf8') as fh:
        fh.write('label,n,' + ','.join(keys) + '\n')
        for label, vs in runs.items():
            med = {k: statistics.median([v[k] for v in vs if k in v]) for k in keys if any(k in v for v in vs)}
            fh.write(f'{label},{len(vs)},' + ','.join(f'{med.get(k, float("nan")):.3f}' for k in keys) + '\n')

# Detail for the first run of each label
print('\n== detail (first run per label) ==')
seen = set()
for label, name, vals, d, a, items in rows:
    if label in seen: continue
    seen.add(label)
    print(f'\n--- {label} ({name})  formFactor={d["configSettings"]["formFactor"]} cpu x{d["configSettings"]["throttling"].get("cpuSlowdownMultiplier")} rtt={d["configSettings"]["throttling"].get("rttMs")} down={d["configSettings"]["throttling"].get("throughputKbps")}kbps')
    lcp = a.get('largest-contentful-paint-element', {}).get('details', {}).get('items') or []
    if lcp and lcp[0].get('items'):
        node = lcp[0]['items'][0].get('node', {})
        print('  LCP element:', node.get('nodeLabel', '')[:60].replace('\n', ' '), '|', node.get('snippet', '')[:100])
    by_type = {}
    for i in items:
        t = i.get('resourceType') or '?'
        b = by_type.setdefault(t, [0, 0, 0]); b[0] += 1; b[1] += i.get('transferSize', 0); b[2] += i.get('resourceSize', 0)
    print('  by type:', ', '.join(f'{t}: {n} req {tr/1024:.0f}KB wire/{rs/1024:.0f}KB raw' for t, (n, tr, rs) in sorted(by_type.items(), key=lambda x: -x[1][1])))
    print('  top transfers:')
    for i in sorted(items, key=lambda i: -i.get('transferSize', 0))[:10]:
        print(f'    {i.get("transferSize",0)/1024:7.1f}KB wire {i.get("resourceSize",0)/1024:7.1f}KB raw {(i.get("networkEndTime",0)-i.get("networkRequestTime",0)):6.0f}ms {i.get("resourceType","?"):10} {i["url"][:95]}')
    print('  main thread:', a.get('mainthread-work-breakdown', {}).get('displayValue'), '| bootup', a.get('bootup-time', {}).get('displayValue'), '| long tasks', a.get('long-tasks', {}).get('displayValue'))
    for k in ['unused-javascript', 'render-blocking-resources', 'uses-responsive-images', 'modern-image-formats', 'font-display', 'uses-text-compression', 'uses-long-cache-ttl', 'unminified-javascript', 'legacy-javascript', 'dom-size', 'prioritize-lcp-image', 'lcp-lazy-loaded', 'uses-rel-preconnect', 'offscreen-images', 'unsized-images', 'uses-optimized-images', 'network-dependency-tree', 'critical-request-chains', 'largest-contentful-paint-element', 'layout-shifts', 'redirects', 'viewport', 'third-party-summary', 'duplicated-javascript']:
        au = a.get(k)
        if au and au.get('score') is not None and au['score'] < 1:
            print('  !', k, au.get('displayValue', ''), f'score={au["score"]}')
        elif au and au.get('scoreDisplayMode') == 'informative' and au.get('displayValue'):
            print('  i', k, au.get('displayValue'))
    diag = a.get('diagnostics', {}).get('details', {}).get('items', [{}])[0]
    print('  diagnostics:', {k: diag.get(k) for k in ['numRequests', 'numScripts', 'numFonts', 'totalByteWeight', 'mainDocumentTransferSize', 'maxRtt', 'maxServerLatency', 'numTasksOver50ms', 'numTasksOver100ms', 'totalTaskTime']})
