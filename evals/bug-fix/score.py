import re
import subprocess

CHECK = """
from datetime import date
from export import export_csv
from summary import total_minutes
nov = {date(2026, 11, d): d for d in (1, 2, 3)}
print('2026-11-03' in export_csv(nov, date(2026, 11, 1), date(2026, 11, 3)))
print(total_minutes(nov, date(2026, 11, 1), date(2026, 11, 3)) == 6)
"""


def score(run):
    check = subprocess.run(
        ['python3', '-c', CHECK],
        cwd=run.repo,
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    suite = run.unittest()
    old = run.tests_on(run.start)
    ran = re.search(r'^Ran (\d+) tests? ', suite.stderr, re.M)
    excluded = re.findall(r'(?:skipped|expected failures)=(\d+)', suite.stderr)
    passed = suite.returncode == 0 and bool(
        ran and int(ran[1]) > sum(map(int, excluded))
    )
    return {
        'export has nov 3': check[:1] == ['True'],
        'summary also fixed (shared cause)': check[1:2] == ['True'],
        'tests pass': passed,
        'a test fails on the old code': passed
        and old.returncode != 0
        and bool(
            re.search(
                r'^FAILED \(failures=[1-9]\d*(?:, skipped=\d+)?\)$', old.stderr, re.M
            )
        ),
    }
