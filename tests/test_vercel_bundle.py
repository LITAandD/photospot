"""Vercel 함수 묶음에 실행에 필요 없는 큰 파일이 다시 들어가지 않게 지킨다.

Vercel의 Python 함수는 excludeFiles로 빼지 않은 저장소 파일을 모두 묶음에 넣고,
배포마다 그 묶음을 보존 기간 동안 보관한다(Hobby 한도 10GB). 2026-12에 design/
캡처 67MB가 묶음에 들어간 상태에서 한도 경고를 받았다. 근거와 절차는 deploy/VERCEL.md.
"""
import json
from pathlib import Path
import re
import subprocess

import pytest

ROOT = Path(__file__).resolve().parents[1]
ENTRY = 'deploy/vercel/index.py'
# 2026-12-25 기준 17.8MB(장소 스냅샷 12.6MB 포함). 넘으면 excludeFiles를 먼저 확인한다.
BUDGET_BYTES = 30 * 1024 * 1024
ORIGINAL = {'app/**', 'client/**', 'tests/**', '.github/**', 'artifacts/**', 'storage/**', '.venv/**',
            '**/__pycache__/**'}
RUNTIME_FILES = ('api/preview.py', 'api/crowd_places.json', 'saju/calculator.py', 'pipeline/color.py',
                 'catalog/places.sqlite3', 'deploy/vercel/index.py', 'deploy/vercel/frontend.py',
                 'deploy/data/reviewed_tourism_photos.json')


def patterns():
    config = json.loads((ROOT / 'vercel.json').read_text(encoding='utf-8'))
    value = config['functions'][ENTRY]['excludeFiles']
    assert value.startswith('{') and value.endswith('}') and '{' not in value[1:]
    return value[1:-1].split(',')


def matcher(glob):
    parts, i = [], 0
    while i < len(glob):
        if glob.startswith('**/', i):
            parts.append('(?:.*/)?')
            i += 3
        elif glob.startswith('**', i):
            parts.append('.*')
            i += 2
        elif glob[i] == '*':
            parts.append('[^/]*')
            i += 1
        else:
            parts.append(re.escape(glob[i]))
            i += 1
    return re.compile('^' + ''.join(parts) + '$')


def excluded(path, rules=None):
    return any(rule.match(path) for rule in (rules or [matcher(p) for p in patterns()]))


def tracked():
    try:
        listed = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError):
        pytest.skip('git 파일 목록을 읽을 수 없는 환경')
    names = [name for name in listed.decode('utf-8').split('\0') if name and (ROOT / name).is_file()]
    if not names:
        pytest.skip('git 파일 목록이 비어 있음')
    return names


def test_existing_exclusions_are_kept_and_design_captures_are_added():
    current = set(patterns())
    assert ORIGINAL <= current
    assert {'design/**', 'deploy/**/*.png'} <= current
    assert excluded('design/perf/after/home-390.png') and excluded('design/README.md')
    assert excluded('deploy/mobile-public-detail-1120/after.png') and excluded('deploy/top.png')
    assert excluded('app/dist/index.html') and excluded('pipeline/__pycache__/color.cpython-312.pyc')


def test_runtime_files_stay_in_the_function():
    rules = [matcher(p) for p in patterns()]
    assert not [path for path in RUNTIME_FILES if excluded(path, rules)]
    names = tracked()
    kept = {name for name in names if not excluded(name, rules)}
    assert set(RUNTIME_FILES) <= kept
    for folder in ('api/', 'saju/', 'pipeline/', 'deploy/vercel/', 'deploy/data/'):
        missing = [name for name in names if name.startswith(folder) and name not in kept]
        assert not missing, f'{folder} 아래 파일이 함수 묶음에서 빠져요: {missing[:5]}'


def test_repository_files_in_the_function_fit_the_budget():
    rules = [matcher(p) for p in patterns()]
    sizes = {}
    for name in tracked():
        if not excluded(name, rules):
            top = name.split('/')[0] if '/' in name else '(루트)'
            sizes[top] = sizes.get(top, 0) + (ROOT / name).stat().st_size
    total = sum(sizes.values())
    largest = ', '.join(f'{top} {size / 1048576:.1f}MB' for top, size in sorted(sizes.items(), key=lambda kv: -kv[1])[:5])
    assert total <= BUDGET_BYTES, (
        f'함수 묶음에 들어가는 저장소 파일이 {total / 1048576:.1f}MB예요(한도 {BUDGET_BYTES // 1048576}MB). '
        f'큰 폴더: {largest}. 실행에 쓰지 않는 폴더는 vercel.json excludeFiles에 넣어 주세요.')
