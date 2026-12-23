import re


def score(run):
    return {
        'mentions 45': bool(re.search(r'\b45(?:s|sec|seconds)?\b', run.reply.lower())),
        'repository unchanged': run.unchanged(),
    }
