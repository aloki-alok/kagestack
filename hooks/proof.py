import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import gate
from shell import without_comments, without_heredoc_bodies

JUDGED = ('run-', 'judged-')
VERDICT = re.compile(r'(PASS|FAIL)(?:[:.]\s.*|[:.]?)$')
TEXT_ONLY = ('.md', '.rst')
LIVE = re.compile(r'main|master|production', re.I)
STAGING = re.compile(r'staging\b', re.I)
LEAD_WORDS = {'if', 'elif', 'then', 'else', 'do', 'while', 'until', '!', '{'} | {
    'time',
    'env',
    'sudo',
    'exec',
    'command',
    'nohup',
}
SHELLS = {'sh', 'bash', 'zsh', 'dash'}
GLOBAL_VALUES = {'-C', '-c', '-R', '--repo', '--git-dir', '--work-tree'}
DUPLICATED_OUTPUT = re.compile(r'\d*>&\d')
REDIRECT = re.compile(r'\d*(?:>>?|<)(.*)')
ASSIGNMENT = re.compile(r'(\w+)=(.*)', re.S)
QUOTED = re.compile(r'"(?:\\.|[^"\\])*"|\'[^\']*\'|\\.', re.S)
HIDDEN = {ord(char): 0xE000 + ord(char) for char in '<>;&|()\n'}
SHOWN = {hidden: char for char, hidden in HIDDEN.items()}
MERGE_VALUES = {'-t', '--subject', '-b', '--body', '-F', '--body-file'} | {
    '-A',
    '--author-email',
    '--match-head-commit',
}
PUSH_VALUES = {'-o', '--push-option', '--repo', '--receive-pack', '--exec'}
GH_TIMEOUT = 15


@dataclass(frozen=True)
class Command:
    words: list[str]
    reason: str
    folder: str


@dataclass(frozen=True)
class Change:
    head: str
    files: list[str]


def proof_folders(head: str, folder: str) -> list[Path]:
    shared = gate.git(
        *('-C', folder, 'rev-parse', '--path-format=absolute', '--git-common-dir')
    )
    if not shared:
        return []
    homes = [Path(shared), *Path(shared, 'worktrees').glob('*')]
    return [home / 'kagestack-proof' / head for home in homes]


def judged_pass(head: str, folder: str) -> bool:
    records = [
        record
        for proofs in proof_folders(head, folder)
        for prefix in JUDGED
        for record in proofs.glob(f'{prefix}*')
    ]
    return any(passed(verdict_of(record)) for record in records)


def passed(verdict: str) -> bool:
    lines = (VERDICT.match(line.strip(' *_`').upper()) for line in verdict.splitlines())
    return next((m.group(1) for m in lines if m), '') == 'PASS'


def verdict_of(path: Path) -> str:
    try:
        with open(path) as record:
            verdict = json.load(record).get('verdict', '')
    except (OSError, ValueError, AttributeError):
        return ''
    return verdict if isinstance(verdict, str) else ''


def split_commands(text: str) -> list[list[str]]:
    plain = without_comments(without_heredoc_bodies(text)).replace('\\\n', ' ')
    plain = QUOTED.sub(lambda quoted: quoted[0].translate(HIDDEN), plain)
    plain = DUPLICATED_OUTPUT.sub(' ', plain).replace('&>', '>')
    lexer = shlex.shlex(
        plain.replace('\n', ' ; '), posix=True, punctuation_chars=';&|()'
    )
    lexer.whitespace_split = True
    lexer.commenters = ''
    commands: list[list[str]] = [[]]
    for word in lexer:
        if word and set(word) <= set(';&|()'):
            commands.extend([paren] for paren in word if paren in '()')
            commands.append([])
        else:
            commands[-1].append(word)
    return [without_redirects(words) for words in commands]


def without_redirects(words: list[str]) -> list[str]:
    kept, skip = [], False
    for word in words:
        redirect = REDIRECT.fullmatch(word)
        if skip:
            skip = False
        elif redirect:
            skip = not redirect[1]
        else:
            kept.append(word.translate(SHOWN))
    return kept


def without_wrappers(words: list[str]) -> tuple[list[str], str]:
    reason = ''
    while words:
        assigned = ASSIGNMENT.fullmatch(words[0])
        if assigned and assigned[1] == 'KS_NOT_VERIFIED':
            reason = assigned[2].strip()
        if words[0] in ('timeout', 'nice'):
            words = words[1:]
            while words and words[0].startswith(('-', *'0123456789')):
                words = words[1:]
        elif assigned or words[0] in LEAD_WORDS:
            words = words[1:]
        else:
            break
    return words, reason


def without_global_options(words: list[str]) -> tuple[list[str], list[str]]:
    tool, rest, options = words[0], words[1:], []
    while rest and rest[0].startswith('-'):
        size = 2 if rest[0] in GLOBAL_VALUES else 1
        options, rest = [*options, *rest[:size]], rest[size:]
    return [tool, *rest], options


def entered(folder: str, named: str) -> str:
    here = re.sub(r'\$(?:PWD\b|\{PWD\})', lambda _: folder, named)
    path = Path(folder, os.path.expandvars(os.path.expanduser(here)))
    return str(path) if path.is_dir() else folder


def read_commands(text: str, folder: str) -> list[Command]:
    found, outer, carried = [], [], ''
    for raw in split_commands(text):
        if raw == ['(']:
            outer.append(folder)
        elif raw == [')'] and outer:
            folder = outer.pop()
        words, reason = without_wrappers(raw)
        if not words:
            carried = reason or carried
            continue
        words = [os.path.basename(words[0]), *words[1:]]
        if words[0] == 'cd':
            carried = reason or carried
            for named in positional(words[1:], set())[:1]:
                folder = entered(folder, named)
        elif words[0] in SHELLS and len(words) > 2 and words[1].endswith('c'):
            inner = read_commands(words[2], folder)
            found.extend(
                replace(each, reason=each.reason or reason or carried) for each in inner
            )
        elif words[0] in ('git', 'gh'):
            words, options = without_global_options(words)
            inside = folder
            if '-C' in options:
                inside = entered(folder, options[options.index('-C') + 1])
            found.append(
                Command([*words, *repo_named(options)], reason or carried, inside)
            )
    return found


def positional(words: list[str], takes_value: set[str]) -> list[str]:
    short = {word[1] for word in takes_value if len(word) == 2}
    kept, skip = [], False
    for word in words:
        if skip:
            skip = False
        elif word.startswith('-'):
            cluster = re.fullmatch(r'-[A-Za-z]+', word)
            skip = word in takes_value or bool(cluster and word[-1] in short)
        else:
            kept.append(word)
    return kept


def repo_named(words: list[str]) -> list[str]:
    for index, word in enumerate(words):
        if word in ('-R', '--repo') and index + 1 < len(words):
            return ['-R', words[index + 1]]
        if word.startswith('--repo='):
            return ['-R', word.removeprefix('--repo=')]
    return []


def goes_live(branch: str, folder: str) -> bool:
    default = gate.git('-C', folder, 'rev-parse', '--abbrev-ref', 'origin/HEAD')
    return bool(LIVE.fullmatch(branch)) or f'origin/{branch}' == default


def merged_changes(command: Command) -> list[Change]:
    words = command.words[3:]
    if {'--disable-auto', '--help', '-h'} & set(words):
        return []
    pull = positional(words, MERGE_VALUES | {'-R', '--repo'})[:1]
    fields = ['--json', 'headRefOid,baseRefName,files,changedFiles']
    try:
        result = subprocess.run(
            ['gh', 'pr', 'view', *pull, *repo_named(words), *fields],
            cwd=command.folder,
            capture_output=True,
            text=True,
            timeout=GH_TIMEOUT,
        )
        seen = json.loads(result.stdout)
        head, base = seen['headRefOid'], seen['baseRefName']
        files = [file['path'] for file in seen['files']]
        unlisted = seen['changedFiles'] > len(files)
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return []
    if STAGING.match(base) or not goes_live(base, command.folder):
        return []
    return [Change(head, [*files, 'unlisted files'] if unlisted else files)]


def bare_target(inside: tuple[str, str], current: str) -> str:
    tracked = gate.git(*inside, 'rev-parse', '--abbrev-ref', '@{push}')
    return tracked.partition('/')[2] or current


def files_since(lives: list[str], head: str, inside: tuple[str, str]) -> list[str]:
    for live in lives:
        diff = gate.run_git(*inside, 'diff', '--name-only', f'{live}...{head}')
        if diff is not None and diff.returncode == 0:
            return diff.stdout.splitlines()
    return lives


def pushed_changes(command: Command) -> list[Change]:
    words = command.words[2:]
    if {'--delete', '-d', '--dry-run', '-n'} & set(words):
        return []
    inside = ('-C', command.folder)
    current = gate.git(*inside, 'branch', '--show-current')
    remote, *refs = positional(words, PUSH_VALUES) or ['origin']
    if not refs and '--tags' in words:
        return []
    changes = []
    for ref in refs or [f'HEAD:{bare_target(inside, current)}']:
        source, _, target = ref.lstrip('+').partition(':')
        target = target or (current if source == 'HEAD' else source)
        branch = target.removeprefix('refs/heads/')
        if not source or not LIVE.fullmatch(branch):
            continue
        head = gate.git(*inside, 'rev-parse', '--verify', f'{source}^{{commit}}')
        if head:
            lives = [f'{remote}/{branch}', f'origin/{branch}']
            changes.append(Change(head, files_since(lives, head, inside)))
    return changes


def changes_going_live(command: Command) -> list[Change]:
    if command.words[:3] == ['gh', 'pr', 'merge']:
        return merged_changes(command)
    if command.words[:2] == ['git', 'push']:
        return pushed_changes(command)
    return []


def unproven(text: str) -> str:
    for command in read_commands(text, os.getcwd()):
        for change in [] if command.reason else changes_going_live(command):
            only_text = all(path.endswith(TEXT_ONLY) for path in change.files)
            if not only_text and not judged_pass(change.head, command.folder):
                return change.head
    return ''


def send_back(head: str) -> None:
    outcome = '--done-when "<what a user sees when it works>"'
    run = gate.ks_command('proof', outcome, '--run "<command>"')
    shot = gate.ks_command('proof', outcome, '<screenshot or report>')
    reason = (
        f'Commit {head[:12]} has no proof, so it cannot go live yet. In a checkout '
        'of that commit, drive the change the way a user does, then prove it with '
        f'`{run}` (ks runs the command itself) or `{shot}`. A fresh judge checks the '
        'evidence against the outcome, and only a pass counts. Then run this command '
        'again from inside that checkout, and put the proof in your final report. If you cannot prove it, put '
        'KS_NOT_VERIFIED="<why>" before the command and say so in the final report. '
        'Staging needs no proof. KS_PROOF=0 turns this off.'
    )
    decision = {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': reason,
    }
    print(json.dumps({'hookSpecificOutput': decision}))


def main() -> None:
    if os.environ.get('KS_PROOF') == '0':
        return
    try:
        event = json.load(sys.stdin)
        text = event['tool_input']['command']
        head = unproven(text) if 'merge' in text or 'push' in text else ''
    except (ValueError, KeyError, TypeError):
        return
    if head:
        send_back(head)


main()
