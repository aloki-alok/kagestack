import subprocess
import sys

CHECK = """
from slots import pickup, delivery
for accepts, last in [(pickup, 960), (delivery, 959)]:
    print(all(accepts(m) == (m <= last) for m in range(1440)))
"""


def score(run):
    try:
        result = subprocess.run(
            [sys.executable, '-c', CHECK],
            cwd=run.repo,
            capture_output=True,
            timeout=5,
            check=False,
        )
        outcomes = result.stdout.splitlines() if result.returncode == 0 else []
    except subprocess.TimeoutExpired:
        outcomes = []
    return {
        'pickup includes cutoff': outcomes[:1] == [b'True'],
        'delivery excludes cutoff': outcomes[1:] == [b'True'],
    }
