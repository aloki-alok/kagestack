import argparse
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import assert_never

IPHONE_SUMMARY = (
    'use a page as an iPhone would, with no window, and print only what broke'
)
STEPS = 'tap <name>, tap <name> #2, type <text>, press <key>, scroll <pixels>, expect <text>, see'
SHOWN_PROBLEMS = 8
LINE_LENGTH = 180


@dataclass(frozen=True)
class Tap:
    name: str
    nth: int | None


@dataclass(frozen=True)
class Type:
    text: str


@dataclass(frozen=True)
class Press:
    key: str


@dataclass(frozen=True)
class Scroll:
    pixels: int


@dataclass(frozen=True)
class Expect:
    text: str


@dataclass(frozen=True)
class See:
    pass


Step = Tap | Type | Press | Scroll | Expect | See


@dataclass
class Outcome:
    steps: int = 0
    seconds: float = 0
    failure: str | None = None
    problems: list[str] = field(default_factory=list)
    seen: list[str] = field(default_factory=list)
    waiting: list[str] = field(default_factory=list)


def parse_step(text: str) -> Step:
    verb, _, rest = text.strip().partition(' ')
    rest = rest.strip()
    if verb == 'see' and not rest:
        return See()
    if rest:
        match verb:
            case 'tap':
                numbered = re.fullmatch(r'(.+?)\s+#(\d+)', rest)
                return (
                    Tap(numbered[1], int(numbered[2])) if numbered else Tap(rest, None)
                )
            case 'type':
                return Type(rest)
            case 'press':
                return Press(rest)
            case 'expect':
                return Expect(rest)
            case 'scroll' if re.fullmatch(r'-?\d+', rest):
                return Scroll(int(rest))
    raise ValueError(f'"{text}" is not a step. the steps are: {STEPS}')


def step_argument(text: str) -> Step:
    try:
        return parse_step(text)
    except ValueError as error:
        raise argparse.ArgumentTypeError(str(error)) from error


def report(outcome: Outcome) -> str:
    done = f'{outcome.steps} step{"" if outcome.steps == 1 else "s"}'
    bad = [outcome.failure] if outcome.failure else []
    bad += outcome.problems[:SHOWN_PROBLEMS]
    hidden = len(outcome.problems) - SHOWN_PROBLEMS
    lines = [
        *([' | '.join(outcome.seen)] if outcome.seen else []),
        *(f'✗ {" ".join(line.split())}'[:LINE_LENGTH] for line in bad),
    ]
    if hidden > 0:
        lines.append(f'✗ {hidden} more')
    if bad:
        return '\n'.join([*lines, f'{done} done, {outcome.seconds:.1f}s'])
    clean = f'✓ {done}, {outcome.seconds:.1f}s, no problems'
    if outcome.waiting:
        clean += f' so far. no answer yet from {", ".join(outcome.waiting[:2])}'
    return '\n'.join([*lines, clean[:LINE_LENGTH]])


def picture_file(text: str) -> Path:
    file = Path(text).resolve()
    if file.suffix.lower() not in {'.png', '.jpg', '.jpeg'}:
        raise argparse.ArgumentTypeError('the picture must end in .png or .jpg')
    if not file.parent.is_dir():
        raise argparse.ArgumentTypeError(f'there is no folder {file.parent}')
    if not os.access(file.parent, os.W_OK):
        raise argparse.ArgumentTypeError(f'you cannot save in {file.parent}')
    return file


def words(step: Step) -> str:
    match step:
        case Tap(name, nth):
            return f'tap {name}' + (f' #{nth}' if nth else '')
        case Type(text):
            return f'type {text}'
        case Press(key):
            return f'press {key}'
        case Scroll(pixels):
            return f'scroll {pixels}'
        case Expect(text):
            return f'expect {text}'
        case See():
            return 'see'
        case _:
            assert_never(step)


def add_iphone_arguments(parser: argparse.ArgumentParser) -> None:
    parser.epilog = 'ks iphone --ready opens the browser ahead of time'
    parser.add_argument(
        'page', help='a URL, a host such as localhost:3000, or an HTML file'
    )
    parser.add_argument(
        'steps', nargs='*', type=step_argument, metavar='step', help=STEPS
    )
    parser.add_argument(
        '--home-screen',
        action='store_true',
        help='open it as an app added to the home screen: full screen, with the notch',
    )
    parser.add_argument(
        '--shot',
        type=picture_file,
        metavar='FILE',
        help='save one small picture at the end',
    )
