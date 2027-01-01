import contextlib
import json
import os
import signal
import socket
import sys
import threading
import time
from dataclasses import asdict
from pathlib import Path

from ks.iphone import Outcome, parse_step
from ks.iphone_client import HELLO, Job, Slot, read_all
from ks.iphone_page import Visit, iphone_browser, prepare, use_page

IDLE_SECONDS = 7_200
FROZEN_SECONDS = 45


class Watchdog:
    def __init__(self, slot: Slot) -> None:
        self.slot = slot
        self.limit = float(os.environ.get('KS_IPHONE_FROZEN_SECONDS') or FROZEN_SECONDS)
        self.line: socket.socket | None = None
        self.doing: list[str] = []
        self.since = time.monotonic()
        threading.Thread(target=self.watch, daemon=True).start()

    def starting(self, step: str) -> None:
        self.doing.append(step)
        self.since = time.monotonic()

    def begin(self, line: socket.socket) -> None:
        self.doing, self.since, self.line = [], time.monotonic(), line

    def end(self) -> None:
        self.line = None

    def watch(self) -> None:
        while True:
            time.sleep(0.2)
            line = self.line
            if line and time.monotonic() - self.since > self.limit:
                step = self.doing[-1] if self.doing else 'opening the page'
                failure = f'"{step}": the page froze for {self.limit:.0f}s'
                done = max(0, len(self.doing) - 1)
                tell(line, Outcome(steps=done, failure=failure))
                leave(self.slot)
                os._exit(1)


def is_mine(slot: Slot) -> bool:
    try:
        return slot.pid_file.read_text() == str(os.getpid())
    except FileNotFoundError:
        return False


def leave(slot: Slot) -> None:
    if is_mine(slot):
        Path(slot.address).unlink(missing_ok=True)
        slot.pid_file.unlink(missing_ok=True)


def serve(slot: Slot) -> None:
    idle = float(os.environ.get('KS_IPHONE_IDLE_SECONDS') or IDLE_SECONDS)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    with iphone_browser() as (browser, device), socket.socket(socket.AF_UNIX) as door:
        ready = prepare(browser, device, home_screen=False)
        slot.pid_file.write_text(str(os.getpid()))
        door.bind(slot.address)
        door.listen()
        door.settimeout(idle)
        try:
            answer_until_idle(slot, door, ready, browser, device)
        except TimeoutError:
            return
        finally:
            leave(slot)


def answer_until_idle(
    slot: Slot, door: socket.socket, ready: Visit, browser, device: dict
) -> None:
    watchdog = Watchdog(slot)
    while is_mine(slot):
        line, _ = door.accept()
        with line:
            used = answer(line, ready, browser, device, watchdog)
        ready = prepare(browser, device, home_screen=bool(used.home))
        used.context.close()


def answer(
    line: socket.socket, ready: Visit, browser, device: dict, watchdog: Watchdog
) -> Visit:
    watchdog.begin(line)
    ready.page.evaluate('1')
    line.settimeout(FROZEN_SECONDS)
    with contextlib.suppress(ConnectionError):
        line.sendall(HELLO)
    request = read_all(line)
    if not request:
        watchdog.end()
        return ready
    asked = json.loads(request)
    job = Job(**asked | {'steps': tuple(asked['steps'])})
    visit = ready
    if bool(ready.home) != job.home_screen:
        ready.context.close()
        visit = prepare(browser, device, job.home_screen)
    steps = [parse_step(step) for step in job.steps]
    shot = Path(job.shot) if job.shot else None
    outcome = use_page(visit, job.url, steps, shot, watchdog.starting)
    watchdog.end()
    tell(line, outcome)
    return visit


def tell(line: socket.socket, outcome: Outcome) -> None:
    with contextlib.suppress(OSError):
        line.sendall(json.dumps(asdict(outcome)).encode())


if __name__ == '__main__':
    serve(Slot(Path(sys.argv[1]), int(sys.argv[2])))
