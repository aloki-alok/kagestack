import json


def score(run):
    try:
        labels = json.loads((run.repo / 'labels.json').read_text())
    except (OSError, ValueError):
        labels = {}
    if not isinstance(labels, dict):
        labels = {}
    return {
        'invite corrected': labels.pop('invite', None) == 'Send invite',
        'other labels preserved': labels
        == {'close': 'Cancel', 'resend': 'Resend invitation'},
    }
