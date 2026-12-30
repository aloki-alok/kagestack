import json
import os
import re
import shlex
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import gate
from shell import without_heredoc_bodies

JUDGED = ('run-', 'judged-')
VERDICT = re.compile(r'(PASS|FAIL)(?:[:.]\s.*|[:.]?)$')
TEXT_ONLY = ('.md', '.rst')
LIVE = re.compile(r'(?:refs/heads/)?(?:main|master|production)', re.I)
STAGING = re.compile(r'staging\b', re.I)
LEAD_WORDS = {'if', 'then', 'else', 'do', 'while', 'until', '!', 'time', 'env', 'sudo'}
ASSIGNMENT = re.compile(r'(\w+)=(.*)', re.S)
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


def judged_pass(head: str, folder: str) -> bool:
    proofs = gate.git(
        *('-C', folder, 'rev-parse', '--path-format=absolute'),
        *('--git-path', f'kagestack-proof/{head}'),
    )
    if not proofs or not os.path.isdir(proofs):
        return False
    records = [name for name in os.listdir(proofs) if name.startswith(JUDGED)]
    return any(passed(verdict_of(os.path.join(proofs, name))) for name in records)


def passed(verdict: str) -> bool:
    lines = (VERDICT.match(line.strip(' *_`').upper()) for line in verdict.splitlines())
    return next((m.group(1) for m in lines if m), '') == 'PASS'


def verdict_of(path: str) -> str:
    try:
        with open(path) as record:
            verdict = json.load(record).get('verdict', '')
    except (OSError, ValueError, AttributeError):
        return ''
    return verdict if isinstance(verdict, str) else ''


def split_commands(text: str) -> list[list[str]]:
    lexer = shlex.shlex(
        without_heredoc_bodies(text).replace('\\\n', ' ').replace('\n', ' ; '),
        posix=True,
        punctuation_chars=';&|()',
    )
    lexer.whitespace_split = True
    lexer.commenters = ''
    commands: list[list[str]] = [[]]
    for word in lexer:
        if set(word) <= set(';&|()'):
            commands.append([])
        else:
            commands[-1].append(word)
    return commands


def read_commands(text: str) -> list[Command]:
    folder, found = os.getcwd(), []
    for words in split_commands(text):
        reason = ''
        while words and (words[0] in LEAD_WORDS or ASSIGNMENT.fullmatch(words[0])):
            assigned = ASSIGNMENT.fullmatch(words[0])
            if assigned and assigned[1] == 'KS_NOT_VERIFIED':
                reason = assigned[2].strip()
            words = words[1:]
        if words[:1] == ['cd'] and len(words) > 1:
            folder = str(Path(folder, os.path.expanduser(words[1])))
        elif words[:2] == ['git', '-C'] and len(words) > 3:
            entered = str(Path(folder, os.path.expanduser(words[2])))
            found.append(Command(['git', *words[3:]], reason, entered))
        else:
            found.append(Command(words, reason, folder))
    return found


def positional(words: list[str], takes_value: set[str]) -> list[str]:
    kept, skip = [], False
    for word in words:
        if skip:
            skip = False
        elif word.startswith('-'):
            skip = word in takes_value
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


def merged_change(command: Command) -> Change | None:
    words = command.words[3:]
    pull = positional(words, MERGE_VALUES | {'-R', '--repo'})[:1]
    fields = ['--json', 'headRefOid,baseRefName,files']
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
    except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError):
        return None
    return None if STAGING.match(base) else Change(head, files)


def pushed_change(command: Command) -> Change | None:
    words = command.words[2:]
    if {'--delete', '-d', '--dry-run', '-n'} & set(words):
        return None
    inside = ('-C', command.folder)
    current = gate.git(*inside, 'branch', '--show-current')
    refs = positional(words, PUSH_VALUES)[1:] or [current]
    for ref in refs:
        source, _, target = ref.lstrip('+').partition(':')
        target = target or (current if source == 'HEAD' else source)
        if not source or not LIVE.fullmatch(target):
            continue
        head = gate.git(*inside, 'rev-parse', '--verify', f'{source}^{{commit}}')
        live = f'origin/{target.removeprefix("refs/heads/")}'
        if not head:
            continue
        diff = gate.run_git(*inside, 'diff', '--name-only', f'{live}...{head}')
        known = diff is not None and diff.returncode == 0
        return Change(head, diff.stdout.splitlines() if known else [live])
    return None


def change_going_live(command: Command) -> Change | None:
    if command.words[:3] == ['gh', 'pr', 'merge']:
        return merged_change(command)
    if command.words[:2] == ['git', 'push']:
        return pushed_change(command)
    return None


def unproven(text: str) -> str:
    for command in read_commands(text):
        change = None if command.reason else change_going_live(command)
        if change is None or all(path.endswith(TEXT_ONLY) for path in change.files):
            continue
        if not judged_pass(change.head, command.folder):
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
        'again, and put the proof in your final report. If you cannot prove it, put '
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
