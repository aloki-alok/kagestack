import json
import os
import subprocess
from pathlib import Path

import pytest
from test_proof_command import judge_env, ks_proof

HOOK = Path(__file__).parent.parent / 'hooks/proof.py'
FAKE_GH = """#!/usr/bin/env python3
import json, os, sys
open(os.environ['GH_ASKED'], 'a').write(' '.join(sys.argv[1:]) + '\\n')
if not os.environ.get('GH_PR'):
    sys.exit(1)
print(os.environ['GH_PR'])
"""


def git(repo, *args):
    return subprocess.run(
        ['git', '-C', repo, '-c', 'user.name=t', '-c', 'user.email=t@t', *args],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def commit(repo, name):
    (repo / name).write_text(name)
    git(repo, 'add', name)
    git(repo, 'commit', '-qm', name)


@pytest.fixture
def repo(tmp_path):
    repo = tmp_path / 'repo'
    git(tmp_path, 'init', '-q', '-b', 'main', str(repo))
    commit(repo, 'base.py')
    git(repo, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
    git(repo, 'checkout', '-qb', 'work')
    commit(repo, 'change.py')
    return repo


def pull(repo, base='main', files=('change.py',), count=None):
    head = git(repo, 'rev-parse', 'HEAD')
    paths = [{'path': path} for path in files]
    seen = {'headRefOid': head, 'baseRefName': base, 'files': paths}
    return json.dumps({**seen, 'changedFiles': count or len(paths)})


def run(repo, command, pr='', cwd=None, env=None):
    fake = repo.parent / 'gh-bin/gh'
    fake.parent.mkdir(exist_ok=True)
    fake.write_text(FAKE_GH)
    fake.chmod(0o755)
    event = {'tool_name': 'Bash', 'tool_input': {'command': command}}
    result = subprocess.run(
        ['python3', HOOK],
        input=json.dumps(event),
        cwd=cwd or repo,
        capture_output=True,
        text=True,
        check=True,
        env={
            **os.environ,
            'PATH': f'{fake.parent}{os.pathsep}{os.environ["PATH"]}',
            'GH_ASKED': str(repo.parent / 'gh-asked'),
            'GH_PR': pr,
            **(env or {}),
        },
    )
    if not result.stdout:
        return ''
    served = json.loads(result.stdout)['hookSpecificOutput']
    assert served['permissionDecision'] == 'deny'
    return served['permissionDecisionReason']


def prove(repo):
    shot = repo.parent / 'shot.png'
    shot.write_bytes(b'png')
    result = ks_proof(
        repo, judge_env(repo.parent), '--done-when', 'the export works', str(shot)
    )
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    'command',
    [
        'gh pr merge 12 --squash',
        'gh pr merge --auto --squash',
        'git fetch && gh pr merge 12 -R o/r --merge',
        'sleep 1; GH_TOKEN=x gh pr merge 12',
    ],
)
def test_a_merge_without_proof_is_sent_back(repo, command):
    assert 'ks proof' in run(repo, command, pull(repo))


def test_a_merge_with_proof_goes_through(repo):
    prove(repo)

    assert run(repo, 'gh pr merge 12 --squash', pull(repo)) == ''


def test_proof_from_an_earlier_commit_does_not_count(repo):
    prove(repo)
    commit(repo, 'later.py')

    assert run(repo, 'gh pr merge 12', pull(repo))


@pytest.mark.parametrize('base', ['staging', 'staging-v2'])
def test_a_merge_into_staging_needs_no_proof(repo, base):
    assert run(repo, 'gh pr merge 12 --admin', pull(repo, base)) == ''


def test_a_merge_of_only_text_needs_no_proof(repo):
    assert run(repo, 'gh pr merge 12', pull(repo, files=['a.md', 'b.rst'])) == ''
    assert run(repo, 'gh pr merge 12', pull(repo, files=['a.md', 'b.py']))


def test_the_pull_request_named_in_the_command_is_the_one_checked(repo):
    run(repo, 'gh pr merge 12 --squash -R o/r --subject "a b"', pull(repo))
    run(repo, 'gh pr merge --repo=o/r feat/x --delete-branch', pull(repo))

    asked = (repo.parent / 'gh-asked').read_text().splitlines()
    assert asked[0].startswith('pr view 12 -R o/r --json')
    assert asked[1].startswith('pr view feat/x -R o/r --json')


def test_proof_is_looked_up_in_the_folder_the_command_enters(repo, tmp_path):
    prove(repo)

    command = f'cd {repo} && gh pr merge 12'
    assert run(repo, command, pull(repo), cwd=tmp_path) == ''


def test_a_pull_request_that_cannot_be_read_is_left_to_gh(repo):
    assert run(repo, 'gh pr merge 12', '') == ''


@pytest.mark.parametrize(
    'command',
    [
        'git push origin HEAD:main',
        'git push -q origin work:refs/heads/master',
        'git add . && git push --force-with-lease origin +HEAD:Production',
    ],
)
def test_a_direct_push_to_a_live_branch_needs_proof(repo, command):
    assert 'ks proof' in run(repo, command)
    prove(repo)
    assert run(repo, command) == ''


def test_a_bare_push_counts_as_the_current_branch(repo):
    assert run(repo, 'git push') == ''
    git(repo, 'checkout', '-q', 'main')
    commit(repo, 'direct.py')

    assert run(repo, 'git push')
    assert run(repo, 'git push origin main')


def test_a_push_with_nothing_new_or_only_text_goes_through(repo):
    git(repo, 'checkout', '-q', 'main')
    assert run(repo, 'git push origin main') == ''
    commit(repo, 'notes.md')

    assert run(repo, 'git push origin main') == ''


@pytest.mark.parametrize(
    'command',
    [
        'git push origin work',
        'git push origin HEAD:staging',
        'git push origin v1.2.0',
        'git push origin --delete main-old',
        'gh pr view 12',
        'echo "gh pr merge 12"',
        "git commit -m 'gh pr merge 12'",
    ],
)
def test_other_commands_are_left_alone(repo, command):
    assert run(repo, command, pull(repo)) == ''


def test_a_stated_reason_lets_an_unproven_merge_through(repo):
    reason = 'KS_NOT_VERIFIED="no carrier in the sandbox"'

    assert run(repo, f'{reason} gh pr merge 12', pull(repo)) == ''
    assert run(repo, 'KS_NOT_VERIFIED="" gh pr merge 12', pull(repo))


def test_the_switch_turns_it_off(repo):
    assert run(repo, 'gh pr merge 12', pull(repo), env={'KS_PROOF': '0'}) == ''


@pytest.mark.parametrize(
    ('verdict', 'counts'),
    [
        ('', False),
        ('FAIL', False),
        ('PASSED', False),
        ('Ryu,\nPASS: it works.', True),
    ],
)
def test_only_a_saved_pass_is_proof(repo, verdict, counts):
    folder = repo / '.git/kagestack-proof' / git(repo, 'rev-parse', 'HEAD')
    folder.mkdir(parents=True)
    (folder / 'shot.png').write_bytes(b'png')
    (folder / 'run-1.json').write_text(json.dumps({'verdict': verdict}))

    assert (run(repo, 'gh pr merge 12', pull(repo)) == '') is counts


@pytest.mark.parametrize('event', ['[]', 'null', '{"tool_input": 5}', 'x'])
def test_input_of_the_wrong_shape_is_ignored(repo, event):
    result = subprocess.run(
        ['python3', HOOK], input=event, cwd=repo, capture_output=True, text=True
    )
    assert (result.returncode, result.stdout) == (0, '')


@pytest.mark.parametrize(
    'command',
    [
        'git push origin main 2>&1 | tail -3',
        'git push origin > log',
        "git push origin main # don't wait",
        'cd "$PWD" && git push origin main',
        'cd -- . && git push origin main',
        'git -c user.name=x push origin main',
        'git --no-pager push origin main',
        'command git push origin main',
        'timeout 60 git push origin main',
        'nohup /usr/bin/git push origin main',
        'bash -c "git push origin main"',
        'echo $((1<<n))\ngit push origin main',
        'git push heroku main',
        'git push origin work main',
        '(cd / && ls) && git push origin main',
    ],
)
def test_a_push_is_seen_however_it_is_written(repo, command):
    git(repo, 'checkout', '-q', 'main')
    commit(repo, 'direct.py')

    assert run(repo, command)
    prove(repo)
    assert run(repo, command) == ''


@pytest.mark.parametrize(
    'command',
    [
        'gh -R o/r pr merge 12',
        'timeout 60 gh pr merge 12',
        'cd "$NOWHERE" && gh pr merge 12 -R o/r',
        'gh pr merge -st "subject" 12',
        'gh pr merge --squash --body "" 12',
        'gh pr merge --body "<b>x</b> (y); z" 12',
        "gh pr merge --body 'a\nb' 12",
    ],
)
def test_a_merge_is_seen_however_it_is_written(repo, command):
    assert run(repo, command, pull(repo))
    asked = (repo.parent / 'gh-asked').read_text()
    assert asked.startswith('pr view 12 ')


def test_a_push_follows_the_branch_git_would_push_to(repo):
    git(repo, 'remote', 'add', 'origin', str(repo.parent / 'none'))
    git(repo, 'branch', '-q', '--set-upstream-to=origin/main')
    git(repo, 'config', 'push.default', 'upstream')

    assert run(repo, 'git push')


@pytest.mark.parametrize(
    'command',
    [
        'gh pr merge 12 --disable-auto',
        'gh pr merge --help',
        'git push --tags',
        'git push --tags origin',
        'git push --dry-run origin main',
        'cat <<EOF\ngit push origin main\nEOF',
        'git push -o ci.skip origin work',
        'grep -n "|" git push origin main',
    ],
)
def test_a_command_that_ships_nothing_is_left_alone(repo, command):
    git(repo, 'checkout', '-q', 'main')
    commit(repo, 'direct.py')

    assert run(repo, command, pull(repo)) == ''


def test_a_merge_into_a_feature_branch_needs_no_proof(repo):
    assert run(repo, 'gh pr merge 12', pull(repo, 'feat/parent')) == ''


def test_a_merge_into_the_default_branch_needs_proof_whatever_its_name(repo):
    git(repo, 'update-ref', 'refs/remotes/origin/trunk', 'HEAD~1')
    git(repo, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/trunk')

    assert run(repo, 'gh pr merge 12', pull(repo, 'trunk'))


def test_files_github_did_not_list_count_as_code(repo):
    assert run(repo, 'gh pr merge 12', pull(repo, files=['a.md'], count=2))


def test_proof_made_in_one_worktree_counts_in_the_others(repo, tmp_path):
    other = tmp_path / 'other'
    git(repo, 'worktree', 'add', '-q', '-b', 'side', str(other))
    commit(other, 'side.py')
    seen = pull(other)
    assert run(repo, 'gh pr merge 12', seen)
    prove(other)

    assert run(repo, 'gh pr merge 12', seen) == ''


def test_git_dash_c_names_the_folder(repo, tmp_path):
    git(repo, 'checkout', '-q', 'main')
    commit(repo, 'direct.py')

    assert run(repo, f'git -C {repo} push origin main', cwd=tmp_path)


def test_a_reason_before_cd_covers_the_merge_after_it(repo, tmp_path):
    reason = f'KS_NOT_VERIFIED="no data" cd {repo} && gh pr merge 12'

    assert run(repo, reason, pull(repo), cwd=tmp_path) == ''
    assert run(repo, 'KS_NOT_VERIFIED=x gh pr view 1; gh pr merge 12', pull(repo))


@pytest.mark.parametrize('remote', ['mirror', 'https://host/r.git'])
def test_a_push_to_an_unknown_remote_is_compared_with_origin(repo, remote):
    git(repo, 'checkout', '-q', 'main')
    assert run(repo, f'git push {remote} main') == ''

    commit(repo, 'direct.py')
    assert run(repo, f'git push {remote} main')


def test_outside_the_checkout_the_agent_is_told_to_go_there(repo, tmp_path):
    prove(repo)
    command = 'gh pr merge 12 -R o/r'

    assert 'from inside that checkout' in run(repo, command, pull(repo), cwd=tmp_path)
    assert run(repo, f'cd {repo} && {command}', pull(repo), cwd=tmp_path) == ''


def test_a_push_that_cannot_be_compared_needs_proof(repo):
    git(repo, 'update-ref', '-d', 'refs/remotes/origin/main')

    assert run(repo, 'git push origin work:main')


def test_a_quoted_branch_name_reaches_github_whole(repo):
    run(repo, 'gh pr merge "feat/a&b;c" --squash', pull(repo))

    asked = (repo.parent / 'gh-asked').read_text()
    assert asked.startswith('pr view feat/a&b;c --json')


def test_staging_needs_no_proof_when_it_is_the_default_branch(repo):
    git(repo, 'update-ref', 'refs/remotes/origin/staging', 'HEAD~1')
    git(repo, 'symbolic-ref', 'refs/remotes/origin/HEAD', 'refs/remotes/origin/staging')

    assert run(repo, 'gh pr merge 12', pull(repo, 'staging')) == ''
