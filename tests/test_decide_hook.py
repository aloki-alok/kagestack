import json
import os
import subprocess
from pathlib import Path

HOOK = Path(__file__).parent.parent / 'hooks/decide.py'


def stop(message, active=False, env=None):
    clean = {k: v for k, v in os.environ.items() if not k.startswith('KS_')}
    event = {
        'hook_event_name': 'Stop',
        'stop_hook_active': active,
        'last_assistant_message': message,
    }
    return subprocess.run(
        ['python3', HOOK],
        input=json.dumps(event),
        capture_output=True,
        text=True,
        check=True,
        env={**clean, **(env or {})},
    ).stdout


def sent_back(output):
    served = json.loads(output)
    assert served['decision'] == 'block'
    return served['reason']


def test_reply_that_ends_by_asking_is_sent_back_to_decide():
    reply = 'Both fixes are small.\n\nWant me to build both on a feature branch?'

    assert 'Decided' in sent_back(stop(reply))


def test_send_back_names_the_one_way_doors_from_principles():
    principles = (HOOK.parent.parent / 'src/ks/principles.md').read_text()
    one_way = next(
        line[2:] for line in principles.splitlines() if line.startswith('- **One-way')
    )

    assert one_way in sent_back(stop('Tests pass.\n\nWant me to merge it?'))


def test_ask_before_a_prod_deploy_reaches_the_user():
    reply = (
        'Merged into main.\n\n`main` is the same code prod runs right now, so '
        'deploying ships only this change. Say go and I will merge it and deploy.'
    )

    assert stop(reply) == ''


def test_ask_before_a_stripe_write_reaches_the_user():
    reply = (
        'The trial is canceled.\n\nThe $40 invoice is still open in Stripe. '
        "Say yes and I'll void it."
    )

    assert stop(reply) == ''


def test_ask_before_a_migration_reaches_the_user():
    assert stop('Tests pass.\n\nRun the `-u` migration on prod now?') == ''


def test_ask_before_a_refund_reaches_the_user():
    assert stop('The overcharge is $12.\n\nShall I refund the customer?') == ''


def test_ask_to_merge_into_staging_is_still_sent_back():
    reply = 'The staging PR still needs merging.\n\nSay go and I will merge it.'

    assert sent_back(stop(reply))


def test_ask_to_deploy_to_staging_is_still_sent_back():
    assert sent_back(stop('Tests pass.\n\nMerge to staging and deploy it there?'))


def test_ask_about_a_local_branch_is_still_sent_back():
    reply = 'Done.\n\nWant me to `git push -u origin x` and delete the local branch?'

    assert sent_back(stop(reply))


def test_offer_without_a_question_mark_is_sent_back():
    assert sent_back(stop('The PR is green.\n\nSay yes and I will merge it.'))


def test_trailing_blank_lines_and_markdown_do_not_hide_the_ask():
    assert sent_back(stop('Done with step 1.\n\n**Merge it now?**\n\n'))


def test_reply_that_ends_with_a_statement_finishes():
    assert stop('Fixed, 1,213 stuck calls now dial. The cause was the reaper.') == ''


def test_closing_line_that_asks_nothing_finishes():
    assert stop('Shipped.\n\nLet me know if anything breaks.') == ''


def test_quoted_question_finishes():
    assert stop('Done.\n\nThe dialog now reads "Do you want to retry?"') == ''


def test_question_answered_in_the_same_paragraph_finishes():
    assert stop('Should I use uv or pip? Use uv, it is faster.') == ''


def test_question_earlier_in_the_reply_does_not_count():
    reply = 'Should I rotate the token? It had expired.\n\nRotated it, the job passes.'

    assert stop(reply) == ''


def test_approvals_and_missing_information_reach_the_user():
    for question in (
        'Are you happy with this banner, so I can push it and open its PR?',
        'Can I pull main and restart Grafana on the server?',
        'Should I merge this into `main`?',
        'Do you want me to grant access to the contractor?',
        'Which account should I use?',
        'Can you send a screenshot?',
        'Should I charge the customer again?',
    ):
        assert stop(question) == '', question


def test_routine_work_still_gets_done():
    for question in ('Should I run the tests?', 'Can I check the logs?', 'Open a PR?'):
        assert sent_back(stop(question))


def test_commas_and_prerequisites_do_not_change_the_target():
    assert stop('Should I deploy to docs.example.com after staging passes?') == ''
    assert stop('Should I deploy to production, check the logs?') == ''
    assert sent_back(stop('Should I run tests, lint, and build?'))


def test_ui_approval_and_billing_policy_reach_the_user():
    assert stop('Would you like me to push the checkout UI to staging?') == ''
    assert stop("Should I count cancellations toward the customer's limit?") == ''


def test_routine_offers_after_context_stay_with_claude():
    for question in (
        'Tests pass, should I push?',
        'Should I also fix the sibling?',
        'Could you check the CI logs and tell me which job failed?',
        'Want me to apply this patch to the local test database?',
    ):
        assert sent_back(stop(question))


def test_offers_that_bundle_a_sensitive_action_need_approval():
    for question in (
        'Should I deploy the docs to docs.example.com?',
        'Can I build the fix and release the numbers?',
        'Should I merge the staging PR with admin rights?',
        'Want me to build the new transfer charge?',
    ):
        assert stop(question) == '', question


def test_short_permission_requests_for_routine_actions():
    assert sent_back(stop('Okay to push to staging?'))
    assert sent_back(stop('Can you paste the output of git status from this checkout?'))


def test_local_checks_are_the_agents_job():
    for question in (
        'Could you count the rows in out.csv?',
        'Can you run `pytest tests/test_import.py` and paste the result?',
        'Can I restart the local dev server?',
        'Should I read the production logs?',
        'Can I review the refund permissions diff?',
    ):
        assert sent_back(stop(question))


def test_questions_about_the_users_device_reach_them():
    assert stop('Can you check the preview on your phone?') == ''
    assert stop('Can you run this on your laptop?') == ''


def test_second_stop_in_a_row_finishes_so_a_real_ask_reaches_the_user():
    assert stop('Deploy to prod now?', active=True) == ''


def test_switch_turns_it_off():
    assert stop('Want me to merge it?', env={'KS_DECIDE': '0'}) == ''


def test_input_it_cannot_read_finishes():
    result = subprocess.run(
        ['python3', HOOK], input='not json', capture_output=True, text=True
    )

    assert (result.returncode, result.stdout) == (0, '')


def test_send_back_reads_the_one_way_door_at_runtime(tmp_path):
    (tmp_path / 'hooks').mkdir()
    (tmp_path / 'src/ks').mkdir(parents=True)
    (tmp_path / 'hooks/decide.py').write_text(HOOK.read_text())
    (tmp_path / 'src/ks/principles.md').write_text('- **One-way door: test.** X.\n')
    event = json.dumps({'last_assistant_message': 'Want me to merge it?'})

    served = subprocess.run(
        ['python3', tmp_path / 'hooks/decide.py'],
        input=event,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert '**One-way door: test.** X.' in sent_back(served)


def test_missing_principles_still_sends_back(tmp_path):
    (tmp_path / 'hooks').mkdir()
    (tmp_path / 'hooks/decide.py').write_text(HOOK.read_text())
    event = json.dumps({'last_assistant_message': 'Want me to merge it?'})

    served = subprocess.run(
        ['python3', tmp_path / 'hooks/decide.py'],
        input=event,
        capture_output=True,
        text=True,
        check=True,
    ).stdout

    assert sent_back(served)
