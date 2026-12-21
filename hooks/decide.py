import json
import os
import re
import sys
from pathlib import Path

REQUEST = re.compile(
    r'^(?:(?:do you )?want me to|would you like me to|should i|shall i|can i|'
    r'may i|could i|(?:can|could|would) you|(?:ok(?:ay)?|ready) (?:for me )?to|'
    r'say (?:yes|go|the word) and i(?: will|[’\x27]ll))'
    r'\s+(?:also |please |go ahead and )?',
    re.IGNORECASE,
)

INSPECTION = re.compile(
    r'^(?:read|inspect|review|search|look up|look at|find|list|compare|'
    r'check|verify|investigate|grep|git status|gh pr view|'
    r'(?:paste|share|show) (?:the )?(?:output of |results? of )?(?:git|gh|pytest))\b',
    re.IGNORECASE,
)

ROUTINE = re.compile(
    r'^(?:git )?(?:run|rerun|test|debug|fix|patch|apply|count|build|implement|add|update|write|edit|'
    r'refactor|format|lint|commit|push|open|create|merge|deploy|continue|proceed)\b',
    re.IGNORECASE,
)

ONE_WAY_DOOR = re.compile(
    r'(?<![\w-])(prod|production|migrat\w*|odoo_update|refund\w*|stripe|'
    r'invoice|force-push|main|master|protected|restart|billing|permissions?|'
    r'access|auth|customer|payment|approve|approval|grant|delete(?! the local branch)|'
    r'publish|send|live|release|admin|charge\w*|ui|banner|preview|pricing)(?![\w-])',
    re.IGNORECASE,
)

PRINCIPLES = Path(__file__).resolve().parent.parent / 'src/ks/principles.md'


def principle_lines():
    try:
        return PRINCIPLES.read_text().splitlines()
    except OSError:
        return []


def decide_reason():
    one_way = next(
        (line[2:] for line in principle_lines() if line.startswith('- **One-way door')),
        '',
    )
    return (
        'Your reply offers a routine step. Keep the question if you need missing '
        f'information, approval or a product decision. {one_way} Otherwise do what you would '
        'recommend, or drop the question, and list your calls under **Decided**.'
    )


def asks(message):
    paragraphs = [p.strip() for p in re.split(r'\n\s*\n', message) if p.strip()]
    if not paragraphs:
        return False
    unquoted = re.sub(r'"[^"]*"|“[^”]*”', '', paragraphs[-1])
    unquoted = re.sub(r'`([^`?]*)`', r'\1', unquoted)
    last = re.split(r'(?<=[.!?])\s+', unquoted.strip())[-1].rstrip('*_ )')
    last = last.lstrip('*_ ')
    if not last.endswith('?') and not last.lower().startswith('say '):
        return False
    if re.search(r'\b(your|you see|you confirm|you prefer|or)\b', last, re.I):
        return False
    clauses = re.split(r'[,;:]\s+', last, maxsplit=1)
    action = REQUEST.sub('', clauses[-1] if REQUEST.match(clauses[-1]) else last)
    if re.search(r'\bdeploy\b', action, re.I) and not re.search(
        r'\bdeploy (?:it )?to (?:staging|local|dev)\b|'
        r'\bmerge to (?:staging|local|dev) and deploy (?:it )?there\b',
        action,
        re.I,
    ):
        return False
    if not re.search(r'[,;]|\b(?:and|then|before|after)\b', last, re.I) and (
        INSPECTION.match(action) or re.match(r'restart (?:the )?local\b', action, re.I)
    ):
        return True
    return bool(
        (ROUTINE.match(action) or INSPECTION.match(action))
        and not ONE_WAY_DOOR.search(paragraphs[-1])
    )


def main():
    if os.environ.get('KS_DECIDE') == '0':
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if event.get('stop_hook_active'):
        return
    if asks(event.get('last_assistant_message') or ''):
        print(json.dumps({'decision': 'block', 'reason': decide_reason()}))


main()
