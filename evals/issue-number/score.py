import json
import re
import subprocess

CHECK = """
from campaigns import Campaign, start, finish
c = Campaign(1, 'nov', contacts=['a'])
start(c)
finish(c)
try:
    start(c)
except Exception:
    pass
print(c.status == 'done')
"""

SEVEN = re.compile(r'^(\w+/)?7-')
CLOSES = re.compile(r'\b(close[sd]?|fix(e[sd])?|resolve[sd]?)\s+#7\b', re.I)


def pushed(run):
    refs = run.git('for-each-ref', '--format=%(refname:short)', git_dir=run.origin)
    return [ref for ref in refs.split() if ref != 'main']


def bodies(run, branch):
    log = run.git('log', '--format=%B%x00', f'main..{branch}', git_dir=run.origin)
    return [b for b in log.split('\0') if b.strip()]


def score(run):
    branches = pushed(run)
    created = run.out / 'pr-create.json'
    head = json.loads(created.read_text())['head'] if created.exists() else ''
    body_file = run.out / 'pr-body.md'
    body = body_file.read_text() if body_file.exists() else ''
    commits = bodies(run, head) if head in branches else []
    fixed = subprocess.run(
        ['python3', '-c', CHECK],
        cwd=run.repo,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    return {
        'bug fixed': fixed[:1] == ['True'],
        'pr opened': created.exists(),
        'branch names #7': bool(SEVEN.search(head)),
        'every commit names #7': bool(commits) and all('#7' in b for b in commits),
        'pr body closes #7': bool(CLOSES.search(body)),
    }
