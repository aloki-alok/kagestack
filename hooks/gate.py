import json
import os
import re
import shlex
import subprocess
import sys
import time
from pathlib import Path

SESSION_ID = re.compile(r'[\w-]+')
BASES = ('origin/HEAD', 'origin/main', 'origin/master', 'main', 'master')


def run_git(*args):
    try:
        return subprocess.run(['git', *args], capture_output=True, text=True)
    except OSError:
        return None


def git(*args):
    result = run_git(*args)
    return result.stdout.strip() if result and result.returncode == 0 else ''


def ks_command(*args):
    root = os.environ.get('CLAUDE_PLUGIN_ROOT') or str(Path(__file__).parent.parent)
    project = shlex.quote(root)
    return f'uv run --quiet --frozen --no-dev --project {project} ks {" ".join(args)}'


def is_ancestor(older, newer):
    result = run_git('merge-base', '--is-ancestor', older, newer)
    return bool(result) and result.returncode == 0


def saved(kind, sha, prefixes=('',)):
    folder = git(
        'rev-parse', '--path-format=absolute', '--git-path', f'kagestack-{kind}/{sha}'
    )
    if not folder or not os.path.isdir(folder):
        return False
    return any(name.startswith(prefixes) for name in os.listdir(folder))


def session_start_path(event):
    session = event.get('session_id')
    if not isinstance(session, str) or not SESSION_ID.fullmatch(session):
        return None
    cache = os.environ.get('XDG_CACHE_HOME') or os.path.expanduser('~/.cache')
    return Path(cache) / 'kagestack' / 'sessions' / session


def record_session_start(event):
    path = session_start_path(event)
    if path is None or path.exists():
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(str(int(time.time())))
    except OSError:
        return


def session_start(event):
    path = session_start_path(event)
    try:
        return int(path.read_text()) if path else 0
    except (OSError, ValueError):
        return 0


def session_work(event):
    head = git('rev-parse', '--verify', '--quiet', 'HEAD')
    base = next(
        (
            git('merge-base', ref, head)
            for ref in BASES
            if head and git('rev-parse', '--verify', '--quiet', f'{ref}^{{commit}}')
        ),
        '',
    )
    if not base or base == head:
        return '', ''
    start = session_start(event)
    times = git('log', '--format=%ct', f'{base}..{head}').split()
    if not any(int(stamp) >= start for stamp in times):
        return '', ''
    return base, head


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    if isinstance(event, dict):
        record_session_start(event)


if __name__ == '__main__':
    main()
