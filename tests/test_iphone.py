import pytest

from ks.iphone import Expect, Outcome, Press, Scroll, See, Tap, Type, parse_step, report


@pytest.mark.parametrize(
    ('text', 'step'),
    [
        ('tap Search', Tap('Search', None)),
        ('tap Delete #2', Tap('Delete', 2)),
        ('type blue shoes', Type('blue shoes')),
        ('press Enter', Press('Enter')),
        ('scroll 600', Scroll(600)),
        ('scroll -200', Scroll(-200)),
        ('expect 12 results', Expect('12 results')),
        ('see', See()),
    ],
)
def test_a_plain_step_is_understood(text, step):
    assert parse_step(text) == step


@pytest.mark.parametrize('text', ['', 'tap', 'swipe left', 'scroll far', 'type'])
def test_a_step_that_makes_no_sense_names_the_steps_that_do(text):
    with pytest.raises(ValueError, match='tap <name>'):
        parse_step(text)


def test_a_clean_run_is_one_line():
    assert report(Outcome(steps=3, seconds=2.04)) == '✓ 3 steps, 2.0s, no problems'


def test_a_failed_step_and_each_problem_get_one_line():
    outcome = Outcome(
        steps=1,
        seconds=1,
        failure='"tap Pay": not on the screen',
        problems=['scrolls sideways: 20px'],
    )

    assert report(outcome).splitlines() == [
        '✗ "tap Pay": not on the screen',
        '✗ scrolls sideways: 20px',
        '1 step done, 1.0s',
    ]


def test_a_flood_of_problems_stays_short():
    outcome = Outcome(
        steps=1, seconds=1, problems=[f'problem {n} ' + 'x' * 500 for n in range(40)]
    )

    text = report(outcome)

    assert len(text) < 2000
    assert '32 more' in text


def test_a_run_that_ends_before_a_request_does_says_so():
    text = report(Outcome(steps=1, seconds=2, waiting=['shop.test/pay']))

    assert 'no problems so far' in text
    assert 'shop.test/pay' in text
