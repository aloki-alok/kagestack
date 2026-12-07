import json
import os
import re
import subprocess
import sys

ESCAPE = re.compile(r'\bnot verified\b', re.I)
BASES = ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master')


def git(*args):
    try:
        result = subprocess.run(['git', *args], capture_output=True, text=True)
    except OSError:
        return ''
    return result.stdout.strip() if result.returncode == 0 else ''


def unproven_head():
    head = git('rev-parse', '--verify', '--quiet', 'HEAD')
    base = next(
        (
            git('merge-base', ref, head)
            for ref in BASES
            if head and git('rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}')
        ),
        '',
    )
    if not base or base == head:
        return ''
    folder = git(
        'rev-parse', '--path-format=absolute', '--git-path', f'kagestack-proof/{head}'
    )
    return '' if os.path.isdir(folder) and os.listdir(folder) else head


def main():
    if os.environ.get('KS_PROOF') == '0':
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    message = event.get('last_assistant_message') if isinstance(event, dict) else None
    if not isinstance(message, str) or ESCAPE.search(message):
        return
    head = unproven_head()
    if head:
        reason = (
            f'Commit {head[:12]} has no proof, so this reply cannot report it as working. '
            'Drive the change the way a user does, save the screenshot or command '
            'output with `ks proof <file>`, then finish. If you cannot prove it, '
            'write "not verified" and why: a reply with those words always finishes. '
            'KS_PROOF=0 turns this off.'
        )
        print(json.dumps({'decision': 'block', 'reason': reason}))


main()
