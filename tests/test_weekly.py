import json
import os
import subprocess
import sys
from pathlib import Path

KS = Path(sys.executable).parent / 'ks'
START = '2026-12-13T18:30:00Z'


def run(home, *options):
    return subprocess.run(
        [KS, 'weekly', '--week', '2026-12-14', *options],
        env={**os.environ, 'HOME': str(home), 'TZ': 'Asia/Kolkata'},
        capture_output=True,
        text=True,
    )


def write(home, name, events):
    path = home / '.claude/projects' / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(''.join(json.dumps(event) + '\n' for event in events))
    return path


def stop(uid, *errors, timestamp=START):
    return dict(
        type='system',
        subtype='stop_hook_summary',
        uuid=uid,
        timestamp=timestamp,
        hookErrors=errors,
    )


def message(role, content):
    return dict(type=role, timestamp=START, message={'content': content})


def interruption(tool=False):
    text = (
        '[Request interrupted by user for tool use]'
        if tool
        else '[Request interrupted by user]'
    )
    return message('user', [{'type': 'text', 'text': text}])


def test_interrupted_sessions_are_distinct_from_prompts_and_events(tmp_path):
    marker = dict(interruption(True), uuid='shared')
    write(
        tmp_path,
        'project/first.jsonl',
        [
            message('user', 'private'),
            call('a'),
            result('a'),
            marker,
            call('b'),
            result('b'),
            interruption(),
            marker,
            dict(interruption(), timestamp='2026-12-13T18:29:59Z'),
        ],
    )
    write(tmp_path, 'project/second.jsonl', [message('user', 'other')])
    output = run(tmp_path, '--json').stdout
    assert 'private' not in output
    first, last = json.loads(output)['weeks']
    assert first['other']['interrupted_sessions'] == 1
    counts = last['other']
    assert counts['prompts'] == 2
    assert counts['interruptions'] == 2
    assert counts['tool_interruptions'] == 1
    assert counts['interrupted_sessions'] == 1
    assert counts['same_retries'] == 0
    assert '1/2 (50.0%)' in run(tmp_path).stdout


def test_only_standalone_user_text_markers_count_as_interruptions(tmp_path):
    block = interruption()['message']['content'][0]
    write(
        tmp_path,
        'project/plain.jsonl',
        [
            message('user', block['text']),
            message('assistant', [block]),
            message('user', [block, block]),
            dict(interruption(), isMeta=True),
            message('user', 'quoted ' + block['text']),
            message('user', [dict(type='tool_result', content=block['text'])]),
        ],
    )
    write(
        tmp_path,
        'project/kage.jsonl',
        [
            interruption(),
            message('user', '<channel source="kage">'),
            interruption(True),
        ],
    )
    week = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]
    assert week['other']['interruptions'] == 0
    assert week['channel']['interruptions'] == 2
    assert week['channel']['prompts'] == 1
    assert week['channel']['interrupted_sessions'] == 1


def call(uid, value='secret', name='Example'):
    return message(
        'assistant', [dict(type='tool_use', id=uid, name=name, input={'arg': value})]
    )


def result(uid, error=True):
    return message('user', [dict(type='tool_result', tool_use_id=uid, is_error=error)])


def test_identical_retries_split_by_result_without_saving_arguments(tmp_path):
    write(
        tmp_path,
        'project/retry.jsonl',
        [
            call('a'),
            result('a'),
            call('b'),
            result('b'),
            message('assistant', 'thinking'),
            call('c'),
            result('c', False),
            call('d'),
            result('d'),
            call('e', 'changed'),
            result('e'),
            call('f', 'changed', 'Other'),
            result('f'),
        ],
    )
    output = run(tmp_path, '--json').stdout
    assert 'secret' not in output
    counts = json.loads(output)['weeks'][1]['other']
    assert counts['errors'] == 5
    assert counts['same_retries'] == 2
    assert counts['repeat_errors'] == 1
    assert '1/2 (50.0%)' in run(tmp_path).stdout


def test_retries_require_an_adjacent_matched_pair_in_one_turn(tmp_path):
    write(
        tmp_path,
        'project/gaps.jsonl',
        [
            call('a'),
            result('a'),
            message('user', 'again'),
            call('b'),
            result('b'),
            stop('end'),
            call('c'),
            result('c'),
            call('d'),
            call('e'),
            result('d'),
            result('e'),
            call('f'),
            result('f'),
            call('g'),
            result('unmatched'),
            call('h'),
            result('h'),
            call('i'),
        ],
    )
    counts = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']
    assert counts['same_retries'] == 0


def test_two_local_weeks_count_each_blocked_stop_once(tmp_path):
    blocked = stop('a', 'Your reply ends with a question', 'Commit secret has no proof')
    write(
        tmp_path,
        'project/first.jsonl',
        [
            message('user', 'secret'),
            stop('before', timestamp='2026-12-13T18:29:59Z'),
            blocked,
            stop('b'),
            stop('after', timestamp='2026-12-20T18:30:00Z'),
        ],
    )
    write(tmp_path, 'project/copy.jsonl', [blocked])
    write(tmp_path, 'project/first/subagents/agent.jsonl', [stop('side')])
    result = run(tmp_path, '--json')
    assert result.returncode == 0, result.stderr
    assert 'secret' not in result.stdout
    previous, current = json.loads(result.stdout)['weeks']
    assert previous['other']['stops'] == 1
    assert current['start'] == '2026-12-14'
    assert current['other']['stops'] == 2
    assert current['other']['blocked'] == 1
    assert current['other']['decide'] == current['other']['proof'] == 1


def test_weekly_summary_reports_failures_without_echoing_private_text(tmp_path):
    path = write(
        tmp_path,
        'project/private.jsonl',
        [
            message('user', 'private prompt'),
            stop('a', 'Your reply ends with a question'),
            message('assistant', [{'type': 'tool_use', 'name': 'private tool'}]),
            message(
                'user',
                [
                    {
                        'type': 'tool_result',
                        'is_error': True,
                        'content': 'PreToolUse:Bash hook error: This command waits in the foreground',
                    }
                ],
            ),
            stop('b', 'another plugin failed'),
        ],
    )
    with path.open('ab') as stream:
        stream.write(b'{"private unfinished')
    result = run(tmp_path)
    assert result.returncode == 0
    assert 'private' not in result.stdout + result.stderr
    assert '50.0%' in result.stdout
    assert '2026-12-07' in result.stdout
    report = json.loads(run(tmp_path, '--json').stdout)
    assert report['skipped']['malformed'] == 1
    live = report['weeks'][1]['other']
    assert live['wait_denials'] == live['errors'] == live['blocked'] == 1
    assert live['text_only'] == 0


def test_session_with_only_a_prompt_is_counted(tmp_path):
    write(tmp_path, 'project/chat.jsonl', [message('user', 'hello')])
    assert (
        json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']['sessions'] == 1
    )


def test_judges_and_channel_sessions_are_separate(tmp_path):
    write(
        tmp_path,
        'project/judge.jsonl',
        [
            message('user', 'You judge whether evidence proves that a change works.'),
            message('assistant', [{'type': 'text', 'text': 'FAIL\nsecret'}]),
            stop('judge'),
        ],
    )
    write(
        tmp_path,
        'project/channel.jsonl',
        [
            message('user', '<channel source="kage" secret>'),
            stop('first', 'Your reply offers a routine step.'),
            message('assistant', [{'type': 'text', 'text': 'secret'}]),
            stop('second', 'Proof is running for secret'),
            message('assistant', [{'type': 'tool_use', 'name': 'Bash'}]),
            message('user', [{'type': 'tool_result', 'is_error': True}]),
            dict(type='system', subtype='compact_boundary', timestamp=START),
            dict(
                type='attachment',
                timestamp=START,
                attachment={
                    'type': 'hook_success',
                    'stdout': 'This session has been compacted 3 times',
                },
            ),
        ],
    )
    write(tmp_path, '-private-tmp-task/scratch.jsonl', [stop('scratch')])
    result = run(tmp_path, '--json')
    week = json.loads(result.stdout)['weeks'][1]
    assert week['judges']['fail'] == 1
    assert week['scratch']['stops'] == 1
    assert week['other']['stops'] == 0
    channel = week['channel']
    assert channel['stops'] == channel['blocked'] == 2
    assert channel['decide'] == channel['proof'] == 1
    assert channel['text_only'] == 1
    assert channel['tools'] == channel['errors'] == 1
    assert channel['compactions'] == channel['reminders'] == 1
    assert 'Compaction reminders' in run(tmp_path).stdout
    assert 'secret' not in result.stdout


def test_original_and_fork_each_count_their_own_stops(tmp_path):
    write(tmp_path, 'project/z.jsonl', [stop('first')])
    write(tmp_path, 'project/a.jsonl', [stop('first'), stop('new')])
    live = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']
    assert live['sessions'] == live['stops'] == 2


def test_text_blocks_start_a_new_turn(tmp_path):
    write(
        tmp_path,
        'project/chat.jsonl',
        [
            stop('a', 'Your reply offers a routine step'),
            message('user', [{'type': 'text', 'text': 'new request'}]),
            message('assistant', [{'type': 'text', 'text': 'answer'}]),
            stop('b'),
        ],
    )
    live = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']
    assert live['prompts'] == 1
    assert live['text_only'] == 0


def test_malformed_records_and_ambiguous_verdict(tmp_path):
    write(
        tmp_path,
        'project/judge.jsonl',
        [
            dict(type='attachment', attachment='secret', timestamp=START),
            stop(['bad']),
            dict(stop('invalid'), hookErrors=4),
            message('user', 'You judge whether evidence proves a change works.'),
            message('assistant', [{'type': 'text', 'text': 'PASS - success'}]),
            stop('judge'),
        ],
    )
    result = run(tmp_path, '--json')
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert report['weeks'][1]['judges']['unknown'] == 1
    assert report['skipped']['malformed'] == 3


def test_retry_belongs_to_the_week_that_blocked_it(tmp_path):
    write(
        tmp_path,
        'project/chat.jsonl',
        [
            stop(
                'previous',
                'Your reply offers a routine step',
                timestamp='2026-12-13T18:29:59Z',
            ),
            message('assistant', [{'type': 'text', 'text': 'rewritten'}]),
            stop('next'),
        ],
    )
    previous, current = json.loads(run(tmp_path, '--json').stdout)['weeks']
    assert previous['other']['text_only'] == 1
    assert current['other']['text_only'] == 0


def test_last_retry_is_stable_when_next_week_arrives(tmp_path):
    boundary = '2026-12-20T18:30:00Z'
    write(
        tmp_path,
        'project/chat.jsonl',
        [
            stop(
                'previous',
                'Your reply offers a routine step',
                timestamp='2026-12-20T18:29:59Z',
            ),
            dict(
                message('assistant', [{'type': 'text', 'text': 'rewritten'}]),
                timestamp=boundary,
            ),
            stop('next', timestamp=boundary),
        ],
    )
    live = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']
    assert live['text_only'] == live['stops'] == 1


def reply(text):
    return message('assistant', [{'type': 'text', 'text': text}])


def test_count_question_endings_only_on_unblocked_replies(tmp_path):
    write(
        tmp_path,
        'project/chat.jsonl',
        [
            reply('Private approval?'),
            stop('old', 'Your reply offers a routine step'),
            reply('Finished.'),
            stop('final'),
            reply('Intermediate?'),
            message('assistant', [{'type': 'tool_use', 'name': 'AskUserQuestion'}]),
            stop('tool'),
            reply('**Ready for private review?**\n'),
            stop('ask'),
            stop('ask'),
            reply('Stale?'),
            message('user', 'new request'),
            stop('empty'),
            reply('Blocked by another hook?'),
            stop('external', 'other hook failed'),
            reply('Confirmed？'),
            stop('wide'),
        ],
    )
    result = run(tmp_path, '--json')
    assert 'private' not in result.stdout.lower()
    live = json.loads(result.stdout)['weeks'][1]['other']
    assert live['replies'] == 3
    assert live['question_endings'] == 2
    assert live['question_tools'] == 1
    assert '2/3 (66.7%)' in run(tmp_path).stdout


def test_reply_is_counted_in_week_of_stop(tmp_path):
    write(
        tmp_path,
        'project/chat.jsonl',
        [
            dict(reply('Which sample?'), timestamp='2026-12-13T18:29:59Z'),
            stop('next'),
        ],
    )
    previous, current = json.loads(run(tmp_path, '--json').stdout)['weeks']
    assert previous['other']['replies'] == 0
    assert current['other']['question_endings'] == 1


def test_mixed_stop_hooks_are_measured_from_the_event(tmp_path):
    def hooked(uid, *scripts):
        commands = [
            {'command': f'python3 "${{CLAUDE_PLUGIN_ROOT}}/hooks/{script}.py"'}
            for script in scripts
        ]
        return dict(stop(uid), hookInfos=commands)

    write(
        tmp_path,
        'project/mixed.jsonl',
        [
            reply('Ready?'),
            hooked('legacy', 'review', 'proof', 'decide'),
            reply('Finished.'),
            hooked('latest', 'review', 'proof'),
            reply('Other plugin?'),
            hooked('other', 'decide'),
            reply('Partial?'),
            dict(stop('partial'), hookInfos=[None, {'command': 3}]),
            reply('Blocked?'),
            dict(hooked('halted', 'review', 'proof'), preventedContinuation=True),
        ],
    )
    live = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']
    assert live['replies'] == 4
    assert live['question_endings'] == 3
    assert live['known_stops'] == 3
    assert live['decide_stops'] == 1
    assert live['with_decide_replies'] == live['with_decide_questions'] == 1
    assert live['without_decide_replies'] == 1
    assert live['without_decide_questions'] == 0


def test_incomplete_hook_lists_do_not_establish_absence(tmp_path):
    infos = [
        {'command': f'python3 "${{CLAUDE_PLUGIN_ROOT}}/hooks/{hook}.py"'}
        for hook in ('review', 'proof')
    ]
    write(
        tmp_path,
        'project/chat.jsonl',
        [
            reply('Ready?'),
            dict(stop('a'), hookCount=3, hookInfos=infos),
        ],
    )
    live = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']
    assert live['replies'] == 1
    assert live['known_stops'] == live['without_decide_replies'] == 0


def test_skipped_events_do_not_carry_a_question_into_an_empty_stop(tmp_path):
    write(
        tmp_path,
        'project/chat.jsonl',
        [
            reply('First?'),
            dict(stop('bad'), hookErrors=4),
            stop('empty'),
            reply('Second?'),
            stop('no-date', timestamp=None),
            stop('empty2'),
        ],
    )
    live = json.loads(run(tmp_path, '--json').stdout)['weeks'][1]['other']
    assert live['stops'] == 2
    assert live['replies'] == live['question_endings'] == 0
