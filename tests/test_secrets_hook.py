import json
import os
import subprocess
from pathlib import Path

HOOK = Path(__file__).parent.parent / 'hooks/secrets.py'

FILLER = 'a1B2c3D4e5F6g7H8i9J0k1L2m3N4o5P6q7R8s9T0u1V2w3X4y5Z6'


def submit(prompt, env=None):
    clean = {k: v for k, v in os.environ.items() if not k.startswith('KS_')}
    event = {'hook_event_name': 'UserPromptSubmit', 'prompt': prompt}
    return subprocess.run(
        ['python3', HOOK],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=True,
        env={**clean, **(env or {})},
    ).stdout


def stopped(output):
    served = json.loads(output)
    assert served['decision'] == 'block'
    return served['reason']


def test_openrouter_key_is_stopped_before_it_is_sent():
    key = 'sk-' + 'or-v1-' + '0123456789abcdef' * 4

    reason = stopped(submit(f'{key} use this staging api key for openrouter'))

    assert 'OpenRouter' in reason
    assert key not in reason


def test_anthropic_key_is_stopped():
    assert 'Anthropic' in stopped(submit('sk-' + 'ant-api03-' + FILLER[:48]))


def test_openai_key_is_stopped():
    assert 'OpenAI' in stopped(submit('sk-' + 'proj-' + FILLER + FILLER))


def test_uppercase_openrouter_key_keeps_its_name():
    key = 'sk-' + 'or-v1-' + '0123456789ABCDEF' * 4

    assert 'OpenRouter' in stopped(submit(key))


def test_slack_token_is_stopped():
    assert 'Slack token' in stopped(submit('xox' + 'b-' + FILLER[:30]))


def test_long_dashed_word_holding_sk_is_sent():
    prompt = 'rename task-management-system-with-very-long-descriptive-name-here'

    assert submit(prompt) == ''
    assert submit('/Users/me/disk-usage-monitoring-dashboard-for-the-cluster') == ''


def test_slack_webhook_is_stopped():
    url = 'https://hooks.slack.com/' + 'services/T086ABC12/B0CNZ34XY/' + FILLER[:24]

    assert 'Slack webhook' in stopped(submit(f'{url}  here you go'))


def test_github_token_is_stopped():
    assert 'GitHub' in stopped(submit('token: ' + 'gh' + 'p_' + FILLER[:36]))


def test_aws_access_key_is_stopped():
    assert 'AWS' in stopped(submit('AKIA' + 'Z7QW2XK4M9P3R8T1 is the key'))


def test_stripe_live_key_is_stopped():
    assert 'Stripe' in stopped(submit('sk_' + 'live_' + FILLER[:30]))


def test_blocked_message_does_not_echo_the_prompt():
    served = json.loads(submit('AKIA' + 'Z7QW2XK4M9P3R8T1'))

    assert served['hookSpecificOutput']['suppressOriginalPrompt'] is True


def test_reason_says_how_to_share_it_safely():
    reason = stopped(submit('AKIA' + 'Z7QW2XK4M9P3R8T1'))

    assert 'environment' in reason
    assert 'rotate' in reason


def test_prompt_that_talks_about_keys_is_sent():
    assert submit('rotate the sk-or key and the slack webhook please') == ''


def test_short_placeholder_is_sent():
    assert submit('set OPENROUTER_API_KEY=sk-or-v1-xxxx in the env') == ''


def test_switch_turns_it_off():
    prompt = 'AKIA' + 'Z7QW2XK4M9P3R8T1'

    assert submit(prompt, env={'KS_SECRETS': '0'}) == ''


def test_input_it_cannot_read_is_sent():
    result = subprocess.run(
        ['python3', HOOK], input='not json', capture_output=True, text=True
    )

    assert (result.returncode, result.stdout) == (0, '')
