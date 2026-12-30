import json
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

from ks.proof import verdict_label

WEEK = timedelta(days=7)
TOOL_INTERRUPT = '[Request interrupted by user for tool use]'
INTERRUPTS = {'[Request interrupted by user]', TOOL_INTERRUPT}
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
                event = None
            if not isinstance(event, dict) or not valid(event):
                quality['malformed'] += 1
                event = None
            yield event


def valid(event):
    return (
        isinstance(event.get('uuid', ''), str)
        and isinstance(event.get('hookErrors', []), list)
        and (
            event.get('type') != 'attachment'
            or isinstance(event.get('attachment'), dict)
        )
    )


def source(content):
    if content.startswith('You judge whether evidence proves'):
        return 'judges'
    if content.startswith('<channel source="kage"'):
        return 'channel'
    if content and not content.startswith(('<', 'This session is being continued')):
        return 'other'
    return None


def hook_group(event):
    infos = event.get('hookInfos')
    if not isinstance(infos, list) or event.get('hookCount', len(infos)) != len(infos):
        return None
    scripts = set()
    for info in infos:
        if not isinstance(info, dict) or not isinstance(info.get('command'), str):
            return None
        command = info['command']
        if command.startswith('python3 "${CLAUDE_PLUGIN_ROOT}/hooks/'):
            scripts.add(command.split('/')[-1].removesuffix('"'))
    if 'review.py' in scripts and scripts & {'proof.py', 'decide.py'}:
        return 'with_decide' if 'decide.py' in scripts else 'without_decide'
    return None


@dataclass
class Turn:
    question: bool | None = None
    retry: Counter | None = None
    pending: tuple[str, tuple, bool] | None = None
    failed: tuple | None = None

    def call(self, block):
        previous = self.failed
        self.failed = self.pending = None
        uid, name, args = block.get('id'), block.get('name'), block.get('input')
        if not (isinstance(uid, str) and uid and isinstance(name, str) and name):
            return
        if isinstance(args, dict):
            key = name, json.dumps(args, sort_keys=True)
            self.pending = uid, key, key == previous

    def result(self, block, counts):
        pending = self.pending
        self.failed = self.pending = None
        if not pending or pending[0] != block.get('tool_use_id'):
            return
        error = block.get('is_error', False)
        if not isinstance(error, bool):
            return
        if pending[2]:
            counts['same_retries'] += 1
            counts['repeat_errors'] += error
        if error:
            self.failed = pending[1]

    def stop(self, counts, event):
        self.failed = self.pending = None
        if self.retry is not None and self.question is not None:
            self.retry['text_only'] += 1
        errors = event.get('hookErrors', [])
        group = hook_group(event)
        if group:
            counts['known_stops'] += 1
            counts['decide_stops'] += group == 'with_decide'
        if (
            self.question is not None
            and not errors
            and not event.get('preventedContinuation')
        ):
            counts['replies'] += 1
            counts['question_endings'] += self.question
            if group:
                counts[f'{group}_replies'] += 1
                counts[f'{group}_questions'] += self.question
        blocked = counts['blocked']
        count_stop(counts, errors)
        self.retry = counts if counts['blocked'] > blocked else None
        self.question = None


def record(event, content, counts, turn):
    kind = event['type']
    if kind == 'system' and event.get('subtype') == 'stop_hook_summary':
        turn.stop(counts, event)
        return
    if kind == 'system' and event.get('subtype') == 'compact_boundary':
        counts['compactions'] += 1
    if kind == 'attachment':
        item = event.get('attachment') or {}
        output = str(item.get('stdout'))
        if (
            item.get('type') == 'hook_success'
            and 'This session has been compacted' in output
        ):
            counts['reminders'] += 1
    for block in content if isinstance(content, list) else []:
        if not isinstance(block, dict):
            continue
        name = block.get('type')
        if kind == 'assistant' and name == 'tool_use':
            turn.call(block)
            counts['tools'] += 1
            counts['question_tools'] += block.get('name') == 'AskUserQuestion'
            turn.retry = None
            turn.question = None
        if kind == 'user' and name == 'tool_result':
            turn.result(block, counts)
            counts['results'] += 1
            counts['errors'] += bool(block.get('is_error'))
            if block.get('is_error'):
                count_denials(counts, str(block.get('content')))
        text = block.get('text')
        if (
            kind == 'assistant'
            and name == 'text'
            and isinstance(text, str)
            and text.strip()
        ):
            turn.question = text.rstrip(' *_\n\t\r').endswith(('?', '？', '؟'))
            counts['verdict'] = verdict_label(text).lower()


def count_denials(counts, error):
    if error.startswith('PreToolUse:'):
        counts['pre_tool_errors'] += 1
        counts['wait_denials'] += 'hook error: This command waits' in error
        counts['token_denials'] += "hook error: Kage's token files" in error


def prompt(event, content):
    if event['type'] != 'user' or event.get('isMeta'):
        return ''
    if isinstance(content, str):
        return content
    for block in content if isinstance(content, list) else []:
        if isinstance(block, dict) and block.get('type') == 'text':
            return str(block.get('text', ''))
    return ''


def session(path, monday, weeks, seen, quality):
    group = None
    totals = [Counter(), Counter()]
    turn = Turn()
    for event in events(path, quality):
        if event is None:
            turn = Turn()
            continue
        if event.get('type') not in ('system', 'user', 'assistant', 'attachment'):
            continue
        message = event.get('message')
        content = message.get('content') if isinstance(message, dict) else None
        request = prompt(event, content)
        interrupted = (
            isinstance(content, list) and len(content) == 1 and request in INTERRUPTS
        )
        origin = None if interrupted else source(request)
        group = group or origin
        try:
            day = datetime.fromisoformat(event['timestamp']).astimezone().date()
        except (KeyError, ValueError, TypeError, OverflowError):
            quality['undated'] += 1
            turn = Turn()
            continue
        index = (day - monday).days // 7 + 1
        uid = event.get('uuid')
        if uid and uid in seen:
            continue
        if request:
            turn = Turn()
        if index > 1 and turn.retry is None:
            continue
        if index not in (0, 1):
            record(event, content, Counter(), turn)
            if event.get('subtype') == 'stop_hook_summary':
                turn = Turn()
            continue
        if uid:
            seen.add(uid)
        counts = totals[index]
        if interrupted:
            counts['interruptions'] += 1
            counts['tool_interruptions'] += request == TOOL_INTERRUPT
            counts['interrupted_sessions'] = 1
        if origin:
            counts['prompts'] += 1
        record(event, content, counts, turn)
    for week, counts in zip(weeks, totals, strict=True):
        decision = counts.pop('verdict', 'unknown')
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


def creation_order(path):
    info = path.stat()
    return getattr(info, 'st_birthtime', info.st_mtime), info.st_size, path


def collect(root, monday):
    empty = Counter(
        dict.fromkeys(
            (
                'sessions interruptions tool_interruptions interrupted_sessions '
                'stops blocked decide proof review text_only tools results errors '
                'same_retries repeat_errors pre_tool_errors wait_denials token_denials compactions reminders prompts '
                'replies question_endings question_tools known_stops decide_stops '
                'with_decide_questions with_decide_replies without_decide_questions without_decide_replies'
            ).split(),
            0,
        )
    )
    weeks = [
        dict(
            start=start.isoformat(),
            other=empty.copy(),
            channel=empty.copy(),
            scratch=empty.copy(),
            judges=Counter({'pass': 0, 'fail': 0, 'unknown': 0}),
        )
        for start in (monday - WEEK, monday)
    ]
    seen = set()
    quality = Counter()
    for path in sorted(root.glob('*/*.jsonl'), key=creation_order):
        session(path, monday, weeks, seen, quality)
    return dict(weeks=weeks, skipped=quality)


def rate(part, total):
    return f'{part}/{total} ({part / total:.1%})' if total else 'no data'


def summary(counts):
    return [
        ('Sessions', counts['sessions']),
        (
            'Sessions interrupted',
            rate(counts['interrupted_sessions'], counts['sessions']),
        ),
        (
            'Interruptions / during tools',
            f'{counts["interruptions"]} / {counts["tool_interruptions"]}',
        ),
        ('Replies ending in ?', rate(counts['question_endings'], counts['replies'])),
        (
            '  With Decide',
            rate(counts['with_decide_questions'], counts['with_decide_replies']),
        ),
        (
            '  Without Decide',
            rate(counts['without_decide_questions'], counts['without_decide_replies']),
        ),
        ('AskUserQuestion calls', counts['question_tools']),
        ('Stops listing Decide', rate(counts['decide_stops'], counts['known_stops'])),
        ('Stops sent back', rate(counts['blocked'], counts['stops'])),
        (
            'Decide / proof / review',
            ' / '.join(str(counts[k]) for k in ('decide', 'proof', 'review')),
        ),
        ('Text-only retries', counts['text_only']),
        ('Tool calls', counts['tools']),
        ('Errors in tool results', rate(counts['errors'], counts['results'])),
        (
            'Errors on identical retries',
            rate(counts['repeat_errors'], counts['same_retries']),
        ),
        (
            'Wait / token denials',
            f'{counts["wait_denials"]} / {counts["token_denials"]}',
        ),
        ('Compactions', counts['compactions']),
        ('Compaction reminders', counts['reminders']),
    ]


def report(data):
    weeks = data['weeks']
    lines = ['Kagestack weekly    Local weeks starting Monday']
    for label, key in [
        ('Claude outside Kage channels', 'other'),
        ('Kage channels', 'channel'),
    ]:
        lines.append(f'\n{label:<30}{weeks[0]["start"]:>22}{weeks[1]["start"]:>22}')
        first, second = [summary(w[key]) for w in weeks]
        for (name, a), (_, b) in zip(first, second, strict=True):
            lines.append(f'{name:<30}{a:>22}{b:>22}')
    lines.append('\nIndependent proof judges')
    for key in ('pass', 'fail', 'unknown'):
        a, b = [week['judges'][key] for week in weeks]
        lines.append(f'{key.upper():<30}{a:>22}{b:>22}')
    lines.extend(
        [
            '',
            'Question endings count punctuation on replies with no stop errors.',
            'They include necessary questions and miss requests phrased as statements.',
            'Interruptions count explicit user interrupt markers. Tool interruptions are a subset.',
            'Each session counts once per week. A marker does not say why the user stopped.',
            'Decide comparisons need review plus proof or Decide in the stop log.',
            'From 0.58.0 proof runs before a merge or push, so it sends back no replies.',
            'AskUserQuestion counts tool calls separately.',
            'A stop can trigger several hooks. Each stop counts once in the rate.',
            'Text-only retries reached another stop without a tool or new prompt.',
            'Identical retries repeat the failed tool and inputs immediately in the same turn.',
            'Only matched results count. A result without an error can still miss the goal.',
            'Judge verdicts count evaluations. A task can have several evaluations.',
            'Excludes subagents and macOS temporary projects from live counts.',
        ]
    )
    if data['skipped']:
        lines.append('Skipped records across all scanned files')
        lines.extend(f'  {key}  {n}' for key, n in data['skipped'].items())
    return '\n'.join(lines)


def weekly(args):
    today = date.today()
    monday = args.week or today - timedelta(days=today.weekday()) - WEEK
    root = Path.home() / '.claude/projects'
    if not root.is_dir() or monday.weekday():
        print(
            'ks: need a local Monday and a Claude projects directory', file=sys.stderr
        )
        return 2
    try:
        data = collect(root, monday)
    except OSError:
        print('ks: cannot read all local transcripts', file=sys.stderr)
        return 2
    print(json.dumps(data, indent=2) if args.json else report(data))
    return 0
