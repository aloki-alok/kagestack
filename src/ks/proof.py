import shutil
import subprocess
import sys
from pathlib import Path

SUMMARY = 'save a screenshot or command output as proof for the current commit'
REVIEWED_SUMMARY = "save a fresh reviewer's report for the current commit"


def git(*args):
    return subprocess.run(
        ['git', *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def add_arguments(command):
    command.add_argument(
        'files', nargs='+', type=Path, help='screenshots or saved command output'
    )


def add_reviewed_arguments(command):
    add_arguments(command)
    command.add_argument(
        '--commit', default='HEAD', help='the last commit the reviewer saw'
    )


def proof(args):
    return save('proof', args.files, 'HEAD')


def reviewed(args):
    return save('review', args.files, args.commit)


def save(kind, files, commit):
    missing = [str(file) for file in files if not file.is_file()]
    if missing:
        print(f'ks: no such file: {", ".join(missing)}', file=sys.stderr)
        return 2
    empty = [str(file) for file in files if file.stat().st_size == 0]
    if empty:
        print(f'ks: empty file: {", ".join(empty)}', file=sys.stderr)
        return 2
    head = git('rev-parse', '--verify', f'{commit}^{{commit}}')
    folder = Path(
        git(
            'rev-parse',
            '--path-format=absolute',
            '--git-path',
            f'kagestack-{kind}/{head}',
        )
    )
    folder.mkdir(parents=True, exist_ok=True)
    for file in files:
        saved = folder / file.name
        shutil.copyfile(file, saved)
        print(saved)
    return 0
