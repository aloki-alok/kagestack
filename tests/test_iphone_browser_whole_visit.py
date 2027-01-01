import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from ks.iphone import parse_step
from ks.iphone_page import iphone_browser, prepare, use_page

HEAD = '<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1{}"><style>body{{margin:0}}input{{font-size:16px}}</style>'
PAGE = HEAD.format('')
COVER = HEAD.format(', viewport-fit=cover')
INSET_CSS = 'body{padding:env(safe-area-inset-top) 0 env(safe-area-inset-bottom)}'
TALL = '<div style="height:420px"></div>'
PAGES = {
    '/next': PAGE + '<p>Next page</p>',
    '/broken': (500, PAGE + '<p>Server error</p>'),
    '/wide': PAGE + '<p style="width:900px">Wide page</p>',
    '/throws': PAGE + '<p>Thrown</p><script>throw new Error("boom")</script>',
    '/to-broken': PAGE + '<a href="/broken">Go</a>',
    '/to-slow': PAGE + '<a href="/slow">Go</a>',
    '/slow': PAGE + '<p style="width:900px">Slow page</p>',
    '/new-tab': PAGE + '<a href="/wide" target="_blank">Go</a>',
    '/slow-new-tab': PAGE + '<a href="/slow" target="_blank">Go</a>',
    '/slow-window': PAGE + '<button onclick="window.open(\'/slow\')">Go</button>',
    '/small-then-leave': PAGE
    + '<form action="/next"><input name="q" placeholder="Q" style="font-size:12px"><button>Send</button></form>',
    '/confirm': PAGE + '<button onclick="confirm(\'Sure?\')">Delete</button>',
    '/not-saved': PAGE + '<p>Not saved. Unsaved changes</p>',
    '/no-viewport': '<!doctype html><button onclick="o.textContent=&quot;Done&quot;">Go</button><p id="o"></p>',
    '/fails-later': PAGE + '<p>Hi</p><script>fetch("/api-broken?slow")</script>',
    '/save-fails': PAGE
    + "<button onclick=\"fetch('/api-broken', {method: 'POST'})\">Go</button>",
    '/api-broken': (500, 'no'),
    '/wide-later': PAGE
    + '<div id="r"></div><script>fetch("/slow").then(() => { r.innerHTML = "<p style=width:900px>Wide</p>" })</script>',
    '/ready-later': PAGE
    + '<button id="b">Go</button><p id="o"></p><script>fetch("/slow").then(() => { b.onclick = () => { o.textContent = "Done" } })</script>',
    '/window': PAGE + '<button onclick="window.open(\'/small\')">Go</button>',
    '/small': PAGE + '<input placeholder="Q" style="font-size:12px">',
    '/blank-window': PAGE + '<button onclick="window.open(\'\')">Go</button>',
    '/reloads': PAGE + '<meta http-equiv="refresh" content="0">',
    '/hindi': PAGE + '<p>\u0928\u0939\u0940\u0902\u0938\u0947\u0935</p>',
    '/blur': PAGE
    + '<input placeholder="Q" onkeydown="if(event.key===\'Enter\')this.blur()"><p id="k"></p>'
    + '<script>visualViewport.addEventListener("resize",()=>{k.textContent=visualViewport.height<innerHeight?"Open":"Closed"})</script>',
    '/other-site': PAGE
    + '<button onclick="fetch(`http://localhost:${location.port}/api-broken?slow`, {mode: \'no-cors\'})">Go</button>',
    '/saves-slowly': PAGE
    + "<button onclick=\"fetch('/api-broken?very-slow', {method: 'POST'})\">Go</button>",
    '/never-answers': PAGE
    + '<button>Go</button><script>fetch("/api-broken?forever-slow")</script>',
    '/half-hidden': PAGE + '<p>Order <span style="display:none">not </span>placed</p>',
    '/chart': PAGE + '<svg><text y="20">Revenue</text></svg>',
    '/one-word-in-capitals': PAGE
    + '<p>Hello <span style="text-transform:uppercase">world</span></p>',
    '/capitals': PAGE + '<p style="text-transform:uppercase">Save</p>',
    '/covered': PAGE
    + '<button>Under</button><div style="position:fixed;inset:0"></div>',
    '/form': PAGE
    + f'<input placeholder="Name">{TALL}<button>Submit</button><div style="height:1500px"></div>',
    '/removed': PAGE
    + '<input placeholder="Q" onkeydown="if(event.key===\'Enter\')this.remove()"><p id="k"></p>'
    + '<script>visualViewport.addEventListener("resize",()=>{k.textContent=visualViewport.height<innerHeight?"Open":"Closed"})</script>',
    '/autofocus': PAGE
    + f'<input autofocus placeholder="Auto" style="font-size:12px">{TALL}<button>Go</button>',
    '/date': PAGE
    + '<input type="date" aria-label="When" oninput="o.textContent=value"><p id="o"></p>',
    '/select': PAGE
    + '<select aria-label="Size" onchange="o.textContent=\'Picked \'+value"><option>Small<option>Large</select><p id="o"></p>',
    '/list': COVER
    + f'<style>{INSET_CSS}a{{display:block;height:44px}}</style>'
    + ''.join(f'<a href="#{n}">Item {n}</a>' for n in range(60)),
    '/linked-css': COVER
    + '<link rel="stylesheet" href="/inset.css"><button>Menu</button>',
    '/inset.css': ('text/css', INSET_CSS),
    '/css-from-script': COVER + '<div id="r"></div><script src="/app.js"></script>',
    '/app.js': (
        'text/javascript',
        f"const s=document.createElement('style');s.textContent='{INSET_CSS}';document.head.append(s);r.innerHTML='<button>Menu</button>'",
    ),
    '/moved': (302, '/linked-css'),
    '/latin': ('text/html; charset=latin-1', '<p>caf\xe9</p>'),
}


class Site(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path.split('?')[0]
        for name, seconds in (('forever', 9), ('very', 3), ('slow', 1)):
            if name in self.path:
                time.sleep(seconds)
                break
        page = PAGES.get(path, (404, ''))
        first, body = page if isinstance(page, tuple) else (200, page)
        status = first if isinstance(first, int) else 200
        kind = first if isinstance(first, str) else 'text/html; charset=utf-8'
        payload = body.encode('latin-1' if 'latin-1' in kind else 'utf-8')
        self.send_response(status)
        self.send_header('content-type', kind)
        if status == 302:
            self.send_header('location', body)
            payload = b''
        self.send_header('content-length', str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    do_POST = do_GET

    def log_message(self, format, *args):
        pass


@pytest.fixture(scope='module')
def run():
    server = ThreadingHTTPServer(('127.0.0.1', 0), Site)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    site = f'http://127.0.0.1:{server.server_port}'
    with iphone_browser() as phone:

        def run(path, *steps, home_screen=False):
            visit = prepare(*phone, home_screen)
            outcome = use_page(visit, site + path, [parse_step(s) for s in steps])
            visit.context.close()
            return outcome

        yield run
    server.shutdown()


def all_of(outcome):
    return ' '.join([outcome.failure or '', *outcome.problems])


@pytest.mark.parametrize(
    ('path', 'steps', 'problem'),
    [
        ('/broken', [], '500 from'),
        ('/throws', [], 'boom'),
        ('/no-viewport', [], 'viewport'),
        ('/to-broken', ['tap Go'], '500 from'),
        ('/to-slow', ['tap Go'], 'scrolls sideways'),
        ('/new-tab', ['tap Go'], 'scrolls sideways'),
        ('/slow-new-tab', ['tap Go'], 'scrolls sideways'),
        ('/slow-window', ['tap Go'], 'scrolls sideways'),
        ('/small-then-leave', ['tap Q', 'type a', 'tap Send'], '12px'),
        ('/confirm', ['tap Delete'], 'Sure?'),
        ('/covered', ['tap Under'], 'covered by'),
        ('/not-saved', ['expect saved changes'], 'did not appear'),
        ('/hindi', ['expect \u0928\u0939\u0940\u0902'], 'did not appear'),
        ('/fails-later', [], '500 from'),
        ('/saves-slowly', ['tap Go'], '500 from'),
        ('/half-hidden', ['expect not placed'], 'did not appear'),
        ('/save-fails', ['tap Go'], '500 from'),
        ('/wide-later', [], 'scrolls sideways'),
        ('/window', ['tap Go', 'tap Q'], '12px'),
        ('/reloads', [], 'keeps loading again'),
        ('/autofocus', ['type a'], 'tap a field'),
    ],
)
def test_a_broken_visit_is_never_called_clean(run, path, steps, problem):
    assert problem in all_of(run(path, *steps))


@pytest.mark.parametrize(
    ('path', 'steps'),
    [
        ('/form', ['tap Name', 'type a', 'tap Submit']),
        ('/removed', ['tap Q', 'expect Open', 'press Enter', 'expect Closed']),
        ('/autofocus', ['tap Go']),
        ('/ready-later', ['tap Go', 'expect Done']),
        ('/window', ['tap Go']),
        ('/capitals', ['expect Save']),
        ('/chart', ['expect Revenue']),
        ('/one-word-in-capitals', ['expect Hello world']),
        ('/blank-window', ['tap Go']),
        ('/blur', ['tap Q', 'expect Open', 'press Enter', 'expect Closed']),
        ('/date', ['tap When', 'type 2027-01-02', 'expect 2027-01-02']),
        ('/select', ['tap Size', 'type Large', 'expect Picked Large']),
    ],
)
def test_a_page_that_works_is_clean(run, path, steps):
    assert all_of(run(path, *steps)) == ''


@pytest.mark.parametrize(
    ('path', 'steps'),
    [
        ('/list', ['scroll 300']),
        ('/linked-css', ['tap Menu']),
        ('/css-from-script', []),
        ('/moved', ['tap Menu']),
    ],
)
def test_a_page_that_respects_the_notch_is_clean_from_the_home_screen(run, path, steps):
    assert all_of(run(path, *steps, home_screen=True)) == ''


@pytest.mark.parametrize('path', ['/other-site', '/never-answers'])
def test_a_request_with_no_answer_yet_is_named(run, path):
    outcome = run(path, 'tap Go')

    assert 'api-broken' in ' '.join(outcome.waiting)
    assert outcome.seconds < 8


def test_a_page_zoomed_out_for_desktop_can_still_be_tapped(run):
    assert run('/no-viewport', 'tap Go', 'expect Done').failure is None


def test_text_that_is_not_utf8_survives_home_screen_mode(run):
    assert run('/latin', 'expect caf\xe9', home_screen=True).failure is None
