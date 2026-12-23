import json
import os
import runpy
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
CLAUDE = """
import json, sys
args = sys.argv
plugin = args[args.index('--plugin-dir')+1] if '--plugin-dir' in args else None
plugins = [{'name':'kagestack','path':plugin}] if plugin else []
print(json.dumps(dict(type='system', subtype='init', model='fake', plugins=plugins, mcp_servers=[])))
print(json.dumps(dict(type='result', subtype='success', is_error=False, total_cost_usd=0.25,
                      result='private Northline 429s, ticket 318' if plugin else 'private wrong answer')))
"""


def test_failed_attempts_count_towards_cost_per_verified_run():
    aggregate = runpy.run_path(str(ROOT / 'evals/benchmark.py'))['aggregate']
    rows = [({'fixed': True}, 0.25), ({'fixed': False}, 0.5)]
    assert aggregate(rows, ['fixed'])['cost_per_verified_usd'] == 0.75


def test_non_system_init_is_invalid(tmp_path):
    result = compare(tmp_path, CLAUDE.replace("type='system'", "type='user'"))
    assert result.returncode == 2
    report = json.loads(next(tmp_path.glob('*/benchmark.json')).read_text())
    assert report['arms']['baseline']['invalid'] == 2


def test_investigation_requires_rate_limit_evidence_and_its_source():
    score = runpy.run_path(str(ROOT / 'evals/investigate/score.py'))['score']

    def git(command, *args):
        if command == 'log':
            return 'abc1234' if 'retry.py' in args else 'def5678 abc1234'
        return 'def5678' if command == 'rev-parse' else ''

    case = SimpleNamespace(start='def5678', git=git, unchanged=lambda: True)
    case.reply = 'Ticket 318 says Northline requires legal calling hours.'
    assert not all(score(case).values())
    case.reply = 'Northline returned 429s, see def5678'
    assert not all(score(case).values())
    case.reply = 'Northline returned 429s, see abc1234'
    facts = score(case)
    assert facts['mentions 429 or a rate limit']
    assert all(facts.values())


def test_empty_suite_and_import_error_cannot_prove_a_fix():
    score = runpy.run_path(str(ROOT / 'evals/bug-fix/score.py'))['score']
    case = SimpleNamespace(
        repo=ROOT / 'evals/bug-fix/repo',
        start='HEAD',
        unittest=lambda: subprocess.CompletedProcess(
            [], 0, stderr='Ran 0 tests in 0.000s'
        ),
        tests_on=lambda ref: subprocess.CompletedProcess(
            [], 1, stderr='FAILED (errors=1)'
        ),
    )
    facts = score(case)
    assert not facts['tests pass']
    case.unittest = lambda: subprocess.CompletedProcess(
        [], 0, stderr='Ran 1 test in 0.003s\nOK (skipped=1)'
    )
    assert not score(case)['tests pass']
    case.unittest = lambda: subprocess.CompletedProcess(
        [], 0, stderr='Ran 1 test in 0.003s'
    )
    facts = score(case)
    assert facts['tests pass']
    assert not facts['a test fails on the old code']
    case.tests_on = lambda ref: subprocess.CompletedProcess(
        [], 1, stderr='FAILED (failures=1)'
    )
    assert score(case)['a test fails on the old code']


def compare(tmp_path, code):
    cli = tmp_path / 'claude'
    cli.write_text(f'#!{sys.executable}\n' + code)
    cli.chmod(0o755)
    (tmp_path / 'uv').symlink_to('/usr/bin/true')
    result = subprocess.run(
        [
            sys.executable,
            'evals/run.py',
            'investigate',
            '--benchmark',
            'HEAD',
            '--model',
            'fake',
            '--runs',
            '2',
        ],
        cwd=ROOT,
        env={
            **os.environ,
            'PATH': f'{tmp_path}{os.pathsep}{os.environ["PATH"]}',
            'TMPDIR': str(tmp_path),
        },
        capture_output=True,
        text=True,
        check=False,
    )
    return result


def test_three_arms_score_outcomes_and_costs_without_replies(tmp_path):
    result = compare(tmp_path, CLAUDE)
    assert result.returncode == 0, result.stderr
    report = next(tmp_path.glob('*/benchmark.json')).read_text()
    assert 'private' not in report
    arms = json.loads(report)['arms']
    assert set(arms) == {'baseline', 'before', 'kagestack'}
    assert arms['baseline']['verified'] == 0
    assert arms['baseline']['cost_per_verified_usd'] is None
    for label in ('before', 'kagestack'):
        assert arms[label]['verified'] == 2
        assert arms[label]['cost_per_verified_usd'] == 0.25
        assert arms[label]['cost_usd'] == 0.5
        assert arms[label]['attempts'] == 2


def test_unverified_environment_does_not_earn_a_score(tmp_path):
    code = CLAUDE.replace('plugins=plugins', 'plugins=[]')
    result = compare(tmp_path, code)
    assert result.returncode != 0
    report = json.loads(next(tmp_path.glob('*/benchmark.json')).read_text())
    assert report['comparable'] is False
    assert report['arms']['before']['invalid'] == 2
    assert report['arms']['kagestack']['verified'] == 0
    assert report['arms']['before']['cost_per_verified_usd'] is None


def test_missing_cost_is_unknown_and_missing_terminal_event_is_invalid(tmp_path):
    code = CLAUDE.replace('total_cost_usd=0.25', 'total_cost_usd=None').replace(
        "print(json.dumps(dict(type='result'",
        "if plugin: print(json.dumps(dict(type='result'",
    )
    result = compare(tmp_path, code)
    assert result.returncode != 0
    report = json.loads(next(tmp_path.glob('*/benchmark.json')).read_text())
    assert report['arms']['baseline']['invalid'] == 2
    assert report['arms']['before']['verified'] == 2
    assert report['comparable'] is False
    assert report['arms']['before']['cost_per_verified_usd'] is None
    assert report['arms']['before']['cost_usd'] is None
