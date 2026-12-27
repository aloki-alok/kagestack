import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
KS = Path(sys.executable).parent / 'ks'
NOTE = """---
name: deploy-route
description: {description}
metadata:
  type: project
---

The site deploys from main.
"""
GOOD = NOTE.format(description='How the site deploys and what is left to do')


@pytest.fixture
def memory(tmp_path):
    folder = tmp_path / '.claude/projects/-home-sam/memory'
    folder.mkdir(parents=True)
    (folder / 'deploy.md').write_text(GOOD)
    (folder / 'MEMORY.md').write_text('- [Deploy](deploy.md): how it ships\n')
    return folder


def ks_memory(path):
    return subprocess.run(
        [KS, 'memory', str(path)], check=False, capture_output=True, text=True
    )


def assert_flagged(path, *expected):
    result = ks_memory(path)
    assert result.returncode == 1
    for text in expected:
        assert text in result.stdout


def test_a_clean_folder_passes(memory):
    result = ks_memory(memory)

    assert (result.returncode, result.stdout) == (0, '')


@pytest.mark.parametrize(
    'text',
    [
        'The site deploys from main.\n',
        NOTE.format(description=''),
        NOTE.format(description='Deploys'),
    ],
)
def test_a_note_search_cannot_find_is_flagged(memory, text):
    (memory / 'deploy.md').write_text(text)

    assert_flagged(memory, 'deploy.md', 'description')


def test_a_description_that_holds_the_history_is_flagged(memory):
    (memory / 'deploy.md').write_text(NOTE.format(description='shipped, ' * 40))

    assert_flagged(memory, 'deploy.md', '300')


def test_an_unknown_type_is_flagged(memory):
    (memory / 'deploy.md').write_text(GOOD.replace('type: project', 'type: misc'))

    assert_flagged(memory, 'deploy.md', 'type')


def test_an_index_link_to_a_missing_note_is_flagged(memory):
    (memory / 'MEMORY.md').write_text('- [Gone](gone.md): moved\n')

    assert_flagged(memory, 'MEMORY.md:1', 'gone.md')


def test_an_index_too_big_to_load_is_flagged(memory):
    (memory / 'MEMORY.md').write_text('- [Deploy](deploy.md): ships\n' * 900)

    assert_flagged(memory, 'MEMORY.md', '24 KB')


def test_an_index_can_set_a_lower_limit(memory):
    lines = '- [Deploy](deploy.md): ships\n' * 80
    (memory / 'MEMORY.md').write_text(lines)
    assert ks_memory(memory).returncode == 0

    (memory / 'MEMORY.md').write_text('Limit: 2 KB\n' + lines)

    assert_flagged(memory, 'MEMORY.md', '2 KB')


def live(*rows):
    return '## Live now\n' + '\n'.join(rows) + '\n\n## Rules\n- no date needed\n'


def test_live_rows_need_a_date_that_has_not_passed(memory):
    (memory / 'MEMORY.md').write_text(
        live(
            '- mail goes out (until 2020-01-02)',
            '- hole still open',
            '- sale runs (until 2999-01-01)',
            '- typo (until 2999-13-45)',
        )
    )

    result = ks_memory(memory)

    assert result.returncode == 1
    flagged = [line.split(': ')[0] for line in result.stdout.splitlines()]
    assert flagged == ['MEMORY.md:2', 'MEMORY.md:3', 'MEMORY.md:5']


def test_live_rows_stop_at_ten(memory):
    rows = ['- sale runs (until 2999-01-01)'] * 10
    (memory / 'MEMORY.md').write_text(live(*rows))
    assert ks_memory(memory).returncode == 0

    (memory / 'MEMORY.md').write_text(live(*rows, rows[0]))

    assert_flagged(memory, 'MEMORY.md', '11')


def test_one_note_is_checked_with_its_index_but_not_its_siblings(memory):
    (memory / 'old.md').write_text('no frontmatter\n')
    (memory / 'MEMORY.md').write_text('- [Gone](gone.md): moved\n')

    result = ks_memory(memory / 'deploy.md')

    assert 'gone.md' in result.stdout
    assert 'old.md' not in result.stdout


def edited(path):
    event = {'tool_name': 'Write', 'tool_input': {'file_path': str(path)}}
    return subprocess.run(
        ['python3', ROOT / 'hooks/check.py'],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=True,
        env={**os.environ, 'CLAUDE_PLUGIN_ROOT': str(ROOT)},
    ).stdout


def test_saving_a_bad_note_is_sent_back(memory):
    assert edited(memory / 'deploy.md') == ''
    (memory / 'deploy.md').write_text('no frontmatter\n')

    served = json.loads(edited(memory / 'deploy.md'))

    assert served['decision'] == 'block'
    assert 'deploy.md' in served['reason']
