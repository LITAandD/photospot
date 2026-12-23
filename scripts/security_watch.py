"""CI security 작업과 같은 보안 검사를 매일 main에서 돌리고, 결과를 GitHub 이슈 하나로 알린다.

  python -m scripts.security_watch check                      # 검사만 하고 이슈 제목·본문을 출력 (GitHub에 쓰지 않음)
  python -m scripts.security_watch check --github-output      # 결과(JSON 한 줄)를 $GITHUB_OUTPUT의 report로 넘김
  REPORT='<위 JSON>' python -m scripts.security_watch publish --dry-run   # 이슈에 할 일을 출력만 함

통과·실패 기준은 여기서 정하지 않는다. COMMANDS는 ci.yml security 작업의 명령을 글자 그대로 실행하며,
둘이 달라지면 tests/test_security_watch.py가 실패한다. 이 파일은 결과를 읽어 사람이 읽을 글로 옮기기만 한다.

- 실행하지 못한 검사(네트워크·저장소 오류)는 '확인하지 못함'이다. '이상 없음'도 '취약점'도 아니다.
- 권고 문구는 외부에서 온 글이다. 제목·설명은 옮기지 않고, 부품 이름·번호만 허용 글자로 걸러 코드 표기로 쓴다.
- 표준 라이브러리만 쓴다. pip install이 실패한 날에도 '확인하지 못함'을 알려야 하기 때문이다.
"""
from __future__ import annotations

import argparse
from datetime import date, datetime
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
TITLE = '보안 권고: 확인이 필요한 항목 (자동 점검)'
BOT = 'github-actions[bot]'     # 공개 저장소라 누구나 같은 제목의 이슈를 만들 수 있다. 자동 점검이 만든 이슈만 고친다
WARN_DAYS = 7
MAX_ITEMS = 100                 # 이슈 본문(65,536자)과 작업 간 전달 크기 한도 안에 두기 위한 상한
OUT = 'artifacts/security'

# ci.yml security 작업의 run 명령과 같아야 한다 (tests/test_security_watch.py가 대조)
COMMANDS = {
    'policy': 'python -m scripts.check_python_audit',
    'python': f'python -m pip_audit -r requirements.txt --format json --output {OUT}/python.json $(python -m scripts.check_python_audit --ignore-args)',
    'client': f'npm --prefix client audit --audit-level=high --json > {OUT}/client.json',
    'app': 'node scripts/check-app-audit.cjs',
}
SOURCES = {'python': '서버 (Python)', 'client': 'API 클라이언트', 'app': '앱·웹 화면'}
EXCEPTION_FILES = {'python': 'security/python-audit-exceptions.json', 'app': 'security/app-audit-exceptions.json'}
SEVERITY = {'critical': '치명적', 'high': '높음', 'moderate': '보통', 'low': '낮음', 'info': '참고'}
NO_SEVERITY = '등급 정보 없음'
ADVISORY = re.compile(r'^(GHSA(-[a-z0-9]{4}){3}|CVE-\d{4}-\d{4,}|PYSEC-\d{4}-\d+)$')
# 검사 스크립트가 내는 오류 한 줄: '이유: 부품:권고번호 (덧붙임)'
ERROR_LINE = re.compile(r'^([A-Z][^:]*): (\S+):([^\s:]+)(?: \(.*\))?$')
REASONS = (
    ('Unreviewed advisory', '새 권고'),
    ('Critical advisory cannot be excepted', '치명적 등급은 예외로 둘 수 없음'),
    ('Changed ', '검토한 뒤 내용이 바뀜'),
    ('Expired/invalid review date', '검토 예외의 기한이 지났거나 날짜가 잘못됨'),
    ('Pinned version differs', '검토한 버전과 지금 버전이 다름'),
)
MARKER = re.compile(r'<!-- security-watch: (\[.*\]) -->')


class Unable(Exception):
    """검사를 끝내지 못함. 일부만 확인했다면 그때까지 찾은 항목을 found에 함께 담는다."""
    def __init__(self, reason, found=()):
        super().__init__(reason)
        self.found = list(found)


def clean(text, limit=160):
    """외부 글에서 허용 글자만 남긴다. 줄바꿈·백틱·꺾쇠·세로줄이 빠져 표·링크·HTML을 만들 수 없다."""
    return ' '.join(re.sub(r'[^\w@/.:;,=+()\- ]', ' ', str(text)).split())[:limit]


def code(text):
    return f'`{clean(text) or "-"}`'    # 코드 표기 안에서는 @이름도 알림을 보내지 않는다


def advisory_link(advisory):
    if not ADVISORY.match(advisory): return code(advisory)
    base = ('https://github.com/advisories/' if advisory.startswith('GHSA') else
            'https://nvd.nist.gov/vuln/detail/' if advisory.startswith('CVE') else 'https://osv.dev/vulnerability/')
    return f'[{advisory}]({base}{advisory})'


# --- 검사 실행과 해석 ---------------------------------------------------------------

def shell(command, root):
    """GitHub Actions 기본 셸과 같은 방식(bash -e). command는 위 COMMANDS의 고정 문자열뿐이다."""
    try:
        done = subprocess.run(['bash', '-e', '-c', command], cwd=root, capture_output=True, text=True,
                              encoding='utf-8', errors='replace', timeout=300)
    except subprocess.TimeoutExpired:
        return None, '', '5분 안에 끝나지 않음'
    return done.returncode, done.stdout, done.stderr


def last_line(text):
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return lines[-1] if lines else '출력 없음'


def load(path):
    try:
        data = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def finding(package, advisory, severity, reason):
    return {'package': clean(package, 100), 'id': clean(advisory, 60), 'severity': severity if severity in SEVERITY else '', 'reason': reason}


def from_error_lines(text, severities=None):
    """검사 스크립트의 오류 줄 → 항목. 같은 권고의 여러 이유는 한 항목으로 묶는다."""
    grouped = {}
    for line in filter(None, map(str.strip, text.splitlines())):
        match = ERROR_LINE.match(line)
        if match:
            key = match[2], match[3]
            reason = next((ko for en, ko in REASONS if line.startswith(en)), '검토 예외 기록에 빠지거나 잘못된 내용이 있음')
        else:
            key, reason = ('', line), '검사 실패'
        grouped.setdefault(key, [])
        if reason not in grouped[key]: grouped[key].append(reason)
    return [finding(package, advisory, (severities or {}).get((package, advisory)), ', '.join(reasons))
            for (package, advisory), reasons in grouped.items()]


def npm_advisories(audit):
    """npm audit JSON의 원 권고 {(부품, 번호): 심각도}."""
    out = {}
    for entry in audit.get('vulnerabilities', {}).values():
        for via in entry.get('via', []):
            if isinstance(via, dict):
                out[via.get('name'), str(via.get('url', '')).rsplit('/', 1)[-1]] = via.get('severity')
    return out


def read_policy(rc, _out, err, _root):
    if rc == 0: return []
    if rc != 1 or 'Traceback' in err or not err.strip(): raise Unable(last_line(err))
    return from_error_lines(err)


def read_python(rc, _out, err, root):
    dependencies = load(root / OUT / 'python.json').get('dependencies')
    if rc not in (0, 1) or not isinstance(dependencies, list) or not dependencies: raise Unable(last_line(err))
    reviewed = {e.get('id') for e in load(root / EXCEPTION_FILES['python']).get('exceptions', [])}
    found = [finding(d['name'], v['id'], None,
                     '검토 예외가 무효가 되어 다시 걸림' if reviewed & {v['id'], *v.get('aliases', [])} else '새 권고')
             for d in dependencies for v in d.get('vulns', [])]
    if rc == 1 and not found: raise Unable(last_line(err))
    skipped = [d['name'] for d in dependencies if 'skip_reason' in d]
    if skipped: raise Unable('점검하지 못하고 건너뛴 부품: ' + ', '.join(skipped), found)
    return found


def read_client(rc, _out, err, root):
    audit = load(root / OUT / 'client.json')
    if rc not in (0, 1) or audit.get('auditReportVersion') != 2 or audit.get('error') or 'vulnerabilities' not in audit.get('metadata', {}):
        raise Unable(audit.get('message') or last_line(err))
    if rc == 0: return []
    found = [finding(package, advisory, severity, '새 권고') for (package, advisory), severity in npm_advisories(audit).items()
             if severity in ('high', 'critical')]
    if not found: raise Unable('검사는 실패했지만 권고 내용을 읽지 못함')
    return found


def app_seen(out):
    """check-app-audit.cjs는 npm 응답을 끝까지 읽은 뒤에만 counts·advisories 한 줄을 낸다. 없으면 검사를 끝내지 못한 것이다."""
    for line in out.splitlines():
        try: data = json.loads(line)
        except ValueError: continue
        if isinstance(data, dict) and isinstance(data.get('advisories'), list): return data['advisories']
    return None


def read_app(rc, out, err, root):
    if rc not in (0, 1) or app_seen(out) is None: raise Unable(last_line(err))
    if rc == 0: return []
    # Node 자체 경고와 섞이지 않게 검사 스크립트의 오류 줄(대문자로 시작)만 읽는다
    lines = '\n'.join(line for line in err.splitlines() if re.match(r'[A-Z]', line))
    found = from_error_lines(lines, npm_advisories(load(root / OUT / 'app.json')))
    if not found: raise Unable(last_line(err))
    return found


READERS = {'policy': read_policy, 'python': read_python, 'client': read_client, 'app': read_app}


def run_audit(name, root, runner, attempts, wait):
    """(항목, 실패 이유, 표준출력). 실행하지 못했으면 잠시 뒤 다시 해 보고, 끝내 안 되면 이유를 돌려준다.
    일부만 확인했으면 찾은 항목과 이유를 함께 돌려준다."""
    reason = ''
    for attempt in range(attempts):
        if attempt: time.sleep(wait)
        (root / OUT).mkdir(parents=True, exist_ok=True)
        (root / OUT / f'{name}.json').unlink(missing_ok=True)   # 지난 결과를 이번 결과로 읽지 않는다
        rc, out, err = runner(COMMANDS[name], root)
        try:
            return READERS[name](rc, out, err, root), '', out
        except Unable as error:
            reason = clean(error) or '이유를 알 수 없음'
            if error.found: return error.found, reason, out
        except (KeyError, TypeError, AttributeError) as error:
            reason = f'결과 형식을 읽지 못함 ({type(error).__name__})'
    return [], reason, ''


def exceptions_due(root, today, seen_app):
    """검토 예외 중 기한이 지났거나 WARN_DAYS일 안에 끝나는 것. 만료 규칙은 게이트와 같다(기한 당일부터 만료)."""
    due, errors = [], []
    for source, file in EXCEPTION_FILES.items():
        try:
            entries = json.loads((root / file).read_text(encoding='utf-8-sig'))['exceptions']
            for e in entries:
                days = (date.fromisoformat(e['review_after']) - today).days
                if days > WARN_DAYS: continue
                key = f'{e["package"]}:{e["id"]}'
                due.append({'source': source, 'package': clean(e['package'], 100), 'id': clean(e['id'], 60), 'until': e['review_after'], 'days': days,
                            'unused': source == 'app' and seen_app is not None and key not in seen_app})
        except (OSError, ValueError, KeyError, TypeError) as error:
            errors.append(f'{file} ({type(error).__name__})')
    return sorted(due, key=lambda d: (d['until'], d['package'], d['id'])), errors


def build_report(root=ROOT, today=None, runner=shell, attempts=3, wait=20):
    today = today or datetime.now(ZoneInfo('Asia/Seoul')).date()
    findings, unable, app_out = [], {}, ''
    for name in COMMANDS:
        found, reason, out = run_audit(name, root, runner, attempts, wait)
        source = 'python' if name == 'policy' else name
        if name == 'app': app_out = out
        findings += [{'source': source, **f} for f in found]
        if reason: unable[source] = reason
    due, errors = exceptions_due(root, today, app_seen(app_out))
    if errors: unable['exceptions'] = '읽지 못한 파일: ' + ', '.join(errors)
    # 만료된 예외는 아래 '검토 예외 기한' 표에 나오므로, 같은 권고의 만료 줄을 위 표에 되풀이하지 않는다
    expired = {(d['source'], d['package'], d['id']) for d in due if d['days'] <= 0}
    findings = [f for f in findings if not (f['reason'] == REASONS[3][1] and (f['source'], f['package'], f['id']) in expired)]
    return {'date': today.isoformat(), 'findings': findings[:MAX_ITEMS], 'omitted': max(0, len(findings) - MAX_ITEMS),
            'due': due[:MAX_ITEMS], 'unable': unable}


def failed_report(root=ROOT, today=None):
    """검사 작업이 결과를 남기지 못했을 때. 예외 기한은 저장소 파일이라 여전히 읽을 수 있다."""
    return build_report(root, today, runner=lambda *_: (None, '', '점검 작업이 결과를 남기지 못함'), attempts=1)


# --- 이슈 글 -----------------------------------------------------------------------

def needs_issue(report):
    return bool(report['findings'] or report['due'] or report['unable'])


def finding_key(f):
    return re.sub(r'[^\w@/.:\-]', '_', f'{f["source"]}:{f["package"]}:{f["id"]}')[:190]


def keys(report):
    return ([finding_key(f) for f in report['findings']] +
            [('expired:' if d['days'] <= 0 else 'due:') + finding_key(d) for d in report['due']])


def previous_keys(body):
    match = MARKER.search(body or '')
    try: values = json.loads(match[1]) if match else []
    except ValueError: return []
    return [v for v in values if isinstance(v, str) and re.fullmatch(r'[\w@/.:\-]{1,200}', v)][:2 * MAX_ITEMS]


def carried_keys(report, previous):
    """이번에 확인하지 못한 곳에서 지난번에 찾았던 항목. 사라진 것으로 보지 않는다."""
    now = set(keys(report))
    return [k for k in previous if k.split(':', 1)[0] in report['unable'] and k not in now]


def render(report, previous=(), run_url=''):
    findings, due, unable = report['findings'], report['due'], report['unable']
    carried = carried_keys(report, previous)
    lines = ['매일 아침 자동 점검(`security-watch`) 결과, 확인이 필요한 항목이 있습니다.' if findings or due or carried else
             '매일 아침 자동 점검(`security-watch`)이 보안 권고를 끝까지 확인하지 못했습니다.', '',
             f'기준일 {report["date"]} (KST)', '',
             '**이 알림만으로 사이트가 위험하다는 뜻은 아닙니다.** 포토스팟이 쓰는 외부 부품에 공개된 보안 권고와 검토 기한을 알리는 글이고, '
             '실제 서비스에 영향이 있는지는 보안 담당이 따로 확인합니다.', '',
             '**할 일:** ' + ('보안 담당에게 처리 요청 (예: "이 이슈의 보안 권고를 처리해 줘")' if findings or due or carried else
                           '지금은 없습니다. 다음 날 자동으로 다시 확인합니다. 이틀 이상 이어지면 보안 담당에게 확인을 요청해 주세요.'), '',
             '| 점검한 곳 | 결과 |', '|---|---|']
    for source, label in SOURCES.items():
        count = sum(f['source'] == source for f in findings)
        state = ([f'확인할 항목 {count}건'] if count else []) + (['확인하지 못함'] if source in unable else [])
        lines.append(f'| {label} | {" · ".join(state) or "새로 확인할 권고 없음"} |')
    if findings:
        lines += ['', f'### 확인할 보안 권고 {len(findings) + report["omitted"]}건', '',
                  '정리될 때까지 다른 작업(PR)의 `security` 검사도 실패합니다.', '',
                  '| 어디 | 부품 | 권고 번호 | 심각도 | 이유 |', '|---|---|---|---|---|']
        lines += [f'| {SOURCES[f["source"]]} | {code(f["package"])} | {advisory_link(f["id"])} | {SEVERITY.get(f["severity"], NO_SEVERITY)} | {f["reason"]} |'
                  for f in findings]
        if report['omitted']: lines += ['', f'이 밖에 {report["omitted"]}건이 더 있습니다. 실행 기록에서 확인할 수 있습니다.']
        if any(f['source'] == 'python' for f in findings): lines += ['', '서버(Python) 권고 자료에는 심각도 등급이 들어 있지 않습니다. 번호를 누르면 자세한 내용을 볼 수 있습니다.']
    if due:
        lines += ['', '### 검토 예외 기한', '',
                  '이미 검토해서 잠시 허용해 둔 권고입니다. 기한이 되면 허용이 끝나 `security` 검사가 실패할 수 있습니다.', '',
                  '| 어디 | 부품 | 권고 번호 | 기한 | 상태 |', '|---|---|---|---|---|']
        for d in due:
            state = '기한 지남' if d['days'] <= 0 else f'{d["days"]}일 남음'
            if d['unused']: state += ' · 지금은 검출되지 않는 권고라 예외를 지워도 되는지 확인'
            lines.append(f'| {SOURCES[d["source"]]} | {code(d["package"])} | {advisory_link(d["id"])} | {d["until"]} | {state} |')
    if unable:
        lines += ['', '### 확인하지 못함', '', '네트워크나 외부 저장소 오류 등으로 점검을 끝내지 못했습니다. 안전하다는 뜻도, 문제가 있다는 뜻도 아닙니다.', '']
        lines += [f'- {SOURCES.get(source, "검토 예외 목록")}: {code(reason)}' for source, reason in unable.items()]
        if carried:
            lines += ['', '지난 점검에서 찾았고 이번에는 다시 확인하지 못한 항목', '']
            lines += [f'- {code(k.split(":", 1)[1])}' for k in carried]
    lines += ['', '처리 절차: `deploy/OPERATIONS.md`의 "매일 보안 권고 점검". 모두 정리되면 이 이슈는 자동으로 닫힙니다.', '']
    if run_url: lines += [f'_마지막 점검: {run_url}_', '']
    lines.append(f'<!-- security-watch: {json.dumps(keys(report) + carried, ensure_ascii=False)} -->')
    return '\n'.join(lines) + '\n'


# --- GitHub 이슈 --------------------------------------------------------------------

def gh_api(method, path, payload=None):
    command = ['gh', 'api', '--method', method, path] + (['--input', '-'] if payload is not None else [])
    done = subprocess.run(command, input=None if payload is None else json.dumps(payload), capture_output=True, text=True,
                          encoding='utf-8', timeout=60)
    if done.returncode: raise SystemExit(f'GitHub API 실패: {method} {path}: {last_line(done.stderr)}')
    return json.loads(done.stdout) if done.stdout.strip() else None


def find_issue(api, repo):
    page = 1
    while True:
        batch = api('GET', f'repos/{repo}/issues?state=open&per_page=100&page={page}')
        for issue in batch:
            if issue['title'] == TITLE and issue['user']['login'] == BOT and 'pull_request' not in issue: return issue
        if len(batch) < 100: return None
        page += 1


def publish(report, repo, api=gh_api, run_url='', dry_run=False):
    """이슈를 만들거나 본문을 고치거나 닫는다. 댓글은 새 항목이 생겼을 때와 닫을 때만 단다."""
    def write(method, path, payload):
        if dry_run: print(f'[dry-run] {method} {path}\n{payload.get("body", payload)}')
        else: return api(method, path, payload)

    issue = find_issue(api, repo)
    if not needs_issue(report):
        if not issue: return '열린 이슈 없음'
        path = f'repos/{repo}/issues/{issue["number"]}'
        write('PATCH', path, {'state': 'closed', 'state_reason': 'completed'})
        write('POST', f'{path}/comments', {'body': f'{report["date"]} 점검에서 확인할 보안 권고와 7일 안에 끝나는 검토 예외가 없어 닫습니다. {run_url}'.strip()})
        return f'이슈 #{issue["number"]} 닫음'
    if not issue:
        created = write('POST', f'repos/{repo}/issues', {'title': TITLE, 'body': render(report, run_url=run_url)})
        return f'이슈 #{created["number"]} 만듦' if created else '이슈를 만들 예정'
    previous = previous_keys(issue.get('body'))
    path = f'repos/{repo}/issues/{issue["number"]}'
    new = [k for k in keys(report) if k not in previous]
    if new:     # 본문 수정은 알림이 가지 않으므로, 전에 없던 항목이 생긴 날에만 한 번 알린다
        write('POST', f'{path}/comments', {'body': f'{report["date"]} 점검에서 새로 확인할 항목 {len(new)}건이 생겼습니다. 자세한 내용은 위 본문에 있습니다.'})
    write('PATCH', path, {'body': render(report, previous, run_url)})
    return f'이슈 #{issue["number"]} 갱신'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest='command', required=True)
    check = sub.add_parser('check')
    check.add_argument('--today', type=date.fromisoformat, help='기준일 (기본: 오늘 KST)')
    check.add_argument('--github-output', action='store_true')
    sub.add_parser('publish').add_argument('--dry-run', action='store_true')
    args = ap.parse_args(argv)
    if args.command == 'check':
        report = build_report(today=args.today)
        print(f'제목: {TITLE}\n\n{render(report)}' if needs_issue(report) else '확인할 보안 권고와 7일 안에 끝나는 검토 예외가 없습니다.')
        if args.github_output:
            with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
                output.write(f'report={json.dumps(report)}\n')     # json.dumps는 줄바꿈을 이스케이프하므로 항상 한 줄
        return 0
    try: report = json.loads(os.environ.get('REPORT', ''))
    except ValueError: report = failed_report()
    print(publish(report, os.environ['GITHUB_REPOSITORY'], run_url=os.environ.get('RUN_URL', ''), dry_run=args.dry_run))
    return 0


if __name__ == '__main__':
    sys.exit(main())
