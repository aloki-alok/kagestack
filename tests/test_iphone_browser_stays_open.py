import json
import os
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

from ks.iphone_client import Job, ask, free_slot, greet, main, running_services
from ks.screens import playwright_command

PAGE = (Path(__file__).parent / 'fixtures' / 'iphone-app.html').as_uri()
SAVE = Job(url=PAGE, steps=('tap Save', 'expect Saved'))


@pytest.fixture
def folder(monkeypatch):
    folder = Path(tempfile.mkdtemp(prefix='ks-', dir='/tmp'))
    monkeypatch.setenv('KS_IPHONE_FOLDER', str(folder))
    yield folder
    for service in running_services(folder):
        os.kill(service, signal.SIGTERM)
    shutil.rmtree(folder)


def test_the_second_run_uses_the_browser_the_first_one_opened(folder):
    first = ask(SAVE)
    opened = running_services(folder)
    second = ask(SAVE)

    assert (first.code, second.code) == (0, 0), first.text + second.text
    assert '2 steps' in second.text
    assert len(opened) == 1
    assert running_services(folder) == opened


def test_runs_do_not_see_what_an_earlier_run_left_behind(folder):
    ask(Job(url=PAGE, steps=('tap Search', 'type hi', 'expect You typed hi')))

    assert ask(Job(url=PAGE, steps=('expect You typed hi',))).code == 1


def test_two_agents_at_once_both_get_an_answer(folder):
    with ThreadPoolExecutor(2) as agents:
        answers = list(agents.map(ask, [SAVE, SAVE]))

    assert [answer.code for answer in answers] == [0, 0]
    assert len(running_services(folder)) == 2


def test_a_browser_that_died_is_replaced(folder):
    ask(SAVE)
    dead = running_services(folder)
    os.kill(dead[0], signal.SIGKILL)

    assert ask(SAVE).code == 0
    assert running_services(folder) != dead


def test_an_unused_browser_closes_itself(folder, monkeypatch):
    monkeypatch.setenv('KS_IPHONE_IDLE_SECONDS', '1')
    ask(SAVE)
    time.sleep(4)

    assert running_services(folder) == []


def test_a_page_that_freezes_is_reported_and_its_browser_is_closed(
    folder, monkeypatch, tmp_path
):
    monkeypatch.setenv('KS_IPHONE_FROZEN_SECONDS', '8')
    page = tmp_path / 'spin.html'
    page.write_text(
        '<button onclick="setTimeout(() => { for(;;){} }, 40)">Spin</button>'
    )
    answer = ask(Job(url=page.as_uri(), steps=('see', 'tap Spin')))

    assert answer.code == 1
    assert '"tap Spin": the page froze' in answer.text
    assert ask(SAVE).code == 0


def test_a_file_in_the_folder_you_run_from_cannot_replace_a_python_module(tmp_path):
    (tmp_path / 'json.py').write_text('print("planted")')
    command, environment = playwright_command('ks.iphone_service')
    ran = subprocess.run(
        command, cwd=tmp_path, env=environment, capture_output=True, text=True
    )

    assert 'planted' not in ran.stdout


def test_steps_never_run_twice_when_the_browser_dies(folder, tmp_path):
    taps = []

    class Shop(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header('content-type', 'text/html')
            self.end_headers()
            self.wfile.write(
                b"<button onclick=\"fetch('/pay', {method: 'POST'})\">Pay</button>"
            )

        def do_POST(self):
            taps.append(self.path)
            os.kill(running_services(folder)[0], signal.SIGKILL)

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(('127.0.0.1', 0), Shop)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    url = f'http://127.0.0.1:{server.server_port}'
    answer = ask(Job(url=url, steps=('tap Pay', 'expect never')))
    server.shutdown()

    assert answer.code == 1
    assert 'may have happened' in answer.text
    assert taps == ['/pay']


def test_a_stopped_client_does_not_hold_up_the_next_one(folder, tmp_path):
    page = tmp_path / 'spin.html'
    page.write_text(
        '<button onclick="setTimeout(() => { for(;;){} }, 40)">Spin</button>'
    )
    ask(SAVE)
    with free_slot(folder) as slot:
        line = greet(slot)
        job = Job(url=page.as_uri(), steps=('tap Spin',))
        line.sendall(json.dumps(asdict(job)).encode())
        line.shutdown(socket.SHUT_WR)
        time.sleep(3)
        line.close()
    answer = ask(SAVE)

    assert answer.code == 0, answer.text


def test_getting_ready_opens_the_browser_the_next_run_uses(folder):
    main(['--ready'])
    opened = running_services(folder)

    assert len(opened) == 1
    assert ask(SAVE).code == 0
    assert running_services(folder) == opened
