import json
import os
import re
import shutil
import subprocess
import sys

MEMORY_NOTE = re.compile(r'/\.claude/projects/[^/]+/memory/[^/]+\.md$')


def main():
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    path = (event.get('tool_input') or {}).get('file_path') or ''
    uv = shutil.which('uv')
    if not uv or not os.path.isfile(path):
        return
    check = 'memory' if MEMORY_NOTE.search(path) else 'check'
    command = [uv, 'run', '--quiet', '--frozen', '--no-dev', '--project']
    command += [os.environ['CLAUDE_PLUGIN_ROOT'], 'ks', check, path]
    found = subprocess.run(
        command, cwd=os.path.dirname(path), capture_output=True, text=True
    )
    if found.returncode == 1 and found.stdout.strip():
        print(json.dumps({'decision': 'block', 'reason': found.stdout.strip()}))


main()
