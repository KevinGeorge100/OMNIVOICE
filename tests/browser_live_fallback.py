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

TOKEN = "isolated-live-fallback-token"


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
        db = Path(directory) / "live.db"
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
                stalled = []
                # Never answer the event stream: the client must not wait on it forever.
                page.route("**/events", lambda route: stalled.append(route))
                page.goto(f"http://127.0.0.1:{port}")
                page.get_by_role("button", name="Connect console").click()
                page.get_by_label("API token", exact=True).fill(TOKEN)
                page.locator("#submit-modal").click()
                page.get_by_role("button", name="Disconnect", exact=True).wait_for()
                page.get_by_role("button", name="New enterprise").click()
                page.get_by_label("Enterprise name").fill("Live fallback QA — synthetic only")
                page.get_by_label("Opening greeting").fill("Synthetic test.")
                page.get_by_label("Explicit confirmation phrase").fill("yes confirm this test")
                page.locator("#submit-modal").click()
                page.get_by_role("heading", name="Enterprise created", exact=True).wait_for()
                page.locator("#close-modal").click()

                # The stream is stalled, so after the silence window the client must start polling.
                until(lambda: page.locator("#live-connection").inner_text().startswith("Polling"))
                assert stalled, "the event stream was never requested"
                assert page.locator("#live-nav-count").inner_text() == "0"

                conn = sqlite3.connect(db)
                try:
                    tenant_id = conn.execute("SELECT id FROM tenants LIMIT 1").fetchone()[0]
                    conn.execute(
                        "INSERT INTO calls (id, tenant_id, provider, status, started, metrics) VALUES (?,?,?,?,?,?)",
                        ("cfallback0000000001", tenant_id, "twilio", "active", time.time(), "{}"),
                    )
                    conn.commit()
                    until(lambda: page.locator("#live-nav-count").inner_text() == "1", 15)
                    conn.execute(
                        "UPDATE calls SET status='completed', ended=? WHERE id=?", (time.time(), "cfallback0000000001")
                    )
                    conn.commit()
                    until(lambda: page.locator("#live-nav-count").inner_text() == "0", 15)
                finally:
                    conn.close()
                assert not errors, errors
                for held in stalled:
                    held.abort()  # release the held stream request so teardown is quiet
                page.unroute_all(behavior="ignoreErrors")
                page.close()

                # Control: with a working stream, polling must never start.
                healthy = browser.new_page(viewport={"width": 1440, "height": 1100})
                healthy.goto(f"http://127.0.0.1:{port}")
                healthy.get_by_role("button", name="Connect console").click()
                healthy.get_by_label("API token", exact=True).fill(TOKEN)
                healthy.locator("#submit-modal").click()
                healthy.get_by_role("button", name="Disconnect", exact=True).wait_for()
                until(lambda: healthy.locator("#live-connection").inner_text().startswith("Connected"))
                time.sleep(8)  # longer than the silence window
                assert healthy.locator("#live-connection").inner_text().startswith("Connected")
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)
    print("live polling fallback: PASS")


if __name__ == "__main__":
    main()
