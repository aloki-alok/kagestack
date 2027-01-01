import json
import re
import time
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from mimetypes import guess_type
from pathlib import Path
from typing import assert_never
from urllib.parse import urljoin, urlsplit
from urllib.request import url2pathname

from ks.iphone import Expect, Outcome, Press, Scroll, See, Step, Tap, Type, words
from ks.screens import LOAD_MS, READ_LAYOUT, install_missing

ACT_LIKE_IOS = (Path(__file__).parent / 'iphone.js').read_text()
STEP_MS = 4_000
STILL_MS = 60
POLL_MS = 25
LOADED_DATA_LIMIT_MS = 2_000
LAST_DATA_LIMIT_MS = 5_000
OTHER_SITE_LIMIT_MS = 300
RELOADS = 5
NEW_TAB_MS = 5_000
DATA = {'document', 'fetch', 'xhr'}
STILL_LIMIT_MS = 400
SHOWN_NAMES = 20


@dataclass(frozen=True)
class Phone:
    width: int
    height: int
    height_with_keyboard: int
    top_inset: int
    bottom_inset: int


IN_SAFARI = Phone(393, 659, 400, 0, 0)
FROM_HOME_SCREEN = Phone(393, 852, 516, 59, 34)
BELOW_NOTCH = Phone(393, 759, 457, 0, 0)


class StepFailed(Exception):
    pass


INSET = re.compile(r'env\(\s*safe-area-inset-(top|bottom|left|right)\s*(?:,[^()]*)?\)')
STANDALONE = re.compile(r'\(\s*display-mode\s*:\s*standalone\s*\)')
COVERS_NOTCH = re.compile(r'<meta[^>]*viewport-fit\s*=\s*cover', re.IGNORECASE)
INTEGRITY = re.compile(r'\sintegrity\s*=\s*("[^"]*"|\'[^\']*\')', re.IGNORECASE)
REWRITTEN = {'document', 'stylesheet', 'script'}
BODY_HEADERS = {'content-encoding', 'content-length', 'transfer-encoding'}


class HomeScreen:
    def __init__(self) -> None:
        self.phone = FROM_HOME_SCREEN

    def rewrite(self, route) -> None:
        from playwright.sync_api import Error as PlaywrightError

        request = route.request
        if request.resource_type not in REWRITTEN:
            route.continue_()
        elif request.url.startswith('file:'):
            self.rewrite_file(route)
        else:
            try:
                self.rewrite_response(route)
            except PlaywrightError:
                route.abort()

    def rewrite_file(self, route) -> None:
        file = Path(url2pathname(urlsplit(route.request.url).path))
        if not file.is_file():
            route.continue_()
            return
        body = self.styled(route.request, file.read_bytes())
        route.fulfill(body=body, content_type=guess_type(file.name)[0] or 'text/html')

    def rewrite_response(self, route) -> None:
        request = route.request
        opens_page = request.is_navigation_request()
        response = route.fetch(max_redirects=0 if opens_page else 20)
        moved_to = response.headers.get('location')
        if opens_page and moved_to and 300 <= response.status < 400:
            address = json.dumps(urljoin(request.url, moved_to)).replace('<', '\\u003c')
            route.fulfill(
                body=f'<script>location.replace({address})</script>',
                content_type='text/html',
            )
            return
        headers = {
            name: value
            for name, value in response.headers.items()
            if name not in BODY_HEADERS
        }
        body = self.styled(request, response.body())
        route.fulfill(status=response.status, headers=headers, body=body)

    def styled(self, request, body: bytes) -> bytes:
        text = body.decode('latin-1')
        if request.is_navigation_request():
            text = INTEGRITY.sub('', text)
            if not request.frame.parent_frame:
                covers = COVERS_NOTCH.search(text)
                self.phone = FROM_HOME_SCREEN if covers else BELOW_NOTCH
        insets = {'top': self.phone.top_inset, 'bottom': self.phone.bottom_inset}
        text = INSET.sub(lambda found: f'{insets.get(found[1], 0)}px', text)
        return STANDALONE.sub('(min-width: 0px)', text).encode('latin-1')


def console_line(message) -> str:
    source = message.location.get('url', '').split('?')[0]
    status = re.search(r'^Failed to load resource.*status of (\d+)', message.text)
    if status and source:
        return f'{status[1]} from {source}'
    return f'console error: {message.text}'


def site_of(url: str) -> str:
    host = urlsplit(url).hostname or ''
    return host if re.fullmatch(r'[\d.:]+', host) else '.'.join(host.split('.')[-2:])


class Visit:
    def __init__(self, context, home: HomeScreen | None) -> None:
        self.context = context
        self.home = home
        self.tabs: list = []
        self.opening = None
        self.loading: set = set()
        self.endless: set = set()
        self.just_loaded = False
        self.found: dict[str, None] = {}
        self.new_tab_by = 0.0
        context.expose_function('__iphoneProblem', self.note)
        context.expose_function('__iphoneNewTab', self.expect_tab)
        context.on('page', self.follow)
        context.new_page()

    @property
    def page(self):
        return self.tabs[-1]

    @property
    def phone(self) -> Phone:
        return self.home.phone if self.home else IN_SAFARI

    def note(self, problem: str) -> None:
        self.found[problem] = None

    def expect_tab(self) -> None:
        self.new_tab_by = time.monotonic() + NEW_TAB_MS / 1000

    def follow(self, page) -> None:
        self.new_tab_by = 0.0
        self.just_loaded = True
        self.tabs.append(page)
        page.on('close', lambda _: len(self.tabs) > 1 and self.tabs.remove(page))
        page.on('console', lambda m: m.type == 'error' and self.note(console_line(m)))
        page.on('pageerror', lambda error: self.note(f'uncaught error: {error}'))
        page.on('dialog', self.answer_dialog)
        page.on('request', self.started)
        page.on('response', self.answered)
        page.on('requestfailed', self.ended)
        page.on('download', lambda _: self.ended(self.opening))
        page.on('requestfinished', self.answered_in_full)
        page.on('requestfailed', self.answered_in_full)
        page.on('load', lambda _: self.loaded())

    def answer_dialog(self, dialog) -> None:
        if dialog.type == 'beforeunload':
            dialog.accept()
            return
        self.note(f'a {dialog.type} box opened and was cancelled: "{dialog.message}"')
        dialog.dismiss()

    def loaded(self) -> None:
        self.opening = None
        self.just_loaded = True

    def started(self, request) -> None:
        if request.resource_type in DATA:
            self.loading.add(request)
        if request.is_navigation_request() and not request.frame.parent_frame:
            self.opening = request

    def answered(self, response) -> None:
        request = response.request
        if not request.is_navigation_request() or request.frame.parent_frame:
            return
        if response.status >= 400:
            self.note(f'{response.status} from {response.url.split("?")[0]}')
        if response.status == 204:
            self.ended(request)

    def answered_in_full(self, request) -> None:
        self.loading.discard(request)
        self.endless.discard(request)

    def ended(self, request) -> None:
        if request is self.opening:
            self.opening = None

    def open(self, url: str) -> None:
        self.page.goto(url, wait_until='load', timeout=LOAD_MS)
        self.settle()

    def read(self, expression: str, argument: object = None):
        from playwright.sync_api import Error as PlaywrightError

        for _ in range(RELOADS):
            page = self.page
            try:
                return page.evaluate(expression, argument)
            except PlaywrightError as error:
                if 'context was destroyed' not in str(error) and not page.is_closed():
                    raise
                self.wait_for_page()
        raise StepFailed('the page keeps loading again')

    def own_requests(self) -> set:
        site = site_of(self.page.url)
        return {request for request in self.loading if site_of(request.url) == site}

    def wait_for_data(self, limit: int) -> None:
        started = time.monotonic()
        while (waited := (time.monotonic() - started) * 1000) < limit:
            others_done = not self.loading or waited > OTHER_SITE_LIMIT_MS
            if others_done and not self.own_requests():
                return
            self.page.wait_for_timeout(POLL_MS)

    def unanswered(self) -> list[str]:
        addresses = (urlsplit(request.url) for request in self.loading | self.endless)
        return sorted({f'{address.netloc}{address.path}' for address in addresses})

    def wait_for_page(self) -> None:
        while time.monotonic() < self.new_tab_by:
            self.page.wait_for_timeout(POLL_MS)
        self.new_tab_by = 0.0
        give_up = time.monotonic() + LOAD_MS / 1000
        while self.opening:
            if time.monotonic() > give_up:
                raise StepFailed(f'the next page did not load in {LOAD_MS // 1000}s')
            self.page.wait_for_timeout(20)
        self.page.wait_for_load_state('load', timeout=LOAD_MS)

    def settle(self) -> None:
        while True:
            self.wait_for_page()
            if self.just_loaded:
                self.just_loaded = False
                self.wait_for_data(LOADED_DATA_LIMIT_MS)
                self.endless |= self.own_requests()
                self.loading -= self.endless
            self.fit_phone()
            self.read('ms => __iphone.still(ms)', [STILL_MS, STILL_LIMIT_MS])
            if not self.opening and not self.new_tab_by:
                break
        self.look()

    def finish(self) -> None:
        self.wait_for_data(LAST_DATA_LIMIT_MS)
        self.settle()

    def fit_phone(self) -> None:
        if not self.home:
            return
        size = {'width': self.phone.width, 'height': self.phone.height}
        if self.page.viewport_size != size:
            self.page.set_viewport_size(size)
        self.read('phone => __iphone.use(phone)', vars(self.phone))

    def check(self) -> None:
        if self.opening or self.new_tab_by:
            self.settle()
        else:
            self.look()

    def look(self) -> None:
        if self.page.url == 'about:blank':
            return
        layout = self.read(READ_LAYOUT)
        if not layout['viewportMeta']:
            self.note(
                'no <meta name="viewport"> tag, so the iPhone shows the desktop layout zoomed out'
            )
        if layout['wideBy'] > 0:
            wide = ', '.join(layout['wideElements'][:2])
            self.note(f'scrolls sideways: {layout["wideBy"]}px, from {wide}')
        if self.phone.top_inset:
            for name in self.read('__iphone.underNotch()'):
                self.note(f'"{name}" is under the notch or the home bar')

    def names(self) -> list[str]:
        names = self.read('__iphone.names()')
        hidden = len(names) - SHOWN_NAMES
        return names[:SHOWN_NAMES] + ([f'{hidden} more'] if hidden > 0 else [])


def visible(locator) -> list:
    shown = locator.evaluate_all('found => __iphone.visible(found)')
    return [locator.nth(at) for at in shown]


def matches_now(page, name: str) -> list:
    roles = (
        'button',
        'link',
        'tab',
        'menuitem',
        'option',
        'switch',
        'checkbox',
        'radio',
        'textbox',
        'searchbox',
        'combobox',
    )
    for exact in (True, False):
        anything = page.get_by_placeholder(name, exact=exact).or_(
            page.get_by_label(name, exact=exact)
        )
        for role in roles:
            anything = anything.or_(page.get_by_role(role, name=name, exact=exact))
        matches = visible(anything) or visible(page.get_by_text(name, exact=exact))
        if matches:
            return matches
    return []


def find(visit: Visit, step: Tap):
    name, give_up = step.name, time.monotonic() + STEP_MS / 1000
    while not (matches := matches_now(visit.page, name)):
        if time.monotonic() > give_up:
            names = ', '.join(visit.names())
            raise StepFailed(f'not on the screen. you can tap: {names or "nothing"}')
        visit.page.wait_for_timeout(POLL_MS)
    if step.nth is None and len(matches) > 1:
        raise StepFailed(
            f'{len(matches)} things have this name. use tap {name} #1 to #{len(matches)}'
        )
    if (step.nth or 1) > len(matches):
        raise StepFailed(f'only {len(matches)} on the screen')
    return matches[(step.nth or 1) - 1]


def tap(visit: Visit, step: Tap) -> None:
    from playwright.sync_api import Error as PlaywrightError

    target = find(visit, step)
    if visit.read('__iphone.input()') == 'keyboard':
        target.scroll_into_view_if_needed(timeout=STEP_MS)
        if target.evaluate('el => __iphone.behindKeyboard(el)'):
            raise StepFailed('it is behind the keyboard')
    taps_land_where_aimed = visit.read('visualViewport.scale') == 1
    try:
        (target.tap if taps_land_where_aimed else target.click)(timeout=STEP_MS)
    except PlaywrightError as error:
        cover = re.search(r'(<[^>]+>).*intercepts pointer events', str(error))
        raise StepFailed(
            f'covered by {cover[1]}'
            if cover
            else f'the page did not take the tap in {STEP_MS // 1000}s'
        ) from error


def type_text(visit: Visit, text: str) -> None:
    match visit.read('__iphone.input()'):
        case 'keyboard':
            visit.page.keyboard.type(text)
        case 'picker':
            field = visit.page.locator(':focus')
            if field.evaluate('el => el instanceof HTMLSelectElement'):
                field.select_option(label=text, timeout=STEP_MS)
            else:
                field.fill(text, timeout=STEP_MS)
        case _:
            raise StepFailed('the keyboard is not open. tap a field first')


def expect(visit: Visit, text: str) -> None:
    give_up = time.monotonic() + STEP_MS / 1000
    said = '(found, text) => __iphone.say(found, text)'
    while not visit.page.get_by_text(text).evaluate_all(said, text):
        if time.monotonic() > give_up:
            raise StepFailed(f'"{text}" did not appear')
        visit.page.wait_for_timeout(POLL_MS)


def do(visit: Visit, step: Step, outcome: Outcome) -> None:
    match step:
        case Tap():
            tap(visit, step)
        case Type(text):
            type_text(visit, text)
        case Press(key):
            visit.page.keyboard.press(key)
        case Scroll(pixels):
            if not visit.read('by => __iphone.scroll(by)', pixels):
                raise StepFailed('nothing scrolls there')
            visit.check()
            return
        case Expect(text):
            expect(visit, text)
            visit.check()
            return
        case See():
            outcome.seen = visit.names()
            return
        case _:
            assert_never(step)
    visit.settle()


def take_steps(
    visit: Visit, steps: list[Step], outcome: Outcome, starting: Callable[[str], object]
) -> None:
    from playwright.sync_api import Error as PlaywrightError

    for step in steps:
        starting(words(step))
        try:
            do(visit, step, outcome)
        except (StepFailed, PlaywrightError) as failed:
            reason = str(failed).splitlines()[0]
            outcome.failure = f'"{words(step)}": {reason}'
            return
        outcome.steps += 1


def prepare(browser, device: dict, home_screen: bool) -> Visit:
    home = HomeScreen() if home_screen else None
    phone = home.phone if home else IN_SAFARI
    size = {'width': phone.width, 'height': phone.height}
    context = browser.new_context(
        **device | {'viewport': size}, service_workers='block'
    )
    settings = (
        f'let phone = {json.dumps(vars(phone))}, homeScreen = {json.dumps(home_screen)}'
    )
    context.add_init_script(
        'if (window.__iphone) window.__iphone.watchDocument()\n'
        f'else {{\n{settings}\n{ACT_LIKE_IOS}}}'
    )
    if home:
        context.route('**/*', home.rewrite)
    return Visit(context, home)


def use_page(
    visit: Visit,
    url: str,
    steps: list[Step],
    shot: Path | None = None,
    starting: Callable[[str], object] = lambda step: None,
) -> Outcome:
    from playwright.sync_api import Error as PlaywrightError

    outcome, started = Outcome(), time.monotonic()
    try:
        visit.open(url)
        take_steps(visit, steps, outcome, starting)
        visit.finish()
        if shot:
            visit.page.screenshot(path=str(shot), scale='css')
    except (StepFailed, PlaywrightError, OSError) as error:
        outcome.failure = (
            outcome.failure or f'the page broke: {str(error).splitlines()[0]}'
        )
    outcome.problems = list(visit.found)
    outcome.waiting = visit.unanswered()
    outcome.seconds = time.monotonic() - started
    return outcome


@contextmanager
def iphone_browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        install_missing(playwright, ['webkit'])
        browser = playwright.webkit.launch(headless=True)
        yield browser, playwright.devices['iPhone 15']
        browser.close()
