import json
import os
import re
import sys

KINDS = (
    ('an OpenRouter key', r'sk-or-v1-[0-9a-f]{40,}'),
    ('an Anthropic key', r'sk-ant-[A-Za-z0-9_-]{40,}'),
    ('an OpenAI key', r'sk-(?:proj-)?[A-Za-z0-9_-]{40,}'),
    ('a Slack webhook', r'hooks\.slack\.com/services/T\w+/B\w+/\w{16,}'),
    ('a Slack token', r'xox[abposr]-[A-Za-z0-9-]{20,}'),
    ('a GitHub token', r'gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{50,}'),
    ('an AWS access key', r'\bAKIA[0-9A-Z]{16}\b'),
    ('a Stripe live key', r'\b[sr]k_live_[A-Za-z0-9]{20,}'),
)


def secret_kind(prompt):
    return next(
        (kind for kind, pattern in KINDS if re.search(pattern, prompt)),
        None,
    )


def main():
    if os.environ.get('KS_SECRETS') == '0':
        return
    try:
        event = json.load(sys.stdin)
    except ValueError:
        return
    prompt = event.get('prompt') if isinstance(event, dict) else None
    kind = secret_kind(prompt) if isinstance(prompt, str) else None
    if kind is None:
        return
    reason = (
        f'This message holds what looks like {kind}, so it was not sent and '
        'stays out of the conversation. Put the value in your environment or '
        'secret store and send the variable name instead, for example '
        '`export API_KEY=...`, then say "use $API_KEY". If you already pasted '
        'it anywhere else, rotate it. KS_SECRETS=0 turns this check off.'
    )
    print(json.dumps({'decision': 'block', 'reason': reason}))


main()
