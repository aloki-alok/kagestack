import json
import os
import re
import subprocess
import sys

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


def baseline_path(event):
    session = event.get('session_id')
    if isinstance(session, str) and SESSION_ID.fullmatch(session):
        return proof_path(f'sessions/{session}')
    return ''


def record_baseline(event):
    head = git('rev-parse', '--verify', '--quiet', 'HEAD')
    path = baseline_path(event)
    if head and path and not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w') as baseline:
            baseline.write(head)


def head_at_prompt(event):
    path = baseline_path(event)
    if not path or not os.path.isfile(path):
        return ''
    with open(path) as baseline:
        return baseline.read().strip()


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
    if not base or base == head or head_at_prompt(event) == head:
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
        record_baseline(event)
    else:
        send_back_unproven(event)


main()
