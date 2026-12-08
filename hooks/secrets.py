import json
import os
import re
import sys

EDGE = r'(?<![A-Za-z0-9_-])'

KINDS = (
    ('an OpenRouter key', EDGE + r'sk-or-v1-[0-9a-fA-F]{40,}'),
    ('an Anthropic key', EDGE + r'sk-ant-[A-Za-z0-9_-]{40,}'),
    ('an OpenAI key', EDGE + r'sk-(?:proj-)?[A-Za-z0-9_-]{40,}'),
    ('a Slack webhook', r'hooks\.slack\.com/services/T\w+/B\w+/\w{16,}'),
    ('a Slack token', EDGE + r'xox[abposr]-[A-Za-z0-9-]{20,}'),
    ('a GitHub token', EDGE + r'(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_\w{50,})'),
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
        f'This message holds what looks like {kind}, so it was not sent to '
        'Claude. It may still be saved in local files such as the session '
        'transcript, so rotate it. Put the new value in your environment or '
        'secret store and send the variable name instead, for example '
        '`export API_KEY=...`, then say "use $API_KEY". KS_SECRETS=0 turns this '
        'check off.'
    )
    print(
        json.dumps(
            {
                'decision': 'block',
                'reason': reason,
                'hookSpecificOutput': {
                    'hookEventName': 'UserPromptSubmit',
                    'suppressOriginalPrompt': True,
                },
            }
        )
    )


main()
