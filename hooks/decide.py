import json
import os
import re
import sys
from pathlib import Path

OFFER = re.compile(
    r'\b(want me to|should i|shall i|would you like|do you want|'
    r'let me know (whether|which)|say (yes|go|the word)|pick one|'
    r'which (one|option) (do )?you)\b',
    re.IGNORECASE,
)

ONE_WAY_DOOR = re.compile(
    r'(?<![\w-])(prod|production|migrat\w*|odoo_update|refund\w*|stripe|'
    r'invoice|force-push)(?![\w-])',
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
        'Your reply ends with a question. Keep it only for a one-way door, or if '
        f'the user asked you to check first. {one_way} Otherwise do what you would '
        'recommend, or drop the question, and list your calls under **Decided**.'
    )


def asks(message):
    paragraphs = [p.strip() for p in re.split(r'\n\s*\n', message) if p.strip()]
    if not paragraphs:
        return False
    if ONE_WAY_DOOR.search(paragraphs[-1]):
        return False
    unquoted = re.sub(r'"[^"]*"|“[^”]*”|`[^`]*`', '', paragraphs[-1])
    last = re.split(r'(?<=[.!?])\s+', unquoted.strip())[-1].rstrip('*_ )')
    return last.endswith('?') or bool(OFFER.search(last))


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
