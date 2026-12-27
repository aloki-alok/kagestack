import json
import os
import subprocess
from pathlib import Path

HOOK = Path(__file__).parent.parent / 'hooks/commands.py'

RULES = [
    {
        'command': r'(npx )?next dev\b.*--webpack\b',
        'instead': 'Run npx next dev without --webpack.',
    },
    {'command': r'(npx )?tsc\b', 'instead': 'Run mac-heavy-run npx tsc.'},
]


def hook(tmp_path, command, rules=RULES, tool='Bash'):
    folder = tmp_path / 'kagestack'
    folder.mkdir(exist_ok=True)
    if rules is not None:
        text = rules if isinstance(rules, str) else json.dumps(rules)
        (folder / 'commands.json').write_text(text)
    return subprocess.run(
        ['python3', HOOK],
        input=json.dumps({'tool_name': tool, 'tool_input': {'command': command}}),
        capture_output=True,
        text=True,
        timeout=5,
        env={**os.environ, 'XDG_CONFIG_HOME': str(tmp_path)},
    )


def reason(result):
    assert result.returncode == 0, result.stderr
    if not result.stdout:
        return ''
    served = json.loads(result.stdout)['hookSpecificOutput']
    assert served['hookEventName'] == 'PreToolUse'
    assert served['permissionDecision'] == 'deny'
    return served['permissionDecisionReason']


def test_a_listed_command_is_sent_back_with_what_to_run_instead(tmp_path):
    assert 'without --webpack' in reason(
        hook(tmp_path, 'npx next dev --webpack -p 3000')
    )


def test_a_listed_command_is_found_anywhere_in_the_line(tmp_path):
    for command in (
        'cd app && npx tsc --noEmit',
        '(cd app; tsc) | head',
        'CI=1 time npx tsc',
        'nice -n 10 npx tsc',
        'nohup npx tsc > out.log 2>&1 &',
        'TOKEN="a b" npx tsc',
        'if npx tsc; then echo ok; fi',
        'echo start\nnpx tsc',
    ):
        assert 'mac-heavy-run' in reason(hook(tmp_path, command)), command


def test_the_replacement_and_mentions_run(tmp_path):
    for command in (
        'mac-heavy-run npx tsc --noEmit',
        '"$HOME/bin/mac-heavy-run" npx tsc',
        'npx next dev -p 3000',
        'git commit -m "stop; npx tsc on the Mac"',
        "cat > notes.md <<'EOF'\nnpx tsc\nEOF",
        'grep -rn "next dev --webpack" docs',
        "mac-heavy-run bash -c 'cd app && npx tsc'",
    ):
        assert reason(hook(tmp_path, command)) == '', command


def test_every_broken_rule_is_named_once(tmp_path):
    said = reason(hook(tmp_path, 'npx tsc; npx tsc; npx next dev --webpack'))

    assert said.count('mac-heavy-run') == 1
    assert 'without --webpack' in said


def test_no_rules_file_means_no_check(tmp_path):
    assert reason(hook(tmp_path, 'npx tsc', rules=None)) == ''


def test_other_tools_are_left_alone(tmp_path):
    assert reason(hook(tmp_path, 'npx tsc', tool='Monitor')) == ''


def test_a_broken_rules_file_says_so_and_blocks_nothing(tmp_path):
    for rules in (
        '{not json',
        [{'command': '('}],
        [{'instead': 'x'}],
        {'command': 'x'},
    ):
        result = hook(tmp_path, 'ls', rules=rules)

        assert result.returncode == 1, rules
        assert result.stdout == ''
        assert 'commands.json' in result.stderr
        assert 'Traceback' not in result.stderr
