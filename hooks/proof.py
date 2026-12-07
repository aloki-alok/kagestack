import json
import os
import re
import subprocess
import sys

CLAIM = re.compile(
    r"(?<!not )(?<!n't )\b(done|fixed|shipped|deployed|merged|"
    r'is live|now live|went live|works now)\b',
    re.IGNORECASE,
)
BASES = ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master')


def git(*args):
    result = subprocess.run(['git', *args], capture_output=True, text=True)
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
    if not CLAIM.search(event.get('last_assistant_message') or ''):
        return
    head = unproven_head()
    if head:
        reason = (
            f'Your reply says the work is done, but commit {head[:12]} has no proof. '
            'Drive the change the way a user does, save the screenshot or command '
            'output with `ks proof <file>`, then finish. If you cannot prove it, '
            'say it is not verified and why. KS_PROOF=0 turns this off.'
        )
        print(json.dumps({'decision': 'block', 'reason': reason}))


main()
