import argparse
import contextlib
import fcntl
import json
import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from hashlib import sha256
from pathlib import Path
from typing import TextIO

from ks.iphone import Outcome, add_iphone_arguments, report, words
from ks.screens import playwright_command, target_url

BROWSERS = 4
START_SECONDS = 600
SAY_SO_AFTER_SECONDS = 5
HELLO_SECONDS = 5
LONGEST_ADDRESS = 100
HELLO = b'!'


@dataclass(frozen=True)
class Job:
    url: str
    steps: tuple[str, ...] = ()
    home_screen: bool = False
    shot: str | None = None


@dataclass(frozen=True)
class Answer:
    code: int
    text: str


@dataclass(frozen=True)
class Slot:
    folder: Path
    number: int

    @property
    def address(self) -> str:
        return str(self.folder / f'{code_version()}-{self.number}.sock')

    @property
    def pid_file(self) -> Path:
        return self.folder / f'{code_version()}-{self.number}.pid'


def code_version() -> str:
    here = Path(__file__).parent
    code = b''.join(
        (here / name).read_bytes()
        for name in (
            'iphone.py',
            'iphone.js',
            'iphone_client.py',
            'iphone_page.py',
            'iphone_service.py',
            'screens.py',
        )
    )
    return sha256(code).hexdigest()[:8]


def service_folder() -> Path:
    folder = Path(
        os.environ.get('KS_IPHONE_FOLDER') or Path.home() / '.cache' / 'ks-iphone'
    )
    if len(Slot(folder, 0).address) > LONGEST_ADDRESS:
        raise SystemExit(f'ks: the path {folder} is too long for a socket')
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    return folder


def is_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


def running_services(folder: Path) -> list[int]:
    pids = [int(file.read_text()) for file in sorted(folder.glob('*.pid'))]
    return [pid for pid in pids if is_alive(pid)]


@contextmanager
def free_slot(folder: Path) -> Iterator[Slot]:
    with contextlib.ExitStack() as locks:
        files = [
            locks.enter_context((folder / f'{number}.lock').open('w'))
            for number in range(BROWSERS)
        ]
        yield Slot(folder, lock_first_free(files))


def lock_first_free(files: list[TextIO]) -> int:
    for number, file in enumerate(files):
        with contextlib.suppress(BlockingIOError):
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return number
    fcntl.flock(files[0], fcntl.LOCK_EX)
    return 0


def greet(slot: Slot) -> socket.socket | None:
    line = socket.socket(socket.AF_UNIX)
    line.settimeout(HELLO_SECONDS)
    try:
        line.connect(slot.address)
        answered = line.recv(1) == HELLO
    except OSError:
        answered = False
    if answered:
        return line
    line.close()
    return None


def start_service(slot: Slot) -> socket.socket:
    Path(slot.address).unlink(missing_ok=True)
    command, environment = playwright_command('ks.iphone_service')
    log_file = slot.folder / f'{slot.number}.log'
    with log_file.open('w') as log:
        service = subprocess.Popen(
            [*command, str(slot.folder), str(slot.number)],
            env=environment,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            cwd=slot.folder,
            start_new_session=True,
        )
    started, told = time.monotonic(), False
    while time.monotonic() - started < START_SECONDS:
        if Path(slot.address).exists() and (line := greet(slot)):
            return line
        if service.poll() is not None:
            reason = log_file.read_text().strip()
            raise SystemExit(f'ks: the iPhone browser did not start. {reason[-400:]}')
        if not told and time.monotonic() - started > SAY_SO_AFTER_SECONDS:
            told = True
            print(
                'ks: starting the iPhone browser. the first run downloads it once',
                file=sys.stderr,
            )
        time.sleep(0.02)
    service.kill()
    raise SystemExit('ks: the iPhone browser took over 10 minutes to start')


def ask(job: Job) -> Answer:
    started = time.monotonic()
    with free_slot(service_folder()) as slot:
        outcome = send_once(greet(slot) or start_service(slot), job)
    outcome.seconds = time.monotonic() - started
    return Answer(1 if outcome.failure or outcome.problems else 0, report(outcome))


def send_once(line: socket.socket, job: Job) -> Outcome:
    with line:
        line.settimeout(None)
        try:
            line.sendall(json.dumps(asdict(job)).encode())
            line.shutdown(socket.SHUT_WR)
            reply = read_all(line)
        except ConnectionError:
            reply = b''
    if not reply:
        return Outcome(
            failure='the iPhone browser closed during this run. some steps may have happened'
        )
    return Outcome(**json.loads(reply))


def read_all(line: socket.socket) -> bytes:
    parts = []
    while part := line.recv(65536):
        parts.append(part)
    return b''.join(parts)


def get_ready() -> int:
    with free_slot(service_folder()) as slot:
        (greet(slot) or start_service(slot)).close()
    return 0


def iphone(args: argparse.Namespace) -> int:
    answer = ask(
        Job(
            url=target_url(args.page, Path.cwd()),
            steps=tuple(words(step) for step in args.steps),
            home_screen=args.home_screen,
            shot=str(args.shot) if args.shot else None,
        )
    )
    print(answer.text)
    return answer.code


def main(arguments: list[str]) -> int:
    if arguments == ['--ready']:
        return get_ready()
    parser = argparse.ArgumentParser(prog='ks iphone')
    add_iphone_arguments(parser)
    return iphone(parser.parse_args(arguments))
