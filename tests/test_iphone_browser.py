from pathlib import Path

import pytest

from ks.iphone import parse_step
from ks.iphone_page import iphone_browser, prepare, use_page

FIXTURES = Path(__file__).parent / 'fixtures'


@pytest.fixture(scope='module')
def phone():
    with iphone_browser() as phone:
        yield phone


@pytest.fixture
def run(phone):
    def run(*steps, page='iphone-app.html', home_screen=False):
        url = (FIXTURES / page).as_uri()
        visit = prepare(*phone, home_screen)
        outcome = use_page(visit, url, [parse_step(s) for s in steps])
        visit.context.close()
        return outcome

    return run


def test_taps_types_and_reads_the_result(run):
    outcome = run(
        'tap Save', 'expect Saved', 'tap Search', 'type hi', 'expect You typed hi'
    )

    assert (outcome.failure, outcome.problems, outcome.steps) == (None, [], 5)


def test_a_missing_button_fails_and_lists_what_can_be_tapped(run):
    outcome = run('tap Pay')

    assert outcome.steps == 0
    assert 'tap Pay' in outcome.failure
    assert 'Save' in outcome.failure


def test_two_buttons_with_one_name_are_not_guessed(run):
    assert '2' in run('tap Delete').failure
    assert run('tap Delete #2', 'expect Second deleted').failure is None


def test_missing_text_fails(run):
    assert 'Saved' in run('expect Saved').failure


def test_typing_with_no_field_selected_fails(run):
    assert 'tap a field' in run('type hi').failure


def test_the_page_is_told_the_keyboard_opened(run):
    assert run('tap Search', 'expect Keyboard is open').failure is None


def test_a_button_behind_the_keyboard_cannot_be_tapped(run):
    assert run('tap Send').failure is None
    assert 'behind the keyboard' in run('tap Search', 'tap Send').failure


def test_a_field_with_small_text_is_reported_because_the_iphone_zooms_in(run):
    assert 'Small field' in ' '.join(run('tap Small field').problems)


def test_home_screen_mode_reaches_css_and_the_notch_space(run):
    installed = 'expect Running from the home screen'

    assert run(installed).failure is not None
    outcome = run(installed, home_screen=True)
    assert (outcome.failure, outcome.problems) == (None, [])


def test_a_button_under_the_notch_is_reported_only_from_the_home_screen(run):
    page = 'iphone-under-notch.html'

    assert run('see', page=page).problems == []
    assert 'Menu' in ' '.join(run('see', page=page, home_screen=True).problems)


def test_see_lists_names_not_markup(run):
    seen = run('see').seen

    assert 'Save' in seen
    assert len('\n'.join(seen)) < 200


@pytest.mark.parametrize('page', ['too-wide.html'])
def test_the_layout_and_console_checks_of_ks_screens_still_apply(run, page):
    problems = ' '.join(run('see', page=page).problems)

    assert 'scrolls sideways' in problems
    assert 'console error' in problems


def test_scroll_moves_the_panel_under_the_finger(run):
    page = 'iphone-panel.html'

    assert run('scroll 300', 'expect Scrolled to 300', page=page).failure is None


def test_scroll_fails_when_nothing_moves(run):
    assert 'nothing scrolls' in run('scroll 300', page='fits.html').failure


def test_a_page_that_does_not_ask_for_the_notch_space_is_kept_out_of_it(run):
    outcome = run('see', page='iphone-panel.html', home_screen=True)

    assert (outcome.failure, outcome.problems) == (None, [])
