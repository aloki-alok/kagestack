import json
import os
import subprocess
import sys
import time
from pathlib import Path

HOOK = Path(__file__).parent.parent / 'hooks/review.py'
KS = Path(sys.executable).parent / 'ks'
OLD = {
    'GIT_COMMITTER_DATE': '2020-01-01T00:00:00',
    'GIT_AUTHOR_DATE': '2020-01-01T00:00:00',
}


def git(repo, *args):
    return subprocess.run(
        ['git', '-C', repo, *args], check=True, capture_output=True, text=True
    ).stdout.strip()


def commit(repo, name, env=None):
    (repo / name).write_text(name)
    git(repo, 'add', name)
    subprocess.run(
        ['git', '-C', repo, '-c', 'user.name=t', '-c', 'user.email=t@t']
        + ['commit', '-qm', name],
        check=True,
        capture_output=True,
        env={**os.environ, **(env or {})},
    )
    return git(repo, 'rev-parse', 'HEAD')


def branch_with_work(tmp_path):
    repo = tmp_path / 'repo'
    git(tmp_path, 'init', '-q', '-b', 'main', str(repo))
    base = commit(repo, 'base', OLD)
    git(repo, 'update-ref', 'refs/remotes/origin/main', base)
    git(repo, 'checkout', '-qb', 'work')
    return repo, base, commit(repo, 'change')


def clean_env(tmp_path, env=None):
    kept = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(('KS_', 'CLAUDE', 'XDG_'))
    }
    return {**kept, 'XDG_CACHE_HOME': str(tmp_path / 'cache'), **(env or {})}


def stop(repo, tmp_path, message='Fixed the export.', root=None, env=None, **event):
    plugin = root or HOOK.parent.parent
    served = {'session_id': 's1', 'last_assistant_message': message, **event}
    return subprocess.run(
        ['python3', HOOK],
        input=json.dumps(served),
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
        env={**clean_env(tmp_path, env), 'CLAUDE_PLUGIN_ROOT': str(plugin)},
    ).stdout


def reviewed(repo, tmp_path, text='no findings'):
    report = tmp_path / 'review.txt'
    report.write_text(text)
    return subprocess.run(
        [KS, 'reviewed', '--commit', git(repo, 'rev-parse', 'HEAD'), report],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    )


def sent_back(output):
    served = json.loads(output)
    assert served['decision'] == 'block'
    return served['reason']


def test_unreviewed_commits_send_the_turn_back_with_the_range_and_brief(tmp_path):
    repo, base, head = branch_with_work(tmp_path)

    reason = sent_back(stop(repo, tmp_path))

    assert f'{base[:12]}..{head[:12]}' in reason
    assert str(HOOK.parent / 'review.md') in reason
    assert 'ks reviewed' in reason


def test_turn_is_sent_back_again_until_the_review_is_saved(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    sent_back(stop(repo, tmp_path))

    assert sent_back(stop(repo, tmp_path, stop_hook_active=True))


def test_saved_review_lets_the_turn_finish(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)

    assert stop(repo, tmp_path) == ''


def test_not_reviewed_always_finishes(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)

    assert stop(repo, tmp_path, 'Not reviewed: the reviewer timed out.') == ''


def test_runs_without_an_attended_session(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)

    assert sent_back(stop(repo, tmp_path, env={'CLAUDE_CODE_SESSION_ATTENDED': '0'}))


def test_switch_turns_it_off(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)

    assert stop(repo, tmp_path, env={'KS_REVIEW': '0'}) == ''


def test_a_fix_after_the_review_asks_only_for_the_fix(tmp_path):
    repo, _, first = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    fix = commit(repo, 'fix')

    assert f'{first[:12]}..{fix[:12]}' in sent_back(stop(repo, tmp_path))


def test_rewritten_branch_is_reviewed_from_the_base(tmp_path):
    repo, base, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    git(repo, 'reset', '-q', '--hard', base)
    rewritten = commit(repo, 'other')

    assert f'{base[:12]}..{rewritten[:12]}' in sent_back(stop(repo, tmp_path))


def test_merging_the_base_in_reviews_only_branch_work(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    git(repo, 'checkout', '-q', 'main')
    upstream = commit(repo, 'upstream')
    git(repo, 'update-ref', 'refs/remotes/origin/main', upstream)
    git(repo, 'checkout', '-q', 'work')
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'merge', '-q', 'main')
    head = commit(repo, 'after')

    assert f'{upstream[:12]}..{head[:12]}' in sent_back(stop(repo, tmp_path))


def test_commits_from_before_the_session_are_not_reviewed(tmp_path):
    repo = tmp_path / 'repo'
    git(tmp_path, 'init', '-q', '-b', 'main', str(repo))
    git(repo, 'update-ref', 'refs/remotes/origin/main', commit(repo, 'base', OLD))
    git(repo, 'checkout', '-qb', 'work')
    commit(repo, 'theirs', OLD)
    started = tmp_path / 'cache/kagestack/sessions/s1'
    started.parent.mkdir(parents=True)
    started.write_text(str(int(time.time())))

    assert stop(repo, tmp_path, 'The cause is the TTL.') == ''


def test_no_review_while_background_work_runs(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    running = [{'id': 't1', 'type': 'shell', 'status': 'running'}]

    assert stop(repo, tmp_path, background_tasks=running) == ''


def test_nothing_past_the_base_is_silent(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    git(repo, 'checkout', '-q', 'main')

    assert stop(repo, tmp_path) == ''


def test_outside_a_repo_is_silent(tmp_path):
    assert stop(tmp_path, tmp_path) == ''


def test_history_with_no_common_base_is_silent(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    git(repo, 'checkout', '-q', '--orphan', 'loose')
    commit(repo, 'loose')

    assert stop(repo, tmp_path) == ''


def test_plugin_path_with_quotes_stays_valid_json(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    odd = tmp_path / 'a "b" \\c'

    assert str(odd / 'hooks/review.md') in sent_back(stop(repo, tmp_path, root=odd))


def test_input_of_the_wrong_shape_finishes(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    for event in ('not json', '[]', 'null', '{"last_assistant_message": 5}'):
        result = subprocess.run(
            ['python3', HOOK],
            input=event,
            cwd=repo,
            capture_output=True,
            text=True,
            env=clean_env(tmp_path),
        )
        assert (result.returncode, result.stdout) == (0, '')


def test_ks_reviewed_refuses_an_empty_report(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    empty = tmp_path / 'empty.txt'
    empty.write_text('')

    result = subprocess.run(
        [KS, 'reviewed', '--commit', 'HEAD', empty],
        cwd=repo,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 2


def test_a_report_saved_after_a_fix_does_not_cover_the_fix(tmp_path):
    repo, _, first = branch_with_work(tmp_path)
    reason = sent_back(stop(repo, tmp_path))
    assert f'ks reviewed --commit {first[:12]}' in reason
    fix = commit(repo, 'fix')
    report = tmp_path / 'review.txt'
    report.write_text('one finding, fixed')
    subprocess.run(
        [KS, 'reviewed', '--commit', first[:12], report],
        cwd=repo,
        check=True,
        capture_output=True,
    )

    assert f'{first[:12]}..{fix[:12]}' in sent_back(stop(repo, tmp_path))


def test_with_no_recorded_session_start_every_branch_commit_counts(tmp_path):
    repo = tmp_path / 'repo'
    git(tmp_path, 'init', '-q', '-b', 'main', str(repo))
    git(repo, 'update-ref', 'refs/remotes/origin/main', commit(repo, 'base', OLD))
    git(repo, 'checkout', '-qb', 'work')
    commit(repo, 'theirs', OLD)

    assert sent_back(stop(repo, tmp_path, 'The cause is the TTL.'))


def test_ks_reviewed_requires_the_commit_the_reviewer_saw(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    report = tmp_path / 'review.txt'
    report.write_text('no findings')

    result = subprocess.run(
        [KS, 'reviewed', report], cwd=repo, capture_output=True, text=True
    )

    assert result.returncode == 2


def commit_file(repo, path, env=None):
    (repo / path).parent.mkdir(parents=True, exist_ok=True)
    return commit(repo, path, env)


def test_docs_only_commits_need_no_review(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    commit_file(repo, 'docs/guide.md')
    commit_file(repo, 'docs/api.rst')

    assert stop(repo, tmp_path) == ''


def test_a_code_change_asks_for_a_sonnet_reviewer(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    commit_file(repo, 'docs/guide.md')
    commit_file(repo, 'src/export.py')

    reason = sent_back(stop(repo, tmp_path))
    assert 'model sonnet' in reason
    assert 'interrogate' not in reason


def declare_risky(repo, *globs):
    (repo / '.kagestack').mkdir(exist_ok=True)
    (repo / '.kagestack/risky-paths').write_text('\n'.join(globs) + '\n')


def test_a_path_the_repo_declares_risky_asks_for_interrogate_on_opus(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    declare_risky(repo, 'app/billing/*', '*migrations/*')
    reviewed(repo, tmp_path)
    commit_file(repo, 'app/billing/charge.py')
    commit_file(repo, 'db/migrations/0042_add_column.py')

    reason = sent_back(stop(repo, tmp_path))
    assert 'model opus' in reason
    assert 'interrogate' in reason
    assert 'app/billing/charge.py, db/migrations/0042_add_column.py' in reason


def test_with_no_declared_risky_paths_every_code_change_gets_sonnet(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    commit_file(repo, 'app/billing/charge.py')

    assert 'model sonnet' in sent_back(stop(repo, tmp_path))


def test_renaming_a_risky_file_to_text_still_asks_for_interrogate(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    declare_risky(repo, 'src/billing.py')
    commit_file(repo, 'src/billing.py')
    reviewed(repo, tmp_path)
    git(repo, 'mv', 'src/billing.py', 'notes.md')
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'mv')

    assert 'interrogate' in sent_back(stop(repo, tmp_path))


def test_requirements_txt_is_code_not_text(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    commit_file(repo, 'requirements.txt')

    assert sent_back(stop(repo, tmp_path))


def test_a_commit_with_no_changed_paths_needs_no_review(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    git(
        repo,
        '-c',
        'user.name=t',
        '-c',
        'user.email=t@t',
        'commit',
        '-q',
        '--allow-empty',
        '-m',
        'empty',
    )

    assert stop(repo, tmp_path) == ''


def commit_risky_list(repo, *globs):
    declare_risky(repo, *globs)
    git(repo, 'add', '.kagestack/risky-paths')
    git(repo, '-c', 'user.name=t', '-c', 'user.email=t@t', 'commit', '-qm', 'list')


def test_shrinking_the_risky_list_in_the_same_commits_still_asks_for_opus(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    commit_risky_list(repo, 'app/billing/*')
    reviewed(repo, tmp_path)
    commit_risky_list(repo, 'nothing/*')
    commit_file(repo, 'app/billing/charge.py')

    reason = sent_back(stop(repo, tmp_path))
    assert 'app/billing/charge.py' in reason
    assert '.kagestack/risky-paths' in reason


def test_a_folder_with_a_trailing_slash_and_comment_lines_work(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    commit_risky_list(repo, '# money moves here', 'app/billing/')
    reviewed(repo, tmp_path)
    commit_file(repo, 'app/billing/charge.py')

    reason = sent_back(stop(repo, tmp_path))
    assert 'model opus' in reason
    assert '# money' not in reason


def test_a_commit_that_only_edits_the_risky_list_asks_for_interrogate(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    reviewed(repo, tmp_path)
    commit_risky_list(repo, 'nothing/*')

    assert 'interrogate' in sent_back(stop(repo, tmp_path))


def test_a_commented_out_glob_is_not_risky(tmp_path):
    repo, _, _ = branch_with_work(tmp_path)
    commit_risky_list(repo, '# app/billing/*')
    reviewed(repo, tmp_path)
    commit_file(repo, 'app/billing/charge.py')

    assert 'model sonnet' in sent_back(stop(repo, tmp_path))
