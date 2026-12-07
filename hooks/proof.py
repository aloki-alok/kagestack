import json
import os
import re
import subprocess
import sys

QUOTED = re.compile(r'`[^`]*`|"[^"]*"|“[^”]*”')
SENTENCE_BREAK = re.compile(r'(?<=[.!?])\s+|\n+')
OPENS_WITH_CLAIM = re.compile(
    r'^[*_#>\- ]*(done|fixed|shipped|merged|deployed)\b\s*([.,!:]|and\b|$)', re.I
)
FIRST_PERSON = re.compile(
    r"\b(i|we)('ve| have)?\s+(just\s+|now\s+)?(fixed|shipped|merged|deployed)\b",
    re.I,
)
STATE = re.compile(
    r'\b(is|are|was|were|has been|have been)\s+(now\s+)?'
    r'(done|fixed|shipped|merged|deployed|live)\b|\b(works now|now works)\b',
    re.I,
)
HEDGE = re.compile(
    r'\b(once|when|until|unless|if|after|before|will|nothing|never)\b', re.I
)
ESCAPE = re.compile(r'\bnot verified\b', re.I)
BASES = ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master')


def claims_done(message):
    if ESCAPE.search(message):
        return False
    for sentence in SENTENCE_BREAK.split(QUOTED.sub('', message)):
        sentence = sentence.strip()
        if not sentence or sentence.endswith('?'):
            continue
        if OPENS_WITH_CLAIM.search(sentence) or FIRST_PERSON.search(sentence):
            return True
        if STATE.search(sentence) and not HEDGE.search(sentence):
            return True
    return False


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
    if not isinstance(message, str) or not claims_done(message):
        return
    head = unproven_head()
    if head:
        reason = (
            f'Your reply says the work is done, but commit {head[:12]} has no proof. '
            'Drive the change the way a user does, save the screenshot or command '
            'output with `ks proof <file>`, then finish. If you cannot prove it, '
            'write "not verified" and why: a reply with those words always finishes. '
            'KS_PROOF=0 turns this off.'
        )
        print(json.dumps({'decision': 'block', 'reason': reason}))


main()
