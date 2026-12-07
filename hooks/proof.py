import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ESCAPE = re.compile(r'\bnot verified\b', re.I)
SESSION_ID = re.compile(r'[\w-]+')
BASES = ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master')


def git(*args):
    try:
        result = subprocess.run(['git', *args], capture_output=True, text=True)
    except OSError:
        return ''
    return result.stdout.strip() if result.returncode == 0 else ''


def proof_path(name):
    return git(
        'rev-parse', '--path-format=absolute', '--git-path', f'kagestack-proof/{name}'
    )


def session_start_path(event):
    session = event.get('session_id')
    if not isinstance(session, str) or not SESSION_ID.fullmatch(session):
        return None
    cache = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    return Path(cache) / 'kagestack' / 'sessions' / session


def record_session_start(event):
    path = session_start_path(event)
    if path is None or path.exists():
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(int(time.time())))
    except OSError:
        return


def session_start(event):
    path = session_start_path(event)
    try:
        return int(path.read_text()) if path else 0
    except (OSError, ValueError):
        return 0


def made_since(base, head, start):
    times = git('log', '--format=%ct', f'{base}..{head}').split()
    return any(int(stamp) >= start for stamp in times)


def unproven_head(event):
    head = git('rev-parse', '--verify', '--quiet', 'HEAD')
    base = next(
        (
            git('merge-base', ref, head)
            for ref in BASES
            if head and git('rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}')
        ),
        '',
    )
    if not base or base == head or not made_since(base, head, session_start(event)):
        return ''
    folder = proof_path(head)
    return '' if os.path.isdir(folder) and os.listdir(folder) else head


def send_back_unproven(event):
    message = event.get('last_assistant_message')
    if not isinstance(message, str) or ESCAPE.search(message):
        return
    head = unproven_head(event)
    if head:
        reason = (
            f'Commit {head[:12]} has no proof, so this reply cannot report it as '
            'working. Drive the change the way a user does, save the screenshot or '
            'command output with `ks proof <file>`, then finish. If you cannot prove '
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
    if not isinstance(event, dict):
        return
    if sys.argv[1:] == ['baseline']:
        record_session_start(event)
    else:
        send_back_unproven(event)


main()
