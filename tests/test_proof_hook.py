import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = Path(__file__).parent.parent / 'hooks/proof.py'
KS = Path(sys.executable).parent / 'ks'


def git(repo, *args):
    return subprocess.run(
        ['git', '-C', repo, *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(repo, name):
    (repo / name).write_text(name)
    git(repo, 'add', name)
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', name)


def branch_with_work(tmp_path):
    repo = tmp_path / 'repo'
    git(tmp_path, 'init', '-q', '-b', 'main', str(repo))
    commit(repo, 'base')
    git(repo, 'update-ref', 'refs/remotes/origin/main', 'HEAD')
    git(repo, 'checkout', '-qb', 'work')
    commit(repo, 'change')
    return repo


def stop(repo, message, active=False, env=None):
    clean = {k: v for k, v in os.environ.items() if not k.startswith('KS_')}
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
        [KS, 'proof', shot], cwd=repo, capture_output=True, text=True, check=True
    )


def sent_back(output):
    served = json.loads(output)
    assert served['decision'] == 'block'
    return served['reason']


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


def test_reply_that_claims_nothing_finishes(tmp_path):
    repo = branch_with_work(tmp_path)

    assert stop(repo, 'Read the logs. The cause is the reaper TTL.') == ''


def test_reply_that_says_not_done_finishes(tmp_path):
    repo = branch_with_work(tmp_path)

    assert stop(repo, 'Not done yet: the export test still fails.') == ''


def test_branch_with_no_new_commits_finishes(tmp_path):
    repo = branch_with_work(tmp_path)
    git(repo, 'checkout', '-q', 'main')

    assert stop(repo, 'Done.') == ''


def test_outside_a_git_repo_finishes(tmp_path):
    assert stop(tmp_path, 'Done.') == ''


def test_switch_turns_it_off(tmp_path):
    repo = branch_with_work(tmp_path)

    assert stop(repo, 'Done.', env={'KS_PROOF': '0'}) == ''


def test_ks_proof_prints_where_it_saved(tmp_path):
    repo = branch_with_work(tmp_path)
    head = git(repo, 'rev-parse', 'HEAD')

    saved = Path(save_proof(repo, tmp_path).stdout.strip())

    assert saved.parent.name == head
    assert saved.read_bytes() == b'png'


@pytest.mark.parametrize(
    'reply',
    [
        'Done. Screenshot attached.',
        'Fixed, 1,213 stuck calls now dial.',
        'Merged and deployed.',
        'I fixed the export and pushed it.',
        'The pull request is merged.',
        'The new page is live.',
        'Ran the job again and it works now.',
    ],
)
def test_each_form_of_claim_is_sent_back(tmp_path, reply):
    repo = branch_with_work(tmp_path)

    assert sent_back(stop(repo, reply))


@pytest.mark.parametrize(
    'reply',
    [
        'Once the build is done I will check the logs.',
        'Done when every slice is green.',
        'Which row is fixed in the table?',
        'The fixed width layout breaks on phones.',
        'Nothing is done on the export yet.',
        'This cannot be fixed without a migration.',
        'Merged PRs list shows three open.',
        'The job reads the `done` flag.',
        'The dialog says "Shipped!" when it finishes.',
    ],
)
def test_ordinary_words_that_are_not_claims_finish(tmp_path, reply):
    repo = branch_with_work(tmp_path)

    assert stop(repo, reply) == ''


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


def test_ks_proof_refuses_an_empty_file(tmp_path):
    repo = branch_with_work(tmp_path)
    empty = tmp_path / 'empty.txt'
    empty.write_text('')

    result = subprocess.run(
        [KS, 'proof', empty], cwd=repo, capture_output=True, text=True
    )

    assert result.returncode == 2
    assert 'empty' in result.stderr
