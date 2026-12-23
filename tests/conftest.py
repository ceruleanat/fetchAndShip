# fetch-and-ship/tests/conftest.py
import socket
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fetch_app import app  # noqa: E402


def expect(target):
    from playwright.sync_api import expect as playwright_expect

    return playwright_expect(target)


@pytest.fixture(scope="session")
def site():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 10
    while not server.started:
        assert time.monotonic() < deadline, "the demo server did not start in 10 seconds"
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}/"
    server.should_exit = True
    thread.join(timeout=10)


@pytest.fixture(scope="module")
def browser():
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        chromium = playwright.chromium.launch()
        yield chromium
        chromium.close()


@pytest.fixture
def page(browser, site):
    context = browser.new_context(viewport={"width": 1100, "height": 900})
    opened = context.new_page()
    opened.goto(site)
    yield opened
    context.close()


@pytest.fixture
def pack(page):
    """Opens the packing page for one or more customers, with a big button pressed when one is named."""
    def open_for(*names, need=None):
        for name in names:
            page.fill("#lookup", name)
            page.click("#find")
            page.locator("#lookup:placeholder-shown").wait_for()
        page.click("#next")
        if need:
            page.click(f"#need-{need}")
            page.locator(f"#need-{need}[aria-pressed=true]").wait_for()
        return page
    return open_for


@pytest.fixture
def sideways(page):
    """How far the page scrolls sideways at phone width."""
    def measure():
        page.set_viewport_size({"width": 390, "height": 844})
        return page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
    return measure
