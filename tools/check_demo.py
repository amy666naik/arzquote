"""Uses the packed demo as a visitor would, and fails if a quote comes out wrong.    python tools/check_demo.py [address]"""

from __future__ import annotations

import sys
import threading
import time
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import Page, expect, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "shots"
QUOTES = (                              # company, example, what has to be on the page
    ("Building materials, Dubai", "Cement and plywood for Al Quoz", "7,950.08"),
    ("Building materials, Dubai", "Arabic: rebar in tons for Mussafah", "8,116.53"),
    ("IT supplies, Bengaluru", "Hinglish: keyboards and mice for Pune", "32,568.00"),
)


def settle(page: Page) -> None:
    """Python answers after a moment, so wait until the app has nothing left to do."""
    page.wait_for_timeout(300)
    expect(page.locator('[data-test-script-state="notRunning"]').first).to_be_attached(timeout=60_000)


def type_and_click_once(page: Page) -> None:
    """People paste their own message and go straight for the button. One click has to be enough."""
    page.get_by_role("textbox", name="Message", exact=True).press_sequentially(
        "bhaiya pachaas wireless keyboard aur bees headset chahiye, Whitefield me. payment 30 din credit")
    page.get_by_role("button", name="Draft the quote").click()
    expect(page.get_by_text("88,464.60").first).to_be_visible(timeout=30_000)
    settle(page)
    print("A typed message: 88,464.60")


def pick(page: Page, label: str, option: str) -> None:
    page.get_by_role("combobox", name=label).click()
    page.get_by_role("option", name=option).click()
    settle(page)


def visit(page: Page, address: str) -> None:
    page.goto(address)
    expect(page.get_by_role("button", name="Draft the quote")).to_be_visible(timeout=180_000)
    expect(page.locator("#start")).to_have_count(0)
    type_and_click_once(page)
    for n, (company, example, total) in enumerate(QUOTES):
        if n == 0 or company != QUOTES[n - 1][0]:
            pick(page, "Example company", company)
        pick(page, "Start from an example", example)
        clicked = time.monotonic()
        page.get_by_role("button", name="Draft the quote").click()
        expect(page.get_by_text(total).first).to_be_visible(timeout=30_000)
        took = time.monotonic() - clicked
        page.screenshot(path=SHOTS / f"{n + 1}.png")
        print(f"{example}: {total} in {took:.1f} seconds")
    page.get_by_role("textbox", name="Your name").fill("Test")
    page.get_by_role("button", name="Approve reply").click()
    expect(page.get_by_text("Approved by Test")).to_be_visible(timeout=30_000)
    for name, words in (("Log", "4 drafts, 1 approved"), ("Accuracy", "Messy messages"), ("Business case", "Hours saved a month")):
        page.get_by_role("link", name=name).click()
        expect(page.get_by_text(words).first).to_be_visible(timeout=30_000)
        page.screenshot(path=SHOTS / f"{name}.png")
        print(f"{name} page: fine")
    expect(page.get_by_test_id("stException")).to_have_count(0)


def main() -> None:
    SHOTS.mkdir(exist_ok=True)
    address = sys.argv[1] if len(sys.argv) > 1 else None
    if not address:
        server = ThreadingHTTPServer(("127.0.0.1", 0), partial(SimpleHTTPRequestHandler, directory=ROOT / "site"))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        address = f"http://127.0.0.1:{server.server_port}/"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        page.on("console", lambda m: print("console:", m.text[:400]) if m.type == "error" else None)
        page.on("pageerror", lambda e: print("error:", str(e)[:400]))
        try:
            visit(page, address)
        except Exception:
            page.screenshot(path=SHOTS / "failed.png")
            print(page.locator("body").inner_text()[:3000])
            raise
        browser.close()


if __name__ == "__main__":
    main()
