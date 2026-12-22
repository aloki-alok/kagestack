import json
import os
import subprocess
import sys
from pathlib import Path

KS = Path(sys.executable).parent / 'ks'
START = '2026-12-13T18:30:00Z'


def run(home, *options):
    return subprocess.run(
        [KS, 'weekly', '--week', '2026-12-14', *options],
        env={**os.environ, 'HOME': str(home), 'TZ': 'Asia/Kolkata'},
        capture_output=True,
        text=True,
    )


def write(home, name, events):
    path = home / '.claude/projects' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(event) + '\n' for event in events))
    return path


def stop(uid, *errors, timestamp=START):
    return dict(
        type='system',
        subtype='stop_hook_summary',
        uuid=uid,
        timestamp=timestamp,
        hookErrors=errors,
    )


def message(role, content):
    return dict(type=role, timestamp=START, message={'content': content})


def test_two_local_weeks_count_each_blocked_stop_once(tmp_path):
    blocked = stop('a', 'Your reply ends with a question', 'Commit secret has no proof')
    write(
        tmp_path,
        'project/first.jsonl',
        [
            message('user', 'secret'),
            stop('before', timestamp='2026-12-13T18:29:59Z'),
            blocked,
            stop('b'),
            stop('after', timestamp='2026-12-20T18:30:00Z'),
        ],
    )
    write(tmp_path, 'project/copy.jsonl', [blocked])
    write(tmp_path, 'project/first/subagents/agent.jsonl', [stop('side')])
    result = run(tmp_path, '--json')
    assert result.returncode == 0, result.stderr
    assert 'secret' not in result.stdout
    previous, current = json.loads(result.stdout)['weeks']
    assert previous['other']['stops'] == 1
    assert current['start'] == '2026-12-14'
    assert current['other']['stops'] == 2
    assert current['other']['blocked'] == 1
    assert current['other']['decide'] == current['other']['proof'] == 1
