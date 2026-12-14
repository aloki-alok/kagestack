import subprocess
import sys
from pathlib import Path

import pytest

KS = Path(sys.executable).parent / 'ks'
LINTER = """import pathlib, subprocess, sys
prefix = sys.argv[1] if len(sys.argv) > 1 else ''
files = subprocess.run(['git', 'ls-files', 'src'], capture_output=True, text=True)
found = 0
for path in files.stdout.split():
    lines = pathlib.Path(path).read_text().splitlines()
    for number, line in enumerate(lines, 1):
        if 'unused_value' in line:
            found += 1
            print(f'{prefix}{path}:{number}:5: unused value [Warning/fake(unused)]')
print(f'Found {found} warnings.')
sys.exit(1 if found else 0)
"""


def git(repo, *args):
    subprocess.run(['git', *args], cwd=repo, check=True, capture_output=True)


def commit(repo, files):
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(repo, 'add', '.')
    git(repo, 'commit', '-m', 'change')


def ks_check(repo, *args):
    return subprocess.run(
        [KS, 'check', *args], check=False, cwd=repo, capture_output=True, text=True
    )


def manifest(*commands):
    listed = ', '.join(f"'{command}'" for command in commands)
    return f'[warnings]\nlint = [{listed}]\n'


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv('GIT_CONFIG_GLOBAL', '/dev/null')
    monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
    git(tmp_path, 'init', '-b', 'main')
    git(tmp_path, 'config', 'user.email', 'ks@example.com')
    git(tmp_path, 'config', 'user.name', 'ks')
    return tmp_path


@pytest.fixture
def linted(repo):
    commit(
        repo,
        {
            'lint.py': LINTER,
            'kagestack.toml': manifest(f'{sys.executable} lint.py'),
            'src/a.py': 'x = 1\ny = unused_value\n',
        },
    )
    git(repo, 'checkout', '-b', 'feature')
    return repo


def test_new_lint_warning_fails(linted):
    commit(linted, {'src/a.py': 'x = 1\ny = unused_value\nz = unused_value\n'})

    result = ks_check(linted)

    assert result.returncode == 1, result.stderr
    assert 'src/a.py:3: unused value [Warning/fake(unused)]' in result.stdout
    assert '1 new lint warnings' in result.stdout
    assert 'src/a.py:2' not in result.stdout


def test_old_lint_warning_on_an_unchanged_line_passes(linted):
    commit(linted, {'src/a.py': 'x = 2\ny = unused_value\n'})

    result = ks_check(linted)

    assert result.returncode == 0, result.stdout + result.stderr


def test_lint_warning_on_a_moved_line_passes(linted):
    commit(linted, {'src/a.py': 'x = 1\n', 'src/b.py': 'y = unused_value\n'})

    result = ks_check(linted)

    assert result.returncode == 0, result.stdout + result.stderr


def test_all_reports_old_lint_warnings(linted):
    result = ks_check(linted, '--all')

    assert result.returncode == 1
    assert 'src/a.py:2: unused value [Warning/fake(unused)]' in result.stdout


def test_staged_check_does_not_run_the_linter(linted):
    (linted / 'src/a.py').write_text('x = 1\ny = unused_value\nz = unused_value\n')
    git(linted, 'add', 'src/a.py')

    result = ks_check(linted, '--staged')

    assert result.returncode == 0, result.stdout + result.stderr


def test_linter_paths_with_dot_or_absolute_prefix_match(repo):
    commit(
        repo,
        {
            'lint.py': LINTER,
            'kagestack.toml': manifest(
                f'{sys.executable} lint.py ./', f'{sys.executable} lint.py {repo}/'
            ),
            'src/a.py': 'x = 1\n',
        },
    )
    git(repo, 'checkout', '-b', 'feature')
    commit(repo, {'src/a.py': 'x = 1\ny = unused_value\n'})

    result = ks_check(repo)

    assert result.returncode == 1, result.stderr
    assert result.stdout.count('src/a.py:2: unused value') == 2


def test_lint_warning_outside_the_given_paths_is_ignored(linted):
    commit(
        linted,
        {'src/a.py': 'x = 1\ny = unused_value\nz = unused_value\n', 'src/b.py': '1\n'},
    )

    result = ks_check(linted, 'src/b.py')

    assert result.returncode == 0, result.stdout + result.stderr


def test_linter_that_fails_without_findings_stops_the_check(repo):
    commit(repo, {'kagestack.toml': manifest('false'), 'src/a.py': 'x = 1\n'})
    git(repo, 'checkout', '-b', 'feature')
    commit(repo, {'src/a.py': 'x = 2\n'})

    result = ks_check(repo)

    assert result.returncode == 2
    assert 'false' in result.stderr


def test_bad_warnings_table_stops_the_check(repo):
    commit(repo, {'kagestack.toml': '[warnings]\nlint = 3\n', 'src/a.py': 'x = 1\n'})
    git(repo, 'checkout', '-b', 'feature')
    commit(repo, {'src/a.py': 'x = 2\n'})

    result = ks_check(repo)

    assert result.returncode == 2
    assert 'lint must be a command or a list' in result.stderr


def test_new_warning_on_a_line_that_is_the_end_of_a_removed_line_fails(linted):
    commit(linted, {'src/a.py': 'x = 1\nunused_value\n'})

    result = ks_check(linted)

    assert result.returncode == 1, result.stdout + result.stderr
    assert 'src/a.py:2: unused value' in result.stdout


def test_warning_moved_to_a_new_indent_passes(linted):
    commit(linted, {'src/a.py': 'x = 1\nif x:\n    y = unused_value\n'})

    result = ks_check(linted)

    assert result.returncode == 0, result.stdout + result.stderr


def test_warnings_printed_to_stderr_count(repo):
    commit(
        repo,
        {
            'lint.py': LINTER.replace("unused)]')", "unused)]', file=sys.stderr)"),
            'kagestack.toml': manifest(f'{sys.executable} lint.py'),
            'src/a.py': 'x = 1\n',
        },
    )
    git(repo, 'checkout', '-b', 'feature')
    commit(repo, {'src/a.py': 'x = 1\ny = unused_value\n'})

    result = ks_check(repo)

    assert result.returncode == 1, result.stderr
    assert 'src/a.py:2: unused value' in result.stdout


def test_absolute_path_through_a_symlink_matches(repo, tmp_path_factory):
    link = tmp_path_factory.mktemp('links') / 'repo'
    link.symlink_to(repo)
    commit(
        repo,
        {
            'lint.py': LINTER,
            'kagestack.toml': manifest(f'{sys.executable} lint.py {link}/'),
            'src/a.py': 'x = 1\n',
        },
    )
    git(repo, 'checkout', '-b', 'feature')
    commit(repo, {'src/a.py': 'x = 1\ny = unused_value\n'})

    result = ks_check(repo)

    assert result.returncode == 1, result.stderr
    assert 'src/a.py:2: unused value' in result.stdout


def test_warning_moved_out_of_an_indent_passes(linted):
    commit(linted, {'src/a.py': 'if True:\n    y = unused_value\n'})
    git(linted, 'checkout', '-b', 'dedent')
    commit(linted, {'src/a.py': 'y = unused_value\n'})

    result = ks_check(linted, '--base', 'feature')

    assert result.returncode == 0, result.stdout + result.stderr
