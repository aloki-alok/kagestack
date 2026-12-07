import json
import os
import re
import sys

import gate

ESCAPE = re.compile(r'\bnot verified\b', re.I)


def send_back_unproven(event):
    message = event.get('last_assistant_message')
    if not isinstance(message, str) or ESCAPE.search(message):
        return
    _, head = gate.session_work(event)
    if not head or gate.saved('proof', head):
        return
    reason = (
        f'Commit {head[:12]} has no proof, so this reply cannot report it as '
        'working. Drive the change the way a user does, save the screenshot or '
        f'command output with `{gate.ks_command("proof", "<file>")}`, then finish. '
        'If you cannot prove '
        'it, write "not verified" and why: a reply with those words always '
        'finishes. KS_PROOF=0 turns this off.'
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
