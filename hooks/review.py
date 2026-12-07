import json
import os
import re
import sys
from pathlib import Path

import gate

ESCAPE = re.compile(r'\bnot reviewed\b', re.I)


def last_reviewed(base, head):
    for sha in gate.git('rev-list', f'{base}..{head}').split():
        if gate.saved('review', sha) and gate.is_ancestor(base, sha):
            return sha
    return base


def brief_path():
    root = os.environ.get('CLAUDE_PLUGIN_ROOT') or str(Path(__file__).parent.parent)
    return str(Path(root) / 'hooks' / 'review.md')


def send_back_unreviewed(event):
    message = event.get('last_assistant_message')
    if not isinstance(message, str) or ESCAPE.search(message):
        return
    base, head = gate.session_work(event)
    if not head or gate.saved('review', head):
        return
    commits = f'{last_reviewed(base, head)[:12]}..{head[:12]}'
    reason = (
        f'Commits {commits} are not reviewed. Start one fresh subagent to review '
        f'them, in the foreground, and wait for its report. Tell it to read '
        f"{brief_path()} first, and give it the user's request and the range "
        f'{commits}. Fix each finding it confirms with a test, and give a reason '
        'for each one you dismiss. Save its report to a file and run '
        f'`{gate.ks_command("reviewed", "--commit", head[:12], "<file>")}`, so a '
        'later fix gets its own review. If no review can run, write "not reviewed" '
        'and why. '
        'KS_REVIEW=0 turns this off.'
    )
    print(json.dumps({'decision': 'block', 'reason': reason}))


def main():
    if os.environ.get('KS_REVIEW') == '0':
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if isinstance(event, dict) and not event.get('background_tasks'):
        send_back_unreviewed(event)


main()
