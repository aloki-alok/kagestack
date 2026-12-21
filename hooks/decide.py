import json
import os
import re
import sys
from pathlib import Path

ROUTINE = re.compile(
    r'^(?:(?:(?:do you )?want me to|would you like me to|should i|shall i|can i|'
    r'may i|say (?:yes|go|the word) and i(?: will|[’\x27]ll))\s+)?'
    r'(?:go ahead and )?(?:git )?(?:run|rerun|test|check|verify|review|inspect|look|read|'
    r'search|investigate|debug|fix|patch|build|implement|add|update|write|edit|'
    r'refactor|format|lint|commit|push|open|create|merge|deploy|continue|proceed)\b',
    re.IGNORECASE,
)

ONE_WAY_DOOR = re.compile(
    r'(?<![\w-])(prod|production|migrat\w*|odoo_update|refund\w*|stripe|'
    r'invoice|force-push|main|master|protected|restart|billing|permissions?|'
    r'access|auth|customer|payment|approve|approval)(?![\w-])',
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
    if ONE_WAY_DOOR.search(paragraphs[-1]):
        return False
    unquoted = re.sub(r'"[^"]*"|“[^”]*”', '', paragraphs[-1])
    unquoted = re.sub(r'`([^`?]*)`', r'\1', unquoted)
    last = re.split(r'(?<=[.!?])\s+', unquoted.strip())[-1].rstrip('*_ )')
    last = last.lstrip('*_ ')
    return bool(ROUTINE.match(last)) and (
        last.endswith('?') or last.lower().startswith('say ')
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
