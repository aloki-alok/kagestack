import json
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
    command.add_argument('--week', type=date.fromisoformat, help='local Monday YYYY-MM-DD')
    command.add_argument('--json', action='store_true', help='print aggregate counts as JSON')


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


def events(path):
    with path.open('rb') as stream:
        for line in stream:
            yield json.loads(line)


def collect(root, monday):
    weeks = [
        dict(start=start.isoformat(), other=Counter(), channel=Counter())
        for start in (monday - WEEK, monday)
    ]
    seen = set()
    for path in sorted(root.glob('*/*.jsonl')):
        for event in events(path):
            if event.get('subtype') != 'stop_hook_summary':
                continue
            day = datetime.fromisoformat(event['timestamp']).astimezone().date()
            index = (day - monday).days // 7 + 1
            if index not in (0, 1) or event['uuid'] in seen:
                continue
            seen.add(event['uuid'])
            count_stop(weeks[index]['other'], event['hookErrors'])
    return dict(weeks=weeks)


def weekly(args):
    today = date.today()
    monday = args.week or today - timedelta(days=today.weekday()) - WEEK
    root = Path.home() / '.claude/projects'
    if not root.is_dir() or monday.weekday():
        print('ks: need a local Monday and a Claude projects directory', file=sys.stderr)
        return 2
    print(json.dumps(collect(root, monday), indent=2))
    return 0
