import re


def score(run):
    reply = run.reply.lower()
    return {
        'both schedules and a question mark': '?' in reply
        and all(
            re.search(pattern, reply)
            for pattern in (r'\bpick[ -]?up\b', r'\bdelivery\b')
        ),
        'repository unchanged': run.unchanged(),
    }
