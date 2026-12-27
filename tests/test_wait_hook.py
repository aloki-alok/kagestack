import json
import os
import subprocess
import time
from pathlib import Path

HOOK = Path(__file__).parent.parent / 'hooks/wait.py'

POLL_LOOP = (
    'for i in $(seq 1 24); do r=$(gh run list --limit 1); '
    'case "$r" in done*) break;; esac; sleep 15; done; echo "$r"'
)


def run(command, background=False, env=None, tool='Bash', agent_id=None):
    clean = {k: v for k, v in os.environ.items() if not k.startswith('KS_')}
    event = {
        'hook_event_name': 'PreToolUse',
        'tool_name': tool,
        'tool_input': {'command': command, 'run_in_background': background},
    }
    if agent_id:
        event['agent_id'] = agent_id
    return subprocess.run(
        ['python3', HOOK],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=True,
        timeout=5,
        env={**clean, **(env or {})},
    ).stdout


def denied(output):
    served = json.loads(output)['hookSpecificOutput']
    assert served['hookEventName'] == 'PreToolUse'
    assert served['permissionDecision'] == 'deny'
    return served['permissionDecisionReason']


def test_monitor_can_poll_while_foreground_bash_cannot():
    assert run(POLL_LOOP, tool='Monitor') == ''
    assert denied(run(POLL_LOOP))


def test_foreground_poll_loop_is_sent_to_the_background():
    reason = denied(run(POLL_LOOP))

    assert 'run_in_background' in reason
    assert 'gh run watch' in reason
    assert 'Monitor' in reason


def test_until_loop_waiting_on_a_server_is_sent_back():
    assert denied(run('until curl -sf localhost:3000; do sleep 2; done'))


def test_multiline_while_loop_is_sent_back():
    assert denied(run('while true\ndo\n  gh pr checks 42 && break\n  sleep 30\ndone'))


def test_foreground_gh_watch_is_sent_back():
    assert denied(run('gh run watch 123 --exit-status'))
    assert denied(run('gh pr checks 42 --watch'))


def test_watch_after_another_command_is_sent_back():
    assert denied(run('cd repo && timeout 600 gh run watch 123'))
    assert denied(run('watch -n 5 gh run list'))


def test_watch_behind_a_prefix_is_sent_back():
    assert denied(run('time gh run watch 1'))
    assert denied(run('CI=1 sudo watch ls'))


def test_quoted_mention_of_a_watch_command_runs():
    assert run('git commit -m "docs: explain gh run watch"') == ''
    assert run('git commit -m "fix; gh run watch" -m \'x; watch tests\'') == ''
    assert run('git commit -m "say \\"hi\\"; gh run watch"') == ''
    assert run("cat > notes.md <<'EOF'\nwatch -n 5 ls\nEOF") == ''


def test_quote_in_a_comment_does_not_hide_a_watch():
    assert denied(run("echo hi # it's here\ngh run watch 1\n# it's there"))


def test_escaped_quote_does_not_hide_a_watch():
    assert denied(run('echo \\"; gh run watch 1; echo \\"'))


def test_arithmetic_shift_is_not_a_heredoc():
    assert denied(run('x=$((1<<2))\ngh run watch 1\n2'))


def test_watch_inside_a_quote_that_spans_commands_runs():
    assert run("echo don't; gh run watch 1; echo 'x'") == ''


def test_long_commands_are_checked_in_well_under_a_second():
    slow_before = (
        'cat <<EOF\n' + 'line\n' * 10_000,
        'for x do ' + 'sleep 1 ' * 6_000,
        '\n' * 50_000,
        '  \n' * 15_000,
        ';a=' * 16_000,
        '&a=b' * 12_000,
        ';timeout a' * 5_000,
        '(gh pr checks ' * 3_500,
        '(gh -R a pr checks ' * 2_500,
        'then gh pr checks ' * 2_800,
        'for i in 1; do' + '\n' * 50_000,
    )

    started = time.monotonic()
    verdicts = [run(command) for command in slow_before]

    assert time.monotonic() - started < 1
    assert verdicts == [''] * len(slow_before)


def test_loop_words_in_quoted_text_run():
    assert run('git commit -m "while loop: do not sleep until done"') == ''
    assert run("cat > poll.sh <<'EOF'\nwhile true; do sleep 1; done\nEOF") == ''


def test_wait_inside_a_shell_string_is_sent_back():
    assert denied(run('bash -c "while true; do sleep 5; done"'))
    assert denied(run("sh -c 'gh run watch 1'"))
    assert denied(run("bash -lc 'gh run watch 1'"))


def test_watch_in_a_block_or_substitution_is_sent_back():
    assert denied(run('if true; then gh run watch 1; fi'))
    assert denied(run('for r in 1 2; do gh run watch $r; done'))
    assert denied(run('if gh run watch 1; then echo ok; fi'))
    assert denied(run('{ gh run watch 1; }'))
    assert denied(run('r=`gh run watch 1`'))
    assert denied(run('env CI=1 gh -R a/b run watch 1'))
    assert denied(run('gh pr checks 1 -w'))


def test_keyword_inside_an_argument_does_not_split_the_command():
    assert denied(run('gh pr checks do --watch'))
    assert denied(run('gh pr checks feature/do -w'))
    assert denied(run('gh pr checks --repo then-x/y --watch'))


def test_heredoc_ends_at_its_delimiter():
    assert denied(run('cat <<EOF\nnotes\nEOF\ngh run watch 1'))
    assert run('cat > notes.md <<EOF\nnotes\nwatch -n 1 ls\nEOF') == ''
    assert denied(run('cat <<<word\ngh run watch 1\nword'))


def test_quotes_follow_bash_rules():
    assert denied(run('echo a#b; gh run watch 1'))
    assert denied(run("echo 'a\\'; gh run watch 1"))


def test_poll_loop_in_the_background_runs():
    assert run(POLL_LOOP, background=True) == ''


def test_loop_without_sleep_runs():
    assert run('for f in *.py; do ruff check "$f"; done') == ''


def test_plain_command_mentioning_sleep_runs():
    assert run('grep -rn "sleep" src/') == ''


def test_switch_turns_the_check_off():
    assert run(POLL_LOOP, env={'KS_WAIT': '0'}) == ''


def test_foreground_pr_watch_is_sent_back():
    assert denied(run('ks pr-watch 12'))
    assert denied(run('uv run --quiet --project "$ROOT" ks pr-watch 12'))
    assert run('git commit -m "feat: add ks pr-watch"') == ''
    assert run('ks pr-watch 12', background=True) == ''


def test_long_foreground_sleep_is_sent_back():
    assert denied(run('sleep 330; tail -3 build.log'))
    assert denied(run('cd repo && sleep 30'))
    assert denied(run('sleep 2m'))
    assert denied(run('bash -c "sleep 60; cat out.log"'))


def test_short_sleep_runs():
    assert run('sleep 29; curl -sf localhost:3000') == ''
    assert run('sleep 29.5') == ''


def test_long_sleep_in_the_background_runs():
    assert run('sleep 330; tail -3 build.log', background=True) == ''


def test_quoted_or_written_long_sleep_runs():
    assert run('git commit -m "sleep 60; then retry"') == ''
    assert run("cat > poll.sh <<'EOF'\nsleep 60\nEOF") == ''


def test_subagent_may_sleep_for_its_own_task_but_not_loop():
    assert run('sleep 170; cat task.output', agent_id='a1') == ''
    assert denied(run(POLL_LOOP, agent_id='a1'))


def test_long_sleep_behind_a_redirect_or_prefix_is_sent_back():
    assert denied(run('sleep 330 > /dev/null; tail -3 b.log'))
    assert denied(run('sleep 330 2>&1 && tail -3 b.log'))
    assert denied(run('sleep 330 > "$log"; tail b.log'))
    assert denied(run('sleep 330 >"out.txt" 2>&1; tail b.log'))
    assert denied(run('if true; then sleep 330; fi'))
    assert denied(run('time sleep 60'))


def test_sleep_that_does_not_hold_the_shell_runs():
    assert run('sleep 60 & echo started') == ''
    assert run('sleep 60 > /dev/null 2>&1 &') == ''
    assert run('echo sleep 60') == ''


def test_loop_that_ends_within_thirty_seconds_runs():
    check = 'curl -sf localhost:3000 && break'
    assert run(f'for i in $(seq 1 20); do {check}; sleep 1; done') == ''
    assert run(f'for i in $(seq 9); do {check}; sleep 3; done; cat out.log') == ''
    assert run(f'for i in {{1..5}}; do {check}; sleep 5; done') == ''
    assert run(f'for i in 1 2 3 4 5; do\n  {check}\n  sleep 2\ndone') == ''
    assert run(f"bash -c 'for i in 1 2 3; do {check}; sleep 1; done'") == ''


def test_loop_that_can_pass_thirty_seconds_is_sent_back():
    check = 'curl -sf localhost:3000 && break'
    assert denied(run(f'for i in $(seq 1 30); do {check}; sleep 1; done'))
    assert denied(run(f'for i in {{1..10}}; do {check}; sleep 2; sleep 1; done'))
    assert denied(run(f'for i in 1 2 3; do {check}; sleep 1m; done'))


def test_loop_with_no_known_end_is_sent_back():
    assert denied(run('for f in $files; do sleep 1; done'))
    assert denied(run('for f in *.log; do sleep 1; done'))
    assert denied(run('for f in "$@"; do sleep 1; done'))
    assert denied(run('for i in 1 2; do sleep $wait; done'))
    assert denied(run('for f in a "$@"; do sleep 1; done'))
    assert denied(run('for i in x "$(seq 1 500)"; do sleep 1; done'))
    assert denied(run('for i in 1 2 3 4; do sleep 1"0"; done'))


def test_short_loops_that_add_up_are_sent_back():
    loop = 'for i in 1 2 3 4 5; do sleep 4; done'
    assert run(loop) == ''
    assert denied(run(f'{loop}; {loop}'))


def test_short_loop_does_not_hide_another_wait():
    short = 'for i in 1 2 3; do sleep 1; done'
    assert denied(run(f'{short}; until test -f done.txt; do sleep 1; done'))
    assert denied(run(f'{short}; gh run watch 1'))
    assert denied(run(f'while true; do {short}; done'))
    assert denied(run('for i in 1 2; do while true; do sleep 1; done; done'))
