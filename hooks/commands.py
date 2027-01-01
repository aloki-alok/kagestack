import json
import os
import re
import sys
from pathlib import Path

from shell import COMMAND_BREAK, PREFIXES, code_only, without_heredoc_bodies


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


def replacements(command, rules):
    code = code_only(without_heredoc_bodies(command))
    commands = [part.lstrip() for part in COMMAND_BREAK.split(code)]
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
