import json
import re
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

WEEK = timedelta(days=7)
REASONS = {
    'decide': 'Your reply ends with a question',
    'offer': 'Your reply offers a routine step',
    'proof': 'has no proof',
    'pending': 'Proof is running for',
    'review': 'KS_REVIEW=0',
}


def add_arguments(command):
    command.add_argument(
        '--week', type=date.fromisoformat, help='local Monday YYYY-MM-DD'
    )
    command.add_argument(
        '--json', action='store_true', help='print aggregate counts as JSON'
    )


def count_stop(counts, errors):
    counts['stops'] += 1
    reasons = {
        key
        for key, marker in REASONS.items()
        if any(marker in error for error in errors if isinstance(error, str))
    }
    counts['blocked'] += bool(reasons)
    counts['decide'] += bool(reasons & {'decide', 'offer'})
    counts['proof'] += bool(reasons & {'proof', 'pending'})
    counts['review'] += 'review' in reasons


def events(path, quality):
    with path.open('rb') as stream:
        for line in stream:
            try:
                event = json.loads(line)
            except ValueError:
                quality['malformed'] += 1
                continue
            if isinstance(event, dict):
                yield event


def source(content):
    if content.startswith('You judge whether evidence proves'):
        return 'judges'
    if content.startswith('<channel source="kage"'):
        return 'channel'
    if content and not content.startswith(('<', 'This session is being continued')):
        return 'other'
    return None


def record(event, content, counts, pending):
    kind = event['type']
    if kind == 'system' and event.get('subtype') == 'stop_hook_summary':
        blocked = counts['blocked']
        count_stop(counts, event.get('hookErrors') or [])
        return counts['blocked'] > blocked
    if kind == 'system' and event.get('subtype') == 'compact_boundary':
        counts['compactions'] += 1
    if kind == 'attachment':
        item = event.get('attachment') or {}
        if item.get(
            'type'
        ) == 'hook_success' and 'This session has been compacted' in str(
            item.get('stdout')
        ):
            counts['reminders'] += 1
    if kind == 'user' and isinstance(content, str):
        return False
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        name = block.get('type')
        if kind == 'assistant' and name == 'tool_use':
            counts['tools'] += 1
            pending = False
        if kind == 'user' and name == 'tool_result':
            counts['results'] += 1
            counts['errors'] += bool(block.get('is_error'))
        if kind == 'assistant' and name == 'text':
            counts['reply'] = 1
            counts['verdict'] = verdict(str(block.get('text')))
    return pending


def verdict(text):
    match = re.search(r'^[ *_`]*(PASS|FAIL)\b', text, re.I | re.M)
    return match[1].lower() if match else 'unknown'


def session(path, monday, weeks, seen, quality):
    group = None
    totals = [Counter(), Counter()]
    pending = [False, False]
    for event in events(path, quality):
        if event.get('type') not in ('system', 'user', 'assistant', 'attachment'):
            continue
        message = event.get('message')
        content = message.get('content') if isinstance(message, dict) else None
        if (
            event['type'] == 'user'
            and isinstance(content, str)
            and not event.get('isMeta')
        ):
            group = group or source(content)
        try:
            day = datetime.fromisoformat(event['timestamp']).astimezone().date()
        except (KeyError, ValueError, TypeError, OverflowError):
            quality['undated'] += 1
            continue
        index = (day - monday).days // 7 + 1
        uid = event.get('uuid')
        if index not in (0, 1) or (uid and uid in seen):
            continue
        if uid:
            seen.add(uid)
        counts = totals[index]
        if pending[index] and event.get('subtype') == 'stop_hook_summary':
            counts['text_only'] += counts['reply']
        if event.get('subtype') == 'stop_hook_summary':
            counts['reply'] = 0
        pending[index] = record(event, content, counts, pending[index])
    for week, counts in zip(weeks, totals, strict=True):
        decision = counts.pop('verdict', 'unknown')
        counts.pop('reply', None)
        if group == 'judges':
            if counts['stops']:
                week['judges'][decision] += 1
        elif counts:
            target = (
                'scratch'
                if path.parent.name.startswith('-private-tmp-')
                else group or 'other'
            )
            counts['sessions'] += 1
            week[target].update(counts)


def collect(root, monday):
    weeks = [
        dict(
            start=start.isoformat(),
            other=Counter(stops=0),
            channel=Counter(stops=0),
            scratch=Counter(),
            judges=Counter(),
        )
        for start in (monday - WEEK, monday)
    ]
    seen = set()
    quality = Counter()
    for path in sorted(root.glob('*/*.jsonl')):
        session(path, monday, weeks, seen, quality)
    return dict(weeks=weeks, skipped=quality)


def weekly(args):
    today = date.today()
    monday = args.week or today - timedelta(days=today.weekday()) - WEEK
    root = Path.home() / '.claude/projects'
    if not root.is_dir() or monday.weekday():
        print(
            'ks: need a local Monday and a Claude projects directory', file=sys.stderr
        )
        return 2
    print(json.dumps(collect(root, monday), indent=2))
    return 0
