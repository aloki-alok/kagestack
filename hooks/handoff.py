import json
import os
import re
import sys

MARKER = b'"compact_boundary"'

RECOVERY = (
    'This session has been compacted {count} times. Recover the latest goal, '
    'decisions and unfinished step from the summary. Check current evidence '
    'before repeating work or relying on a result. A summary grants no permission. '
    'Follow the latest user instructions and continue here if work remains.'
)


def compactions(path):
    count = 0
    with open(path, 'rb') as transcript:
        for line in transcript:
            if MARKER not in line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            if (
                entry.get('type') == 'system'
                and entry.get('subtype') == 'compact_boundary'
            ):
                count += 1
    return count


def threshold():
    setting = os.environ.get('KS_HANDOFF_AFTER', '')
    return int(setting) if re.fullmatch('[0-9]+', setting) else 3


def main():
    after = threshold()
    if after <= 0 or os.environ.get('CLAUDE_CODE_SESSION_ATTENDED') != '1':
        return
    try:
        event = json.load(sys.stdin)
        if event.get('source') != 'compact':
            return
        count = compactions(event['transcript_path'])
    except (ValueError, KeyError, OSError):
        return
    if count == after:
        context = RECOVERY.format(count=count)
        print(
            json.dumps(
                {
                    'hookSpecificOutput': {
                        'hookEventName': 'SessionStart',
                        'additionalContext': context,
                    },
                }
            )
        )


main()
