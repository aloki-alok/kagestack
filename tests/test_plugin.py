import json
import os
import re
import shlex
import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).parent.parent
KS = Path(sys.executable).parent / 'ks'


def test_one_version_everywhere():
    plugin = json.loads((ROOT / '.claude-plugin/plugin.json').read_text())
    project = tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']
    printed = subprocess.run(
        [KS, '--version'], check=True, capture_output=True, text=True
    )

    assert project['version'] == plugin['version']
    assert printed.stdout.strip() == f'ks {plugin["version"]}'


def test_worker_hook_serves_worker_rules():
    served = json.loads((ROOT / 'hooks/worker.json').read_text())

    context = served['hookSpecificOutput']['additionalContext']
    assert context == (ROOT / 'hooks/worker.md').read_text()


def test_session_hook_serves_the_playbook_routes():
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']
    served = json.loads((ROOT / 'hooks/session.json').read_text())

    command = hooks['SessionStart'][0]['hooks'][0]['command']
    assert command == 'cat "${CLAUDE_PLUGIN_ROOT}/hooks/session.json"'
    assert served['hookSpecificOutput']['hookEventName'] == 'SessionStart'
    context = served['hookSpecificOutput']['additionalContext']
    assert context == (ROOT / 'hooks/session.md').read_text()
    skills = {skill.name for skill in (ROOT / 'src/ks/skills').iterdir()}
    assert set(re.findall(r'`kagestack:([\w-]+)`', context)) == skills


def test_every_skill_is_named_after_its_folder():
    for skill in (ROOT / 'src/ks/skills').iterdir():
        assert f'\nname: {skill.name}\n' in (skill / 'SKILL.md').read_text()


def test_every_agent_a_playbook_starts_exists_under_its_name():
    agents = {
        path.stem: path.read_text() for path in (ROOT / 'src/ks/agents').glob('*.md')
    }
    playbooks = ''.join(
        path.read_text() for path in (ROOT / 'src/ks/skills').glob('*/SKILL.md')
    )

    started = set(re.findall(r'`kagestack:([\w-]+)` agent', playbooks))
    assert started
    assert started <= agents.keys()
    for name, text in agents.items():
        assert text.startswith(f'---\nname: {name}\n')


def test_edit_hook_runs_the_comment_check():
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']

    entry = hooks['PostToolUse'][0]
    assert entry['matcher'] == 'Edit|Write|MultiEdit'
    assert entry['hooks'][0]['command'] == (
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/check.py"'
    )


def test_bash_hook_runs_the_wait_check():
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']

    entry = hooks['PreToolUse'][0]
    assert entry['matcher'] == 'Bash'
    assert entry['hooks'][0]['command'] == (
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/wait.py"'
    )


def test_bash_hook_runs_the_command_rules():
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']

    assert hooks['PreToolUse'][0]['hooks'][1]['command'] == (
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/commands.py"'
    )


def test_compaction_start_runs_the_handoff_script():
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']

    entry = next(e for e in hooks['SessionStart'] if e.get('matcher') == 'compact')
    assert entry['hooks'][0]['command'] == (
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/handoff.py"'
    )
    assert (ROOT / 'hooks/handoff.py').is_file()


def test_stop_hooks_preserve_a_question_required_by_the_user(tmp_path):
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']
    transcript = tmp_path / 'session.jsonl'
    request = {'role': 'user', 'content': 'Wait for my signal before the rehearsal.'}
    transcript.write_text(json.dumps({'type': 'user', 'message': request}) + '\n')
    event = {
        'session_id': 'rehearsal',
        'transcript_path': str(transcript),
        'cwd': str(tmp_path),
        'stop_hook_active': False,
        'hook_event_name': 'Stop',
        'last_assistant_message': 'You asked me to wait for a signal.\n\nShould I run the rehearsal now?',
    }
    for hook in hooks['Stop'][0]['hooks']:
        command = hook['command'].replace('${CLAUDE_PLUGIN_ROOT}', str(ROOT))
        result = subprocess.run(
            shlex.split(command),
            input=json.dumps(event),
            capture_output=True,
            cwd=tmp_path,
            text=True,
            check=True,
            env={**os.environ, 'XDG_CONFIG_HOME': str(tmp_path)},
        )
        assert result.stdout == ''


def test_review_and_decide_gate_a_turn_and_proof_gates_going_live():
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']

    commands = [hook['command'] for hook in hooks['Stop'][0]['hooks']]
    assert commands == [
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/review.py"',
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/decide.py"',
    ]
    before = [hook['command'] for hook in hooks['PreToolUse'][0]['hooks']]
    assert 'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/proof.py"' in before
    assert (ROOT / 'hooks/review.py').is_file()
    assert (ROOT / 'hooks/decide.py').is_file()
    assert (ROOT / 'hooks/proof.py').is_file()


def door_lines():
    principles = (ROOT / 'src/ks/principles.md').read_text().splitlines()
    doors = [line[2:] for line in principles if line.startswith('- **One-way door')]
    doors += [line[2:] for line in principles if line.startswith('- **Two-way door')]
    return doors


def test_principles_define_both_doors_once():
    assert len(door_lines()) == 2


def test_session_and_worker_rules_quote_the_doors_word_for_word():
    for rules in ('hooks/session.md', 'hooks/worker.md'):
        text = (ROOT / rules).read_text()
        for door in door_lines():
            assert door in text, f'{rules} drifted from principles.md'


def user_lines():
    principles = (ROOT / 'src/ks/principles.md').read_text()
    section = principles.split('## With the user\n', 1)[1].split('\n## ', 1)[0]
    return [line[2:] for line in section.splitlines() if line.startswith('- **')]


def test_session_rules_quote_the_with_the_user_principles_word_for_word():
    lines = user_lines()
    text = (ROOT / 'hooks/session.md').read_text()

    assert len(lines) == 4
    for line in lines:
        assert line in text, 'hooks/session.md drifted from principles.md'


def heavy_work_line():
    principles = (ROOT / 'src/ks/principles.md').read_text().splitlines()
    (line,) = [x[2:] for x in principles if x.startswith('- **Heavy commands')]
    return line


def test_session_and_worker_rules_quote_the_heavy_work_rule_word_for_word():
    for rules in ('hooks/session.md', 'hooks/worker.md'):
        text = (ROOT / rules).read_text()
        assert heavy_work_line() in text, f'{rules} drifted from principles.md'


def test_the_heavy_work_command_runs_two_jobs_one_after_the_other(tmp_path):
    tool = 'lockf' if sys.platform == 'darwin' else 'flock'
    (command,) = re.findall(rf'`({tool} [^`]+)`', heavy_work_line())
    log = tmp_path / 'log'
    server = 'sleep 20 > /dev/null 2>&1 &'
    job = f"echo 'start' >> {log}; {server} sleep 0.3; echo end >> {log}; exit 7"
    (quote,) = re.findall(r'single quote inside it as `([^`]+)`', heavy_work_line())
    job = job.replace("'", quote)
    runs = [
        subprocess.Popen(
            command.replace('<command>', job),
            shell=True,
            env={**os.environ, 'HOME': str(tmp_path)},
        )
        for _ in range(2)
    ]

    assert [run.wait(10) for run in runs] == [7, 7]
    assert log.read_text().split() == ['start', 'end', 'start', 'end']


def test_one_way_door_names_the_target_before_a_production_write():
    assert any('name the exact target' in door for door in door_lines())


def test_prompt_hook_records_the_proof_baseline():
    hooks = json.loads((ROOT / 'hooks/hooks.json').read_text())['hooks']

    commands = [hook['command'] for hook in hooks['UserPromptSubmit'][0]['hooks']]
    assert commands == [
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/secrets.py"',
        'python3 "${CLAUDE_PLUGIN_ROOT}/hooks/gate.py"',
    ]
    assert (ROOT / 'hooks/secrets.py').is_file()
