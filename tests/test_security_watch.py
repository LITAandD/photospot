"""매일 보안 권고 점검: 고정 입력으로 결과 해석, 이슈 글, 이슈 생성·갱신·닫기를 확인한다. 네트워크·GitHub를 쓰지 않는다."""
from datetime import date
import json
from pathlib import Path
import re

import pytest
import yaml

from scripts import security_watch as watch

ROOT = Path(__file__).resolve().parents[1]
TODAY = date(2026, 12, 23)
REPO = 'owner/repo'
DOMUTILS = 'GHSA-42h4-gpjh-8xhf'
ZOD = 'GHSA-mrhx-c7xc-m3w5'
PILLOW = 'CVE-2026-137940'
NETWORK_ERROR = {'message': 'request to https://registry.npmjs.org failed, reason: connect ECONNREFUSED', 'error': {'summary': '', 'detail': ''}}


def npm(*found):
    """found: (부품, 권고 번호, 심각도)"""
    return {'auditReportVersion': 2, 'metadata': {'vulnerabilities': {'total': len(found)}}, 'vulnerabilities': {
        name: {'via': [{'name': name, 'url': f'https://github.com/advisories/{ghsa}', 'severity': severity,
                        'title': '@everyone $(touch /tmp/pwned) <img src=x>'}]} for name, ghsa, severity in found}}


def pip(*found):
    return {'dependencies': [{'name': 'fastapi', 'version': '1', 'vulns': []}] +
            [{'name': name, 'version': '1', 'vulns': [{'id': i, 'aliases': aliases, 'fix_versions': [], 'description': '`x` | @everyone'}]}
             for name, i, aliases in found]}


def app_ok(*seen):
    return 0, json.dumps({'counts': {}, 'advisories': list(seen)}) + '\nSecurity review gate passed.', '', npm()


@pytest.fixture
def project(tmp_path):
    """검토 예외 파일이 있는 가짜 저장소. run(...)에 검사별 (종료 코드, 표준출력, 표준오류, 결과 파일)을 넣는다."""
    class Project:
        root = tmp_path
        calls = []

        def exceptions(self, pillow='2027-01-19', zod='2027-01-20', glob='2027-01-20'):
            (tmp_path / 'security').mkdir(exist_ok=True)
            for name, entries in [('python', [('pillow', PILLOW, pillow)]), ('app', [('zod', ZOD, zod), ('glob', 'GHSA-c6wh-w8c3-cv3g', glob)])]:
                (tmp_path / f'security/{name}-audit-exceptions.json').write_text(json.dumps({'schema_version': 1, 'exceptions': [
                    {'package': p, 'id': i, 'review_after': until} for p, i, until in entries]}), encoding='utf-8')

        def run(self, today=TODAY, **results):
            results = {'policy': (0, 'valid', '', None), 'python': (0, '', '', pip()), 'client': (0, '', '', npm()),
                       'app': app_ok(f'zod:{ZOD}'), **results}
            self.calls = []

            def runner(command, root):
                name = next(k for k, v in watch.COMMANDS.items() if v == command)
                self.calls.append(name)
                rc, out, err, data = results[name]
                if data is not None: (root / watch.OUT / f'{name}.json').write_text(json.dumps(data), encoding='utf-8')
                return rc, out, err
            return watch.build_report(tmp_path, today, runner, attempts=2, wait=0)
    p = Project()
    p.exceptions()
    return p


class GitHub:
    def __init__(self, *issues):
        self.issues, self.writes = list(issues), []

    def __call__(self, method, path, payload=None):
        if method == 'GET': return self.issues if path.endswith('page=1') else []
        self.writes.append((method, path, payload))
        return {'number': 41}


def issue(body='', **patch):
    return {'number': 40, 'title': watch.TITLE, 'user': {'login': watch.BOT}, 'body': body, **patch}


def new_app_advisory():
    err = f'(node:1) Warning: ignore me\nUnreviewed advisory: domutils:{DOMUTILS}\n'
    return 1, app_ok(f'domutils:{DOMUTILS}', f'zod:{ZOD}')[1], err, npm(('domutils', DOMUTILS, 'high'), ('zod', ZOD, 'high'))


# --- CI와 어긋나지 않는지 -------------------------------------------------------------

def test_commands_and_versions_match_the_ci_security_job():
    workflows = ROOT / '.github' / 'workflows'
    ci = yaml.safe_load((workflows / 'ci.yml').read_text(encoding='utf-8'))['jobs']['security']['steps']
    text = (workflows / 'security-watch.yml').read_text(encoding='utf-8')
    daily = yaml.safe_load(text)
    audit, publish = daily['jobs']['audit'], daily['jobs']['publish']
    install = 'pip install -r requirements-quality.txt'
    assert [s['run'].strip() for s in ci if 'run' in s] == [install, 'mkdir -p artifacts/security', *watch.COMMANDS.values()]
    assert install in [s.get('run') for s in audit['steps']]
    versions = [{k: v for s in steps for k, v in s.get('with', {}).items() if k.endswith('-version')} for steps in (ci, audit['steps'])]
    assert versions[0] == versions[1] and len(versions[0]) == 2
    # 최소 권한, SHA 고정, 외부 결과를 셸 문자열에 끼워 넣지 않기
    assert daily['permissions'] == {'contents': 'read'} and 'permissions' not in audit
    assert publish['permissions'] == {'contents': 'read', 'issues': 'write'}
    assert all(re.search(r'@[0-9a-f]{40}$', s['uses']) for s in audit['steps'] + publish['steps'] if 'uses' in s)
    assert all('${{' not in s['run'] for s in audit['steps'] + publish['steps'] if 'run' in s)
    assert 'secrets.' not in text


# --- 결과 해석과 이슈 글 ---------------------------------------------------------------

def test_clean_run_needs_no_issue(project):
    report = project.run()
    assert not watch.needs_issue(report) and project.calls == list(watch.COMMANDS)


def test_new_advisories_are_listed_with_package_id_and_severity(project):
    report = project.run(app=new_app_advisory(), python=(1, '', 'Found 1', pip(('certifi', 'PYSEC-2026-9999', []))),
                         client=(1, '', '', npm(('semver', 'GHSA-aaaa-bbbb-cccc', 'critical'), ('ms', 'GHSA-aaaa-bbbb-dddd', 'low'))))
    body = watch.render(report)
    assert f'| 앱·웹 화면 | `domutils` | [{DOMUTILS}](https://github.com/advisories/{DOMUTILS}) | 높음 | 새 권고 |' in body
    assert '| 서버 (Python) | `certifi` | [PYSEC-2026-9999](https://osv.dev/vulnerability/PYSEC-2026-9999) | 등급 정보 없음 | 새 권고 |' in body
    assert '| `semver` |' in body and '치명적' in body
    assert '`ms`' not in body                                # CI 기준(high 이상)에서 막지 않는 것은 올리지 않는다
    assert f'| {ZOD}' not in body and '`zod`' not in body    # 유효한 예외가 있는 권고는 새 항목이 아니다
    assert '위험하다는 뜻은 아닙니다' in body and '보안 담당에게 처리 요청' in body and '확인하지 못함' not in body


def test_untrusted_text_cannot_add_markup_or_mentions(project):
    evil = 'x`|<img>\n@everyone](http://evil)'
    report = project.run(app=new_app_advisory(), python=(1, '', '', pip((evil, evil, []))), client=(1, '', evil, {'message': evil}))
    body = watch.render(report)
    assert 'touch /tmp' not in body and '<img' not in body and '](http://evil' not in body
    assert '@everyone' not in re.sub(r'`[^`]*`', '', body.split('<!--')[0])
    assert body.count('<!--') == 1 and body.count('-->') == 1


@pytest.mark.parametrize('today,state', [(date(2027, 1, 11), None), (date(2027, 1, 12), '7일 남음'), (date(2027, 1, 18), '1일 남음'), (date(2027, 1, 19), '기한 지남')])
def test_exception_deadline_uses_the_gate_rule(project, today, state):
    row = next((line for line in watch.render(project.run(today)).splitlines() if line.startswith('| 서버 (Python) | `pillow`')), None)
    assert (row is None) if state is None else row.endswith(f'| 2027-01-19 | {state} |')


def test_exception_for_an_advisory_no_longer_found_is_marked(project):
    body = watch.render(project.run(date(2027, 1, 14)))
    rows = {name: next(line for line in body.splitlines() if f'`{name}`' in line) for name in ('zod', 'glob')}
    assert '지금은 검출되지 않는' in rows['glob'] and '지금은 검출되지 않는' not in rows['zod']


def test_expired_exceptions_are_reported_once_and_void_exceptions_explained(project):
    today = date(2027, 1, 20)
    report = project.run(today, policy=(1, '', f'Expired/invalid review date: pillow:{PILLOW}\n', None),
                         python=(1, '', '', pip(('pillow', 'PYSEC-2026-1', [PILLOW]))),
                         app=(1, app_ok(f'zod:{ZOD}')[1], f'Expired/invalid review date: zod:{ZOD}', npm(('zod', ZOD, 'high'))))
    assert [(f['package'], f['reason']) for f in report['findings']] == [('pillow', '검토 예외가 무효가 되어 다시 걸림')]
    assert {d['package'] for d in report['due'] if d['days'] <= 0} == {'pillow', 'zod', 'glob'}


def test_changed_review_reasons_are_grouped(project):
    err = f'Changed range: zod:{ZOD}\nChanged path_sha256: zod:{ZOD}\nPinned version differs from reviewed version: x:{PILLOW} (2 != 1)\nSomething else broke'
    report = project.run(app=(1, app_ok(f'zod:{ZOD}')[1], err, npm(('zod', ZOD, 'high'))))
    assert [(f['package'], f['reason'], f['severity']) for f in report['findings']] == [
        ('zod', '검토한 뒤 내용이 바뀜', 'high'), ('x', '검토한 버전과 지금 버전이 다름', ''), ('', '검사 실패', '')]


@pytest.mark.parametrize('name,result', [
    ('policy', (1, '', "Traceback (most recent call last):\nModuleNotFoundError: No module named 'packaging'", None)),
    ('python', (1, '', 'No module named pip_audit', None)),
    ('python', (0, '', '', {'dependencies': [{'name': 'fastapi', 'skip_reason': 'not found'}]})),
    ('client', (1, '', '', NETWORK_ERROR)),
    ('client', (None, '', '5분 안에 끝나지 않음', None)),
    ('app', (1, '', 'Invalid/incomplete npm audit response', NETWORK_ERROR)),
    ('app', (1, '', 'npm audit failed; inspect artifacts/security/app.json', {})),
])
def test_audit_that_could_not_run_is_neither_clean_nor_a_vulnerability(project, name, result):
    (project.root / watch.OUT).mkdir(parents=True)
    (project.root / watch.OUT / f'{name}.json').write_text(json.dumps(npm(('old', DOMUTILS, 'high'))), encoding='utf-8')   # 지난 결과 파일
    report = project.run(**{name: result})
    source = 'python' if name == 'policy' else name
    assert report['findings'] == [] and list(report['unable']) == [source] and project.calls.count(name) == 2
    body = watch.render(report)
    assert watch.needs_issue(report) and f'| {watch.SOURCES[source]} | 확인하지 못함 |' in body and '### 확인할 보안 권고' not in body


@pytest.mark.parametrize('incomplete', [
    {'python': (1, '', 'Found 1', {'dependencies': pip(('certifi', 'PYSEC-2026-9999', []))['dependencies'] + [{'name': 'pillow', 'skip_reason': 'not found'}]})},
    {'python': (1, '', 'Found 1', pip(('certifi', 'PYSEC-2026-9999', []))), 'policy': (1, '', 'Traceback\nModuleNotFoundError: x', None)},
    {'python': (1, '', 'No module named pip_audit', None), 'policy': (1, '', 'Unreviewed advisory: certifi:PYSEC-2026-9999', None)},
], ids=['skipped-package', 'policy-failed', 'pip-audit-failed'])
def test_partly_checked_source_shows_findings_and_keeps_earlier_ones(project, incomplete):
    before = watch.render(project.run(python=(1, '', '', pip(('pillow', PILLOW, [])))))
    report = project.run(**incomplete)
    github = GitHub(issue(before))
    watch.publish(report, REPO, github)
    body = github.writes[-1][2]['body']
    assert [f['package'] for f in report['findings']] == ['certifi'] and list(report['unable']) == ['python']
    assert '| 서버 (Python) | 확인할 항목 1건 · 확인하지 못함 |' in body
    assert f'- `pillow:{PILLOW}`' in body and f'python:pillow:{PILLOW}' in watch.previous_keys(body)


def test_unreadable_exception_file_is_reported(project):
    (project.root / 'security/app-audit-exceptions.json').write_text('{', encoding='utf-8')
    assert 'app-audit-exceptions.json' in watch.render(project.run())


# --- 이슈 만들기·갱신·닫기 ---------------------------------------------------------------

def test_issue_is_created_once_and_foreign_issues_are_left_alone(project):
    report = project.run(app=new_app_advisory())
    github = GitHub(issue(user={'login': 'someone'}), issue(title='다른 이슈'), issue(pull_request={}))
    watch.publish(report, REPO, github, 'https://run')
    [(method, path, payload)] = github.writes
    assert (method, path, payload['title']) == ('POST', f'repos/{REPO}/issues', watch.TITLE) and 'https://run' in payload['body']


def test_repeat_runs_edit_the_body_and_comment_only_for_new_items(project):
    report = project.run(app=new_app_advisory())
    same = GitHub(issue(watch.render(report)))
    watch.publish(report, REPO, same)
    assert [w[:2] for w in same.writes] == [('PATCH', f'repos/{REPO}/issues/40')]
    more = project.run(app=new_app_advisory(), python=(1, '', '', pip(('certifi', 'PYSEC-2026-9999', []))))
    github = GitHub(issue(watch.render(report)))
    watch.publish(more, REPO, github)
    assert [w[0] for w in github.writes] == ['POST', 'PATCH'] and '1건' in github.writes[0][2]['body']


def test_failed_audit_keeps_the_issue_and_remembers_earlier_findings(project):
    found = project.run(app=new_app_advisory())
    failed = project.run(app=(1, '', 'Invalid/incomplete npm audit response', NETWORK_ERROR))
    github = GitHub(issue(watch.render(found)))
    watch.publish(failed, REPO, github)
    [(method, _, payload)] = github.writes
    assert method == 'PATCH' and 'state' not in payload and '지난 점검에서 찾았고' in payload['body'] and DOMUTILS in payload['body']
    again = GitHub(issue(payload['body']))      # 다음 날 다시 확인돼도 새 항목이 아니므로 댓글이 없다
    watch.publish(found, REPO, again)
    assert [w[0] for w in again.writes] == ['PATCH']


def test_issue_is_closed_when_clean(project):
    github = GitHub(issue())
    watch.publish(project.run(), REPO, github)
    assert github.writes[0][2]['state'] == 'closed' and [w[0] for w in github.writes] == ['PATCH', 'POST']
    nothing = GitHub()
    watch.publish(project.run(), REPO, nothing)
    assert nothing.writes == []


def test_missing_report_from_the_audit_job_is_reported_as_unable(project, monkeypatch, capsys):
    report = watch.failed_report(project.root, TODAY)
    assert set(report['unable']) == set(watch.SOURCES) and report['findings'] == []
    github = GitHub(issue())
    monkeypatch.setattr(watch, 'publish', lambda r, repo, **_: watch_publish(r, repo, github))
    monkeypatch.setattr(watch, 'failed_report', lambda: report)
    monkeypatch.setenv('REPORT', '')
    monkeypatch.setenv('GITHUB_REPOSITORY', REPO)
    assert watch.main(['publish']) == 0
    assert '확인하지 못함' in github.writes[-1][2]['body']


watch_publish = watch.publish


def test_dry_run_writes_nothing(project, capsys):
    github = GitHub(issue())
    watch.publish(project.run(app=new_app_advisory()), REPO, github, dry_run=True)
    assert github.writes == [] and DOMUTILS in capsys.readouterr().out
