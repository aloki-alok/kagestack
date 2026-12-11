import json
import os
import re
import sys

import gate

ESCAPE = re.compile(r'\bnot verified\b', re.I)
JUDGED = ('run-', 'judged-')

VERDICT = re.compile(r'(PASS|FAIL)(?:[:.]\s.*|[:.]?)$')


def judged_pass(head):
    folder = gate.git(
        'rev-parse', '--path-format=absolute', '--git-path', f'kagestack-proof/{head}'
    )
    if not folder or not os.path.isdir(folder):
        return False
    records = [n for n in os.listdir(folder) if n.startswith(JUDGED)]
    return any(passed(verdict_of(os.path.join(folder, n))) for n in records)


def passed(verdict):
    lines = (VERDICT.match(line.strip(' *_`').upper()) for line in verdict.splitlines())
    return next((m.group(1) for m in lines if m), '') == 'PASS'


def verdict_of(path):
    try:
        with open(path) as record:
            verdict = json.load(record).get('verdict', '')
    except (OSError, ValueError, AttributeError):
        return ''
    return verdict if isinstance(verdict, str) else ''


def send_back_unproven(event):
    message = event.get('last_assistant_message')
    if not isinstance(message, str) or ESCAPE.search(message):
        return
    _, head = gate.session_work(event)
    if not head or judged_pass(head):
        return
    outcome = '--done-when "<what a user sees when it works>"'
    run = gate.ks_command('proof', outcome, '--run "<command>"')
    shot = gate.ks_command('proof', outcome, '<screenshot or report>')
    reason = (
        f'Commit {head[:12]} has no proof, so this reply cannot report it as '
        'working. Drive the change the way a user does, then prove it with '
        f'`{run}` (ks runs the command itself at this commit) or `{shot}`. '
        'A fresh judge checks the evidence against the outcome, and only a pass '
        'counts. If you cannot prove it, write "not verified" and why: a reply '
        'with those words always finishes. KS_PROOF=0 turns this off.'
    )
    print(json.dumps({'decision': 'block', 'reason': reason}))


def main():
    if os.environ.get('KS_PROOF') == '0':
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if isinstance(event, dict):
        send_back_unproven(event)


main()
