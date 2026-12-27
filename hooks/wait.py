import json
import os
import re
import sys

from shell import (
    COMMAND_BREAK,
    PREFIXES,
    SHELL_STRING,
    code_only,
    without_heredoc_bodies,
)

SLEEP_LOOP_WORDS = [
    re.compile(rf'\b{word}\b') for word in ('(for|while|until)', 'do', 'sleep', 'done')
]

PR_WATCH = re.compile(r'\bks[ \t]+pr-watch\b')

WATCH_COMMAND = re.compile(
    PREFIXES + r'(watch[ \t]|gh[ \t]+((-R|--repo)[ \t=]+\S+[ \t]+)?'
    r'(run[ \t]+watch\b|pr[ \t]+checks\b.*[ \t](--watch|-w)\b))'
)

SHORTEST_BLOCKED_SLEEP = 30

SECONDS_PER_UNIT = {'': 1, 's': 1, 'm': 60, 'h': 3600, 'd': 86400}

SLEEP_COMMAND = re.compile(
    PREFIXES + r'sleep[ \t]+(?P<amount>\d+(?:\.\d+)?)(?P<unit>[smhd]?)[ \t]*$'
)

REDIRECT = re.compile(r'&>{1,2}[ \t]*[^\s;&|<>]*|\d?>{1,2}(?:&\d|[ \t]*[^\s;&|<>]*)')

COMMAND_AND_END = re.compile(r'([^;&|(){}`\n]*)(&&|[;&|(){}`\n]|$)')

COUNTED_LOOP = re.compile(
    r'\bfor[ \t]+\w+[ \t]+in[ \t]+(?P<items>[^;\n]*)[;\n]\s*do\b'
    r'(?P<body>(?:(?!\b(?:for|while|until|do|done)\b)[\s\S])*)\bdone\b'
)

COUNT = re.compile(r'\$\(seq[ \t]+(?:1[ \t]+)?(\d+)\)[ \t]*|\{1\.\.(\d+)\}[ \t]*')

PLAIN_WORDS = re.compile(r'[\w./:-]+(?:[ \t]+[\w./:-]+)*[ \t]*')

CLOSED = re.compile(r'[;\n]\s*$')

LOOP_BODY = re.compile(r'\bdo\b')

SLEEP_WORD = re.compile(r'\bsleep\b(?:[ \t]+(\d+(?:\.\d+)?)([smhd]?)(?=[\s;&|)]|$))?')


def rounds(items):
    counted = COUNT.fullmatch(items)
    if counted:
        return int(counted[1] or counted[2])
    return len(items.split()) if PLAIN_WORDS.fullmatch(items) else None


def seconds_slept(loop):
    times = rounds(loop['items'])
    sleeps = SLEEP_WORD.findall(loop['body'])
    closed = CLOSED.search(loop['body'][-200:])
    if not times or not closed or not sleeps or not all(sleep[0] for sleep in sleeps):
        return float('inf')
    return times * sum(
        float(amount) * SECONDS_PER_UNIT[unit] for amount, unit in sleeps
    )


def every_loop_ends_soon(code):
    slept = sum(map(seconds_slept, COUNTED_LOOP.finditer(code)))
    rest = COUNTED_LOOP.sub(' ', code)
    return slept < SHORTEST_BLOCKED_SLEEP and not LOOP_BODY.search(rest)


def sleeps_in_a_loop(command):
    position = 0
    for word in SLEEP_LOOP_WORDS:
        found = word.search(command, position)
        if not found:
            return False
        position = found.end()
    return True


def sleeps_too_long(code):
    for command, end in COMMAND_AND_END.findall(REDIRECT.sub('', code)):
        slept = SLEEP_COMMAND.match(command)
        if not slept or end == '&':
            continue
        if float(slept['amount']) * SECONDS_PER_UNIT[slept['unit']] >= (
            SHORTEST_BLOCKED_SLEEP
        ):
            return True
    return False


def waits(command, in_subagent):
    script = without_heredoc_bodies(command)
    code = code_only(script)
    commands = COMMAND_BREAK.split(code)
    if (
        (sleeps_in_a_loop(code) and not every_loop_ends_soon(code))
        or any(map(WATCH_COMMAND.match, commands))
        or any(map(PR_WATCH.search, commands))
        or (not in_subagent and sleeps_too_long(code))
    ):
        return True
    return any(
        waits(''.join(inner), in_subagent) for inner in SHELL_STRING.findall(script)
    )


BACKGROUND = (
    'This command waits in the foreground and blocks the session. Run it again '
    'with run_in_background: true and keep working until the notification '
    'arrives. For a pull request, background `ks pr-watch <number>`. For a '
    'GitHub Actions run, background `gh run watch <run-id> '
    '--exit-status`. To wait for any other condition, use the Monitor tool '
    'with an until-loop.'
)


def main():
    if os.environ.get('KS_WAIT') == '0':
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if event.get('tool_name') != 'Bash':
        return
    bash = event.get('tool_input') or {}
    in_subagent = bool(event.get('agent_id'))
    if bash.get('run_in_background') or not waits(
        bash.get('command') or '', in_subagent
    ):
        return
    decision = {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': BACKGROUND,
    }
    print(json.dumps({'hookSpecificOutput': decision}))


main()
