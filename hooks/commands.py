import json
import os
import re
import sys
from pathlib import Path

from shell import (
    COMMAND_BREAK,
    PREFIXES,
    QUOTED,
    SHELL_STRING,
    code_only,
    shell_scripts,
    without_heredoc_bodies,
)

OPENS_SHELL = re.compile(rf'{PREFIXES}(?:ba|z|da)?sh[ \t]+-[a-z]*c[ \t]+{QUOTED}')

SHELL_STRING_IN_CHARGE = re.compile(
    rf'(?:^|{COMMAND_BREAK.pattern}){PREFIXES}(?P<shell>{SHELL_STRING.pattern})'
)


def rules_path():
    config = os.environ.get('XDG_CONFIG_HOME') or Path.home() / '.config'
    return Path(config) / 'kagestack' / 'commands.json'


def read_rules(path):
    return [
        (
            re.compile(f'{PREFIXES}(?:{rule["command"]})'),
            re.compile(rule.get('with', '')),
            str(rule['instead']),
        )
        for rule in json.loads(path.read_text())
    ]


def every_command(script):
    commands = [part.lstrip() for part in COMMAND_BREAK.split(code_only(script))]
    yield from commands
    if any(map(OPENS_SHELL.match, commands)):
        for found in SHELL_STRING_IN_CHARGE.finditer(script):
            yield from every_command(shell_scripts(found['shell'])[0])


def replacements(command, rules):
    commands = list(every_command(without_heredoc_bodies(command)))
    return [
        instead
        for listed, needed, instead in rules
        if needed.search(command) and any(map(listed.match, commands))
    ]


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    path = rules_path()
    if event.get('tool_name') != 'Bash' or not path.exists():
        return
    try:
        rules = read_rules(path)
    except (OSError, ValueError, KeyError, TypeError, re.error) as error:
        sys.exit(f'{path} was not read, so no command rule ran: {error!r}')
    command = (event.get('tool_input') or {}).get('command') or ''
    broken = replacements(command, rules)
    if not broken:
        return
    decision = {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': ' '.join(broken) + f' Rule from {path}.',
    }
    print(json.dumps({'hookSpecificOutput': decision}))


main()
