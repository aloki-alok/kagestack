import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path

import pytest
from test_proof_command import judge_env

HOOK = Path(__file__).parent.parent / 'hooks/proof.py'
KS = Path(sys.executable).parent / 'ks'


def git(repo, *args):
    return subprocess.run(
        ['git', '-C', repo, *args], check=True, capture_output=True, text=True
    ).stdout.strip()


OLD = {
    'GIT_COMMITTER_DATE': '2020-01-01T00:00:00',
    'GIT_AUTHOR_DATE': '2020-01-01T00:00:00',
}


def commit(repo, name, env=None):
    (repo / name).write_text(name)
    git(repo, 'add', name)
    subprocess.run(
        ['git', '-C', repo, '-c', 'user.name=t', '-c', 'user.email=t@t']
        + ['commit', '-qm', name],
        check=True,
        capture_output=True,
        env={**os.environ, **(env or {})},
    )


def branch_with_work(tmp_path):
    repo = tmp_path / 'repo'
    git(tmp_path, 'init', '-q', '-b', 'main', str(repo))
    commit(repo, 'base', OLD)
    git(repo, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
    git(repo, 'checkout', '-qb', 'work')
    commit(repo, 'change', OLD)
    return repo


def stop(repo, message, active=False, env=None):
    clean = {k: v for k, v in os.environ.items() if not k.startswith(('KS_', 'XDG_'))}
    event = {
        'hook_event_name': 'Stop',
        'stop_hook_active': active,
        'last_assistant_message': message,
    }
    return subprocess.run(
        ['python3', HOOK],
        input=json.dumps(event),
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
        env={**clean, **(env or {})},
    ).stdout


def save_proof(repo, tmp_path):
    shot = tmp_path / 'shot.png'
    shot.write_bytes(b'png')
    return subprocess.run(
        [KS, 'proof', '--done-when', 'the export works', shot],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
        env=judge_env(tmp_path),
    )


def sent_back(output):
    served = json.loads(output)
    assert served['decision'] == 'block'
    return served['reason']


def test_only_a_live_proof_allows_a_status_update(tmp_path):
    repo = branch_with_work(tmp_path)
    message = 'Proof is still running.'
    assert sent_back(stop(repo, message))
    probe = tmp_path / 'probe.py'
    probe.write_text(
        f'import sys\nsys.path.insert(0, {str(Path(__file__).parent)!r})\n'
        'from test_proof_hook import stop, sent_back\n'
        f'assert stop(".", {message!r}) == ""\n'
        'assert sent_back(stop(".", "Fixed. Proof is still running."))\n'
    )
    result = subprocess.run(
        [
            KS,
            'proof',
            '--done-when',
            'only the status gets through',
            '--run',
            shlex.join([sys.executable, str(probe)]),
        ],
        cwd=repo,
        capture_output=True,
        text=True,
        env=judge_env(tmp_path, 'FAIL'),
    )

    assert 'judge did not pass' in result.stderr
    assert sent_back(stop(repo, message))


def test_done_claim_on_new_commits_without_proof_is_sent_back(tmp_path):
    repo = branch_with_work(tmp_path)

    assert 'ks proof' in sent_back(stop(repo, 'Fixed, the export now works.'))


def test_saved_proof_for_head_lets_the_claim_through(tmp_path):
    repo = branch_with_work(tmp_path)
    save_proof(repo, tmp_path)

    assert stop(repo, 'Done. Screenshot attached.') == ''


def test_proof_from_an_earlier_commit_does_not_count(tmp_path):
    repo = branch_with_work(tmp_path)
    save_proof(repo, tmp_path)
    commit(repo, 'later')

    assert sent_back(stop(repo, 'Shipped.'))


def test_claim_is_sent_back_again_on_the_second_stop(tmp_path):
    repo = branch_with_work(tmp_path)

    assert sent_back(stop(repo, 'Merged and deployed.', active=True))


def test_branch_with_no_new_commits_finishes(tmp_path):
    repo = branch_with_work(tmp_path)
    git(repo, 'checkout', '-q', 'main')

    assert stop(repo, 'Done.') == ''


def test_outside_a_git_repo_finishes(tmp_path):
    assert stop(tmp_path, 'Done.') == ''


def test_switch_turns_it_off(tmp_path):
    repo = branch_with_work(tmp_path)

    assert stop(repo, 'Done.', env={'KS_PROOF': '0'}) == ''


def test_a_file_dropped_in_the_proof_folder_is_not_proof(tmp_path):
    repo = branch_with_work(tmp_path)
    head = git(repo, 'rev-parse', 'HEAD')
    folder = repo / '.git/kagestack-proof' / head
    folder.mkdir(parents=True)
    (folder / 'shot.png').write_bytes(b'png')

    assert sent_back(stop(repo, 'Done.'))


@pytest.mark.parametrize(
    'reply',
    [
        'Shipped it.',
        'Deployed to staging.',
        'Tests are done, 3 failed.',
        'Read the logs. The cause is the reaper TTL.',
    ],
)
def test_any_reply_on_unproven_commits_is_sent_back_whatever_its_words(tmp_path, reply):
    repo = branch_with_work(tmp_path)

    assert sent_back(stop(repo, reply))


def test_an_empty_proof_folder_is_not_proof(tmp_path):
    repo = branch_with_work(tmp_path)
    head = git(repo, 'rev-parse', 'HEAD')
    (repo / '.git/kagestack-proof' / head).mkdir(parents=True)

    assert sent_back(stop(repo, 'Done.'))


def test_not_verified_always_finishes_so_the_agent_can_escape(tmp_path):
    repo = branch_with_work(tmp_path)

    assert stop(repo, 'Not verified: the fix is merged but I had no data.') == ''


@pytest.mark.parametrize('event', ['[]', 'null', '{"last_assistant_message": 5}'])
def test_input_of_the_wrong_shape_finishes(tmp_path, event):
    repo = branch_with_work(tmp_path)
    result = subprocess.run(
        ['python3', HOOK], input=event, cwd=repo, capture_output=True, text=True
    )

    assert (result.returncode, result.stdout) == (0, '')


def run_hook(cwd, cache, event, *args):
    return subprocess.run(
        ['python3', HOOK, *args],
        input=json.dumps(event),
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, 'XDG_CACHE_HOME': str(cache)},
    ).stdout


def prompt(cwd, cache, session='s1'):
    return subprocess.run(
        ['python3', HOOK.parent / 'gate.py'],
        input=json.dumps({'session_id': session}),
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, 'XDG_CACHE_HOME': str(cache)},
    ).stdout


def stop_in_session(repo, cache, message, session='s1'):
    event = {'session_id': session, 'last_assistant_message': message}
    return run_hook(repo, cache, event)


def test_commits_from_before_the_session_are_not_gated(tmp_path):
    repo = branch_with_work(tmp_path)
    assert prompt(repo, tmp_path / 'cache') == ''

    assert stop_in_session(repo, tmp_path / 'cache', 'The cause is the TTL.') == ''


def test_a_commit_made_during_the_session_is_gated(tmp_path):
    repo = branch_with_work(tmp_path)
    prompt(repo, tmp_path / 'cache')
    commit(repo, 'mine')

    assert sent_back(stop_in_session(repo, tmp_path / 'cache', 'Shipped it.'))


def test_a_repo_entered_after_the_first_prompt_is_still_gated(tmp_path):
    repo = branch_with_work(tmp_path)
    prompt(tmp_path, tmp_path / 'cache')
    started = tmp_path / 'cache/kagestack/sessions/s1'
    started.write_text(str(int(time.time()) - 100))
    stamp = f'@{int(time.time()) - 50}'
    commit(repo, 'mine', {'GIT_COMMITTER_DATE': stamp, 'GIT_AUTHOR_DATE': stamp})
    prompt(repo, tmp_path / 'cache')

    assert sent_back(stop_in_session(repo, tmp_path / 'cache', 'Shipped it.'))


def test_checking_out_an_older_branch_is_not_gated(tmp_path):
    repo = branch_with_work(tmp_path)
    git(repo, 'checkout', '-q', 'main')
    git(repo, 'checkout', '-qb', 'other')
    commit(repo, 'theirs', OLD)
    prompt(repo, tmp_path / 'cache')
    git(repo, 'checkout', '-q', 'work')

    assert stop_in_session(repo, tmp_path / 'cache', 'Read it.') == ''


def test_another_sessions_start_does_not_count(tmp_path):
    repo = branch_with_work(tmp_path)
    prompt(repo, tmp_path / 'cache', session='other')

    assert sent_back(stop_in_session(repo, tmp_path / 'cache', 'Shipped it.'))


def test_unwritable_cache_never_breaks_a_prompt(tmp_path):
    cache = tmp_path / 'cache'
    cache.write_text('a file, not a folder')

    assert prompt(tmp_path, cache) == ''


def test_a_record_without_a_pass_verdict_is_not_proof(tmp_path):
    repo = branch_with_work(tmp_path)
    head = git(repo, 'rev-parse', 'HEAD')
    folder = repo / '.git/kagestack-proof' / head
    folder.mkdir(parents=True)
    (folder / 'run-1.json').write_text('')
    (folder / 'run-2.json').write_text('{"verdict": "FAIL"}')
    (folder / 'run-3.json').write_text('{"verdict": "PASSED"}')

    assert sent_back(stop(repo, 'Done.'))


def test_a_pass_verdict_after_a_greeting_line_is_proof(tmp_path):
    repo = branch_with_work(tmp_path)
    head = git(repo, 'rev-parse', 'HEAD')
    folder = repo / '.git/kagestack-proof' / head
    folder.mkdir(parents=True)
    (folder / 'run-1.json').write_text('{"verdict": "Ryu,\\nPASS: it works."}')

    assert stop(repo, 'Done.') == ''
