import re
from datetime import date
from pathlib import Path
from urllib.parse import unquote

SUMMARY = 'check that agents can find and trust the notes in a memory folder'
INDEX = 'MEMORY.md'
TYPES = ('user', 'feedback', 'project', 'reference')
SHORTEST_DESCRIPTION = 20
LONGEST_DESCRIPTION = 300
LOADED_KILOBYTES = 24
LOADED_LINES = 200
LIVE_ROWS = 10
LIVE_HEADING = '## live now'
FRONTMATTER = re.compile(r'---[ \t]*\n(.*?)\n---[ \t]*(?:\n|$)', re.DOTALL)
DESCRIPTION = re.compile(r'^description:[ \t]*(.*(?:\n(?:[ \t].*)?)*)', re.MULTILINE)
TYPE = re.compile(r'^\s*type:\s*["\']?([\w-]+)', re.MULTILINE)
LINK = re.compile(r'\]\((?!\w+:)([^)#\s]+\.md)(?:#[^)]*)?\)')
EXAMPLE = re.compile(r'^```.*?^```|<!--.*?-->|`[^`\n]*`', re.DOTALL | re.MULTILINE)
OWN_LIMIT = re.compile(r'^Limit: (\d+) KB', re.MULTILINE)
UNTIL = re.compile(r'\(until (\d{4}-\d{2}-\d{2})\)')


def add_arguments(command):
    command.add_argument(
        'path', type=Path, help='a memory folder, or one note to check with its index'
    )


def note_findings(note, text):
    found = FRONTMATTER.match(text)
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
    kind = TYPE.search(DESCRIPTION.sub('', header))
    if not kind or kind[1] not in TYPES:
        yield f'{note.name}: type is not one of {", ".join(TYPES)}'


def live_rows(lines):
    inside = False
    for number, line in enumerate(lines, 1):
        if line.startswith(('# ', '## ')):
            inside = line.lower().startswith(LIVE_HEADING)
        elif inside and line.startswith(('- ', '* ')) and line.strip('-* '):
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


def without_examples(text):
    return EXAMPLE.sub(lambda example: '\n' * example[0].count('\n'), text)


def index_findings(index, text):
    lines = without_examples(text).splitlines()
    own_limit = OWN_LIMIT.search(text)
    limit = min(int(own_limit[1]), LOADED_KILOBYTES) if own_limit else LOADED_KILOBYTES
    size = len(text.encode()) / 1024
    if size > limit:
        yield (
            f'{index.name}: {size:.1f} KB, limit {limit} KB. Remove lines whose note '
            'a search finds, and keep the rules'
        )
    if len(lines) > LOADED_LINES:
        yield f'{index.name}: {len(lines)} lines, only the first {LOADED_LINES} load'
    for number, line in enumerate(lines, 1):
        for name in LINK.findall(line):
            if not (index.parent / Path(unquote(name)).expanduser()).is_file():
                yield f'{index.name}:{number}: links to {name}, which does not exist'
    rows = list(live_rows(lines))
    if len(rows) > LIVE_ROWS:
        yield f'{index.name}: {len(rows)} live rows, limit {LIVE_ROWS}'
    for number, row in rows:
        if problem := date_problem(row):
            yield f'{index.name}:{number}: {problem}'


def file_findings(path):
    try:
        text = path.read_text(encoding='utf-8-sig')
    except UnicodeDecodeError:
        return [f'{path.name}: is not UTF-8 text']
    check_file = index_findings if path.name == INDEX else note_findings
    return list(check_file(path, text))


def memory(args):
    path = args.path.expanduser()
    if path.is_dir():
        files = sorted(path.glob('*.md'))
    else:
        files = sorted({path, path.with_name(INDEX)}) if path.is_file() else []
    files = [file for file in files if file.is_file()]
    if not files:
        print(f'no notes in {path}')
        return 2
    findings = [finding for file in files for finding in file_findings(file)]
    for finding in findings:
        print(finding)
    return 1 if findings else 0
