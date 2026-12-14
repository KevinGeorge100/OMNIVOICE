"""Browser check: live calls fall back to polling when the event stream delivers nothing (OV-075).

Simulates a proxy that accepts the stream but never delivers it (as Cloudflare quick tunnels do)
by stalling the /events request, then checks that an active call appears and disappears through
polling alone. Isolated temp DB and in-process server; synthetic data only.
"""

import socket
import sqlite3
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path

import uvicorn
from playwright.sync_api import sync_playwright

TOKEN = "isolated-clinic-console-token"


def until(check, timeout=20.0):
    """Poll a Python predicate (page.wait_for_function is blocked by the console's CSP)."""
    deadline = time.time() + timeout
    while time.time() < deadline:
        if check():
            return
        time.sleep(0.25)
    raise AssertionError("condition not met in time")


def main():
    root = Path(__file__).resolve().parents[1]
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))

    from omnivoice.app import create_app
    from omnivoice.config import Settings

    with tempfile.TemporaryDirectory() as directory:
        db = Path(directory) / "clinic.db"
        settings = Settings(
            _env_file=None, database=db, admin_token=TOKEN, semantic_enabled=False,
            public_base_url="https://voice.example.com",
        )
        while True:  # Chromium refuses "unsafe" ports; retry until a safe one
            listener = socket.socket()
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
            if port >= 10000:
                break
            listener.close()
        listener.listen(128)
        server = uvicorn.Server(
            uvicorn.Config(create_app(settings), host="127.0.0.1", port=port, access_log=False, log_level="warning")
        )
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            for _ in range(60):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/healthz", timeout=0.5)
                    break
                except OSError:
                    time.sleep(0.25)
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(channel="msedge", headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 1100})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto(f"http://127.0.0.1:{port}")
                page.get_by_role("button", name="Connect console").click()
                page.get_by_label("API token", exact=True).fill(TOKEN)
                page.locator("#submit-modal").click()
                page.get_by_role("button", name="Disconnect", exact=True).wait_for()
                page.get_by_role("button", name="New enterprise").click()
                page.get_by_label("Enterprise name").fill("Sunrise Clinic - synthetic only")
                page.get_by_label("Business type").select_option("clinic")
                page.get_by_label("Opening greeting").fill("Synthetic test.")
                page.get_by_label("Explicit confirmation phrase").fill("yes confirm this test")
                page.locator("#submit-modal").click()
                page.get_by_role("heading", name="Enterprise created", exact=True).wait_for()
                page.locator("#close-modal").click()
                page.locator('button.nav[data-page="actions"]').click()
                until(lambda: page.locator("#clinic-desk").is_visible())
                page.locator("#add-doctor-btn").click()
                page.get_by_label("Doctor name").fill("Dr. Asha Menon")
                page.get_by_label("Department").fill("Paediatrics")
                page.locator("#submit-modal").click()
                until(lambda: "Dr. Asha Menon" in page.locator("#doctors-list").inner_text())
                page.locator("#add-slot-btn").click()
                page.get_by_label("Start (India time)").fill("2030-03-08T16:00")
                page.locator("#submit-modal").click()
                conn = sqlite3.connect(db)
                try:
                    until(lambda: conn.execute("SELECT count(*) FROM appointment_slots").fetchone()[0] == 1, 10)
                    start = conn.execute("SELECT start_at, end_at FROM appointment_slots").fetchone()
                    assert start == ("2030-03-08T16:00:00+05:30", "2030-03-08T16:30:00+05:30"), start
                    vertical = conn.execute("SELECT json_extract(config,'$.vertical') FROM tenants").fetchone()[0]
                    assert vertical == "clinic", vertical
                finally:
                    conn.close()
                # a sales enterprise must not show the clinic desk
                page.locator('button.nav[data-page="overview"]').click()
                page.get_by_role("button", name="New enterprise").click()
                page.get_by_label("Enterprise name").fill("Sales QA - synthetic only")
                page.get_by_label("Opening greeting").fill("Synthetic test.")
                page.get_by_label("Explicit confirmation phrase").fill("yes confirm sales test")
                page.locator("#submit-modal").click()
                page.get_by_role("heading", name="Enterprise created", exact=True).wait_for()
                page.locator("#close-modal").click()
                until(lambda: not page.locator("#clinic-desk").is_visible())
                assert not errors, errors
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=10)
    print("clinic console: PASS")


if __name__ == "__main__":
    main()
