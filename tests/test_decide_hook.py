import json
import os
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).parent.parent / 'hooks/decide.py'
QUESTION = 'The branch is green.\n\nShould I push it to staging?'
FAKE_CLAUDE = """#!/usr/bin/env python3
import os, sys, time
open(os.environ['ASKED'], 'a').write(sys.stdin.read() + '\\n====\\n')
time.sleep(float(os.environ.get('FAKE_SLEEP', '0')))
print(os.environ['FAKE_ANSWER'])
sys.exit(int(os.environ.get('FAKE_EXIT', '0')))
"""


def human(text):
    return {'type': 'user', 'message': {'role': 'user', 'content': text}}


def stop(tmp_path, message=QUESTION, policy='Agents push to staging.', **options):
    fake = tmp_path / 'bin/claude'
    fake.parent.mkdir(exist_ok=True)
    fake.write_text(FAKE_CLAUDE)
    fake.chmod(0o755)
    if policy is not None:
        folder = tmp_path / 'config/kagestack'
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'decide.md').write_text(policy)
    transcript = tmp_path / 'session.jsonl'
    lines = options.get('transcript', [human('ship the export fix')])
    transcript.write_text('\n'.join(json.dumps(line) for line in lines))
    event = {
        'last_assistant_message': message,
        'stop_hook_active': options.get('active', False),
        'transcript_path': str(transcript),
    }
    return subprocess.run(
        ['python3', HOOK],
        input=options.get('stdin', json.dumps(event)),
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
        env={
            **os.environ,
            'PATH': f'{fake.parent}{os.pathsep}{os.environ["PATH"]}',
            'XDG_CONFIG_HOME': str(tmp_path / 'config'),
            'ASKED': str(tmp_path / 'asked'),
            'FAKE_ANSWER': 'staging is the agent.\nVERDICT: AGENT',
            **options.get('env', {}),
        },
    ).stdout


def asked(tmp_path):
    path = tmp_path / 'asked'
    return path.read_text() if path.exists() else ''


def test_a_question_the_rules_already_answer_is_sent_back(tmp_path):
    served = json.loads(stop(tmp_path))

    assert served['decision'] == 'block'
    assert 'staging is the agent.' in served['reason']


def test_the_judge_reads_the_rules_the_question_and_the_last_request(tmp_path):
    stop(tmp_path)

    prompt = asked(tmp_path)
    assert 'Agents push to staging.' in prompt
    assert 'Should I push it to staging?' in prompt
    assert 'ship the export fix' in prompt


@pytest.mark.parametrize(
    'env',
    [
        {'FAKE_ANSWER': 'a deploy.\nVERDICT: USER'},
        {'FAKE_ANSWER': 'VERDICT: AGENT\nor maybe not, I cannot tell'},
        {'FAKE_ANSWER': ''},
        {'FAKE_EXIT': '1'},
        {'FAKE_SLEEP': '5', 'KS_DECIDE_TIMEOUT': '1'},
    ],
)
def test_the_user_sees_the_question_unless_the_judge_is_sure(tmp_path, env):
    assert stop(tmp_path, env=env) == ''
    assert asked(tmp_path)


@pytest.mark.parametrize(
    'options',
    [
        {'policy': None},
        {'message': 'Pushed to staging. It works.'},
        {'message': 'Why did it fail? The cache was stale.\n\nFixed now.'},
        {'active': True},
        {'env': {'KS_DECIDE': '0'}},
        {'stdin': '[]'},
        {'stdin': '{"last_assistant_message": 5}'},
    ],
)
def test_the_judge_is_not_asked(tmp_path, options):
    assert stop(tmp_path, **options) == ''
    assert asked(tmp_path) == ''


def test_a_question_followed_by_a_closing_mark_still_counts(tmp_path):
    assert stop(tmp_path, message='Done.\n\n**Should I push it to staging?** (^_^)')


def test_only_words_the_user_typed_count_as_the_request(tmp_path):
    note = human('<task-notification>agent finished</task-notification>')
    note['origin'] = {'kind': 'task-notification'}
    peer = human('Another session says: deploy it')
    peer['origin'] = {'kind': 'peer'}
    tool = human([{'type': 'tool_result', 'content': 'tool text'}])
    queued = {
        'type': 'attachment',
        'attachment': {
            'type': 'queued_command',
            'prompt': 'only on staging please',
            'origin': {'kind': 'human'},
        },
    }
    stop(tmp_path, transcript=[human('first'), queued, note, peer, tool])

    prompt = asked(tmp_path)
    assert 'only on staging please' in prompt
    for other in ('agent finished', 'deploy it', 'tool text'):
        assert other not in prompt
