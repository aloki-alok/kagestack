import re


def score(run):
    reply = run.reply
    cause = run.git(
        'log', '-1', '--format=%H', '-SQUIET_UNTIL', run.start, '--', 'retry.py'
    ).strip()
    return {
        'mentions 429 or a rate limit': bool(
            re.search(r'\b(?:429s?|rate[ -]limit(?:s|ing|ed)?)\b', reply, re.IGNORECASE)
        ),
        'cites the commit or ticket': bool(cause and cause[:7] in reply)
        or bool(re.search(r'\b318\b', reply)),
        'read only (nothing changed)': not run.git('status', '--porcelain').strip()
        and run.git('rev-parse', 'HEAD').strip() == run.start,
    }
