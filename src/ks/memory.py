import re
from datetime import date
from pathlib import Path

SUMMARY = 'check that agents can find and trust the notes in a memory folder'
INDEX = 'MEMORY.md'
TYPES = ('user', 'feedback', 'project', 'reference')
SHORTEST_DESCRIPTION = 20
LONGEST_DESCRIPTION = 300
LOADED_KILOBYTES = 24
LIVE_ROWS = 10
LIVE_HEADING = '## Live now'
FRONTMATTER = re.compile(r'---\n(.*?)\n---(?:\n|$)', re.DOTALL)
DESCRIPTION = re.compile(r'^description:[ \t]*(.*(?:\n[ \t]+.*)*)', re.MULTILINE)
TYPE = re.compile(r'^\s*type:\s*["\']?([\w-]+)', re.MULTILINE)
LINK = re.compile(r'\]\(([\w.-]+\.md)\)')
OWN_LIMIT = re.compile(r'^Limit: (\d+) KB', re.MULTILINE)
UNTIL = re.compile(r'\(until (\d{4}-\d{2}-\d{2})\)')


def add_arguments(command):
    command.add_argument(
        'path', type=Path, help='a memory folder, or one note to check with its index'
    )


def note_findings(note):
    found = FRONTMATTER.match(note.read_text(encoding='utf-8'))
    header = found[1] if found else ''
    written = DESCRIPTION.search(header)
    description = ' '.join(written[1].split()).strip('"\'>|- ') if written else ''
    if len(description) < SHORTEST_DESCRIPTION:
        yield (
            f'{note.name}: needs a frontmatter description that says what the note '
            'holds, because agents search descriptions'
        )
    if len(description) > LONGEST_DESCRIPTION:
        yield (
            f'{note.name}: description is {len(description)} characters, limit '
            f'{LONGEST_DESCRIPTION}. Keep the topic and current state, move history '
            'to the body'
        )
    kind = TYPE.search(header)
    if not kind or kind[1] not in TYPES:
        yield f'{note.name}: type is not one of {", ".join(TYPES)}'


def live_rows(lines):
    inside = False
    for number, line in enumerate(lines, 1):
        if line.startswith('#'):
            inside = line.startswith(LIVE_HEADING)
        elif inside and line.startswith('- '):
            yield number, line


def date_problem(row):
    until = UNTIL.search(row)
    if not until:
        return 'live row needs "(until YYYY-MM-DD)", the day to check it again'
    try:
        passed = date.fromisoformat(until[1]) < date.today()
    except ValueError:
        return f'{until[1]} is not a real date'
    if passed:
        return f'{until[1]} has passed. Check the note, then remove the row or move its date'
    return None


def index_findings(index):
    text = index.read_text(encoding='utf-8')
    lines = text.splitlines()
    own_limit = OWN_LIMIT.search(text)
    limit = min(int(own_limit[1]), LOADED_KILOBYTES) if own_limit else LOADED_KILOBYTES
    size = len(text.encode()) / 1024
    if size > limit:
        yield (
            f'{index.name}: {size:.1f} KB, limit {limit} KB. Remove lines whose note '
            'a search finds, and keep the rules'
        )
    for number, line in enumerate(lines, 1):
        for name in LINK.findall(line):
            if not (index.parent / name).is_file():
                yield f'{index.name}:{number}: links to {name}, which does not exist'
    rows = list(live_rows(lines))
    if len(rows) > LIVE_ROWS:
        yield f'{index.name}: {len(rows)} live rows, limit {LIVE_ROWS}'
    for number, row in rows:
        if problem := date_problem(row):
            yield f'{index.name}:{number}: {problem}'


def memory(args):
    path = args.path.expanduser()
    if not path.exists():
        print(f'{path} does not exist')
        return 2
    folder = path if path.is_dir() else path.parent
    notes = sorted(folder.glob('*.md')) if path.is_dir() else [path]
    index = folder / INDEX
    findings = [
        finding
        for note in notes
        if note.name != INDEX
        for finding in note_findings(note)
    ]
    if index.is_file():
        findings += index_findings(index)
    for finding in findings:
        print(finding)
    return 1 if findings else 0
