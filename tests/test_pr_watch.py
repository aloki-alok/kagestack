import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

KS = Path(sys.executable).parent / 'ks'

FAKE_GH = """#!{python}
import json, subprocess, sys
from pathlib import Path
here = Path(__file__).parent
args = sys.argv[1:]
with (here / 'calls.jsonl').open('a') as calls:
    calls.write(json.dumps(args) + '\\n')
polls = here / 'polls'
count = int(polls.read_text()) if polls.exists() else 0
if args[:2] == ['pr', 'view']:
    count += 1
    polls.write_text(str(count))
states = json.loads((here / 'states.json').read_text())
state = states[min(count - 1, len(states) - 1)]
if args[:2] == ['pr', 'view']:
    if state.get('other_watch'):
        other = subprocess.run([state['other_watch'], 'pr-watch', '12', '--timeout', '0'], capture_output=True, text=True)
        (here / 'other-output').write_text(other.stdout)
    print(json.dumps(state['pr']))
elif args[:2] == ['pr', 'checks']:
    print(json.dumps(state['checks']))
    sys.exit(1 if any(c['bucket'] == 'fail' for c in state['checks']) else 0)
elif args[:2] == ['api', 'graphql']:
    threads = [
        {{'id': t['thread'], 'isResolved': t.get('resolved', False),
          'comments': {{'nodes': [{{'databaseId': t['id'], 'body': t['body'],
                                   'author': t['user'] and {{'login': t['user']}},
                                   'path': t['path'], 'line': t['line']}}]}}}}
        for t in state.get('threads', [])
    ]
    pull = {{'reviewThreads': {{'nodes': threads}}}}
    print(json.dumps({{'data': {{'repository': {{'pullRequest': pull}}}}}}))
elif args[:2] == ['run', 'view']:
    with (here / 'logs.jsonl').open('a') as logs:
        logs.write(json.dumps(args) + '\\n')
    if state['log'] is None:
        print('failed to get run log: log not found', file=sys.stderr)
        sys.exit(1)
    print(state['log'])
else:
    print('unexpected: ' + ' '.join(args), file=sys.stderr)
    sys.exit(4)
"""

RUN = 'https://github.com/acme/shop/actions/runs/4242/job/7'


def pr(state='OPEN', merge='BLOCKED'):
    return {
        'number': 12,
        'url': 'https://github.com/acme/shop/pull/12',
        'state': state,
        'mergeStateStatus': merge,
        'baseRefName': 'main',
        'headRefName': 'free-shipping',
    }


def check(bucket, name='test'):
    return {'name': name, 'bucket': bucket, 'link': RUN}


def thread(number, body='this crashes on zero'):
    return {
        'thread': f'T{number}',
        'id': number,
        'user': 'reviewer',
        'path': 'shipping.py',
        'line': 7,
        'body': body,
    }


class FakeGithub:
    def __init__(self, root, git=True):
        self.cache = root / 'cache'
        self.bin = root / 'bin'
        self.bin.mkdir()
        gh = self.bin / 'gh'
        gh.write_text(FAKE_GH.format(python=sys.executable))
        gh.chmod(0o755)
        self.repo = root / 'repo'
        self.repo.mkdir()
        if git:
            subprocess.run(['git', 'init', '-q'], cwd=self.repo, check=True)

    def serve(self, *states):
        (self.bin / 'states.json').write_text(json.dumps(list(states)))
        (self.bin / 'polls').unlink(missing_ok=True)

    def calls(self):
        lines = (self.bin / 'calls.jsonl').read_text().splitlines()
        return [json.loads(line) for line in lines]

    def watch(self, *args):
        env = {
            **os.environ,
            'PATH': f'{self.bin}{os.pathsep}{os.environ["PATH"]}',
            'XDG_CACHE_HOME': str(self.cache),
        }
        return subprocess.run(
            [KS, 'pr-watch', '12', '--interval', '0', *args],
            cwd=self.repo,
            env=env,
            capture_output=True,
            text=True,
            check=False,
        )


@pytest.fixture
def github(tmp_path):
    return FakeGithub(tmp_path)


def polls(github):
    return int((github.bin / 'polls').read_text())


def test_failed_check_prints_its_name_and_the_end_of_its_log(github):
    log = '\n'.join(
        f'test\tRun tests\t2026-11-28T10:00:{n:02d}.0000000Z line {n}'
        for n in range(80)
    )
    github.serve(
        {'pr': pr(), 'checks': [check('pass', 'lint'), check('fail')], 'log': log}
    )

    result = github.watch()

    assert result.returncode == 1
    assert result.stdout.splitlines()[0] == 'failed: test'
    assert 'line 79' in result.stdout
    assert 'line 20\n' not in result.stdout
    assert '2026-11-28T10' not in result.stdout
    assert len(result.stdout.splitlines()) < 45


def test_waits_through_pending_checks_until_they_pass(github):
    pending = {'pr': pr(), 'checks': [check('pending')]}
    green = {'pr': pr(merge='CLEAN'), 'checks': [check('pass')]}
    github.serve(pending, pending, green)

    result = github.watch()

    assert result.returncode == 0
    assert result.stdout.splitlines()[0] == 'checks green, ready to merge'
    assert polls(github) == 3


def test_green_checks_with_a_review_still_required(github):
    github.serve({'pr': pr(merge='BLOCKED'), 'checks': [check('pass')]})

    result = github.watch()

    assert result.returncode == 0
    assert result.stdout.splitlines()[0] == 'checks green, waiting on review'


def test_conflict_is_reported_before_failed_checks(github):
    github.serve({'pr': pr(merge='DIRTY'), 'checks': [check('fail')], 'log': 'boom'})

    result = github.watch()

    assert result.returncode == 1
    assert result.stdout.splitlines()[0] == 'conflict: rebase free-shipping on main'


def test_merged_pull_request_ends_the_watch(github):
    github.serve({'pr': pr(state='MERGED'), 'checks': [check('pending')]})

    result = github.watch()

    assert result.returncode == 0
    assert (
        result.stdout.splitlines()[0] == 'merged: https://github.com/acme/shop/pull/12'
    )


def test_new_review_thread_is_reported_once(github):
    state = {
        'pr': pr(),
        'checks': [check('pending')],
        'threads': [thread(901), {**thread(902), 'resolved': True}],
    }
    github.serve(state)

    first = github.watch()
    github.serve(state)
    second = github.watch('--timeout', '0')

    assert first.returncode == 1
    assert first.stdout.splitlines()[0] == 'new review comments: 1'
    assert (
        'reviewer on shipping.py:7 (comment 901): this crashes on zero' in first.stdout
    )
    assert '902' not in first.stdout
    assert second.returncode == 3
    assert second.stdout.splitlines()[0] == 'still waiting on: test'


def test_conflict_leaves_unreported_comments_for_the_next_watch(github):
    state = {'pr': pr(), 'checks': [check('pending')], 'threads': [thread(901)]}
    github.serve({**state, 'pr': pr(merge='DIRTY')})
    conflict = github.watch('--timeout', '0')
    assert conflict.stdout.startswith('conflict:')
    assert '901' not in conflict.stdout

    github.serve(state)
    after = github.watch('--timeout', '0')
    assert '(comment 901)' in after.stdout
    assert github.watch('--timeout', '0').returncode == 3


def test_reply_in_a_seen_thread_is_reported_again(github):
    github.serve({'pr': pr(), 'checks': [check('pending')], 'threads': [thread(901)]})
    github.watch()
    reply = {**thread(901), 'id': 905, 'body': 'still crashes'}
    github.serve({'pr': pr(), 'checks': [check('pending')], 'threads': [reply]})

    result = github.watch('--timeout', '0')

    assert result.returncode == 1
    assert '(comment 905): still crashes' in result.stdout


def test_overlapping_watchers_report_each_comment_once(github):
    pending = {'pr': pr(), 'checks': [check('pending')]}
    current = {**pending, 'threads': [thread(901)]}
    reply = {**thread(901), 'id': 905, 'body': 'one more issue'}
    github.serve(
        pending,
        {**current, 'other_watch': str(KS)},
        current,
        {**pending, 'threads': [reply]},
    )

    result = github.watch('--timeout', '10')
    assert '(comment 901)' in (github.bin / 'other-output').read_text()
    assert '(comment 901)' not in result.stdout
    assert '(comment 905)' in result.stdout


def test_upgrade_preserves_seen_comments_and_keeps_review_text_out_of_cache(github):
    cache = github.cache / 'kagestack/pr-watch'
    cache.mkdir(parents=True)
    (cache / 'acme-shop-12.json').write_text('{"T901":901}')
    github.serve(
        {
            'pr': pr(),
            'checks': [check('pending')],
            'threads': [thread(901), thread(902, 'private-review')],
        }
    )
    result = github.watch('--timeout', '0')
    assert '(comment 901)' not in result.stdout
    assert '(comment 902): private-review' in result.stdout
    assert all(
        b'private-review' not in p.read_bytes() for p in cache.iterdir() if p.is_file()
    )


def test_damaged_legacy_cache_warns_and_favors_showing_the_comment(github):
    cache = github.cache / 'kagestack/pr-watch'
    cache.mkdir(parents=True)
    (cache / 'acme-shop-12.json').write_text('{"T901":')
    github.serve({'pr': pr(), 'checks': [check('pending')], 'threads': [thread(901)]})

    first = github.watch('--timeout', '0')
    assert '(comment 901)' in first.stdout
    assert 'cache' in first.stderr
    assert github.watch('--timeout', '0').returncode == 3


def test_one_log_read_per_failed_run(github):
    github.serve(
        {
            'pr': pr(),
            'checks': [check('fail', 'test'), check('fail', 'types')],
            'log': 'x',
        }
    )

    result = github.watch()

    logs = (github.bin / 'logs.jsonl').read_text().splitlines()
    assert result.stdout.splitlines()[0] == 'failed: test, types'
    assert len(logs) == 1
    assert json.loads(logs[0])[:4] == ['run', 'view', '4242', '--log-failed']


def test_failed_log_shows_the_first_error_and_the_summary(github):
    setup = [f'test\tinstall\t2026-11-28T10:00:00.0Z step {n}' for n in range(200)]
    error = [
        'test\tRun tests\t2026-11-28T10:01:00.0Z not ok 1 - tokens replace the old ones',
        "test\tRun tests\t2026-11-28T10:01:00.0Z   name: 'AssertionError'",
        'test\tRun tests\t2026-11-28T10:01:00.0Z   expected: 0',
    ]
    noise = [f'test\tRun tests\t2026-11-28T10:01:01.0Z ok {n}' for n in range(300)]
    summary = ['test\tRun tests\t2026-11-28T10:02:00.0Z 217 passed, 2 failed']
    log = '\n'.join(setup + error + noise + summary)
    github.serve({'pr': pr(), 'checks': [check('fail')], 'log': log})

    result = github.watch()

    assert 'not ok 1 - tokens replace the old ones' in result.stdout
    assert 'expected: 0' in result.stdout
    assert '217 passed, 2 failed' in result.stdout
    assert 'step 199' not in result.stdout
    assert len(result.stdout.splitlines()) < 45


def test_checks_and_logs_come_from_the_pull_requests_own_repo(github):
    github.serve({'pr': pr(), 'checks': [check('fail')], 'log': 'boom'})

    github.watch()

    for call in github.calls():
        if call[:2] in (['pr', 'checks'], ['run', 'view']):
            assert call[-2:] == ['-R', 'acme/shop'], call


def test_comment_from_a_deleted_account_is_still_reported(github):
    github.serve({'pr': pr(), 'checks': [], 'threads': [{**thread(901), 'user': None}]})

    result = github.watch()

    assert result.returncode == 1
    assert 'ghost on shipping.py:7 (comment 901)' in result.stdout


def test_outdated_comment_names_its_file(github):
    github.serve({'pr': pr(), 'checks': [], 'threads': [{**thread(901), 'line': None}]})

    result = github.watch()

    assert 'reviewer on shipping.py, outdated (comment 901)' in result.stdout


def test_expired_log_still_names_the_failed_check(github):
    github.serve({'pr': pr(), 'checks': [check('fail')], 'log': None})

    result = github.watch()

    assert result.returncode == 1
    assert result.stdout.splitlines()[:2] == [
        'failed: test',
        f'log not available: {RUN}',
    ]


def test_seen_comments_are_remembered_outside_a_git_checkout(tmp_path):
    github = FakeGithub(tmp_path, git=False)
    state = {'pr': pr(), 'checks': [check('pending')], 'threads': [thread(901)]}
    github.serve(state)
    first = github.watch()
    github.serve(state)

    second = github.watch('--timeout', '0')

    assert first.returncode == 1
    assert second.returncode == 3


@pytest.mark.parametrize(
    ('merge', 'says'),
    [
        ('BEHIND', 'checks green, branch is behind main'),
        ('DRAFT', 'checks green, still a draft'),
    ],
)
def test_green_checks_say_what_still_blocks_the_merge(github, merge, says):
    github.serve({'pr': pr(merge=merge), 'checks': [check('pass')]})

    result = github.watch()

    assert result.stdout.splitlines()[0] == says


def test_unknown_merge_state_is_polled_again(github):
    github.serve(
        {'pr': pr(merge='UNKNOWN'), 'checks': [check('pass')]},
        {'pr': pr(merge='CLEAN'), 'checks': [check('pass')]},
    )

    result = github.watch()

    assert result.stdout.splitlines()[0] == 'checks green, ready to merge'
    assert polls(github) == 2
