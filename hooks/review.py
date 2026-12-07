import json
import os
import re
import sys
from fnmatch import fnmatch
from pathlib import Path

import gate

ESCAPE = re.compile(r'\bnot reviewed\b', re.I)
TEXT_ONLY = ('.md', '.rst')
RISKY_PATHS = '.kagestack/risky-paths'


def read_working_list(top):
    try:
        return (Path(top) / RISKY_PATHS).read_text() if top else ''
    except OSError:
        return ''


def risky_globs(start):
    top = gate.git('rev-parse', '--show-toplevel')
    text = gate.git('show', f'{start}:{RISKY_PATHS}') + '\n' + read_working_list(top)
    lines = [line.strip() for line in text.splitlines()]
    globs = [line for line in lines if line and not line.startswith('#')]
    return [glob + '*' if glob.endswith('/') else glob for glob in globs]


def is_risky(path, globs):
    return path == RISKY_PATHS or any(fnmatch(path, glob) for glob in globs)


def last_reviewed(base, head):
    for sha in gate.git('rev-list', f'{base}..{head}').split():
        if gate.saved('review', sha) and gate.is_ancestor(base, sha):
            return sha
    return base


def brief_path():
    root = os.environ.get('CLAUDE_PLUGIN_ROOT') or str(Path(__file__).parent.parent)
    return str(Path(root) / 'hooks' / 'review.md')


def reviewer(commits, risky):
    if risky:
        return (
            f'Commits {commits} touch {", ".join(risky)}, which this repo lists as '
            f'risky in {RISKY_PATHS}. Run the interrogate playbook on them, with its '
            'Claude reviewer on model opus.'
        )
    return (
        f'Commits {commits} are not reviewed. Start one fresh subagent on model '
        'sonnet to review them, in the foreground, and wait for its report.'
    )


def send_back_unreviewed(event):
    message = event.get('last_assistant_message')
    if not isinstance(message, str) or ESCAPE.search(message):
        return
    base, head = gate.session_work(event)
    if not head or gate.saved('review', head):
        return
    start = last_reviewed(base, head)
    listed = gate.git('diff', '--name-only', '--no-renames', '-z', f'{start}..{head}')
    changed = [path for path in listed.split('\0') if path]
    if all(path.endswith(TEXT_ONLY) for path in changed):
        return
    commits = f'{start[:12]}..{head[:12]}'
    globs = risky_globs(start)
    risky = [path for path in changed if is_risky(path, globs)]
    reason = (
        f'{reviewer(commits, risky)} '
        f"Give the reviewer {brief_path()} to read first, the user's request and "
        f'the range {commits}. Fix each finding it confirms with a test, and give '
        'a reason for each one you dismiss. Save its report to a file and run '
        f'`{gate.ks_command("reviewed", "--commit", head[:12], "<file>")}`, so a '
        'later fix gets its own review. If no review can run, write "not reviewed" '
        'and why. Commits that only touch .md or .rst files need no review. '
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
