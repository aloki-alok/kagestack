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
        'lockf -k ~/.heavy-work.lock npx tsc',
        'flock -o -w 60 /tmp/a.lock npx tsc',
        '/usr/bin/flock -w 0.5 /tmp/a.lock npx tsc',
        "lockf -k ~/.heavy-work.lock sh -c 'cd app && npx tsc'",
        'cd app && CI=1 bash -c "npx tsc"',
        r"flock -o /tmp/a.lock sh -c 'cd '\''my app'\'' && npx tsc'",
        r"lockf /tmp/a sh -c 'pytest -k '\''a and b'\''; npx tsc'",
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
        "lockf -k ~/.heavy-work.lock sh -c 'mac-heavy-run npx tsc'",
        "sh -c 'ls'; mac-heavy-run bash -c 'npx tsc'",
        r"sh -c 'echo '\''a; npx tsc'\'''",
        'git commit -m "stop; sh -c \'npx tsc\' is slow"',
    ):
        assert reason(hook(tmp_path, command)) == '', command


def test_every_broken_rule_is_named_once(tmp_path):
    said = reason(hook(tmp_path, 'npx tsc; npx tsc; npx next dev --webpack'))

    assert said.count('mac-heavy-run') == 1
    assert 'without --webpack' in said


def test_a_rule_can_also_need_text_that_sits_inside_quotes(tmp_path):
    rules = [
        {
            'command': r'ssh\b',
            'with': r'[<>][ \t]*/dev/tcp/',
            'instead': 'Use a python3 socket check.',
        }
    ]
    for command in (
        'ssh web \'timeout 6 bash -c "</dev/tcp/mail.example.com/465"\'',
        'cd app && ssh web "exec 3<>/dev/tcp/10.0.0.1/22"',
        "ssh web bash <<'EOF'\n: > /dev/tcp/10.0.0.1/22\nEOF",
    ):
        assert 'python3' in reason(hook(tmp_path, command, rules)), command
    for command in (
        "ssh web 'uptime'",
        "ssh web 'grep -rn /dev/tcp/ /etc'",
        'git commit -m "ssh web: stop </dev/tcp/host/22 checks"',
        'bash -c "</dev/tcp/localhost/3000"',
    ):
        assert reason(hook(tmp_path, command, rules)) == '', command


def test_no_rules_file_means_no_check(tmp_path):
    assert reason(hook(tmp_path, 'npx tsc', rules=None)) == ''


def test_other_tools_are_left_alone(tmp_path):
    assert reason(hook(tmp_path, 'npx tsc', tool='Monitor')) == ''


def test_a_broken_rules_file_says_so_and_blocks_nothing(tmp_path):
    for rules in (
        '{not json',
        [{'command': '('}],
        [{'instead': 'x'}],
        [{'command': 'x', 'instead': 'x', 'with': '('}],
        {'command': 'x'},
    ):
        result = hook(tmp_path, 'ls', rules=rules)

        assert result.returncode == 1, rules
        assert result.stdout == ''
        assert 'commands.json' in result.stderr
        assert 'Traceback' not in result.stderr
